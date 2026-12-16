# Distinguishing Asynchronous Invocations from Completed Work

## Learning Objectives

A method named `sendAsync(...)` can **return immediately**, while the data transmission is still queued, running on another thread, or waiting for a response from an external service. In Java unit tests, a passing `verify(mock).sendAsync(...)` only proves that **an invocation occurred on the mock**. It does not by itself prove that the work completed, succeeded, or was recorded by the external system.

In the **Asynchronous and Multithreaded** chapter of the test double and Mockito practice module, this lesson helps you:

- Distinguish three milestones: **API invoked**, **work started/handed off**, and **work completed**.
- Understand that `CompletableFuture` represents success, failure, or cancellation states, not just a return value.
- Use Mockito `when(...).thenReturn(pendingFuture)`, `verify(...)`, and assertions to separate the **invocation** from the **final outcome**.
- Write deterministic tests using a test-controlled `CompletableFuture` or a manually queued `Executor`, instead of relying on `Thread.sleep(...)`.
- Test the success path, exceptions, invalid inputs, and side effects that should only occur once the work completes.
- Know the limits of `verify(timeout(...))`, `Future.isDone()`, `join()`, and calls across multiple threads.
- Avoid tests that are brittle under refactoring by verifying the **completion contract** and genuinely business-meaningful interactions.

## 1. "Invoked" Does Not Mean "Completed"

Suppose a service has the API:

```java
CompletableFuture<String> sendAsync(String recipient, String body);
```

An invocation can produce the following sequence of events:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real service
    participant G as Async gateway mock / adapter
    participant W as Worker / external system
    T->>S: notifyAsync(request)
    S->>G: sendAsync(recipient, body)
    G-->>S: Pending CompletableFuture
    S-->>T: Pending result CompletableFuture
    Note over T,S: verify(sendAsync) can already PASS
    W-->>G: Complete or report error
    G-->>S: Complete future
    S-->>T: Future succeeded / failed
```

These milestones do not always coincide:

| Milestone | Typical observation | What **cannot yet** be concluded |
|---|---|---|
| **Invocation occurred** | `verify(gateway).sendAsync(...)` | That the gateway processed it, returned a result, or sent it successfully |
| **Task scheduled** | `executor.execute(task)` received a `Runnable` | That the Runnable has started running |
| **Task started** | Worker enters the processing block | That the work is finished or cannot fail |
| **Stage succeeded** | `future.join()` returns a value, or `get(...)` returns | That another external system has committed, unless the stage contract guarantees it |
| **Stage failed** | `join()` throws `CompletionException` | That all prior side effects have been rolled back |

**Key point:** a method name with an `Async` suffix describes an asynchronous interface; it **does not guarantee** that every call always runs on a new thread. An already-completed `CompletableFuture` can cause callbacks without an `Async` suffix to run immediately on the calling thread.

## 2. Choose the Milestone to Verify Based on the Business Contract

Before writing a test, identify the exact requirement:

- "The service must **submit a request** to the notification gateway" → `verify` on the gateway call may be appropriate.
- "The service records an audit **only after the gateway confirms**" → you need to control a pending future, verify **not yet audited**, then complete the future and verify **audited**.
- "The caller receives a future that only completes when both sending and auditing succeed" → you must assert on **the future returned by the service**, not only the future returned by the mock gateway.
- "A notification is inside the real message broker" → mocks are not enough; integration/contract tests are needed for the adapter and broker.

In many applications, sending a request and receiving the result are two separate events. If a test only verifies that `sendAsync(...)` was called, a bug that skips the completion callback can go undetected.

## 3. Sample SUT: Send Notification First, Then Record Audit

The example uses Java 17+, JUnit Jupiter, and Mockito. We keep `NotificationService` as the **real object**, and mock the two external dependencies:

```java
import java.util.concurrent.CompletableFuture;

record DeliveryRequest(String recipient, String body) {}

