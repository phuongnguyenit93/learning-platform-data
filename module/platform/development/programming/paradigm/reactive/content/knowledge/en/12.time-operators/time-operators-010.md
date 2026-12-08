# Time

## Testing Time Behavior with Virtual Time

Reactive pipelines often depend on time: an element is emitted only after a delay, a periodic stream emits data every second, a request times out if a response arrives too late, or a group of events is collected within a time window. Testing these behaviors by waiting on a real clock makes tests slow, sensitive to machine load, and difficult to control precisely for when signals appear.

Project Reactor provides a virtual-time testing mechanism. Instead of waiting for real time to pass, a test controls a simulated clock and actively advances it to the checkpoints to verify. Combining **StepVerifier.withVirtualTime** with steps such as **thenAwait** and **expectNoEvent** lets us verify signal emission timing, timeouts, and completion quickly and deterministically.

### 1. Why Use a Virtual Clock?

Suppose a pipeline emits a value after 30 seconds:

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;

Mono<Long> delayed =
    Mono.delay(Duration.ofSeconds(30));
~~~

If tests use a real clock, each run may have to wait 30 seconds. When there are many tests for **delay**, **interval**, **timeout**, or retries with wait intervals, total test runtime increases substantially.

A virtual clock allows the test to advance 30 simulated seconds almost instantaneously. It does not change the pipeline's business logic; it replaces the time-scheduling mechanism used during testing. Thus, we can verify time milestones without using **Thread.sleep**.

| Waiting on Real Clock | Using Virtual Clock |
| --- | --- |
| Tests must wait for real time | Tests actively advance simulated time |
| Easily affected by machine load and thread scheduling | Can verify deterministic time points |
| A 30-second test can take at least 30 seconds | Advances 30 simulated seconds without waiting 30 real seconds |
| **Thread.sleep** can make tests brittle | Uses StepVerifier's time steps |

### 2. StepVerifier.withVirtualTime Creates a Virtual Clock

With Reactor Test, **StepVerifier.withVirtualTime** creates a `StepVerifier` backed by a virtual clock. It accepts a supplier returning a `Publisher`:

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(5))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectNext(0L)
    .verifyComplete();
~~~

Test sequence:

1. `StepVerifier` creates a virtual-time environment and invokes the supplier to obtain the `Publisher`.
2. The subscriber subscribes to the `Mono`.
3. **thenAwait(Duration.ofSeconds(5))** advances the simulated clock by five seconds.
4. The `Mono` emits **0L**.
5. **verifyComplete()** asserts that the stream ends normally.

**Mono.delay** emits a **Long** value after the configured duration. The first value is **0L**; it represents the first emission, not the number of seconds elapsed.

### 3. The Publisher Must Be Created Inside the Supplier

An important rule is to construct pipelines that use time schedulers inside the supplier passed to **withVirtualTime**:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
    Flux.interval(Duration.ofSeconds(1))
        .take(3)
)
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
~~~

The supplier allows `StepVerifier` to install the virtual scheduler before the pipeline is created and subscribed to. If you create the `Publisher` beforehand and pass the already-created variable into a supplier, time operators may have already grabbed a real scheduler at assembly time:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

// Avoid this pattern for virtual-time testing.
Flux<Long> ticks =
    Flux.interval(Duration.ofSeconds(1)).take(3);

StepVerifier.withVirtualTime(() -> ticks)
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
~~~

In the discouraged example, **ticks** was assembled before `StepVerifier` set up the virtual clock. Tasks may still rely on the real scheduler, causing the test to wait long or fail to behave as expected. Place all source creation and time-dependent operators inside the supplier.

### 4. Advancing the Clock and Asserting No Signals

Two commonly used steps for controlling time:

- **thenAwait(duration):** advances the virtual clock by the specified duration and continues verification. This step does not by itself assert that no signals occurred during that interval.
- **expectNoEvent(duration):** advances the virtual clock for the duration and asserts that no signal occurs.

Example verifying that a periodic stream has not emitted before the first second:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(2)
    )
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(999))
    .thenAwait(Duration.ofMillis(1))
    .expectNext(0L)
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(1L)
    .verifyComplete();
~~~

**expectSubscription()** is placed before **expectNoEvent** because the subscription event itself counts as a signal in the test script. After 999 simulated ms, no element has been emitted yet. Advancing 1 ms more causes the first element to appear at the one-second mark. Advancing one more second receives the second element and the stream completes due to **take(2)**.

If you only want to verify the final state after a duration, **thenAwait** is usually more concise. If you need to prove a period emits no data, use **expectNoEvent**.

### 5. Testing delaySubscription

**delaySubscription** delays when upstream subscription starts. Virtual time can verify that the source is not consumed before the specified point:

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.just("ready")
            .delaySubscription(Duration.ofSeconds(2))
    )
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(1999))
    .thenAwait(Duration.ofMillis(1))
    .expectNext("ready")
    .verifyComplete();
~~~

During the first two seconds, the source `Mono` is not yet subscribed to, so no value is emitted. When the virtual clock reaches two seconds, upstream subscription starts and **ready** is emitted. This differs from **delayElements**, which delays element signals after the source has been subscribed to; meanwhile **Mono.delay** creates a signal itself after the configured duration.

### 6. Testing timeout

**timeout(duration)** emits an error if the `Publisher` fails to emit an appropriate signal within the specified duration. Virtual time lets you check the timeout boundary without waiting on a real clock:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(10))
            .timeout(Duration.ofSeconds(5))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
~~~

The source `Mono` is scheduled to emit after ten seconds, while the timeout is set to five seconds. When the virtual clock reaches the five-second mark, `timeout` emits an error and `StepVerifier` verifies the error type. The subscriber does not receive a value from the source `Mono` because it did not emit before the deadline.

