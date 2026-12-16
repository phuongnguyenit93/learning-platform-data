# What Mocking Is and Which Testing Problems It Solves

In unit testing, the goal is usually to verify **the behavior of a unit of source code** (such as a service) when given specific inputs. However, a service rarely operates in isolation: it may call a database, a REST API, a payment gateway, an email delivery system, or read the current time. If every test had to start up and rely on those systems, testing a small business rule would become slow, hard to reproduce, and difficult to diagnose when a failure occurs.

**Mocking** is the technique of using a substitute object whose behavior is controlled by the test to isolate the unit under test from certain dependencies. In Java, **Mockito** is a popular library for creating those objects, specifying return values or exceptions, and verifying important calls.

> Key idea: **run the real business code, and control dependencies at its boundaries**. Mocking makes unit tests focused and deterministic; it does not replace integration tests.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why dependencies on I/O, external state, and unpredictable behavior make unit tests hard to write and unreliable.
- Distinguish the broad concept of *test double* from **dummy, stub, fake, mock, and spy**; understand how Mockito uses the term `mock`.
- Use Mockito at a basic level to **stub** return values, verify outcomes, and **verify** meaningful interactions.
- Recognize when to use a mock, when to use a real implementation or another type of test, and why overly detailed verification makes tests brittle during refactoring.

## 2. The Root Problem: Code Under Test Depends on the Outside World

Suppose `CheckoutService` processes order checkout. Before calling the payment gateway, the service must check with inventory whether there is enough stock.

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutService (real code)"]
    S --> I["InventoryGateway"]
    S --> P["PaymentGateway"]
    I -. "In unit test" .-> IM["Inventory mock"]
    P -. "In unit test" .-> PM["Payment mock"]
```

In a real runtime environment, the two gateways connect to separate systems. In a unit test, we pass substitute objects into the constructor of `CheckoutService`. The object under test remains the **real implementation**; only the gateways are replaced.

| Obstacle when using real dependencies in unit tests | How a substitute object helps |
| --- | --- |
| Slow APIs, databases requiring startup, services with per-call costs | Returns in-memory data, keeping tests fast |
| Random network errors, changing data, advancing system clock | Fixes results or failure scenarios so tests are repeatable |
| Hard to create "out of stock", "payment declined", or "timeout" situations | Proactively simulates rare branches |
| When a test fails, unclear whether the bug is in the service or the external system | Narrows the investigation scope to the service's behavior |
| Real calls may send emails, write data, or charge money | Produces no side effects on real systems |

Mocking **does not prove** that database configuration, SQL, HTTP requests, serialization, or the contract between two systems work properly. Those parts require appropriate integration tests or contract tests.

## 3. How Do "Mock" and Other Types of Test Doubles Differ?

**Test double** is the umbrella term for any object used in place of a real collaborator in a test. The names below describe their intended usage; they do not necessarily correspond to separate classes.

| Type | Characteristic | Example |
| --- | --- | --- |
| **Dummy** | Only fills in a required parameter; the test does not use its behavior | Passing a logger that is never called |
| **Stub** | Provides pre-programmed outputs to drive a processing branch | `hasStock("BOOK", 2)` returns `true` |
| **Fake** | Has a simplified working implementation, usually storing state in memory | `InMemoryUserRepository` backed by a `Map` |
| **Mock** (narrow sense) | Used to verify expected interactions with a collaborator | Confirming `charge("O-1", 300_000L)` was called |
| **Spy** | Wraps a real object, usually calling the real implementation except where overridden | Spying on a data-processing object to track calls |

In Mockito, `mock(PaymentGateway.class)` creates an object called a *mock*. That same object can be used **as a stub** via `when(...).thenReturn(...)` and **as a mock in the interaction-verification sense** via `verify(...)`. Therefore, "creating a mock" and "verifying" are two separate things.

Do not confuse *mocking* with a *mock test*. A test that uses mocks must still make assertions about the behavior under test. Simply creating mocks and calling a method does not make a valuable test.

## 4. Practical Example with Java, JUnit 5, and Mockito

### 4.1. The Unit Under Test

The example below uses Java 17+ syntax (`record`) to reduce boilerplate code. Two interfaces form the boundary with the inventory and payment systems. `CheckoutService` receives them via **constructor injection**, allowing the real runtime environment and tests to supply different implementations.

```java
interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long amountVnd);
}

record Receipt(String transactionId, long totalVnd) {}

final class CheckoutService {
    private final InventoryGateway inventory;
    private final PaymentGateway payment;

    CheckoutService(InventoryGateway inventory, PaymentGateway payment) {
        this.inventory = inventory;
        this.payment = payment;
    }

