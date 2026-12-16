# Initializing and Closing Resources with `MockitoAnnotations.openMocks`

In Java unit tests, annotations like `@Mock`, `@Spy`, `@Captor`, and `@InjectMocks` help declare test-supporting objects concisely. However, **merely placing an annotation on a field does not automatically initialize that field**. Without using a Mockito integration compatible with the test runner, you must explicitly tell Mockito to process these annotations.

`MockitoAnnotations.openMocks(testInstance)` is one way to do that. The method scans annotated fields in the test object, initializes them, and returns an `AutoCloseable` to **close resources after the test finishes using them**. Understanding this lifecycle properly is especially important when a project has many tests, runs in parallel, or uses mock makers and mocking features that require dedicated resources.

This lesson belongs to the **Mock Creation** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. The goal is to be able to use `openMocks` in JUnit 5, know when to replace it with `MockitoExtension`, avoid resource leaks, and keep unit tests focused on the behavior under test rather than checking every internal interaction.

## 1. What Does `openMocks` Do?

Typical usage signature:

```java
AutoCloseable mocks = MockitoAnnotations.openMocks(this);
```

Inside a test class, `this` is the test object containing fields marked with Mockito annotations.

| Annotation | Role when initialized |
| --- | --- |
| `@Mock` | Creates a mock for a dependency type to stub results and/or verify interactions |
| `@Spy` | Creates a spy wrapping an object with real behavior; use carefully since real calls can occur |
| `@Captor` | Creates an `ArgumentCaptor<T>` to collect arguments during the `verify` step |
| `@InjectMocks` | Attempts to create the object under test and inject existing mocks/spies via constructor, setter, or field as Mockito is able |

`openMocks` primarily **initializes annotated fields** and provides a handle for cleanup. It does not run tests on its own, does not automatically verify `verify(...)`, and is not responsible for defining mock results. The `@InjectMocks` feature is a simple wiring convenience, not a full DI container: if a dependency is missing or cannot be injected, review the initialization approach instead of assuming every field has been wired correctly.

### Why Does the Method Return `AutoCloseable`?

Mockito may use plugins/mock makers with lifecycles that need to be terminated properly. The API documentation recommends keeping the handle returned by `openMocks` and calling `close()` after the test completes, especially when using mock maker mechanisms with dedicated resources or certain mocking features. Therefore, treat the return value as a **resource with a clear lifetime**, rather than ignoring it.

Note: not every simple `@Mock` creates a separate OS-level resource. Closing the handle is a consistent way to manage the lifecycle of the **annotation initialization session**, not evidence that every mock holds a socket, thread, or file to release.

## 2. Standard Lifecycle in JUnit 5

Typically, you open the resource in `@BeforeEach` and close it in `@AfterEach`:

```mermaid
flowchart TD
    A[JUnit creates test instance] --> B["@BeforeEach: openMocks(this)"]
    B --> C["Mockito initializes @Mock, @Captor, @InjectMocks"]
    C --> D["@Test: stubbing, call business code, assertions"]
    D --> E["@AfterEach: close()"]
    E --> F[Test run completes]
```

Basic pattern:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

class ExchangeRateServiceTest {
    @Mock
    RateProvider rateProvider;

    private AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (mocks != null) {
            mocks.close();
        }
    }

    @Test
    void convertsAmountUsingRateFromProvider() {
        when(rateProvider.usdToVnd()).thenReturn(25_000L);
        ExchangeRateService service = new ExchangeRateService(rateProvider);

        assertEquals(50_000L, service.convertUsdToVnd(2));
    }
}

interface RateProvider {
    long usdToVnd();
}

final class ExchangeRateService {
    private final RateProvider rateProvider;

    ExchangeRateService(RateProvider rateProvider) {
        this.rateProvider = rateProvider;
    }

