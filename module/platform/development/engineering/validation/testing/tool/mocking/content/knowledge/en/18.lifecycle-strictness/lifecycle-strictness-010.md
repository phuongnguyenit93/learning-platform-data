# Closing Resources of Spies, Static Mocks, and Construction Mocks Within Proper Scope

In Java unit tests, Mockito lets us replace dependencies with test doubles so we do not hit real databases, HTTP services, message brokers, or external systems. However, **a mock does not automatically mean a resource that needs closing**, and **closing a Mockito session does not mean closing real resources held by a spy**. In particular, `mockStatic(...)` and `mockConstruction(...)` open *invocation-interception scopes* that must be released so they do not affect other tests.

Three questions to answer before writing teardown:

1. **Which object owns the real resource?** For example, streams, sockets, files, executors, or connections used by a spied object.
2. **Which Mockito interception scope is open?** For example, `MockedStatic<T>` or `MockedConstruction<T>`.
3. **Who is responsible for closing, and when?** If the test creates the resource, the test usually must manage its lifecycle; use `try-with-resources` to guarantee closing even when an exception occurs.

This lesson belongs to the **Lifecycle and Strictness** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will use JUnit 5, Mockito, `@Spy`, `MockitoAnnotations.openMocks`, `MockedStatic`, `MockedConstruction`, and assertions on observable behavior. The goal is to isolate dependencies with mocks/stubs/fakes/spies in the right places, test interactions just enough, and keep the test suite from leaking state or turning brittle during refactoring.

## 1. Distinguishing three kinds of lifecycles

| What needs management | How is it created? | When closed? | What does `close` do? |
| --- | --- | --- | --- |
| **Real resource of a spied object** | Opened by constructor/factory of the real object, then wrapped with `spy(real)` or `@Spy` | By resource ownership: end of usage or teardown | Calls `close()`/`shutdown()` per the real object's API, avoiding double-close |
| **Mockito annotation initialization resource** | `MockitoAnnotations.openMocks(this)` returns an `AutoCloseable` | After the test finishes using initialized mocks | Releases Mockito's annotation-management state/resources; does not automatically close a spy's files/sockets |
| **Static/constructor mock scope** | `Mockito.mockStatic(Type.class)` or `Mockito.mockConstruction(Type.class)` | Immediately after the code needing interception | Unregisters the active scoped mock so subsequent calls are no longer intercepted |

An ordinary `mock(Foo.class)` **does not need** `mock.close()` merely because it is a mock. If `Foo` itself declares `AutoCloseable`, calling `close()` on the mock may simply be a call recorded by Mockito, performing no real cleanup unless configured otherwise.

Conversely:

- `spy(realResource)` can run the **real** `close()` if that method is unstubbed.
- `MockedStatic` and `MockedConstruction` are **scope objects** with their own `close()`, which must be closed on time.
- `openMocks(this)` creates an `AutoCloseable` **distinct from** business resources.

These concepts are independent: closing a scope does not auto-close a real stream; closing a real stream does not cancel an active static mock.

```mermaid
flowchart TD
    A["Test creates test double or opens resource"] --> B{"Which kind?"}
    B -- "ordinary mock/spy" --> C{"Real resource owned by test?"}
    C -- "Yes" --> D["Close per resource contract"]
    C -- "No" --> E["No separate close needed for mock"]
    B -- "openMocks(this)" --> F["Close returned AutoCloseable"]
    B -- "mockStatic / mockConstruction" --> G["Close scope via try-with-resources"]
    D --> H["Do not conflate real cleanup with Mockito cleanup"]
    F --> H
    G --> H
```

## 2. An ordinary spy has no "Mockito scope" to close

A spy is a test double that preserves real behavior for unstubbed methods. Example:

```java
import java.util.ArrayList;
import java.util.List;

class EventBuffer {
    private final List<String> events = new ArrayList<>();

    void append(String event) {
        events.add(event);
    }

    int size() {
        return events.size();
    }
}
```

Test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;

