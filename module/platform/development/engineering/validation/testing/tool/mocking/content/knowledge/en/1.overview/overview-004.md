# Verifying Results, State, and Interactions: Three Different Perspectives

## 1. Why Distinguish These Three Perspectives?

In Java unit testing, **correct behavior** of an object does not always show up solely in a returned value. An operation may return a result to the caller, modify observable data, or instruct an external system to perform an action. Three common ways to observe behavior are:

- **Result/output verification:** what value does the function return, or what exception does it throw?
- **State verification:** is the observable data or state after the operation correct?
- **Interaction/behavior verification:** which collaborators did the object under test call, with what arguments, and how many times?

These are three **perspectives on a behavioral contract**, not three test styles that must all appear simultaneously. The goal is to choose checks that accurately express the business requirement while keeping tests from depending on internal implementation details.

In the practice module on **test doubles and Mockito**, choosing the right perspective helps decide when JUnit assertions alone suffice, when a stateful fake is preferable, and when Mockito's `verify` or `ArgumentCaptor` is needed.

| Perspective | Core question | Typical observation | Common tools |
| --- | --- | --- | --- |
| Result | What does the caller receive? | Return value, exception | `assertEquals`, `assertThrows` |
| State | What changed after the operation? | Object state, records in an in-memory store | `assertEquals`, fake, state queries |
| Interaction | What command was sent across a dependency boundary? | Invocation, arguments, call count | `verify`, `never`, `ArgumentCaptor` |

**An easy distinction:** During checkout, the "paid" confirmation returned to the UI is a *result*; the order having status `PAID` in the data store is *state*; the `charge(orderId, amount)` request sent to the payment gateway is an *interaction*. All three can matter, yet each check proves something different.

## 2. Running Scenario: CheckoutService

Suppose a Java application has an order checkout service. The simplified business rules are:

1. A discount policy calculates the discount amount.
2. If the discount is negative or exceeds the cart subtotal, the service must reject it before charging payment or saving the order.
3. If valid, the service asks the payment gateway to charge the remaining amount **once**.
4. The service saves the order with status `PAID` when the charge is accepted, or `DECLINED` when rejected; it then returns the corresponding receipt.

The example uses **Java 17+** (`record`) and **JUnit Jupiter 5 + Mockito**. Types are placed in one snippet for ease of reading; in a real project they can be separated into Java files within the same package.

~~~java
enum PaymentStatus { PAID, DECLINED }

record Cart(String customerId, long subtotalCents) {}

record Order(
    String id, String customerId, long amountCents, PaymentStatus status
) {}

record CheckoutReceipt(
    String orderId, long amountCents, PaymentStatus status
) {}

interface DiscountPolicy {
    long discountCents(Cart cart);
}

interface PaymentGateway {
    boolean charge(String orderId, long amountCents);
}

interface OrderRepository {
    void save(Order order);
}

final class CheckoutService {
    private final DiscountPolicy discounts;
    private final PaymentGateway payments;
    private final OrderRepository orders;

    CheckoutService(
        DiscountPolicy discounts,
        PaymentGateway payments,
        OrderRepository orders
    ) {
        this.discounts = discounts;
        this.payments = payments;
        this.orders = orders;
    }

    CheckoutReceipt checkout(String orderId, Cart cart) {
        long discount = discounts.discountCents(cart);
        if (discount < 0 || discount > cart.subtotalCents()) {
            throw new IllegalArgumentException("Invalid discount");
        }

        long amount = cart.subtotalCents() - discount;
        boolean charged = payments.charge(orderId, amount);
        PaymentStatus status = charged
            ? PaymentStatus.PAID
            : PaymentStatus.DECLINED;

        orders.save(new Order(
            orderId, cart.customerId(), amount, status
        ));
        return new CheckoutReceipt(orderId, amount, status);
    }
}
~~~

In the test examples below, the following imports can be used:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
~~~

**Example assumption:** `PaymentGateway.charge` returns `true` if accepted and `false` if declined. A real system also needs to handle timeouts, network errors, idempotency, and transactions; those cases require separate contracts and tests. Do not infer that this sample code already solves those issues.

## 3. First Perspective: Result Verification

Result verification fits when the output already captures the full success condition the caller cares about. Assertions should target **contract values or exceptions**, without needing to prove every intermediate calculation was invoked.

