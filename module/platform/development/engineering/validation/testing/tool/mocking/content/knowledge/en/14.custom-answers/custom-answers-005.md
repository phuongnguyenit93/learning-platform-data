# answersWithDelay and the Limits of Simulated Latency

In Java unit tests, there are times when we want a collaborator to respond slowly: a mocked HTTP gateway returning a value after a few tens of milliseconds, a risk-checking system taking time to process, or a `void` operation responding late. Mockito provides `AdditionalAnswers.answersWithDelay(...)` to wrap a **custom Answer** with a wait duration before replying.

However, **simulated delay is not equivalent to network simulation or timeout testing**. `answersWithDelay` slows down the mock call; it does not automatically create asynchronous threads, deadlines, cancellation mechanisms, or retries. If overused, unit tests become slow and *flaky* because they depend on clocks and thread scheduling.

This lesson belongs to the **Custom Answers** chapter, in the module practicing Mockito and test doubles to isolate Java dependencies. The goal is to use `thenAnswer` correctly, know the limits of delay, choose mocks/spies/fakes appropriately, and keep tests focused on business behavior rather than brittle timing assertions.

## 1. API Signature and Correct Interpretation

Mockito declares the static method in `org.mockito.AdditionalAnswers`:

~~~java
public static <T> Answer<T> answersWithDelay(
    long sleepyTime,
    Answer<T> answer
);
~~~

- `sleepyTime` is the number of **milliseconds** to wait before the delegated Answer produces a result.
- `answer` is an `org.mockito.stubbing.Answer<T>`, which can be written as a lambda, read arguments from `InvocationOnMock`, return a value of type `T`, or throw an exception.
- The return value of `answersWithDelay` is still an **`Answer<T>`**, not data of type `T`. We pass it to `thenAnswer(...)` or another stubbing API that accepts an Answer.

Short example:

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface GreetingPort {
    String greeting(String userId);
}

GreetingPort greetings = mock(GreetingPort.class);

when(greetings.greeting("U-7")).thenAnswer(
    answersWithDelay(40L, invocation -> "Hello!")
);

String value = greetings.greeting("U-7"); // "Hello!"
~~~

At the declaration step `when(...).thenAnswer(...)`, Mockito only **registers the stubbing rule**. The wait occurs when a call to `greetings.greeting("U-7")` actually matches and executes on the mock. Calls with a different ID do not automatically receive the same delayed answer unless a corresponding matcher or stubbing exists.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real SUT
    participant M as Mockito mock
    participant A as Delayed Answer
    T->>M: when(...).thenAnswer(answersWithDelay(...))
    Note over M: Register stub, does not wait yet
    T->>S: Invoke behavior
    S->>M: method(args)
    M->>A: Call matches
    Note over A: Wait requested milliseconds
    A-->>M: Value or exception
    M-->>S: Complete call
    S-->>T: Business result
~~~

When only a constant is needed, `thenReturn(value)` is more concise. When a response computed from arguments is needed, `thenAnswer(...)` without delay is enough. Only add `answersWithDelay` when **dependency slowness** is part of the scenario you need to demonstrate or diagnose.

## 2. Sample Service: Risk Check Through an External Gateway

Suppose `RiskDecisionService` fetches a result from `RiskPort`, then decides to approve, reject, or report the service as unavailable. In production, `RiskPort` might be an HTTP adapter; in unit tests, it is a Mockito mock.

~~~java
import java.util.Objects;

enum RiskLevel {
    LOW, HIGH
}

interface RiskPort {
    RiskLevel check(String requestId);
}

enum DecisionStatus {
    APPROVED, REJECTED, UNAVAILABLE
}

record RiskDecision(String requestId, DecisionStatus status) {}

final class RiskGatewayUnavailableException extends RuntimeException {
    RiskGatewayUnavailableException(String message) {
        super(message);
    }
}

final class RiskDecisionService {
    private final RiskPort risk;

