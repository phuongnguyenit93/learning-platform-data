# Designing Boundaries with Interfaces and Avoiding Unnecessary Interfaces

## 1. Why Does Design Affect Testability?

A unit test is easy to write when the class under test can be instantiated independently, receives clear input data, and does not force the test to make network calls, open files, access databases, or depend on shared state. That capability usually comes from how we **draw boundaries between business rules and the components that provide external services**.

In Java, an `interface` is one way to represent a boundary: the business class depends on a role it needs, while the concrete implementation decides whether that role is fulfilled by an HTTP client, a database, an email system, or a test double. Tests can swap the implementation for a stub, fake, or mock to control scenarios.

However, creating an interface for every class does not automatically make a design better. An interface is only useful when it expresses a meaningful contract for the consumer. If you merely add another naming layer over a stable class with no need for substitution or isolation, the design becomes longer without increasing testability.

For example, in an ordering application:

```mermaid
flowchart LR
    T[JUnit test] --> U[CheckoutService]
    U -->|PaymentGateway| P[Stub / mock in unit test]
    A[Running application] --> U
    U -->|PaymentGateway| G[Payment adapter]
    G --> X[Payment provider]
```

`CheckoutService` needs payment capability. It does not need to know which SDK is used, where the endpoint lives, or how authentication with the provider works. `PaymentGateway` describes the exact need of the use case; the adapter implements that contract in the live environment, while tests supply an implementation suited to the scenario.

## 2. Identifying Boundaries Worth Separating

Start from the question: **which part can vary or produce external effects, while the business rules to be tested stay the same?** Common candidates include:

- Calling HTTP services, payment gateways, or partner APIs.
- Reading/writing databases, filesystems, object storage, or message brokers.
- Sending emails, SMS, notifications, or publishing events.
- Reading system time, random numbers, or environment configuration when those factors affect the outcome.
- A policy with multiple real implementations chosen by configuration or business type.

These components typically have at least one characteristic: they have side effects, depend on infrastructure, are difficult to reproduce reliably in unit tests, or have multiple valid implementations. A small interface lets the business class depend on **what it needs**, rather than the details of a specific provider.

Conversely, a pure calculation function, a value object, or a small class with stable behavior can usually be used directly. You can test it with real inputs and outputs without creating mocks. For instance, `Money`, `OrderLine`, or a discount calculation function does not need an interface just so Mockito can replace it.

## 3. Extracting a Dependency Created Inside a Class

Suppose `CheckoutService` instantiates the payment SDK itself:

```java
final class CheckoutService {
    private final AcmePaymentClient client = new AcmePaymentClient();

    PaymentStatus checkout(String orderId, long totalVnd) {
        AcmePaymentResponse response = client.pay(orderId, totalVnd);
        return response.isApproved()
                ? PaymentStatus.APPROVED
                : PaymentStatus.DECLINED;
    }
}
```

This class is deciding its own concrete implementation. A unit test wanting to verify the rules of `checkout` has to find a way to replace `AcmePaymentClient`, potentially calling the real service or relying on static/complex replacement techniques. It is also coupled to the provider's response type.

We can move the dependency out using constructor injection and define a contract in the application's language:

```java
enum PaymentStatus {
    APPROVED,
    DECLINED
}

final class PaymentResult {
    private final PaymentStatus status;

    PaymentResult(PaymentStatus status) {
        this.status = status;
    }

    PaymentStatus status() {
        return status;
    }
}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountVnd);
}

final class CheckoutService {
    private final PaymentGateway paymentGateway;

    CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    PaymentStatus checkout(String orderId, long totalVnd) {
        if (totalVnd <= 0) {
            throw new IllegalArgumentException("Total must be positive");
        }

        PaymentResult result = paymentGateway.charge(orderId, totalVnd);
        return result.status();
    }
}
```

Now `CheckoutService` depends only on `PaymentGateway`. It validates the use case's preconditions, sends the payment request, and uses the result according to the contract. SDK details live in the adapter:

```java
final class AcmePaymentAdapter implements PaymentGateway {
    private final AcmePaymentClient client;

    AcmePaymentAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(String orderId, long amountVnd) {
        AcmePaymentResponse response = client.pay(orderId, amountVnd);
        PaymentStatus status = response.isApproved()
                ? PaymentStatus.APPROVED
                : PaymentStatus.DECLINED;
        return new PaymentResult(status);
    }
}
```

