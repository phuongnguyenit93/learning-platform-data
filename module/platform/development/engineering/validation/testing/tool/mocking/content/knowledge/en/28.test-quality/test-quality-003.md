# Avoid Mocking the System Under Test

A unit test can use Mockito with valid syntax, pass very quickly, and still **fail to test a single line of logic in the class we meant to verify**. A common mistake is creating a mock of the very service under test, configuring `when(service.method()).thenReturn(...)`, and then asserting that `service.method()` returns the stubbed value. In that situation, Mockito merely does what we told it to do; **the service's implementation never runs**.

The foundational rule is: **keep the system under test (SUT) as the real implementation; create test doubles for dependencies sitting at boundaries that need isolation**. A mock can be the right choice for an HTTP client, repository, message publisher, or another service *below* the SUT. There is no rule saying "every service is forbidden from being mocked": a service is the **SUT in a business logic test**, yet can simply be a **mocked dependency in a controller test**.

This lesson belongs to the **Test Quality** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module: practicing test doubles and Mockito in Java, from stubbing and matchers to `verify` and `ArgumentCaptor`; distinguishing mock, stub, fake, and spy; and writing tests that protect contracts while breaking less during refactoring. Examples use **Java 17, JUnit Jupiter (JUnit 5), and Mockito**.

## 1. Identify the SUT Before Creating Any Mock

Before writing `@Mock`, answer:

1. **What behavior needs to be proven?** For example: "Insufficient stock does not charge payment," or "HTTP controller maps out-of-stock status to 409."
2. **Which production code must run for real to prove it?** That is the SUT.
3. **Which components only supply data or cause hard-to-control I/O?** Those can be mocks/stubs/fakes.
4. **What outcome is observed from the outside?** Return value, exception, persisted data, or business-meaningful interaction.

~~~mermaid
flowchart TD
    Q["Test question"] --> S["Choose object containing logic<br/>to verify = SUT"]
    S --> R["Run real SUT implementation"]
    R --> D["Isolate dependency ports<br/>with mock/stub/fake"]
    D --> A["Call public API of SUT"]
    A --> V["Assert output / exception"]
    V --> I["Verify necessary side effects"]
~~~

If a test just calls a mock of the SUT itself, the diagram skips the most important step: **running the real implementation**.

For example, an ordering application has these classes:

~~~mermaid
flowchart LR
    H["HTTP Controller"] --> S["CheckoutService<br/>business logic"]
    S --> I["StockGateway"]
    S --> P["PriceCatalog"]
    S --> C["PaymentGateway"]
    S --> O["OrderStore"]
    S --> N["NotificationPort"]
    I -.-> X["Inventory API"]
    P -.-> Y["Price API"]
    C -.-> Z["Payment provider"]
    O -.-> B["Database"]
    N -.-> M["Email / broker"]
~~~

In **`CheckoutService` tests**, the SUT is `CheckoutService`; the five ports are mocked. In **HTTP controller tests**, the SUT is the controller; `CheckoutService` can be mocked because it is only a collaborator. Boundaries are chosen by **the question the test asks**, not by class name.

## 2. Anti-Pattern: Mock the SUT and Assert It Returns the Stubbed Value

An example that looks reasonable on the surface but does not actually test the service:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class BadCheckoutTest {
    @Test
    void mockChinhServiceKhongKiemTraDuocLogic() {
        CheckoutService service = mock(CheckoutService.class);

        PlaceOrder command =
            new PlaceOrder("ORD-17", "C-5", "SKU-7", 2);

        PlacementResult expected = new PlacementResult(
            "ORD-17", PlacementStatus.CONFIRMED, 2_500L
        );

        when(service.place(command)).thenReturn(expected);

        PlacementResult actual = service.place(command);

        assertEquals(expected, actual);
        verify(service).place(command);
    }
}
~~~

Here, `CheckoutService` is the class intended to be tested, yet `service` was created via `Mockito.mock(...)`. `when(...).thenReturn(expected)` defines the mock's answer. `assertEquals(...)` confirms that exact answer. `verify(service).place(command)` confirms the test called the mock once.

**No step invokes the real body of `CheckoutService.place(...)`.** A serious bug in the implementation, or even deleting the save-order call from the production method, would not turn this test red.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as CheckoutService mock
    participant R as Production CheckoutService
    T->>M: when(place(command)).thenReturn(expected)
    T->>M: place(command)
    M-->>T: expected set by test
    T->>T: assertEquals(expected, actual)
    Note over R: Never called
~~~

This is a **tautological test**: the outcome depends primarily on the test's own setup, not on the behavior needing protection.

**How to spot it:** the test name claims "service calculates/decides correctly," yet Arrange has `@Mock CheckoutService service` or `mock(CheckoutService.class)`, and Act invokes that mock variable directly.

## 3. Distinguish Mocking the SUT from Mocking a Dependency of the SUT

