# `@InjectMocks` and Mechanisms for Passing Dependencies into the Object Under Test

In Java unit tests, when a service depends on a repository, HTTP client, event publisher, or payment gateway, we usually want to **run the real service** and replace collaborators that have side effects with mocks. Mockito provides `@Mock` to create replacement objects and `@InjectMocks` to help wire them into the **object under test** (*system under test*, SUT).

A common misconception is that `@InjectMocks` **does not turn the service into a mock**, nor **is it a dependency injection container** like Spring. It is a utility that instantiates and tries to inject mocks/spies declared in the test, following specific strategies. Understanding these strategies and limitations helps avoid "accidentally green" tests, confusing `NullPointerException`s, and over-reliance on internal field structures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of `@Mock`, `@Spy`, and `@InjectMocks`.
2. Describe Mockito's three strategies: **constructor injection**, **setter/property injection**, and **field injection**.
3. Use `@ExtendWith(MockitoExtension.class)` with JUnit 5 to initialize and inject mocks in a complete unit test.
4. Explain how Mockito selects dependencies by type and, in cases needing disambiguation, by name.
5. Spot situations such as missing dependencies, multiple constructors, `final` fields, or multiple mocks of the same type that prevent injection from working as expected.
6. Decide when to use `@InjectMocks` and when to instantiate the SUT directly via its constructor so tests remain easy to understand and stable during refactoring.

## 2. Three Annotations Serving Three Different Roles

| Annotation | Object received | Primary purpose |
| --- | --- | --- |
| `@Mock` | A mock created by Mockito; behavior can be stubbed | Replace a dependency to isolate I/O, data, or side effects |
| `@Spy` | A spy backed by a real object, partially stubbable | Observe or override part of the behavior when genuinely needed |
| `@InjectMocks` | **Real object** instantiated by Mockito (or using an existing instance) with mocks/spies attempted to be injected | Reduce dependency wiring boilerplate for the SUT |

Example declaration:

```java
@Mock
PaymentGateway paymentGateway;

@Mock
OrderRepository orderRepository;

@InjectMocks
CheckoutService checkoutService;
```

The first two fields are test doubles. `checkoutService` must run **real logic** for the test to have value. Mockito will try to supply the two mocks to the service; it does not stub or verify on your behalf.

```mermaid
flowchart LR
    T["JUnit 5 + MockitoExtension"] --> M1["@Mock PaymentGateway"]
    T --> M2["@Mock OrderRepository"]
    T --> S["@InjectMocks real CheckoutService"]
    M1 --> S
    M2 --> S
    S --> B["Run business logic, assert outcomes"]
    B --> V["verify important interactions"]
```

Do not interpret `@InjectMocks` as "create a mock and inject it elsewhere." Its true meaning in this context is: **inject the mocks into the annotated object**.

## 3. In What Order Does Mockito Attempt Dependency Injection?

When `@InjectMocks` is processed, Mockito tries strategies in the following order:

1. **Constructor injection:** prioritizes the constructor with the most parameters and attempts to find matching mocks/spies to pass in.
2. **Setter/property injection:** if the constructor strategy cannot be used, attempts to assign via the SUT's setters.
3. **Field injection:** if earlier strategies did not succeed in an applicable way, attempts to assign directly to the SUT's fields.

This is a **priority order**, not a promise that Mockito will always run all three steps. If Mockito successfully instantiates the object via a constructor, it **does not continue** injecting additionally via setters/fields. Attempting injection also does not guarantee every dependency is supplied.

```mermaid
flowchart TD
    A["@InjectMocks SUT"] --> C{"Instantiated via suitable constructor?"}
    C -- "Yes" --> D["Use created instance; stop other injection strategies"]
    C -- "No" --> E["Try setter/property injection"]
    E --> F["Try field injection when appropriate"]
    D --> R["Run test on SUT"]
    F --> R
```

In many cases of a missing dependency, Mockito **does not report an incomplete injection error**. The test might only fail when the SUT accesses a `null` field. Therefore, do not treat JUnit successfully instantiating the test class as proof that every dependency was injected correctly.

## 4. Standard Example: Constructor Injection with JUnit 5 and Mockito