    long convertUsdToVnd(long usd) {
        return usd * rateProvider.usdToVnd();
    }
}
```

**Important points in the example:**

1. `@Mock` marks the `rateProvider` field; `openMocks(this)` is the call that actually initializes the mock.
2. `@BeforeEach` runs before each test, so tests have separate annotation initialization sessions, avoiding accidental reuse of invocations or stubbing across tests.
3. The `mocks` value is held until `@AfterEach`. Do not call `close()` right after `openMocks` and only then start stubbing or running business code.
4. `@AfterEach` is the proper place to clean up even when a test assertion fails. `throws Exception` is a valid way to handle the `AutoCloseable.close()` signature; do not catch and swallow resource-closing errors.
5. The assertion checks the return value; there is no need to add `verify(rateProvider)` if the interaction count with the provider is not a separate requirement of this behavior.

When declaring `mocks` as a test field, keep it at instance scope; do not use `static` to share the handle across tests. Under JUnit Jupiter's default lifecycle (each method gets its own test instance), the pattern above has clear boundaries. If using `@TestInstance(PER_CLASS)` or parallel test execution, take extra care not to reuse a handle/mocks that are active in another test run.

## 3. Complete Example: `@Mock`, `@InjectMocks`, and `@Captor`

Suppose a service processes payments: it calls a payment gateway to get a receipt ID, then records an audit event. The test needs to check the returned receipt ID and the contents of the event sent externally.

Business code (the example uses `record` from Java 16+, compatible with Java 17):

```java
interface PaymentGateway {
    String charge(String orderId, long amountInCents);
}

interface AuditSink {
    void record(PaymentEvent event);
}

record PaymentEvent(String orderId, String receiptId) {}

final class PaymentService {
    private final PaymentGateway paymentGateway;
    private final AuditSink auditSink;

    PaymentService(PaymentGateway paymentGateway, AuditSink auditSink) {
        this.paymentGateway = paymentGateway;
        this.auditSink = auditSink;
    }

    String pay(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Thông tin thanh toán không hợp lệ");
        }

        String receiptId = paymentGateway.charge(orderId, amountInCents);
        auditSink.record(new PaymentEvent(orderId, receiptId));
        return receiptId;
    }
}
```

Unit test with JUnit 5 and Mockito:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaymentServiceTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    AuditSink auditSink;

    @InjectMocks
    PaymentService paymentService;

    @Captor
    ArgumentCaptor<PaymentEvent> eventCaptor;

    private AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (mocks != null) {
            mocks.close();
        }
    }

    @Test
    void returnsReceiptAndRecordsPaymentEvent() {
        when(paymentGateway.charge("ORDER-42", 20_000L))
            .thenReturn("RECEIPT-9");

        String receipt = paymentService.pay("ORDER-42", 20_000L);

        assertEquals("RECEIPT-9", receipt);
        verify(auditSink).record(eventCaptor.capture());

        PaymentEvent sentEvent = eventCaptor.getValue();
        assertEquals("ORDER-42", sentEvent.orderId());
        assertEquals("RECEIPT-9", sentEvent.receiptId());
    }
}
```

Here:

- `@Mock` creates independent collaborators without calling a real payment gateway or audit sink.
- `@InjectMocks` tells Mockito to try creating `PaymentService` and passing the two mocks into its constructor.
- `when(...).thenReturn(...)` gives the service an intentional answer from the gateway; this mock is acting as a **stub** on that call.
- `verify(auditSink).record(eventCaptor.capture())` verifies a meaningful business interaction and retrieves the sent data with `ArgumentCaptor`.
- `mocks.close()` ends the annotation initialization lifecycle **after** the test has executed its assertions and verifications.

This is an example of selective verification: you do not need to verify every internal method. The return value and audit event are behaviors observable by users or external systems. If only testing invalid-input rejection, a mock passed in but unused may merely act as a **dummy**.

**Be careful with `@InjectMocks`:** Mockito tries constructor injection first and may also use setter/field injection depending on the case, but that does not mean it can always construct a valid object. When the dependency structure is complex or wiring needs to be explicit, the following approach is easier to read:

```java
@BeforeEach
void setUp() {
    mocks = MockitoAnnotations.openMocks(this);
    paymentService = new PaymentService(paymentGateway, auditSink);
}
```

To use this alternative, declare `PaymentService paymentService;` **without `@InjectMocks`**. Use only one way to initialize the service to avoid duplicate wiring. Explicit constructor injection often helps detect missing dependencies as soon as the test is written.

## 4. When to Add `openMocks`, and When Not To?

| Mock creation approach | Need to call `openMocks` manually? | Who manages the lifecycle? |
| --- | --- | --- |
| Fields with `@Mock`/`@Captor`, no Mockito extension or runner | **Yes** | The test opens with `openMocks(this)` and closes the handle |
| Only calling `Mockito.mock(SomeType.class)` directly in the test | **No** | There is no annotation initialization session via `openMocks` |
| Using `@ExtendWith(MockitoExtension.class)` in JUnit 5 | **No** | The Mockito extension initializes and manages the annotation lifecycle |
| JUnit 4 using `MockitoJUnitRunner` or `MockitoRule` | Normally **no** | The runner/rule handles JUnit 4 integration |
| Manually using `Mockito.mockStatic(...)`/`mockConstruction(...)` | **Not via `openMocks`** | Close these scopes directly with `close()` or try-with-resources |