The same `when(...).thenReturn(...)` statement can be **right or wrong** depending on which object receives it:

| Code Snippet | What Is the Test Actually Checking? | Assessment |
| --- | --- | --- |
| `CheckoutService sut = mock(CheckoutService.class)` then `sut.place(...)` | Only tests the mock's declared response. | Wrong if the goal is `CheckoutService` logic. |
| `StockGateway stock = mock(StockGateway.class)`, then `new CheckoutService(stock, ...)` | Runs real logic with faked stock. | Right for business unit tests. |
| `PaymentGateway payment = mock(...)`, real SUT handles `false` | Payment-declined branch. | Right. |
| `OrderStore store = mock(...)`, `verify(store).save(...)` after SUT runs | Contractual order-saving effect. | Right if persistence call is what needs verifying. |
| `CheckoutService service = mock(...)`, real controller calls service | **Controller's** mapping for a service result. | Right if controller is the SUT. |
| `HttpRateClient adapter = mock(...)` in a test meant to check the adapter's HTTP URI | Real adapter does not run; sends no HTTP. | Wrong for HTTP integration goals. |

A good test typically has **one clear subject** and collaborators with designated roles. Not every object has to be real, nor does every dependency have to be mocked. We only need to execute **the code relevant to the question**.

## 4. Preparing a Java 17 Domain: A Real Ordering Service

Let us define the models and external ports. `record` makes data immutable and supports value-based equality.

~~~java
record PlaceOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity
) {}

record SavedOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

enum PlacementStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record PlacementResult(
    String orderId,
    PlacementStatus status,
    long totalCents
) {}

interface StockGateway {
    boolean inStock(String sku, int quantity);
}

interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface PaymentGateway {
    boolean charge(String orderId, long totalCents);
}

interface OrderStore {
    void save(SavedOrder order);
}

interface NotificationPort {
    void sendConfirmation(String orderId, String customerId);
}
~~~

**Illustrative business contract:**

- Inputs missing order ID, customer, SKU, or with `quantity <= 0`: reject before calling any ports.
- SKU is trimmed and uppercased before querying stock/price.
- Out of stock: return `OUT_OF_STOCK`; do not look up price, charge, save, or notify.
- In stock but negative price: throw an exception; do not charge/save/notify.
- Payment declined: return `PAYMENT_DECLINED`; do not save/notify.
- Success: compute `unitPrice * quantity`, charge exact amount, save order, send confirmation, then return `CONFIRMED`.

Charging, saving, and sending confirmation are **calls to collaborators** in this example. Mocks let us verify that the service requests those actions; they do not prove that a real payment provider or database committed.

## 5. The Real SUT Implementation Must Run in Tests

~~~java
import java.util.Locale;
import java.util.Objects;

class CheckoutService {
    private final StockGateway stock;
    private final PriceCatalog prices;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final NotificationPort notifications;

    CheckoutService(
            StockGateway stock,
            PriceCatalog prices,
            PaymentGateway payments,
            OrderStore orders,
            NotificationPort notifications) {
        this.stock = Objects.requireNonNull(stock);
        this.prices = Objects.requireNonNull(prices);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.notifications = Objects.requireNonNull(notifications);
    }

    PlacementResult place(PlaceOrder command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Yêu cầu đặt hàng không hợp lệ"
            );
        }

        String sku = command.sku()
            .trim()
            .toUpperCase(Locale.ROOT);

        if (!stock.inStock(sku, command.quantity())) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.OUT_OF_STOCK,
                0L
            );
        }

        long unitPrice = prices.unitPriceCents(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException(
                "Đơn giá không hợp lệ"
            );
        }

        long total = Math.multiplyExact(
            unitPrice, command.quantity()
        );

        if (!payments.charge(command.orderId(), total)) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.PAYMENT_DECLINED,
                0L
            );
        }

        orders.save(new SavedOrder(
            command.orderId(),
            command.customerId(),
            sku,
            command.quantity(),
            total
        ));

        notifications.sendConfirmation(
            command.orderId(),
            command.customerId()
        );

        return new PlacementResult(
            command.orderId(),
            PlacementStatus.CONFIRMED,
            total
        );
    }
}
~~~

This is the **production code under test** in `CheckoutService` tests. If a test creates `mock(CheckoutService.class)`, every branch inside `place` — validation, inventory, pricing, payment, saving, and sending — is bypassed.

Accepting five dependencies via the constructor does not weaken the service; it gives **business logic and I/O a clear boundary**. Tests construct the real SUT using configured mocks, without needing an HTTP server, database, Spring context, or special Java agent just to verify decision flows.

## 6. The Right Way: `@Mock` for Ports, `new` for the SUT