### 4.1. Object Under Test

The service below takes two dependencies via its constructor. `DeliveryGateway` represents the boundary with the shipping system; `OrderRepository` represents persisting order status. Both dependencies can be replaced by mocks in a unit test.

```java
record ShippingOrder(String id, String destination) {}

interface DeliveryGateway {
    String schedule(String orderId, String destination);
}

interface OrderRepository {
    void markScheduled(String orderId, String trackingCode);
}

final class ShippingService {
    private final DeliveryGateway delivery;
    private final OrderRepository orders;

    ShippingService(DeliveryGateway delivery, OrderRepository orders) {
        this.delivery = java.util.Objects.requireNonNull(delivery);
        this.orders = java.util.Objects.requireNonNull(orders);
    }

    String schedule(ShippingOrder order) {
        if (order == null || order.id().isBlank()
                || order.destination().isBlank()) {
            throw new IllegalArgumentException("Dữ liệu đơn hàng không hợp lệ");
        }

        String trackingCode = delivery.schedule(order.id(), order.destination());
        orders.markScheduled(order.id(), trackingCode);
        return trackingCode;
    }
}
```

The constructor requires both dependencies and rejects `null` right at instantiation. This is a good design choice to catch missing configuration early.

### 4.2. Test Using `@InjectMocks`

Assume test dependencies include compatible JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. `MockitoExtension` initializes annotated fields for each test run and manages the Mockito lifecycle.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ShippingServiceTest {
    @Mock
    DeliveryGateway delivery;

    @Mock
    OrderRepository orders;

    @InjectMocks
    ShippingService service;

    @Test
    void lenLichVanChuyenVaCapNhatTrangThai() {
        when(delivery.schedule("O-42", "Ha Noi")).thenReturn("TRK-99");

        String actual = service.schedule(new ShippingOrder("O-42", "Ha Noi"));

        assertEquals("TRK-99", actual);
        verify(delivery).schedule("O-42", "Ha Noi");
        verify(orders).markScheduled("O-42", "TRK-99");
    }

    @Test
    void duLieuKhongHopLeKhongGoiPhuThuoc() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.schedule(new ShippingOrder("O-43", ""))
        );

        verifyNoInteractions(delivery, orders);
    }
}
```

In the first test:

- `@Mock` creates `delivery` and `orders`.
- `@InjectMocks` helps instantiate `ShippingService` and pass the two mocks through its constructor.
- `when(...).thenReturn(...)` **stubs** the gateway's result to control the business branch.
- `assertEquals(...)` checks the observable outcome; `verify(...)` verifies scheduling the shipment and updating the status — two meaningful interactions.

The second test verifies that invalid data is rejected **before** the service calls its dependencies. There is no need to mock `ShippingService` itself; doing so would prevent the logic under test from running.

### 4.3. Equivalent Approach: Passing Mocks Through the Constructor Manually

`@InjectMocks` is a convenience, not mandatory. You can write:

```java
@ExtendWith(MockitoExtension.class)
class ShippingServiceManualTest {
    @Mock DeliveryGateway delivery;
    @Mock OrderRepository orders;

    ShippingService service;

    @org.junit.jupiter.api.BeforeEach
    void setUp() {
        service = new ShippingService(delivery, orders);
    }

    // @Test methods use the real service and two mocks as in the example above.
}
```

Calling the constructor manually makes dependencies **immediately visible in the test**. This approach is often suitable when constructors are complex, have multiple dependencies of the same type, need real configuration values, or when you want tests to fail early at compile time if parameters are missing during refactoring.

## 5. Mechanism 1: Constructor Injection

Mockito prioritizes the constructor with the **largest number of parameters** that it can use. Arguments are resolved from the mocks/spies declared in the test. If an argument of a mockable type cannot be found, Mockito may pass `null`; with unmockable types or unusable constructors, the constructor strategy may not apply.

Example:

```java
interface CustomerDirectory {
    String emailOf(String customerId);
}

interface EmailSender {
    void send(String email, String text);
}

final class WelcomeService {
    private final CustomerDirectory directory;
    private final EmailSender sender;