The adapter translates the provider's contract into data types the application understands. As a result, external SDKs and DTOs do not leak into business logic. When switching providers, you can write another adapter without changing `CheckoutService`, as long as the application contract continues to meet requirements.

In a real application, the place that instantiates and wires implementations is usually the **composition root**: the configuration point that constructs concrete adapters and passes them into use cases. Illustrative example:

```java
PaymentGateway gateway = new AcmePaymentAdapter(new AcmePaymentClient());
CheckoutService checkoutService = new CheckoutService(gateway);
```

Using `new` is not always bad. Creating local value objects is normal; what to avoid is letting a use case instantiate and lock itself to an infrastructure dependency that tests or other environments need to replace.

## 4. Testing Across an Interface Boundary

Once the dependency is passed into the constructor, tests can supply a stub using Mockito. In the following example, the test only cares about the returned payment status and the use case result:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void returnsApprovedWhenGatewayApprovesPayment() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.charge(anyString(), anyLong()))
                .thenReturn(new PaymentResult(PaymentStatus.APPROVED));

        CheckoutService service = new CheckoutService(gateway);

        PaymentStatus status = service.checkout("ORD-7", 250_000L);

        assertEquals(PaymentStatus.APPROVED, status);
    }
}
```

Here, Mockito creates a mock object, but the test uses it **in the role of a stub**: the `charge(...)` call returns a pre-arranged result. The assertion focuses on the business outcome. Using `anyString()` and `anyLong()` is appropriate in this test because verifying the request contents is not the goal here.

If the outbound request contents are part of the contract, we should verify them explicitly. For example, the use case requirement specifies sending the exact order ID and total amount:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutRequestTest {
    @Test
    void sendsOrderIdAndTotalToPaymentGateway() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.charge(anyString(), anyLong()))
                .thenReturn(new PaymentResult(PaymentStatus.APPROVED));
        CheckoutService service = new CheckoutService(gateway);

        service.checkout("ORD-7", 250_000L);

        ArgumentCaptor<String> orderId = ArgumentCaptor.forClass(String.class);
        ArgumentCaptor<Long> amount = ArgumentCaptor.forClass(Long.class);
        verify(gateway).charge(orderId.capture(), amount.capture());

        assertEquals("ORD-7", orderId.getValue());
        assertEquals(250_000L, amount.getValue());
    }
}
```

`verify(...)` is meaningful here because sending the right payment request is behavior that must be guaranteed. Do not add `verifyNoMoreInteractions(...)` or verify every auxiliary call out of habit; each interaction expectation should tie back to an explainable requirement.

## 5. Interfaces Should Be Small and Speak to the Right Role

A good interface describes what the **consumer needs**, rather than copying the entire API of the implementation. For example, if a use case only needs the ability to charge money, `PaymentGateway` can have just `charge(...)`. There is no need to put account administration, SDK configuration, report querying, or webhook handling into the same interface if `CheckoutService` does not use them.

Avoid generic interfaces like `ExternalService`, `CommonManager`, or `IService` with many unrelated methods. They force consumers to depend on a broad contract and make tests care about behaviors outside their responsibility. Business-role names like `PaymentGateway`, `OrderRepository`, or `NotificationSender` make contracts easier to understand.

A small interface also prevents test doubles from having to implement many meaningless methods. If a consuming class only needs part of a large API, consider splitting the contract according to the roles consumers actually use. Do not split mechanically to the point where every method becomes its own interface; methods belong together when they describe a cohesive capability.

## 6. When to Create an Interface, and When Not To?

| Situation | Typically appropriate design direction | Reason |
| --- | --- | --- |
| Calling a payment gateway or external API | Role-based interface + adapter | Needs to isolate side effects and hide provider details |
| Repository accessing a database | Interface tailored to use case needs + infrastructure implementation | Can test the use case with fake/stub and test the adapter separately |
| Sending emails or publishing messages | Narrow interface such as `NotificationSender` | Tests do not need to send real messages |
| A pure, stable calculation | Use the real class/function | Deterministic data, no infrastructure to replace |
| Value object or DTO | Use directly | Mocking data objects makes tests hard to read and adds little value |
| A small internal class, one stable implementation, no need for replacement | Usually no interface needed yet | The abstraction adds no useful seam |
| Multiple valid strategies chosen by business rules | Strategy interface or abstraction | Implementations represent real variations |

