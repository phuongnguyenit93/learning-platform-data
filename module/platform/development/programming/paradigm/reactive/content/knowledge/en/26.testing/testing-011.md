# Detecting Blocking Calls with BlockHound in Appropriate Environments

A reactive application can use `Mono` and `Flux` at every layer and still accidentally block threads while waiting on I/O. A synchronous JDBC call on a Reactor Netty event loop, `Thread.sleep()` inside `Schedulers.parallel()`, or `Future.get()` inside a callback can prevent the pipeline from serving other work. These bugs sometimes do not surface in ordinary unit tests because tests run on threads not marked as non-blocking.

BlockHound helps detect a class of blocking calls when they execute on threads considered non-blocking. When detected, it throws `BlockingOperationError` at the exact point the call occurs. Combining BlockHound with Reactor tests helps teams catch bugs early, pinpoint exact blocking locations, and verify that blocking APIs are isolated on appropriate schedulers.

This lesson belongs to the **Testing** chapter of the `REACTIVE_PROGRAMMING` module, focusing on asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. The content covers installing BlockHound in suitable environments, reading errors, writing intentional tests, and understanding the tool's limitations.

## 1. Where Is Blocking Dangerous in a Reactive Pipeline?

Reactive Streams allows subscribers to request data via demand and receive signals asynchronously. Reactor typically uses multiple schedulers to run different stages. Some threads are designed for fast, non-blocking execution, especially workers of `Schedulers.parallel()`, `Schedulers.single()`, and Reactor Netty event loops.

If a callback holds a non-blocking thread while waiting on I/O or another condition, that thread cannot process pending signals. With an event loop, many connections share one thread, so a single blocking call can inflate latency across many requests.

Unsafe example:

```java
Mono<Profile> profile = Mono.fromCallable(() -> {
    // Example assumes the DAO uses synchronous JDBC.
    return jdbcProfileDao.findById(42L);
}).subscribeOn(Schedulers.parallel());
```

`fromCallable` defers invoking the DAO until subscription, yet `subscribeOn(parallel())` places the blocking operation onto a scheduler meant for non-blocking CPU-bound work. Deferring a call does not make the call non-blocking.

Common blocking calls:

- `Thread.sleep(...)`, `Object.wait(...)`, and similar waiting calls.
- `Future.get()`, `CompletableFuture.join()`, or `CountDownLatch.await()`.
- Synchronous JDBC, JPA, and certain synchronous HTTP clients.
- Reading files/sockets via synchronous APIs such as `InputStream.read()`.
- Waiting on locks or semaphores under contention.
- Calling `block()`, `blockFirst()`, or `blockLast()` inside a non-blocking thread.

Not all of these methods are detected by BlockHound in every version and environment. The tool inspects only blocking points that have been instrumented or integrated; keep this limitation in mind when interpreting results.

## 2. How Does BlockHound Detect Blocking?

BlockHound uses Java instrumentation to inspect specific methods capable of blocking. It pairs with integrations to know which threads need protection. Reactor provides an integration marking non-blocking scheduler threads; when a method recognized as blocking is called on such a thread, BlockHound throws `BlockingOperationError`.

```text
Reactor pipeline
       |
       v
Thread executing callback
       |
       v
Is the thread marked non-blocking?
       |
       +---- No ----> call proceeds with normal behavior
       |
       +---- Yes
              |
              v
       Calls an instrumented blocking method?
              |
              +---- No ----> BlockHound may not detect it
              |
              +---- Yes
                     |
                     v
             BlockingOperationError
```

The key point is that BlockHound checks the executing thread at call time. The same API can raise an error when running on `parallel`, yet be accepted when running on `boundedElastic`, because that scheduler is designed to host bounded blocking tasks.

BlockHound does not turn a blocking API into a non-blocking API, nor does it automatically shift work onto another scheduler. It is a detection and testing tool. Applications must still design scheduler boundaries properly.

## 3. Adding BlockHound to the Test Environment

BlockHound is usually added to the test runtime to verify reactive paths in unit or integration tests. Choose a version compatible with your project's JDK, Reactor version, and build system.

### Gradle

```kotlin
dependencies {
    testImplementation("io.projectreactor.tools:blockhound:<compatible-version>")
}
```

