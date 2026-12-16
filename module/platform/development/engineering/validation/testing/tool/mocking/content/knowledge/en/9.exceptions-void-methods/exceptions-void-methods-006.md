# `doAnswer` to Simulate Side Effects of `void` Methods

A Java method returning `void` does not return a result directly to the caller, yet it can still produce **side effects**: publishing an event, writing data into a passed-in object, updating state, or invoking a callback. When writing unit tests with Mockito, we need to distinguish two needs: **verifying that a call occurred** and **simulating a dependency's side effect so the code under test continues running along the scenario**.

On a regular mock, an unstubbed `void` method does not execute real behavior by default. When you only need to check that a service sent a notification, `verify` and occasionally `ArgumentCaptor` may be enough. However, if the service must receive a callback, read content written by the dependency into a `Writer`, or react to state mutated by the dependency, we can use **`doAnswer`** to supply intentional behavior.

This lesson belongs to the **Exceptions and `void` Methods** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will practice with Java, JUnit 5, and Mockito; choose properly between `doAnswer`, `doNothing`, `doThrow`, and `verify`; understand how to use argument matchers; and avoid writing tests tightly coupled to internal implementation during refactoring.

## 1. What Does `void` on a Mock Do by Default?

Suppose the system has an event publishing port:

```java
interface EventPublisher {
    void publish(DomainEvent event);
}

record DomainEvent(String orderId, String type) {}
```

With Mockito:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

EventPublisher publisher = mock(EventPublisher.class);

publisher.publish(new DomainEvent("O-42", "ORDER_PAID"));
verify(publisher).publish(new DomainEvent("O-42", "ORDER_PAID"));
```

The mock **records** the call for `verify(...)` to check, yet it does not send a real event to a message broker. There is no need to declare `doNothing()` just to disable a `void` method on a regular mock.

Moreover, value-return stubbing syntax cannot be used for `void` methods:

```java
// Wrong: publish(...) has type void so it cannot be used as an expression for when(...).
// when(publisher.publish(event)).thenReturn(...);
```

Mockito provides the `do...().when(mock).voidMethod(...)` API group, including `doNothing`, `doThrow`, and `doAnswer`. Among them, `doAnswer` lets you define **custom behavior when the method is called**.

## 2. How `doAnswer` Works: Behavior That Runs When the Dependency Is Called

Syntax:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;

doAnswer(invocation -> {
    DomainEvent event = invocation.getArgument(0, DomainEvent.class);
    System.out.println("Test publisher received: " + event);
    return null;
}).when(publisher).publish(any(DomainEvent.class));
```

Reading left to right:

1. `doAnswer(...)` registers an `Answer`, i.e., a handler block for the mocked call.
2. `when(publisher).publish(...)` specifies the mock and method to apply it to.
3. `any(DomainEvent.class)` allows `publish` calls with a non-null `DomainEvent` object to match the stub.
4. When **the code under test calls** `publisher.publish(event)`, Mockito runs the lambda inside `doAnswer`.
5. `invocation.getArgument(0, DomainEvent.class)` retrieves the first argument (0-based index) with the expected type.
6. Because `publish` returns `void`, the lambda ends with **`return null;`**.

Note: `doAnswer` **does not execute the lambda immediately when declaring the stub**. The behavior inside only runs when a matching call occurs later. If no call happens, recording into a list, invoking a callback, or mutating state inside the lambda does not occur.

```mermaid
flowchart TD
    A["Declare doAnswer(...).when(mock).voidMethod(matcher)"] --> B["Call method of service under test"]
    B --> C{"Does service call voidMethod with matching arguments?"}
    C -- "No" --> D["Do not run Answer"]
    C -- "Yes" --> E["Mockito creates InvocationOnMock"]
    E --> F["Answer reads arguments, simulates side effect"]
    F --> G["return null for void"]
    G --> H["Service continues executing"]
```

### Reading information from `InvocationOnMock`

The `invocation` object inside the lambda typically provides the following capabilities:

| API | Meaning |
| --- | --- |
| `getArgument(0)` | Returns the first argument; Java can infer the type from the receiving variable |
| `getArgument(0, DomainEvent.class)` | Returns the first argument typed as `DomainEvent` |
| `getArguments()` | Gets the array of arguments for the call |
| `getMock()` | Inspects the mock object receiving the call |
| `getMethod()` | Inspects reflection metadata of the called method |
| `callRealMethod()` | Invokes the real method if the mock/spy and configuration allow it; use great caution regarding side effects |

