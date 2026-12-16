# Distinguishing JUnit's Capabilities from Mockito's Responsibilities

> **Chapter:** JUnit Integration. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson clearly defines **what JUnit Jupiter does, what Mockito does, and how MockitoExtension connects the two** in Java unit tests. The goal is to use test doubles (mock, stub, fake, spy) in the right place, organize readable tests, apply contract-accurate stubbing and argument matchers, verify only essential interactions via `verify` or `ArgumentCaptor`, and avoid tests that break on implementation changes.

## 1. Big Picture: Two Tools Serving Two Responsibilities

**JUnit** is a framework for organizing, executing, and evaluating test outcomes. In modern Java, we typically use **JUnit Jupiter**: annotations like `@Test`, `@BeforeEach`, `@ParameterizedTest`, assertions, and the extension mechanism.

**Mockito** is a library for creating and controlling **test doubles**: `mock`, `spy`, call stubbing such as `when(...).thenReturn(...)`, argument matchers, verification, and `ArgumentCaptor`.

The two tools collaborate, yet **do not replace each other**. Mockito does not provide `@Test` or the JUnit test lifecycle; JUnit does not create Mockito mocks or record interactions for `verify`.

| Question / Need | Primary Responsible Tool | Example API |
| --- | --- | --- |
| Mark a method as a test | **JUnit Jupiter** | `@Test` |
| Prepare fixtures before each test | **JUnit Jupiter** | `@BeforeEach` |
| Run one test with multiple data sets | **JUnit Jupiter** | `@ParameterizedTest` + `@CsvSource` |
| Assert return values or exceptions | **JUnit Jupiter** | `assertEquals`, `assertThrows`, `assertAll` |
| Create a fake collaborator without hitting HTTP/DB | **Mockito** | `mock(...)`, `@Mock` |
| Specify what a mock returns | **Mockito** | `when(...).thenReturn(...)`, `given(...).willReturn(...)` |
| Match arguments during stubbing/verifying | **Mockito** | `eq(...)`, `anyString()`, `argThat(...)` |
| Verify a mock received expected calls | **Mockito** | `verify(...)`, `then(...).should()` |
| Capture arguments constructed by the SUT | **Mockito** | `ArgumentCaptor`, `@Captor` |
| Bridge JUnit test lifecycle with Mockito annotations | **Mockito JUnit Jupiter integration** | `@ExtendWith(MockitoExtension.class)` |
| Flag unused stubs or mismatched arguments in certain cases | **Mockito strictness** | `STRICT_STUBS`, `UnnecessaryStubbingException` |

### Mental model

```text
JUnit Jupiter
    |
    +-- discovers @Test, runs tests, manages @BeforeEach/@AfterEach
    +-- asserts the real outcomes of the SUT
    |
    +-- @ExtendWith(MockitoExtension.class)
               |
               +-- initializes @Mock, @Spy, @Captor, assists @InjectMocks
               +-- handles lifecycle and checks strict stubbing
               |
               +-- Mockito mock / stubbing / matcher / verify
                              |
                              v
                       Fake Collaborator
                              ^
                              |
                   REAL SUT executes Java code
```

**Core point:** the object under test (**SUT — System Under Test**) should normally be a **real object**. We use Mockito to control the **dependencies** the SUT calls. Then JUnit assertions and Mockito verification prove the SUT does what it is supposed to do.

## 2. Not Every Unit Test Needs Both

### 2.1. JUnit alone suffices for pure logic

Suppose a packaging fee class accesses no network, database, or system clock:

```java
package training.junitmockito;

final class PackagingFee {
    int feeCents(int itemCount) {
        if (itemCount < 0) {
            throw new IllegalArgumentException("negative count");
        }
        return itemCount == 0 ? 0 : 2_000 + 500 * itemCount;
    }
}
```

Tests can use JUnit Jupiter alone:

```java
package training.junitmockito;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PackagingFeeTest {

    private final PackagingFee sut = new PackagingFee();

    @Test
    void calculatesFeeByItemCount() {
        assertEquals(0, sut.feeCents(0));
        assertEquals(2_500, sut.feeCents(1));
        assertEquals(4_000, sut.feeCents(4));
    }

    @Test
    void negativeCountIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.feeCents(-1));
    }
}
```

Here, **having no mocks is still a unit test**. Doing `mock(PackagingFee.class)` and `thenReturn(2_500)` would only check a value supplied by the test itself, not test the fee calculation algorithm.