    WelcomeService(CustomerDirectory directory, EmailSender sender) {
        this.directory = java.util.Objects.requireNonNull(directory);
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void greet(String customerId) {
        sender.send(directory.emailOf(customerId), "Chao mung");
    }
}
```

If the test only declares `@Mock CustomerDirectory directory` and forgets `EmailSender`, creating the SUT may fail immediately in the constructor due to the `requireNonNull` check. If the constructor allows `null`, the test might initialize successfully but fail when `greet(...)` uses `sender`. Do not expect Mockito to always point out precisely "missing EmailSender."

**Important point with multiple constructors:** picking the constructor with the most parameters can cause Mockito to pick a different constructor than the test author imagined. Do not design unit tests that depend on the constructor-selection algorithm. Create the SUT using `new` with explicit arguments if you need control.

| Situation | What to watch out for |
| --- | --- |
| SUT has a constructor with all dependencies, all mocks available | Constructor injection is concise and usually appropriate |
| Missing mock corresponding to a parameter | Risk of `null` or failure to instantiate |
| Multiple different constructors | Mockito prioritizes the largest usable constructor, not necessarily the one you want |
| A parameter is a number, config string, or real value object | Consider calling the constructor manually instead of expecting Mockito to supply values |
| Constructor successfully created the object | Mockito does not continue injecting setters/fields for other dependencies |

## 6. Mechanism 2: Setter/Property Injection

For classes with setters to receive dependencies, Mockito can try injecting via properties if constructor injection did not succeed. Example:

```java
interface AuditSink {
    void record(String message);
}

final class AuditService {
    private AuditSink auditSink;

    AuditService() {}

    void setAuditSink(AuditSink auditSink) {
        this.auditSink = auditSink;
    }

    void acknowledge(String orderId) {
        auditSink.record("ACK:" + orderId);
    }
}
```

Test:

```java
@ExtendWith(MockitoExtension.class)
class AuditServiceTest {
    @Mock AuditSink auditSink;
    @InjectMocks AuditService service;

    @Test
    void ghiNhanDonHang() {
        service.acknowledge("O-1");

        verify(auditSink).record("ACK:O-1");
    }
}
```

When there is **one** candidate of the matching type, Mockito can identify the target setter by **type**. If multiple mocks share a type, the property **name** and mock name can help disambiguate. Mockito does not use business semantics to guess "this is the primary sender" versus "this is the backup sender."

Setter injection suits certain legacy APIs or frameworks requiring setters. For new services, **constructor injection is usually clearer** because it expresses required dependencies and allows `final` fields.

## 7. Mechanism 3: Field Injection

Mockito can also assign mocks directly into fields of the SUT, including `private` fields, when injection conditions apply. This example simulates an old class without a constructor accepting dependencies:

```java
interface ReportStore {
    void save(String reportId);
}

final class LegacyReportService {
    private ReportStore store;

    void generate(String reportId) {
        store.save(reportId);
    }
}
```

Test:

```java
@ExtendWith(MockitoExtension.class)
class LegacyReportServiceTest {
    @Mock ReportStore store;
    @InjectMocks LegacyReportService service;

    @Test
    void luuBaoCao() {
        service.generate("R-7");

        verify(store).save("R-7");
    }
}
```

When there is no dependency-injecting constructor, Mockito can instantiate the service via the no-arg constructor and assign `store`. Field injection can help test legacy code, but it **hides required dependencies**: in production, an object created directly with `new LegacyReportService()` might have `store == null`.

Mockito **ignores `static` and `final` fields** during field injection. In new designs, make required dependencies `private final` and supply them via constructor to ensure object validity right upon construction.

## 8. Multiple Mocks of the Same Type: Disambiguating by Name

Suppose a service has two notification channels sharing an interface:

```java
interface MessageSender {
    void send(String message);
}

final class NoticeService {
    private MessageSender primarySender;
    private MessageSender backupSender;

    void notifyPrimary(String text) {
        primarySender.send(text);
    }
}
```

If the test simply declares two `MessageSender` mocks, Mockito cannot infer "primary" or "backup" from the type alone. With setter/field injection, Mockito tries matching **by type first**, then uses **name** when multiple candidates share the same type.

```java
@ExtendWith(MockitoExtension.class)
class NoticeServiceTest {
    @Mock(name = "primarySender")
    MessageSender primary;