Most unit tests only need `getArgument(...)`. Do not rely on method names, class names, or reflection details inside `Answer` when a matcher and a couple of arguments are enough to describe the scenario.

## 3. Example 1: Simulating Recording Events in Memory

Suppose a service publishes an event after processing an order. We want to verify that the event was "sent" to a fake publisher, **without needing a real message broker**.

Business code (uses `record`, suitable for Java 16+; the example uses Java 17):

```java
import java.util.Objects;

interface EventPublisher {
    void publish(DomainEvent event);
}

record DomainEvent(String orderId, String type) {}

final class OrderService {
    private final EventPublisher publisher;

    OrderService(EventPublisher publisher) {
        this.publisher = Objects.requireNonNull(publisher);
    }

    void markPaid(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must have a value");
        }
        publisher.publish(new DomainEvent(orderId, "ORDER_PAID"));
    }
}
```

Test using `doAnswer` to record the event into a list owned by the test:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class OrderServiceTest {
    @Test
    void publishesPaidEventIntoFakeCollector() {
        EventPublisher publisher = mock(EventPublisher.class);
        List<DomainEvent> published = new ArrayList<>();

        doAnswer(invocation -> {
            DomainEvent event =
                invocation.getArgument(0, DomainEvent.class);
            published.add(event);
            return null;
        }).when(publisher).publish(any(DomainEvent.class));

        OrderService service = new OrderService(publisher);
        service.markPaid("O-42");

        assertEquals(
            List.of(new DomainEvent("O-42", "ORDER_PAID")),
            published
        );
    }
}
```

What is checked here is **the side effect simulated by the mock**: when the service calls the publisher, a `DomainEvent` object is added to the list. The test uses no network, database, or queue system. The collection is created fresh inside the test, avoiding `static` state that could leak between tests.

The `doAnswer` block only needs minimal behavior: placing the received argument into the list. Do not copy all the real event-publishing logic, retry logic, or message broker serialization into the lambda, because then the test may end up testing only the simulation you wrote yourself.

**Why didn't we add `verify(publisher).publish(...)` to this test?** The assertion on `published` already proves that the corresponding call produced the expected side effect. An extra verification of the exact same detail is usually redundant. Only add it if the call count or delivery mechanism is an independent requirement.

## 4. When You Only Need to Inspect the Call: `verify` and `ArgumentCaptor` Are Simpler

With the same `OrderService`, if you do not need to mutate any state for the code under test to keep running and only want to inspect the event passed to the publisher, you usually **do not need `doAnswer`**:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderServiceCaptorTest {
    @Test
    void sendsDomainEventWithExpectedFields() {
        EventPublisher publisher = mock(EventPublisher.class);
        OrderService service = new OrderService(publisher);

        service.markPaid("O-42");

        ArgumentCaptor<DomainEvent> captor =
            ArgumentCaptor.forClass(DomainEvent.class);
        verify(publisher).publish(captor.capture());

        assertEquals("O-42", captor.getValue().orderId());
        assertEquals("ORDER_PAID", captor.getValue().type());
    }
}
```

`ArgumentCaptor` collects arguments from the recorded interaction history, whereas `doAnswer` executes custom behavior **immediately when the call occurs**. When you only want to check the argument, `verify(publisher).publish(new DomainEvent(...))` is even shorter if the data type supports proper value equality, such as a `record`.

| What needs to be tested? | Appropriate tool |
| --- | --- |
| Only need to verify a `void` method was called with the right data | `verify(...)`; add `ArgumentCaptor` if the argument is complex |
| Need to simulate a `void` method doing nothing | Regular mocks already do this; `doNothing()` is mainly useful in special cases |
| Need to simulate a `void` method always throwing an error | `doThrow(...)` |
| Need to update state or invoke a callback when a `void` method is called | `doAnswer(...)` |
| Need a collaborator with complex state and rules | Consider a small **fake**, easier to understand than a long lambda |

## 5. Example 2: Simulating a Callback from a `void`-Returning API

Some APIs send a request and then report the result via a callback instead of returning directly. To unit test the orchestrating class, we can use `doAnswer` to invoke the callback as if the dependency reported success or failure.

Business code:

```java
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;

interface MailTransport {
    void send(String recipient, String subject, Consumer<Boolean> onComplete);
}

final class WelcomeService {
    private final MailTransport transport;

    WelcomeService(MailTransport transport) {
        this.transport = transport;
    }

    CompletableFuture<Boolean> sendWelcome(String email) {
        CompletableFuture<Boolean> result = new CompletableFuture<>();
        transport.send(email, "Welcome", result::complete);
        return result;
    }
}
```

### 5.1. Invoking the callback immediately

```java
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class WelcomeServiceTest {
    @Test
    void completesResultWhenTransportReportsSuccess() {
        MailTransport transport = mock(MailTransport.class);

        doAnswer(invocation -> {
            Consumer<Boolean> onComplete = invocation.getArgument(2);
            onComplete.accept(true);
            return null;
        }).when(transport).send(
            eq("dev@example.test"),
            eq("Welcome"),
            any()
        );

        WelcomeService service = new WelcomeService(transport);
        CompletableFuture<Boolean> result =
            service.sendWelcome("dev@example.test");

        assertTrue(result.isDone());
        assertTrue(result.join());
    }
}
```

`invocation.getArgument(2)` retrieves the callback at the third position. `onComplete.accept(true)` simulates a success result; thereupon the service's `CompletableFuture` completes. This is a side effect genuinely needed for **the execution flow of the class under test**. A default do-nothing `void` mock would not trigger the callback, leaving the future incomplete.

The example above simulates a **synchronous** callback right inside the `send(...)` call. It verifies how the service converts the callback result into a future; **it does not prove the correctness of real multithreaded execution**.

### 5.2. Explicitly controlling callback timing

If you want to prove that the service is not yet complete before receiving the callback, you can **capture the callback and invoke it from the test itself**, without needing `Thread.sleep` or spawning a background thread:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class WelcomeServiceDeferredTest {
    @Test
    void waitsForCallbackAndThenExposesFailure() {
        MailTransport transport = mock(MailTransport.class);
        AtomicReference<Consumer<Boolean>> callbackRef =
            new AtomicReference<>();

        doAnswer(invocation -> {
            callbackRef.set(invocation.getArgument(2));
            return null;
        }).when(transport).send(anyString(), anyString(), any());

        CompletableFuture<Boolean> result =
            new WelcomeService(transport).sendWelcome("dev@example.test");

        assertFalse(result.isDone());
        assertNotNull(callbackRef.get());

        callbackRef.get().accept(false);

        assertTrue(result.isDone());
        assertFalse(result.join());
    }
}
```

This is *deterministic* testing: the test controls when the callback fires. It does not replace integration tests that verify networking, thread-safety, or race conditions of a real transport. When business code uses timeouts, cancellation, or executors, separate scenarios are needed rather than assuming every callback fires immediately.

## 6. Example 3: Simulating Writing to a Caller-Supplied `Writer`

A dependency may have a `void` return type yet produce data through a mutable argument. For instance, a report formatter writes content into a `Writer`; the service wants to retrieve the text after the dependency finishes.

```java
import java.io.IOException;
import java.io.StringWriter;
import java.io.Writer;

interface ReportFormatter {
    void write(String orderId, Writer target) throws IOException;
}

final class GenerateReportService {
    private final ReportFormatter formatter;

    GenerateReportService(ReportFormatter formatter) {
        this.formatter = formatter;
    }

