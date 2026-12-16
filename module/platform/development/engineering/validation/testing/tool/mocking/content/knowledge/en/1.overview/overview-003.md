# Direct Dependencies, Indirect Dependencies, and Isolation Boundaries

When writing Java unit tests with Mockito, the key question is not "how many objects can we mock?", but **which unit's behavior are we testing and which effects do we need to isolate it from?** Answering accurately requires distinguishing direct dependencies from indirect dependencies and choosing an *isolation boundary* for each type of test.

## 1. Distinguishing the Two Dependency Types from the Perspective of the Unit Under Test

Suppose `CheckoutService` handles payment and saves orders:

```mermaid
flowchart LR
    S["CheckoutService<br/>(SUT)"] --> P["PaymentGateway<br/>(direct dependency)"]
    S --> R["OrderRepository<br/>(direct dependency)"]
    P -. real implementation .-> A["StripePaymentGateway"]
    A --> H["HTTP client / external API<br/>(indirect dependency)"]
    R -. real implementation .-> J["JdbcOrderRepository"]
    J --> D["DataSource / database<br/>(indirect dependency)"]
```

**SUT** (*system under test*) is the unit whose behavior the test wants to confirm—here, `CheckoutService`.

- **Direct dependency:** `CheckoutService` interacts directly with `PaymentGateway` and `OrderRepository` via constructor or method parameters. In this example, those are the two interfaces used by the service.
- **Indirect/transitive dependency:** the HTTP client, payment API, `DataSource`, and database sit behind the real implementations of those two interfaces. `CheckoutService` does not call those objects directly, yet it can still be affected if run with the real implementations.
- **Hidden dependency:** static calls, instantiating dependencies with `new` inside a method, reading the system clock, environment variables, or global singletons can obscure both direct dependencies and the dependency chain behind them. They make substitution at the test boundary harder.

"Direct" or "indirect" is always **relative to the SUT**. If you switch to testing `JdbcOrderRepository`, `DataSource` becomes a direct dependency of the new SUT. An object can also be a direct dependency even if instantiated with `new` inside the SUT; how it is created does not change the dependency relationship.

## 2. The Isolation Boundary Is a Per-Test Decision

A unit test for `CheckoutService` needs to observe business decisions: an invalid cart is rejected, a successful payment saves the order, and a failed payment does not save it. If real adapters are used, the test may hit an external API or touch a database. Results are then governed by network, data, configuration, and permissions rather than just `CheckoutService` logic.

For this goal, a sensible boundary is:

```text
                  INSIDE THE UNIT TEST
  Cart (real data) → CheckoutService (SUT) → Receipt (real result)
                            │
                 ┌──────────┴─────────┐
                 ▼                    ▼
       PaymentGateway (double)  OrderRepository (double)
  ───────────────── ISOLATION BOUNDARY ─────────────────
       HTTP client / external API       JDBC / database
               (not executed in this unit test)
```

Replacing collaborators **at the direct seam** with *test doubles* stops the entire chain of indirect effects behind them. You do not need separate mocks for the HTTP client and `DataSource` when the real adapters themselves are not instantiated in this test.

That does not mean every direct dependency must be mocked:

| Dependency | Usually sensible approach | Reason |
| --- | --- | --- |
| Pure calculator (`TaxCalculator`, no I/O) | Use the real object | Fast, deterministic; tests behavior through real flow. |
| Payment API gateway | Stub/mock the interface | Controls responses and avoids external network calls. |
| Repository in a service unit test | Mock or in-memory fake | Avoids database; observes save calls or saved state. |
| Time clock | `Clock.fixed(...)` | Uses a real object with fixed time, no mock needed. |
| `DataSource` in a test of `JdbcOrderRepository` itself | Test database or suitable test configuration | Testing persistence integration; must observe real SQL and data mapping. |

A "unit" does not have to consist of a single class: multiple pure domain classes can remain inside the boundary if they collaborate to form the behavior under test. The boundary is chosen according to the test's **goal, stability, and what needs to be proven**.

## 3. Java Example: Creating Clear Seams for Isolation

The example below uses Java 17+ (`record`), JUnit 5, and Mockito. `CheckoutService` receives two dependencies via its constructor, so tests can supply substitutes without launching HTTP or JDBC.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    public CheckoutService(PaymentGateway paymentGateway,
                           OrderRepository orderRepository) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orderRepository = Objects.requireNonNull(orderRepository);
    }

    public Receipt checkout(Cart cart) {
        Objects.requireNonNull(cart);
        if (cart.items().isEmpty()) {
            throw new IllegalArgumentException("Giỏ hàng rỗng");
        }

        PaymentResult payment = paymentGateway.charge(cart.id(), cart.total());
        if (!payment.success()) {
            return new Receipt(cart.id(), ReceiptStatus.DECLINED);
        }

        orderRepository.save(
            new Order(cart.id(), cart.total(), payment.transactionId())
        );
        return new Receipt(cart.id(), ReceiptStatus.APPROVED);
    }
}

