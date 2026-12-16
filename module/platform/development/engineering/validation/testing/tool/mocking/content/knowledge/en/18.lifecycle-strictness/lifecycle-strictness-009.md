# Avoid Using `reset` to Compensate for Shared-State Test Design

## 1. Why would a test need to reset a mock before running?

Imagine a Java test group with two scenarios:

- Scenario A: catalog returns price 120.00 and the service calculates the total successfully.
- Scenario B: catalog throws an error, and the service must stop without publishing a notification.

When run **individually**, each test passes. Yet when running the **entire class**, test B fails because the mock still remembers calls or stubbings from test A. The author decides to add:

~~~java
@BeforeEach
void setUp() {
    reset(catalog);
}
~~~

After that change, the tests may turn green again in sequential execution. Still, the critical question is: **why do two tests own the same mock in the first place?**

`Mockito.reset(mock)` clears stubbing and interaction history managed by Mockito on that mock. It **does not** create an independent test fixture, does not clear state in objects outside the mock, does not undo I/O, and does not make a shared mock safe for parallel execution.

This lesson belongs to the **Lifecycle and Strictness** chapter in the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module practices using test doubles and Mockito to isolate dependencies in Java unit tests, from stubbing and argument matchers to `verify` and `ArgumentCaptor`, while distinguishing mock, stub, fake, and spy. This lesson focuses on **avoiding using `reset` to hide a test design that shares state at the wrong scope**.

After this lesson, you will be able to:

1. Spot situations where tests become order-dependent from sharing mocks, stubbings, or Answers.
2. Distinguish `reset(mock)`, `clearInvocations(mock)`, and **initializing a fresh mock**.
3. Write JUnit Jupiter fixtures with `MockitoExtension`, `@Mock`, and `@BeforeEach` so each test owns its own state.
4. Keep strict stubbing helpful instead of using reset or lenient to hide unused stubs.
5. Understand why reset does not solve issues with fakes, spies, static mocks, mutable objects, and asynchronous tasks.
6. Design tests with multiple SUT calls in **one scenario** without resetting in between.
7. Use reset only when there is a specific, scoped, and documented technical reason.

## 2. Desired lifecycle: each test is an independent scenario

A unit test using Mockito usually follows this flow:

~~~mermaid
flowchart LR
    A["Create fresh mocks"] --> B["Assemble real SUT"]
    B --> C["Minimal stubbing"]
    C --> D["Call SUT"]
    D --> E["Assert results"]
    E --> F["Verify required effects"]
    F --> G["MockitoExtension finishes test"]
~~~

For another test, the flow starts **over from Create**, instead of reusing old mocks:

~~~text
Test A
  StockMock A, PriceMock A, PublisherMock A
  -> stub A -> act A -> assert A -> verify A -> finish

Test B
  StockMock B, PriceMock B, PublisherMock B
  -> stub B -> act B -> assert B -> verify B -> finish
~~~

Each test should be independent by these criteria:

- Running alone or with the whole class yields the same result.
- Changing test order does not change results.
- Interaction history in test A never breaks verification in test B.
- Stubbing in test A never causes test B to receive the wrong response.
- A test never needs to wait for a previous test to create data, and never needs to reset a singleton mock to "clean up".
- When running in parallel, no test has the power to wipe mock state that another test is using.

**Independence does not mean each test calls the SUT only once.** A caching, retry, or idempotency scenario may require multiple calls in **the same test**. What to avoid is turning **two different tests** into two stages of one shared-state workflow.

## 3. Three commonly confused operations: reset, clearInvocations, and creating new

| Approach | Mock stubbing | Invocation history | State outside Mockito | Suitable purpose |
| --- | --- | --- | --- | --- |
| `reset(mock)` | **Cleared** | **Cleared** | **Not cleared** | Special cases needing to reuse the same mock while restarting configuration |
| `clearInvocations(mock)` | **Kept** | **Cleared** | **Not cleared** | Boundary between two phases in the same scenario when genuinely needed |
| Creating new `mock(Port.class)` | New mock, no old stubs | New empty history | Does not auto-reset other fakes/singletons | **Preferred** for independent tests |
| `@Mock` with `MockitoExtension` | Managed separately per test run | Managed separately per test run | Does not auto-fix static state created by tests | **Preferred** in JUnit Jupiter |

Example with a price mock:

~~~java
PricePort prices = mock(PricePort.class);

when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

prices.unitPrice("BOOK-01");

reset(prices);

// After reset, price stub and prior call history are gone.
BigDecimal value = prices.unitPrice("BOOK-01"); // Default null.
verify(prices).unitPrice("BOOK-01");           // Sees only the call after reset.
~~~

Key takeaways:

- **Reset is not rollback:** it does not erase SUT actions from the outside world.
- **Reset does not reinitialize the SUT:** fields, caches, collections, and state inside the SUT remain as before.
- **Reset is not synchronization:** two threads/tests sharing one mock can interfere with each other when one calls reset.
- **Reset does not turn previously executed code into an independent test.**

### 3.1. When does clearInvocations differ from reset?

~~~java
PricePort prices = mock(PricePort.class);
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

prices.unitPrice("BOOK-01");

clearInvocations(prices);

// Stubbing remains intact.
assertEquals(
        new BigDecimal("120.00"),
        prices.unitPrice("BOOK-01"));

