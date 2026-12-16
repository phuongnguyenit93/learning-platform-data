# Organizing Mocks Per Test and Avoiding Shared State

> **Mock Creation — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In Java unit tests, Mockito helps replace dependencies of the object under test (*SUT*) with test doubles to control stubbing, use argument matchers, `verify`, and `ArgumentCaptor`. However, if a mock is shared across multiple tests, calls, stubs, or state mutations from an earlier test can affect a later test. This lesson guides you through creating **independent mocks and SUTs per test**, understanding the JUnit 5/Mockito lifecycle, and designing concise fixtures to verify both outcomes and meaningful interactions without depending on execution order.

## 1. Why Does Each Test Need Its Own Starting Point?

Suppose `CheckoutService` depends on `PriceCatalog` and `PaymentGateway`. One scenario wants the catalog to return `100.00`, another wants `200.00`; one scenario needs to confirm payment occurred, while an error scenario needs to confirm no payment occurred. If both share the same mock, they risk sharing **stubbing** and **invocation** history.

```mermaid
flowchart TD
    A[JUnit runs tests] --> B[Test A]
    A --> C[Test B]
    B --> D[Separate mocks A]
    B --> E[Separate SUT A]
    C --> F[Separate mocks B]
    C --> G[Separate SUT B]
    D --> E
    F --> G
```

A reliable test should be able to run **alone, with the whole suite, or in a different order** and still produce the same result when production code has not changed. To achieve that, each test must own its setup data, or only read shared immutable data.

| Object | Can it be shared? | Reason |
| --- | --- | --- |
| Mockito mock that can be stubbed/verified | **Should be created fresh per test** | Keeps stubbing and invocation history separate. |
| SUT with mutable state | **Should be created fresh per test** | Prevents one test from leaving state behind for another. |
| Fake repository backed by a writable `Map` | **Should be created fresh per test** | Data stored in the fake belongs to each scenario. |
| Spy over a mutable object | **Should be created fresh per test** | A spy can run real methods and mutate data. |
| Immutable constants | **Can be shared** | Contains no mutable test state. |
| Immutable configuration or test fixtures | **Can be shared if truly immutable** | Tests cannot modify each other's data. |

**Terminology note:** an object created with `Mockito.mock(...)` can act as a *stub* when merely returning data, or as a *mock* used to verify interactions. Regardless of the role, each test still needs independent control over the state of its replacement objects.

## 2. Default Lifecycle of JUnit 5 and Mockito

JUnit Jupiter defaults to **`@TestInstance(Lifecycle.PER_METHOD)`**: creating **a new test class instance for each test method**. Normal instance fields are therefore not shared state across tests. `@BeforeEach` runs before each test execution; `@AfterEach` runs after the test, even if it fails under normal execution flow.