Replace `<compatible-version>` with a BlockHound version verified by your project. Do not pick an arbitrary version if the project pins specific Reactor or JDK versions.

### Maven

```xml
<dependency>
    <groupId>io.projectreactor.tools</groupId>
    <artifactId>blockhound</artifactId>
    <version>${blockhound.version}</version>
    <scope>test</scope>
</dependency>
```

Declare `blockhound.version` in project properties or dependency management. `test` scope keeps the tool in the test runtime; if you want to check another runtime environment, configure dependencies and JVM agents per deployment target.

BlockHound relies on JVM instrumentation. Some JDKs, CI configurations, containers, or security policies restrict dynamic attach or class retransformation. If `BlockHound.install()` fails at startup, check the JVM message and compatibility notes for your BlockHound version; do not ignore installation failures and conclude that tests protect against blocking.

## 4. Installing BlockHound Once Before Running Tests

BlockHound should be installed early in the test process, before tests initialize schedulers or run pipelines under check. Because instrumentation is JVM-wide shared state, do not call `install()` arbitrarily inside individual test methods.

Example with JUnit 5:

```java
import org.junit.jupiter.api.BeforeAll;
import reactor.blockhound.BlockHound;

abstract class BlockHoundTestSupport {
    @BeforeAll
    static void installBlockHound() {
        BlockHound.install();
    }
}
```

Tests verifying blocking behavior can extend this support class. In a large test suite, install it in shared bootstrap code or a project-managed extension to avoid repeated installation and guarantee consistent initialization order.

The Reactor integration is loaded by BlockHound via its integration mechanism when the corresponding libraries are on the classpath. If a test fails to detect blocking as expected, confirm the Reactor integration loaded and the executing thread is actually marked non-blocking.

## 5. Writing an Intentional Test That Blocks on a Non-Blocking Scheduler