### 2.2. Mockito can be used without JUnit

Mockito provides ordinary Java APIs:

```java
InventoryGateway gateway = org.mockito.Mockito.mock(
        InventoryGateway.class
);
org.mockito.Mockito.when(gateway.reserve("PEN", 2))
        .thenReturn(true);
```

Creating a mock or configuring a stub **does not require `@Test`**. JUnit is only needed when you want a framework to discover, run, and report tests. Using Mockito standalone in a Java program does not automatically turn that program into a test with assertions.

### 2.3. Combine them when the SUT has collaborators to isolate

A service that calls a gateway or publisher is a strong candidate for combining both:

- **JUnit Jupiter:** runs tests, provides the lifecycle, and asserts outcomes.
- **Mockito:** replaces the gateway/publisher to avoid real external access while observing side effects.
- **MockitoExtension:** prepares Mockito annotations for each test run and manages strictness.

## 3. Library Setup: JUnit Platform, Jupiter, and MockitoExtension

A project needs to distinguish **JUnit Jupiter**, **JUnit Platform**, and **Mockito**:

- **JUnit Platform** provides the infrastructure to discover and run tests. IDE test runners or Gradle/Maven must use a compatible engine.
- **JUnit Jupiter** provides `@Test`, `@BeforeEach`, `@ParameterizedTest`, assertions, the extension API, and the Jupiter test engine.
- **Mockito Core** provides mocks, stubbing, matchers, and verification.
- **`mockito-junit-jupiter`** provides `MockitoExtension` to integrate Mockito annotations/lifecycles with Jupiter.

Illustrative Gradle configuration (Groovy DSL):

```groovy
dependencies {
    testImplementation platform("org.junit:junit-bom:<junit-version>")
    testImplementation "org.junit.jupiter:junit-jupiter"
    testImplementation "org.mockito:mockito-core:<mockito-version>"
    testImplementation "org.mockito:mockito-junit-jupiter:<mockito-version>"
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

`<junit-version>` and `<mockito-version>` in the example are **placeholders to be replaced with compatible versions chosen by the project**, not runnable literal values. Real Maven/Gradle builds should use a BOM or consistent project-wide version management. When a dependency already comes in transitively, avoid redundant declarations.

**Imports must match the framework generation:**

```java
// JUnit Jupiter:
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import static org.junit.jupiter.api.Assertions.assertEquals;

// Mockito:
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

// Bridge:
import org.junit.jupiter.api.extension.ExtendWith;
```

Do not mix JUnit 4's `org.junit.Test` with Jupiter's `org.junit.jupiter.api.Test` expecting all annotations and extensions to work identically. `@RunWith(MockitoJUnitRunner.class)` is the JUnit 4 integration style; `@ExtendWith(MockitoExtension.class)` is the standard Jupiter integration style.

## 4. Production Example: A Real `ReservationService`

Consider a stock reservation service. It accepts an order, calls an inventory gateway, and — **only if reservation succeeds** — emits a confirmation event.

Place in `src/main/java/training/junitmockito/ReservationService.java` using Java 17+. The `record`s and package-private interfaces sit in the same file so the example is self-contained:

```java
package training.junitmockito;

import java.util.Objects;
import java.util.Optional;

record ReservationOrder(String orderId, String sku, int quantity) {}

record ReservationReceipt(String orderId, String sku, int quantity) {}

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
}

interface ReservationPublisher {
    void publish(ReservationReceipt receipt);
}

public final class ReservationService {
    private final InventoryGateway inventory;
    private final ReservationPublisher publisher;