record DeliveryReceipt(
    String recipient, String body, String messageId
) {}

interface AsyncTransport {
    CompletableFuture<String> sendAsync(String recipient, String body);
}

interface DeliveryAudit {
    void record(DeliveryReceipt receipt);
}
```

Contract assumption: `AsyncTransport.sendAsync(...)` returns a future that completes successfully with `messageId` **after the transport confirms delivery**. This future may not yet be complete when the method returns.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

final class NotificationService {
    private final AsyncTransport transport;
    private final DeliveryAudit audit;

    NotificationService(AsyncTransport transport, DeliveryAudit audit) {
        this.transport = Objects.requireNonNull(transport);
        this.audit = Objects.requireNonNull(audit);
    }

    CompletableFuture<DeliveryReceipt> notifyAsync(
            DeliveryRequest request) {
        if (request == null
                || request.recipient() == null
                || request.recipient().isBlank()
                || request.body() == null
                || request.body().isBlank()) {
            throw new IllegalArgumentException("Invalid notification");
        }

        CompletableFuture<String> sent = transport.sendAsync(
            request.recipient(), request.body()
        );

        return sent.thenApply(messageId -> {
            DeliveryReceipt receipt = new DeliveryReceipt(
                request.recipient(), request.body(), messageId
            );
            audit.record(receipt);
            return receipt;
        });
    }
}
```

Three notable characteristics:

1. `transport.sendAsync(...)` is called **during** the execution of `notifyAsync(...)`. After that call, `notifyAsync` can return an **incomplete** future.
2. `thenApply(...)` processes the result only when the `sent` future succeeds; at that point it creates the receipt, calls the audit, and returns the receipt.
3. The future returned by `NotificationService` is **the future of the `thenApply` stage**, so it represents both creating the receipt and calling `audit.record(...)` completing normally. If the audit throws an exception, the result future also completes exceptionally.

`DeliveryAudit.record` is a synchronous `void` method in the example. If it merely pushes a message onto a queue and returns immediately, the future completing **does not prove** that the downstream system has processed that message.

## 4. The Most Important Test: Future Still Pending Even Though the Call Occurred

Instead of having Mockito return `CompletableFuture.completedFuture(...)` immediately, we create an **incomplete** future so we can choose when the gateway responds.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationServiceTest {
    @Mock AsyncTransport transport;
    @Mock DeliveryAudit audit;
    private NotificationService service;

    @BeforeEach
    void setUp() {
        service = new NotificationService(transport, audit);
    }

    @Test
    void invocationCanHappenBeforeCompletion() {
        // Given: the gateway has not yet confirmed delivery.
        CompletableFuture<String> pending = new CompletableFuture<>();
        when(transport.sendAsync("an@example.com", "Chào An"))
            .thenReturn(pending);

        // When: invoke the real SUT.
        CompletableFuture<DeliveryReceipt> result =
            service.notifyAsync(
                new DeliveryRequest("an@example.com", "Chào An")
            );

        // Then, phase 1: gateway was called, but work is not done yet.
        verify(transport).sendAsync("an@example.com", "Chào An");
        assertFalse(result.isDone());
        verifyNoInteractions(audit);

        // Test actively signals gateway completion.
        assertTrue(pending.complete("MSG-42"));

        // Then, phase 2: service stage completes with the expected receipt.
        DeliveryReceipt expected =
            new DeliveryReceipt("an@example.com", "Chào An", "MSG-42");
        assertEquals(expected, result.join());
        verify(audit).record(expected);
        assertTrue(result.isDone());
    }
}
```

In phase 1, `verify(transport)` PASSES, yet `result.isDone()` is still `false`. **This is practical proof of the difference between invocation and completion.**

In phase 2, `pending.complete("MSG-42")` triggers the dependent `thenApply` stage. `result.join()` reads the result from the future **returned by the SUT**, and `verify(audit)` confirms the meaningful side effect.

The test is completely deterministic: it uses no timers, background threads, or `Thread.sleep`. The future is controlled by the test itself, so `verifyNoInteractions(audit)` before `complete` has a clear meaning.

### Why Not Just Stub `completedFuture`?

```java
when(transport.sendAsync("an@example.com", "Chào An"))
    .thenReturn(CompletableFuture.completedFuture("MSG-42"));