class OrdinarySpyTest {
    @Test
    void keepsRealBehaviorWithoutSpecialMockitoScope() {
        EventBuffer buffer = spy(new EventBuffer());

        buffer.append("PAID");

        assertEquals(1, buffer.size());
    }
}
```

`EventBuffer` owns no files, sockets, or other resources. There is no `MockedStatic` or `MockedConstruction` object to close. Therefore the test does not need `Mockito.reset(buffer)` or an artificial `close` call.

**Do not call `reset(spy)` to "clean up resources".** `reset` only modifies Mockito's stubbing state and interaction history; it does not close files, connections, or background tasks. Frequent resets can also mask unclear fixture/test lifecycles.

### A spy from an instance is not a forwarding proxy to the original instance

`Mockito.spy(original)` creates a spy initialized from the existing object's state, rather than automatically forwarding every call to `original` itself. For fields holding references to external resources, **the spy and original may share that resource** even though the two outer wrapper objects differ.

Consequence: if you open a resource via `original` and then create `spy(original)`, closing the resource through the spy **can** simultaneously render that resource unusable through `original`. Establish **one owner** and avoid calling `close()` haphazardly on both original and spy.

## 3. Spy of an `AutoCloseable` object: closing real resources

Suppose a real object uses a resource that must be released. To illustrate without opening external connections, we simulate closed state with an `AtomicBoolean`:

```java
import java.util.concurrent.atomic.AtomicBoolean;

class CloseableReader implements AutoCloseable {
    private final AtomicBoolean closed;

    CloseableReader(AtomicBoolean closed) {
        this.closed = closed;
    }

    String read() {
        if (closed.get()) {
            throw new IllegalStateException("Reader already closed");
        }
        return "DATA";
    }

    @Override
    public void close() {
        closed.set(true);
    }
}
```

JUnit 5 test:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.spy;

class CloseableSpyTest {
    @Test
    void closesRealResourceOwnedBySpy() {
        AtomicBoolean closed = new AtomicBoolean(false);
        CloseableReader reader = spy(new CloseableReader(closed));

        try (CloseableReader resource = reader) {
            assertEquals("DATA", resource.read());
        } // Calls spy's close(); unstubbed method runs for real.

        assertTrue(closed.get());
    }
}
```

Here `try-with-resources` manages `CloseableReader` because **that object itself implements `AutoCloseable`**, not because every spy has a scope requiring closure. `close()` executes `CloseableReader`'s real logic, so `closed` becomes `true`.

In real systems, the resource might be an `InputStream`, `Socket`, `Connection`, or an object holding them. Follow the actual closing contract: if the constructor transfers resource ownership to the object, close the object; if another layer manages the resource, avoid closing on the wrong owner.

### Be careful when stubbing a spy's close method

```java
// Can accidentally leak resources if real close() is needed:
// doNothing().when(reader).close();
```

Once stubbed like that, calling `reader.close()` is still recorded by Mockito, yet **does not execute the real closing logic**. Hence `verify(reader).close()` does not prove the resource was released. With real resources, check a reliable closed state or signal rather than only mock invocation counts.

**Rule:** if you want to test a class's logic without opening external resources, it is better to mock the dependency owning the I/O; do not spy on a real client and stub only a few methods while other real code paths remain active.

## 4. `@Spy`, `MockitoExtension`, and `openMocks`: who closes what?

Mockito supports `@Spy`, `@Mock`, and `@Captor` annotations to initialize test doubles. Two common management approaches in JUnit 5:

### Approach A: `MockitoExtension` manages annotations

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(MockitoExtension.class)
class AnnotationSpyTest {
    @Spy
    EventBuffer buffer = new EventBuffer();

    @Test
    void usesAnnotatedSpy() {
        buffer.append("CREATED");
        assertEquals(1, buffer.size());
    }
}
```

The extension manages annotation initialization lifecycle. If `buffer` holds only an in-memory list, there is no domain resource to close.

If a `@Spy` field wraps a real object with `close()`, **the extension is not a tool that automatically closes that object's files/sockets per domain contract**. The SUT or fixture needs its own closing policy in `@AfterEach`/`try-with-resources` depending on ownership.

### Approach B: `MockitoAnnotations.openMocks(this)` and `AutoCloseable`

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Spy;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.MockitoAnnotations.openMocks;

class ManualAnnotationsSpyTest {
    @Spy
    EventBuffer buffer = new EventBuffer();

    private AutoCloseable annotationResources;

    @BeforeEach
    void setUp() {
        annotationResources = openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (annotationResources != null) {
            annotationResources.close();
        }
    }

    @Test
    void usesSpyAndReleasesAnnotationResources() {
        buffer.append("APPROVED");
        assertEquals(1, buffer.size());
    }
}
```