When integrating Mockito with `@ExtendWith(MockitoExtension.class)`, the extension processes `@Mock` fields for each test run and supports Mockito's lifecycle and strict stubbing. You do not need to call `MockitoAnnotations.openMocks(this)` manually if you already use this extension.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentGateway gateway;

    // With the default lifecycle, each test gets its own test class instance;
    // MockitoExtension initializes the mocks for each run.
}
```

`@Mock` only creates fake collaborators; it **does not automatically create the SUT** if you do not use `@InjectMocks` or instantiate the SUT yourself. A clear approach is using constructor injection in production code and `new`ing the SUT inside `@BeforeEach`.

| Milestone | What happens |
| --- | --- |
| Test preparation | JUnit creates the test instance per lifecycle; MockitoExtension initializes mocks for the corresponding run. |
| `@BeforeEach` | Create the SUT with the supplied mocks; set up baseline data if every test truly uses it. |
| `@Test` body | Stub *scenario-specific* data, call the real SUT, assert outcomes, then verify required interactions. |
| Test completion | Extension finishes Mockito lifecycle/validation; the next test run gets independent mocks and SUT. |

If switching to `@TestInstance(PER_CLASS)`, the same test class instance is retained across methods, so **regular test class fields can persist across tests**. `@BeforeEach` still runs before each test; you must reinitialize the SUT and any mutable state. The least surprising choice for beginners is keeping the default `PER_METHOD` lifecycle.

## 3. Complete Example: `@Mock`, `@BeforeEach`, and Real SUT

The following example uses **JUnit 5 + `mockito-junit-jupiter`**. In the application code, `PriceCatalog` is the price data source and `PaymentGateway` is the boundary with payment side effects. They are injected into the real `CheckoutService`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface PriceCatalog {
        BigDecimal priceOf(String sku);
    }

    interface PaymentGateway {
        void charge(String orderId, BigDecimal total);
    }

    record Receipt(String orderId, BigDecimal total) { }

    static final class CheckoutService {
        private final PriceCatalog catalog;
        private final PaymentGateway gateway;

        CheckoutService(PriceCatalog catalog, PaymentGateway gateway) {
            this.catalog = catalog;
            this.gateway = gateway;
        }

        Receipt checkout(String orderId, String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }

            BigDecimal total = catalog.priceOf(sku)
                    .multiply(BigDecimal.valueOf(quantity));
            gateway.charge(orderId, total);
            return new Receipt(orderId, total);
        }
    }

    @Mock PriceCatalog catalog;
    @Mock PaymentGateway gateway;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Each test gets a SUT using the mocks for this exact test run.
        sut = new CheckoutService(catalog, gateway);
    }

    @Test
    void tinh_tong_tien_va_yeu_cau_thanh_toan() {
        // Arrange: only stub data that this test uses.
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        // Act.
        Receipt receipt = sut.checkout("ORD-17", "BOOK", 2);

        // Assert outcomes first, then verify important effects.
        assertEquals("ORD-17", receipt.orderId());
        assertEquals(new BigDecimal("250.00"), receipt.total());
        verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
    }

    @Test
    void tu_choi_so_luong_khong_hop_le() {
        // This test does not stub priceOf because the validation branch does not read price.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout("ORD-18", "BOOK", 0)
        );

        assertEquals("quantity must be positive", error.getMessage());
        verifyNoInteractions(gateway);
    }

    @Test
    void su_dung_gia_cua_chinh_kich_ban_nay() {
        when(catalog.priceOf("PEN"))
                .thenReturn(new BigDecimal("20.00"));

        Receipt receipt = sut.checkout("ORD-19", "PEN", 3);

        assertEquals(new BigDecimal("60.00"), receipt.total());
        verify(gateway).charge("ORD-19", new BigDecimal("60.00"));
    }
}
```

This is a **Java 17+** example because it uses `record`; if using older Java, replace `Receipt` with an immutable class having a constructor and getters. When setting up the environment, compatible versions of JUnit Jupiter, Mockito core, and `mockito-junit-jupiter` integration are required. Depending on the build system, tests run via Maven Surefire or Gradle test.

Key points to draw from the example:

1. `catalog` and `gateway` are **instance fields with `@Mock`**, not `static`.
2. `sut` is constructed in `@BeforeEach`, so each test has a real business object connected to its own mocks.
3. Stubbing sits in the **exact test needing that data**. The validation test does not set stubs it does not use.
4. Assertions prove the receipt is correct; verification only checks the payment effect across the external boundary.
5. Execution order of the three tests does not dictate prices or invocation histories of other tests.

The second test uses `verifyNoInteractions(gateway)` because the business rule requires **not charging when the quantity is invalid**. In many cases, `verify(gateway, never()).charge(...)` with a matching matcher suffices. There is no need to verify every call on `PriceCatalog` if only the final outcome matters.

## 4. Error-Prone Practice: Shared Mocks and Stubs

Some people put mocks in `static` fields to "save" on initialization:

```java
// Anti-pattern: DO NOT apply to independent unit tests.
class FragileCheckoutTest {
    static final PriceCatalog CATALOG = mock(PriceCatalog.class);
    static final PaymentGateway GATEWAY = mock(PaymentGateway.class);

    @Test
    void scenarioA() {
        when(CATALOG.priceOf("BOOK"))
                .thenReturn(new BigDecimal("100.00"));
        // Run SUT; mock may accumulate invocations.
    }

    @Test
    void scenarioB() {
        // May see stubs or invocations left behind by scenarioA.
        // verify(GATEWAY) can be affected by calls from another test.
    }
}
```

`static final` only prevents **reassigning the reference**, not making the mock's contents immutable. Both `when(...).thenReturn(...)` configuration and the mock's invocation history are mutable state. Bugs become harder to diagnose if tests run in parallel or are rerun multiple times within the same JVM.

Even without `static`, placing a mock in a *shared test fixture* outliving a single test, or holding it in a test singleton, carries the same risk.

**Simple alternative:** use instance fields with `@Mock` in a JUnit 5 test class under the default lifecycle, or declare local mocks inside each `@Test`:

```java
@Test
void independentExample() {
    PriceCatalog catalog = mock(PriceCatalog.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    CheckoutService sut = new CheckoutService(catalog, gateway);

    when(catalog.priceOf("BOOK"))
            .thenReturn(new BigDecimal("125.00"));

    assertEquals(new BigDecimal("125.00"),
            sut.checkout("ORD-1", "BOOK", 1).total());
}
```