    public ReservationService(
            InventoryGateway inventory,
            ReservationPublisher publisher
    ) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
    }

    public Optional<ReservationReceipt> reserve(ReservationOrder order) {
        if (order == null
                || order.orderId() == null || order.orderId().isBlank()
                || order.sku() == null || order.sku().isBlank()
                || order.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        boolean reserved = inventory.reserve(order.sku(), order.quantity());
        if (!reserved) {
            return Optional.empty();
        }

        ReservationReceipt receipt = new ReservationReceipt(
                order.orderId(), order.sku(), order.quantity()
        );
        publisher.publish(receipt);
        return Optional.of(receipt);
    }
}
```

**Contract the tests must protect:**

1. Valid order and inventory returns `true`: service returns the right receipt and requests publishing that receipt.
2. Inventory returns `false`: service returns `Optional.empty()` and **does not publish**.
3. Invalid order: service throws `IllegalArgumentException` **before** calling any collaborator.
4. Publisher error: per this example's contract, the exception propagates; do not assume publication succeeded.

`ReservationService` is the **real SUT**. `InventoryGateway` and `ReservationPublisher` are dependency interfaces replaced by mocks. `ReservationOrder` and `ReservationReceipt` are pure data records instantiated for real and compared directly.

## 5. Complete Unit Test: Which Annotation Belongs to Whom?

Place `src/test/java/training/junitmockito/ReservationServiceTest.java`:

```java
package training.junitmockito;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    @Mock
    InventoryGateway inventory;

    @Mock
    ReservationPublisher publisher;

    private ReservationService sut;

    @BeforeEach
    void setUp() {
        // @BeforeEach is invoked by JUnit; @Mock is prepared by MockitoExtension.
        sut = new ReservationService(inventory, publisher);
    }

    @Test
    void reservesStockAndPublishesExactReceipt() {
        // Given / Arrange: stub only dependency responses.
        ReservationOrder order =
                new ReservationOrder("ORD-7", "PEN", 2);
        when(inventory.reserve("PEN", 2)).thenReturn(true);

        // When / Act: execute real SUT.
        Optional<ReservationReceipt> actual = sut.reserve(order);

        // Then / Assert: JUnit verifies the output.
        ReservationReceipt expected =
                new ReservationReceipt("ORD-7", "PEN", 2);
        assertEquals(Optional.of(expected), actual);

        // Mockito checks the significant side effect.
        verify(publisher).publish(expected);
    }

    @Test
    void inventoryRejectionSkipsPublishingEvent() {
        ReservationOrder order =
                new ReservationOrder("ORD-8", "PEN", 2);
        when(inventory.reserve("PEN", 2)).thenReturn(false);

        Optional<ReservationReceipt> actual = sut.reserve(order);

        assertTrue(actual.isEmpty());
        verifyNoInteractions(publisher);
    }

    @Test
    void blankSkuIsRejectedBeforeCallingDependencies() {
        ReservationOrder order =
                new ReservationOrder("ORD-9", " ", 2);

        assertThrows(IllegalArgumentException.class,
                () -> sut.reserve(order));

        verifyNoInteractions(inventory, publisher);
    }
}
```

### Line-by-line responsibility breakdown

| Test Element | Handled By | What Is Actually Proven |
| --- | --- | --- |
| `@ExtendWith(MockitoExtension.class)` | **JUnit invokes the extension**, implementation provided by Mockito | Mockito annotations are prepared across Jupiter's lifecycle. |
| `@Mock InventoryGateway inventory` | **MockitoExtension/Mockito** | Creates a fake collaborator without hitting a real warehouse. |
| `@BeforeEach void setUp()` | **JUnit Jupiter** | Runs fixture code before each test; does not create mocks if the extension is missing. |
| `when(inventory.reserve(...)).thenReturn(...)` | **Mockito** | Sets up indirect input conditions; has not tested the SUT yet. |
| `sut.reserve(order)` | **Real Java code** | Executes the behavior under test. |
| `assertEquals(...)`, `assertThrows(...)` | **JUnit Jupiter** | Whether return value or exception matches expectations. |
| `verify(publisher).publish(expected)` | **Mockito** | Exactly one matching call reached the publisher mock (default `times(1)`). |
| `verifyNoInteractions(...)` | **Mockito** | The mock received zero calls on that branch. |

**Mockito `verify` does not need to be wrapped in `assertTrue`.** When a verification expectation fails, Mockito throws a verification error and the JUnit runner records the test failure. Likewise, do not write `assertEquals(true, mock.reserve(...))` merely to check that a mock returned `true` when the test itself stubbed it.

## 6. What Does `@ExtendWith(MockitoExtension.class)` Actually Do?

`MockitoExtension` is an **extension for JUnit Jupiter**, not JUnit itself. It enables Mockito annotations to operate within Jupiter's test lifecycle, including:

- Initializing `@Mock` and `@Spy` fields where supported.
- Initializing `@Captor` fields and assisting with `@InjectMocks` wiring.
- Supplying Mockito mocks to certain `@Mock`-annotated method/lifecycle parameters.
- Managing strictness checks on stubbing when tests finish.

**JUnit remains responsible for executing `@BeforeEach` and `@Test`.** `MockitoExtension` participates in that lifecycle via the extension API. Never assume core JUnit natively processes `@Mock`.

### 6.1. What happens without `MockitoExtension`?

`@Mock` is only a declarative annotation; without an initialization mechanism, the field may remain `null`.

```java
class BrokenTest {
    @Mock
    InventoryGateway inventory;

