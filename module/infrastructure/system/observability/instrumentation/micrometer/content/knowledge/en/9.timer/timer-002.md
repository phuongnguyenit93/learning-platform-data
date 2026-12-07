# Recording a Duration or Time Amount with TimeUnit

Micrometer `Timer` records the duration of an activity along with the number of times the activity is measured. When you already have a **Duration** object, you can pass the `Duration` directly to the Timer. When the duration is represented as a number, you need to pass a **TimeUnit** as well to specify the unit of that number. Both recording methods feed the duration into the same Timer and let the registry convert it to the appropriate base unit when exporting metrics.

Choosing the right API helps prevent common mistakes such as recording 250 microseconds as 250 milliseconds, losing precision when converting `Duration` to an integer, or measuring elapsed time with a wall clock that can be adjusted. This article focuses on how to record an existing duration, how to measure a block of code directly, and how to choose a recording approach that fits business boundaries.

## 1. What Information Does a Timer Store?

A Timer is a meter for activities that have a duration. Each recording typically contributes to at least two pieces of information:

- **count**: the number of times the activity is recorded.
- **total time**: the total duration of the recorded runs.

Depending on the registry and configuration, a Timer can also provide the maximum value, duration distribution, histograms, and percentiles. This data helps answer questions such as how many times an operation is performed, how much total time is spent, and how long most operations or a small subset of operations take.

For example, a Timer for a payment operation can record every call to the payment service. If there are 100 calls and the total duration is 12 seconds, `count` is 100 and `total time` is 12 seconds. The average can be derived by dividing total duration by count, but the average does not reveal abnormally slow cases; to analyze the tail of the distribution, you need to configure and read appropriate histograms or percentiles.

A Timer is usually suited for an operation with clear start and end points: database queries, HTTP calls, message processing, order creation, or running a batch.

## 2. Recording Directly with Duration

**java.time.Duration** represents an amount of time. It carries the duration's unit semantics without needing a separate unit parameter. When application code already has a `Duration`, using the **Timer.record(Duration)** overload is the clearest way to record it:

~~~java
Timer paymentTimer = Timer.builder("payment.request.duration")
    .description("Duration of calling the payment service")
    .register(meterRegistry);

Duration elapsed = Duration.ofMillis(250);

paymentTimer.record(elapsed);
~~~

Here, the Timer records one measurement with a duration of 250 milliseconds. The `Duration` object is self-describing regarding its time unit, so readers do not have to guess whether a standalone number represents nanoseconds, milliseconds, or seconds.

A `Duration` can be created from various units:

~~~java
Duration.ofNanos(750_000);
Duration.ofMillis(250);
Duration.ofSeconds(2);
Duration.ofMinutes(1);
Duration.ofHours(3);
~~~

These factory methods make the code's intent explicit. When receiving a duration from another API as a `Duration`, you can pass it straight to the Timer without converting to an intermediate integer.

If a `Duration` could be negative due to input data or a calculation bug, check it before recording. The measured duration of a completed activity must be non-negative; a negative `Duration` is usually a sign of an error in determining timestamps or input data.

## 3. Recording a Time Amount with a Number and TimeUnit

Some legacy APIs or external libraries return durations as numbers. In those cases, use the **Timer.record(long amount, TimeUnit unit)** overload:

~~~java
Timer remoteCallTimer = registry.timer("remote.call.duration");

long elapsedMicros = 250_000L;

remoteCallTimer.record(elapsedMicros, TimeUnit.MICROSECONDS);
~~~

The value `250,000` in this example is interpreted as 250,000 microseconds, equivalent to 250 milliseconds. The `TimeUnit` argument is a mandatory part of the data's meaning. If you pass the same number but select `MILLISECONDS`, the recorded duration will be 1,000 times larger.

Common units in Java include:

| TimeUnit | Conversion Ratio |
|---|---:|
| **NANOSECONDS** | 1 second = 1,000,000,000 nanoseconds |
| **MICROSECONDS** | 1 second = 1,000,000 microseconds |
| **MILLISECONDS** | 1 second = 1,000 milliseconds |
| **SECONDS** | Second unit |
| **MINUTES** | 1 minute = 60 seconds |
| **HOURS** | 1 hour = 3,600 seconds |
| **DAYS** | 1 day = 86,400 seconds |

Variable names should clearly state the unit when holding a numeric time amount, such as **elapsedNanos**, **elapsedMillis**, or **timeoutSeconds**. Avoid generic names like **time** or **durationValue**, as readers might pass the wrong `TimeUnit`.

## 4. Comparing Duration and long with TimeUnit

Both overloads are valid, but they fit different forms of input data.