If the pipeline has a fallback value:

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(10))
            .timeout(
                Duration.ofSeconds(5),
                Mono.just(-1L)
            )
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectNext(-1L)
    .verifyComplete();
~~~

This overload switches a timeout into a fallback publisher. When timeout occurs, downstream receives **-1L** and then completes normally. This differs from a timeout without a fallback, which terminates with an error.

### 7. Testing Duration-Bounded Streams

The **take(Duration)** operator terminates a stream after the specified duration. Combined with **interval**, we can verify which elements appear before the cutoff:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(200))
            .take(Duration.ofMillis(550))
    )
    .thenAwait(Duration.ofMillis(550))
    .expectNext(0L, 1L)
    .verifyComplete();
~~~

The source emits elements at 200 ms and 400 ms. The stream terminates at 550 ms, before the next emission at 600 ms. The test asserts two emitted elements followed by completion.

With **buffer(Duration)** or **window(Duration)**, test window opening and closing boundaries separately. If an element and a window-closing timer are scheduled at the exact same timestamp, execution order can affect which window the element belongs to. Breaking tests into small time steps clarifies behavior at each boundary.

### 8. Using VirtualTimeScheduler When an Explicit Scheduler Is Needed

**withVirtualTime** replaces the default time scheduler Reactor uses for compatible operators. If a pipeline passes an explicit scheduler into an operator, that scheduler is not automatically replaced. When you want to control a specific scheduler, you can create a **VirtualTimeScheduler** and pass it directly to the source:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.scheduler.VirtualTimeScheduler;

VirtualTimeScheduler clock = VirtualTimeScheduler.create();

Flux<Long> ticks =
    Flux.interval(Duration.ofSeconds(1), clock).take(2);

StepVerifier.create(ticks)
    .expectSubscription()
    .then(() -> clock.advanceTimeBy(Duration.ofSeconds(1)))
    .expectNext(0L)
    .then(() -> clock.advanceTimeBy(Duration.ofSeconds(1)))
    .expectNext(1L)
    .verifyComplete();

clock.dispose();
~~~

Here, the source directly receives the **clock** object, so the test drives that scheduler via **advanceTimeBy**. After the test finishes, call **dispose()** to release the virtual scheduler.

This approach fits when the scheduler is an explicit part of the design and needs to be injected for testing. In application code, passing a scheduler through a constructor or configuration decouples timing logic from execution choices while making tests easier to control.

### 9. Limitations to Remember

Virtual time is very useful, but not every activity automatically runs on the virtual clock:

- Time operators must use a scheduler replaced by `StepVerifier` or a directly passed virtual scheduler.
- If **Schedulers.parallel()**, **Schedulers.boundedElastic()**, or a real scheduler is passed explicitly to an operator, that scheduler's time is not automatically fast-forwarded.
- **Thread.sleep**, blocking calls, and tasks outside Reactor are not sped up by virtual time.
- External APIs with their own clocks, timers, or threads must be mocked or controlled independently.
- Pipelines must be constructed inside **withVirtualTime**'s supplier if relying on default schedulers.

For example, wrapping a blocking call in **Mono.fromCallable** does not make it a virtual-time task. Virtual time controls tasks scheduled via the virtual scheduler; it does not fast-forward OS time or make a blocking method finish sooner.

If you need to test logic relying on **Instant.now()** or **System.currentTimeMillis()**, abstract the application clock using Java's **Clock** and inject a fixed **Clock** in tests. Reactor virtual time and Java `Clock` address two different layers: one controls the pipeline's scheduler, the other controls how business code reads the current instant.

### 10. Avoiding Brittle Time Tests

Some common mistakes:

| Mistake | Why Is It a Problem? | Fix |
| --- | --- | --- |
| Using **Thread.sleep** to wait for elements | Slow and dependent on machine load | Use **withVirtualTime** and **thenAwait** |
| Creating the Publisher before the supplier | Operators may have already captured a real scheduler | Construct the pipeline inside the supplier |
| Using **expectNoEvent** immediately at the start | Subscription also counts as a signal | Call **expectSubscription()** first |
| Thinking **thenAwait** asserts no signals | This step only advances time | Use **expectNoEvent** when asserting silence |
| Passing a real scheduler explicitly | That scheduler is not automatically replaced | Pass **VirtualTimeScheduler** or use appropriate default schedulers |
| Advancing time too far in a single step | Hard to pinpoint emission marks or erroneous timeouts | Break into smaller time steps and assert signals at each mark |
| Using virtual time for blocking APIs | The virtual clock does not control blocking calls | Mock the API or separate application clock from I/O |

### 11. Time-Testing Workflow

When writing a test for a time-dependent pipeline, follow this sequence:

1. Identify which operators create timers or use schedulers, such as **delay**, **interval**, **timeout**, **buffer**, or **window**.
2. Identify whether the scheduler is chosen by default or passed explicitly.
3. Construct the `Publisher` inside **StepVerifier.withVirtualTime**'s supplier or inject a specific **VirtualTimeScheduler**.
4. Assert subscription before using **expectNoEvent**.
5. Advance the clock step by step using **thenAwait** or **advanceTimeBy**.
6. Assert elements, errors, and completion signals at the exact milestones.
7. Dispose any manually created scheduler after the test.

In the `REACTIVE_PROGRAMMING` module, testing with a virtual clock verifies time-based pipelines without depending on real wait times. Combined properly with `StepVerifier`, schedulers, and `Publisher` assembly, you can test delays, intervals, timeouts, and time windows quickly, reliably, and readably.