`openMocks(this)` returns `AutoCloseable`; call `close()` to release resources managed by Mockito's annotation initialization mechanism. If your spy holds real resources, **close those resources separately** per their contract: closing `annotationResources` does not substitute for `resource.close()`.

**Do not use both `MockitoExtension` and `openMocks(this)` simultaneously to initialize the same annotations in one test class.** Duplicate initialization can create mocks/spies different from references already injected into the SUT or make teardown lifecycles confusing.

## 5. `MockedStatic<T>`: a closeable scope, not a permanent mock

Mockito provides `mockStatic(SomeType.class)` to intercept static method calls within a **bounded scope**. The result is `MockedStatic<SomeType>`, a closeable object.

In practice exercises, rather than mocking `System` or a complex core Java API, we use an application class:

```java
import java.util.UUID;

final class TrackingCodes {
    private TrackingCodes() {}

    static String next() {
        return "TRK-" + UUID.randomUUID();
    }
}

final class ShipmentService {
    String createLabel() {
        return "LABEL:" + TrackingCodes.next();
    }
}
```

If a test wants deterministic tracking codes without changing clocks/ID generators, it can mock the static method within test scope.

### Testing with `try-with-resources`

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

class ShipmentServiceStaticTest {
    @Test
    void staticMockIsClosedAtEndOfScope() {
        ShipmentService service = new ShipmentService();

        try (MockedStatic<TrackingCodes> codes =
                 mockStatic(TrackingCodes.class)) {
            codes.when(TrackingCodes::next).thenReturn("TRK-TEST");

            assertEquals("LABEL:TRK-TEST", service.createLabel());
            codes.verify(TrackingCodes::next);
        } // codes.close(): unregisters the static mock on the current thread.

        // Outside the scope, the real implementation works again.
        assertTrue(service.createLabel().startsWith("LABEL:TRK-"));
    }
}
```

Step-by-step explanation:

1. `mockStatic(TrackingCodes.class)` activates interception for static methods of `TrackingCodes` on **the thread creating the scope**.
2. `codes.when(TrackingCodes::next).thenReturn("TRK-TEST")` configures the substitute value.
3. The service runs for real, while the static call inside the service receives the stub.
4. `codes.verify(TrackingCodes::next)` checks the static invocation while the scope is active.
5. Exiting `try-with-resources`, Java automatically calls `codes.close()` **even if the block throws an exception**.
6. Once the scope is closed, subsequent calls to `TrackingCodes.next()` are no longer intercepted by this scope.

**Never leave `MockedStatic` open across multiple tests** or store it in a shared `static` field. Omitting `close()` can allow the mock to keep affecting subsequent tests running on the same test-runner thread, creating execution-order-dependent failures.

### `MockedStatic` is not a mock across all threads

In Mockito inline mocking, a static mock's scope is tied to **the thread that created the scope**. Do not assume the scope propagates to executor threads, `CompletableFuture.supplyAsync(...)`, or other worker threads.

If the SUT calls `TrackingCodes.next()` from another thread, a test using `mockStatic` on the JUnit thread may fail to intercept that call. With asynchronous processing, a better design is usually injecting a `TrackingCodeGenerator`/`Supplier<String>` into the SUT, or controlling the executor explicitly.

## 6. Closing static mocks even when tests throw exceptions

A key reason to use `try-with-resources` is **exception safety**:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

class StaticScopeExceptionTest {
    @Test
    void restoresStaticBehaviorAfterFailureInsideScope() {
        assertThrows(IllegalStateException.class, () -> {
            try (MockedStatic<TrackingCodes> codes =
                     mockStatic(TrackingCodes.class)) {
                codes.when(TrackingCodes::next).thenReturn("TRK-TEMP");
                throw new IllegalStateException("Simulated failure");
            }
        });

        assertTrue(TrackingCodes.next().startsWith("TRK-"));
    }
}
```