    @Test
    void illustration() {
        // Without extension/Mockito initialization:
        // inventory can be null, not a valid mock.
        inventory.reserve("PEN", 2);
    }
}
```

If you want to use annotations without enabling the extension, you can explicitly use `MockitoAnnotations.openMocks(this)` with corresponding resource-closing lifecycle hooks. However, **you should not use both** at the same time.

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.MockitoAnnotations;

class ManualMockitoLifecycleTest {
    @Mock
    InventoryGateway inventory;

    private AutoCloseable mocks;

    @BeforeEach
    void open() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        mocks.close();
    }

    // ... @Test calling logic under test ...
}
```

This is a class skeleton example; `@Mock` and `@Test` imports must be added in a real file. With JUnit Jupiter, **prefer `MockitoExtension`** unless special lifecycle requirements apply; it cuts boilerplate and integrates strictness with the runner.

### 6.2. A `@Mock` parameter is not guaranteed to be the same instance as a `@Mock` field

`MockitoExtension` also allows certain Jupiter methods to accept `@Mock` parameters:

```java
@Test
void usesParameterMock(@Mock InventoryGateway anotherInventory) {
    ReservationPublisher publisher =
            org.mockito.Mockito.mock(ReservationPublisher.class);
    ReservationService sut =
            new ReservationService(anotherInventory, publisher);

    when(anotherInventory.reserve("PEN", 1)).thenReturn(false);
    assertTrue(sut.reserve(
            new ReservationOrder("ORD-10", "PEN", 1)
    ).isEmpty());
}
```

This snippet assumes placement inside a class already annotated with `@ExtendWith(MockitoExtension.class)` and having the JUnit/Mockito imports from Section 5. `anotherInventory` is a mock **supplied for the parameter** and must not be assumed equal to the class field `inventory`. If the SUT holds one instance while the test stubs another, the test can fail because calls never reach the tracked mock.

## 7. JUnit Manages Test Lifecycle; Mockito Manages Doubles and Strictness

By default in JUnit Jupiter, each test method receives its own **test class instance** (`PER_METHOD` test instance lifecycle). `@BeforeEach` runs before every test method; `@AfterEach` runs after every test method. Extensions execute within that lifecycle.

```text
For one test case:
JUnit creates test instance
  -> JUnit/MockitoExtension prepares parameters and @Mock fields
  -> JUnit calls @BeforeEach (builds real SUT, fixtures)
  -> JUnit calls @Test (Given -> When -> Then)
  -> JUnit calls @AfterEach, extension callbacks
  -> Mockito may report unused/mismatched stubbing per strictness
  -> JUnit reports test PASS / FAIL
```

Exact callback ordering across multiple distinct extensions follows Jupiter's extension ordering rules and should not be inferred from this conceptual diagram alone.

### 7.1. Why not place all stubbings in `@BeforeEach`?

Example:

```java
@BeforeEach
void setUp() {
    when(inventory.reserve("PEN", 2)).thenReturn(true);
    sut = new ReservationService(inventory, publisher);
}
```

A test checking a blank SKU will **never call** `inventory.reserve`. With `STRICT_STUBS`, the stub in `@BeforeEach` can be flagged as unused (`UnnecessaryStubbingException`), even if the test asserted the right exception.

Usually the best approach:

- Construct only the SUT in `@BeforeEach`.
- Place `when(...).thenReturn(...)` in the exact test that needs that response.
- Do not add `lenient()` immediately; prefer removing unused stubs.
- If a legacy fixture forces a conditionally used shared stub, `lenient()` on **that single stubbing** with an explanatory comment is a narrow exception, not the default.

### 7.2. `@BeforeAll` does not replace `@BeforeEach`

`@BeforeAll` runs once per test group and is normally used for safely shared immutable resources; do not use it to create a mutable mock shared across independent tests. Stubbing and invocation history can leak, making tests depend on execution order.

`@TestInstance(PER_CLASS)` changes how JUnit creates test instances; it **does not automatically make shared mocks safe**. If you genuinely need special configuration, review collaborator lifecycles rather than turning on lenient/reset to mask leaks.

## 8. JUnit Assertions Differ from Mockito Stubbing and Verification

These three statements are **not equivalent**:

```java
// Mockito: simulate a collaborator response.
when(inventory.reserve("PEN", 2)).thenReturn(true);

// JUnit: assert the result of real behavior.
assertEquals(Optional.of(expected), sut.reserve(order));

// Mockito: verify actual interactions on a mock.
verify(publisher).publish(expected);
```

In this snippet, `expected` and `order` are prepared test data; do not copy all three lines verbatim into one test if invoking the SUT twice causes side effects. In the complete test in Section 5, the Act step calls `sut.reserve(order)` once and stores the result in `actual`.

### 8.1. When are assertions alone enough?

For pure logic like `PackagingFee`, `assertEquals` and `assertThrows` alone are usually enough. Creating mock collaborators or verifying internal helper call counts adds no value.

### 8.2. When is `verify` meaningful?

In `ReservationService`, `publisher.publish(receipt)` is a **business side effect**. If the service forgets to publish while still returning the right receipt, asserting on the `Optional` alone will miss the bug. Here `verify(publisher).publish(expected)` is well justified.

Do not append `verifyNoMoreInteractions(inventory, publisher)` at the end of every test to "be stricter". If the service later adds a valid inventory read call, the test breaks due to implementation details rather than the contract. Only verify what users or collaborating systems actually require.

### 8.3. Does JUnit require checking a mock call to consider a test valid?

**No.** JUnit evaluates tests via thrown errors/exceptions and assertions. A test can contain only JUnit assertions, only Mockito verifications, or both. Yet a test without meaningful checks can still pass as a **false green**.

Weak example:

```java
when(inventory.reserve("PEN", 2)).thenReturn(true);
// No SUT call, no assert, no verify:
```

Under strict stubs this may warn about an unused stub, yet strictness does not substitute for writing a proper behavioral test.

## 9. JUnit `@ParameterizedTest` Drives Multiple Inputs; Mockito Does Not Generate Data Sets

JUnit Jupiter provides `@ParameterizedTest`, `@ValueSource`, `@CsvSource`, and `@MethodSource`. They determine how many times a test runs and with which inputs. Mockito does not loop tests or infer input tables.

Example testing multiple invalid SKUs:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@ParameterizedTest
@ValueSource(strings = {"", " ", "   "})
void emptyOrBlankSkuIsRejected(String sku) {
    ReservationOrder order =
            new ReservationOrder("ORD-20", sku, 2);

    assertThrows(IllegalArgumentException.class,
            () -> sut.reserve(order));
    verifyNoInteractions(inventory, publisher);
}
```

This snippet sits inside Section 5's `ReservationServiceTest`, so `sut`, `inventory`, `publisher`, and `MockitoExtension` are already available. Each value set is one **invocation of the parameterized test**; fixtures and mocks must be managed so data does not leak across cases.

Example combining `@CsvSource` with a stub **specific to each invocation**:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest
@CsvSource({
        "PEN, 1",
        "PENCIL, 3",
        "BOOK, 2"
})
void reservesStockForMultipleSkus(String sku, int quantity) {
    ReservationOrder order =
            new ReservationOrder("ORD-21", sku, quantity);
    when(inventory.reserve(sku, quantity)).thenReturn(true);

    Optional<ReservationReceipt> actual = sut.reserve(order);

    ReservationReceipt expected =
            new ReservationReceipt("ORD-21", sku, quantity);
    assertEquals(Optional.of(expected), actual);
    verify(publisher).publish(expected);
}
```

**Two separate roles:** JUnit feeds `sku` and `quantity` into each run; Mockito stubs the inventory response for that run's exact data. Do not put stubs for every SKU into `@BeforeEach`, because most would go unused in any single invocation.

## 10. `@Captor`: Mockito Captures Arguments, JUnit Inspects Content

Mockito provides `ArgumentCaptor` to retrieve arguments the SUT passes to a mock. JUnit provides assertions to inspect the captured data.

Example added to `ReservationServiceTest`:

```java
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;

@Captor
ArgumentCaptor<ReservationReceipt> receiptCaptor;

@Test
void publishesEventWithCompleteBusinessFields() {
    ReservationOrder order =
            new ReservationOrder("ORD-30", "PEN", 4);
    when(inventory.reserve("PEN", 4)).thenReturn(true);

    sut.reserve(order);

    // Mockito captures the argument constructed by the SUT.
    verify(publisher).publish(receiptCaptor.capture());

    ReservationReceipt sent = receiptCaptor.getValue();

    // JUnit asserts the payload fields.
    assertEquals("ORD-30", sent.orderId());
    assertEquals("PEN", sent.sku());
    assertEquals(4, sent.quantity());
}
```