This shortened snippet uses the `PriceCatalog`, `PaymentGateway`, and `CheckoutService` types introduced in the previous example; `Mockito.mock` must be imported. Local variables are easy to read when there are only one or two simple tests. When many tests depend on the SUT, `@BeforeEach` reduces repetition while preserving isolation.

## 5. Share **How to Build** Fixtures, Not Fixture **State**

To avoid code duplication, you can use a helper creating a fresh object on every call:

```java
private CheckoutService newService(PriceCatalog catalog,
                                   PaymentGateway gateway) {
    return new CheckoutService(catalog, gateway);
}

@Test
void exampleWithFactoryMethod() {
    PriceCatalog catalog = mock(PriceCatalog.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    CheckoutService sut = newService(catalog, gateway);
    // Scenario-specific stub, act, assert.
}
```

The helper only **creates objects** or returns immutable data; it does not store mocks in static fields. The types defined in the main example can be reused when implementing this helper. You can use object mothers, builders, or test data factory methods if they clarify the context.

If using a fake repository to check state, create a fresh fake for each test as well:

```java
final class InMemoryOrderRepository {
    private final Map<String, String> orders = new HashMap<>();

    void save(String id, String status) {
        orders.put(id, status);
    }

    String statusOf(String id) {
        return orders.get(id);
    }
}

@Test
void storeOrderInFake() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    repository.save("ORD-1", "PAID");

    assertEquals("PAID", repository.statusOf("ORD-1"));
}
```

`Map`/`HashMap` in the snippet require importing `java.util.Map` and `java.util.HashMap`. The example illustrates test data ownership: the fake has in-memory state, yet that state only exists in the test that created it. In real business unit tests, tests should invoke the SUT to mutate the fake and then assert the fake's state, rather than only testing the fake's `save` method directly as in the mechanical illustration above.

## 6. What Should `@BeforeEach` Do and Not Do?

`@BeforeEach` is well-suited to initializing the SUT and fixtures **used across every test**. However, putting all stubbing into `@BeforeEach` can create unnecessary stubs:

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(catalog, gateway);

    // Do not put here if some tests do not look up prices:
    // when(catalog.priceOf("BOOK"))
    //         .thenReturn(new BigDecimal("125.00"));
}
```

In Mockito's strict stubbing configuration (commonly encountered with `MockitoExtension`), an unused stub can fail with `UnnecessaryStubbingException`. For a validation test, the requirement "do not touch the catalog" is precisely why you should not pre-stub it. The best solution is to **place `when(...).thenReturn(...)` inside each test that needs it**.

Only put a stub in shared setup when all scenarios depend on that behavior; consider splitting test classes by behavior if setup grows long. Avoid broadly adding `lenient()` to silence warnings; it can hide tests arranging data incorrectly.

## 7. How Can `@InjectMocks` Help?

Mockito supports `@InjectMocks` to try constructing and injecting declared `@Mock`/`@Spy` fields into the annotated object:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutWithInjectionTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentGateway gateway;
    @InjectMocks CheckoutService sut;

    @Test
    void example() {
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("10.00"));

        assertEquals(new BigDecimal("20.00"),
                sut.checkout("ORD-2", "BOOK", 2).total());
    }
}
```

This example assumes the types declared in section 3 and requires importing `org.mockito.InjectMocks`. `@InjectMocks` tries constructor injection first, then other injection methods depending on the target type's capabilities. It is **not a complete DI container**, nor does it guarantee all dependencies are injected; when injection fails, Mockito may not report a clear error and a field may remain `null`.

For initial unit tests, **explicit constructor injection** like `new CheckoutService(catalog, gateway)` is usually easiest to trace. If the SUT has many dependencies and a suitable configuration, `@InjectMocks` can reduce repetition. Either way, the goal remains for the **real SUT** to receive independent mocks in each test.

## 8. `reset`, `clearInvocations`, and Why You Rarely Need Them

Mockito has APIs to clear mock state:

| API | What is cleared | What is kept | When to consider |
| --- | --- | --- | --- |
| `reset(mock)` | Stubbing **and** interaction history | The mock reference itself still exists | Rare, when forced to reuse a mock in a special case. |
| `clearInvocations(mock)` | Recorded interaction history | Existing stubbing | Rare, when needing to separate a preparation phase from a verification phase in the same test. |
| Create a new `mock(...)` | Inherits no old stubbing or invocations | No state from previous tests | **Default choice** for independent tests. |

Example showing why `clearInvocations` does not solve leaked stubs:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

catalog.priceOf("BOOK");
clearInvocations(catalog); // Only clears call history.