```

This approach is still valid if you only want to test the **happy path**. However, because the future is already completed, the `thenApply` stage can run immediately, preventing the test from observing the **invoked-but-not-yet-completed** state. Use a pending future when the requirement is to prove the exact timing order.

## 5. Testing Asynchronous Failure: Calling the Gateway Does Not Mean Sending Succeeded

A `sendAsync(...)` call can return a future and then **fail later**. With Java 17, a test can use `completeExceptionally` to simulate this.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

// Add this method to NotificationServiceTest in section 4.
@Test
void futureFailsWhenTransportFailsLater() {
    CompletableFuture<String> pending = new CompletableFuture<>();
    when(transport.sendAsync("an@example.com", "Chào An"))
        .thenReturn(pending);

    CompletableFuture<DeliveryReceipt> result =
        service.notifyAsync(
            new DeliveryRequest("an@example.com", "Chào An")
        );

    verify(transport).sendAsync("an@example.com", "Chào An");
    assertTrue(pending.completeExceptionally(
        new IOException("Transport unavailable")
    ));

    CompletionException error = assertThrows(
        CompletionException.class,
        result::join
    );
    IOException cause =
        assertInstanceOf(IOException.class, error.getCause());
    assertEquals("Transport unavailable", cause.getMessage());
    verifyNoInteractions(audit);
    assertTrue(result.isCompletedExceptionally());
}
```

Here:

- The call to the transport **did happen**, so `verify(transport)` still PASSES.
- The result future **did not succeed**; instead `join()` throws a `CompletionException` wrapping the original `IOException`.
- `audit.record(...)` is not called because `thenApply` does not run on a failed transport result.

`thenApply` does not automatically run the success branch if the source future fails. To handle errors or provide a fallback, the SUT must express that contract explicitly, for example with `exceptionally`, `handle`, or `whenComplete`.

### `isDone()` Is Not a Sign of Success

`CompletableFuture.isDone()` returns `true` when the future has **reached any terminal state**: success, failure, or cancellation. It **does not mean** there is a successful value.

| State | `isDone()` | How to observe |
|---|---|---|
| Incomplete | `false` | Wait for a controlled signal; do not call `join()` indefinitely |
| Succeeded | `true` | `join()` returns the result |
| Completed with exception | `true` | `join()` typically throws `CompletionException` |
| Cancelled | `true` | `isCancelled()` is `true`; `join()` may throw `CancellationException` |

For derived stages, cancellation or error propagation behavior can differ from the source stage. Do not assume that calling `cancel()` on a child future will **automatically stop real I/O or interrupt a worker thread**; that depends on the API and how the adapter is implemented.

## 6. Testing Validation: Do Not Start Work on Invalid Input

