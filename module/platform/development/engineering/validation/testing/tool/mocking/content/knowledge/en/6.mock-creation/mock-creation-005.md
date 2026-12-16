# Limitations of `@InjectMocks` with Complex Dependency Graphs

## 1. Why Can `@InjectMocks` Cause Misunderstandings?

In Java unit tests, Mockito helps isolate dependencies with `@Mock`, `@Spy`, and APIs like `when(...)`, `verify(...)`, and `ArgumentCaptor`. The `@InjectMocks` annotation shortens setup: Mockito attempts to pass available mocks or spies in the test into the object under test (SUT). For a class with a few direct collaborators, this is quite convenient.

However, **`@InjectMocks` is not a dependency injection container**. It does not automatically build an entire object graph of services, repositories, clients, configurations, and nested dependencies. The more layers or similar dependency types involved, the more automatic initialization risks leaving `null`s, taking wrong branches, or implicitly depending on constructor structure.

For example, `ReservationService` needs `StockCheck`, while the real implementation `DefaultStockCheck` in turn needs `StockGateway`:

```mermaid
flowchart TD
    S[ReservationService - SUT] --> C[StockCheck]
    S --> R[ReservationStore]
    C --> I[DefaultStockCheck]
    I --> G[StockGateway]
    T[JUnit test] -. "@Mock StockGateway" .-> G
    T -. "@Mock ReservationStore" .-> R
    T -. "@InjectMocks ReservationService" .-> S
```

Merely declaring mocks for `StockGateway` and `ReservationStore` does not create a `DefaultStockCheck` to fill into `ReservationService`. This is the main boundary of this lesson: **choose for yourself which objects are real and which are replaced with test doubles, then wire the layers explicitly**.

## 2. What Does `@InjectMocks` Actually Do?

When Mockito processes a field annotated with `@InjectMocks`, it tries dependency injection strategies in the order described in the Javadoc:

| Strategy | How it works | Things to note |
| --- | --- | --- |
| **Constructor injection** | Prioritizes the constructor with the most parameters, looking up matching mocks/spies declared in the test as arguments | Unmatched reference arguments may be passed `null`; if instantiation succeeds, Mockito does not try setter or field injection afterward |
| **Setter/property injection** | When applicable as a subsequent strategy, looks for setters and matches mocks by type; names may be used if multiple candidates share the type | Does not replace runtime configuration, lifecycle, or a real container |
| **Field injection** | Attempts to assign mocks to fields via reflection, primarily by type and potentially by name | Does not assign `static` or `final` fields under the field injection strategy |

If a dependency is missing, Mockito **does not guarantee reporting an injection error directly**. The test might only fail when the SUT uses a field that is still `null`. Constructors containing unmockable types can also prevent the constructor injection strategy from applying; do not design tests assuming Mockito will always pick a specific fallback path.

Important consequences:

- `@InjectMocks` works with already-declared mocks/spies; it **does not instantiate a real dependency object and then recursively inject mocks into that dependency**.
- It does not read `@Autowired`, `@Qualifier`, `@Value`, Spring configuration, or framework bean-selection rules to build an application context.
- The annotation does not verify that all of the SUT's dependencies were completely and properly populated.
- If there are multiple mocks of the same type, especially in a constructor, do not assume field names will always resolve choosing the right argument. Name-matching logic is more explicitly documented for setter/field injection.

In JUnit Jupiter, use `@ExtendWith(MockitoExtension.class)` to initialize Mockito annotations per test. If not using the extension, you can explicitly call `MockitoAnnotations.openMocks(this)` and close the `AutoCloseable` according to the lifecycle. Do not use both initialization mechanisms on the same test class.

## 3. Java Example: Two-Layer Dependency Graph

Suppose an application needs to check stock before saving a reservation. `ReservationService` coordinates the flow; `DefaultStockCheck` uses a port to fetch available quantity; `ReservationStore` persists the outcome.

Place the classes in package `com.example.reservation`; the example uses Java 17, JUnit Jupiter, and Mockito. Each `public interface` or `public class` below belongs in its own `.java` file of the same name.

### 3.1. Infrastructure Contracts

```java
// StockGateway.java
package com.example.reservation;

public interface StockGateway {
    int availableUnits(String sku);
}
```

```java
// ReservationStore.java
package com.example.reservation;

public interface ReservationStore {
    void save(String sku, int quantity);
}
```

`StockGateway` and `ReservationStore` are suitable boundaries for mocks in unit tests: one supplies indirect input, and the other represents a data-writing side effect.

### 3.2. Stock Check Policy

```java
// StockCheck.java
package com.example.reservation;

public interface StockCheck {
    boolean canReserve(String sku, int quantity);
}
```