JUnit Jupiter with `MockitoExtension` provides mocks for dependencies. In `@BeforeEach`, only construct the SUT — do not stub every shared branch.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PriceCatalog prices;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock NotificationPort notifications;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            stock, prices, payments, orders, notifications
        );
    }

    private PlaceOrder command() {
        return new PlaceOrder(
            "ORD-17", "C-5", " sku-7 ", 2
        );
    }

    // Subsequent @Test methods belong to this same class.
}
~~~

**The most important thing:** `service` is an instance created via `new CheckoutService(...)`, **not** annotated with `@Mock`. Mockito only owns the collaborator ports. When `service.place(...)` is called, the logic from section 5 actually executes.

Another benefit: each test gets a fresh SUT; tests do not accidentally carry mutable state from previous tests. If a service holds state, consider its lifecycle and reset fixtures cleanly instead of calling `Mockito.reset(...)` across mocks.

## 7. Success Test: Assert Outcomes and Verify Critical Effects

~~~java
@Test
void duHangThanhToanDuocThiLuuDonVaGuiXacNhan() {
    // Arrange: supply data from external ports.
    when(stock.inStock("SKU-7", 2)).thenReturn(true);
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_250L);
    when(payments.charge("ORD-17", 2_500L))
        .thenReturn(true);

    // Act: call the real CheckoutService implementation.
    PlacementResult actual = service.place(command());

    // Assert: real business outcome.
    assertEquals(
        new PlacementResult(
            "ORD-17", PlacementStatus.CONFIRMED, 2_500L
        ),
        actual
    );

    // Verify: two important effects, with the exact payload.
    verify(orders).save(new SavedOrder(
        "ORD-17", "C-5", "SKU-7", 2, 2_500L
    ));
    verify(notifications)
        .sendConfirmation("ORD-17", "C-5");
}
~~~

This test is far more valuable than mocking the SUT because it catches **multiple classes of production bugs**:

- If the service calculates `unitPrice + quantity` instead of multiplying, the assertion on `2_500L` fails.
- If the service forgets to trim/normalize the SKU, the stub for `"SKU-7"` will not match and the scenario fails.
- If the service omits `orders.save(...)`, the save verification fails.
- If the service sends confirmation with the wrong `orderId`/`customerId`, verification fails.
- If the service returns `CONFIRMED` before payment is accepted, the test can reveal the bug through the output or side effects.

**Do not verify every call** just because Mockito records them. The test controls stock, price, and payment through stubs and asserts the final output; it only verifies the business-meaningful effects of **saving** and **sending**. If calling `charge(orderId, total)` properly is an explicit contract on its own, you can add `verify(payments).charge("ORD-17", 2_500L)`, while avoiding turning the test into a line-by-line copy of the implementation.

### Difference from the Anti-Pattern

~~~mermaid
flowchart LR
    subgraph BAD["Meaningless for business logic"]
        BT["Test"] --> BM["CheckoutService mock"]
        BM --> BR["Returns test-defined expected"]
    end
    subgraph GOOD["Valuable unit test"]
        GT["Test"] --> GS["Real CheckoutService"]
        GS --> GP["Stock / Price / Payment mocks"]
        GS --> GW["OrderStore / Notification mocks"]
        GS --> GR["Outcome from real logic"]
    end
~~~

In the right branch, breaking the implementation changes the outcome and turns the test red. In the wrong branch, the mock dictates the outcome so real logic is skipped.

## 8. Failure Tests: Verify What **Must Not Happen**

Test quality does not reside only in the happy path. **Early-exit branches** protect rules that prohibit side effects when failure conditions occur.

### Invalid Input: Call No Ports at All

~~~java
@Test
void soLuongKhongHopLeThiKhongChamCongNgoai() {
    PlaceOrder invalid = new PlaceOrder(
        "ORD-17", "C-5", "SKU-7", 0
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    verifyNoInteractions(
        stock, prices, payments, orders, notifications
    );
}
~~~

This test runs real validation logic and needs not a single line of stubbing. If validation is removed and the service attempts to query stock, negative verification catches the disallowed interaction.

### Out of Stock: Do Not Look Up Price, Charge, Save, or Notify

~~~java
@Test
void hetHangThiKhongTinhGiaKhongThanhToanKhongLuu() {
    when(stock.inStock("SKU-7", 2)).thenReturn(false);

    PlacementResult actual = service.place(command());

    assertEquals(
        new PlacementResult(
            "ORD-17", PlacementStatus.OUT_OF_STOCK, 0L
        ),
        actual
    );

    verifyNoInteractions(
        prices, payments, orders, notifications
    );
}
~~~

On this branch, you **must not** write `verifyNoInteractions(stock)` because the SUT must check inventory. And **do not** stub price/payment in setup: the service must not call them, so those stubs add no value and can raise `UnnecessaryStubbingException` under strict stubbing.

### Payment Declined: Do Not Save or Notify

~~~java
@Test
void thanhToanTuChoiThiKhongLuuKhongGuiXacNhan() {
    when(stock.inStock("SKU-7", 2)).thenReturn(true);
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_250L);
    when(payments.charge("ORD-17", 2_500L))
        .thenReturn(false);

    PlacementResult actual = service.place(command());

    assertEquals(
        new PlacementResult(
            "ORD-17", PlacementStatus.PAYMENT_DECLINED, 0L
        ),
        actual
    );

    verifyNoInteractions(orders, notifications);
}
~~~