    @Mock(name = "backupSender")
    MessageSender backup;

    @InjectMocks
    NoticeService service;

    @Test
    void guiQuaKenhChinh() {
        service.notifyPrimary("Da xac nhan");
        verify(primary).send("Da xac nhan");
        verifyNoInteractions(backup);
    }
}
```

The name in `@Mock(name = "...")` can help Mockito bind to the right field or property when types overlap. However, **constructor injection resolves primarily by type** and you should not rely on names to distinguish parameters sharing an interface. In cases with multiple dependencies of the same type and distinct roles, creating the SUT explicitly is the clear choice:

```java
NoticeService service = new NoticeService(primary, backup);
```

The line above illustrates **the design you should have after adding a constructor**; the `NoticeService` class in the legacy example above did not yet define a two-parameter constructor. In real code, add the appropriate constructor before applying this approach.

## 9. @InjectMocks Is Not a Dependency Injection Framework

`@InjectMocks` is designed to **reduce setup boilerplate in unit tests**, not to build a complete object graph. Compared to Spring or a full DI framework, it has important limitations:

| Topic | `@InjectMocks` | DI framework like Spring |
| --- | --- | --- |
| Goal | Wire declared mocks/spies into one SUT in a test | Configure and manage application dependencies |
| Finding dependencies | Relies on mocks/spies within test scope | Based on bean definitions, component scanning, configuration... |
| Building multi-layer graphs | Does not automatically construct an entire dependency graph | Can create and link multiple beans |
| Qualifier, profile, scope config | Does not replace these mechanisms | Supported depending on framework |
| Reporting missing dependencies | May not report missing injection clearly | Typically validates configuration when building the context |
| Startup cost | Lightweight, no application context needed | May need context initialization |

For example, if `OrderService` needs `PaymentService`, and `PaymentService` needs `BankClient`, declaring:

```java
@Mock BankClient bankClient;
@InjectMocks OrderService orderService;
```

**does not mean** Mockito will automatically create `PaymentService`, inject `BankClient` into it, and pass it into `OrderService`. To test `OrderService` logic in isolation, we usually mock `PaymentService` itself (or its interface). To run both real classes together, wire the graph manually with the needed dependencies and test at the appropriate layer.

Some projects use Spring Boot and `@MockBean` or `@MockitoBean` (depending on version) to replace beans in the application context. That is a **framework integration mechanism**, not an effect of `@InjectMocks`. If the goal is a pure unit test, `MockitoExtension` and constructor injection are usually faster and clearer than starting a context.

## 10. @InjectMocks with @Spy: Usable, with Caution

`@Spy` wraps a real object and calls real methods by default when unstubbed. Mockito can consider a spy a candidate for injection; it does not only handle `@Mock` fields.

Example:

```java
@Spy
PriceFormatter formatter = new PriceFormatter();

@Mock
InvoiceGateway gateway;

@InjectMocks
InvoiceService service;
```

The class names are only to illustrate the relationship. With a spy, the syntax `when(spy.method()).thenReturn(...)` can invoke the real method **right at stub setup time**. When side effects must be avoided, use the form `doReturn(value).when(spy).method()`.

Normally, if `PriceFormatter` is a pure class that is easy to construct and deterministic, you can pass a **real instance** via constructor without needing a spy. Only use a spy when you genuinely need to observe or replace part of the behavior. Do not spy the SUT just to verify its own internal methods; that kind of test is often brittle during refactoring.

## 11. Annotation Lifecycle: MockitoExtension and openMocks

With **JUnit 5**, the common approach is:

```java
@ExtendWith(MockitoExtension.class)
class SomeServiceTest {
    @Mock SomeGateway gateway;
    @InjectMocks SomeService service;
}
```

MockitoExtension processes annotations for each test and helps detect unused stubs under the appropriate strictness settings. You do not need to also call `MockitoAnnotations.openMocks(this)` when already using the extension in the same test, as doing so can duplicate setup.

If not using the extension, you can manually initialize annotations in `@BeforeEach`:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.MockitoAnnotations;

class SomeServiceTest {
    @Mock SomeGateway gateway;
    @InjectMocks SomeService service;
    AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }
}
```

`AutoCloseable` is closed after the test to finish the lifecycle properly. The example above is for manual Mockito management; in JUnit 5 code, **prefer one consistent initialization mechanism** rather than arbitrarily mixing two mechanisms.

## 12. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `service` is `null` when the test starts | Annotations not initialized / missing `MockitoExtension` or `openMocks` | Add an appropriate initialization mechanism |
| `NullPointerException` inside the service | Missing dependency; Mockito could not inject or used constructor with a `null` dependency | Check the constructor, mock list, and instantiate the SUT manually if needed |
| Two dependencies of the same type are swapped or not injected | Type matching is ambiguous, names do not match | Name mocks to match fields/properties; better yet, use an explicit constructor |
| `final` field is not assigned | Field injection ignores `final` | Use constructor injection |
| After adding a new constructor, tests start failing | Mockito picked the largest constructor or skipped setters/fields after creating the SUT | Inspect the initialization path; consider calling `new` explicitly |
| Using `@InjectMocks` yet the test still calls real services | I/O boundary was not replaced; SUT creates its dependency internally | Refactor to constructor injection; mock the corresponding port |
| Test verifies every single call in detail | Test is coupled to implementation | Only verify side-effect contracts, combined with asserting outputs |
| Test is "green" yet the service did not actually run | The SUT itself may have been mocked, or only stubs are being tested | Ensure the SUT is a real object with business assertions |

**Note on setup order:** if you choose `@InjectMocks`, let MockitoExtension initialize mocks and the SUT before the `@Test` method runs. If you both use `@InjectMocks` and reassign `service` in `@BeforeEach`, the final object is the one you assigned yourself; use one consistent style so readers do not have to guess.

## 13. Choosing the Right Injection Style for Your Test

Here are common choices:

| Case | Approach to consider |
| --- | --- |
| Small service, constructor with clear mockable dependencies | `@InjectMocks` and `MockitoExtension` are convenient and concise |
| Service with multiple dependencies of the same interface, or configuration parameters | Instantiate the SUT via an explicit constructor |
| Legacy class with only setters | `@InjectMocks` can leverage setters while planning to clarify dependencies |
| Legacy class with only field dependencies | `@InjectMocks` can assist with field injection; refactor to constructor when possible |
| Dependencies with `final` fields | Inject via constructor |
| Need to instantiate multiple layers of real objects | Build the graph manually or use the right type of integration test |
| Need to verify real HTTP/database works | Integration test / contract test; do not expect `@InjectMocks` to prove connectivity |

### Practice Exercise

Given an `InvoiceService` class depending on `InvoiceRepository` and two `NotificationSender`s (primary email and backup email). Try:

1. Writing a constructor accepting three dependencies and using `@Mock` for each dependency.
2. Initializing `InvoiceService` once with `@InjectMocks`, and once with `new InvoiceService(repository, primarySender, backupSender)`.
3. Adding a constructor with more parameters and observing the clarity of both setup styles.
4. Testing the requirement: when saving the invoice succeeds, send via the primary channel; when saving fails, do not send. Verify only these interactions.
5. Trying two mocks of the same type and observing why an explicit constructor avoids the risk of misresolving roles.

The goal of the exercise is not to maximize the number of annotations. It is to **prove the invoice logic executes for real, dependencies are replaced intentionally, and the test remains easy to understand when class structure changes**.

## 14. Key Takeaways

`@InjectMocks` is a helper for injecting **mocks/spies into a real SUT**, in the priority order **constructor → setter → field**. Mockito does not guarantee building an entire graph or catching every missing dependency. If constructor instantiation succeeded, do not expect Mockito to keep injecting via the remaining mechanisms. `static` and `final` fields are skipped by field injection, and multiple mocks of the same type require special care.

In testable Java design, **explicit constructor injection** remains the strongest anchor. Use `@InjectMocks` when it makes setup cleaner without hiding important choices. Whether using annotations or calling `new` directly, stub minimally and verify business-meaningful interactions so unit tests provide strong signals and stay resilient to refactoring.