```java
// DefaultStockCheck.java
package com.example.reservation;

public final class DefaultStockCheck implements StockCheck {
    private final StockGateway stockGateway;

    public DefaultStockCheck(StockGateway stockGateway) {
        this.stockGateway = stockGateway;
    }

    @Override
    public boolean canReserve(String sku, int quantity) {
        return stockGateway.availableUnits(sku) >= quantity;
    }
}
```

`DefaultStockCheck` has its own dependency on `StockGateway`. The `StockCheck` contract also allows testing **only `ReservationService`** by mocking this policy directly when needed.

### 3.3. Object Under Test

```java
// ReservationService.java
package com.example.reservation;

public final class ReservationService {
    private final StockCheck stockCheck;
    private final ReservationStore store;

    public ReservationService(StockCheck stockCheck, ReservationStore store) {
        this.stockCheck = stockCheck;
        this.store = store;
    }

    public boolean reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        if (!stockCheck.canReserve(sku, quantity)) {
            return false;
        }

        store.save(sku, quantity);
        return true;
    }
}
```

The example intentionally keeps the constructor short without `null` checks in order to show the consequence of an initialization graph missing a dependency in the next section. In production code, `Objects.requireNonNull(...)` can be used to detect missing configuration right when creating the service.

## 4. Common Mistake: Expecting `@InjectMocks` to Build the Whole Graph

This is an **error-demonstration test** and should not be kept in a test suite:

```java
package com.example.reservation;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BrokenReservationServiceTest {
    @Mock StockGateway stockGateway;
    @Mock ReservationStore store;

    @InjectMocks ReservationService service;

    @Test
    void reserveOrder() {
        service.reserve("SKU-7", 2); // Error: stockCheck may still be null.
    }
}
```

`@InjectMocks` sees the constructor `ReservationService(StockCheck, ReservationStore)`. It finds the mock for `ReservationStore`, but **there is no mock/spy of type `StockCheck`**. Mockito does not deduce that it should create `new DefaultStockCheck(stockGateway)` to fill the gap. With this constructor, the unsatisfied `StockCheck` dependency may be passed `null`. When `reserve(...)` calls `stockCheck.canReserve(...)`, the test hits a `NullPointerException`.

If you add `Objects.requireNonNull(stockCheck, "stockCheck")` in the constructor, the configuration error will surface earlier, right when Mockito tries to instantiate `ReservationService`. That is helpful fail-fast behavior, yet it still **does not solve** missing an object in the middle of the graph.

Do not try to fix this by adding stubbing on `stockGateway`: even if `when(stockGateway.availableUnits("SKU-7")).thenReturn(5)` is declared, there is no `DefaultStockCheck` calling that mock. In `MockitoExtension` strict mode, the unused stubbing can also cause the test to report `UnnecessaryStubbingException`.

## 5. How to Fix It: Build the Graph Explicitly in Test Setup

When the goal is to test the `ReservationService` flow together with the real stock policy, create `DefaultStockCheck` manually and pass it into the SUT. Mockito still manages the **two mocks at the infrastructure boundaries**.

```java
package com.example.reservation;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock StockGateway stockGateway;
    @Mock ReservationStore store;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        StockCheck stockCheck = new DefaultStockCheck(stockGateway);
        service = new ReservationService(stockCheck, store);
    }

    @Test
    void savesReservationWhenStockIsEnough() {
        when(stockGateway.availableUnits("SKU-7")).thenReturn(5);

        assertTrue(service.reserve("SKU-7", 2));

        verify(store).save("SKU-7", 2);
    }

    @Test
    void doesNotSaveWhenStockIsInsufficient() {
        when(stockGateway.availableUnits("SKU-7")).thenReturn(1);

        assertFalse(service.reserve("SKU-7", 2));

        verifyNoInteractions(store);
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("SKU-7", 0));

        verifyNoInteractions(stockGateway, store);
    }
}
```

`@BeforeEach` recreates the required objects in an easily observable order:

1. Mockito creates mocks for `StockGateway` and `ReservationStore` via the extension.
2. The test creates the **real implementation** `DefaultStockCheck`, passing in the `StockGateway` mock.
3. The test creates `ReservationService`, passing in `StockCheck` and the `ReservationStore` mock.
4. Each test sets stubs for a specific scenario, runs the SUT, and asserts outcomes or meaningful interactions.

From this, the reader knows exactly which logic runs for real and which dependencies are replaced. This example tests the **collaboration of two classes**, `ReservationService` and `DefaultStockCheck`, in a test isolated from infrastructure; there is no need to spin up a Spring container or database. If the goal is only to test the orchestration logic inside `ReservationService` alone, there is a smaller approach in the next section.