    RiskDecisionService(RiskPort risk) {
        this.risk = Objects.requireNonNull(risk);
    }

    RiskDecision decide(String requestId) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid requestId");
        }

        try {
            RiskLevel level = Objects.requireNonNull(
                risk.check(requestId), "RiskPort returned null"
            );
            return new RiskDecision(
                requestId,
                level == RiskLevel.LOW
                    ? DecisionStatus.APPROVED
                    : DecisionStatus.REJECTED
            );
        } catch (RiskGatewayUnavailableException error) {
            return new RiskDecision(
                requestId, DecisionStatus.UNAVAILABLE
            );
        }
    }
}
~~~

This is the **real SUT logic**: `LOW` → `APPROVED`, `HIGH` → `REJECTED`, and transient exception → `UNAVAILABLE`. The service does not yet have its own deadline or timeout. Therefore, a slow mock only makes it wait longer rather than forcing it to reject the request after a limit.

~~~mermaid
flowchart LR
    J["JUnit Jupiter"] --> S["RiskDecisionService<br/>Real SUT"]
    S --> R["RiskPort<br/>Mockito mock"]
    R --> A["answersWithDelay<br/>Custom Answer"]
    R -. "replaces gateway" .-> E["Real Risk API / HTTP"]
    A --> O["RiskLevel or exception"]
    O --> S
~~~

## 3. Happy-Path Test: Short Delay, Assertions Focused on Results

With JUnit Jupiter and `MockitoExtension`, create a mock for `RiskPort` and pass it directly into the SUT:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RiskDecisionServiceDelayedAnswerTest {
    @Mock RiskPort risk;

    @Test
    void slowButValidResponseStillApproves() {
        // Given: gateway returns LOW after a short wait.
        when(risk.check("REQ-17")).thenAnswer(
            answersWithDelay(40L, invocation -> RiskLevel.LOW)
        );
        RiskDecisionService service = new RiskDecisionService(risk);

        // When: run the real service.
        RiskDecision actual = service.decide("REQ-17");

        // Then: check business outcome.
        assertEquals(
            new RiskDecision("REQ-17", DecisionStatus.APPROVED),
            actual
        );

        // Only needed if verifying the exact requestId is a separate requirement.
        verify(risk).check("REQ-17");
    }
}
~~~

Meaning of the test: when the collaborator eventually returns `LOW`, the service decides `APPROVED`. It **does not prove** that real HTTP has `40 ms` latency, does not measure an SLA, and does not prove a timeout mechanism.

A few principles:

- `40L` is an illustrative **40 milliseconds**, not an optimal duration for every test.
- `thenAnswer(answersWithDelay(...))` is right because `thenAnswer` accepts `Answer<T>`. `thenReturn(answersWithDelay(...))` is wrong because `thenReturn` expects a `RiskLevel`.
- Mockito applies the stub only to **the right mock, method, and matching arguments**.
- Do not measure `System.currentTimeMillis()` and assert exactly `40 ms`. Tight timing assertions depend on CPU, GC, scheduler, and CI.

In unit tests that only care about the service's decision, replacing the delayed answer with `thenReturn(RiskLevel.LOW)` will be faster and less risky.

## 4. Customizing the Answer by Arguments, Not Just Returning a Constant

The delegate inside `answersWithDelay` can read parameters via `InvocationOnMock`:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.when;

when(risk.check(anyString())).thenAnswer(
    answersWithDelay(25L, invocation -> {
        String requestId = invocation.getArgument(0, String.class);
        return requestId.startsWith("HIGH-")
            ? RiskLevel.HIGH
            : RiskLevel.LOW;
    })
);
~~~

If the SUT calls with `"HIGH-18"`, the Answer returns `HIGH`; with `"REQ-17"`, it returns `LOW`. This is an example of an Answer that **decides its response based on actual arguments** and adds a delay before delivering the result.