// History contains only calls after clearInvocations.
verify(prices).unitPrice("BOOK-01");
~~~

`clearInvocations` only refreshes the invocation history on the mock; it does not remove stubbed responses. This can mislead readers of a test: the earlier call still happened, it is simply no longer in the history visible to verification.

## 4. Anti-pattern: sharing a static mock across multiple tests

The following example illustrates an **anti-pattern**, not a pattern to follow:

~~~java
class SharedPriceTests {
    // ANTI-PATTERN: two tests share one mock holding mutable state.
    private static final PricePort SHARED_PRICES =
            mock(PricePort.class);

    @Test
    void firstScenario() {
        when(SHARED_PRICES.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        SHARED_PRICES.unitPrice("BOOK-01");

        verify(SHARED_PRICES).unitPrice("BOOK-01");
    }

    @Test
    void secondScenario() {
        when(SHARED_PRICES.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("130.00"));

        SHARED_PRICES.unitPrice("BOOK-01");

        // May see the call from firstScenario, leading to
        // call-count failures or order-dependent results.
        verify(SHARED_PRICES).unitPrice("BOOK-01");
    }
}
~~~

If the first test runs first, the shared history may already contain one `unitPrice("BOOK-01")` call. In the second test, without wiping history, `verify(...).unitPrice(...)` can see more than one matching call.

The problem goes well beyond call counts:

- One test can overwrite another test's stubbing.
- Mockito strictness struggles to determine which scenario owns a stub.
- Parallel test runs can interact with the same mock at unpredictable times.
- If the mock returns a shared mutable object, resetting the mock does not restore that object.

### 4.1. Why adding reset in @BeforeEach is still a weak design

~~~java
class SharedPriceTests {
    private static final PricePort SHARED_PRICES =
            mock(PricePort.class);

    @BeforeEach
    void cleanSharedMock() {
        reset(SHARED_PRICES);  // Merely hides that the mock is shared.
    }

    // Tests keep using SHARED_PRICES.
}
~~~

Under sequential execution, reset can wipe stubbing and history before each test. Yet **why manage a shared resource across independent unit tests at all?**

Moreover, under parallel execution:

~~~text
Thread A - Test A: stubs SHARED_PRICES
Thread A - Test A: about to call SUT
Thread B - Test B: reset(SHARED_PRICES)
Thread A - Test A: SUT calls mock -> A's stub is gone
~~~

Test A can receive a default `null` response and fail even though production code did not change. Adding `synchronized` or forcing JUnit onto one thread reduces the symptom while keeping an interdependent fixture design.

**The right fix:** each test owns its own mocks; do not turn tests into writers sharing one common "state board".

## 5. Why can reset hide signs of flawed test design?

A Mockito mock manages two visible parts:

1. **Stubbings:** rules used to produce responses.
2. **Invocations:** call history checked by `verify`.

Calling `reset(mock)` deletes both. As a result, a test can lose evidence of a bug:

~~~java
// Suppose the SUT actually called the payment gateway before this point.
service.handle(request);

// Wipes history, erasing evidence that the interaction occurred.
reset(payments);

// Verification after reset can no longer observe the earlier invocation.
verifyNoInteractions(payments);
~~~

If you want to prove the SUT did not call the payment gateway, verify **no interactions after running the SUT and before clearing history**. A `verifyNoInteractions` call after `reset` does not prove the action did not happen earlier.

In a strict test, reset can also remove stubbings or invocations from the expected lifecycle validation, making diagnosis harder. Instead of fixing setup order or logic branches, you are erasing the evidence.

### 5.1. Reset does not clear state inside the SUT

~~~java
class InMemoryCounter {
    private int totalCalls;

    void increment() {
        totalCalls++;
    }