In the test above, `IllegalStateException` is thrown intentionally; exiting the `try` block still triggers `close()`, and the final assertion checks that the real implementation is restored.

This relies on Java's `AutoCloseable` mechanism: if both the `try` body and `close()` throw, the closing exception is handled per `try-with-resources` suppressed-exception rules. In unit tests, do not swallow cleanup errors silently.

### Why shouldn't you write `mockStatic(...)` without a scope block?

```java
// Easy to leak static mock on exceptions or early returns:
// MockedStatic<TrackingCodes> codes = mockStatic(TrackingCodes.class);
// codes.when(TrackingCodes::next).thenReturn("TRK-TEMP");
// ... forgot codes.close();
```

If `try-with-resources` cannot be used, at minimum use `try/finally`:

```java
MockedStatic<TrackingCodes> codes = mockStatic(TrackingCodes.class);
try {
    codes.when(TrackingCodes::next).thenReturn("TRK-TEMP");
    // Execute behavior to test.
} finally {
    codes.close();
}
```

Still, `try-with-resources` is shorter, states resource ownership more clearly, and reduces the risk of forgetting to close as tests evolve.

## 7. `MockedConstruction<T>`: intercepting `new` only inside the scope

When application code calls `new SomeClient(...)` directly inside a method, test authors sometimes want to intercept object creation to avoid executing real connection logic. Mockito offers `mockConstruction(Type.class)`, returning `MockedConstruction<Type>`, which must also be closed.

Application code example:

```java
class ExternalSender {
    private final String endpoint;

    ExternalSender(String endpoint) {
        this.endpoint = endpoint;
    }

    String send(String payload) {
        return endpoint + ":" + payload;
    }
}

final class DispatchService {
    String dispatch(String payload) {
        ExternalSender client = new ExternalSender("gateway.local");
        return client.send(payload);
    }
}
```

To learn about construction mocking, suppose the test does not want to use `ExternalSender`'s real behavior:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class DispatchConstructionTest {
    @Test
    void interceptsOnlyConstructorsWithinScope() {
        DispatchService service = new DispatchService();

        try (MockedConstruction<ExternalSender> senders =
                 mockConstruction(ExternalSender.class,
                     (mock, context) -> {
                         assertEquals(
                             "gateway.local",
                             context.arguments().get(0)
                         );
                         when(mock.send("PAYLOAD")).thenReturn("ACK");
                     })) {
            assertEquals("ACK", service.dispatch("PAYLOAD"));

            assertEquals(1, senders.constructed().size());
            verify(senders.constructed().get(0)).send("PAYLOAD");
        } // senders.close(): stops intercepting ExternalSender construction.

        // After closing scope, new ExternalSender(...) runs normally.
        assertEquals("gateway.local:PAYLOAD",
                     service.dispatch("PAYLOAD"));
    }
}
```

**Important technical points:**

1. `mockConstruction(ExternalSender.class, initializer)` intercepts `new ExternalSender(...)` calls **executed on the thread creating the scope** while the scope is active.
2. `initializer` receives the new mock and `context` describing the construction; `context.arguments()` lets you inspect arguments passed to the constructor.
3. With standard construction mocks, **the real constructor body does not run** for intercepted instances; Mockito creates a substitute mock.
4. `senders.constructed()` is the list of mocks created by intercepted constructions **within that scope**.
5. `senders.close()` ends interception for subsequent `new` calls, yet **does not turn mocks already created inside the scope into real objects**.

Do not equate "called `new`" with "opened a real connection" while construction mocking is active. The whole purpose of this test double is to prevent creating real resources along the intercepted code path.

### Inspecting multiple constructions

```java
try (MockedConstruction<ExternalSender> senders =
         mockConstruction(ExternalSender.class,
             (mock, context) ->
                 when(mock.send("PING")).thenReturn("PONG"))) {

    DispatchService service = new DispatchService();
    // If service creates a new client twice, two mocks are recorded.
    service.dispatch("PING");
    service.dispatch("PING");

    assertEquals(2, senders.constructed().size());
}
```

This is a standalone example using the `MockedConstruction`, `mockConstruction`, `when`, and `assertEquals` imports from the test above. Verify construction counts **only when instantiation count is a genuine requirement**. If the service switches to reusing a client while the external contract remains valid, a test tied to the number of `new` calls becomes brittle.

## 8. Construction mocks do not own an object's real resources

`MockedConstruction` manages the **constructor-interception scope**, not the resource-management object of a real client. When the scope is open, intercepted instances are mocks; if the real class's constructor opens a socket, that socket is normally **not opened** by mocked constructions.

Therefore:

- Closing `MockedConstruction` releases **interception**, not a real client created **before the scope**.
- Objects created **before the scope opens** keep their real type and behavior; they are not converted into mocks.
- Mocks created **inside the scope** remain mocks even after the scope closes. Do not rely on closing the scope to invoke business `close()` on each of those objects.
- Objects created **after closing the scope** follow ordinary instantiation again.

If the system has real resources requiring closure, the owner of those resources must still call `close()`/`shutdown()` per the application lifecycle. Construction mocking does not replace that design responsibility.

### When should construction mocks be replaced by factory injection?

For tests more resilient to refactoring, instead of forcing Mockito to intercept `new ExternalSender(...)`, inject a factory:

```java
interface Sender {
    String send(String payload);
}