// The stub returning 125.00 is still active.
assertEquals(new BigDecimal("125.00"), catalog.priceOf("BOOK"));
```

The snippet requires importing `Mockito.clearInvocations`. `reset(mock)` clears both stubs and invocations, but calling `reset` in `@AfterEach` only complicates tests and easily hides shared-mock usage. If you find yourself thinking of `reset` to make tests independent, **create fresh mocks for each test** first.

A multi-phase test within a single method might deliberately clear history to check the next phase, though you should consider splitting into separate tests or verifying by scenario. Do not use history clearing to make a confusing test "suddenly" pass.

## 9. Static Mocks, Spies, and External State

`@Mock` is not the only thing with a lifecycle. Two other mechanisms also easily cause tests to interfere with one another.

### Static Mocks Must Have an Explicit Closing Scope

Mockito provides `MockedStatic<T>` for legacy code scenarios that must call static methods. Use `try-with-resources` to bound the active window:

```java
try (MockedStatic<LegacyIds> ids = mockStatic(LegacyIds.class)) {
    ids.when(LegacyIds::nextId).thenReturn("id-for-test");

    // Call SUT and assert behavior here.
}
```

The snippet assumes `LegacyIds` is an application class, requires importing `org.mockito.MockedStatic` and `Mockito.mockStatic`, and requires a supporting MockMaker/runtime. Mockito's static mocking applies per registered thread; if forgotten to close, subsequent calls on that thread can be affected. Do not share `MockedStatic` across tests or leave it open in `@BeforeAll`.

When you are able to edit the code, injecting `IdGenerator` or `Clock` usually keeps tests less dependent on static APIs.

### Spies Can Hold and Mutate Real State

```java
List<String> listSpy = spy(new ArrayList<String>());
listSpy.add("first");

assertEquals(1, listSpy.size());
verify(listSpy).add("first");
```

The example requires importing `java.util.List`, `java.util.ArrayList`, `Mockito.spy`, and `Mockito.verify`. Because a spy executes real methods by default, operations like `add` can mutate state. Create a new spy for each new test; do not share the same spy or source mutable object across tests. If you must stub a real method with side effects, consider `doReturn(...).when(spy)...` to avoid running the real call during setup.

### State Outside Mockito Must Also Be Isolated

- Do not modify `System.setProperty(...)`, default timezone, or locale in a test and forget to restore it; these values are JVM-process-wide.
- Do not reuse temporary file directories containing leftovers from an earlier test; JUnit 5 provides `@TempDir` for per-test file data.
- Do not share static `Map`s, mutable caches, or fake databases across tests if the data can change.
- For time, inject `Clock.fixed(...)` instead of relying on `Instant.now()` tied to the system clock.

Restoring in `finally` helps when forced to test legacy code reading global state, yet **parallel execution can still suffer contention**. The long-term fix is turning environment dependencies into injected configuration objects or adapters.

## 10. Parallel Test Execution and the `PER_CLASS` Case

JUnit 5 supports parallel test execution depending on configuration. With parallel execution enabled, shared state causes flaky failures even more easily: test A might change a stub right as test B verifies, or both might write to the same fake.

Another anti-pattern:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class MutableFixtureTest {
    private final List<String> events = new ArrayList<>();

    @Test
    void first() {
        events.add("A");
    }

    @Test
    void second() {
        // events may contain "A" depending on execution order.
        assertTrue(events.isEmpty());
    }
}
```

Here `events` is an instance field, yet because `PER_CLASS` is used, the same list is shared across tests. If keeping `PER_CLASS` for another reason, create a fresh list in `@BeforeEach` (the field must allow reassignment), or use local variables inside each test. `@TestInstance(PER_CLASS)` is not required and is usually unnecessary for basic Mockito unit tests.

Some test classes needing very expensive fixtures (containers, real services) may use a long lifecycle or shared fixture in **integration tests**. Even then, distinguish shareable resources from data/transactions that must be reset or isolated per test. Do not infer that because a container starts once, mocks and mutable data must also be shared.

## 11. How to Initialize Mocks Without a JUnit Extension?

For a simple test, you can create local mocks with `Mockito.mock(...)`. If a project uses `@Mock` annotations without `MockitoExtension`, initialize annotations according to the test lifecycle:

```java
class ManualMockitoLifecycleTest {
    @Mock PriceCatalog catalog;

    private AutoCloseable mocks;

    @BeforeEach
    void openMocks() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void closeMocks() throws Exception {
        mocks.close();
    }
}
```