    int value() {
        return totalCalls;
    }
}
~~~

If the SUT holds an `InMemoryCounter` and the test only resets collaborator mocks, `totalCalls` stays intact. Similarly:

- Caches inside the service are not cleared.
- Collections in a fake repository are not cleared.
- External history such as files, databases, and message queues is not reversed.
- Counters inside a reused `Answer` instance are not reinitialized simply because Mockito reset the mock.

That is why **the lifecycle of the entire fixture** needs to be designed, not only the lifecycle of mocks.

## 6. Giving fixtures the right ownership scope

A helpful rule: **any object with mutable state belonging to a test scenario should be created within that scenario's lifecycle**.

| Object | Appropriate creation place | Why |
| --- | --- | --- |
| Mockito mock of a gateway | `@Mock` field with `MockitoExtension` or local `mock(...)` | No shared stubs/history |
| Real SUT | `@BeforeEach` or inside `@Test` | Does not retain cache/state from other tests |
| Stateful `Answer` | Local variable in `@Test` or created fresh in `@BeforeEach` | Counters and lists start from zero |
| In-memory fake repository | Created fresh in `@BeforeEach` or `@Test` | Data does not bleed into other tests |
| Immutable request object | Created fresh or reused if truly free of mutable state | Stable data |
| `MockedStatic` controller | `try-with-resources` right inside the test | Closes scope accurately |
| DB/broker connections in integration tests | Fixtures/test containers with explicit cleanup | Manages resources outside unit tests |

You can reuse **pure data builders** like `validRequest()` across tests. That is completely different from reusing a mock with interaction history or a fake containing mutable data.

## 7. Running example: CheckoutService with three dependencies

We test a checkout service:

1. Validate inputs: order ID, SKU, customer ID, quantity, and price.
2. Check inventory via `StockPort`.
3. Look up unit price via `PricePort`.
4. Calculate total amount.
5. Ask `ReceiptPort` to publish a receipt.

No real database, pricing system, or message broker is used in unit tests; every I/O boundary is replaced by a mock, while `CheckoutService` is the real class.

~~~mermaid
flowchart TD
    A["CheckoutService.checkout(request)"] --> B{"Valid request?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["StockPort.hasAvailable"]
    D --> E{"Enough stock?"}
    E -- "No" --> F["OutOfStockException"]
    E -- "Yes" --> G["PricePort.unitPrice"]
    G --> H{"Valid price returned?"}
    H -- "No" --> I["Propagate error, do not publish"]
    H -- "Yes" --> J["Compute CheckoutReceipt"]
    J --> K["ReceiptPort.publish"]
    K --> L["Return receipt"]
~~~

### 7.1. Java 17 production code

Save to `src/main/java/com/example/checkout/CheckoutService.java`:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Objects;

public final class CheckoutService {
    private final StockPort stock;
    private final PricePort prices;
    private final ReceiptPort receipts;

    public CheckoutService(
            StockPort stock, PricePort prices, ReceiptPort receipts) {
        this.stock = Objects.requireNonNull(stock);
        this.prices = Objects.requireNonNull(prices);
        this.receipts = Objects.requireNonNull(receipts);
    }

    public CheckoutReceipt checkout(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid checkout request");
        }

        if (!stock.hasAvailable(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()),
                "Unit price is required");

        if (unitPrice.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Unit price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        CheckoutReceipt receipt = new CheckoutReceipt(
                request.orderId(),
                request.customerId(),
                request.sku(),
                request.quantity(),
                unitPrice,
                total);

        receipts.publish(receipt);
        return receipt;
    }
}

record CheckoutRequest(
        String orderId, String customerId,
        String sku, int quantity) {}

record CheckoutReceipt(
        String orderId, String customerId,
        String sku, int quantity,
        BigDecimal unitPrice, BigDecimal total) {}

interface StockPort {
    boolean hasAvailable(String sku, int quantity);
}

interface PricePort {
    BigDecimal unitPrice(String sku);
}

interface ReceiptPort {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}
~~~

This class intentionally contains no global data or caches to help separate **test fixture bugs** from business behavior. Real systems may need idempotency, transactions, outboxes, and synchronization; mocks do not replace integration tests across those boundaries.

### 7.2. Gradle configuration

Example with Java 17, JUnit Jupiter, and Mockito 5 in `build.gradle` (Groovy DSL):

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

These are fixed illustrative versions and **do not imply they are the latest releases**.

File layout:

~~~text
src/
├── main/java/com/example/checkout/
│   └── CheckoutService.java
└── test/java/com/example/checkout/
    └── CheckoutServiceTest.java
~~~

Learners can run:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.checkout.CheckoutServiceTest'
~~~

## 8. Proper structure: MockitoExtension + @Mock + fresh SUT

A test pattern needing no `reset`:

~~~java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockPort stock;
    @Mock PricePort prices;
    @Mock ReceiptPort receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(stock, prices, receipts);
    }

    // Each @Test creates stubbings only for its own scenario.
}
~~~

On every test run, `MockitoExtension` manages the respective mocks; `@BeforeEach` assembles a new `CheckoutService`, and no collaborator ever needs resetting.

### 8.1. Do not stub everything in @BeforeEach

A style many people start with:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, prices, receipts);

    when(stock.hasAvailable("BOOK-01", 2)).thenReturn(true);
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
}
~~~

Yet a test checking **invalid input** stops before calling stock or prices. Those stubs go unused. Under Mockito strict stubs, the test can report `UnnecessaryStubbingException`.

Do not call `reset(stock, prices)` at the end of the test to hide unused stubbing. Instead, keep `@BeforeEach` strictly for assembling the SUT; **declare stubbing in the tests that actually use it**.

### 8.2. Does @InjectMocks replace reset?

`@InjectMocks` can help instantiate the SUT and inject mocks into it. Yet it is not a solution for static state outside Mockito, nor does it guarantee every collaborator was replaced as you expect. For small examples, an explicit constructor is easier to inspect:

~~~java
service = new CheckoutService(stock, prices, receipts);
~~~

What matters is not whether `@InjectMocks` is used, but that **each test has its own fixture and the SUT uses that test's exact mocks**.

## 9. Complete test suite without reset