| Criterion | **record(Duration)** | **record(long, TimeUnit)** |
|---|---|---|
| Input data | `Duration` object | Integer value and separate unit |
| Unit semantics | Carried inside `Duration` | Specified by `TimeUnit` |
| Code readability | Clear when the system uses `java.time` | Clear when the source API returns a number with a unit |
| Intermediate conversion | Usually unnecessary | Unnecessary if you already have the right amount and unit |
| Common risks | Negative `Duration` or incorrectly constructed interval | Attaching wrong `TimeUnit`, unclear unit in variable name |
| Suitable use cases | Application logic using `java.time` | Library APIs, callbacks, or numeric measurement data |

For example, if the source code already has **Duration elapsed**, record it directly:

~~~java
timer.record(elapsed);
~~~

If a library returns nanoseconds:

~~~java
long elapsed = client.lastOperationTimeNanos();
timer.record(elapsed, TimeUnit.NANOSECONDS);
~~~

Do not convert a `Duration` to milliseconds just to call the numeric overload without a reason. Calling **toMillis()** returns an integer number of milliseconds and can lose sub-millisecond precision. When you need to preserve higher resolution, pass the `Duration` directly or keep the numeric value with the exact `TimeUnit`.

## 5. Avoiding Mistakes During Unit Conversion

Unit errors usually do not cause compilation failures. The Timer still receives a valid data type, yet the measurement can be off by several orders of magnitude.

Incorrect example:

~~~java
long elapsedMicros = 250_000L;

// Incorrect: the number is in microseconds but declared as milliseconds.
timer.record(elapsedMicros, TimeUnit.MILLISECONDS);
~~~

Correct example:

~~~java
long elapsedMicros = 250_000L;
timer.record(elapsedMicros, TimeUnit.MICROSECONDS);
~~~

If you must convert a `Duration` to a number, use the same unit for both the conversion and the recording call:

~~~java
Duration elapsed = Duration.ofNanos(875_000);

long elapsedNanos = elapsed.toNanos();
timer.record(elapsedNanos, TimeUnit.NANOSECONDS);
~~~

However, if you do not need an API that takes a number, **timer.record(elapsed)** is more concise and avoids the conversion step. Another common mistake is calling **toMillis()** and then passing `NANOSECONDS`; the millisecond number is interpreted as nanoseconds, making the recorded duration one million times smaller.

## 6. Measuring a Code Block with Timer.record

If the goal is to measure the execution time of a synchronous block of code, you do not need to create a `Duration` yourself. A Timer can measure the code block directly and automatically record the duration when the block finishes:

~~~java
Timer createOrderTimer = registry.timer("orders.create.duration");

createOrderTimer.record(() -> {
    orderService.create(command);
});
~~~

This approach is beneficial because the Timer handles capturing the start time, end time, and recording the duration. If the code block throws an exception, the measurement still ends when the call exits the `record` method; the exception continues to propagate to the caller according to the method's contract.

If the code block returns a result, you can use the overload taking a `Supplier`:

~~~java
Order order = createOrderTimer.record(
    () -> orderService.create(command)
);
~~~

The return value is preserved so the caller can continue using it. This is the right approach when you want to measure an entire synchronous call without needing the duration value itself.

Wrap only the work you intend to measure. If you place unrelated preparation steps inside the `record` block, the duration will include those steps too. The Timer name and measurement boundaries should remain consistent so executions with the same meaning can be compared.

## 7. Using Timer.Sample When Choosing the Timer After Completion

Sometimes you only know the outcome or the tags to attach after the operation finishes. For example, you need to record the duration under **success**, **failure**, or **rejected**. **Timer.Sample** lets you capture the start point first and then choose the target Timer when stopping the sample:

~~~java
Timer.Sample sample = Timer.start(registry);
String result = "failure";

try {
    orderService.create(command);
    result = "success";
} catch (OrderRejectedException exception) {
    result = "rejected";
    throw exception;
} finally {
    sample.stop(
        registry.timer(
            "orders.create.duration",
            "result", result
        )
    );
}
~~~

The sample remembers the start timestamp using the registry's clock. When **stop(timer)** is called, it calculates the elapsed time and records it into the passed-in Timer. This allows the application to decide tags based on the final result while still measuring the entire duration.

Branches must be designed so that each sample is stopped exactly once. Do not call `stop` in multiple branches and then call it again in `finally`, as that can cause duplicate recordings. Placing the stop operation at a single common exit point is usually easier to control.

**Timer.Sample** is also useful when the target Timer depends on the final state, result type, or a classification dimension determined only after processing completes. Tags must still have a bounded set of values and a stable set of keys.

## 8. Measuring Time Manually with System.nanoTime

When integrating with a numeric timing API or needing custom measurement boundaries, you can use the JVM's monotonic clock:

~~~java
long startedAt = System.nanoTime();

try {
    dependencyClient.call();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    dependencyTimer.record(elapsedNanos, TimeUnit.NANOSECONDS);
}
~~~

**System.nanoTime()** is suitable for measuring elapsed time intervals. Do not use **System.currentTimeMillis()** to measure elapsed time because the wall clock can be adjusted by time synchronization or system time changes. A monotonic clock is designed for comparing time intervals within the same process.