The example illustrates lifecycle only; it requires importing `org.mockito.Mock`, `org.mockito.MockitoAnnotations`, `org.junit.jupiter.api.BeforeEach`, `org.junit.jupiter.api.AfterEach`, and the application's `PriceCatalog` type. `openMocks` returns an `AutoCloseable`; close this resource after each test per Mockito guidance, especially when a maker/annotation needs resource release.

**Pick one annotation management mechanism** per test class. If already using `@ExtendWith(MockitoExtension.class)`, do not also call `openMocks`: duplicate initialization can replace mocks and leave the SUT holding a reference to a different mock than the one being verified.

## 12. When to Verify, Use Matchers, and Captors?

Separating mock state between tests is the technical prerequisite; assertion quality still determines the test's value:

```java
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

Receipt receipt = sut.checkout("ORD-17", "BOOK", 2);

assertEquals(new BigDecimal("250.00"), receipt.total());
verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
```

`when(...)` prepares the price, `assertEquals(...)` proves the calculated total, and `verify(...)` proves the effect at the payment gateway. With `verify(gateway).charge(...)`, Mockito defaults to requiring **exactly one** matching call. There is no need to verify internal helpers if changing how the calculation works leaves the result and side effect correct.

When there are multiple parameters or a DTO parameter, matchers and captors can be used:

```java
// Example where gateway method has signature charge(PaymentRequest request).
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(gateway).charge(captor.capture());

PaymentRequest sent = captor.getValue();
assertEquals("ORD-17", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

This is a **DTO-accepting API variant**, different from the `charge(String, BigDecimal)` signature in section 3's example. Requires importing `org.mockito.ArgumentCaptor`; `PaymentRequest` is an application-defined domain type. When only comparing two simple values, passing concrete arguments as in the earlier example is usually cleaner. When matchers are needed in a multi-parameter call, remember that **once a matcher is used for one parameter, matchers must be used for all parameters in that same call** (`eq("ORD-17"), any(BigDecimal.class)`).

Each new test should create its own captor in that test. `ArgumentCaptor` retains captured arguments, so do not put a mutable captor in a static field shared across the entire test class.

## 13. Checklist When Starting a New Mockito Test

1. **Keep the SUT real:** instantiate via constructor accepting the dependencies to isolate.
2. **Create fresh mocks per test:** use `@Mock` + `MockitoExtension` with the default lifecycle or local `mock(...)`.
3. **Recreate stateful fixtures:** fake repositories, spies, mutable lists, and builders must belong to the test.
4. **Stub within the scenario:** do not force every test to inherit unused stubs.
5. **Invoke a public behavior of the SUT:** keep Act clear, avoiding tests that merely verify mocks return configured values.
6. **Assert outcomes and state first:** return values, saved data, errors, or business invariants.
7. **Verify critical effects afterward:** avoid checking every internal call or overusing `verifyNoMoreInteractions(...)`.
8. **Close scoped resources:** static/construction mocks in `try-with-resources`, manual annotation lifecycle in `@AfterEach`.
9. **Independent by design:** tests need not care which scenario ran earlier, sharing no stubs, history, or mutable DTOs.

### Self-Check Questions

**1. Why can `static final PaymentGateway gateway = mock(...)` still leak state across tests?**  
`final` locks the reference, yet the mock still holds mutable invocation history and stubbing across tests.

**2. Why shouldn't a validation test stub `catalog.priceOf(...)` in `@BeforeEach`?**  
Because the validation branch does not call the catalog. Unused stubs complicate setup, and strict stubbing can fail the test.

**3. If tests A and B both use `@Mock` in a JUnit 5 class with the default lifecycle, do they have to manually `reset` mocks after each test?**  
No. With MockitoExtension and `PER_METHOD`, mocks are managed per test run. Creating fresh/isolated mocks is preferable to `reset`.

**4. Does `clearInvocations(mock)` remove previously configured `when(...).thenReturn(...)` stubs?**  
No. It clears invocation history while preserving stubbing; `reset(mock)` clears both.

**5. Why does `MockedStatic` need `try-with-resources`?**  
To close the static mock within its exact scope, preventing subsequent calls on the same thread from being affected.

**6. When switching from direct price calculation to using a cache while the receipt and payment charge remain correct, how should the test behave?**  
A test based on outcome and effect contracts should still pass. Avoid verifying an internal price-lookup call if it is not a business requirement.

**Remember:** **each test owns its own mocks, SUT, and mutable data**. Sharing fixture-creation helpers or immutable constants makes sense; sharing stubbing and invocation history does not. `@Mock` combined with `MockitoExtension`, `@BeforeEach`, and constructor injection forms a clear foundation for stubbing inputs, asserting outcomes, and verifying only meaningful interactions, keeping tests stable whether run alone, as a suite, or during refactoring.