Note that `anyString()` is a Mockito matcher, not a request ID generator. `anyString()` typically matches only **non-null** strings; the data passed into the SUT must still be a real string. If the exact ID is important to prove, use the literal stub `"REQ-17"` instead of a broad matcher so routing bugs are not hidden.

Comparing three stubbing styles:

| Need | Syntax | Actually waits? |
| --- | --- | --- |
| Fixed value | `thenReturn(RiskLevel.LOW)` | No. |
| Value computed from arguments | `thenAnswer(invocation -> ...)` | No, unless the callback waits itself. |
| Value computed from arguments **and waits** | `thenAnswer(answersWithDelay(ms, invocation -> ...))` | Yes, when the call matches. |

Choose **the simplest option that meets the exact goal** instead of always creating a custom Answer for cases that only need a constant.

## 5. Simulating Delayed Errors

A gateway does not always return a result; sometimes it waits a while and then reports an error. An `Answer` can throw an appropriate exception:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.when;

// This snippet sits inside a test method that has @Mock RiskPort risk.
when(risk.check("REQ-18")).thenAnswer(
    answersWithDelay(30L, invocation -> {
        throw new RiskGatewayUnavailableException("Risk API unavailable");
    })
);

RiskDecision actual =
    new RiskDecisionService(risk).decide("REQ-18");

assertEquals(
    new RiskDecision("REQ-18", DecisionStatus.UNAVAILABLE),
    actual
);
~~~

The service catches `RiskGatewayUnavailableException`, so the expected result is `UNAVAILABLE`, **not** `assertThrows` at the service level. Only use `assertThrows(...)` if the service's requirement is to propagate the exception.

If you only want to test the error-handling policy without waiting:

~~~java
when(risk.check("REQ-18")).thenThrow(
    new RiskGatewayUnavailableException("Risk API unavailable")
);
~~~

Both stubs simulate an error. Neither proves that a real network timed out, dropped connections, or retried successfully. The only difference is that the first version introduces a **wall-clock delay** into the mock call path.

## 6. For void Methods, Use doAnswer Instead of when

Java does not allow writing `when(audit.record(...)).thenAnswer(...)` when `record` returns `void` because a `void` method call has no value. With a `void` mock, `doAnswer(...)` can be used to add a wait:

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

interface AuditPort {
    void record(String requestId);
}

AuditPort audit = mock(AuditPort.class);

doAnswer(
    answersWithDelay(20L, invocation -> null)
).when(audit).record("REQ-17");

audit.record("REQ-17");
verify(audit).record("REQ-17");
~~~

The lambda returns `null` because a `void` method has no result data. This is **stubbing**, not verification; `verify` is a separate step. On an ordinary `void` mock, leaving it unstubbed already runs no real effects. Therefore, only use delay when there is a specific testing reason.

With a **spy**, `doAnswer(...).when(spy).method(...)` also prevents invoking the real method during setup. However, calls that do not match the stub can still run real code, so spies are not absolute I/O isolation. If you need to avoid HTTP, databases, or filesystems in unit tests, prefer mocking a small interface.

## 7. Delayed Answers Block the Call; They Do Not Create Asynchrony

This is the most important limitation. With a synchronous call:

~~~java
RiskLevel level = risk.check("REQ-17");
~~~

the thread calling `risk.check(...)` must wait until the delayed answer finishes before continuing logic that depends on `level`. `answersWithDelay` **does not run the Answer on a separate thread**, does not create a pending `CompletableFuture`, and does not automatically install a timeout for `RiskDecisionService`.

Be especially careful with APIs that return futures:

~~~java
import java.util.concurrent.CompletableFuture;

interface AsyncRiskPort {
    CompletableFuture<RiskLevel> checkAsync(String requestId);
}

// Assumes asyncPort is a Mockito mock.
when(asyncPort.checkAsync("REQ-17")).thenAnswer(
    answersWithDelay(
        100L,
        invocation -> CompletableFuture.completedFuture(RiskLevel.LOW)
    )
);
~~~