`notifyAsync` is designed to **throw `IllegalArgumentException` synchronously** when the input is invalid, before obtaining a future from the transport. Tests should protect that boundary:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Add to NotificationServiceTest from section 4.
@Test
void invalidRequestDoesNotStartAsyncWork() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.notifyAsync(
            new DeliveryRequest(" ", "Chào An")
        )
    );
    verifyNoInteractions(transport, audit);
}
```

**Note on API contracts:** not every asynchronous API throws a synchronous exception for validation. Some designs return `CompletableFuture.failedFuture(...)` instead of throwing. Tests must follow the **chosen contract**, avoiding expecting both a synchronous throw and a failed future for the same condition if production code does not define it that way.

Do not stub `transport` in the validation test: if the invalid-input branch does not call the dependency, the stubbing will be unused and `MockitoExtension` in `STRICT_STUBS` mode may report `UnnecessaryStubbingException`.

## 7. Second Trap: Queuing a Task Does Not Mean the Task Has Run

So far we have controlled the **response from an asynchronous dependency**. Another case is when the SUT itself schedules work onto an `Executor`.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

interface EventSink {
    void publish(String event);
}

final class AsyncEventService {
    private final Executor executor;
    private final EventSink sink;

    AsyncEventService(Executor executor, EventSink sink) {
        this.executor = Objects.requireNonNull(executor);
        this.sink = Objects.requireNonNull(sink);
    }

    CompletableFuture<Void> publishAsync(String event) {
        if (event == null || event.isBlank()) {
            throw new IllegalArgumentException("Invalid event");
        }
        return CompletableFuture.runAsync(
            () -> sink.publish(event),
            executor
        );
    }
}
```

Here `publishAsync` submits a task to `Executor`. The returned future only completes normally when `sink.publish(event)` **returns without throwing an error**. If `sink.publish` throws an exception, the future completes exceptionally.

However, if a test uses a real thread pool, the moment the worker picks up the task depends on OS scheduling; it is very difficult to write an assertion **after queuing but before execution** without an appropriate synchronization mechanism.

## 8. Queued Fake `Executor`: Deterministic Step-by-Step Testing

We create a fake `Executor` that only stores `Runnable`s **without executing them yet**. The test can call `runNext()` itself to trigger work at a chosen moment.

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    private final Queue<Runnable> jobs = new ArrayDeque<>();

    @Override
    public void execute(Runnable job) {
        jobs.add(Objects.requireNonNull(job));
    }

    int queuedCount() {
        return jobs.size();
    }

    void runNext() {
        Runnable next = jobs.poll();
        if (next == null) {
            throw new IllegalStateException("No queued task");
        }
        next.run();
    }
}
```

`QueuedExecutor` is a **stateful fake**, not a Mockito mock. It simulates minimal queuing behavior so the test knows **no task has run yet** while the queue still holds items.

**Unit test with a Mockito mock for the side effect:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class AsyncEventServiceTest {
    @Test
    void queuedTaskIsNotYetCompletedWork() {
        QueuedExecutor executor = new QueuedExecutor();
        EventSink sink = mock(EventSink.class);
        AsyncEventService service = new AsyncEventService(executor, sink);

        // When: the API has returned a future after scheduling.
        CompletableFuture<Void> result =
            service.publishAsync("ORDER_CREATED");

        // Then, phase 1: job is queued, not yet executed.
        assertEquals(1, executor.queuedCount());
        assertFalse(result.isDone());
        verifyNoInteractions(sink);

        // Actively run exactly one job.
        executor.runNext();

        // Then, phase 2: job has run and future completed.
        result.join();
        assertTrue(result.isDone());
        assertEquals(0, executor.queuedCount());
        verify(sink).publish("ORDER_CREATED");
    }
}
```

This test distinguishes **scheduling** from **completion** without needing to create real threads. `runNext()` executes on the **test's own thread**, so the test verifies the causal order governed by the executor, **not** thread safety or parallelism.

This is an example of choosing the right test double for the job: `QueuedExecutor` to observe queue state; a Mockito mock `EventSink` to verify the side-effect call; `AsyncEventService` still runs real code.

## 9. A Dangerous Design Bug: Returning an Already-Completed Future Too Early

Consider this **wrong** implementation when the contract promises to wait for work completion:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

final class BrokenAsyncEventService {
    private final Executor executor;
    private final EventSink sink;

    BrokenAsyncEventService(Executor executor, EventSink sink) {
        this.executor = executor;
        this.sink = sink;
    }