~~~java
class CheckoutResultTest {
    @Test
    void traVeBienNhanVoiSoTienSauGiamGia() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-1", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-1", 9_000L)).thenReturn(true);

        CheckoutService service =
            new CheckoutService(discounts, payments, orders);

        CheckoutReceipt receipt = service.checkout("O-1", cart);

        assertEquals(
            new CheckoutReceipt("O-1", 9_000L, PaymentStatus.PAID),
            receipt
        );
    }

    @Test
    void traVeDeclinedKhiCongThanhToanTuChoi() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-1", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-1", 9_000L)).thenReturn(false);

        CheckoutReceipt receipt =
            new CheckoutService(discounts, payments, orders)
                .checkout("O-1", cart);

        assertEquals(PaymentStatus.DECLINED, receipt.status());
        assertEquals(9_000L, receipt.amountCents());
    }
}
~~~

Here, `when(...).thenReturn(...)` uses mocks as **stubs**: we fix dependency responses to isolate the checkout algorithm. `assertEquals` is what determines whether the test passes or fails.

Why not add `verify(discounts).discountCents(cart)` to the pricing test? Because the contract under test is the final amount. If discounts are later computed via a different object while the receipt remains right, the result test remains valid. Verifying every internal call would tie the test to the current structure.

**Exceptions are also observable results.** For instance, an invalid discount must produce an `IllegalArgumentException`:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> service.checkout("O-1", cart)
);
~~~

For this snippet to match the test case, `discounts.discountCents(cart)` must be stubbed to return an invalid value such as `11_000L` on a `10_000L` cart. When the business rule requires **not charging payment** before raising the error, we need to add an interaction check (Section 5) because the exception alone does not prove a charge request wasn't sent.

## 4. Second Perspective: State Verification

State verification answers: **after the operation, what state is the observable data in?** It is useful when the business meaning lies in persisted changes, such as order status, balance, inventory quantity, or newly created records.

To inspect order state without running a real database, we use an in-memory **fake repository**:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> saved = new HashMap<>();

    @Override
    public void save(Order order) {
        saved.put(order.id(), order);
    }

    Order findSaved(String orderId) {
        return saved.get(orderId);
    }
}
~~~

~~~java
class CheckoutStateTest {
    @Test
    void luuDonDaThanhToanVoiSoTienChinhXac() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        InMemoryOrderRepository orders = new InMemoryOrderRepository();
        Cart cart = new Cart("C-2", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-2", 9_000L)).thenReturn(true);

        new CheckoutService(discounts, payments, orders)
            .checkout("O-2", cart);

        assertEquals(
            new Order("O-2", "C-2", 9_000L, PaymentStatus.PAID),
            orders.findSaved("O-2")
        );
    }
}
~~~

The test reads the **final state** of the fake repository. It does not need to know how many times the service called `save` or in what statement order, as long as the resulting state matches the test's expectation.

Be clear on the scope of proof: the fake shows `CheckoutService` passes the right data to a repository obeying the interface and produces the expected state in the fake. It **does not prove** JPA mapping, SQL transactions, or the real database work correctly. Those properties require integration tests with the actual persistence layer.

A state test can also use a real domain object exposing state-reading methods, such as checking `account.balance()` after `account.withdraw(amount)`. When the object under test has directly observable state and requires no I/O, Mockito is usually unnecessary.

## 5. Third Perspective: Interaction Verification

Interaction verification is appropriate when **the action sent to a dependency is itself a business requirement**. For example, the payment gateway must be called exactly once with the exact amount; no email must be sent on invalid input; or an event must be published when a transaction is confirmed.

~~~java
class CheckoutInteractionTest {
    @Test
    void yeuCauThuDungSoTienMotLan() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-3", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-3", 9_000L)).thenReturn(true);

        new CheckoutService(discounts, payments, orders)
            .checkout("O-3", cart);

        verify(payments, times(1)).charge("O-3", 9_000L);
    }

    @Test
    void khongThuTienHoacLuuDonKhiGiamGiaKhongHopLe() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-4", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(11_000L);
        CheckoutService service =
            new CheckoutService(discounts, payments, orders);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("O-4", cart)
        );
        verifyNoInteractions(payments, orders);
    }
}
~~~

In the first test, `times(1)` emphasizes the rule against sending two charge requests for a single checkout. `verify(payments).charge(...)` also checks for exactly once by default, so that concise form can be used when the count expectation is already clear.

In the second test, the main check consists of **two independent clauses**: (1) invalid input must be rejected with an exception; (2) dependencies with side effects must not be called. Using only `assertThrows` could miss a bug where payment is charged before throwing the exception.

Do not call `verifyNoInteractions` on all mocks in every test. For example, `discounts` must be called to detect the invalid discount. Checking for "no interactions" only makes sense for dependencies that the requirement explicitly forbids calling in that scenario.

