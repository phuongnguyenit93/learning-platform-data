# Creating Mocks with `Mockito.mock` and Naming for Diagnostics

In Java unit tests, **`Mockito.mock(...)`** creates a replacement object (*test double*) for a collaborator of the class under test. You can configure that object to return expected results using `when(...).thenReturn(...)` and check important interactions using `verify(...)`. When a test has multiple collaborators of the same type or long failure messages, **meaningful mock naming** helps immediately identify which invocation was missing or had wrong arguments.

This lesson belongs to the **Mock Creation** chapter of the Mockito and test doubles module: focusing on how to call `mock(Class)`, `mock(Class, String)`, `withSettings().name(...)`, comparing them with `@Mock(name = ...)`, and using names to diagnose failures without making tests overly coupled to implementation details.

## 1. What Object Does `Mockito.mock(...)` Create?

Suppose a `ShipmentService` needs to query an inventory system and save a shipment order. In production, the collaborators might call HTTP or a database; in a unit test, we supply mocks directly to the service through its constructor.

~~~mermaid
flowchart LR
    T["JUnit 5 test"] --> S["ShipmentService<br/>Real SUT"]
    S --> G["StockGateway<br/>Mockito mock"]
    S --> R["ShipmentStore<br/>Mockito mock"]
    G -. "production implementation" .-> H["HTTP / inventory API"]
    R -. "production implementation" .-> D["Database"]
~~~

With the statement:

~~~java
StockGateway stock = Mockito.mock(StockGateway.class);
~~~

Mockito creates an object compatible with the `StockGateway` type, capable of recording invocations and accepting *stubbing* rules. This object **does not automatically become** a real HTTP implementation, does not execute the interface's business logic, and does not hold inventory data unless the test configures the appropriate behavior.

Characteristics to distinguish:

- **Type of the mock:** the returned object is assigned to a variable of the same interface or class type being replaced; the compiler still checks which methods can be called.
- **Default responses:** when not stubbed, a standard mock uses Mockito's default answers, such as `false` for `boolean`, `0` for integer numbers, or `null` for many reference types. Some special types such as collections/optionals have their own default answers; do not assume all types return `null`.
- **Interaction history:** the mock records invocations so `verify(...)` can verify them afterward.
- **Does not run real logic by default:** methods of a mocked collaborator normally do not execute a real implementation. Keeping part of the real behavior requires another mechanism such as a spy, though side effects must be considered.
- **Scope of use:** in unit tests, mocks are typically created for gateways accessing the network, databases, time, or external effects; value objects and pure calculations should usually use real objects.

Mockito supports both the *stub* role (only configuring responses) and the *mock* role in the sense of interaction testing. How it is used in each test determines its purpose, not the variable name.

## 2. Three Common Syntaxes for Creating Mocks

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

// 1. Create a mock by type, without specifying a name
StockGateway stock = mock(StockGateway.class);

// 2. Create a mock and name it to aid failure messages
StockGateway reservedStock = mock(
    StockGateway.class,
    "stockGatewayForReservation"
);

// 3. Name via MockSettings; suitable when combining options
StockGateway priorityStock = mock(
    StockGateway.class,
    withSettings().name("priorityStockGateway")
);
~~~

| Syntax | When to use | Characteristics |
| --- | --- | --- |
| `mock(StockGateway.class)` | Only one easily distinguishable collaborator and no other options needed. | Concise; Mockito automatically assigns a default descriptive name to the mock. |
| `mock(StockGateway.class, "stockGateway")` | Want a readable label in verification failure messages. | Direct, without needing `MockSettings`. |
| `mock(StockGateway.class, withSettings().name("stockGateway"))` | Want to set a name combined with other mock settings. | Can be extended with the `MockSettings` configuration API when genuinely needed. |
| `@Mock(name = "stockGateway")` | Test uses MockitoExtension and fields are managed by the JUnit Jupiter lifecycle. | Mockito creates the mock from the annotation; no need to call `mock(...)` in each test. |

**A mock name is a diagnostic label**, not a Spring bean name, repository identifier, method name, or argument-matching string. Setting a name does not cause `reserve(...)` to automatically return a different result, does not turn a mock into a spy, and does not replace the stubbing step.

With `mock(Class)`, Mockito can include a default name derived from the type in failure messages. If you create **two mocks of the same interface**, the default names may look similar or fail to express their specific roles; in that case, explicit names are much more helpful.

## 3. Complete Example: Real Service, Two Named Mocks

The example uses Java 17+ (for `record`), JUnit Jupiter, and Mockito. The illustrative types below can be placed in the same test package; in a real project, each `public` top-level type needs its corresponding Java file.