interface SenderFactory {
    Sender open(String endpoint);
}

final class InjectableDispatchService {
    private final SenderFactory factory;

    InjectableDispatchService(SenderFactory factory) {
        this.factory = factory;
    }

    String dispatch(String payload) {
        return factory.open("gateway.local").send(payload);
    }
}
```

JUnit 5 test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class InjectableDispatchTest {
    @Test
    void usesInjectedFactoryInsteadOfConstructorMock() {
        SenderFactory factory = mock(SenderFactory.class);
        Sender sender = mock(Sender.class);
        when(factory.open("gateway.local")).thenReturn(sender);
        when(sender.send("PAYLOAD")).thenReturn("ACK");

        InjectableDispatchService service =
            new InjectableDispatchService(factory);

        assertEquals("ACK", service.dispatch("PAYLOAD"));
    }
}
```

Testing with this mock dependency focuses on **the service's contract** rather than the `new` operator, and needs no construction-mocking scope. In applications with multiple services, dependency injection creates isolated, maintainable tests and avoids intercepting unintended constructors.

## 9. Per-thread scoping, parallel tests, and asynchronous tasks

In Mockito, scoped static mocking and construction mocking are designed to affect **the thread that creates the scope**. Tests must not assume the scope automatically applies to every thread in the JVM.

Suppose:

```java
try (MockedStatic<TrackingCodes> codes =
         mockStatic(TrackingCodes.class)) {
    codes.when(TrackingCodes::next).thenReturn("TRK-TEST");

    // If SUT uses CompletableFuture.supplyAsync(...) or another executor,
    // do not assume that thread will see this static mock.
}
```

More reliable testing strategies:

- **Inject mockable dependencies**: e.g., `TrackingCodeGenerator.next()` instead of static calls in critical logic.
- **Inject the executor** and use a direct executor/test scheduler when the contract allows controlling execution order.
- **Observe completion** with `CompletableFuture`/callbacks rather than sleeping a fixed duration and guessing results.
- **Do not share scoped mocks** between tests on different threads, and do not hold a scope open while dispatching work to another thread expecting the mock to still apply.
- **Close the scope on the thread that created it.** Never pass a `MockedStatic`/`MockedConstruction` object to another thread to close or use casually.

If a test runner reuses threads across tests, an unclosed scope can make later tests order-dependent. Tests "failing only when running the full suite" are a classic clue to inspect leaked static/constructor mock resources.

### Do not open two static mocks for the same type on the same thread

While a `MockedStatic<TrackingCodes>` is still active on a thread, attempting to open another scope for **the same `TrackingCodes` type** can trigger an already-registered mock error:

```java
try (MockedStatic<TrackingCodes> first =
         mockStatic(TrackingCodes.class)) {
    // Do not open another mockStatic(TrackingCodes.class) on the same thread here.
}
```

Instead of nesting two static mocks of the same type, **reconfigure the same `first` object** when the scenario requires it, or split scenarios into independent tests with separate scopes.

## 10. `@BeforeEach` and `@AfterEach` when scope spans more than one block