    Receipt checkout(String orderId, String sku, int quantity, long unitPriceVnd) {
        if (quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Số lượng và đơn giá phải dương");
        }

        long totalVnd = Math.multiplyExact(unitPriceVnd, quantity);
        if (!inventory.hasStock(sku, quantity)) {
            throw new IllegalStateException("Không đủ hàng");
        }

        String transactionId = payment.charge(orderId, totalVnd);
        return new Receipt(transactionId, totalVnd);
    }
}
```

The business goal is: if inventory has enough stock, calculate the exact total amount and request payment; if out of stock, raise an error **before** requesting payment. The unit test does not need to know how the gateways communicate with real APIs.

### 4.2. Writing the Tests

Assume the project already has JUnit Jupiter (JUnit 5), `mockito-core`, and `mockito-junit-jupiter` configured in its test dependencies. With the Mockito Extension, `@Mock` creates substitute objects and `@InjectMocks` instantiates the service, passing the mocks via its constructor.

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
class CheckoutServiceTest {
    @Mock
    InventoryGateway inventory;

    @Mock
    PaymentGateway payment;

    @InjectMocks
    CheckoutService service;

    @Test
    void thanhToanKhiConHang() {
        // Arrange: configure responses from the two dependencies
        when(inventory.hasStock("BOOK-1", 2)).thenReturn(true);
        when(payment.charge("O-1", 300_000L)).thenReturn("TX-9");

        // Act: run the real business code
        Receipt actual = service.checkout("O-1", "BOOK-1", 2, 150_000L);

        // Assert: check output and meaningful interactions
        assertEquals(new Receipt("TX-9", 300_000L), actual);
        verify(payment).charge("O-1", 300_000L);
    }

    @Test
    void hetHangKhongDuocThuTien() {
        when(inventory.hasStock("BOOK-1", 1)).thenReturn(false);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout("O-2", "BOOK-1", 1, 150_000L)
        );

        verifyNoInteractions(payment);
    }

    @Test
    void soLuongKhongHopLeKhongGoiGateway() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("O-3", "BOOK-1", 0, 150_000L)
        );

        verifyNoInteractions(inventory, payment);
    }
}
```

Key parts to note:

1. **Arrange** with `when(...).thenReturn(...)`: specifies the responses expected from dependencies. The test does not use real inventory or payment gateways.
2. **Act**: calls `service.checkout(...)`, which is the actual code under test.
3. **Assert** with `assertEquals` and `assertThrows`: checks observable results or exceptions.
4. **Verify** with `verify(payment)` and `verifyNoInteractions(payment)`: asserts that payment is charged when stock is available and **not called** when out of stock.

The last two checks are intentional: calling or not calling the payment system is part of checkout's behavioral contract. Conversely, if a test strictly verifies the order and invocation count of every internal method unrelated to the contract, it will easily break when the service is refactored.

## 5. Common Mockito Operations

| Tool | Meaning | When to use |
| --- | --- | --- |
| `mock(Foo.class)` or `@Mock` | Creates a substitute object for a dependency | The service has collaborators that need isolation |
| `when(foo.find("id")).thenReturn(value)` | **Stubbing**: defines the response for a call | Driving the service into a target branch |
| `when(foo.call()).thenThrow(exception)` | Simulates an error from a dependency | Testing error handling or fallback logic |
| `eq("O-1")`, `anyLong()` | **Argument matchers**: matches arguments by condition | Some parameters do not matter for the test |
| `verify(foo).save(value)` | **Verification**: asserts a call occurred | Side effects or communication are part of the requirement |
| `verify(foo, never()).delete(...)` | Asserts a call did not occur | Preventing dangerous operations on error branches |
| `ArgumentCaptor<T>` | Captures the actual argument passed to a mock | Inspecting the contents of an object sent to a gateway |
| `spy(realObject)` | Keeps most real behavior while allowing observation or partial stubbing | Special cases where replacing the entire collaborator is not feasible |

For example, if you only care about order ID `O-1` while the amount can vary by test data, Mockito allows matchers:

```java
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

when(payment.charge(eq("O-1"), anyLong())).thenReturn("TX-9");
```

**Important rule:** if you use a matcher for one parameter in a Mockito call, all remaining parameters in that same call must also use matchers (for example, `eq("O-1")` combined with `anyLong()`). Do not use `any()` indiscriminately: it can cause the test to accept wrong data without noticing.

When an argument is a multi-field object, `ArgumentCaptor` helps inspect the final value passed to a dependency. Only capture when **the contents of the call** are what needs verification; if you can assert the business output directly, that approach is usually clearer.