This addition belongs in a class already using `@ExtendWith(MockitoExtension.class)`, Section 5's imports, and `@Captor` initialized by the extension. You can use `ArgumentCaptor.forClass(ReservationReceipt.class)` inside a test if you prefer not to use the annotation.

**Do not overuse captors:** because `ReservationReceipt` is a record with value equality, `verify(publisher).publish(new ReservationReceipt(...))` is usually shorter and just as exact. Captors fit better when arguments are complex or the test needs to check a subset of fields that cannot easily be compared by equality.

**Mockito only captures data**; `assertEquals` is performed by JUnit. This visually illustrates how the two libraries complement each other without overlapping responsibilities.

## 11. `assertThrows` Differs from `thenThrow`, `doThrow`, and `verify`

Error-related API names can confuse learners:

- **JUnit `assertThrows`:** executes a block of code and checks whether it **actually throws the expected exception**.
- **Mockito `when(...).thenThrow(...)`:** configures a mock to **throw an exception when a value-returning method is called**.
- **Mockito `doThrow(...).when(mock).voidMethod(...)`:** configures an exception for a **`void` method** (or special cases).
- **Mockito `verify`:** verifies an interaction; does not by itself prove an exception was thrown.

Example where the service reserves inventory and then the publisher fails:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;

@Test
void publisherFailurePreventsSuccess() {
    ReservationOrder order =
            new ReservationOrder("ORD-40", "PEN", 1);

    when(inventory.reserve("PEN", 1)).thenReturn(true);
    doThrow(new IllegalStateException("Queue unavailable"))
            .when(publisher)
            .publish(any(ReservationReceipt.class));

    IllegalStateException error =
            assertThrows(IllegalStateException.class,
                    () -> sut.reserve(order));
    assertEquals("Queue unavailable", error.getMessage());
}
```

Here:

1. **Mockito** sets up the preconditions "inventory reserves stock" and "publisher throws error".
2. **The real SUT** executes the flow.
3. **JUnit** verifies the exception occurred with the expected message.

In controlled service branches, adding `verify(publisher).publish(...)` is only worthwhile if that interaction is part of the contract and not already proven by another assertion. Do not verify every internal step merely because Mockito is in use.

## 12. Mockito Strictness Is Not a JUnit Assertion

`MockitoExtension` can enforce `Strictness.STRICT_STUBS`, catching certain test setup mistakes. It can be declared explicitly when desired:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictTest {
    // ...
}
```

Two common cases:

| Mockito Reports | What to Think About | First Fix to Try |
| --- | --- | --- |
| `UnnecessaryStubbingException` | An unused stub exists in the test, often from shared setup or an unexecuted branch | Delete the unused stub or move it to the test that uses it; do not enable `lenient` broadly. |
| `PotentialStubbingProblem` | Actual invocation arguments differed from the stub in certain strictness checks | Check inputs, matchers, mock instances, and SUT logic; do not widen matchers just to pass. |

JUnit receives the error from the extension and marks the test failed. Still, a test **is not proven business-correct** merely because strictness passed. Mockito only knows the stubs and interactions it observes; it cannot infer which prices, order IDs, or side effects constitute the product contract.

**Lenient** when genuinely needed for a single stub can be written:

```java
lenient().when(settings.endpointFor("EMAIL"))
         .thenReturn("https://example.test");
```

This snippet is only a configuration example using a `settings` mock from another test. When using it, document why a valid branch skips the stub and when the exception can be removed. Never use `lenient` to hide bugs where the SUT calls the wrong dependency or tests lack assertions.

## 13. Advanced Lifecycle: Timeouts, Async Tests, and Scoped Mocks

Both JUnit and Mockito have time-related APIs, yet **they serve different purposes**.

| Capability | Provided By | What It Measures / Checks |
| --- | --- | --- |
| `@Timeout` | **JUnit Jupiter** | Limits execution duration of a test or lifecycle method per configuration. |
| `assertTimeout(Duration, executable)` | **JUnit Jupiter** | Asserts code finishes within a duration; standard variant runs on the same thread. |
| `assertTimeoutPreemptively(...)` | **JUnit Jupiter** | Executes code on another thread so it can abort on timeout; use caution with transactions/thread-locals. |
| `verify(mock, timeout(ms)).method(...)` | **Mockito** | Waits for a matching interaction on a mock within the specified time window. |