~~~java
// Illustrative types in the same package
interface StockGateway {
    boolean reserve(String sku, int quantity);
}

interface ShipmentStore {
    void save(Shipment shipment);
}

record Shipment(String id, String sku, int quantity) {}

enum ShipmentResult {
    CREATED,
    OUT_OF_STOCK
}

final class ShipmentService {
    private final StockGateway stock;
    private final ShipmentStore store;

    ShipmentService(StockGateway stock, ShipmentStore store) {
        this.stock = java.util.Objects.requireNonNull(stock);
        this.store = java.util.Objects.requireNonNull(store);
    }

    ShipmentResult create(String id, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
        if (!stock.reserve(sku, quantity)) {
            return ShipmentResult.OUT_OF_STOCK;
        }

        store.save(new Shipment(id, sku, quantity));
        return ShipmentResult.CREATED;
    }
}
~~~

The test creates mocks using `mock(Class, String)` right inside the test method; this approach **does not require `MockitoExtension`** because the mocks are created directly.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ShipmentServiceTest {
    @Test
    void conHangThiTaoLenhGiao() {
        StockGateway stock = mock(
            StockGateway.class, "stockGateway"
        );
        ShipmentStore store = mock(
            ShipmentStore.class, "shipmentStore"
        );
        ShipmentService service = new ShipmentService(stock, store);

        when(stock.reserve("SKU-17", 2)).thenReturn(true);

        ShipmentResult result = service.create(
            "SHIP-9", "SKU-17", 2
        );

        assertEquals(ShipmentResult.CREATED, result);
        verify(store).save(new Shipment("SHIP-9", "SKU-17", 2));
    }

    @Test
    void hetHangThiKhongLuuLenhGiao() {
        StockGateway stock = mock(
            StockGateway.class, "stockGateway"
        );
        ShipmentStore store = mock(
            ShipmentStore.class, "shipmentStore"
        );
        ShipmentService service = new ShipmentService(stock, store);

        when(stock.reserve("SKU-18", 3)).thenReturn(false);

        ShipmentResult result = service.create(
            "SHIP-10", "SKU-18", 3
        );

        assertEquals(ShipmentResult.OUT_OF_STOCK, result);
        verify(store, never()).save(any(Shipment.class));
    }
}
~~~

In the first test:

1. `mock(StockGateway.class, "stockGateway")` and `mock(ShipmentStore.class, "shipmentStore")` create two doubles, using names that express their roles.
2. `when(stock.reserve("SKU-17", 2)).thenReturn(true)` provides the answer to enter the shipment creation branch.
3. `assertEquals(...)` checks the public result.
4. `verify(store).save(...)` verifies the critical effect: when stock reservation succeeds, the service must send the right shipment to the store. Since a `record` has value-based `equals`, comparing against a new `Shipment` is appropriate.

In the second test, `verify(store, never()).save(any(Shipment.class))` protects the requirement "when out of stock, do not save the shipment." `never()` is equivalent to verifying an invocation count of 0; the test is not obligated to check every getter or the order of all invocations.

**Note on stubbing:** when unstubbed, `boolean reserve(...)` normally returns `false`. Even so, writing `thenReturn(false)` in the out-of-stock scenario helps the reader understand the input condition the test intentionally sets up.

## 4. How Do Mock Names Help Diagnose Failures?

Suppose a service has two notification channels both implementing the `Notifier` interface: one channel for customers and one channel for audit.

~~~java
interface Notifier {
    void send(String message);
}
~~~

We name them by **role**, not just by Java type:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

Notifier customerNotifier = mock(
    Notifier.class, "customerNotifier"
);
Notifier auditNotifier = mock(
    Notifier.class, "auditNotifier"
);

customerNotifier.send("Đơn hàng đã được tạo");

// INTENTIONALLY FAILING example to illustrate diagnostics:
verify(auditNotifier).send("Đơn hàng đã được tạo");
~~~

The actual call occurred on `customerNotifier`, while the test demands a call on `auditNotifier`. Mockito will report a verification failure because `auditNotifier` has not received the required invocation. Depending on the version and error type, the message will use the mock name or display it in the related details, making it easy to distinguish two objects of the same type.

The example above **is not a test to keep as-is when running the suite**: the `verify(auditNotifier)...` line was written wrong on purpose to illustrate the failure message. A valid test must verify the exact channel expected by the business requirement.

Comparing naming approaches:

| Less informative | Easier to diagnose | Why? |
| --- | --- | --- |
| `mock(Notifier.class)` twice | `"customerNotifier"`, `"auditNotifier"` | Distinguishes two roles sharing the same interface. |
| `"mock1"`, `"mock2"` | `"primaryInventoryGateway"`, `"backupInventoryGateway"` | Helps trace primary/fallback branches when verification fails. |
| `"x"` or overly long names | `"shipmentStore"` | Short, close to the port name and test intent. |
| Names containing constantly changing test data | Stable role names | Avoids making mock names noisy per dataset. |

Mock names can also be useful in internal logs, but **there is no contract that every Mockito exception type will display the name in the exact same format**. Do not write assertions checking the entire error message string or treat the mock name as business output.

### A Mock Name Is Not a Matcher

~~~java
StockGateway stock = mock(
    StockGateway.class, "stockGateway"
);

when(stock.reserve("SKU-17", 2)).thenReturn(true);
~~~

The `"stockGateway"` label only describes the mock. The `reserve("SKU-17", 2)` call is still matched by the method's parameters. Matchers such as `eq(...)`, `anyString()`, and `anyInt()` only participate in stubbing or verifying **method arguments**, not selecting a mock by name.

## 5. Naming via `withSettings()`

If a test needs to build a mock with advanced settings, use `MockSettings`:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

StockGateway stock = mock(
    StockGateway.class,
    withSettings().name("stockGateway")
);
~~~

For just setting a name, the `mock(Class, String)` overload is simpler. `withSettings()` is suitable when adding intentional configuration; for example, `defaultAnswer(...)` adjusts how **unstubbed calls** are answered. Changing the default answer affects test semantics and should be considered separately, not done merely to set a name.

You can inspect mock creation details when diagnosing:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockingDetails;

StockGateway stock = mock(
    StockGateway.class, "stockGateway"
);

String mockName = mockingDetails(stock)
    .getMockCreationSettings()
    .getMockName()
    .toString();

// mockName contains the configured name: "stockGateway"
~~~

This is a tool for understanding configuration; **you normally do not need to assert mock names in business unit tests**. What needs to be verified remains the result from the SUT and its effects on collaborators.

## 6. Comparing `mock(...)` with `@Mock(name = ...)`

Mockito supports setting the name directly on test fields:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShipmentServiceAnnotatedTest {
    @Mock(name = "stockGateway")
    StockGateway stock;

    @Mock(name = "shipmentStore")
    ShipmentStore store;

    @Test
    void taoLenhKhiConHang() {
        when(stock.reserve("SKU-17", 2)).thenReturn(true);

        ShipmentResult result = new ShipmentService(stock, store)
            .create("SHIP-9", "SKU-17", 2);

        assertEquals(ShipmentResult.CREATED, result);
        verify(store).save(new Shipment("SHIP-9", "SKU-17", 2));
    }
}
~~~

`MockitoExtension` (artifact `mockito-junit-jupiter`) initializes `@Mock` fields according to the JUnit Jupiter lifecycle. If you use `@Mock` without enabling the extension or the corresponding annotation initialization mechanism, the field may remain `null`.

Normally, if `name` is not set in `@Mock`, Mockito can use the field name as the mock name. Therefore:

~~~java
@Mock
StockGateway stockGateway;
~~~

usually already produces readable messages. You can set `@Mock(name = "primaryStockGateway")` when the field name does not clearly convey the role or when a specific label is needed.

**Note when using `@InjectMocks`:** Mockito may rely on the mock name to resolve field/property injection when there are multiple candidates of the same type; thus, the name can sometimes also affect the automatic dependency wiring step of the annotation mechanism. Even so, for tests that need exact control over which collaborator the SUT receives, calling the constructor directly as in the example above is usually clearer. Do not use mock names as a substitute for proper interface and constructor design.

## 7. Minimal Dependency Setup

With **JUnit Jupiter + Mockito**, the following Gradle Kotlin DSL example uses illustrative versions; align versions with your project's BOM or version catalog:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.12.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter:5.18.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

- If you **only** create mocks with `Mockito.mock(...)` in unit tests, you need Mockito core; the `mockito-junit-jupiter` artifact adds extension integration (and pulls in core transitively).
- `@Mock` + `MockitoExtension` uses `mockito-junit-jupiter`. `@Test` and the assertions here belong to JUnit Jupiter.
- Run with `./gradlew test` on Linux/macOS or `gradlew.bat test` on Windows. For Maven, equivalent test-scoped dependencies and a runner supporting JUnit Platform are needed.
- The versions above are **illustrative**, not claims about the latest release. Depending on the JDK, some Mockito inline mock maker environments also require Java agent configuration when running tests; that concern is separate from naming mocks.