Note that `verifyNoInteractions(...)` here checks **calls on mocks**; it does not prove that a real database transaction rolled back or that a real email provider received no request via another path. To verify physical state, you need appropriate integration/contract tests.

## 9. `@InjectMocks` Is Not `@Mock` — But Understand the Mechanism

Mockito provides `@InjectMocks`, commonly used to attempt instantiating or injecting `@Mock`/`@Spy` fields into a target object.

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceInjectMocksTest {
    @Mock StockGateway stock;
    @Mock PriceCatalog prices;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock NotificationPort notifications;

    @InjectMocks CheckoutService service;

    // @Test: stub dependencies, call service.place(...),
    // assert output and verify business side effects.
}
~~~

When Mockito constructs `CheckoutService` with a matching constructor and injects the dependencies, `service` is the **real SUT**, not a mock of `CheckoutService`. `@InjectMocks` therefore **does not violate the rule against mocking the SUT**.

However, keep its limitations in mind:

- `@InjectMocks` is not a full dependency injection container like Spring. It uses Mockito's constructor/setter/field injection strategies depending on version.
- Mockito does not automatically report every missing injection configuration the way a Spring container fails. A dependency can be missed or the SUT might not be constructed as expected.
- When there are multiple instances of the same type or complex constructors, dependency selection must be verified carefully.
- Do not put both `@Mock` and `@InjectMocks` on the same SUT field just to "make sure it's mocked."
- For small classes with clear constructors, `new CheckoutService(stock, ...)` is usually **easier to read and diagnose**.

**Rule of thumb:** `@Mock CheckoutService service` means `service` is replaced with a test double. `@InjectMocks CheckoutService service` means Mockito **attempts to instantiate/inject** a real implementation; the test still must invoke and verify real logic.

## 10. When a Service May Be Mocked: Testing the **Controller**

An absolute rule like "never mock a service" is wrong. Shift the **subject** of the test: now we only want to verify how a controller translates business outcomes into HTTP status codes according to a specific policy.

Pure Java example simulating controller mapping:

~~~java
record HttpResult(int statusCode, String orderId) {}

final class OrderController {
    private final CheckoutService checkout;

    OrderController(CheckoutService checkout) {
        this.checkout = java.util.Objects.requireNonNull(checkout);
    }

    HttpResult postOrder(PlaceOrder command) {
        PlacementResult result = checkout.place(command);

        int status = switch (result.status()) {
            case CONFIRMED -> 201;
            case OUT_OF_STOCK -> 409;
            case PAYMENT_DECLINED -> 422;
        };

        return new HttpResult(status, result.orderId());
    }
}
~~~

`OrderController` is the SUT for the next test, so **the controller itself must be a real instance**. `CheckoutService` is merely a collaborator that may be mocked.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class OrderControllerTest {
    @Test
    void hetHangDuocAnhXaThanhHttp409() {
        CheckoutService checkout = mock(CheckoutService.class);
        OrderController controller = new OrderController(checkout);

        PlaceOrder command = new PlaceOrder(
            "ORD-17", "C-5", "SKU-7", 2
        );
        when(checkout.place(command)).thenReturn(
            new PlacementResult(
                "ORD-17", PlacementStatus.OUT_OF_STOCK, 0L
            )
        );

        HttpResult response = controller.postOrder(command);

        assertEquals(new HttpResult(409, "ORD-17"), response);
        verify(checkout).place(command);
    }
}
~~~

This test **is valuable** for `OrderController`'s mapping rules. Yet it **does not** verify that the real `CheckoutService` returns `OUT_OF_STOCK` when stock is short: that belongs to the business test suite in sections 7–8.

~~~mermaid
flowchart LR
    subgraph CT["Controller unit test"]
        TC["JUnit"] --> C["Real OrderController"]
        C --> MS["Mock CheckoutService"]
    end
    subgraph ST["Service unit test"]
        TS["JUnit"] --> S["Real CheckoutService"]
        S --> MP["Mock external ports"]
    end
~~~

**Conclusion by scope:** Whichever object has the implementation you need to prove is the SUT and should run for real. A class can **be the SUT in one test** while **being a mocked dependency in another test**.

## 11. Choosing the Right Boundary with Spring Test and Test Slices

With Spring Boot/JUnit, the "mock the SUT" error easily sneaks in when many annotations appear and it is unclear which bean is being tested.