Key distinction: **`Mockito.mock(...)` creates a mock directly, whereas `MockitoAnnotations.openMocks(...)` processes annotated fields on a test object**. If a test class has no annotations needing initialization, adding `openMocks` usually brings no benefit.

### `MockitoExtension` Is Usually Cleaner in JUnit 5

If the project already includes `org.mockito:mockito-junit-jupiter`, the standard integration approach is:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ExchangeRateServiceWithExtensionTest {
    @Mock
    RateProvider rateProvider;

    @Test
    void convertsAmountUsingRateFromProvider() {
        when(rateProvider.usdToVnd()).thenReturn(25_000L);
        ExchangeRateService service = new ExchangeRateService(rateProvider);

        assertEquals(50_000L, service.convertUsdToVnd(2));
    }
}
```

The extension handles initializing annotated fields, managing the lifecycle, and integrating Mockito's stubbing/strictness checks with JUnit Jupiter. With this approach, **do not also write `@BeforeEach openMocks(this)` or `@AfterEach close()` for the same fields**: doing so can recreate mocks at the wrong time and disrupt the lifecycle.

`openMocks` remains useful when tests do not run through a Mockito extension/runner, when writing custom fixtures, or when the integration environment requires manual annotation management. Choosing the extension or manual management should be consistent within a test class.

## 5. Using try-with-resources to Limit Scope

For a test that manages annotations itself and does not need to share the initialization session across lifecycle hooks, you can hold the resource in a `try` block:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

class ShortLivedMocksTest {
    @Mock
    RateProvider provider;

    @Test
    void convertsAmount() throws Exception {
        try (AutoCloseable ignored = MockitoAnnotations.openMocks(this)) {
            when(provider.usdToVnd()).thenReturn(25_000L);
            ExchangeRateService service = new ExchangeRateService(provider);

            assertEquals(75_000L, service.convertUsdToVnd(3));
        }
    }
}
```

`try-with-resources` automatically calls `close()` when exiting the block, even if an assertion throws an error. All stubbing, calls to the system under test, and related verification steps must stay **inside** the block. When multiple tests in the same class need the same setup, `@BeforeEach`/`@AfterEach` is usually less repetitive.

**Do not close immediately:**

```java
// Do not write this:
MockitoAnnotations.openMocks(this).close();
// ... and then use @Mock / @Spy to run the test.
```

The approach above ends the initialization session before the test code finishes using potentially related resources. The `AutoCloseable` value must live until the end of the mock usage scope.

## 6. Cases Requiring Separate Resource Management

### 6.1. `mockStatic` and `mockConstruction`

If a test explicitly opens a static mock or constructor mock, each returned scope object must be closed **separately**; the handle from `openMocks` does not replace closing those scopes.

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

final class RequestIds {
    static String next() {
        return "generated";
    }
}

