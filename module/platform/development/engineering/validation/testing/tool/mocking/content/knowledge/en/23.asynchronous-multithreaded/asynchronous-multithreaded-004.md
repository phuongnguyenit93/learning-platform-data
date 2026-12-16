# Mocking Callbacks and Triggering Each Success or Failure Path

## 1. The Problem: Results Arrive After the Registration Call

In a Java notification service, an outbound gateway may not return a result directly:

~~~java
gateway.deliver(request, new DeliveryCallback() {
    @Override
    public void onSuccess(DeliveryReceipt receipt) {
        // Provider accepted the notification.
    }

    @Override
    public void onFailure(Throwable error) {
        // Provider reported delivery failure.
    }
});
~~~

`DeliveryGateway.deliver(...)` returns `void` right after **registering** the request. The actual result arrives via the callback, which may happen immediately inside the registration method, after a few milliseconds, on another thread, or never.

If a test only writes:

~~~java
verify(gateway).deliver(
        eq(request), any(DeliveryCallback.class));
~~~

the test only knows the SUT called the gateway, **not whether the success or failure branch executed**. The callback created by the SUT may never have been invoked at all.

Key point: to test callback-handling logic, Mockito must mock **the dependency that accepts the callback**, and the test must **actively trigger the callback passed in by the SUT**.

This lesson belongs to the **Asynchronous and Multithreaded** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, aiming to practice test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to `verify` and `ArgumentCaptor`. We keep the business class real, mock only external ports, and verify just enough interactions so tests do not become brittle under refactoring.

After this lesson, you will be able to:

1. Use `doAnswer` to trigger `onSuccess` and `onFailure` on APIs with `void` methods.
2. Use `ArgumentCaptor<Callback>` to extract the callback from an invocation and emit a response **after** the SUT returns.
3. Distinguish registration-time errors from errors delivered to the callback.
4. Assert outcomes using `CompletableFuture`, `ExecutionException`, and bounded waits.
5. Test callbacks arriving synchronously, delayed, out of order, duplicated, or on another thread.
6. Avoid `Thread.sleep`, shared mutable state, and over-verification.
7. Understand why testing callbacks with mocks differs from testing real networks, brokers, or databases.

## 2. Three API Styles and Where the Result Appears

| API style | Example signature | Where is the result? |
| --- | --- | --- |
| Synchronous | `Receipt send(Request)` | Return value / exception |
| Async via callback | `void send(Request, Callback)` | `onSuccess` / `onFailure` |
| Async via future | `CompletionStage<Receipt> send(Request)` | Future completed / exceptionally |

In this lesson, the **gateway** uses a callback, while the **SUT** adapts the callback into a `CompletableFuture<DeliveryResult>`. This lets the test verify both registration and the final outcome.

### 2.1. Two Ways to Control Callbacks

**Immediate:** Mockito `doAnswer` invokes the callback while the SUT is calling the gateway. This tests the SUT's ability to handle **reentrant** callbacks—those firing before the registration method returns.

**Deferred:** The mock gateway does not invoke the callback; the test uses `ArgumentCaptor` to capture the callback, asserts the future is still pending, and then calls `callback.onSuccess(...)` or `onFailure(...)` at the exact moment it wants to test.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real SUT
    participant G as Mock Gateway
    participant C as SUT Callback
    participant D as Mock StatusStore

    T->>S: send(request)
    S->>G: deliver(request, callback)
    Note over G,C: Test captures callback
    G-->>S: return void
    S-->>T: Pending CompletableFuture
    T->>C: onSuccess(receipt)
    C->>D: markSent(id, providerId)
    C-->>T: future completed
    T->>T: Assert result + verify
~~~

### 2.2. Do Not Mock the Wrong Object

In the example, **the SUT creates the callback itself**. If a test builds a separate `mock(DeliveryCallback.class)` and verifies it, the test has likely not exercised the SUT's callback implementation at all. You must **grab the actual callback passed by the SUT to the gateway** and invoke its methods.

You can mock an **external listener passed in by a caller** if the SUT's job is to forward callbacks to that listener. However, a callback constructed internally by the SUT must be tested by running its real logic.

## 3. The Callback Contract Must Be Clear Before Writing Tests

Questions to answer:

- Can the gateway invoke the callback synchronously inside `deliver`, or only later?
- Does the callback always run on the same thread, or can it switch threads?
- Are `onSuccess` and `onFailure` mutually exclusive terminal events, or does the SDK also emit progress/retry events?
- Does the provider guarantee at-most-once callback delivery?
- Can `deliver` throw a synchronous exception before registration succeeds?
- If no callback ever arrives, how does the system time out?
- If a callback arrives after the caller cancels, what does the system do?
- With two requests, can callbacks arrive out of order?

**Illustrative contract for this lesson:**

1. `onSuccess(receipt)` indicates the provider accepted the request. If the receipt is valid, the SUT calls `markSent` and completes the future normally.
2. `onFailure(error)` indicates provider failure. The SUT calls `markFailed` and completes the future exceptionally with the original cause.
3. The **first** terminal callback decides the outcome; duplicate terminal callbacks arriving later are ignored.
4. `deliver` throwing an exception **at registration time**: the SUT completes the future exceptionally without calling `markFailed`, because no callback arrived from the provider.
5. While no callback has arrived and no registration error occurred: the future stays pending.
6. Each `send` call has its own future and callback state.

This is a choice for testing practice, **not automatically the contract of every SDK**. If an API has `onProgress`, retries, or transient failures before success, a different state machine model is needed.

## 4. Choosing Test Double Boundaries

A `DeliveryService` has two collaborators:

- `DeliveryGateway`: outbound port talking to the external provider, typically SDK/HTTP.
- `DeliveryStatusStore`: port updating status, typically a repository or event writer.

In unit tests:

- Mock `DeliveryGateway` so no real provider connection is made.
- Mock `DeliveryStatusStore` so no real database/broker write happens.
- Keep **real `DeliveryService`** to test validation, callback handling, and future completion.
- Do not spy on a real HTTP client or DB repository; unstubbed real methods can trigger unwanted I/O.

~~~mermaid
flowchart TD
    A["DeliveryService.send"] --> B{"Valid input?"}
    B -- "No" --> X["IllegalArgumentException"]
    B -- "Yes" --> C["Create future + callback + AtomicBoolean"]
    C --> D["Gateway.deliver(request, callback)"]
    D --> E{"Received event"}
    E -- "onSuccess" --> F{"Valid receipt?"}
    F -- "Yes" --> G["StatusStore.markSent"]
    G --> H["Future completed"]
    F -- "No" --> I["Future exceptional"]
    E -- "onFailure" --> J["StatusStore.markFailed"]
    J --> K["Future exceptional"]
    E -- "Registration throw" --> L["Future exceptional"]
    E -- "No callback yet" --> M["Future pending"]
~~~