`try-with-resources` right inside the test method remains the preferred option. Yet sometimes multiple callbacks in one test need the same scoped mock, so you initialize it in `@BeforeEach` and close it in `@AfterEach`.

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class StaticScopeLifecycleTest {
    private MockedStatic<TrackingCodes> codes;

    @BeforeEach
    void setUp() {
        codes = mockStatic(TrackingCodes.class);
        codes.when(TrackingCodes::next).thenReturn("TRK-TEST");
    }

    @AfterEach
    void tearDown() {
        if (codes != null) {
            codes.close();
        }
    }

    @Test
    void usesStaticMockForThisTestOnly() {
        assertEquals("LABEL:TRK-TEST",
                     new ShipmentService().createLabel());
    }
}
```

JUnit Jupiter runs `@AfterEach` after every test under normal conditions, even if the test body fails. Each test gets its own scope field under JUnit 5's default instance lifecycle. However:

- If `@BeforeEach` **creates multiple scopes** and fails halfway, ensure any already-opened scopes get closed (using `try/finally` or step-by-step cleanup).
- If tests enable `PER_CLASS` lifecycle or complex parallel execution setups, do not share the same static-mock field across concurrently running tests.
- If a scope is only needed for a small portion of a test, create it with `try-with-resources` inside that portion to limit impact.

### When both static and construction mocks are needed

If one test needs both scopes, you can declare multiple resources in the same block:

```java
try (
    MockedStatic<TrackingCodes> codes =
        mockStatic(TrackingCodes.class);
    MockedConstruction<ExternalSender> senders =
        mockConstruction(ExternalSender.class)
) {
    // Only logic requiring both interception types runs here.
}
```

Java closes resources in **reverse declaration order**: `senders.close()` first, then `codes.close()`. This holds even when an exception occurs in the body; there is no need to manually sequence two close statements in `finally`.

If initializing the second scope fails immediately, `try-with-resources` still closes the first resource that was already initialized successfully.

## 11. Common mistakes during Mockito teardown

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `mockStatic(...)` without closing | Mock leaks on thread, causing later tests to see fake behavior | `try (MockedStatic<T> ...)` |
| Calling `mockConstruction(...)` without closing | Later `new` expressions can be unexpectedly intercepted | `try (MockedConstruction<T> ...)` |
| Thinking `Mockito.reset(mock)` substitutes for `close()` | Only clears stubbing/invocations; does not cancel scopes or close I/O | Close the exact object owning the scope/resource |
| Thinking `openMocks(this).close()` also closes `@Spy` resources | Real files/sockets may stay open | Close real resources per ownership |
| Calling `doNothing().when(spy).close()` and assuming cleanup ran | Real close method never runs | Do not stub close when real cleanup is needed; assert state |
| Closing the same real resource through both original and spy | Double-close or undefined behavior | Assign one owner, tear down in one place |
| Opening a scope in `@BeforeAll` and leaving it across suite | Alters semantics of many tests; parallel/collision risk | Keep scope minimal per test |
| Sending `MockedStatic` to an executor thread | Other thread is not in scope as expected | Inject dependencies/executors; keep scope on creating thread |
| Opening a static mock of the same type twice before first closes | Active mock registration error | Use one scope, separate tests |
| Thinking closing construction scope turns mocks into real objects | Already-created objects remain mocks | Closing scope affects only future `new` calls |
| Using construction mocks for every `new` | Locks tests into SUT's internal structure | Prefer factory/constructor injection |
| Relying on `verify(...).close()` to prove a file was released | Verify only observes the call | Check real closed state/signal when part of contract |

## 12. Do not confuse test resources with `STRICT_STUBS` policy

This chapter also covers stubbing strictness. However, **strictness and cleanup are two distinct concerns**:

- `STRICT_STUBS` helps find unused stubs or potential argument mismatches, typically checked when the Mockito session finishes.
- `MockitoSession.finishMocking()` completes the session and runs appropriate checks; it does not replace `close()` on static/constructor scopes or domain resources.
- `MockitoExtension` manages mock-annotation lifecycles and strictness per test; it **does not automatically** close `mockStatic` scopes created manually by test code.
- `lenient()` relaxes certain stub checks; it **does not** auto-close scoped mocks or fix a resource leak.

Example where `MockitoExtension` still requires closing a manually created scoped static mock:

```java
@ExtendWith(MockitoExtension.class)
class MixedLifecycleTest {
    @Mock
    TrackingCodeGenerator generator;