An intentional test can call `Thread.sleep()` on `Schedulers.parallel()` to verify BlockHound detects the violation:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.blockhound.BlockingOperationError;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingDetectionTest extends BlockHoundTestSupport {

    @Test
    void detectsSleepOnParallelScheduler() {
        Mono<Void> pipeline = Mono.fromRunnable(() -> {
            try {
                Thread.sleep(10);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(error);
            }
        }).subscribeOn(Schedulers.parallel());

        StepVerifier.create(pipeline)
            .expectError(BlockingOperationError.class)
            .verify(Duration.ofSeconds(2));
    }
}
```

In the example, `subscribeOn(parallel())` puts the runnable onto a non-blocking worker. When `Thread.sleep` is called, BlockHound detects it and throws `BlockingOperationError`. `StepVerifier` verifies the expected error and sets a timeout so the test does not hang indefinitely if the test environment is misconfigured.

This is an intentional negative test: the pipeline is built to break the rule, and the test succeeds when the tool detects it properly. Never put this blocking snippet into production code.

### Why Not Just Check Thread Names?

Thread names like `parallel-1` or `reactor-http-nio-2` are helpful for diagnosis, yet names can change across versions and configurations. BlockHound relies on non-blocking status and instrumented methods rather than merely inspecting thread name strings. Tests should verify detection behavior rather than hardcoding internal thread names.

## 6. Testing the Fix: Offloading Blocking APIs onto `boundedElastic`

When integrating a synchronous library, defer the call and execute it on a scheduler meant for blocking work:

```java
Mono<LegacyProfile> findProfile(long id) {
    return Mono.fromCallable(() -> legacyDao.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable` defers calling the DAO until subscription. `subscribeOn(boundedElastic())` shifts callable execution to a bounded scheduler designed to host blocking tasks. Subsequent reactive steps can combine this publisher using `flatMap` without calling `block()`.

You can write a test verifying the pipeline completes in a BlockHound-enabled environment:

```java
@Test
void blockingAdapterRunsOnBoundedElastic() {
    Mono<String> pipeline = Mono.fromCallable(() -> {
        try {
            Thread.sleep(5);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
        return "loaded";
    }).subscribeOn(Schedulers.boundedElastic());

    StepVerifier.create(pipeline)
        .expectNext("loaded")
        .verifyComplete();
}
```

BlockHound does not raise an error in this example because `boundedElastic` allows blocking tasks. That does not mean you can run an unlimited number of blocking tasks. `boundedElastic` still has worker and queue limits; control concurrency, timeouts, and execution duration.

When a suitable reactive driver exists, prefer non-blocking APIs end-to-end. `boundedElastic` is an integration boundary for legacy libraries or synchronous operations that cannot yet be replaced.

## 7. `publishOn` After a Blocking Call Does Not Fix the Source

A common mistake is performing a blocking call first and shifting schedulers afterward with `publishOn`:

```java
Mono<LegacyProfile> unsafe = Mono.fromCallable(
        () -> legacyDao.findById(42L)
    )
    .publishOn(Schedulers.boundedElastic());
```

`publishOn` switches downstream signals after the operator's placement. It does not retroactively shift execution of the source callable. If subscription starts on an event loop, the DAO call can run on the event loop before signals switch to `boundedElastic`.

Place `subscribeOn` on the source:

```java
Mono<LegacyProfile> safe = Mono.fromCallable(
        () -> legacyDao.findById(42L)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

If a pipeline has multiple stages, you can use `publishOn` to switch downstream transformations and `subscribeOn` to place source subscription. Choose placement based on where operations actually execute.

## 8. Detecting Blocking in WebFlux and Event Loops

In a WebFlux application running on Reactor Netty, the event loop serves many connections. A handler should never call JDBC, `Thread.sleep()`, or synchronous HTTP clients directly.

Unsafe handler example:

```java
@GetMapping("/profiles/{id}")
Mono<Profile> find(@PathVariable long id) {
    Profile profile = jdbcDao.findById(id);
    return Mono.just(profile);
}
```

The JDBC call happens right inside the controller method, before `Mono.just` is even returned. If the controller executes on an event loop, that thread is blocked. BlockHound can detect instrumented blocking methods when they run on non-blocking Reactor Netty threads.

Safer blocking adapter:

```java
@GetMapping("/profiles/{id}")
Mono<Profile> find(@PathVariable long id) {
    return Mono.fromCallable(() -> jdbcDao.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

If the repository supports R2DBC, use the reactive repository directly:

```java
@GetMapping("/profiles/{id}")
Mono<Profile> find(@PathVariable long id) {
    return reactiveProfileRepository.findById(id);
}
```

BlockHound can help catch bugs in integration tests running through WebFlux, provided the test actually executes handlers on the event loop. A unit test calling the controller method directly from a JUnit thread does not fully reproduce the server's execution environment.

## 9. Reading and Interpreting `BlockingOperationError`

When BlockHound detects blocking, the stack trace usually reveals:

- The detected blocking method, such as `Thread.sleep` or an instrumented I/O method.
- The current executing thread.
- The chain of operators/callbacks leading to that call.
- Application or third-party library frames invoking the blocking method.

When reading the stack trace, locate the first application-code frame below the blocking method. That frame typically identifies the adapter, mapper, callback, or service calling the inappropriate API.

Investigation steps:

1. Check whether the reported thread is `parallel`, `single`, or an event loop.
2. Find the nearest application call leading to the blocking method.
3. Identify whether that API is JDBC, file I/O, a lock, a future, or another waiting call.
4. Inspect operators and schedulers preceding the error site.
5. If it is a legacy API, wrap the call in `fromCallable`/`fromRunnable` and `subscribeOn(boundedElastic())`.
6. If a reactive API equivalent exists, replace the blocking adapter.
7. Re-run the test to confirm the error disappears and business output remains correct.

Do not simply catch `BlockingOperationError` and ignore it. Doing so makes tests pass while leaving the blocking bug intact.

## 10. Distinguishing Blocking Errors from Scheduler and Timing Errors

Not every slow test or incomplete pipeline is caused by blocking. A pipeline may be waiting on a silent source, suffering scheduler starvation, deadlocked on locks, or simply executing heavy CPU work.

| Symptom | Likely Cause | How to Inspect |
|---|---|---|
| `BlockingOperationError` | A blocking method was called on a non-blocking thread. | Read stack trace and locate call site. |
| Pipeline hangs with no BlockHound error | Silent source, scheduler starvation, uninstrumented API, or deadlock. | Thread dumps, logs, metrics, and subscription state. |
| High CPU, no threads waiting on I/O | Long CPU-bound work or infinite loop. | Profiler and thread dumps. |
| Slow event-loop response | Blocking or long CPU-bound callbacks on the event loop. | Monitor event-loop latency and thread dumps. |
| Growing queues, busy workers | Concurrency exceeds capacity or slow downstream tasks. | Scheduler metrics, queue sizes, and throughput. |

BlockHound catches one specific class of problems. It does not replace profilers, thread dumps, scheduler metrics, timeouts, or performance testing.

## 11. BlockHound Limitations and False Positives

BlockHound is helpful, yet it is not a comprehensive static analyzer. Understand its scope to avoid misinterpreting results.

### Does Not Detect Every Form of Blocking

BlockHound detects only methods that are instrumented or recognized by integrations. A library can block inside native code, use an uninstrumented API, or spin in a custom wait loop undetected by the tool. Absence of BlockHound errors does not prove an entire pipeline is non-blocking.

### Reports Errors Only on Protected Threads

A blocking call running on a JUnit thread, an unmarked custom thread, or `boundedElastic` may not trigger an error. If tests execute code on different threads than production, results can miss real issues.

### Blocking Is Permitted on `boundedElastic`

`boundedElastic` is meant for bounded blocking tasks. BlockHound normally does not report errors when operations run there. Still, if too many tasks are submitted, workers or queues can saturate. Control capacity and measure wait times.

### Long CPU-Bound Work Is Not Necessarily Blocking

A long computational loop can monopolize a non-blocking worker without calling any instrumented blocking method. BlockHound may not detect it. Use profilers and bound time/concurrency for heavy CPU tasks.

### False Positives or Libraries Needing Custom Configuration

Some libraries have methods flagged as blocking even when the application uses them in a controlled context. Before allowing them, verify the library contract and executing thread. If an exception is truly needed, configure a narrow allow-list and document the reason clearly.

## 12. Controlled Allow-Listing for an Evaluated Method

BlockHound allows permitting specific calls via `allowBlockingCallsInside`. Use this only after verifying that the method poses no risk on the executing thread or the library has a specific technical justification.

```java
BlockHound.builder()
    .allowBlockingCallsInside(
        "com.example.NativeBridge",
        "readAlreadyAvailableValue"
    )
    .install();
```

This example shows declaring a specific class and method name. Do not allow-list entire packages, whole libraries, or generic methods like `read`, `wait`, or `sleep`. Overly broad allow-lists can hide real blocking bugs on other execution paths.

If a library must perform blocking I/O, the preferred fix remains placing it on `boundedElastic` or replacing it with a non-blocking API. An allow-list does not switch schedulers and does not make the call asynchronous.

## 13. Combining BlockHound with `StepVerifier`

`StepVerifier` verifies publisher signals: values, completion, errors, and cancellation. BlockHound adds checks that instrumented blocking methods are not called on non-blocking threads while the pipeline runs.

Combined example:

```java
@Test
void reactivePipelineDoesNotBlock() {
    Mono<String> pipeline = Mono.fromCallable(() -> "profile")
        .subscribeOn(Schedulers.parallel())
        .map(String::toUpperCase);

    StepVerifier.create(pipeline)
        .expectNext("PROFILE")
        .verifyComplete();
}
```

If an operator in the chain accidentally calls an instrumented blocking method on a `parallel` worker, BlockHound causes the publisher to emit an error and the test fails. The test still checks output values as usual.

Maintain both positive and negative tests:

- Positive test: valid pipelines finish, emit expected results, and raise no blocking errors.
- Negative test: an intentionally blocking snippet on a non-blocking scheduler is caught by BlockHound.
- Adapter test: blocking APIs are isolated on `boundedElastic` and pipelines complete.
- Integration test: WebFlux requests flow through the event loop without invoking blocking APIs directly.

Negative tests prove the tool works; positive tests prove application code obeys the rule. Do not replace an entire test suite with a single `Thread.sleep` test.

## 14. Verifying Cancellation and Resources When Tests Detect Blocking

BlockHound does not manage resource lifecycles. When a test fails or times out, the application must still cancel subscriptions and release resources. For sources created with `using` or `usingWhen`, verify cleanup on errors or cancellation.

```java
AtomicBoolean closed = new AtomicBoolean();

Mono<String> pipeline = Mono.using(
    () -> new AutoCloseable() {
        @Override
        public void close() {
            closed.set(true);
        }
    },
    resource -> Mono.fromCallable(() -> {
        // Reactive work in this example.
        return "done";
    }),
    resource -> {
        try {
            resource.close();
        } catch (Exception error) {
            throw new IllegalStateException(error);
        }
    }
);

StepVerifier.create(pipeline)
    .expectNext("done")
    .verifyComplete();

assertTrue(closed.get());
```

The example uses synchronous cleanup to illustrate ownership. For resources with asynchronous close operations, use `usingWhen` so Reactor coordinates the cleanup publisher. If a blocking call does not support interruption, cancellation may not stop the call immediately; configure timeouts on the client or driver.

## 15. Workflow for Integrating BlockHound into CI

BlockHound can run in CI unit tests or integration tests. A practical workflow:

1. Choose a JDK and BlockHound version compatible with the project.
2. Install BlockHound once in the test process before tested pipelines run.
3. Run service, adapter, and WebFlux handler tests on schedulers matching production.
4. On `BlockingOperationError`, capture the stack trace and locate whether the call site is application or library code.
5. Fix using a reactive API or isolate the blocking API onto `boundedElastic`.
6. Add allow-list entries only after evaluation and clear documentation.
7. Re-run relevant positive, negative, and integration tests.
8. Watch JDK, Reactor, driver, and dependency upgrades because they can change instrumentation behavior.

Do not make CI green by disabling BlockHound across the whole suite when an error appears. If an environment does not support attach/instrumentation, explicitly document that those checks cannot run there and provide a compatible environment to execute them.

## 16. Real-World Scenario: Finding JDBC Running on an Event Loop

A WebFlux endpoint loads customer profiles via a legacy JDBC DAO. Locally the endpoint works, yet under high load latency rises across many requests. An integration test installs BlockHound and sends requests to the endpoint.

Original code:

```java
@GetMapping("/customers/{id}")
Mono<Customer> getCustomer(@PathVariable long id) {
    return Mono.just(jdbcCustomerDao.findById(id));
}
```

`findById` runs immediately when the controller method is invoked. If it executes on the event loop, BlockHound can detect the driver's blocking I/O method or related blocking calls. The stack trace points directly to the DAO and controller call site.

Fix with an adapter:

```java
Mono<Customer> findCustomer(long id) {
    return Mono.fromCallable(() -> jdbcCustomerDao.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}

@GetMapping("/customers/{id}")
Mono<Customer> getCustomer(@PathVariable long id) {
    return findCustomer(id);
}
```

After fixing, the integration test must confirm the request still returns the right customer and BlockHound reports no blocking on the event loop. Next, monitor active `boundedElastic` workers, wait times, and connection pools. Under heavy traffic, consider migrating the DAO to R2DBC rather than merely increasing worker counts.

## 17. Checklist for Using BlockHound Properly

- Add BlockHound to the right test runtime and pick a version compatible with JDK/Reactor.
- Install once, early in the test process.
- Verify the Reactor integration loads and threads are protected properly.
- Use negative tests to confirm a blocking call is caught on a non-blocking scheduler.
- Use positive tests to confirm valid pipelines emit no `BlockingOperationError`.
- Use `subscribeOn(boundedElastic())` for blocking API adapters; do not expect `publishOn` after the source to fix the call.
- Prefer reactive drivers/clients whenever available.
- Do not confuse BlockHound permitting `boundedElastic` with that scheduler having infinite capacity.
- Understand the tool does not detect every blocking API, long CPU-bound task, or deadlock.
- Keep allow-lists narrow, justified, and reviewed; avoid disabling checks broadly.
- Combine `StepVerifier`, integration tests, thread dumps, and metrics for diagnosis.
- Verify cancellation and cleanup when pipelines error or are cancelled.

BlockHound adds a valuable safety net to reactive testing by catching certain blocking calls on non-blocking threads. The tool helps pinpoint call sites early, though it does not replace proper scheduler design, non-blocking drivers, concurrency control, or runtime observability. When installed in the right environment with combined positive/negative tests and clear blocking boundaries, teams keep event loops and CPU-bound schedulers serving their intended purpose.