Do not replace `assertTimeout` with `verify(timeout(...))`: the first observes **code execution duration**, while the second observes **a call on a mock**.

For tests using `MockedStatic` or `MockedConstruction`, remember that those scopes are thread-confined in Mockito. If JUnit uses `assertTimeoutPreemptively`, the executed code may run on another thread and **fall outside the mock scope opened on the original thread**.

For fast synchronous unit tests, do not add timeouts or `Thread.sleep` out of habit. For async processing, use deterministic waiting/triggering mechanisms and verify order/count only when the contract actually guarantees them.

### Dynamic tests and `@Nested`

JUnit Jupiter also provides `@Nested` and `@TestFactory` (dynamic tests). Those are **JUnit ways to organize and generate tests**, not ways to create mocks. With dynamic tests, lifecycle callbacks behave differently from expectations for individual dynamic children; understand mock lifecycles thoroughly before sharing mutable fixtures. Standard tests and parameterized tests are usually easier to maintain for most core Mockito scenarios.

## 14. Common Misconceptions When Combining JUnit and Mockito

| Symptom | Misconception / Cause | Fix |
| --- | --- | --- |
| `@Mock` field is `null` | Assumed JUnit handles Mockito annotations natively; missing `MockitoExtension` or `openMocks` | Use `@ExtendWith(MockitoExtension.class)` with JUnit Jupiter. |
| `@Test` does not run or extension has no effect | Mixed JUnit 4 imports with Jupiter, or runner/engine misconfigured | Use `org.junit.jupiter.api.Test` and a compatible JUnit Platform/Jupiter engine. |
| Test only calls `when(...).thenReturn(...)` and considers it done | Stubbing mistaken for assertion | Call the real SUT, then assert/verify behavior. |
| Test creates `mock(ReservationService.class)` | Replaced the SUT itself with a mock | Instantiate the real SUT; mock only external collaborators. |
| `InvalidUseOfMatchersException` | Mixed matchers with raw literals in the same Mockito call | Wrap remaining arguments in `eq(...)` or use all literals. |
| `NotAMockException` | Called `verify` on a real object instead of a mock/spy | Assert outputs of real objects; verify mocked dependencies. |
| `Wanted but not invoked` | Verified mock did not receive the expected call or SUT holds a different instance | Check wiring, arguments, and SUT execution paths. |
| `UnnecessaryStubbingException` after validation test | Stub placed in `@BeforeEach` went unused on validation branch | Move stub to the exact test; keep strict stubs enabled. |
| `PotentialStubbingProblem` | Actual call arguments differed from stub under `STRICT_STUBS` | Review contract and data rather than rushing to lenient. |
| `assertThrows` fails despite `thenThrow` | SUT did not reach that mock/stub, arguments mismatched, or exception was caught | Inspect SUT branches, stubbing, and expected exception type. |
| `verifyNoMoreInteractions` breaks test on refactor | Test locked internal interactions outside the contract | Verify only important side effects; assert return outcomes. |
| Parallel JUnit runs cause flakiness with shared mocks | Shared mutable mocks/state across test runs | Use per-test mocks; avoid static mutable mocks. |
| Test attempts to `verify` private helpers | Mockito is not a tool for verifying SUT private details | Call public APIs and observe external outcomes/collaborators. |
| `@InjectMocks` treated as auto-testing the SUT | Annotation only attempts dependency wiring; does not run tests or assertions | Call real methods in Act and check behavior in Then. |

### Naming misconception: "Mockito test" or "JUnit test"?

A test with `@Test` and `verify(...)` does not need an exclusive label: **JUnit** orchestrates the test, and **Mockito** supports doubles and interactions. Name tests after **business behavior**, such as `reservesStockAndPublishesExactReceipt`, rather than `testMockitoMock1` or `testJUnitMethod`.

## 15. Practice Exercises

### Exercise A — Classify APIs

Assign each API to one of three groups: **JUnit Jupiter**, **Mockito Core**, or **MockitoExtension integration**:

```text
@Test
@BeforeEach
@ParameterizedTest
assertThrows(...)
assertAll(...)
@Mock
@Captor
when(...).thenReturn(...)
verify(...)
ArgumentCaptor.forClass(...)
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
```

**Hint:** `@ExtendWith` is provided by JUnit, whereas `MockitoExtension` and `@MockitoSettings` come from the Mockito integration package.

### Exercise B — Fix a low-value test

Given:

```java
@Test
void brokenTest() {
    InventoryGateway gateway = mock(InventoryGateway.class);
    when(gateway.reserve("PEN", 2)).thenReturn(true);
    assertTrue(gateway.reserve("PEN", 2));
}
```

Explain why this test does not protect `ReservationService` logic. Fix it by constructing a real `ReservationService`, mocking `InventoryGateway`/`ReservationPublisher`, calling `reserve(order)`, asserting `Optional.of(expected)`, and verifying the publisher received the right receipt.

### Exercise C — Separate stubbing from shared fixtures

Move `when(inventory.reserve("PEN", 2)).thenReturn(true)` out of `@BeforeEach` down into only the success test. Concept check: why can an invalid-input test fail with `UnnecessaryStubbingException` if the stub remains in shared setup?

### Exercise D — Write a parameterized test

Use `@ParameterizedTest` + `@ValueSource(strings = {"", " ", "   "})` to test empty or whitespace-only SKUs. Every invocation must include `assertThrows(IllegalArgumentException.class, ...)` and `verifyNoInteractions(inventory, publisher)`. Explain why JUnit owns the data source while Mockito handles collaborator observation.

### Exercise E — Distinguish exception stubbing from assertions

Configure the publisher mock to throw `IllegalStateException` when `publish(...)` is called. Use `doThrow` since `publish` returns `void`. Then invoke the SUT and use JUnit `assertThrows`. Explain why `doThrow` **does not by itself prove** the SUT called the publisher.

### Exercise F — Captor or direct comparison?

With `ReservationReceipt` as a `record`, write two versions verifying publication:

1. `verify(publisher).publish(expected)`.
2. `verify(publisher).publish(captor.capture())` followed by `assertEquals` calls on its fields.

Pick the simpler version when the record has full `equals`; name one complex-object scenario where a captor fits better.

### Exercise G — Diagnose missing extension

A test class uses `@Mock` without `@ExtendWith(MockitoExtension.class)` and without calling `openMocks`. Predict the field state, explain the root cause, and fix it with the right annotation. Compare with calling `mock(...)` directly inside each test.

### Exercise H — Choose just-enough verification boundaries

A service sends a success receipt, and after a refactor it adds a stock-count read call for metrics. An existing test uses `verifyNoMoreInteractions(inventory, publisher)` and fails. Propose a fix so the test still catches **wrong/missing receipts** without locking down the metric read if it is outside the contract.

## 16. Pre-Completion Checklist for a JUnit + Mockito Test

- [ ] I understand **JUnit Jupiter runs tests and provides assertions**, without creating Mockito mocks itself.
- [ ] I understand **Mockito creates doubles, stubbings, matchers, verifications, and captors**, without automatically validating all business outcomes.
- [ ] I use `org.junit.jupiter.api.Test` and `MockitoExtension` properly for JUnit Jupiter when using Mockito annotations.
- [ ] The SUT is a real object; mocks/fakes/spies replace only appropriate dependencies.
- [ ] I stub only calls needed for the scenario, avoiding redundant stubbing in `@BeforeEach`.
- [ ] I invoke the SUT in the Act step and use JUnit assertions for outputs, exceptions, or state.
- [ ] I use Mockito `verify` for side effects genuinely required by the contract.
- [ ] I choose tight enough matchers, avoiding `any()` where it would mask passing wrong data.
- [ ] I use `ArgumentCaptor` when genuinely needing to inspect objects created by the SUT.
- [ ] I do not confuse `assertThrows` with `thenThrow`/`doThrow`.
- [ ] I do not treat passing strict stubs as proof that a test adequately guards business logic.
- [ ] I do not share mutable mocks across multiple tests without justification and explicit lifecycle management.
- [ ] I do not mix JUnit 4 and Jupiter annotations haphazardly.
- [ ] I do not add verifications for internal getters/helpers just to inflate assertion counts.
- [ ] Without Mockito, pure logic is still tested via JUnit; when changing valid implementations, tests do not break merely because internal call structures shifted.

**Conclusion:** **JUnit Jupiter is the test orchestrator and outcome asserter; Mockito is the tool for building and observing test doubles.** `MockitoExtension` connects them across Jupiter's lifecycle and annotations. In an effective test, use Mockito to control dependency responses, let the **real SUT** run, use JUnit to check outcomes, and reserve Mockito verification for meaningful interactions. This division of responsibilities helps tests express the contract accurately, diagnose failures easily, and withstand refactoring.