This snippet waits **before `checkAsync(...)` returns the future object**. Then the returned future is already completed. It does not simulate a scenario where the service receives a future **immediately** and its callback triggers `100 ms` later.

| Scenario | What `answersWithDelay` can do | What is not guaranteed |
| --- | --- | --- |
| Synchronous gateway responds slowly | Blocks the mock call before the Answer returns a result. | Does not accurately match network latency or socket I/O. |
| Synchronous gateway throws an error slowly | Blocks, then runs the Answer throwing the exception. | Does not reproduce real request timeout/cancellation mechanisms. |
| Gateway returns `CompletableFuture<T>` | Can delay **when the future is returned**. | Does not delay **when the future completes**. |
| Multi-threaded execution flow | Can affect whichever thread calls the mock. | Not a synchronization, thread-coordination, or race-prevention tool. |

If the SUT has no timeout mechanism, a delayed Answer cannot make it return `TIMEOUT`. It only makes the service wait longer for its dependency.

## 8. Stable Async Testing Using Controllable Futures

When testing a *pending → completed* transition, use an **incomplete** `CompletableFuture` and explicitly decide when it completes, instead of `Thread.sleep(...)`.

Example async service:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

interface AsyncRiskPort {
    CompletableFuture<RiskLevel> checkAsync(String requestId);
}

final class AsyncRiskDecisionService {
    private final AsyncRiskPort port;

    AsyncRiskDecisionService(AsyncRiskPort port) {
        this.port = Objects.requireNonNull(port);
    }

    CompletableFuture<RiskDecision> decideAsync(String requestId) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid requestId");
        }
        return port.checkAsync(requestId).thenApply(level ->
            new RiskDecision(
                requestId,
                level == RiskLevel.LOW
                    ? DecisionStatus.APPROVED
                    : DecisionStatus.REJECTED
            )
        );
    }
}
~~~

Unit test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class AsyncRiskDecisionServiceTest {
    @Test
    void producesResultOnlyWhenFutureCompletes() {
        AsyncRiskPort port = mock(AsyncRiskPort.class);
        CompletableFuture<RiskLevel> pending =
            new CompletableFuture<>();

        when(port.checkAsync("REQ-19")).thenReturn(pending);

        CompletableFuture<RiskDecision> result =
            new AsyncRiskDecisionService(port).decideAsync("REQ-19");

        assertFalse(result.isDone());

        assertTrue(pending.complete(RiskLevel.LOW));

        assertEquals(
            new RiskDecision("REQ-19", DecisionStatus.APPROVED),
            result.join()
        );
    }
}
~~~

This test does not sleep, does not depend on CPU speed, and still proves the result only arrives after the collaborator completes. To test the error branch, you can use `pending.completeExceptionally(error)` and assert the error behavior that the SUT actually defines.

For **deadlines/retries**, inject a controllable scheduler or time mechanism and simulate "due" using signals or a test clock. Note that `Clock.fixed(...)` does not automatically control time for every library: only code that **reads the injected clock** is affected. `CompletableFuture.orTimeout(...)` uses an internal scheduler, so it cannot simply be controlled by `Clock.fixed(...)` alone.

## 9. Reasons Real Delays Make Unit Tests Unreliable

### Timing Variance and Flakiness

`sleepyTime` is measured in milliseconds, yet observed time is affected by thread scheduling, GC, CPU load, JIT, and CI environments. For instance, assertions like:

~~~java
// Do not use as reliable business assertions:
// assertTrue(elapsedMillis >= 50);
// assertTrue(elapsedMillis <= 55);
~~~

can fail due to wall-clock jitter unrelated to business code. Actual duration can be **longer** than the requested wait time; a mock's sleep duration cannot serve as an SLA measurement for real HTTP.

### Increasing the Runtime of the Entire Test Suite

If 200 tests each wait `100 ms` and run sequentially, the delays alone consume around `20 seconds`. With a loop calling the same stub 10 times, every matching call can add delay. Running in parallel does not make the cost free: it still consumes resources and risks contention.