Conceptual example:

~~~java
// If the goal is testing CheckoutService BUSINESS LOGIC:
// @SpringBootTest
// @Autowired CheckoutService service;       // Real SUT bean
// @MockitoBean StockGateway stock;         // Replaced dependency bean
// @MockitoBean PaymentGateway payments;    // Replaced dependency bean

// If the goal is controller HTTP MVC MAPPING:
// @WebMvcTest(OrderController.class)
// @MockitoBean CheckoutService checkout;  // Controller's dependency
// @Autowired MockMvc mvc;                  // Controller/MVC runs for real
~~~

This is a **conceptual outline**, not a standalone compilable Spring test: a real app needs controller annotations, test configuration, request mappings, security, and version-appropriate imports. `@MockitoBean` is the Spring Test API for modern bean-override versions (Spring Framework 6.2+); older Spring Boot projects use `@MockBean`. Do not copy annotations into a stack that does not support them.

Three reminders:

1. A local `@Mock` field in a test does not automatically replace a bean managed by Spring. With `@SpringBootTest`, configure the appropriate bean override if the SUT comes from `ApplicationContext`.
2. If you annotate **`CheckoutService` itself as `@MockitoBean`** and the test calls that bean, the service's real logic will not run. That test **has no value for business logic**.
3. With `@WebMvcTest`, replacing `CheckoutService` with a mock bean is reasonable when the controller is the SUT and the goal is routing, validation, serialization, or mapping. Do not use controller tests to claim the service algorithm was tested.

If you only need to test pure algorithms, a JUnit + Mockito test with constructor injection is faster and easier to understand than `@SpringBootTest` booting an entire context.

## 12. Why Spy or `CALLS_REAL_METHODS` Is Not the Default Fix

When noticing that the SUT was mocked, one reaction is switching to `spy(service)` to "let real code run when needed." Spies can help in certain legacy codebases, yet are usually **not the best choice** for testing business logic.

### A Spy Runs Real Methods When Unstubbed

~~~java
import static org.mockito.Mockito.spy;

// Assumes 5 mock dependencies exist as in the fixture.
CheckoutService real = new CheckoutService(
    stock, prices, payments, orders, notifications
);

CheckoutService spyService = spy(real);
~~~

Without stubbing `place(...)`, the spy can run real logic and record interactions. But if you write:

~~~java
// Anti-pattern: replaces the very method under test.
doReturn(new PlacementResult(
    "ORD-17", PlacementStatus.CONFIRMED, 2_500L
)).when(spyService).place(command);
~~~

then `place(...)` returns fake test data again and does not execute that method's business logic.

**Even more subtle:** `when(spyService.place(command)).thenReturn(...)` can **call the real method right in the stubbing phase**, touching dependencies, throwing exceptions, or causing side effects before the test enters Act. Using `doReturn(...)` avoids execution during stubbing, but **does not fix the conceptual flaw** if you are stubbing the very method you need to prove.

### `CALLS_REAL_METHODS` Does Not Construct a Full Production Object

~~~java
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

CheckoutService partial =
    mock(CheckoutService.class, CALLS_REAL_METHODS);
~~~

In this partial mock style, unstubbed calls attempt to invoke real methods, yet it is **not equivalent** to instantiating the SUT normally via constructor with injected dependencies. Internal fields may remain uninitialized along the production path, especially for objects requiring dependencies.

**Preference:** construct the real SUT with mocked/faked ports. Reserve spies/partial mocks for a specific legacy constraint when you understand exactly what is real versus fake, and the test **does not stub the behavior it needs to prove**.

## 13. Mock, Stub, Fake, Spy: Choose by Role

| Test Double | Essence | How to Use with the SUT | What to Avoid |
| --- | --- | --- | --- |
| **Stub** | Supplies predetermined responses to calls. | Price port returns `1_250`, stock returns `false`. | Only asserting directly on the stub's own return value. |
| **Mock** | Test double that can be stubbed and records interactions to verify. | Order store, email, payment ports needing call verification. | Mocking **the SUT itself** and calling the mock instead of logic. |
| **Fake** | Simple working implementation with behavior/state (e.g. in-memory repo). | Order store backed by `Map`/`List` to assert state. | Assuming a fake guarantees real SQL/transactions. |
| **Spy** | Wraps/copies a real object per library mechanism; unstubbed methods can run for real. | Occasionally for a controlled legacy partial mock. | Stubbing the SUT method under test, or triggering I/O while stubbing. |

A test does not need to "use all four kinds of doubles." Pick the simplest one that addresses the risk.

Example stateful fake:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<SavedOrder> saved = new ArrayList<>();

    @Override
    public void save(SavedOrder order) {
        saved.add(order);
    }

    List<SavedOrder> savedOrders() {
        return List.copyOf(saved);
    }
}
~~~