interface PaymentGateway {
    PaymentResult charge(String cartId, BigDecimal amount);
}

interface OrderRepository {
    void save(Order order);
}

record Cart(String id, BigDecimal total, List<String> items) {}
record PaymentResult(boolean success, String transactionId) {}
record Order(String cartId, BigDecimal total, String transactionId) {}
enum ReceiptStatus { APPROVED, DECLINED }
record Receipt(String cartId, ReceiptStatus status) {}
```

This is a minimal example to illustrate boundaries; real-world applications also need to handle amount validation, duplicate transactions, network failures, and data consistency policies.

### Unit Testing with Mockito: Stub Inputs, Verify Outcomes and Essential Interactions

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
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
    @Mock PaymentGateway paymentGateway;
    @Mock OrderRepository orderRepository;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(paymentGateway, orderRepository);
    }

    @Test
    void thanhToanThanhCongThiLuuDonHang() {
        Cart cart = new Cart("cart-17", new BigDecimal("125000"), List.of("sach"));
        when(paymentGateway.charge(eq("cart-17"), eq(cart.total())))
            .thenReturn(new PaymentResult(true, "tx-9"));

        Receipt receipt = service.checkout(cart);

        assertEquals(ReceiptStatus.APPROVED, receipt.status());
        ArgumentCaptor<Order> savedOrder = ArgumentCaptor.forClass(Order.class);
        verify(orderRepository).save(savedOrder.capture());
        assertEquals(new Order("cart-17", cart.total(), "tx-9"),
                     savedOrder.getValue());
    }

    @Test
    void thanhToanBiTuChoiThiKhongLuuDon() {
        Cart cart = new Cart("cart-18", new BigDecimal("25000"), List.of("but"));
        when(paymentGateway.charge(anyString(), any(BigDecimal.class)))
            .thenReturn(new PaymentResult(false, null));

        Receipt receipt = service.checkout(cart);

        assertEquals(ReceiptStatus.DECLINED, receipt.status());
        verify(orderRepository, never()).save(any(Order.class));
    }

    @Test
    void gioHangRongBiChanTruocMoiTacDongNgoai() {
        Cart cart = new Cart("cart-empty", BigDecimal.ZERO, List.of());

        assertThrows(IllegalArgumentException.class, () -> service.checkout(cart));
        verifyNoInteractions(paymentGateway, orderRepository);
    }
}
```

In this test:

1. `@Mock` creates test doubles for the **two direct dependencies**. Because `CheckoutService` receives them via constructor, no real HTTP or JDBC adapters participate.
2. `when(...).thenReturn(...)` configures **stubbing** for the payment gateway result. `eq(...)` matches exact values; `anyString()` and `any(BigDecimal.class)` match type-compatible data. When mixing matchers with arguments in the same Mockito call, use matchers for all arguments in that call.
3. `assertEquals(...)` checks **public output**. `verify(orderRepository).save(...)` checks a business-meaningful interaction: a successful payment must trigger a save command. By default, `verify(mock).method(...)` expects exactly one matching call.
4. `ArgumentCaptor<Order>` inspects **the data crossing the boundary** received by the repository, instead of making the test depend on how `CheckoutService` builds intermediate variables.
5. `never()` protects the rule "declined payment must not save an order"; `verifyNoInteractions(...)` protects the rule "an empty cart must be blocked before any external side effects". Only verify the absence of calls when it is part of the business requirement.

Note: a Mockito `@Mock` itself can be used to *stub* responses (`when`) and/or act as a *mock* in the interaction-verification sense (`verify`). The annotation name does not dictate the double's testing role by itself.

## 4. When to Replace a Mock with a Fake, Stub, or Spy?

*Test double* is the general term for substitute objects in tests. Choosing the right type of double directly impacts test durability.

| Type | Primary role | Example at `CheckoutService`'s boundary |
| --- | --- | --- |
| **Stub** | Provides predetermined answers without needing to verify how it was called. | `PaymentGateway` returns `PaymentResult(true, "tx-9")`. |
| **Mock** | Records and verifies meaningful interactions. | Verifies `OrderRepository.save(...)` receives the right order to persist. |
| **Fake** | Implements a simplified version with useful behavior/state. | In-memory repository storing `Order` objects in a `List`. |
| **Spy** | Wraps a real object to observe or override part of its behavior. | Tracking a real adapter's method in special cases; be cautious with real I/O and state. |