    CompletableFuture<Void> publishAsync(String event) {
        executor.execute(() -> sink.publish(event));

        // Contract violation: this future only says queuing is done.
        return CompletableFuture.completedFuture(null);
    }
}
```

The test in section 8 — especially `assertFalse(result.isDone())` right after queuing — **must fail** if the SUT is replaced with this version. `completedFuture(null)` is already complete before `QueuedExecutor` runs the job, so callers could mistakenly assume publishing succeeded.

Not every "fire-and-forget" API has to return a future that waits until the end; however, **if a `CompletableFuture<Void>` return signature is used to report processing outcome**, the contract must clearly describe which step that future represents. Ambiguous naming or return types will cause callers, retry policies, and tests to misunderstand what completion means.

## 10. Failed Task: Future Completes with Error, Not Success

With the real `AsyncEventService` using `CompletableFuture.runAsync`, errors from `sink.publish` are reflected in the future:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

// Add to AsyncEventServiceTest from section 8.
@Test
void futureFailsWhenScheduledTaskThrows() {
    QueuedExecutor executor = new QueuedExecutor();
    EventSink sink = mock(EventSink.class);
    doThrow(new IllegalStateException("publisher unavailable"))
        .when(sink).publish("ORDER_CREATED");

    CompletableFuture<Void> result =
        new AsyncEventService(executor, sink)
            .publishAsync("ORDER_CREATED");

    executor.runNext();

    CompletionException error = assertThrows(
        CompletionException.class,
        result::join
    );
    assertEquals(
        "publisher unavailable",
        error.getCause().getMessage()
    );
    assertTrue(result.isCompletedExceptionally());
    verify(sink).publish("ORDER_CREATED");
}
```

`verify(sink)` still PASSES because the call occurred. But the future **failed**, so this is not a successful publish case. Calling `result.join()` after `runNext()` is safe because the fake executor has executed the job deterministically.

If a real audit or publisher does not have a synchronous `void` contract, `runAsync` completing only proves the callback returned; it still does not necessarily prove the data was committed by the external system.

## 11. Waiting on a Future Properly Instead of Relying on `Thread.sleep`

An unreliable test is often written like this:

```java
service.publishAsync("ORDER_CREATED");
Thread.sleep(100);
verify(sink).publish("ORDER_CREATED");
```

**Why shouldn't you do this?**

- On a fast laptop, the worker might finish before 100 ms; on a busy CI runner, it might take longer.
- The test is slowed down by at least 100 ms on every run, even if the work finishes immediately.
- `verify` only looks at the invocation; even when it PASSES, the callback might still have other steps left to finish.
- If the background task fails, the error might not be reflected in the test because the test does not observe the future.

If you must use a real executor in a test, wait on **the future returned by the SUT** with a reasonable timeout and release resources:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class AsyncEventWithRealExecutorTest {
    @Test
    void waitsForServiceStageBeforeVerifying() throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            EventSink sink = mock(EventSink.class);
            AsyncEventService service = new AsyncEventService(pool, sink);

            CompletableFuture<Void> finished =
                service.publishAsync("ORDER_CREATED");

            // Wait for the stage returned by the service, with a time limit.
            finished.get(2, TimeUnit.SECONDS);
            verify(sink).publish("ORDER_CREATED");
        } finally {
            pool.shutdownNow();
        }
    }
}
```

`get(timeout, unit)` returns if the future succeeds, throws `ExecutionException` if the work fails, `TimeoutException` if it does not finish within the deadline, and can be interrupted with `InterruptedException`. A time limit prevents the test from hanging forever; **it does not turn parallel execution scheduling into absolute determinism**. The wait duration must fit the environment and should not be used instead of controlling the executor when a unit test can do so.

Do not forget to close or shut down `ExecutorService` instances created by the test. Leftover threads can interfere with other tests or keep the process alive after tests finish.

## 12. What Are the Limits of Mockito's `verify(timeout(...))`?

Mockito provides timed verification modes, for example:

```java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