    @Test
    void keepsStaticScopeLocal() {
        when(generator.next()).thenReturn("TRK-DI");
        assertEquals("LABEL:TRK-DI",
                     new TestableShipmentService(generator).createLabel());

        try (MockedStatic<TrackingCodes> codes =
                 mockStatic(TrackingCodes.class)) {
            codes.when(TrackingCodes::next).thenReturn("TRK-TEST");

            assertEquals("LABEL:TRK-TEST",
                         new ShipmentService().createLabel());
        }
    }
}
```

`TrackingCodeGenerator` and `TestableShipmentService` are the two types presented in the alternative-design section below. In this test, `@Mock` creates an ordinary dependency for `TestableShipmentService`, while `MockedStatic` intercepts the static call of another service inside the `try` block. The two mechanisms have different lifecycles even when used in the same test class. Imports for `@ExtendWith`, `MockitoExtension`, `@Mock`, `MockedStatic`, `mockStatic`, `when`, and `assertEquals` match previous examples.

A test with clean teardown but broken logic still fails assertions; a test with passing assertions that leaks a static mock can still break other tests. Both **correct results** and **clean lifecycles** are required.

## 13. Alternative design: inject dependencies instead of static mocking

When production code can be changed, avoid having services call static methods directly for varying values. Example:

```java
interface TrackingCodeGenerator {
    String next();
}

final class TestableShipmentService {
    private final TrackingCodeGenerator codes;

    TestableShipmentService(TrackingCodeGenerator codes) {
        this.codes = codes;
    }

    String createLabel() {
        return "LABEL:" + codes.next();
    }
}
```

Test using an ordinary mock:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class TestableShipmentServiceTest {
    @Test
    void buildsLabelWithoutStaticMock() {
        TrackingCodeGenerator generator =
            mock(TrackingCodeGenerator.class);
        when(generator.next()).thenReturn("TRK-TEST");

        TestableShipmentService service =
            new TestableShipmentService(generator);

        assertEquals("LABEL:TRK-TEST", service.createLabel());
    }
}
```

This test needs no `MockedStatic`, does not depend on thread-local interception, and checks only business output. It also opens the door to a sequential fake generator or lightweight spy if ever genuinely needed.

**When are static/construction mocks still used?** When working with legacy code, APIs where dependencies cannot be injected, or needing to isolate one hard-to-change call in the short term. Even then, use the **smallest scope** and verify only important interactions, avoiding making it the default for every test.

## 14. Practice diagnosing and fixing lifecycle errors

### Scenario A — leaked static mock

```java
// Error-prone design:
MockedStatic<TrackingCodes> codes = mockStatic(TrackingCodes.class);
codes.when(TrackingCodes::next).thenReturn("TRK-TEST");
assertEquals("LABEL:TRK-TEST",
             new ShipmentService().createLabel());
// Scope never closed.
```

**Question:** If the next test on the same thread calls `TrackingCodes.next()`, what can happen?

**Answer:** the scope may still intercept the call and return `"TRK-TEST"` instead of the real value. Fix with `try-with-resources` to guarantee `close()`.

### Scenario B — construction mock opened too broadly

A test opens `mockConstruction(ExternalSender.class)` in `@BeforeAll` and runs several tests, including one that needs a real `ExternalSender`.

**Question:** Why is this wrong?

**Answer:** `new ExternalSender(...)` calls on threads where the scope remains active will be intercepted even when unrelated to the scenario. Scope should be confined to the specific test; if both real clients and mocks are needed, factory injection is usually clearer.

### Scenario C — fake-closed spy

```java
// If real close() releases a connection, this is a dangerous setup:
doNothing().when(resourceSpy).close();
resourceSpy.close();
verify(resourceSpy).close();
```

**Question:** Does `verify` prove the connection was closed?

**Answer:** No. It only confirms `close()` was invoked; `doNothing` prevented the real body from running. Remove the stub blocking cleanup or verify real resource state per contract.