Create `src/test/java/com/example/checkout/CheckoutServiceTest.java`:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockPort stock;
    @Mock PricePort prices;
    @Mock ReceiptPort receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(stock, prices, receipts);
    }

    private CheckoutRequest request() {
        return new CheckoutRequest(
                "ORD-42", "CUS-9", "BOOK-01", 2);
    }

    private CheckoutReceipt receipt(BigDecimal price) {
        return new CheckoutReceipt(
                "ORD-42", "CUS-9", "BOOK-01", 2,
                price, price.multiply(BigDecimal.valueOf(2)));
    }

    @Test
    void publishesCorrectReceiptOnSuccess() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        CheckoutReceipt actual = service.checkout(request());

        CheckoutReceipt expected =
                receipt(new BigDecimal("120.00"));

        assertEquals(expected, actual);
        verify(receipts).publish(expected);
    }

    @Test
    void rejectsInvalidRequestWithoutTouchingDependencies() {
        CheckoutRequest invalid =
                new CheckoutRequest("ORD-42", "", "BOOK-01", 2);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(invalid));

        verifyNoInteractions(stock, prices, receipts);
    }

    @Test
    void doesNotQueryPriceOrPublishWhenStockIsMissing() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> service.checkout(request()));

        verify(stock).hasAvailable("BOOK-01", 2);
        verifyNoInteractions(prices, receipts);
    }

    @Test
    void doesNotPublishWhenPriceGatewayFails() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenThrow(new IllegalStateException("Price unavailable"));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(request()));

        assertEquals("Price unavailable", error.getMessage());
        verifyNoInteractions(receipts);
    }

    @Test
    void propagatesPublisherFailure() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(new BigDecimal("120.00"));

        CheckoutReceipt expected =
                receipt(new BigDecimal("120.00"));

        doThrow(new IllegalStateException("Queue unavailable"))
                .when(receipts)
                .publish(expected);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(request()));

        assertEquals("Queue unavailable", error.getMessage());
        verify(receipts).publish(expected);
    }

    @Test
    void supportsTwoBusinessCallsWithinOneScenario() {
        when(stock.hasAvailable("BOOK-01", 2))
                .thenReturn(true);
        when(prices.unitPrice("BOOK-01"))
                .thenReturn(
                        new BigDecimal("120.00"),
                        new BigDecimal("130.00"));

        CheckoutReceipt first = service.checkout(request());
        CheckoutReceipt second = service.checkout(request());

        assertEquals(
                receipt(new BigDecimal("120.00")), first);
        assertEquals(
                receipt(new BigDecimal("130.00")), second);

        verify(stock, times(2)).hasAvailable("BOOK-01", 2);
        verify(prices, times(2)).unitPrice("BOOK-01");

        ArgumentCaptor<CheckoutReceipt> sent =
                ArgumentCaptor.forClass(CheckoutReceipt.class);
        verify(receipts, times(2)).publish(sent.capture());

        assertEquals(
                List.of(first, second),
                sent.getAllValues());
    }
}
~~~

### 9.1. Successful test needs no reset at start or end

- **Create:** `MockitoExtension` creates the corresponding mocks; `@BeforeEach` creates the real SUT.
- **Stub:** two needed responses from stock and prices.
- **Act:** call `service.checkout(request())`.
- **Assert:** verify total equals 240.00 and receipt fields.
- **Verify:** verify publisher was asked to publish the receipt once.

There are no leftovers from other tests to clean up, because no mock is shared across tests.

### 9.2. Invalid-input test has zero stubs

In `rejectsInvalidRequestWithoutTouchingDependencies`, business validation must stop before any I/O. Declaring no stubbing at all is **right**. `verifyNoInteractions(...)` proves no port was called, without needing to reset prior history.

### 9.3. Out-of-stock test configures only one port

In the out-of-stock branch, catalog and publisher are never called. Therefore, only stock is stubbed to return false. Pre-configuring price stubs in shared setup can cause strict stubs to report those stubs as unused.

### 9.4. Two checkouts in one test still need no reset

`supportsTwoBusinessCallsWithinOneScenario` intentionally calls the SUT twice because the test checks data changes across turns. The right approach is keeping the same mocks **within one scenario**, using consecutive stubbing and verifying total counts:

~~~java
when(prices.unitPrice("BOOK-01"))
        .thenReturn(
                new BigDecimal("120.00"),
                new BigDecimal("130.00"));
~~~

After two calls, `ArgumentCaptor` retrieves both immutable `CheckoutReceipt` instances created by the SUT. No reset is needed between the two checkouts, because **the full history** is the evidence for that scenario.

## 10. Strict stubbing: protecting clean fixtures instead of resetting

With `@ExtendWith(MockitoExtension.class)`, Mockito Jupiter's standard configuration uses `Strictness.STRICT_STUBS`. This mechanism helps catch certain unused stubbings or calls whose arguments diverge from stubs.

Two common errors:

| Error | Common meaning | Fix direction |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Test declared a stub without using it | Remove the unused stub or inspect the SUT branch |
| `PotentialStubbingProblem` | Actual call did not match stubbed arguments under strict mode | Compare input, matchers, and business values |

Shared fixture example:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, prices, receipts);

    when(stock.hasAvailable("BOOK-01", 2))
            .thenReturn(true);
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
}
~~~

When a test checks only validation, both stubs can go unused. **That is a valuable warning**, not a reason to use reset or `lenient()` indiscriminately.

### 10.1. Strict mode does not replace assertions

`STRICT_STUBS` does not know the total must be 240.00. It only helps govern stub usage. Tests still need:

~~~java
assertEquals(expected, actual);
verify(receipts).publish(expected);
~~~

In some situations, strictness is triggered by tooling at test completion, or reports early upon a stubbing mismatch. Do not assume every strictness error happens at the end of the test.

### 10.2. Using reset to "clean" unused stubs destroys the signal

A wrong fix:

~~~java
@Test
void invalidInput() {
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));

    assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(
                    new CheckoutRequest("", "CUS-9", "BOOK-01", 2)));

    reset(prices); // Wipes an unused stub instead of explaining why it exists.
}
~~~

If a stub is flagged as unnecessary, **delete the `when(...)` line**. Why construct a response that the validation branch can never use? Removing the stub leaves the test shorter and clearer in intent.

### 10.3. When can lenient be acceptable?

There are cases where a legacy fixture is constrained to share stubbings that go unused in a few branches. Mockito provides `lenient()`, yet it must be applied narrowly and with justification:

~~~java
lenient()
        .when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));
~~~

This is not a substitute for splitting fixtures. In new code, prefer creating stubs in the tests that need them; keep strictness warnings to catch inconsistencies.

## 11. `@BeforeEach` should build fixtures, not implicit couplings

`@BeforeEach` is the right place to:

- Instantiate the real SUT from freshly created mocks.
- Create sample requests or **fresh** in-memory fakes if many tests need them.
- Set minimal baseline state that **every test** is guaranteed to use, if truly needed.

Be cautious about:

- Stubbing all methods "for convenience".
- Creating a shared `Answer` with a counter that is never properly reset.
- Using a `static` list to store event history.
- Resetting static/singleton mocks instead of providing fresh fixtures.

A clear alternative is a named helper method:

~~~java
private void stubSuccessfulCheckout() {
    when(stock.hasAvailable("BOOK-01", 2)).thenReturn(true);
    when(prices.unitPrice("BOOK-01"))
            .thenReturn(new BigDecimal("120.00"));
}
~~~

Call the helper **only in tests on the success branch**:

~~~java
@Test
void happyPath() {
    stubSuccessfulCheckout();
    CheckoutReceipt result = service.checkout(request());
    assertEquals(new BigDecimal("240.00"), result.total());
}
~~~

That way the validation test does not accidentally inherit an unused stub. Inside the helper, avoid setting up more than the explicit needs of the test group calling it.

## 12. JUnit PER_METHOD, PER_CLASS, and @Mock

JUnit Jupiter defaults to `PER_METHOD` test-instance lifecycle: each test method executes on a new test class instance. Combined with `MockitoExtension`, `@Mock` fields are initialized appropriately for each execution.

~~~java
@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PricePort prices;

    @Test
    void caseA() {
        // Uses prices provisioned for caseA.
    }

    @Test
    void caseB() {
        // Uses prices provisioned for caseB.
    }
}
~~~

If switching to:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ExampleTest {
    // One test class instance can be reused multiple times.
}
~~~

pay attention to fields **you create and retain yourself**, especially singleton fixtures, fake repositories, stateful Answers, and mutable lists. `PER_CLASS` does not mean Mockito-managed fields must share one mock forever; mock creation behavior depends on extension mechanics and initialization timing. The biggest risk lies in stateful objects you **deliberately** retain outside individual tests.

### 12.1. Parameterized tests also need independent fixtures

`@ParameterizedTest` executes across multiple datasets. Each invocation should have its own mocks and state; do not use a static `Answer` so that later datasets inherit call counts from earlier ones.

If a test uses an editable in-memory dataset, create a copy or fresh fixture per invocation. Do not use `@TestMethodOrder` to turn each data row into one step of a giant scenario.

### 12.2. @Nested and shared setup

`@Nested` helps group scenarios in JUnit. Still, nested tests must not rely on each other's stubbings or invocations. Place shared setup at the group level when every test in the group actually uses it; if one test intentionally checks zero interactions, do not pack stubs into that group's setup.

## 13. Stateful Answer: resetting a mock does not reset a shared Java counter

A Mockito `Answer<T>` can maintain state:

~~~java
import java.math.BigDecimal;
import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class PriceSequence implements Answer<BigDecimal> {
    private int calls;

    @Override
    public BigDecimal answer(InvocationOnMock invocation) {
        calls++;
        return BigDecimal.valueOf(100L + calls);
    }

    int calls() {
        return calls;
    }
}
~~~

If tests use:

~~~java
static final PriceSequence SHARED_SEQUENCE =
        new PriceSequence();

@BeforeEach
void setUp() {
    reset(prices);
    when(prices.unitPrice("BOOK-01"))
            .thenAnswer(SHARED_SEQUENCE);
}
~~~

then `reset(prices)` **does not reset `SHARED_SEQUENCE.calls` to 0**. Even if a fresh mock is supplied to the test, wiring it to the same static Answer still makes responses depend on earlier tests.

Better approach:

~~~java
@Test
void firstCallUsesFirstGeneratedPrice() {
    PriceSequence sequence = new PriceSequence();

    when(prices.unitPrice("BOOK-01"))
            .thenAnswer(sequence);

    BigDecimal actual = prices.unitPrice("BOOK-01");

    assertEquals(new BigDecimal("101"), actual);
    assertEquals(1, sequence.calls());
}
~~~

Another test creates a **new PriceSequence**. If testing business logic, replace calling the mock directly with calling the real SUT; the snippet above solely illustrates Answer lifecycle.

### 13.1. Same stateful Answer across multiple mocks

If two different mocks share one Answer instance, they still share the counter because the state lives in the Answer, not solely in the mock. Distinguish:

- **New mock instance:** fresh Mockito configuration/history.
- **New Answer instance:** fresh Java counter/state.
- **New SUT instance:** fresh service cache/state.