verify(sink, timeout(500)).publish("ORDER_CREATED");
```

Meaning: Mockito waits/polls for at most the specified duration for an invocation **matching the verification** to appear; once satisfied, the verification can PASS **before** all asynchronous processing finishes.

| Tool | What does it observe? | Does it prove the work is complete? |
|---|---|---|
| `verify(mock).method(...)` | A mock invocation occurred | **No** |
| `verify(mock, timeout(ms)).method(...)` | A mock invocation occurred within the deadline | **No** |
| `verify(mock, after(ms)).method(...)` | Invocation state against the verification condition after a wait period | **No** |
| `future.isDone()` | The future reached a terminal state | **Does not guarantee success** |
| `future.join()` | Reads the stage result or receives an exception | **Yes**, for the stage the future represents |
| `future.get(timeout, unit)` | Reads the stage result within a bounded deadline | **Yes**, for that stage if it succeeds |

`verify(timeout(...))` is useful in some eventual-interaction tests, but it **does not replace** asserting on future completion. Under heavy load, too short a timeout still produces flaky tests. Choose this tool only when the fact that an invocation **appears within a time window** is itself the contract you want to test.

Note that `after(ms)` and `timeout(ms)` wait differently; do not use them as interchangeable ways of writing the same check. For an "invoked exactly once" requirement, verification at a given point also does not prove there will be **no second invocation in the future** if workers are still running.

## 13. `thenApply`, `thenCompose`, and "Premature Completion" in Pipelines

A pipeline can contain multiple sequential asynchronous tasks. If the second step returns **a future**, use `thenCompose` so the final future waits for that step as well.

For example, when auditing is also asynchronous:

```java
interface AsyncDeliveryAudit {
    CompletableFuture<Void> recordAsync(DeliveryReceipt receipt);
}
```

Suppose another service has `transport` and an `audit` of type `AsyncDeliveryAudit`. The right way to chain them:

```java
CompletableFuture<DeliveryReceipt> sentAndAudited =
    transport.sendAsync("an@example.com", "Chào An")
        .thenCompose(messageId -> {
            DeliveryReceipt receipt = new DeliveryReceipt(
                "an@example.com", "Chào An", messageId
            );
            return audit.recordAsync(receipt)
                .thenApply(ignored -> receipt);
        });