## 6. Choosing the Unit Test Boundary: Mock the SUT's Direct Dependency

To test **only `ReservationService`**, we can mock `StockCheck` directly while `DefaultStockCheck` is tested separately. Then there is no need to create or mock `StockGateway` in the service's test:

```java
@ExtendWith(MockitoExtension.class)
class ReservationServiceIsolatedTest {
    @Mock StockCheck stockCheck;
    @Mock ReservationStore store;

    @Test
    void delegatesStockDecisionAndSavesReservation() {
        when(stockCheck.canReserve("SKU-7", 2)).thenReturn(true);
        ReservationService service = new ReservationService(stockCheck, store);

        assertTrue(service.reserve("SKU-7", 2));
        verify(store).save("SKU-7", 2);
    }
}
```

The snippet above requires the corresponding imports (`@Test`, `@ExtendWith`, `@Mock`, `MockitoExtension`, `assertTrue`, `when`, `verify`) as in the complete test earlier. In the case where **both direct dependencies have mocks**, the following form also works and is quite short:

```java
@Mock StockCheck stockCheck;
@Mock ReservationStore store;
@InjectMocks ReservationService service;
```

However, an explicit constructor call `new ReservationService(stockCheck, store)` is usually more transparent when you need to know exactly how the SUT is initialized or when the graph has multiple layers. There is no need for an injection annotation if a `new` statement already conveys the test's full intent.

## 7. Other Complex Cases Prone to Errors

### 7.1. Multiple Dependencies of the Same Type

Suppose a service must send notifications through two channels, both sharing an interface:

```java
interface NotificationPort {
    void send(String message);
}

final class DualChannelNotifier {
    private final NotificationPort primary;
    private final NotificationPort backup;

    DualChannelNotifier(NotificationPort primary, NotificationPort backup) {
        this.primary = primary;
        this.backup = backup;
    }
}
```

If the test has two `@Mock NotificationPort` fields, constructor injection may **not be able to distinguish the meaning** of `primary` and `backup` by type alone. Mock names can help Mockito match in setter or field injection cases, but do not rely on that mechanism to reason reliably about constructor injection. Pass them explicitly:

```java
@Mock NotificationPort primary;
@Mock NotificationPort backup;

DualChannelNotifier notifier = new DualChannelNotifier(primary, backup);
```

That way, reordering or expanding the constructor is reflected directly at the setup site, avoiding situations where tests pass because two roles accidentally received the same mock.

### 7.2. Missing Configuration, Primitives, or Runtime-Supplied Values

A class with a constructor `Service(Gateway gateway, int timeoutMillis, String endpoint)` cannot expect Mockito to automatically fetch `timeoutMillis` or `endpoint` from `application.yml`, environment variables, or `@Value`. If arguments cannot be supplied as mocks, constructor injection might not apply. The test should supply valid configuration values itself via the constructor, a factory, or explicit test configuration.

Similarly, `@InjectMocks` does not invoke lifecycle callbacks like `@PostConstruct`, does not set up transactions/proxies, and does not select beans by `@Qualifier` like Spring. Testing real framework wiring is an **integration test** problem, not Mockito's responsibility.

### 7.3. `final` Fields or Shared State

Mockito can pass mocks into a **constructor** to initialize a `final` field, but the *field injection* strategy does not reassign `final` or `static` fields. A dependency stored in a singleton, static registry, or instantiated via `new` inside a method also does not naturally become controlled by `@InjectMocks`. When such dependencies need replacement, the design should expose them through constructors or clear boundaries.

### 7.4. Circular Dependencies and Multi-Class Initialization Chains

If `A` needs `B`, `B` needs `C`, and `C` needs `A`, `@InjectMocks` is not meant to resolve circular dependencies. Putting `@InjectMocks` on all three fields in a test will not turn Mockito into a recursive container. Review the design responsibilities, break the cycle, or provide mocks at the boundary under test.

### 7.5. Misusing `@Spy` to Stitch the Graph

`@Spy` can preserve a real object's behavior and record calls, yet the spy's real methods can still run. Using a spy as a fix for every unbuilt dependency often makes tests unpredictable; when stubbing, `when(spy.method())` can even run the real method during setup. If you must replace a response, you can use `doReturn(value).when(spy).method()` to avoid real calls at stubbing time. For a simple object, creating a real instance or mocking a clear interface remains easier to understand.

## 8. Troubleshooting When Tests Using `@InjectMocks` Fail