### Scenario D — test using an executor

The SUT uses `CompletableFuture.supplyAsync(TrackingCodes::next)`. The test opens `MockedStatic<TrackingCodes>` on the JUnit thread and asserts it always receives `"TRK-TEST"`.

**Question:** Why is this unreliable?

**Answer:** static mocks are thread-scoped and do not propagate automatically to worker threads. Inject the ID source or a controllable executor instead; avoid relying on thread-scheduling luck.

### Scenario E — assuming closing scope closes real resources

A real client is created before a `mockConstruction` scope opens. After the test finishes, `construction.close()` is called.

**Question:** What still needs to be done?

**Answer:** real resources owned by the initial client still must be closed along the client's lifecycle. `MockedConstruction.close()` only ends interception of constructions, not real objects created beforehand.

## 15. Checklist for closing resources within proper scope

1. **Who owns the resource?** An ordinary mock, a spy holding real resources, an annotation engine, or a scoped mock?
2. **Is the scope narrow enough?** Prefer `try-with-resources` right around the code needing static/constructor mocking.
3. **Are exception paths covered?** Cleanup must happen even when assertions, the SUT, or stubs throw errors.
4. **Are other threads involved?** Do not assume JUnit-thread static/constructor interception applies automatically on worker threads.
5. **Are multiple scopes of the same type opened?** Avoid duplicate mock registration on the same thread.
6. **Does a spy hold real resources?** If so, clarify whether original or spy owns them and invoke the real resource's `close` properly.
7. **Was `AutoCloseable` from `openMocks(this)` forgotten?** Close it when using manual annotation management.
8. **Are `MockitoExtension` and `openMocks` used together?** Pick one annotation-initialization mechanism.
9. **Are `reset`/`lenient` misused to "clean up"?** They are not APIs for closing scopes or closing I/O.
10. **Are construction/static mocks truly necessary?** Consider factory/constructor injection and ordinary dependency mocks.
11. **After the scope closes, do calls return to normal?** When needed, verify with a safe call outside the scope.
12. **Are tests resilient to refactoring?** Do not verify `new` counts or static helpers solely because the current structure uses them.

### Self-check questions

**Q1.** Does `spy(new CloseableReader(...))` automatically create a `MockedStatic` that needs closing?

**Answer:** No. Spies do not have scoped interception like `mockStatic`; if `CloseableReader` owns a real resource, close it per `AutoCloseable`/class contract.

**Q2.** Does closing the `AutoCloseable` returned by `MockitoAnnotations.openMocks(this)` automatically close a spy's socket?

**Answer:** Do not assume so. It releases annotation-management resources; a real object's socket must be closed by its owner.

**Q3.** Why is `try (MockedStatic<T> m = mockStatic(T.class))` better than opening the scope and closing it at the last line of the test?

**Answer:** Java closes the scope automatically on block exit, even on exceptions or early returns; this reduces the risk of leaking into later tests on the same thread.

**Q4.** Does `MockedConstruction.close()` convert mocks already created inside the scope into real objects?

**Answer:** No. It stops interception for subsequent `new` calls. Mocks already created remain mocks.

**Q5.** Can you create a static mock on the test thread and expect calls inside `CompletableFuture.supplyAsync` to see the stub automatically?

**Answer:** No. Scoped static mocking applies only to the thread creating the scope; inject dependencies or control the executor appropriately.

**Q6.** Since `MockitoExtension` manages mock annotations, does it automatically close a `MockedStatic` created inside `@Test` with `mockStatic(...)`?

**Answer:** Not by default. Scopes created manually by test code must be closed with `try-with-resources` or explicit teardown.

**Key takeaway:** **Spies** may hold *real resources* and must be closed per the object's contract; `MockitoAnnotations.openMocks` has its *own AutoCloseable* for annotations; `MockedStatic` and `MockedConstruction` have *scopes that must be closed* to intercept calls at the right moment and restore normal behavior afterward. Use `try-with-resources`, never share scopes across threads, never use `reset` instead of `close`, and prefer dependency injection whenever possible. Getting both behavior and lifecycle right lets Mockito unit tests isolate dependencies cleanly without contaminating other tests.