Do not apply a "only one implementation, so delete the interface" rule rigidly. A payment gateway may currently use only one provider, yet still be an important infrastructure boundary worth describing with an interface so the use case can be tested independently. Conversely, a vague prediction that a class might have multiple implementations in the future is not enough reason to create an abstraction today.

Consider three questions before creating an interface:

1. Does the consumer need to be decoupled from a specific technology, side effect, or variation?
2. Can the contract be expressed concisely in the consumer's language?
3. Is there at least one practically valuable substitution, such as another adapter, a test fake, or a configured implementation?

If all three answers are "no", keep the design simple and create an abstraction when a real need emerges.

## 7. Practices That Reduce Testability

### Instantiating Infrastructure Dependencies Inside a Use Case

`new HttpClient()`, `new JdbcRepository(...)`, or `new VendorSdk(...)` inside business logic makes it hard for tests to replace dependencies. Move them into the constructor so boundaries are visible right in the class signature.

### Using a Service Locator or Global Singleton

A class pulling dependencies from a static registry or singleton may appear not to need a constructor, but its dependencies are hidden. Tests have to mutate global state or clean up after every run. Constructor injection makes dependencies visible and lets each test instantiate an object with its own collaborators.

### Creating Interfaces Just to Mock Everything

Mocking `Order`, `Money`, `List`, or a simple calculation usually lengthens tests and obscures the rule under verification. Use real objects for data and pure logic; reserve test doubles for boundaries with behavior that needs control.

### Leaking Provider Data Types into the Domain

If `CheckoutService` accepts `AcmePaymentResponse` or directly returns an SDK DTO, it already depends on external technology despite having an interface. The adapter should translate requests and responses into types belonging to the application's language.

### Creating One Giant Interface

An interface with multiple responsibilities couples every consumer to unnecessary APIs. Split by consumer role and keep contracts small, though only when those roles have independent meaning.

## 8. Testing Each Layer at the Right Boundary

Once the design has clear boundaries, testing can be divided as follows:

- **Use case unit tests:** Use stubs/fakes/mocks for interfaces to test business rules, error branches, and data sent across boundaries.
- **Adapter unit tests:** Verify translation between the application contract and provider data types using controllable components.
- **Integration tests:** Test adapters against a real database, HTTP service, or staging environment to confirm configuration, protocol, and mapping work correctly.

Mocking `PaymentGateway` proves `CheckoutService` uses the contract as expected; it does not prove the provider's API works or that the adapter serializes JSON accurately. Those aspects require tests at the corresponding integration boundary.

## 9. Process for Applying to a Hard-to-Test Class

1. **Find dependencies:** List calls to databases, networks, files, system time, or external components.
2. **Identify responsibilities:** Separate the class's business rules from infrastructure operations.
3. **Define contracts by need:** Create small interfaces with names and data types in the application's language.
4. **Inject dependencies:** Accept interfaces via the constructor; let the composition root instantiate real implementations.
5. **Write use case tests:** Use stubs/fakes to control indirect inputs and assert business outcomes.
6. **Verify interactions selectively:** Use `verify` or `ArgumentCaptor` when outbound data or calls are part of the contract.
7. **Evaluate abstractions:** If an interface does not represent a useful boundary or variation, consider removing it; if a contract is too broad, narrow it to the consumer.

### Self-Check Exercise

A `ReportService` class computes total revenue, opens a database connection itself, and writes a CSV file. Identify:

1. Which part is business logic that can be tested with real data?
2. Which boundaries should be injected via the constructor so tests do not need a database or filesystem?
3. What role-based names should the interfaces have, and how many methods does each interface need?
4. Which tests should use fakes/stubs, and which tests need integration tests?

A reasonable answer is to keep revenue calculation in pure logic; extract reading data into a repository tailored to the report's needs, and extract file output into a report-writer port if it is a side effect that needs replacement. There is no need to create interfaces for every small calculation or value object. Unit tests can use a fake repository and stub writer to verify rules; integration tests verify the database adapter and real file writing.

**Remember:** Testable design starts from clear boundaries and injected dependencies. Use interfaces to represent a meaningful role, keep contracts right-sized for the consumer, and only create abstractions when they help isolate side effects, swap implementations, or express real variations. Test doubles are tools for testing across those boundaries; interface count is not a measure of design quality.