| Symptom | Possible cause | Appropriate action |
| --- | --- | --- |
| `NullPointerException` on a collaborator inside SUT | Mockito could not find a dependency for the constructor or field | Inspect the graph and construct via the constructor with complete arguments |
| Have `@Mock Repository` yet an intermediate service is still `null` | Mockito does not create intermediate objects recursively | Instantiate the real intermediate service or mock the dependency the SUT directly receives |
| Two arguments of the same interface received the wrong mock | Type-only matching cannot distinguish roles in a constructor | Call the constructor explicitly with mocks in the right positions |
| `UnnecessaryStubbingException` | A stub for a lower layer was never called, or the scenario did not take that branch | Remove the unused stub, check the call path, and redesign the test boundary |
| `@Mock`/`@InjectMocks` not initialized | Missing `MockitoExtension` or equivalent annotation initialization | Use `@ExtendWith(MockitoExtension.class)` for JUnit Jupiter |
| Test expects `@Autowired`, `@Value`, or proxies present in the real app | Confusing Mockito with framework initialization mechanisms | Supply explicit configuration in unit tests or write an appropriate integration test |

One strategy to make errors appear early is validating critical dependencies in the constructor:

```java
public ReservationService(StockCheck stockCheck, ReservationStore store) {
    this.stockCheck = java.util.Objects.requireNonNull(stockCheck, "stockCheck");
    this.store = java.util.Objects.requireNonNull(store, "store");
}
```

Replacing the constructor in the example with this version catches a missing `StockCheck` at instantiation time instead of waiting until `reserve(...)` is called. That is a diagnostic improvement, not a substitute for selecting and wiring dependencies properly.

## 9. Rules for Choosing `@InjectMocks` vs. Explicit Constructors

| Situation | Suggestion |
| --- | --- |
| Small SUT with only a few direct dependencies and one matching mock per type | `@InjectMocks` is an acceptable concise shorthand |
| SUT has multiple layers: service → policy → gateway | Build intermediate objects explicitly or mock the interface the SUT directly needs |
| Multiple mocks sharing an interface, long constructor, or primitive/String config | Prefer calling the constructor manually with positional arguments |
| Need to run real logic across several classes while isolating database/API | Use real objects at selected layers and mock infrastructure ports |
| Only need to test the behavior of a single isolated class | Mock that class's direct collaborators; test collaborators separately |
| Need to validate framework configuration, proxies, transactions, or mappings | Write integration tests with the appropriate environment |

Overarching principle: **a test must state its scope clearly**. Avoid letting a constructor change or a newly added dependency silently turn a unit test into one running on an unintended graph. Also avoid `verify(...)` on every invocation: only verify call counts or arguments when they are part of the business contract, such as calling `store.save(...)` when a reservation succeeds.

## 10. Practice Exercises

1. **Reproduce a missing dependency:** Use `BrokenReservationServiceTest` in section 4 and observe the error. Then add `@Mock StockCheck stockCheck` and determine how the test changes. Does it still run `DefaultStockCheck` logic?
2. **Isolate at another layer:** Write a dedicated test for `DefaultStockCheck` using a mocked `StockGateway`: stub returning `3`, check `canReserve("SKU-7", 2)` is `true` and `canReserve("SKU-7", 4)` is `false`.
3. **Spot unused stubbing:** In the test rejecting quantity `0`, add `when(stockGateway.availableUnits("SKU-7")).thenReturn(5)`. Under strict stubbing, investigate why Mockito reports it as unused and fix by removing the unnecessary stub.
4. **Distinguish two mocks of the same type:** Add a second `NotificationPort` to a service class constructor. Compare setup using `@InjectMocks` versus `new Service(primary, backup)`; determine which version expresses roles more clearly.
5. **Catch missing dependencies early:** Replace `ReservationService`'s constructor with the `Objects.requireNonNull` version, rerun the failing example, and note when the exception occurs.

Self-assessment checklist: Is the test checking one class or a group of classes? Are any constructor dependencies unsatisfied? Are mocks placed at the right boundaries? Are intermediate objects that should run for real constructed explicitly? Have `when(...)` stubs and interaction verifications that do not serve business requirements been removed?

**Remember:** `@InjectMocks` is a utility for inserting mocks/spies into **a single target object**, not an application graph builder. For multi-layer dependencies, multiple arguments of the same type, or runtime configuration, explicit constructor injection is usually safer and easier to read. Use Mockito to isolate chosen boundaries, then prioritize assertions on business behavior over relying on internal class layout.

*Reference on the injection mechanism: [Mockito 5 Javadoc – `@InjectMocks`](https://javadoc.io/static/org.mockito/mockito-core/5.5.0/org/mockito/InjectMocks.html).*