Example of choosing a **fake** to verify saved state without forcing the test to call `verify`:

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderRepository implements OrderRepository {
    final List<Order> savedOrders = new ArrayList<>();

    @Override
    public void save(Order order) {
        savedOrders.add(order);
    }
}
```

You can pass `new InMemoryOrderRepository()` to the service, then inspect `savedOrders` after `checkout`. A fake fits well when multiple tests need consistent state across several calls; in return, the fake must be maintained to uphold the part of the contract that tests rely on. With a Mockito spy, `when(spy.method())` may execute the real method during configuration; if you need to stub a spy, `doReturn(...).when(spy).method()` is generally preferred, while avoiding spying on adapters that have unwanted side effects.

## 5. Same System, Different Tests Set Different Boundaries

| What does the test need to prove? | Appropriate SUT and boundary | Where else is verification needed? |
| --- | --- | --- |
| When payment is declined, `CheckoutService` does not save the order. | Real `CheckoutService`; replace `PaymentGateway` and `OrderRepository` with doubles. | No HTTP or SQL calls needed in this test. |
| `StripePaymentGateway` translates requests properly and handles HTTP codes and network errors. | Real adapter; use an HTTP test server or stub at the HTTP boundary. | Contract/integration test with the API provider when needed. |
| `JdbcOrderRepository` maps `Order` accurately and executes SQL. | Real repository; use a test database. | Integration test with the matching engine/schema. |
| The checkout flow works when all components are wired together. | Multiple real components in an integration or end-to-end test. | Controlled service environment and test data. |

A passing unit test does not prove the system integrates properly with a database or external service. Conversely, having only integration tests can make business logic bugs hard to pinpoint because too many components participate at once. Different testing levels supply complementary evidence.

## 6. Common Mistakes When Drawing Boundaries

**Deep mocking along call chains.** For example, `when(order.getCustomer().getProfile().getTier())...` forces the test to know the collaborator's deep internal structure. If you only need one piece of data to compute a discount, supply a real value object or create a direct port returning the needed information. Mockito supports *deep stubs*, but overusing them couples tests tightly to call structures.

**Mocking pure classes and verifying every getter.** Deterministic calculations with no side effects should normally run for real. Calling `verify` on every getter/setter only tests internal mechanics and breaks easily during refactoring even when public behavior remains correct.

**Instantiating real adapters inside the SUT.** If `CheckoutService` does `new StripePaymentGateway(...)` or opens a database connection itself, tests struggle to swap out the dependency at the seam. Prefer constructor injection or an explicit dependency provider; that way tests can keep the SUT intact and substitute adapters at the outer edge.

**Failing to block indirect effects.** Mocking the repository while keeping a real payment gateway can still trigger external API calls. Trace every path from the SUT to external effects (network, database, filesystem, clock, queues, threads) and consciously decide which paths are allowed to run in the test.

**Over-verification.** `verifyNoMoreInteractions(...)`, exact call counts on internal functions, and strict ordering of all calls are appropriate only when those exact details are the contract to guarantee. If changing the implementation produces the same outputs and business effects, the test should continue to pass.

**Using mocks as proof for real SQL/HTTP.** A mock returning configured data proves how the service *reacts to data*; it does not prove the adapter can actually retrieve that data from outside. Adapters must be tested at their own boundary.

## 7. Applying This Yourself When Designing Tests

Before adding `@Mock`, answer in order:

1. **What is the SUT?** State the specific behavior to test in one sentence, e.g., "If payment is declined, do not save the order."
2. **Where do the calls go?** Map out direct dependencies and indirect paths leading to I/O, time, configuration, or shared state.
3. **Which components stay real?** Prefer keeping data objects, domain rules, and pure computations real when they help verify the target behavior.
4. **Where do doubles go?** Usually at direct ports wrapping external effects; use stubs for responses, mocks/captors for contract interactions, and fakes when observing state.
5. **What do we assert?** Prefer public outputs and key effects. Only verify calls, counts, or order when the requirement genuinely depends on them.
6. **Where are the remaining evidence gaps?** Reserve integration/contract tests for the adapters, databases, or APIs isolated by unit tests.

**Short exercise:** `ReportService` calls `ReportRepository` directly; `JdbcReportRepository` uses `DataSource`, and `ReportService` uses `Clock` to timestamp generated reports. In a unit test for the rule "do not generate a report when the list is empty", what are the direct dependencies, what is indirect, and what needs mocking? **Suggested answer:** `ReportRepository` and `Clock` are direct; `DataSource`/database are indirect. You can replace the repository with a mock (to verify nothing is saved when input is empty) and use `Clock.fixed(...)` for time; there is no need to mock `DataSource` because the JDBC adapter does not participate in that unit test.

Once you establish the right boundaries, Mockito becomes a purposeful tool: **stub to control scenarios, verify or use `ArgumentCaptor` to prove business effects**, while leaving implementation details free to evolve in future refactors.