If the SUT uses the fake store, the test can assert `savedOrders()` contains the right data. This is **fake state verification**, distinct from Mockito `verify(orders).save(...)` which verifies **the invocation**. Both approaches keep the SUT real; choose based on what the contract demands.

If a fake is shared across tests, create a fresh fake per test or clear data to avoid order dependence. Do not mock `InMemoryOrderStore` if the goal is to test stateful logic inside the fake itself.

## 14. `ArgumentCaptor`: Capture Data Created by the Real SUT, Not Test-Stubbed Inputs

A captor helps when an argument the SUT sends to a collaborator lacks a convenient `equals` or has many computed fields.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After calling the real CheckoutService on the success path.
ArgumentCaptor<SavedOrder> captured =
    ArgumentCaptor.forClass(SavedOrder.class);

verify(orders).save(captured.capture());

SavedOrder saved = captured.getValue();
assertEquals("SKU-7", saved.sku());
assertEquals(2, saved.quantity());
assertEquals(2_500L, saved.totalCents());
~~~

This snippet is an **alternative** to `verify(orders).save(expectedSavedOrder)` in section 7, not something you must duplicate in the same test.

Key points:

- **The captor reads arguments constructed by the SUT and passed to a mock dependency.**
- If you mock **`CheckoutService` itself** and capture `PlaceOrder` that the test passed in, you only check what the test sent to the mock, not any data or side effect the service produced.
- Do not capture before the call occurs or before an async workflow completes.
- When a `record` value has clear `equals`, verifying with the expected object is usually shorter and cleaner.

## 15. Why `verify(sut).method()` Alone Proves Nothing About Business Logic

A test might look assertion-rich because it uses verifications:

~~~java
CheckoutService sut = mock(CheckoutService.class);

// No CheckoutService implementation runs:
sut.place(command);

verify(sut).place(command);
~~~

This verification only states **the test called the mock itself**. That is rarely a valuable production behavior.

Conversely, after calling the real SUT:

~~~java
PlacementResult result = service.place(command);

assertEquals(PlacementStatus.CONFIRMED, result.status());
verify(orders).save(expectedSavedOrder);
~~~

we have two distinct pieces of evidence:

1. The caller observes the business status `CONFIRMED`.
2. The SUT requested saving the exact order via the external port.

There are cases where only an output assertion is needed without verifying dependencies. For instance, a pure calculator should be tested on its **output value** rather than how many times helper methods were called. Other cases need negative verification, such as **not calling the payment gateway** on invalid input. Place verifications where they protect **the contract**, not just because Mockito offers the API.

### Logic Testing That Is "Real" Yet Too Narrow

If a test runs the real SUT and only asserts `result.status() == CONFIRMED`, it still executes **some real logic**. Yet it can miss the service forgetting to save, sending a wrong payload, or miscalculating totals if the output lacks necessary fields. Test quality also depends on **the strength of expected outcomes**, not merely whether the SUT is real.

## 16. Use Intentional Changes to See Whether Tests Catch Bugs

A helpful question when reviewing tests:

> If the SUT implementation breaks in a way users actually care about, which test will turn red?

Hypothetical mutations in `CheckoutService.place(...)`:

| Faulty Change in SUT | Which Proper Test Catches It? | Does the "Mock SUT" Test in Section 2 Catch It? |
| --- | --- | --- |
| Remove `orders.save(...)` | Success test with `verify(orders).save(...)`. | No. |
| Remove `notifications.sendConfirmation(...)` | Success test with `verify(notifications)...`. | No. |
| Change multiplication to addition | Test asserting `totalCents = 2_500L`. | No. |
| Charge even when out of stock | Out-of-stock branch test with `verifyNoInteractions(payments)`. | No. |
| Fail to reject quantity `0` | Invalid input test and negative verification. | No. |
| Return `CONFIRMED` when payment returns `false` | Payment-declined test. | No. |
| Wrong URI in real HTTP adapter | Adapter integration/contract test, **not just service tests**. | No. |

This mindset is close to **mutation testing**: introduce a deliberate bug to see whether tests fail. Do not put broken code into production; use it during review, a safe local experiment, or a mutation testing tool matching your project's workflow.

Still, "test turns red on a mutation" does not automatically prove every requirement is met. The goal remains protecting **public behavior and important side effects**, not locking tests to individual implementation statements. A mutation that only alters logging or the order of equivalent calculations does not necessarily have to break a test.

## 17. Symptoms and Remediation Workflow for Tests Mocking the SUT

Signs worth inspecting:

| Symptom in Test | Why Suspect | How to Fix |
| --- | --- | --- |
| `@Mock CheckoutService service` in `CheckoutServiceTest` | Class matching SUT is completely replaced. | Instantiate `new CheckoutService(mockDependencies)`. |
| `when(service.place(...)).thenReturn(expected)` then assert expected | Test defines the result itself; runs no logic. | Stub input ports, call real service, assert result. |
| `verify(service).place(...)` is the only assertion | Only confirms the test called the mock. | Assert business contract; verify side effects on dependencies. |
| `@Spy` then `doReturn(...).when(spy).place(...)` | Primary method is bypassed by stubbing. | Drop spy or stub only collaborators. |
| `@InjectMocks` fails due to missing mocks | Real SUT lacks dependencies or is mis-injected. | Use explicit constructor injection with all mocks. |
| `@SpringBootTest` + `@MockitoBean CheckoutService` in service logic test | Spring SUT bean replaced by a mock. | Keep SUT as real bean; override external ports. |
| Controller test mocks `CheckoutService` | Can be completely valid if controller is the SUT. | Check goals and assertions; **do not delete mocks mechanically**. |
| Test passes when SUT logic is intentionally deleted | Missing execution or weak assertions. | Re-evaluate SUT, Arrange/Act, and protected contract. |

Remediation workflow:

1. **State the goal in one sentence:** "When payment is declined, checkout must not save or notify."
2. **Select the SUT:** real `CheckoutService`.
3. **List dependencies:** stock, price, payment, store, notification.
4. **Create mock dependencies** and pass them into the real SUT's constructor.
5. **Stub only the input calls** the branch needs (stock/price/payment).
6. **Call a public API of the SUT** and obtain the real result/exception.
7. **Assert the output** and verify required or forbidden side effects.
8. **Try a deliberate bug** to verify the right test fails.
9. **Keep setup local**, without adding redundant verifications when refactoring preserves the contract.

If a class is so hard to construct that only mocking the entire SUT makes testing possible, that may be a sign to design **constructor injection, interface ports, or adapters**. Fix the design boundary rather than treating SUT mocking as the only option.

## 18. Exceptions and Boundaries to Understand Correctly

### Configuration / Wiring Tests

Some tests solely verify that beans are instantiated and wired properly, such as a `@SpringBootTest` injecting a real service with mocked dependencies. That goal differs from algorithm unit tests, yet still does not require mocking the very bean under verification. If you only want to test controller configuration, mocking a service dependency can be valid.

### Legacy Static Calls or Constructors

An older codebase may call a static SDK directly inside a service, making SUT creation with fake dependencies difficult. You can use scoped static mocks as a **transitional measure** if your tooling/JDK supports it. Long-term, wrapping the SDK in an injected interface/adapter is usually cleaner. Do not use `CALLS_REAL_METHODS` on the whole service and hope every field/callback initializes itself.

### Integration Tests Differ from Unit Tests

To check that an HTTP adapter constructs the right request, you must **run the real adapter** against a fake/loopback HTTP server or suitable test environment. To verify JPA mapping and transactions, you need a **real repository/database or contract-faithful test environment**. Mocking the adapter inside the adapter's own test is the same logical mistake at another layer.

### Asynchronous Code

If the SUT emits events inside a `CompletableFuture` or worker, negative verification immediately after `submit(...)` can **falsely pass** because the worker has not run yet. Wait on a future/completion signal representing **the entire relevant workflow**, or use a controllable executor/scheduler. Arbitrary `Thread.sleep(...)` does not prove completion state.

### Mockito Stub-Only and Strictness

`withSettings().stubOnly()` creates a mock that only supplies responses without recording invocations for verification; it fits data-only dependencies, not ports where side effects must be verified. `UnnecessaryStubbingException` can warn when shared setup declares stubs unused by the SUT; usually you should **remove or move the stub**, not enable `lenient()` everywhere. Neither issue is solved by mocking the SUT itself.

## 19. Practice Exercises: Catching a False-Green Test

### Exercise A — Reading a Bad Test

Consider:

~~~java
@Test
void tuChoiThanhToan() {
    CheckoutService service = mock(CheckoutService.class);
    PlaceOrder command =
        new PlaceOrder("ORD-17", "C-5", "SKU-7", 2);

    when(service.place(command)).thenReturn(
        new PlacementResult(
            "ORD-17", PlacementStatus.PAYMENT_DECLINED, 0L
        )
    );

    assertEquals(
        PlacementStatus.PAYMENT_DECLINED,
        service.place(command).status()
    );
}
~~~

Answer:

1. Does any real line of code in `CheckoutService.place(...)` execute?
2. If production code is changed to **always** save orders even when payment is declined, will this test catch it?
3. Which dependencies should be mocked to create the "payment declined" scenario?
4. Beyond checking status, what assertion is needed to protect "do not save/do not notify"?

**Suggested answer:** The SUT is mocked so its implementation does not run. Construct a real `CheckoutService` with stock, prices, payments, orders, and notifications mocked. Stub stock `true`, price `1_250L`, and payment `false`; assert status `PAYMENT_DECLINED`, then `verifyNoInteractions(orders, notifications)`.