For independent tests, examine all three scopes rather than just calling `reset(mock)`.

### 13.2. Parallel tests make the bug worse

With `int calls` and `calls++`, sharing one Answer across threads also causes lost updates/races. Replacing `int` with `AtomicInteger` only makes incrementing thread-safe; **it does not solve the fact that tests are sharing state they should not share**.

## 14. Fake repositories and mutable DTOs are not reset by Mockito either

A fake is usually an ordinary Java class:

~~~java
final class FakeReceiptPort implements ReceiptPort {
    private final List<CheckoutReceipt> published = new ArrayList<>();

    @Override
    public void publish(CheckoutReceipt receipt) {
        published.add(receipt);
    }

    List<CheckoutReceipt> published() {
        return List.copyOf(published);
    }
}
~~~

If you create one static `FakeReceiptPort` and use it across multiple tests, the `published` list persists. `reset(stock)` or `reset(prices)` **never touches that list**. Rather, create a fresh fake in each test or `@BeforeEach`:

~~~java
@BeforeEach
void setUp() {
    FakeReceiptPort fakeReceipts = new FakeReceiptPort();
    // Assemble an SUT using the fresh fakeReceipts for this scenario alone.
}
~~~

When a test needs to assert the fake's list, hold that fixture reference at the test's own scope.

### 14.1. Mutable payloads and ArgumentCaptor

A captor helps inspect data passed to a mock:

~~~java
ArgumentCaptor<MutableNotice> captor =
        ArgumentCaptor.forClass(MutableNotice.class);

verify(notifications, times(2))
        .send(captor.capture());
~~~

If the same `MutableNotice` is mutated and reused by the SUT, `getAllValues()` can contain two references to **the exact same object** in its final state. Resetting the mock afterward does not restore historical state. To inspect data **at invocation time**, take an immutable snapshot inside `doAnswer` or design payloads as immutable from the start.

### 14.2. Spies can hold real resources

`spy(realRepository)` can run real methods for unstubbed calls. If a method writes to a database or file, the action already performed **is not undone** by `reset(spy)`. `when(spy.realMethod())` can even run the real method right during configuration. To isolate I/O, prefer mocking interfaces and keeping the SUT real.

## 15. MockedStatic and MockedConstruction need separate cleanup

With a static mock:

~~~java
try (MockedStatic<LegacyRates> rates =
             Mockito.mockStatic(LegacyRates.class)) {
    rates.when(() -> LegacyRates.forRegion("VN"))
            .thenReturn(new BigDecimal("0.08"));

    // Call SUT, assert, and verify within scope.
}
~~~

The controller must be **closed**; `reset(rates)` is not a substitute for closing the scope. `MockedStatic.reset()` can clean stubbing/history on the static controller, yet does not release the registration; `try-with-resources` guarantees release along the declared lifecycle.

Likewise, `MockedConstruction` used to control objects instantiated within a construction-mocking scope has a lifecycle that must be closed with `try-with-resources`.

If a test suite throws "static mocking is already registered", check for an unclosed scope or duplicate registration on the same thread. **Do not try to patch it with reset.**

### 15.1. Thread-scoped boundaries

Mockito's static mocking is scoped to the thread that opened the mock. If the SUT calls the static method on a different worker thread, the scope created on the JUnit thread does not apply automatically. Do not use reset, sleep, or forced test order to work around this; inject dependencies or control the executor per the asynchronous contract.

## 16. clearInvocations: a narrow exception, not a habit

`clearInvocations(mock)` is occasionally used when **one single test scenario** has multiple phases where the later phase's behavior must be verified separately from known, accepted setup operations.

Instructional example:

~~~java
PricePort prices = mock(PricePort.class);
when(prices.unitPrice("BOOK-01"))
        .thenReturn(new BigDecimal("120.00"));

prices.unitPrice("BOOK-01"); // Illustrates a preparation phase.

// Clears only history, keeping stubbing.
clearInvocations(prices);

// One call in the phase under test.
prices.unitPrice("BOOK-01");

verify(prices).unitPrice("BOOK-01");
~~~

**Do not treat this snippet as a complete unit test**, as it does not call a real SUT. It merely demonstrates the boundary between history and stubbing. In production tests, splitting phases must have a clear contract reason; it is better to build fixtures that do not trigger setup interactions, or assert total counts/sequences using `times` and `InOrder`.

### 16.1. When should clearInvocations NOT be used?

Do not use it to:

- Ignore unintended calls that happened during Arrange.
- Make `verifyNoInteractions` pass even though the real SUT touched the dependency.
- Discard prior calls just so `times(1)` turns true.
- Hide side effects the test cannot reproduce cleanly.
- Clean up between test methods sharing a static mock.

Whenever you reach for `clearInvocations` or `reset`, write one sentence: "**Why can't I create a fresh mock?**" Without a concrete technical reason, prefer creating a new one.

## 17. Multi-step tests: keep history to protect the contract

Some behaviors require consecutive steps:

- Retry fails then succeeds.
- Cache: first call hits gateway, second call uses cache.
- Idempotency: process the same request twice while external effect happens once.
- Transaction: reserve stock, charge payment, save order, then emit event.

Do not solve these with:

~~~java
service.firstStep();
reset(gateway);      // Erases evidence of the earlier step.
service.secondStep();
verify(gateway).call();
~~~