### Inspecting Data Crossing a Boundary with ArgumentCaptor

When a called method takes a multi-field object, `ArgumentCaptor` helps observe **the value passed through the call** without forcing `Order` to match a complex matcher expression.

~~~java
@Test
void truyenDonDungThongTinSangRepository() {
    DiscountPolicy discounts = mock(DiscountPolicy.class);
    PaymentGateway payments = mock(PaymentGateway.class);
    OrderRepository orders = mock(OrderRepository.class);
    Cart cart = new Cart("C-5", 10_000L);

    when(discounts.discountCents(cart)).thenReturn(1_000L);
    when(payments.charge("O-5", 9_000L)).thenReturn(true);

    new CheckoutService(discounts, payments, orders)
        .checkout("O-5", cart);

    ArgumentCaptor<Order> orderCaptor =
        ArgumentCaptor.forClass(Order.class);
    verify(orders).save(orderCaptor.capture());

    Order sentToRepository = orderCaptor.getValue();
    assertEquals("O-5", sentToRepository.id());
    assertEquals(9_000L, sentToRepository.amountCents());
    assertEquals(PaymentStatus.PAID, sentToRepository.status());
}
~~~

**Important distinction:** `verify(orders).save(captor.capture())` is still **interaction verification with parameters**. It proves the `save` call received the expected `Order`; it **does not prove the data was actually persisted**. To verify post-save state, read from a fake or observable storage mechanism; to test a real database, add an integration test.

### Argument Matchers: Controlled Flexibility

Mockito allows matching parameters via `eq`, `anyLong`, `argThat`, etc. For instance, during **stubbing**, we might not care about the exact amount up front:

~~~java
when(payments.charge(eq("O-6"), anyLong()))
    .thenReturn(true);
~~~

After the operation, the **verification** step can still enforce the exact amount:

~~~java
verify(payments).charge(eq("O-6"), eq(9_000L));
~~~

Within a single stubbed or verified call, **once you use a matcher for one argument, all arguments must be provided via matchers**; do not combine `eq("O-6")` with a raw `9_000L` for the other argument. When arguments are explicit enough, the simplest form is `verify(payments).charge("O-6", 9_000L)`.

Do not overuse `any()`: if the amount is a core part of the contract, `verify(payments).charge(anyString(), anyLong())` yields a test that is too weak, because a wrong amount could still pass.

## 6. What Roles Do Mock, Stub, Fake, and Spy Play?

The names below describe **test double roles**; they are not the three assertion perspectives and do not replace deciding what needs verification.

| Test double | How it works | When to use |
| --- | --- | --- |
| **Stub** | Returns preset responses to steer execution paths | Isolating discount policies or payment responses when testing outputs |
| **Mock** | Records calls to verify interactions | Ensuring charge requests, notifications, or published events follow the contract |
| **Fake** | Has a simplified working implementation, usually storing data in memory | Observing state after using a substitute repository or store |
| **Spy** | Wraps a real object, able to track or override selected calls | Special cases requiring a mix of real behavior and call observation |

In Mockito, an object created with `mock(DiscountPolicy.class)` can act **in the role of a stub** when we only use `when(...).thenReturn(...)`. It acts **in the role of a mock for interaction verification** when we call `verify(...)`. The API name `mock` does not mean every test using it must verify calls.

`spy(realObject)` can execute real methods when unstubbed. Specifically, `when(spy.method()).thenReturn(...)` can invoke the real method right during stub setup; `doReturn(...).when(spy).method()` avoids this. Because a spy depends on the real object's behavior and structure, use it purposefully; do not make it the default way to test internal methods.

**Rule of thumb for choosing doubles:** need fixed responses → use a stub; need to read state → use a real object or fake; need to prove a command was sent across a boundary → use a mock and `verify`. You do not have to use the same type of double for every dependency in a test.

## 7. Strong Enough to Catch Bugs, Lean Enough to Survive Refactoring

A brittle interaction test often tries to prove **the entire implementation**, rather than behavior a user or integrating system can rely on.

For example, suppose a checkout test checks the receipt, plus `verify(discounts).discountCents(cart)`, `verify(orders).save(...)`, verifies the order of every call with `InOrder`, and then calls `verifyNoMoreInteractions`. If the discount formula is later moved to a pure object or a valid save step is added, the test could fail even though the business contract did not change.

Compare:

| Valuable constraint | Constraint that often makes tests brittle |
| --- | --- |
| Receipt total is correct | Requiring a specific pricing helper to be called |
| Order has status `PAID` after successful payment | Requiring every setter to be called in a fixed order |
| Payment gateway is called **exactly once** with the right amount | Checking calls that only serve internal calculation |
| Invalid input does not trigger charging or saving | Blanket-forbidding any additional calls on all mocks |
| Order is checked when truly part of the contract (e.g., validate before charging) | Using `InOrder` on every step even when reordering causes no harm |

**Verify strength according to risk:** for pure calculations, prefer results; for data mutations, prefer observable state; for actions not easily observed directly (such as calling a payment gateway or publishing an event), prefer verifying critical interactions. When a behavior has both outputs and high-risk side effects, you can combine multiple perspectives in one test or split them into clearly named tests.

One should not claim that state tests are *always* better than interaction tests, or that Mockito *always* makes tests fragile. What decides this is **whether you are verifying a contract or an implementation detail**.

## 8. How to Choose a Perspective Before Writing a Test

When given a requirement, write a behavioral statement in business terms, then ask three questions:

1. **Does the output sufficiently prove the behavior?** If so, start with `assertEquals`, `assertTrue`, or `assertThrows`. Do not add `verify` just to inflate assertion count.
2. **Must post-operation state persist?** Read state through public APIs, real domain objects, or a suitable fake. Do not confuse data sent into a mock with state actually persisted.
3. **Is any side effect or interaction part of the contract?** Verify essential calls, parameters, and important invocation counts with Mockito. Check call order or non-invocation only when required.

Applying this to checkout:

| Requirement | Preferred perspective | Representative check |
| --- | --- | --- |
| 1,000 off 10,000 must return a 9,000 receipt | Result | `assertEquals(9_000L, receipt.amountCents())` |
| Successful payment must record order as `PAID` | State | Read `Order` from fake and compare status |
| One checkout sends only one charge request | Interaction | `verify(payments, times(1)).charge(...)` |
| Invalid discount must raise error and not charge | Result + interaction | `assertThrows(...)` and `verifyNoInteractions(payments)` |
| `save` argument must carry exact order ID and amount | Interaction with data | `ArgumentCaptor<Order>` and assertions on captured value |

## 9. Common Mistakes and Self-Review Checklist

- **Stubbing without asserting or verifying:** Running a test to completion does not mean it proved anything. `when(...)` sets up context; it is not an assertion.
- **Verifying every call "just to be safe":** Causes tests to fail during valid refactors. Verify only interactions belonging to the observable contract.
- **Using `any()` for critical business data:** A charge request with the wrong amount still passes. Compare exact values or use a captor.
- **Calling capture a saved-state test:** A captor inspects the argument sent to `save`, not a persisted record.
- **Using fakes to replace database integration tests:** Fakes test wiring logic at the unit level; they do not verify JPA config or transactions.
- **Spying on the object under test:** Easily couples tests to internal methods. Prefer testing the real object via its public API.
- **Relying on Mockito default values:** Mocks return `false`, `0`, `null`, or other defaults depending on return type; stub explicitly whenever that response affects test semantics.

A useful review question is: **If I change the algorithm or split classes while keeping business outcomes unchanged, should this test still pass?** If it should, yet currently fails, check whether an assertion is binding to an implementation detail.

## 10. Practice Exercises

**Exercise A — output:** With a 10,000-cent cart, a 2,500-cent discount, and declined payment, write a test asserting the receipt has `amountCents = 7_500` and `status = DECLINED`. Only response stubbing and receipt assertions are needed.

**Exercise B — state:** Use `InMemoryOrderRepository` to verify the saved order has the matching customer ID, amount, and status. Explain why this test does not verify the real database system yet.

**Exercise C — interaction:** For a discount exceeding the subtotal, write a test combining `assertThrows` and `verifyNoInteractions(payments, orders)`. Then update the test if the contract changes to allow audit logging: which verifications must be kept?

**Exercise D — ArgumentCaptor:** Replace `assertEquals` on the order in the fake with `ArgumentCaptor<Order>` on `orders.save(...)`. Point out which assertions remain the same and what is no longer proven.

**Self-evaluation hints:** A verifies return values; B verifies post-operation state of the fake; C verifies the exception and the absence of forbidden side effects; D proves the data passed into the save call, not the actual persisted state.

---

**Remember:** Do not start a test by asking "which Mockito matcher should I use?". Start with "**how will correct behavior manifest?**". Choose to observe result, state, or interaction accordingly; only then pick JUnit assertions, stubs/fakes, `verify`, or `ArgumentCaptor` as tools to prove that behavior.