Mockito handles many class and interface cases, but mocking `final` classes, static methods, or constructors also depends on the mock maker, version, and JVM limitations. In this lesson on **mock creation**, prefer mocking interfaces to make dependency boundaries clear.

## 8. Common Mistakes When Creating and Naming Mocks

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `verify(...)` reports no invocation seen | SUT called another collaborator, branch did not run, or arguments did not match | Read the mock name in the diagnostic, check test conditions and verify arguments. |
| `stock` mock always returns `false` | Not stubbed or stubbing does not match arguments | Check `when(stock.reserve(...)).thenReturn(true)` and the actual inputs. |
| `@Mock` is `null` | Annotations not initialized | Enable `MockitoExtension` or create directly via `mock(...)`. |
| `NotAMockException` | Passed a real/non-mock object into `verify` or an API expecting a mock | Check which object the variable points to and whether it was reassigned. |
| `InvalidUseOfMatchersException` | Mixed literals and matchers in the same call | Use matchers for all arguments in that call, e.g. `eq("SKU-17"), anyInt()`. |
| `UnnecessaryStubbingException` | Configured a stub that the test flow never calls | Remove the unused stub and configure it only in tests that actually use it. |
| Two mocks of the same type are hard to tell apart | Automatic names do not reflect roles | Use names like `"primaryGateway"` and `"backupGateway"`. |
| Tests break easily when refactoring | Over-verifying call counts, order, or internal calls | Only verify interactions required by the business contract. |

### Three Misconceptions to Avoid

**1. "Once named, the mock will behave just like the real port."** A name is a label; a mock does not automatically call HTTP, write to a database, or return valid data. To test a real adapter, write integration/contract tests at the corresponding boundary.

**2. "The more `verify` calls, the more reliable the test."** If the service's public behavior is correct but a refactoring changes harmless internal calls, the test can break from over-verification. Check outcomes and interactions that are genuinely requirements.

**3. "The more detailed the mock name, the better."** Names packed with input data, test method names, or mutable state often make diagnostics harder to read. Prioritize **the collaborator's role in the scenario** and keep input data inside `when`/`verify`.

## 9. Practice Exercise

A `PaymentService` has two dependencies of the same `PaymentGateway` type: a primary gateway and a fallback gateway. Business requirement: if the primary gateway rejects due to unavailability, the service tries the fallback gateway, and when the fallback gateway succeeds, it saves the transaction.

**Practice requirements:**

1. Write two `Mockito.mock(PaymentGateway.class, "...")` calls with names clearly indicating **primary** and **fallback**.
2. Use `when(...).thenReturn(...)` to create the scenario where the primary gateway is unavailable and the fallback gateway succeeds.
3. Assert the service's public outcome; only use `verify` for switching to fallback and recording the transaction if that is what needs to be proven.
4. Try intentionally verifying the wrong gateway, observe the message, and then fix it.
5. Rewrite the same exercise using `@Mock(name = ...)` and `MockitoExtension`; explain the difference in initialization.

**Hint for creating the mocks:**

~~~java
PaymentGateway primary = Mockito.mock(
    PaymentGateway.class, "primaryPaymentGateway"
);
PaymentGateway fallback = Mockito.mock(
    PaymentGateway.class, "fallbackPaymentGateway"
);
~~~

The answer for each situation should be based on the **actual `PaymentService` API and gateway failover policy**; do not invent matchers or `verify` calls for methods not in the contract. With two mocks sharing an interface, role-based names make comparing failures more accurate; correctness is still determined by assertions and verification of business behavior.

## 10. Checklist for Choosing Useful Mock Names

- **Boundary:** Which direct collaborator of the SUT is being mocked?
- **Type:** Does the interface/class match the contract the service receives through its constructor?
- **Name:** If there are multiple mocks of the same type, do the names clearly distinguish roles (`primary`, `fallback`, `audit`)?
- **Stubbing:** Are only the responses needed for the current test branch configured?
- **Assertion:** Are return values or public state checked?
- **Verification:** Are only the calls/effects genuinely committed to by the business requirement verified?
- **Initialization:** If using `@Mock`, is the extension/runner properly enabled?
- **Stability:** Can the test continue passing after changing internal details while preserving behavior?

**Remember:** `Mockito.mock(Class)` creates a test double by type; `mock(Class, "name")` and `withSettings().name(...)` add useful diagnostic labels; `@Mock(name = ...)` allows equivalent declarations on test fields. **Good names help find errors faster, but unit test quality comes from sound isolation boundaries, clear stubbing, and sufficient verification.**