### Delays Cannot Be Treated as Timeouts

A simple service that just calls `risk.check(id)` will wait for the mock to return; delay does not force it to abort after a deadline. If the SUT has a real timeout, you must identify whether the timeout lives in the HTTP client, executor, future, scheduler, or business logic before choosing how to simulate it.

### Thread Interruption and Cleanup

Do not infer that a delayed Answer will cancel requests, close sockets, roll back databases, or handle interrupts like a production adapter. Those behaviors depend on code and libraries at each layer. A Mockito mock is only an in-JVM test double; testing real transports and resources requires corresponding integration tests.

## 10. Do Not Confuse with Mockito Timeout or JUnit Timeout

| Tool | Purpose | Difference from `answersWithDelay` |
| --- | --- | --- |
| `AdditionalAnswers.answersWithDelay(ms, answer)` | Adds an actual wait before the mock responds. | Does not create a deadline or a pending future. |
| `thenAnswer(invocation -> ...)` | Computes a response from arguments. | Does not add a delay by default. |
| `verify(mock, timeout(ms)).method(...)` | Polls until an interaction appears, useful for some async calls. | Does not slow down the method, does not enforce a timeout on the SUT. |
| JUnit's `assertTimeout(...)` | Checks whether execution time of a block exceeds a threshold. | Non-preemptive form does not interrupt code just for exceeding the limit. |
| JUnit's `assertTimeoutPreemptively(...)` | Runs code on another thread and checks timeout preemptively. | Does not simulate networking; be careful with thread-locals/transactions and external effects. |
| `CountDownLatch` or `Phaser` | Synchronizes threads via signals. | Useful for setting up races/concurrent paths without guessing sleep durations. |
| Controllable `CompletableFuture` | Creates a pending state, delivers a result or error on test command. | Usually more stable for testing async flows. |
| Injected fake `Clock`/`Scheduler` | Controls timestamps or due tasks if the architecture supports it. | Better suited for retry/backoff/deadline logic. |

`Mockito.verify(mock, timeout(200)).publish(event)` means roughly "wait up to 200 ms to see if the interaction is recorded," **not** "mock `publish` executes for at most 200 ms." Likewise, do not use `Thread.sleep(200)` as proof that a worker has definitely finished; appropriate synchronization primitives are usually much clearer.

If you need to measure real performance, take measurements across multiple samples in a controlled environment. Mockito unit tests cannot replace benchmarks or infrastructure-backed latency tests.

## 11. Mock, Spy, Fake, and Integration Tests: Choosing the Right Boundary

**Mock with custom Answer:** good when you need a specific response based on arguments, with or without delay. Do not simulate an entire remote service.

**Spy:** retains the ability to run real methods; if you need to prevent execution during setup, use `doAnswer(...).when(spy).method(...)`. For HTTP/files/databases, a spy may run real code on unstubbed calls—it is not the default isolation choice.

**Stateful fake:** good if you need to simulate multiple calls, queues, mutating data, or test-controlled futures. A fake is usually clearer than a long chain of `thenAnswer(...)` with `sleep` when stateful scenarios grow complex.

**Integration/contract test:** use a test server or appropriate test infrastructure when verifying socket timeouts, HTTP headers, real client retries, queues/brokers, or real databases. Unit tests with delay only prove that the SUT handles **a slow mock** as configured.

Placing these tools alongside your test goals helps avoid the mistake of thinking "the more the mock sleeps, the more it resembles production."

## 12. Common Error Diagnostics Table