### 4.1. Do Not Use `when(...).thenReturn` on `void`

~~~java
// Invalid: deliver returns void, so this expression does not compile.
when(gateway.deliver(request, callback))
        .thenReturn(receipt);
~~~

To simulate invoking the callback:

~~~java
doAnswer(invocation -> {
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);
    callback.onSuccess(new DeliveryReceipt("PROV-9"));
    return null;
}).when(gateway).deliver(
        eq(request), any(DeliveryCallback.class));
~~~

`doAnswer` fits because `deliver` returns `void`. `return null` is the Mockito `Answer` return value for a `void` invocation, not a `DeliveryReceipt` returned by the gateway.

## 5. Java 17 Production Code: `DeliveryService`

Place the whole example in `src/main/java/com/example/delivery/DeliveryService.java`:

~~~java
package com.example.delivery;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DeliveryService {
    private final DeliveryGateway gateway;
    private final DeliveryStatusStore status;

    public DeliveryService(
            DeliveryGateway gateway,
            DeliveryStatusStore status) {
        this.gateway = Objects.requireNonNull(gateway);
        this.status = Objects.requireNonNull(status);
    }

    public CompletableFuture<DeliveryResult> send(
            DeliveryRequest request) {

        if (request == null
                || request.messageId() == null
                || request.messageId().isBlank()
                || request.destination() == null
                || request.destination().isBlank()
                || request.body() == null
                || request.body().isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid delivery request");
        }

        CompletableFuture<DeliveryResult> outcome =
                new CompletableFuture<>();

        // Each request has its own terminal state.
        AtomicBoolean terminal = new AtomicBoolean(false);

        DeliveryCallback callback = new DeliveryCallback() {
            @Override
            public void onSuccess(DeliveryReceipt receipt) {
                if (!terminal.compareAndSet(false, true)) {
                    return; // First callback already decided.
                }

                try {
                    if (receipt == null
                            || receipt.providerId() == null
                            || receipt.providerId().isBlank()) {
                        throw new IllegalArgumentException(
                                "Invalid provider receipt");
                    }

                    status.markSent(
                            request.messageId(),
                            receipt.providerId());

                    outcome.complete(new DeliveryResult(
                            request.messageId(),
                            receipt.providerId()));
                } catch (RuntimeException error) {
                    outcome.completeExceptionally(error);
                }
            }

            @Override
            public void onFailure(Throwable error) {
                if (!terminal.compareAndSet(false, true)) {
                    return;
                }

                Throwable reason = error != null
                        ? error
                        : new IllegalStateException(
                                "Callback failure without cause");

                try {
                    status.markFailed(
                            request.messageId(),
                            reason.getClass().getSimpleName());
                    outcome.completeExceptionally(reason);
                } catch (RuntimeException storageError) {
                    outcome.completeExceptionally(storageError);
                }
            }
        };

        try {
            gateway.deliver(request, callback);
        } catch (RuntimeException registrationError) {
            if (terminal.compareAndSet(false, true)) {
                outcome.completeExceptionally(registrationError);
            }
        }

        return outcome;
    }
}

record DeliveryRequest(
        String messageId,
        String destination,
        String body) {}

record DeliveryReceipt(String providerId) {}

record DeliveryResult(
        String messageId,
        String providerId) {}

interface DeliveryGateway {
    void deliver(
            DeliveryRequest request,
            DeliveryCallback callback);
}

interface DeliveryCallback {
    void onSuccess(DeliveryReceipt receipt);
    void onFailure(Throwable error);
}

interface DeliveryStatusStore {
    void markSent(String messageId, String providerId);
    void markFailed(String messageId, String failureType);
}

final class GatewayUnavailableException
        extends RuntimeException {
    GatewayUnavailableException(String message) {
        super(message);
    }
}
~~~

One `public` class and package-private top-level types can reside in the same Java file. In a production codebase, you can split them into separate files according to module conventions.

### 5.1. `AtomicBoolean` to Guard Against Duplicate Callbacks

Dangerous code:

~~~java
if (!done) {
    done = true;
    status.markSent(...);
}
~~~

If two threads read `done == false` concurrently, both can produce side effects. `AtomicBoolean.compareAndSet(false, true)` atomically selects **one winning terminal signal** per `send` call.

This only guarantees **local at-most-once handling within the SUT instance/invocation**. It does not guarantee the gateway sends the notification once across retries or multiple JVMs. Distributed systems require idempotency keys and durable state.

### 5.2. Why Complete the Future After Recording Status?

In the example:

~~~java
status.markSent(messageId, providerId);
outcome.complete(result);
~~~

A successful future signifies **both that a provider receipt arrived and that recording status did not throw**. Callers that await `outcome.get()` before verifying status avoid a race between status persistence and future completion.

If the code were reversed to:

~~~java
outcome.complete(result);
status.markSent(messageId, providerId);
~~~

the caller could observe the future complete **before** status finishes writing. Tests must follow the defined completion contract rather than assuming which step the future represents.

### 5.3. Policy When the Status Store Fails

`onSuccess` and `onFailure` catch `RuntimeException` from the status store so the future does not hang. If the store fails to write, the future completes exceptionally. This lesson **does not** turn a `markSent` failure into a second failure callback, nor implicitly roll back a notification the provider already accepted.

In production, you must decide on retries, outboxes, unknown states, and appropriate compensation. Mockito unit tests only protect logic at the boundary; they do not prove DB commits or real gateway delivery.

### 5.4. Reentrant Callbacks

A gateway can invoke the callback immediately **inside `deliver`**. Therefore, the SUT must initialize `outcome`, `terminal`, and the callback **before** calling the gateway. The code above does this properly.

A singleton service must not store `currentCallback` or `currentFuture` in mutable fields shared across requests; when two requests interleave, callback A could write into future B.

## 6. Gradle, JUnit Jupiter, and Mockito

Using Java 17, JUnit 5, and Mockito. Example `build.gradle` in Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Versions are **pinned for illustration**, not claimed to be the latest releases. Layout:

~~~text
src/
├── main/java/com/example/delivery/
│   └── DeliveryService.java
└── test/java/com/example/delivery/
    └── DeliveryServiceTest.java
~~~

Run the test class:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.delivery.DeliveryServiceTest"
~~~

~~~bash
# macOS / Linux
./gradlew test --tests 'com.example.delivery.DeliveryServiceTest'
~~~

No provider, broker, HTTP, or database connection is needed. Every callback is controlled by the test.

## 7. `doAnswer`: Triggering the Success Branch Immediately

~~~java
doAnswer(invocation -> {
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);

    callback.onSuccess(new DeliveryReceipt("PROV-9"));
    return null;
}).when(gateway).deliver(
        eq(request),
        any(DeliveryCallback.class));
~~~

When `DeliveryService` calls `gateway.deliver(request, callback)`, Mockito runs the `Answer`:

1. Extracts the callback at **index 1**, since `request` is at index 0.
2. Calls `onSuccess` on the **real callback created by the SUT**.
3. The SUT executes `markSent` and completes the `CompletableFuture`.
4. `deliver` returns `void` after the `Answer` returns `null`.

When the success callback is triggered inside `doAnswer`, the future may **already be completed** when `service.send(...)` returns. Tests must not assume every callback executes on another thread.

### 7.1. `doAnswer`: Triggering the Failure Branch

~~~java
GatewayUnavailableException failure =
        new GatewayUnavailableException("Provider timeout");

doAnswer(invocation -> {
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);

    callback.onFailure(failure);
    return null;
}).when(gateway).deliver(
        eq(request),
        any(DeliveryCallback.class));
~~~

`onFailure` runs the SUT's failure logic. The future completes exceptionally and the status store is asked to record the failure. This is a **callback failure**, completely different from `doThrow(...)` on `gateway.deliver`.

### 7.2. A Different Method Parameter Order Has a Different Callback Index

`invocation.getArgument(1, DeliveryCallback.class)` is only right when the signature is `deliver(DeliveryRequest, DeliveryCallback)`. For an API like `send(callback, options, request)`, the callback is at index 0. Follow the actual interface instead of copying indices mechanically.

## 8. `ArgumentCaptor`: Deferring the Callback Until the Test Chooses

A Mockito mock's `void` method does nothing by default. So you can call the SUT **without stubbing the gateway**, and then capture the callback:

~~~java
CompletableFuture<DeliveryResult> future =
        service.send(request);

ArgumentCaptor<DeliveryCallback> captor =
        ArgumentCaptor.forClass(DeliveryCallback.class);

verify(gateway).deliver(
        eq(request),
        captor.capture());

assertFalse(future.isDone());
verifyNoInteractions(status);

// Test actively emits the response event.
captor.getValue().onSuccess(
        new DeliveryReceipt("PROV-9"));

assertEquals(
        new DeliveryResult("MSG-42", "PROV-9"),
        future.get(1, TimeUnit.SECONDS));
~~~

Distinguish clearly:

- `captor.capture()` only **extracts** the callback the SUT passed in.
- `callback.onSuccess(...)` or `onFailure(...)` is what **triggers** the branch.
- `assertFalse(future.isDone())` before the callback checks that the SUT **did not complete prematurely**.
- `verifyNoInteractions(status)` before the callback checks that **status has not been recorded yet**.
- After the callback, the test must assert the value/cause and verify external side effects.

### 8.1. Why Does the Captor Usually Go in `verify`?

`ArgumentCaptor` fits the **Assert/Verify** step after the SUT has executed registration, because the test observes an argument the SUT passed to the mock. There is no need to put a captor inside stubbing just to grab a callback; `doAnswer` already lets you read invocation arguments directly.

### 8.2. Comparing Immediate and Deferred

| Scenario | Control mechanism | What the test can observe |
| --- | --- | --- |
| Success inside `deliver` | `doAnswer` calls `onSuccess` | SUT tolerates reentrant callbacks |
| Failure inside `deliver` | `doAnswer` calls `onFailure` | SUT handles error and cause properly |
| Success after `send` returns | Captor then `onSuccess` | Pending first, completed afterward |
| Failure after `send` returns | Captor then `onFailure` | Pending first, exceptional afterward |
| Duplicate callbacks | Captor, invoked multiple times | Local at-most-once handling |
| Out-of-order requests | Store callbacks by ID | Results are not cross-wired |

## 9. Complete JUnit Jupiter Test Suite

Save in `src/test/java/com/example/delivery/DeliveryServiceTest.java`:

~~~java
package com.example.delivery;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DeliveryServiceTest {
    @Mock DeliveryGateway gateway;
    @Mock DeliveryStatusStore status;

    private DeliveryService service;

    @BeforeEach
    void setUp() {
        service = new DeliveryService(gateway, status);
    }

    private DeliveryRequest request() {
        return request("MSG-42");
    }

    private DeliveryRequest request(String messageId) {
        return new DeliveryRequest(
                messageId, "alice@example.test", "Hello");
    }

    @Test
    void doAnswerCanTriggerSynchronousSuccess()
            throws Exception {

        doAnswer(invocation -> {
            DeliveryCallback callback = invocation.getArgument(
                    1, DeliveryCallback.class);

            callback.onSuccess(
                    new DeliveryReceipt("PROV-9"));
            return null;
        }).when(gateway).deliver(
                eq(request()),
                any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        assertEquals(
                new DeliveryResult("MSG-42", "PROV-9"),
                future.get(1, TimeUnit.SECONDS));

        verify(gateway).deliver(
                eq(request()),
                any(DeliveryCallback.class));

        verify(status).markSent("MSG-42", "PROV-9");
        verify(status, never())
                .markFailed(anyString(), anyString());
    }

    @Test
    void doAnswerCanTriggerSynchronousFailure()
            throws Exception {

        GatewayUnavailableException failure =
                new GatewayUnavailableException("Provider timeout");

        doAnswer(invocation -> {
            DeliveryCallback callback = invocation.getArgument(
                    1, DeliveryCallback.class);

            callback.onFailure(failure);
            return null;
        }).when(gateway).deliver(
                eq(request()),
                any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markFailed(
                "MSG-42", "GatewayUnavailableException");
        verify(status, never())
                .markSent(anyString(), anyString());
    }

    @Test
    void capturedCallbackStaysPendingUntilSuccess()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        assertFalse(future.isDone());
        verifyNoInteractions(status);

        captor.getValue().onSuccess(
                new DeliveryReceipt("PROV-9"));

        assertEquals(
                new DeliveryResult("MSG-42", "PROV-9"),
                future.get(1, TimeUnit.SECONDS));

        verify(status).markSent("MSG-42", "PROV-9");
    }

    @Test
    void capturedCallbackCanFailAfterRegistration()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        assertFalse(future.isDone());
        verifyNoInteractions(status);

        GatewayUnavailableException failure =
                new GatewayUnavailableException("Provider refused");

        captor.getValue().onFailure(failure);

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markFailed(
                "MSG-42", "GatewayUnavailableException");
        verify(status, never())
                .markSent(anyString(), anyString());
    }

    @Test
    void laterDuplicateFailureDoesNotOverrideSuccess()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        DeliveryCallback callback = captor.getValue();

        callback.onSuccess(new DeliveryReceipt("PROV-9"));
        callback.onFailure(
                new GatewayUnavailableException("duplicate"));
        callback.onSuccess(new DeliveryReceipt("PROV-10"));

        assertEquals(
                new DeliveryResult("MSG-42", "PROV-9"),
                future.get(1, TimeUnit.SECONDS));

        verify(status).markSent("MSG-42", "PROV-9");
        verify(status, never())
                .markFailed(anyString(), anyString());
        verify(status, never())
                .markSent("MSG-42", "PROV-10");
    }

    @Test
    void laterSuccessDoesNotOverrideFirstFailure()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        GatewayUnavailableException failure =
                new GatewayUnavailableException("first failure");

        captor.getValue().onFailure(failure);
        captor.getValue().onSuccess(
                new DeliveryReceipt("PROV-9"));

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markFailed(
                "MSG-42", "GatewayUnavailableException");
        verify(status, never())
                .markSent(anyString(), anyString());
    }

    @Test
    void invalidRequestDoesNotRegisterAnyCallback() {

        DeliveryRequest invalid =
                new DeliveryRequest("", "alice@example.test", "Hello");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.send(invalid));

        verifyNoInteractions(gateway, status);
    }

    @Test
    void synchronousRegistrationErrorCompletesExceptionally()
            throws Exception {

        GatewayUnavailableException registrationError =
                new GatewayUnavailableException("Registration rejected");

        doThrow(registrationError)
                .when(gateway)
                .deliver(
                        eq(request()),
                        any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(registrationError, observed.getCause());
        verifyNoInteractions(status);
    }

    @Test
    void callbacksFromDifferentRequestsCanArriveOutOfOrder()
            throws Exception {

        Map<String, DeliveryCallback> callbacks =
                new HashMap<>();

        doAnswer(invocation -> {
            DeliveryRequest sent = invocation.getArgument(
                    0, DeliveryRequest.class);

            DeliveryCallback callback = invocation.getArgument(
                    1, DeliveryCallback.class);

            callbacks.put(sent.messageId(), callback);
            return null;
        }).when(gateway).deliver(
                any(DeliveryRequest.class),
                any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> first =
                service.send(request("MSG-A"));

        CompletableFuture<DeliveryResult> second =
                service.send(request("MSG-B"));

        assertFalse(first.isDone());
        assertFalse(second.isDone());

        callbacks.get("MSG-B").onSuccess(
                new DeliveryReceipt("PROV-B"));

        assertEquals(
                new DeliveryResult("MSG-B", "PROV-B"),
                second.get(1, TimeUnit.SECONDS));
        assertFalse(first.isDone());

        GatewayUnavailableException failure =
                new GatewayUnavailableException("A failed");

        callbacks.get("MSG-A").onFailure(failure);

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> first.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markSent("MSG-B", "PROV-B");
        verify(status).markFailed(
                "MSG-A", "GatewayUnavailableException");
    }

    @Test
    void callbackCanRunOnAnotherThreadWithoutSleeping()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        assertFalse(future.isDone());

        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<?> task = executor.submit(
                    () -> captor.getValue().onSuccess(
                            new DeliveryReceipt("PROV-9")));

            task.get(1, TimeUnit.SECONDS);

            assertEquals(
                    new DeliveryResult("MSG-42", "PROV-9"),
                    future.get(1, TimeUnit.SECONDS));

            verify(status).markSent("MSG-42", "PROV-9");
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

The suite contains **10 tests** without external systems or sleeps. `MockitoExtension` provides fresh mocks for each test, and `@BeforeEach` creates a fresh SUT. All callback state stays scoped to each individual `send` call.

### 9.1. Reading the Success Test Lifecycle

- **Create:** create mock gateway/status and the real SUT.
- **Stub:** `doAnswer` simulates the provider calling `onSuccess`.
- **Act:** `service.send(request)`.
- **Assert:** check `DeliveryResult` from the future.
- **Verify:** `markSent` with the right IDs and no `markFailed`.

The failure test uses `onFailure`, asserts **the cause** from the exceptional future, and verifies `markFailed`. Delayed tests add a **pending** phase and a test-controlled **callback trigger**.

### 9.2. Testing Two Callbacks Arriving Out of Order

`callbacksFromDifferentRequestsCanArriveOutOfOrder` stores callbacks by `messageId` and intentionally completes B before A. The test proves the outcomes and statuses of the two requests are not mixed up, **without needing multiple real threads** for a data-mapping rule.

### 9.3. Why Not Reset Between Tests?

Each test receives fresh mocks via `MockitoExtension`. There is no need to call `reset(gateway)` or `reset(status)`. Maps or captors created inside a test are likewise never shared across tests.

## 10. Using Futures to Assert Results and Errors

When a future completes successfully:

~~~java
DeliveryResult result =
        future.get(1, TimeUnit.SECONDS);

assertEquals(
        new DeliveryResult("MSG-42", "PROV-9"),
        result);
~~~

When the SUT calls `outcome.completeExceptionally(error)`, `CompletableFuture.get` throws `ExecutionException`, with the original error at `getCause()`:

~~~java
ExecutionException observed = assertThrows(
        ExecutionException.class,
        () -> future.get(1, TimeUnit.SECONDS));

assertSame(originalFailure, observed.getCause());
~~~

If you use `join()`, errors are typically wrapped in `CompletionException`:

~~~java
CompletionException observed = assertThrows(
        CompletionException.class,
        future::join);
~~~

`join()` has no timeout parameter; for callbacks that might never arrive, `get(timeout)` ensures the test fails in bounded time rather than hanging indefinitely.

### 10.1. `get(timeout)` Is Not `sleep`

`future.get(1, TimeUnit.SECONDS)` returns **immediately when the future completes**. One second is merely an upper bound when a bug occurs. This is not "wait one second just to be sure" like `Thread.sleep(1000)`.

### 10.2. Asserting `isDone()` Is Not Enough

~~~java
assertTrue(future.isDone());
~~~

does not tell you whether the future succeeded or failed, what the cause was, or whether the status was recorded on the right branch. Checking results/causes and side effects is what protects business logic.

### 10.3. `doThrow` Differs from `onFailure`

~~~java
doThrow(new GatewayUnavailableException("Registration rejected"))
        .when(gateway)
        .deliver(eq(request), any(DeliveryCallback.class));
~~~

simulates **`gateway.deliver` throwing immediately upon registration**. It **does not call** `callback.onFailure`. Under this lesson's contract, a registration error completes the future exceptionally without calling `markFailed`.

To test the callback failure branch, you must trigger `onFailure` via `doAnswer` or a captured callback.

## 11. Synchronous and Reentrant Callbacks

An SDK can invoke the callback right when `deliver` is called:

~~~mermaid
sequenceDiagram
    participant Caller
    participant S as DeliveryService
    participant G as Mock Gateway
    participant C as Real Callback

    Caller->>S: send(request)
    S->>G: deliver(request, callback)
    G->>C: onSuccess(receipt) from doAnswer
    C-->>S: Record status, complete future
    G-->>S: return void
    S-->>Caller: already-completed future
~~~

Therefore, the SUT must initialize the future and state before the gateway call. If an implementation only initialized the future **after** `deliver`, a reentrant callback could access an unready reference.

Do not use shared `currentFuture` or `currentCallback` fields across multiple requests in a singleton service without a synchronized state machine keyed by ID. Local variables captured in the callback are simpler for scenarios where each request has its own future.

## 12. Captor and Out-of-Order Callback Delivery

Two orders must be distinguished:

1. **Request registration:** A arrives before B.
2. **Callback completion:** B can arrive before A.

In the test:

~~~java
Map<String, DeliveryCallback> callbacks =
        new HashMap<>();

doAnswer(invocation -> {
    DeliveryRequest request =
            invocation.getArgument(0, DeliveryRequest.class);
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);

    callbacks.put(request.messageId(), callback);
    return null;
}).when(gateway).deliver(
        any(DeliveryRequest.class),
        any(DeliveryCallback.class));
~~~

After registering two requests:

~~~java
CompletableFuture<DeliveryResult> a =
        service.send(request("MSG-A"));

CompletableFuture<DeliveryResult> b =
        service.send(request("MSG-B"));

callbacks.get("MSG-B")
        .onSuccess(new DeliveryReceipt("PROV-B"));

assertFalse(a.isDone());

callbacks.get("MSG-A")
        .onFailure(new GatewayUnavailableException("A failed"));
~~~

Tests should assert that **each outcome corresponds to the right `messageId`**, instead of requiring earlier-registered requests to complete first.

`HashMap` here is only accessed on the test thread in a sequential simulation. If multiple threads concurrently register callbacks, use a thread-safe structure or proper synchronization and manage read timing; never share a static `Map` across tests.

## 13. Callbacks on a Worker Thread: Testing Without Sleeping

The `callbackCanRunOnAnotherThreadWithoutSleeping` test extracts the callback with a captor and creates a single-thread executor:

~~~java
ExecutorService executor =
        Executors.newSingleThreadExecutor();

try {
    Future<?> task = executor.submit(
            () -> callback.onSuccess(
                    new DeliveryReceipt("PROV-9")));

    task.get(1, TimeUnit.SECONDS);

    assertEquals(
            expected,
            outcome.get(1, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
}
~~~

In the full test, `callback` is `captor.getValue()` after `verify(gateway).deliver(...)`. Do not create a brand-new callback yourself.

### 13.1. Why Wait on the Worker's `Future<?>`?

`task.get(timeout)` confirms the callback work on the worker finished or threw, and surfaces worker exceptions to the test as `ExecutionException`. `outcome.get(timeout)` then checks the final result promised by the SUT to the caller.

If you only wrote:

~~~java
executor.submit(() -> callback.onSuccess(receipt));

verify(status).markSent("MSG-42", "PROV-9");
~~~

verification can run **before** the worker is scheduled, producing a flaky test. That is a synchronization bug, not a failure of Mockito to record the call.

### 13.2. Thread/Executor Cleanup

A test creating an executor must clean it up. In Java 17:

~~~java
ExecutorService executor =
        Executors.newSingleThreadExecutor();

try {
    // Submit, await result, assert.
} finally {
    executor.shutdownNow();
}
~~~

`shutdownNow` does not roll back side effects that already happened and does not guarantee immediately stopping every task; you should therefore **await task completion with a bound** before cleanup. If graceful shutdown is required, call `shutdown()` followed by `awaitTermination(...)`, and then consider `shutdownNow()` on expiration.

Never let a callback keep running after the test finishes, as it might call mocks used by another test or cause hard-to-reproduce errors.

### 13.3. Do Not Alter Stubbing While a Worker Still Uses the Mock

Set up Mockito stubbing **before** triggering a callback that may run on another thread. Wait for completion before verifying. Calling `reset(mock)`, re-stubbing, or clearing history while a worker invokes the mock is not safe test organization.

Some cross-thread mock interactions can still be recorded, but there must be an explicit synchronization relationship before asserting. Fixing completion timing makes tests more reliable than arbitrarily inflating timeouts.

## 14. Why `Thread.sleep` and `verify(timeout)` Do Not Mean Completion

Anti-pattern:

~~~java
service.send(request);

Thread.sleep(100);

verify(status).markSent("MSG-42", "PROV-9");
~~~

The test assumes work finishes in 100 ms. If CI is busy, the scheduler delays, or the mock provider never actually invokes the callback, the test can fail intermittently. If the machine is fast, the test wastes time waiting.

When the SUT exposes a future, prefer:

~~~java
CompletableFuture<DeliveryResult> outcome =
        service.send(request);

// The callback must be triggered in the fixture before or during the wait.
DeliveryResult actual =
        outcome.get(1, TimeUnit.SECONDS);

assertEquals(expected, actual);
verify(status).markSent("MSG-42", "PROV-9");
~~~

**Condition:** the fixture must ensure the callback gets triggered. If the mock gateway never calls the callback and the test does not trigger it via a captor, the future remains pending and `get(timeout)` throws `TimeoutException`. That signals a bug or broken test setup, not evidence that the provider failed.

### 14.1. When There Is No Future: `CountDownLatch`

A callback API forwarding to a listener might not return a future. In that case, use a bounded completion signal:

~~~java
CountDownLatch callbackFinished = new CountDownLatch(1);

doAnswer(invocation -> {
    DeliveryCallback callback = invocation.getArgument(
            1, DeliveryCallback.class);

    callback.onSuccess(new DeliveryReceipt("PROV-9"));
    callbackFinished.countDown();

    return null;
}).when(gateway).deliver(
        eq(request),
        any(DeliveryCallback.class));

service.send(request);

assertTrue(
        callbackFinished.await(1, TimeUnit.SECONDS));
~~~

This requires importing `java.util.concurrent.CountDownLatch`, `java.util.concurrent.TimeUnit`, and static importing `assertTrue`. This snippet illustrates latches; with the full `DeliveryService`, awaiting `outcome` is a more natural way to observe the result.

**Place the signal after the work being awaited.** If `countDown()` runs before the SUT updates state, the test can still race with the remaining side effects.

### 14.2. Mockito Timeout Verification Is Useful but Limited

Mockito has:

~~~java
verify(status, timeout(1000))
        .markSent("MSG-42", "PROV-9");
~~~

This waits until **a matching invocation is recorded**. It does not necessarily prove the entire callback pipeline finished, the future completed, or downstream effects were committed.

When a reliable completion signal exists, waiting for that signal and then asserting and verifying is usually clearer. `verify(timeout(...))` should only be used when the interaction itself is the meaningful observable signal, and after considering that other side effects might still be running.

## 15. Duplicate Callbacks and the At-Most-Once Requirement

Suppose the provider accidentally calls:

~~~java
callback.onSuccess(new DeliveryReceipt("PROV-9"));
callback.onFailure(new GatewayUnavailableException("duplicate"));
callback.onSuccess(new DeliveryReceipt("PROV-10"));
~~~

Without guards in the SUT, it might:

- Call `markSent` twice with two provider IDs.
- Call `markFailed` after already recording success.
- Emit duplicate events or create duplicate invoices.
- Create inconsistent state between external systems and the database.

In `DeliveryService`, each request creates:

~~~java
AtomicBoolean terminal = new AtomicBoolean(false);
~~~

and each callback does:

~~~java
if (!terminal.compareAndSet(false, true)) {
    return;
}
~~~

so only **the first signal** is processed. `laterDuplicateFailureDoesNotOverrideSuccess` and `laterSuccessDoesNotOverrideFirstFailure` guard the two common orderings.

### 15.1. What Is Guaranteed, and What Is Not?

| Level | Guaranteed by local `AtomicBoolean`? |
| --- | --- |
| A single `send` accepts only one terminal callback | Yes |
| Two threads running callbacks concurrently cannot both pass CAS | Yes |
| One accepted callback leads to one status update in the sample logic | Yes, assuming execution does not crash mid-step |
| Provider sends only one request across the whole system | No |
| DB commits exactly-once across application restarts | No |
| Callback never arrives late or gets redelivered after restart | No |
| Events across multiple JVMs are never duplicated | No |

**Local at-most-once processing differs from distributed exactly-once delivery.** In real systems, use idempotency keys and durable state, define retry/compensation policies, and test via appropriate integration tests.

### 15.2. First-Wins Is Not Every SDK's Default Contract

Some SDKs emit multiple **non-terminal** events, such as `onProgress` or `onRetryScheduled`, before sending a terminal `onSuccess` or `onFailure`. If an SUT treats the very first callback as terminal, it can finish prematurely.

Before applying the CAS pattern, determine which callbacks are terminal and which are progress events; design the state machine accordingly.

## 16. Deeper Error Branches: Receipts and the Status Store

The core suite covers success/failure, yet a success callback can still carry invalid data:

~~~java
callback.onSuccess(null);
~~~

or:

~~~java
callback.onSuccess(new DeliveryReceipt(" "));
~~~

In the sample code, the SUT returns an exceptional future with `IllegalArgumentException` and does not write status:

~~~java
CompletableFuture<DeliveryResult> future =
        service.send(request);

ArgumentCaptor<DeliveryCallback> captor =
        ArgumentCaptor.forClass(DeliveryCallback.class);

verify(gateway).deliver(eq(request), captor.capture());

captor.getValue().onSuccess(new DeliveryReceipt(" "));

ExecutionException error = assertThrows(
        ExecutionException.class,
        () -> future.get(1, TimeUnit.SECONDS));

assertInstanceOf(
        IllegalArgumentException.class,
        error.getCause());

verifyNoInteractions(status);
~~~

Static import `org.junit.jupiter.api.Assertions.assertInstanceOf` is needed for this snippet.

### 16.1. Store Throws When Calling `markSent`

When `status.markSent(...)` throws a `RuntimeException`, the callback catches it and completes the future exceptionally so the future does not hang forever:

~~~java
doThrow(new IllegalStateException("DB unavailable"))
        .when(status)
        .markSent("MSG-42", "PROV-9");
~~~

Then trigger `onSuccess`; assert the future is exceptional and inspect the exception. Do not assume the provider should resend the notification because the status store failed: the provider may have already accepted the operation, requiring a separate reconciliation/idempotency policy.

### 16.2. Store Throws When Calling `markFailed`

If `status.markFailed(...)` also fails, the sample code uses `storageError` as the exceptional cause. That can mask the original error from the provider; this is an **illustrative policy**, not necessarily suitable for every domain.

A production design might preserve both errors, use suppressed exceptions, an outbox, or a dead-letter queue. Write tests for the policy you actually chose, without guessing.

### 16.3. Null Error in `onFailure`

If the provider violates its contract and calls `onFailure(null)`, the code creates `IllegalStateException("Callback failure without cause")` so the future still has a meaningful cause.

This is a different error path from an invalid receipt: it still goes through `markFailed` and completes the future exceptionally per the sample contract.

## 17. Execution Scheduling, Happens-Before, and Race Conditions

When callbacks run on a thread pool, distinguish:

1. **Registration order:** request A was sent before B.
2. **Provider response order:** B may finish before A.
3. **Side-effect vs. future-completion order:** depending on the SUT, some work might continue after the future completes.

Here `markSent/markFailed` runs before `outcome.complete(...)`. `future.get(timeout)` is a reasonable synchronization point for the test to observe the result and the operations performed before completion.

If the code were changed to:

~~~java
outcome.complete(result);
status.markSent(messageId, providerId);
~~~

callers could see the future complete while status is still being written. A test verifying immediately after `get` could race. You must explicitly specify **what level of completion** the future represents and design around that contract.

### 17.1. Using Two Latches to Control a Specific Race Point

If you need to test that the future is still pending when a worker has been created but not yet allowed to invoke the callback:

~~~java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

Future<?> task = executor.submit(() -> {
    started.countDown();

    try {
        if (!release.await(1, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Test worker was not released");
        }
    } catch (InterruptedException error) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(error);
    }

    callback.onSuccess(new DeliveryReceipt("PROV-9"));
});
~~~

On the test side:

~~~java
assertTrue(started.await(1, TimeUnit.SECONDS));
assertFalse(outcome.isDone());

release.countDown();
task.get(1, TimeUnit.SECONDS);
assertEquals(expected, outcome.get(1, TimeUnit.SECONDS));
~~~

**Cleanup is mandatory:** in `finally`, always call `release.countDown()` so the worker is not left stuck if an assertion before release fails, and shut down the executor. The snippet above shows parts of an advanced test, not a standalone class to copy piecemeal out of context.

For normal success/failure scenarios, capturing and calling the callback directly is both easier to read and more stable than spawning real threads.

### 17.2. Do Not Impose Non-Business Ordering

If the domain does not require A to finish before B, do not write tests depending on that scheduling order. Tests should verify **each callback is bound to the right request**; do not turn an accidental JVM schedule into a business rule.

## 18. Timeouts and Cancellation Need Dedicated Contracts

If the mock gateway neither invokes the callback nor throws a registration error:

~~~java
CompletableFuture<DeliveryResult> outcome =
        service.send(request);
~~~

then `outcome` can remain pending indefinitely. In a test:

~~~java
assertThrows(
        TimeoutException.class,
        () -> outcome.get(50, TimeUnit.MILLISECONDS));
~~~

only tests that **the test waited past its limit**. It **does not** make the future complete exceptionally, cancel the request at the gateway, or call `markFailed`.

### 18.1. Production Timeout Is a Separate Terminal Event

A real service may need to define:

- Is the deadline based on a `Clock` or an elapsed-time source?
- Which scheduler triggers the timeout?
- Are callbacks arriving after timeout ignored?
- Does a timeout record `markFailed` or only return an error to the caller?
- Should it auto-retry and does it need an idempotency key?
- Does a timeout error mean provider failure, or an **unknown** state?

If timeout is introduced into the state machine, it competes with `onSuccess` and `onFailure`. You must test who wins and ensure status side effects are never triggered twice.

**This lesson intentionally omits production timeouts from `DeliveryService`**, because the direct topic is controlling success/failure callbacks. Timeouts and cancellations require their own explicit business contracts.

### 18.2. Cancelling the Future Does Not Automatically Cancel the Gateway

~~~java
outcome.cancel(true);
~~~

only affects the caller's future per the `CompletableFuture` API. It does not automatically send a cancellation to the SDK/network. In this lesson's code, a callback arriving after cancellation can still execute status-recording logic because `terminal` is not coupled to cancellation.

If the business requirement is "cancel the request at the provider," you need a cancellation handle or API exposed by the gateway and a dedicated test for that interaction. Do not treat `future.cancel` as a guarantee that network transmission stopped.

## 19. A Variant: SUT Receives a `ResultHandler` from the Caller

Not every SUT returns a `CompletableFuture`. A facade may accept a caller's callback and **forward** the gateway's callback:

~~~java
interface ResultHandler {
    void success(String providerId);
    void failure(Throwable error);
}

final class DeliveryFacade {
    private final DeliveryGateway gateway;

    DeliveryFacade(DeliveryGateway gateway) {
        this.gateway = gateway;
    }

    void send(DeliveryRequest request, ResultHandler handler) {
        gateway.deliver(request, new DeliveryCallback() {
            @Override
            public void onSuccess(DeliveryReceipt receipt) {
                handler.success(receipt.providerId());
            }

            @Override
            public void onFailure(Throwable error) {
                handler.failure(error);
            }
        });
    }
}
~~~

The test can use:

1. `ResultHandler handler = mock(ResultHandler.class)` — the **caller's** callback, which should be verified.
2. `DeliveryFacade service = new DeliveryFacade(gateway)` — the real SUT.
3. `service.send(request, handler)`.
4. `ArgumentCaptor<DeliveryCallback>` capturing the callback **created by the SUT for the gateway**.
5. Trigger `onSuccess` then `verify(handler).success("PROV-9")`.
6. Or trigger `onFailure(error)` then `verify(handler).failure(error)`.

This is a case where **there is a valid reason to mock a callback**: the observer supplied by the caller is a collaborator. Meanwhile, the internal callback created by the SUT must still be triggered for real to execute the forwarding logic.

### 19.1. Choosing the Level of Verification

For a facade, the contract might be "forward success/failure with the right data." There is no need to verify helper ordering or how the lambda was created. `verify(handler).success(...)` and `verify(handler, never()).failure(...)` after triggering are sufficient when testing the success branch.

If the API requires the callback to be called at most once even if the provider reports duplicates, the facade needs guard logic and corresponding tests. The simple facade above **has no guard yet**; do not claim it guarantees at-most-once behavior.

## 20. Mockito APIs and Matcher/Captor Pitfalls

| API | Purpose | Watch out for |
| --- | --- | --- |
| `doAnswer(...).when(gateway).deliver(...)` | Trigger success/failure callback or retain callback | Right choice for `void` methods |
| `doThrow(...).when(gateway).deliver(...)` | Simulate synchronous exception at registration | Does not trigger `onFailure` |
| `ArgumentCaptor<DeliveryCallback>` | Extract callback from gateway call | Capture after Act via `verify` |
| `verify(gateway).deliver(...)` | Proves request was registered | Does not prove callback arrived |
| `verify(status).markSent(...)` | Verifies success side effect | Await callback/completion before verifying |
| `verify(status).markFailed(...)` | Verifies failure side effect | Check cause and `messageId` |
| `verifyNoInteractions(status)` | Forbids all status interactions | Meaningful while in pending state |
| `verify(status, timeout(n))` | Waits for a matching invocation | Does not replace futures/completion signals |
| `when(mock.nonVoid()).thenReturn(...)` | Stubs value-returning method | Cannot be used directly on `void deliver` |

### 20.1. Use `eq` and `any` Consistently

Right:

~~~java
doAnswer(answer)
        .when(gateway)
        .deliver(
                eq(request),
                any(DeliveryCallback.class));
~~~

Wrong:

~~~java
// Mixing a raw value with a matcher in the same invocation.
doAnswer(answer)
        .when(gateway)
        .deliver(
                request,
                any(DeliveryCallback.class));
~~~

Mockito requires all arguments in the same invocation to be written with matchers once a matcher is used for any argument. `eq(request)` preserves exact data checking, while `any(DeliveryCallback.class)` matches any non-null callback of the right type.

### 20.2. Overly Broad Matchers Hide Bad Requests

~~~java
verify(gateway).deliver(
        any(DeliveryRequest.class),
        any(DeliveryCallback.class));
~~~

can pass even if the SUT passed the wrong `messageId`, `destination`, or `body`. If the request is part of the contract, use `eq(expectedRequest)` or `ArgumentCaptor<DeliveryRequest>` to verify the fields.

### 20.3. Do Not Use a Captor Before Act

Only after the SUT calls the gateway does Mockito have an invocation to capture. Keep the lifecycle clear:

~~~text
Arrange -> service.send(request) -> verify(gateway).deliver(...capture())
        -> callback.onSuccess(...) -> Assert/Verify
~~~

Do not pass a mock callback into the SUT and invoke some other callback; the test must execute the SUT's own implementation.

### 20.4. Mind Strict Stubbing

With `MockitoExtension`, unused stubs can cause `UnnecessaryStubbingException`. Validation or deferred-callback tests **do not need `doAnswer`**; only immediate success/failure tests need it.

Do not turn on `lenient()` globally just because one test does not use a stub placed in `@BeforeEach`. Keep setup limited to wiring the SUT; place stubs inside the tests that need them.

## 21. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Gateway verified, yet success branch didn't run | Callback was never triggered | `doAnswer` or capture then `onSuccess` |
| Callback failure test uses `doThrow` on gateway | Simulating a registration error instead | Call `callback.onFailure` |
| `when(gateway.deliver(...))` fails to compile | Method returns `void` | Use `doAnswer`/`doThrow` |
| Future stays pending forever | No callback arrived or SUT never completed it | Trigger callback; await with `get(timeout)` |
| Future assertion passes, yet status isn't done | Future completed before side effect | Define completion per contract, synchronize properly |
| Verify right after submit is flaky | Worker hasn't run callback yet | Await `Future<?>` or `outcome` |
| Two requests receive each other's results | SUT has shared callback/future fields | Keep state per request, map by ID |
| One request writes two statuses | Duplicate callback or race | Terminal guard per contract |
| `AtomicBoolean` still allows duplicates across restarts | Guard is only JVM-local | Durable idempotency |
| `markSent` error leaves future hanging | Callback didn't handle store exception | Complete exceptionally in a controlled manner |
| Null receipt causes confusing NPE | Callback payload not validated | Validate and assert error path |
| Mockito reports matcher misuse | Mixed `eq` with raw argument | Use matchers for all parameters |
| Captor has no value | No invocation yet or captured before Act | Call SUT then verify/capture |
| Callback task still runs after test | Didn't await task/shut down executor | Bounded wait and cleanup |
| Individual test passes, suite fails | Shared mock/`Map`/`Answer`/callback | Fresh fixture per test |
| `future.cancel` yet gateway still sends | Cancel only affects the future | Design gateway cancellation |
| Tests pass, real provider fails | Only mocked adapter, no integration tests | Write separate contract/adapter tests |

### 21.1. Debugging in Five Layers

**Layer 1 — Registration:** did the SUT actually call `gateway.deliver` with the right request and callback?

**Layer 2 — Trigger:** who calls `onSuccess`/`onFailure`? `doAnswer`, captor, or worker? Are we awaiting the right signal?

**Layer 3 — State:** is the future pending, completed, or completed exceptionally? On failure, is the cause right?

**Layer 4 — Side effects:** when and with what data are `markSent`/`markFailed` called? Are forbidden actions absent?

**Layer 5 — Concurrency:** is there shared state, duplicate callbacks, cancellation, or threads still running after the test?

Do not start by increasing `Thread.sleep` or timeouts before checking these layers.

## 22. Practice Exercises

### Exercise 1 — `doAnswer` Success

Stub `DeliveryGateway.deliver` with `doAnswer`, extract the callback at index `1`, and call `onSuccess(new DeliveryReceipt("PROV-42"))`. Assert `DeliveryResult` and verify `markSent`.

### Exercise 2 — `doAnswer` Failure

Trigger `onFailure(new GatewayUnavailableException("timeout"))`. Assert `ExecutionException.getCause()` is the original error, verify `markFailed`, and forbid `markSent`.

### Exercise 3 — Registration Error Differs from Callback Error

Write one test using `doThrow` on `gateway.deliver` and another using `doAnswer` calling `onFailure`. Compare the future and status store interactions.

### Exercise 4 — Capture Callback, Check Pending

Do not stub the gateway. Call `service.send(request)`, capture the callback, assert `future.isDone() == false` and `verifyNoInteractions(status)`. Call `onSuccess` and assert completion.

### Exercise 5 — Late Callback Error

Extract the callback with a captor, call `onFailure` after `send` returns, assert the exceptional cause and `messageId` recorded in status.

### Exercise 6 — Duplicate Callbacks

Call `onSuccess("PROV-9")`, `onFailure(...)`, and `onSuccess("PROV-10")` sequentially on the same callback; verify the initial `providerId` is unchanged and the store only receives the first success.

### Exercise 7 — Error Arriving Before Success

Call `onFailure` then `onSuccess`. Assert the future keeps the first error. Explain when a first-wins policy is unsuitable for SDKs with non-terminal retry events.

### Exercise 8 — Two Requests Out of Order

Store callbacks by ID in a map; trigger request B to succeed before request A fails. Check each future and status maps to the right ID.

### Exercise 9 — Worker Thread Without Sleeping

Extract the callback with a captor and run it on an `ExecutorService`; wait on `Future.get(timeout)` and `outcome.get(timeout)`, then verify. Close the executor in `finally`.

### Exercise 10 — Invalid Receipt

Call `onSuccess(null)` or a receipt with a blank `providerId`. Assert the future completes exceptionally with no status interactions.

### Exercise 11 — No Callback Arrives

Call the SUT with a mock gateway having no behavior. Assert the future is pending, and check `get(timeout)` throws `TimeoutException`. Explain why a test timeout does not mean the SUT timed out on its own.

### Exercise 12 — Callback Forwarded to Caller

Use `DeliveryFacade` and `ResultHandler` from section 19; capture the internal callback, trigger success/failure, and verify the mock handler is called accordingly.

### Exercise 13 — Race in Callback Handling

Simulate two callbacks from two workers using a completion barrier/latch; after both finish, verify the future has only one terminal outcome and status did not execute both branches. Distinguish testing a local race from guaranteeing distributed exactly-once.

### Exercise 14 — Converting a Flaky Test to a Deterministic Test

Replace `Thread.sleep(100); verify(status).markSent(...)` with a completion signal via future or latch. Explain why increasing sleep to 500 ms does not eliminate the race.

### Exercise 15 — Designing Timeout/Cancellation

Propose interfaces for a deadline/scheduler/cancellation handle to model three competing signals: success, failure, and timeout. Specify behavior when a callback arrives after timeout; list the unit tests and integration tests needed.

## 23. End-of-Lesson Checklist

- [ ] Understand the difference between registering a request and receiving a result via callback.
- [ ] Keep the SUT real; mock the gateway and status store at I/O boundaries.
- [ ] Use `doAnswer` for `void` callback methods.
- [ ] Extract the SUT-created callback via `InvocationOnMock.getArgument`.
- [ ] Know that `doThrow` on the gateway simulates a registration error, not a callback failure.
- [ ] Use `ArgumentCaptor<Callback>` to hold the callback and trigger it later.
- [ ] Check that the future is pending before the callback when required by the contract.
- [ ] Verify `onSuccess` leads to the right result and `markSent`.
- [ ] Verify `onFailure` leads to the right cause and `markFailed`.
- [ ] Distinguish `ExecutionException` from `get` and `CompletionException` from `join`.
- [ ] Use `get(timeout)` instead of unbounded waiting or `Thread.sleep`.
- [ ] Never verify right after submitting to a worker without waiting for the callback to finish.
- [ ] Know that callbacks can be synchronously reentrant or invoked from a worker thread.
- [ ] Keep callback/future/terminal state isolated per request.
- [ ] Know that duplicate callbacks require a consistent terminal policy.
- [ ] Do not mistake `AtomicBoolean` for a distributed exactly-once delivery guarantee across JVMs.
- [ ] Know that callbacks for different requests can arrive out of order.
- [ ] Use `eq` and `any` consistently without masking bad request data.
- [ ] Avoid static Maps or shared mocks across tests.
- [ ] Clean up executors and latches whenever tests spawn threads.
- [ ] Do not equate `CompletableFuture.cancel` with cancelling the request at the provider.
- [ ] Do not infer real DB writes or broker delivery solely from Mockito verification.
- [ ] Verify only interactions belonging to the business contract.
- [ ] Know when integration tests are needed for adapters, retries, timeouts, and idempotency.

**Key takeaway:** For APIs returning results via callbacks, **verifying the registration call is not enough to test business branches**. Use Mockito `doAnswer` to trigger `onSuccess` or `onFailure` immediately, or `ArgumentCaptor` to hold the callback and trigger it later. Combine pending-state checks, `CompletableFuture` values/causes, and verification of external side effects; synchronize with futures, tasks, or latches instead of `Thread.sleep`. A solid unit test keeps the SUT real, controls callback timing, and does not depend on network schedules or CPU speed.