```

Now `sentAndAudited` only completes successfully after the `recordAsync` future completes successfully.

If you used `thenApply` directly to return `audit.recordAsync(receipt)`, the result could be `CompletableFuture<CompletableFuture<Void>>`: **the outer future has completed while the inner audit future is still pending**. If you wrongly split it into `completedFuture(receipt)` right after calling `recordAsync`, the caller could receive a success signal prematurely.

What needs to be tested is **the future returned by the public API** and the conditions that the API promises must hold before that future completes, not merely an intermediate future internal to the implementation.

## 14. Which Tests Need Mocks, and Which Need Fakes or Real Integration?

| Need | Appropriate tool | Note |
|---|---|---|
| Gateway was called but hasn't responded yet | Mockito `@Mock` + test-created pending future | Test controls `complete(...)` |
| Audit recorded only after gateway responds | `verifyNoInteractions` before `complete`, `verify` after `join` | Protects business ordering |
| Task queued but not yet run | Fake `QueuedExecutor` | No real threads needed |
| Task error propagated to caller | `completeExceptionally` or `doThrow` and assert on future | Distinguishes invocation from success |
| Task runs on a real worker | `ExecutorService`, `get(timeout)`, cleanup | Test involves scheduling |
| Correctness under concurrent access | Concurrency tests with synchronization, thread-safe data | Sequential unit tests are not enough |
| Broker/HTTP/DB actually processes the work | Integration or contract test | Mockito `verify` does not prove external systems |

A fake executor is a good choice for **ordering and state control**, but because it runs tasks on the JUnit thread when `runNext()` is called, it **does not prove** that production code is safe when multiple threads update data simultaneously.

To test real race conditions, you may need `CountDownLatch`, `CyclicBarrier`, real executors, or appropriate concurrency tools. When doing so, design explicit synchronization points; repeating a test thousands of times with `Thread.sleep` is no substitute for reasoning about thread safety.

## 15. Static Mocking and Multithreaded Interactions

Mockito `MockedStatic<T>` is typically scoped **to the thread that creates the scope**. If a unit test opens:

```java
try (MockedStatic<ClockHelper> clock =
         Mockito.mockStatic(ClockHelper.class)) {
    // ...
}
```

then a call to `ClockHelper.now()` on another worker thread **will not automatically see** the static mock opened on the JUnit thread. That is one reason to inject `Clock`, `Supplier<Instant>`, or an interface for non-deterministic sources in asynchronous code.

Similarly, sharing a mock across concurrent tasks requires care regarding **when stubbing starts, when verification happens, and when work has finished**. Do not keep modifying stubs or resetting a mock while a worker is still using it; testing that way easily introduces race conditions right inside the fixture.

If you use `MockitoExtension` with strict stubs, complete test-owned futures before the test method ends. If the test method exits while a background task is still running, strictness/cleanup checks can run while the mock is still in use.

## 16. Common Pitfalls

| Symptom | Common cause | How to improve |
|---|---|---|
| `verify(sendAsync)` PASSES but there is no receipt | Only checked invocation, didn't wait for the stage | Assert on the future returned by the service |
| Test occasionally FAILS on CI | `Thread.sleep` or too small a timeout | Controllable futures, fake executor, bounded wait |
| `isDone()==true` yet `join()` throws | Future completed **exceptionally** | Check `isCompletedExceptionally` and cause |
| Test hangs on `join()` | Pending future was never completed | Call `complete`/`completeExceptionally` in test or `get(timeout)` |
| `verifyNoInteractions` PASSES, then mock is called later | Worker hadn't run at verify time | Control executor/latch or wait for appropriate stage |
| Returned future is already done while job is still in queue | SUT returned `completedFuture` prematurely | Return a stage representing actual work, such as `runAsync` |
| Exception from async callback is unseen | Test didn't observe the future and ignored the error | Call `join()`/`get()` and assert the expected exception type |
| `sendAsync` stub not configured | Mockito returns default `null` for unstubbed return types, failing on `thenApply` | Explicitly return a pending or completed future |
| Thread pool stays alive after test | Test created an executor without shutting it down | Clean up in `finally` or test lifecycle |
| Test assumes cancel means I/O stopped | Cancellation does not guarantee cancelling external work | Define the cancellation contract and test real adapters when needed |

## 17. Mutation Exercises: Do Your Tests Catch "Premature Completion"?

**Mutation A — record audit before delivery confirmation:**

```diff
  CompletableFuture<String> sent = transport.sendAsync(
      request.recipient(), request.body()
  );
+ audit.record(new DeliveryReceipt(
+     request.recipient(), request.body(), "UNKNOWN"
+ ));
  return sent.thenApply(messageId -> {
      // ...
  });