| Symptom | Possible reason | Resolution |
| --- | --- | --- |
| Test does not appear slow | SUT is not calling the stubbed mock/method/arguments. | Check the injected mock and matchers; do not call the mock directly just to test Mockito. |
| `UnnecessaryStubbingException` | Delayed stub declared, but test did not use it. | Remove unused stub, place it in the specific test. |
| `WrongTypeOfReturnValue` | Answer returns an incompatible type. | Check `Answer<T>` and the method signature. |
| `InvalidUseOfMatchersException` | Mixed matcher with literal or matcher placed outside Mockito. | Use `eq(...)` for literal arguments when needed; place matchers only inside mock calls. |
| Returned future is already completed immediately | Delegate used `completedFuture(...)` after sleeping. | Create a pending future and `complete(...)` on test signal. |
| Test fails only on CI | Timing assertions are too tight or thread scheduling differs. | Use signals, fake clock/scheduler, or remove non-contract timing assertions. |
| Suite slows down noticeably | Many tests simulate unnecessary delays. | Use `thenReturn`/`thenAnswer` without delay for business tests. |
| SUT does not time out even though mock waits long | SUT has no timeout yet, or delay is outside deadline scope. | Test timeout design at the right layer; do not expect Mockito to create timeouts. |
| Spy runs real HTTP | Stub mismatch or remaining unblocked methods. | Prefer interface mocks; use spies carefully. |
| Test verifies every method and breaks easily | Overly coupled to implementation details. | Assert outputs and verify only contract interactions. |

## 13. Practice Exercise and Checklist

A `QuoteService` takes `QuotePort.fetch(String sku)`. The team wants to add `answersWithDelay(300L, ...)` to every unit test to "resemble the real network."

**Questions:**

1. Write a stub for `fetch("SKU-7")` returning `expectedQuote` after `30 ms`.
2. What does this scenario prove, and what does it fail to prove about transport/timeouts?
3. If `fetchAsync(...)` returns `CompletableFuture<Quote>`, simulate a *pending → complete* response without `Thread.sleep`.
4. When a test only checks the total price, is waiting `300 ms` necessary?
5. If `QuoteService` must stop waiting and return `TIMEOUT` after a deadline, what needs to change in the SUT and the test approach?

Suggested outline:

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.when;

// Assumes port is a Mockito mock and expectedQuote is real data.
when(port.fetch("SKU-7")).thenAnswer(
    answersWithDelay(30L, invocation -> expectedQuote)
);
~~~

A complete test must **call the real `QuoteService`** and assert `QuoteResult`. Do not simply call the mock and assert against the value you stubbed. For async APIs, use an incomplete `CompletableFuture<Quote>`, check its pending state, and then `complete(expectedQuote)`. For timeouts, real code needs deadline/cancellation logic and a controllable time mechanism; a delay alone does not provide a timeout policy.

**Checklist before using `answersWithDelay`:**

- Imported from `org.mockito.AdditionalAnswers`?
- Are the millisecond duration and `Answer<T>` return type valid?
- Using `thenAnswer(answersWithDelay(...))`, not confused with `thenReturn`?
- Is the stub attached to the exact instance, method, and arguments the SUT will call?
- For `void` methods, using `doAnswer(...)`?
- Is the SUT synchronous or async; are you confusing a delay in returning a future with a delay in completing a future?
- Is the delay truly necessary to verify a condition, or does it just slow down the suite?
- Have you avoided tight wall-clock assertions and scheduler-dependent tests?
- Is there real timeout/retry logic in the SUT if you intend to verify a deadline?
- Does the test assert public behavior and verify only necessary business interactions?
- Do real network/database adapters have separate integration/contract tests if needed?

**References:** [Mockito `AdditionalAnswers.answersWithDelay`](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/AdditionalAnswers.html), [JUnit Jupiter — timeout assertions](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions-timeouts), and [Java 17 `CompletableFuture`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html). Javadoc links are API references and do not imply the project's configured version or the latest release.

**Key takeaway:** `answersWithDelay(ms, answer)` helps simulate **a slow-responding synchronous mock call**. It does not replace modeling pending futures, real timeout mechanisms, or out-of-JVM performance measurements. Use delays intentionally, prefer deterministic responses when only testing business rules, and use controllable futures/schedulers when testing async flows or deadlines. That way, test doubles isolate dependencies while keeping Java unit tests fast, clear, and resilient to refactoring.