    String generate(String orderId) throws IOException {
        StringWriter output = new StringWriter();
        formatter.write(orderId, output);
        return output.toString();
    }
}
```

Test simulating writing into the `Writer` argument:

```java
import java.io.IOException;
import java.io.Writer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class GenerateReportServiceTest {
    @Test
    void returnsContentWrittenByFormatter() throws IOException {
        ReportFormatter formatter = mock(ReportFormatter.class);

        doAnswer(invocation -> {
            String orderId = invocation.getArgument(0);
            Writer target = invocation.getArgument(1);
            target.write("ORDER:" + orderId);
            return null;
        }).when(formatter).write(eq("O-42"), any(Writer.class));

        GenerateReportService service = new GenerateReportService(formatter);

        assertEquals("ORDER:O-42", service.generate("O-42"));
    }
}
```

The mock simulates a minimal part of the formatter's contract: taking an order ID and writing data into the caller-supplied object. The test verifies that `GenerateReportService` returns the content supplied by the formatter, without needing to write a real file.

**Limitation:** if the goal is to test *actual report formatting*, test the real `ReportFormatter` implementation with a `StringWriter`, rather than rewriting the formatting algorithm inside `doAnswer` and asserting that real formatting works. A stub should only stand in for the data or side effect the test requires.

The `ReportFormatter.write(...)` method declares `throws IOException`, so the test also declares `throws IOException`. Inside a Mockito lambda, `Answer` is allowed to throw exceptions; for checked exceptions, make sure the exception type conforms to the contract of the method being stubbed. Do not arbitrarily throw checked exceptions not declared by the method.

## 7. Simulating Exceptions with `doAnswer` and When to Use `doThrow`

`doAnswer` can throw an exception to simulate an error conditional on arguments:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

EventPublisher publisher = mock(EventPublisher.class);

doAnswer(invocation -> {
    DomainEvent event = invocation.getArgument(0);
    if ("BLOCKED".equals(event.orderId())) {
        throw new IllegalStateException("Cannot publish event");
    }
    return null;
}).when(publisher).publish(any(DomainEvent.class));
```

If `publisher.publish(new DomainEvent("BLOCKED", "ORDER_PAID"))` is called, the mock throws `IllegalStateException`. For the code under test, this error will propagate if the business code does not catch or handle it. In tests, use `assertThrows(...)` to check when an error is the expected behavior.

However, if **every matching call must throw the same error**, `doThrow` is more concise:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Cannot publish event"))
    .when(publisher).publish(any(DomainEvent.class));
```

Do not use `doAnswer` merely to replace `doThrow` with a long unconditional lambda. Conversely, when a `void` method both updates an output object and signals errors in specific situations, `doAnswer` can help express the scenario in one place.

## 8. `doAnswer` with a Spy: Avoiding Unwanted Real Behavior

With a `spy`, unstubbed methods usually execute the real implementation. This differs from a regular mock: a `spy.send(...)` might actually write a file or call a service if the spied object does so.

During stub setup, use the `doAnswer(...).when(spy).send(...)` form to intercept the call used to specify the method, without running the real method **right during setup**:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.spy;

class InMemoryNotifier {
    private final List<String> sent = new ArrayList<>();

    void send(String message) {
        sent.add(message);
    }

    List<String> sentMessages() {
        return List.copyOf(sent);
    }
}

class InMemoryNotifierTest {
    @Test
    void interceptsSelectedCallsButKeepsOtherRealBehavior() {
        InMemoryNotifier notifier = spy(new InMemoryNotifier());

        doAnswer(invocation -> {
            String message = invocation.getArgument(0);
            if (message.startsWith("DRY-RUN:")) {
                return null; // Suppress sending for this prefix.
            }
            return invocation.callRealMethod(); // Deliberately invoke real behavior.
        }).when(notifier).send(anyString());

        notifier.send("DRY-RUN:test");
        notifier.send("SENT:hello");

        assertEquals(List.of("SENT:hello"), notifier.sentMessages());
    }
}
```

The snippet above illustrates the syntax within a test along with the required static imports. `invocation.callRealMethod()` is invoked **deliberately** for the allowed branch; it can cause real side effects and should not be overused. For I/O or external APIs, prefer mocking at dependency boundaries rather than spying and invoking real methods unpredictably.

`doAnswer` only intercepts calls **matching the declared stubbing**. Another call on the spy that does not match the matcher can still run the real implementation.

## 9. Common Mistakes When Simulating Side Effects

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| Forgetting `return null;` in a lambda for a `void` method | Lambda does not satisfy the `Answer` contract or misconfigures | Always return `null` after completing custom work |
| Thinking `doAnswer` runs immediately at setup | Expecting list/callback changes before the service calls the mock | Only assert side effects after calling the method under test |
| Not checking matcher conditions | Real call misses the stub, callback never runs | Review `eq`, `any`, and parameter types; use matchers for all arguments once one is used |
| Using `doAnswer` just to count calls | Verbose and hard-to-read tests | Use `verify(mock, times(n))` when call count is a real requirement |
| Using `doAnswer` just to inspect argument contents | Adds unnecessary mutable state in the test | Use `ArgumentCaptor` inside `verify` |
| Rebuilding a whole external service implementation in `Answer` | Test depends on a complex, hard-to-maintain simulation | Simulate only minimal side effects or build a fake with a clear contract |
| Sharing `static` state across tests | Tests interfere with each other, especially in parallel runs | Have each test create a fresh collection or callback holder |
| Triggering a callback then `Thread.sleep(...)` for a fixed duration | Tests become flaky due to environment timing | Use `CompletableFuture`, a latch, or invoke the callback directly from the test per scenario |
| Using `doAnswer` to mask Byte Buddy/mock-maker errors | Mock creation issue remains unresolved | Diagnose dependencies and Mockito setup first |
| Verifying every internal call after using `doAnswer` | Tests break easily on behavior-preserving refactors | Only assert outcomes and verify contract-level interactions |