class RequestIdsTest {
    @Test
    void usesScopedStaticMock() {
        try (MockedStatic<RequestIds> ids = mockStatic(RequestIds.class)) {
            ids.when(RequestIds::next).thenReturn("FIXED-42");
            assertEquals("FIXED-42", RequestIds.next());
        }
        assertEquals("generated", RequestIds.next());
    }
}
```

A static mock scope is usually bound to the thread that created it; to prevent cross-test interference, do not let this scope outlive the test and do not share it as a global variable. `MockedConstruction<T>` is a similar scope that must be closed (try-with-resources can be used). If your Mockito version, mock maker, or JVM does not support this type of mocking, address environment compatibility first; `openMocks` does not automatically enable every mocking capability.

### 6.2. Spies Can Execute Real Behavior

`@Spy` is also processed by `openMocks`, but a spy does not mean the same thing as a pure mock. When stubbing a spy, the form `when(spy.realMethod()).thenReturn(...)` **can invoke the real method right at configuration time**. To avoid that when appropriate:

```java
doReturn("test-value").when(spy).readValue();
```

This snippet illustrates the syntax: `spy` is an already created spy, `readValue()` is a method of the spied object, and `org.mockito.Mockito.doReturn` must be imported according to project conventions. Do not use a spy merely to check results that a simple fake or mock already satisfies.

## 7. Common Lifecycle Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `@Mock` field is still `null` when entering the test | `openMocks` not called, extension/runner not used, or setup did not run | Ensure the hook is recognized by JUnit and `openMocks(this)` runs before the test |
| `NullPointerException` on a dependency inside `@InjectMocks` service | Injection failed or a dependency was missed | Prefer building the service via an explicit constructor to catch missing dependencies |
| Mocks are created, but plugin errors occur when running multiple tests | Possible mock maker, resource, or classpath issue | Check the root cause, Mockito/Byte Buddy/JDK versions, and call `close()` at the right time |
| Tests depend on execution order or affect the next test | Shared state, unclosed static mock, shared fixture, or shared scope | Open and close per-test; do not share mutable mocks across tests |
| Mockito creates mocks twice, stubs suddenly stop taking effect | Combining `MockitoExtension` with `openMocks` or reopening after stubbing | Pick exactly one annotation initialization mechanism |
| Errors hidden by an empty `catch` in `tearDown` | Swallowing exceptions from `close()` | Let JUnit report teardown errors; use `throws Exception` or handle exceptions intentionally |
| Legacy code uses `MockitoAnnotations.initMocks(this)` | Deprecated old API; equivalent to closing the handle immediately after opening | Migrate to `openMocks` and keep the handle until `@AfterEach`, or use `MockitoExtension` |

If a test uses `@BeforeEach` and fields are still `null`, check the `org.junit.jupiter.api.BeforeEach` import and JUnit Jupiter configuration. Accidentally mixing JUnit 4's `@Before` with JUnit 5's `@Test` can cause setup not to run as expected.

**Do not blame every error on a missing `close()`.** `Could not initialize plugin: org.mockito.plugins.MockMaker`, `NoSuchMethodError`, or agent attach failures can also come from incompatible dependencies or JVMs. Inspect the stack trace and runtime classpath before changing test code.

## 8. Principles for Maintainable Tests

1. **Manage lifecycle within the right scope:** with manual initialization, one `openMocks` session per test run; close in `@AfterEach` or upon leaving try-with-resources.
2. **Choose one initialization site:** use manual `openMocks` **or** `MockitoExtension` for the same test class; avoid running both simultaneously.
3. **Keep dependencies explicit:** `@InjectMocks` is convenient, but if injection flow is unclear, an explicit constructor is easier to review.
4. **Stub just enough:** only `when(...).thenReturn(...)` the answers the scenario actually uses; do not add stubs just to cover every method.
5. **Verify purposefully:** focus on return values and interactions with important boundaries; use `ArgumentCaptor` when you need to inspect sent data, rather than verifying every implementation step.
6. **Keep mocks simple:** use mock/stub, dummy, fake, or spy according to each test's role; do not mock pure data when a regular value object suffices.
7. **Diagnose the right class of error:** a `NullPointerException` from an uninitialized annotated field differs from a Byte Buddy plugin error, and both differ from a business assertion failure.

### Self-Check

**Question 1.** In JUnit 5 without `MockitoExtension`, a test class has `@Mock PaymentGateway gateway;` but the test gets `gateway == null`. What should you check first?

**Answer:** ensure `MockitoAnnotations.openMocks(this)` runs before the test (for example, in `@BeforeEach`); keep the handle and close it in `@AfterEach`.

**Question 2.** Should you write `MockitoAnnotations.openMocks(this).close()` in `@BeforeEach` to avoid forgetting to close it?

**Answer:** no; doing so closes the handle too early. Store the `AutoCloseable` as a field to close after the test or use try-with-resources around the test operations.

**Question 3.** If you already use `@ExtendWith(MockitoExtension.class)`, do you also need to call `openMocks`?

**Answer:** no. The extension already manages annotations and lifecycle; calling it again can create duplicate mocks.

**Question 4.** Can you just close the handle from `openMocks` and ignore a manually opened `MockedStatic`?

**Answer:** no. `MockedStatic` is an independent scope and must be closed directly, ideally with try-with-resources.

**Remember:** `MockitoAnnotations.openMocks(this)` **initializes annotated fields** and returns an `AutoCloseable` to **end the initialization session after the test completes**. In JUnit Jupiter, `@BeforeEach` + `@AfterEach` is the explicit manual pattern; `MockitoExtension` is a more convenient integrated option when configured. Proper lifecycle management keeps Mockito unit tests isolated and stable during refactoring.