### Exercise B — Rewrite Using Arrange–Act–Assert

Using the `PlaceOrder`, `PlacementResult`, and `CheckoutService` models from the lesson:

- **Arrange:** create five mocks, construct the real service. Stub stock/price/payment for the success branch.
- **Act:** call `service.place(new PlaceOrder(...))`.
- **Assert:** check status and total amount.
- **Verify:** saving the right `SavedOrder` and sending the right order/customer ID.
- **Negative branch:** when quantity is `0`, do not stub and use `verifyNoInteractions(...)`.

Try removing `orders.save(...)` in the SUT **in a dedicated practice environment**: the right test must detect the missing save. Restore the code after the experiment.

### Exercise C — Identify the SUT by Layer

For the same application:

| Question | SUT That Must Run Real | Allowed Mocks/Fakes |
| --- | --- | --- |
| Compute total price when in stock | `CheckoutService` | Stock, Price, Payment, Store, Notification. |
| Map `OUT_OF_STOCK` to HTTP 409 | Controller | `CheckoutService`. |
| Payment adapter sends right JSON | Payment HTTP adapter | Mock server / outer transport, **do not mock the adapter**. |
| Repository executes proper transaction | Repository, transaction manager, suitable test DB | Other external APIs if isolation needed; do not mock the repository under test. |
| Message payload sent to broker matches schema | Publisher serializer/adapter | Test broker or contract test at the right boundary. |

Explain why the same service class may be mocked in the controller row yet must not be mocked in the pricing row.

### Exercise D — Analyzing a Spy

A colleague uses:

~~~java
CheckoutService spyService = spy(realService);
doReturn(expected).when(spyService).place(command);

assertEquals(expected, spyService.place(command));
~~~

Explain **why this test does not prove `place` logic**, even though `realService` was constructed with a real constructor before spying. Name a narrow scenario where spying a specific collaborator might help, and why injecting mock interfaces is preferable.

### Exercise E — Reviewing Assertion Strength

A test uses the real service, stubs stock `true`, price `1_250`, payment `true`, yet only asserts `status == CONFIRMED`.

List at least three bugs that could still slip through: miscalculating totals, saving the wrong payload, forgetting to send confirmation, or charging the wrong amount. Choose the **minimal yet sufficient** assertions and verifications to protect key invariants without freezing every internal call.

## 20. Quality Checklist: Real SUT, Right-Place Mocks

- **Test question:** Can you state the business behavior or protocol being proven?
- **SUT identification:** Is the class containing that behavior actually instantiated using its real implementation?
- **No self-stubbed SUT:** Did you avoid `@Mock SUT` and `when(sut.publicMethod()).thenReturn(...)` in tests of its own algorithm?
- **Mock boundaries:** Are mocks applied only to I/O, uncontrolled state, or out-of-scope collaborators?
- **Constructor injection:** Does the test build the SUT with the prepared mocks/fakes?
- **`@InjectMocks`:** If used, do you understand it attempts to create/inject the real SUT, not mock it?
- **Controller/service scope:** Do you distinguish a service as SUT in service tests versus dependency in controller tests?
- **`@SpringBootTest`:** Is the SUT bean still real, or accidentally replaced by `@MockitoBean`?
- **Assertions:** Do you verify outputs/exceptions that callers actually observe?
- **Side effects:** Do you verify save/send/charge when contractual, and verify no interactions on failure branches?
- **No over-verification:** Do you avoid verifying every internal method, logger, metric, or non-contractual ordering?
- **Scenario-focused stubbing:** Do you avoid broad setups in `@BeforeEach` and bug-hiding matchers?
- **Captor:** Do you capture data **created by the real SUT** and sent to a collaborator, not inputs passed in by the test?
- **Spy:** Do you avoid stubbing the very method you need to prove, and avoid unintended real execution during setup?
- **Mutation check:** If an important behavior is broken, will at least one test turn red?
- **Async:** Do you wait for workflow completion before verifying results and interactions?
- **Integration/contract:** Do real HTTP, database, and broker parts have their own test layers where needed?
- **Maintainability:** Do tests reflect public contracts rather than incidental implementation details?

**References:** [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito `@InjectMocks` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/InjectMocks.html), [Mockito `@Spy` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Spy.html), [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), and [Spring TestContext Bean Override](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html). Check API details against your actual dependency versions when applying them to a project.

**Key takeaway:** The goal of a unit test is to **run the real logic of the system under test** under test-controlled conditions. Mock **dependencies** to control I/O outcomes and observe required effects; **do not mock the SUT itself** and assert values stubbed by the test. Mocking a service in a controller test can be completely valid because the controller is the SUT there. Define boundaries first, assert outcomes and verify meaningful side effects, check whether tests catch a real bug — that is the foundation for trustworthy, refactor-resilient Java tests.