Instead, protect the entire meaningful interaction:

~~~java
service.firstStep();
service.secondStep();

verify(gateway, times(2)).call();
~~~

If ordering itself is the contract, use `InOrder` on the relevant mocks. If data is produced on each call, use `ArgumentCaptor.getAllValues()` and assert its contents. If public state reflects behavior sufficiently, prefer state assertions over verifying every helper.

### 17.1. Testing retries with consecutive stubbing

Example with a gateway method returning a value:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new TemporaryFailure("Timeout"))
        .thenReturn(item);
~~~

After the SUT retries and returns the result, the test can do:

~~~java
assertEquals(item, result);
verify(gateway, times(2)).fetch("BOOK-01");
~~~

No reset is needed to "transition" from the failure phase to the success phase. Mockito manages consecutive responses within **one scenario**, preserving full history to verify the total call count.

## 18. Reset in integration tests or framework-owned fixtures

There are environments where a mock is managed by a framework and **cannot easily swap instances** due to a test container, component cache, or application lifecycle. In such cases, reset can be used by the framework as part of a **well-defined isolation policy**, rather than a firefighting line scattered across unit tests.

Distinguish:

- **Independent unit tests:** fresh mocks are the simplest and usually right approach.
- **Tests sharing a container:** may need a reset mechanism integrated with the container lifecycle, with clear parallel-execution and cleanup rules.
- **Integration tests with real DBs/files/brokers:** resetting Mockito does not roll back data; dedicated infrastructure fixtures are needed.

When forced to use reset on a framework-owned mock, document:

1. Why the mock cannot be replaced with a fresh instance.
2. Where reset occurs, by whom, and at which phase.
3. Which types of state outside the mock also need cleanup.
4. Whether tests may run in parallel against the same fixture.
5. How strictness and meaningful failure reporting are preserved without resetting before checks finish.

That is a **controlled exception**, not a general rule for Mockito tests.

## 19. Signs that tests are sharing state wrongly

| Symptom | Common cause | Preferred fix |
| --- | --- | --- |
| Test passes alone, fails when full class runs | Shared mock/Answer/fake | Create fresh fixtures for each test |
| `verify(times(1))` sees two calls | Prior test's invocation stayed in mock | Do not share mocks across tests |
| Test B gets test A's price | Old stub still lingers | Fresh mock, stub directly in test B |
| Adding `reset` makes sequential run green yet parallel run fails | Two tests resetting the same mock | Eliminate static/shared mocks |
| `UnnecessaryStubbingException` appears in validation test | Stub placed in `@BeforeEach` and unused | Move stub into the test that needs it |
| `PotentialStubbingProblem` | Actual data differs from stubbed arguments | Fix data/SUT; do not loosen matchers casually |
| Reset mock yet Answer keeps counting up | Shared single Answer instance | Create a new Answer |
| Reset mock yet fake still holds old records | Fake has its own collection | Create a fresh fake or fresh fixture data |
| Reset spy yet file/DB still changed | Real method caused I/O | Mock boundaries, or integration tests with cleanup |
| Reset static controller yet static mock stays open | `reset` is not `close` | Use `try-with-resources` |
| `verifyNoInteractions` passes after reset even though SUT called it | Evidence was wiped | Verify before any history-clearing call |
| Test flaky in parallel CI | Shared mutable fixture and race condition | Isolate state, synchronize when truly needed |
| Test requires running A before B | B relies on data/interactions from A | Turn into independent tests or one multi-step test |

### 19.1. Diagnostic workflow before adding reset

1. Look for mocks or fakes in `static` fields, singletons, caches, or passed to multiple tests.
2. Check `@TestInstance(PER_CLASS)`, `@BeforeAll`, and shared fixture helpers.
3. Find `when`/`doReturn` calls declared in `@BeforeEach` that not every test uses.
4. Check for any `Answer` holding counters or lists outside `@Test` scope.
5. Verify that the SUT is freshly instantiated and receives the right mocks.
6. Verify interactions belonging to the current test before considering clearing history.
7. Split tests with independent scenarios; keep multiple Acts in one test when they form one business workflow.
8. Only when instances cannot be swapped, design a reset policy with explicit cleanup/synchronization.

### 19.2. Do not fix tests with fixed execution ordering

Attaching `@TestMethodOrder` so "the create-order test runs before the confirm-order test" turns unit tests into an interdependent integration flow. If that sequence itself is the subject under test, write **one test** with both steps and explicitly prepared state. If they are two independent scenarios, each test must prepare its own fixture.

## 20. Choose just-enough verification, avoid brittle tests

Once tests are independent, still avoid over-verification:

~~~java
verify(stock).hasAvailable("BOOK-01", 2);
verify(prices).unitPrice("BOOK-01");
verify(receipts).publish(expected);
verifyNoMoreInteractions(stock, prices, receipts);
~~~

Such a block may be needed if all of them are part of the contract. Yet if the only goal is **computing the right total and publishing one receipt**, usually this suffices:

~~~java
assertEquals(expected, actual);
verify(receipts).publish(expected);
~~~

`verifyNoMoreInteractions` should not be used to assert "the fixture is clean". It only checks remaining mock interactions and can make tests fragile when a valid operation is added.

How to decide:

- If **public output** is central, prioritize `assertEquals`/`assertThrows`.
- If **external effects** are mandatory or forbidden, add `verify`/`never`/`verifyNoInteractions`.
- If **call count** is part of the contract like retries or duplicate prevention, use `times(n)` or appropriate bounds.
- If **ordering** is part of the contract, use `InOrder`.
- If the SUT constructs a payload itself, consider `ArgumentCaptor`.
- If verifying every helper just because it appears in the implementation, consider removing it.

**Independent tests and refactor-resilient tests are complementary goals.** Creating fresh mocks solves state-sharing; just-enough verification solves implementation coupling.

## 21. Practice exercises

### Exercise 1 — Identify shared state

Create two tests intentionally using one `static PricePort`. Have each test stub a different price and verify one call. Observe the error when running the full class and explain where the shared invocation history came from.

### Exercise 2 — Remove reset, create per-test mocks

Convert `SharedPriceTests` to a class using `@ExtendWith(MockitoExtension.class)` and `@Mock PricePort`. Remove `static` and `reset`. Confirm both scenarios can run independently.

### Exercise 3 — Compare reset and clearInvocations

Create a mock stubbed with price 120.00, call it once, then test `clearInvocations` and `reset` in **two separate tests**. Predict the response and invocation count in each case.

### Exercise 4 — Extract stubbing from @BeforeEach

Put stock and price stubs in setup, then run the invalid-input test. Observe `UnnecessaryStubbingException` if strict stubs catch it. Move stubs into the tests needing them instead of applying `lenient()` broadly.

### Exercise 5 — Testing two calls in one scenario

Using `CheckoutServiceTest`, stub prices to return 120.00 then 130.00. Call the service twice, assert both receipts, and use a captor to check both publishes. Do not reset between the two calls.

### Exercise 6 — Fake repository is not reset by Mockito

Create a fake publisher holding a `List<CheckoutReceipt>`. Share one instance between two tests to see old data persist. Fix by creating a fresh fake in each test.

### Exercise 7 — Stateful Answer

Create an `Answer<BigDecimal>` that increments a counter on each call. Share the same static Answer across two tests and observe the count failing to restart. Fix by creating a local Answer in each test.

### Exercise 8 — Spy with I/O

Assume a spy wraps a real repository whose unstubbed method can write a file. Explain why `reset(spy)` does not delete the written file. Propose mocking an interface or writing an integration test with `@TempDir`.

### Exercise 9 — VerifyNoInteractions after reset

Write a test that intentionally calls a mock, then calls `reset`, then `verifyNoInteractions`. Explain why the passing test does not prove the SUT skipped the dependency. Rewrite the verification at the right time.

### Exercise 10 — PER_CLASS and mutable fixtures

Use `@TestInstance(PER_CLASS)` with a `List<String> history` field. Have two tests append elements and see how results become order-dependent. Fix by creating a fresh list in `@BeforeEach`.

### Exercise 11 — Parallel tasks

Analyze this schedule: Test A stubs, Test B resets the same mock, Test A calls SUT. Explain what kinds of errors can arise and why `synchronized reset` alone cannot replace independent fixture ownership.

### Exercise 12 — Review a rare reset choice

An integration test using a shared container cannot easily swap mock instances. Propose a scoped policy: who owns the mock, when reset happens, how external resources are closed, parallel-run rules, and how not to mask strictness.

## 22. Completion checklist

- [ ] Can explain why independent tests do not need frequent `reset`.
- [ ] Distinguish `reset(mock)` (clears stubs + invocations) from `clearInvocations(mock)` (clears only invocations).
- [ ] Know how to create fresh mocks via `@Mock`/`MockitoExtension` or local `mock`.
- [ ] Create a fresh SUT for each test and inject the right mocks.
- [ ] Do not place shared mocks in `static` fields when tests have independent scenarios.
- [ ] Place stubbing only in tests that use it; avoid overly broad stubbing in `@BeforeEach`.
- [ ] Prefer `STRICT_STUBS`; know how to fix unused stubs by fixing fixtures.
- [ ] Do not use `lenient` or reset broadly to hide mismatches.
- [ ] Know that state in `Answer`, fakes, and the SUT is not auto-reset by Mockito.
- [ ] Understand reset does not roll back I/O from spies or real adapters.
- [ ] Understand `MockedStatic`/`MockedConstruction` require separate `close`.
- [ ] Do not use `verifyNoInteractions` after reset to claim no interactions happened before reset.
- [ ] Can test two business steps within one test without wiping history.
- [ ] Know when `times`, `InOrder`, and captors add value.
- [ ] Understand how `PER_CLASS`, parameterized tests, and parallel execution make shared fixtures riskier.
- [ ] Can explain why creating fresh mocks makes tests clearer and less order-dependent.
- [ ] Consider controlled reset only when genuine framework constraints exist.
- [ ] Do not mistake strictness or mock isolation for a replacement for integration tests.

**Key takeaway:** `reset` is an operation that clears configuration and history on **a mock**, not a mechanism to redesign the lifecycle of an entire test. If tests need frequent resets to avoid interfering with one another, re-examine ownership scopes for mocks, Answers, fakes, and the SUT. In Java unit tests, the standard, sustainable approach is **fresh fixtures per test, minimal stubbing, running the real SUT, asserting results, and verifying business-meaningful interactions**.