### Note on matchers and `null`

`any(DomainEvent.class)` in modern Mockito matches non-null `DomainEvent` arguments. If you need to simulate a `null` case, use an appropriate matcher such as `isNull()`. When a call has multiple parameters and uses a matcher for at least one parameter, use matchers for **all** parameters in the same call, e.g., `send(eq("dev@example.test"), eq("Welcome"), any())`.

### Note on synchronization and threads

By default, the `Answer` body executes in the context of the call to the mock. If the code under test calls the mock from another thread, the lambda can also run on that thread; do not assume ordinary collections in a test are safe when modified concurrently by multiple threads. In the single-threaded tests above, `ArrayList` and `AtomicReference` are used within their specific illustrative scope. When testing real concurrency, design proper synchronization, waiting, and verification mechanisms instead of relying on `Thread.sleep` as the primary approach.

## 10. Decision Workflow for Choosing a Tool for `void` Methods

When a dependency has a `void` method, you can decide in order:

1. **Does a real side effect need to be simulated for the service to continue running?** If not, a default mock is already enough to isolate the dependency.
2. **Do you only need to verify the method received the right data?** Use `verify`; if the argument is a complex object, consider `ArgumentCaptor`.
3. **Do you need to mutate a passed-in object or trigger a callback?** Use `doAnswer`, with a short lambda and `return null;`.
4. **Do you need to simulate an error?** If fixed, use `doThrow`; if dependent on arguments or state, `doAnswer` can be used.
5. **Are you using a spy?** Ensure unstubbed calls do not accidentally perform real I/O; consider replacing the spy with a mock at the proper boundary.
6. **Are there multiple phases, retries, or complex state?** A simple fake and contract-level tests may be clearer than nested conditional lambdas.
7. **Will the assertions survive refactoring?** Favor observable behavior and boundary data; do not tie tests to internal call order or step counts not required by the spec.

### Self-Check

**Question 1.** With `@Mock EventPublisher publisher`, do you need `doNothing` before calling `publisher.publish(event)` to prevent sending to a real broker?

**Answer:** No. Unstubbed `void` methods on a regular mock do not run real implementations by default. `verify` can check that the call happened.

**Question 2.** Why hasn't a lambda inside `doAnswer` added an element to a `List` right after the test finishes running the stubbing snippet?

**Answer:** `doAnswer` only registers behavior; the lambda executes later when a call to the mock matches the stubbing.

**Question 3.** Given `void send(String, Consumer<Boolean>)`, how do you simulate the callback reporting success?

**Answer:** Use `doAnswer`, retrieve the callback argument with `invocation.getArgument(1)`, call `accept(true)`, and then `return null;`.

**Question 4.** If you only need to know that the service passed a `DomainEvent` with the exact `orderId`, is `doAnswer` mandatory?

**Answer:** No. `verify` combined with `ArgumentCaptor<DomainEvent>` or direct comparison with an object having proper `equals` is usually simpler.

**Question 5.** Why can writing an `Answer` that reimplements an external service's billing or retry algorithm be a bad idea?

**Answer:** The test ends up depending on a complex simulated implementation authored by the test itself, does not guarantee the real implementation behaves the same way, and breaks easily when code changes. Only simulate the minimal side effect the scenario needs.

**Key takeaway:** `doAnswer(...).when(mock).voidMethod(...)` is used to **simulate side effects when a `void` call actually occurs**: recording into memory, mutating arguments, triggering callbacks, or throwing conditional errors. If you only need to verify a call, use `verify`/`ArgumentCaptor`; if you only want to throw a fixed error, use `doThrow`. Choosing the smallest tool sufficient to prove the requirement keeps Mockito unit tests clear, isolated, and resilient during refactoring.