Subtracting two `nanoTime` values is the recommended way to measure elapsed time; you do not need to convert an absolute `nanoTime` value into a timestamp. The returned value has no meaning as a calendar time; only the difference between two readings is meaningful.

Unless there is a specific requirement, **Timer.record(Runnable)**, **Timer.record(Supplier)**, or **Timer.Sample** usually requires less code and reduces the risk of forgetting to record when an exception occurs.

## 9. Internal Units and Backend Export Units

Application code can record a `Duration` or a number with a `TimeUnit`, while the exported data unit depends on the registry. Micrometer selects a base time unit suited for the backend and converts values upon export.

For example, one registry may export durations in seconds while another backend represents them in milliseconds. This does not change the actual duration recorded; it only changes the unit of representation. Therefore, when inspecting metrics in the backend, check the registry's metadata or conventions rather than assuming all systems export in the same unit.

In Java code, read methods like **timer.totalTime(TimeUnit.SECONDS)** let you retrieve the total duration in the desired unit:

~~~java
double totalSeconds = timer.totalTime(TimeUnit.SECONDS);
double maxMillis = timer.max(TimeUnit.MILLISECONDS);
long measurements = timer.count();
~~~

Here, **totalSeconds** and **maxMillis** are simply ways of reading the same Timer data in two different units. Do not add these two values directly without converting them to the same unit first. When displaying metrics on a dashboard, check the metric unit and axis labels to avoid interpreting milliseconds as seconds or vice versa.

## 10. Testing Recording with Duration and TimeUnit

You can use `SimpleMeterRegistry` to test count and total time. The example below records one `Duration` of 250 milliseconds and one value of 250 milliseconds using `TimeUnit`:

~~~java
@Test
void recordsDurationAndExplicitTimeUnit() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        Timer timer = registry.timer("sample.operation.duration");

        timer.record(Duration.ofMillis(250));
        timer.record(250, TimeUnit.MILLISECONDS);

        assertEquals(2, timer.count());
        assertEquals(
            0.5,
            timer.totalTime(TimeUnit.SECONDS),
            0.0001
        );
    }
}
~~~

The test verifies that both recording methods produce one measurement each and the total duration is half a second. In real tests, you can add microsecond, nanosecond, and larger duration cases to catch unit conversion errors.

You should also verify:

- **count()** increments by exactly one for each record call.
- **totalTime** is equivalent whether the same duration is recorded via `Duration` or amount and `TimeUnit`.
- Code blocks throwing exceptions are still recorded when using **Timer.record(Runnable)** or **Timer.Sample** in `finally`.
- Negative durations or inputs with wrong units are not recorded.
- Timer tags remain stable across outcome branches.
- The unit displayed in the backend matches the registry configuration.

Testing with `SimpleMeterRegistry` verifies Timer behavior in memory. If you need to verify the actual exported unit, write an integration test against the registry/backend you use.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Recording microseconds while passing **MILLISECONDS** | Duration is inflated 1,000 times | Use the exact `TimeUnit` of the source value |
| Converting `Duration` to milliseconds and passing **NANOSECONDS** | Duration is shrunk drastically | Keep `Duration` or convert and record in the same unit |
| Using **currentTimeMillis()** to measure elapsed time | Affected by wall-clock adjustments | Use **System.nanoTime()** or `Timer.Sample` |
| Forgetting to record on exception | Failed executions are missing from duration distribution | Use **Timer.record** or `finally` |
| Stopping a `Timer.Sample` multiple times | One operation may be recorded repeatedly | Stop the sample only once |
| Comparing measurements with different units | Dashboard or logs display wrong numbers | Convert to the same unit before comparing |
| Measuring unrelated preparation steps | Duration does not reflect the target operation | Choose clear measurement boundaries |

## 12. Checklist for Choosing How to Record Duration

- [ ] Already have a **Duration**: use **Timer.record(Duration)**.
- [ ] Have an integer along with its source unit: use **Timer.record(long, TimeUnit)**.
- [ ] Want to measure a synchronous code block: use **Timer.record(Runnable)** or **Timer.record(Supplier)**.
- [ ] Need to choose tags or the Timer after processing: use **Timer.Sample**.
- [ ] Need manual measurement: use **System.nanoTime()** and record with the exact **TimeUnit**.
- [ ] Do not convert to a less precise unit unnecessarily.
- [ ] Check for negative values and validate input units.
- [ ] Ensure exceptions do not drop a measurement.
- [ ] Read values in the base unit exported by the registry.
- [ ] Test count and total time using `SimpleMeterRegistry`.

`Duration` is suitable when the application already works with Java time types; a number paired with `TimeUnit` fits when measurement data comes from an API returning a specific amount and unit. For synchronous operations, `Timer` can measure directly; when the result or tags are only known after processing, `Timer.Sample` helps select the target Timer at completion time. Whichever approach you choose, keep units and measurement boundaries accurate so duration metrics can be compared and interpreted reliably.