A standard mock does not execute the real logic of mocked methods. For unstubbed calls, Mockito typically returns default values (such as `false`, `0`, `null`, or an empty value depending on type and configuration). Therefore, tests should explicitly configure important data; avoid letting a "default false" accidentally decide a branch.

## 6. Choosing the Right Mocking Boundary

Mocks are most effective at **the boundary between the logic under test and external side effects**:

- **Consider mocking:** HTTP clients, payment/email gateways, repositories in service unit tests, message queues, third-party services; time or randomness sources when passing deterministic values directly is not simpler.
- **Prefer real objects:** value objects, simple entities, pure calculations, data transformation functions, and internal classes that are stable and cheap to instantiate.
- **Consider fakes:** in-memory repositories if multiple tests need to read/write real state and stubbing individual calls becomes messy.
- **Use integration tests:** when you need to prove that SQL, transactions, ORM mapping, Spring configuration, HTTP serialization, message brokers, or real component integrations work together.

For example, to test a pure `calculateDiscount(price, rate)` function, simply call the function and assert the result. Mocking the calculation weakens the test because it bypasses the very logic being tested. Similarly, if you want to confirm that `UserRepository` actually persists and reads data from PostgreSQL, use an integration test against a test database.

For time sources, in many cases injecting a fixed `java.time.Clock` is clearer than mocking a chain of clock calls. The principle is to choose **the simplest way to control test conditions**.

## 7. When Do Tests Using Mocks Become Brittle?

A good test protects the stable behavior of a system. A brittle test fails when implementation structure changes even though external behavior stays the same.

| Common mistake | Consequence | How to improve |
| --- | --- | --- |
| Verifying every call, including getters and internal helpers | Changing execution order or extracting a method breaks the test | Verify only interactions that represent a business obligation |
| Stubbing excessive unused data | Long, hard-to-read tests; may trigger strict stubbing warnings | Stub minimally per scenario |
| Mocking the object under test itself | The logic under test never executes | Instantiate the real service and replace its dependencies |
| Overusing `any()` on all parameters | Fails to catch wrong order ID or wrong amount being passed | Use exact arguments or `eq(...)` where it matters |
| Only calling `verify(...)` without asserting outputs | May miss bugs in returned data or exceptions | Combine state/output assertions with interaction assertions when needed |
| Mocking classes too deep in a call chain | Test depends on internal object structure details | Define boundaries via interfaces and constructor injection |
| Treating mocks as proof of successful integration | Tests can pass while the real API is incompatible | Add integration/contract tests at the appropriate layer |

### State Verification vs. Interaction Verification

**State/output verification** asks: "After running, is the observable output or state correct?" — for example, a `Receipt` with total amount `300_000L`.

**Interaction verification** asks: "Did the unit communicate properly with its collaborator?" — for example, payment was requested **exactly once** in a scenario that requires it, or **never** when out of stock.

In general, **prefer asserting observable outcomes**. Only verify calls when the interaction represents a side effect or an obligation that the return value cannot prove. You do not always need `verifyNoMoreInteractions(...)`; overly strict checks often make tests hard to maintain during refactoring.

### Special Note on Spies

`spy(realObject)` normally executes real code when not stubbed, so it may trigger I/O or unexpected state mutations. With a spy, `when(spy.method()).thenReturn(...)` can invoke the real method **at the moment the stub is configured**. When you need to avoid that, prefer `doReturn(value).when(spy).method()`. Use spies only when the benefit is clear; a design with injectable dependencies is usually simpler.

## 8. How to Self-Evaluate a Test That Uses Mocks

Before finalizing a unit test, ask yourself:

1. **Which unit is under test?** Does its code actually run?
2. **Which dependencies need to be replaced?** Why does each dependency make the test slow, hard to reproduce, or cause side effects?
3. **Which business branch is being exercised?** Are the stubs accurate and sufficient to reach that branch?
4. **What is the observable outcome?** Are there clear assertions rather than relying solely on call counts?
5. **Which interactions are part of the essential contract?** If a helper is renamed, a method is extracted, or an algorithm is optimized, will the test still make sense?
6. **What still needs testing with real components?** Are integration/contract tests missing for critical connections?

Mocking helps produce **fast, deterministic unit tests focused on business rules**. Its value comes from choosing the right boundaries, intentionally controlling input data, and verifying only business-meaningful interactions. In Java practice, Mockito provides the tools to do this — from stubbing, matchers, and `verify` to `ArgumentCaptor` — yet using fewer mocks and asserting behavior in the right places generally leads to a more resilient test suite.