```

The `invocationCanHappenBeforeCompletion` test must FAIL immediately at `verifyNoInteractions(audit)` during the pending phase.

**Mutation B — treat queuing as completion:**

```diff
- return CompletableFuture.runAsync(
-     () -> sink.publish(event), executor
- );
+ executor.execute(() -> sink.publish(event));
+ return CompletableFuture.completedFuture(null);
```

The `queuedTaskIsNotYetCompletedWork` test must FAIL at `assertFalse(result.isDone())`.

**Mutation C — swallow errors from the transport future:**

If the service adds `.exceptionally(error -> expectedReceipt)` and returns a success result even when the transport fails, the `futureFailsWhenTransportFailsLater` test will FAIL because it does not receive the `CompletionException` required by the contract.

After each experiment, restore the correct code. The goal is not to add more meaningless `verify` calls, but to build tests that protect **the business-accurate completion milestone**.

## 18. Checklist for a Reliable Asynchronous Unit Test

1. **Define the contract:** how far does the returned future promise — queued, gateway called, or entire processing succeeded?
2. **Keep the SUT real:** mock/fake transport, executor, audit, and hard-to-control dependencies.
3. **Stub futures explicitly:** use `new CompletableFuture<>()` when you need a pending phase, `completedFuture` when only testing the happy path.
4. **Separate verification phases:** before completion, verify no side effects; after completion, verify outcome and interactions.
5. **Test errors and invalid inputs**, not only the happy path.
6. **Prefer deterministic tests:** fake executors or controllable signals instead of `Thread.sleep`.
7. **If using a real thread pool, wait with a bound and shut it down**; avoid leaving workers running after the test finishes.
8. **Do not equate `verify(timeout)` with future completion** or `isDone()` with success.
9. **Check multi-stage pipelines:** use `thenCompose` when the next step also returns a future; the public future must not complete prematurely.
10. **Do not extrapolate success across boundaries:** mocks do not prove that an out-of-process transaction, message broker, file system, or HTTP downstream processed the work.

## 19. Self-Check Questions

**Question 1.** `verify(transport).sendAsync("a@b.com", "Hi")` PASSES. Can you conclude the transport finished sending?

**Answer:** No. It only confirms the invocation on the mock. You need to observe the future/ack per the contract; for real external systems, appropriate integration/contract tests are required.

**Question 2.** Why is using `new CompletableFuture<>()` in a test more useful than `completedFuture(...)` when testing ordering?

**Answer:** The test keeps the future pending, can assert that callbacks/audits have not run yet, and then calls `complete(...)` and asserts post-completion behavior at a deterministic point.

**Question 3.** Does `isDone()` returning `true` mean the future succeeded?

**Answer:** No. The future could have ended with an exception or cancellation. `join()`, `get()`, and error checks distinguish the states.

**Question 4.** Why does `QueuedExecutor` make tests less flaky?

**Answer:** It holds jobs in a queue and only runs them when the test calls `runNext()`. The test controls the not-run/already-run milestones without depending on OS scheduling.

**Question 5.** A service calls `executor.execute(...)` and immediately returns `completedFuture(null)`. When is that wrong?

**Answer:** It is wrong if the API promises that the future completes **only when the work inside the task is finished**. This future only indicates queuing, and does not reflect task errors or actual completion.

**Question 6.** Does `verify(mock, timeout(500))` prove the entire pipeline succeeded?

**Answer:** No. It only waits for a matching invocation to appear; it does not necessarily wait for all futures, callbacks, or out-of-process side effects to finish.

**Question 7.** When a `thenApply` callback returns a future from another operation, what problem can arise?

**Answer:** It can create a nested future, causing the outer future to complete before the inner work finishes. Normally `thenCompose` is used so the public result waits for the subsequent operation too.

**Question 8.** Why might a static mock opened on the JUnit thread not affect code running on a worker thread?

**Answer:** Mockito scoped static mocks are bound to the thread that created the scope and do not automatically propagate to worker threads. Injecting controllable dependencies is usually a better fit for asynchronous code.

### Key Takeaways

- **API invoked**, **work queued/started**, and **work completed** are distinct milestones.
- `verify(mock)` verifies **interactions**; the SUT's `CompletableFuture` represents **completion per the stage contract**.
- A done future can still be **failed or cancelled**; assert on the result/error, not on `isDone()` alone.
- Use **test-controlled pending futures** and **queued fake executors** to test ordering without `Thread.sleep`.
- `verify(timeout(...))` is no substitute for awaiting completion; tests using real threads need reasonable timeouts and cleanup.
- Keep the SUT real, mock/fake only dependencies, and assert **outputs plus meaningful side effects** without forcing every internal step into verification.
- A Mockito test does not prove an out-of-process HTTP endpoint, broker, or database succeeded; add integration tests at the right boundary when needed.
