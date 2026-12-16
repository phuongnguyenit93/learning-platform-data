# Dependency Injection via Constructor, Setter, and Method Parameters

A good unit test needs to control the collaborators used by the code under test. If a service creates database connections, HTTP clients, or notification senders directly inside its methods, tests often have to rely on real infrastructure or resort to hard-to-maintain workarounds to replace dependencies. **Dependency injection (DI)** solves this problem by having the object receive its collaborators from the outside.

In Java, the three common ways to pass dependencies are constructor injection, setter injection, and method parameter injection. Choosing the right approach makes required dependencies, optional dependencies, and per-call dependencies explicit. When writing unit tests with Mockito, you can pass mocks or stubs into the right place, configure behavior via stubbing, and then verify necessary results or interactions using `verify`, argument matchers, and `ArgumentCaptor`.

## 1. Why Does Dependency Injection Make Code Easier to Test?

Consider a service that needs a discount policy. If the service instantiates the policy internally, tests cannot swap that policy naturally. The code below omits the calculation details to highlight where the dependency is created:

```java
final class CheckoutService {
    Receipt checkout(Order order) {
        DiscountPolicy policy = new DatabaseDiscountPolicy();
        // Calculate based on the policy just created.
        // ...
        return new Receipt(order.subtotal());
    }
}
```

`CheckoutService` is deciding how to create its own dependency. To test checkout logic independently, a test must go through the database implementation or alter the code structure. When receiving `DiscountPolicy` from the outside, the service only needs to know the contract it uses:

```java
final class CheckoutService {
    private final DiscountPolicy discountPolicy;

    CheckoutService(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }
}
```

In the application, the place where objects are created (often called the *composition root*) wires the real implementations together. In unit tests, the test instantiates the service and passes in test doubles. The same business class can run with different collaborators without needing to know how they are created.

DI does not mean you have to use Spring or a DI container. Java constructors, setters, and method parameters are already sufficient to pass dependencies explicitly. A framework can automate object wiring, but it does not change this design principle.

## 2. Constructor Injection: Required Dependencies

Constructor injection passes dependencies when creating the object. This is typically the default choice for collaborators that the object **must have to operate validly**.

```java
import java.math.BigDecimal;
import java.util.Objects;

interface DiscountPolicy {
    BigDecimal apply(BigDecimal subtotal);
}

final class PriceService {
    private final DiscountPolicy discountPolicy;

    PriceService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    BigDecimal discountedPrice(BigDecimal subtotal) {
        return discountPolicy.apply(subtotal);
    }
}
```

`PriceService` cannot be created without `DiscountPolicy`. The `final` field expresses a dependency that remains stable throughout the object's lifecycle. Checking `Objects.requireNonNull` ensures configuration errors surface immediately upon instantiation rather than failing later in a test or live request.

### Testing Constructor Injection with Mockito

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PriceServiceTest {
    @Test
    void delegatesDiscountCalculation() {
        DiscountPolicy policy = mock(DiscountPolicy.class);
        when(policy.apply(new BigDecimal("100.00")))
            .thenReturn(new BigDecimal("90.00"));

        PriceService service = new PriceService(policy);

        BigDecimal result = service.discountedPrice(new BigDecimal("100.00"));

        assertEquals(new BigDecimal("90.00"), result);
        verify(policy).apply(new BigDecimal("100.00"));
    }
}
```

The test creates a mock, passes the mock into the constructor, and configures the response using `when(...).thenReturn(...)`. The assertion checks the value returned to the caller; `verify` checks that the service forwarded the right data to the policy. Because the dependency is passed directly, the test needs no container, database, or real discount implementation.

With constructor injection, prefer explicit object creation in tests (`new PriceService(policy)`). This makes it clear which dependencies the test is wiring. `@InjectMocks` can also attempt to inject mocks into constructors, setters, or fields automatically, but if automatic wiring obscures the structure under test, explicit instantiation is easier to read and diagnose.

## 3. Setter Injection: Optional or Mutable Dependencies

Setter injection provides dependencies after the object has been created. This approach fits when a collaborator is optional, has a valid default, or is allowed to change during the object's lifecycle.

For example, audit logging might be optional for a pricing service. If the application does not configure auditing, the service can still operate with a no-op implementation:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface AuditSink {
    void record(String event, String orderId);
}

final class AuditedPriceService {
    private AuditSink auditSink = (event, orderId) -> {};

    void setAuditSink(AuditSink auditSink) {
        this.auditSink = Objects.requireNonNull(auditSink);
    }

    BigDecimal calculateTotal(BigDecimal amount, String orderId) {
        auditSink.record("PRICE_CALCULATED", orderId);
        return amount;
    }
}
```

The setter allows the application to replace the default `AuditSink` with a real logging adapter. In tests, you can pass a mock into the setter to observe the emitted events:

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class AuditedPriceServiceTest {
    @Test
    void recordsCalculationWhenAuditIsConfigured() {
        AuditSink audit = mock(AuditSink.class);
        AuditedPriceService service = new AuditedPriceService();
        service.setAuditSink(audit);

        BigDecimal result = service.calculateTotal(
            new BigDecimal("25.00"), "ORDER-42");

        assertEquals(new BigDecimal("25.00"), result);
        verify(audit).record("PRICE_CALCULATED", "ORDER-42");
    }
}
```

### When Should You Avoid Setter Injection?

If a dependency is required, a setter can create an incomplete object state: the constructor has run, yet business methods cannot be safely called until the setter is invoked. Every call site that creates the object must remember the configuration order; forgetting a step can cause failures at hard-to-trace moments.

For required dependencies, use the constructor. Reserve setters for genuinely optional dependencies or those with a clear reason to change. If a setter is called repeatedly to swap collaborators within the same test, check whether the object is holding too much configuration state.

## 4. Method Parameter Injection: Per-Call Dependencies

Method parameter injection passes the collaborator directly into the method that needs it. This approach is useful when the dependency varies per operation, is determined by the request context, or is used by only a single method.

For example, tax policy may vary by the market of each order. `CheckoutService` holds the discount policy used throughout its lifecycle, while receiving `TaxPolicy` for each checkout. The example uses Java 16+ `record` (such as Java 17); projects on older versions can replace it with a regular data class:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface TaxPolicy {
    BigDecimal taxFor(BigDecimal taxableAmount, String region);
}

record Order(String id, BigDecimal subtotal, String region) {}
record Receipt(BigDecimal total) {}

final class CheckoutService {
    private final DiscountPolicy discountPolicy;

    CheckoutService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    Receipt checkout(Order order, TaxPolicy taxPolicy) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(taxPolicy);

        BigDecimal discounted = discountPolicy.apply(order.subtotal());
        BigDecimal tax = taxPolicy.taxFor(discounted, order.region());
        return new Receipt(discounted.add(tax));
    }
}
```

Each call to `checkout` can receive a different `TaxPolicy`. This is useful when the tax policy is part of the operation's context. In tests, pass the mock directly as follows:

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void appliesDiscountAndTaxForOrderRegion() {
        DiscountPolicy discount = mock(DiscountPolicy.class);
        TaxPolicy tax = mock(TaxPolicy.class);

        when(discount.apply(new BigDecimal("100.00")))
            .thenReturn(new BigDecimal("90.00"));
        when(tax.taxFor(new BigDecimal("90.00"), "VN"))
            .thenReturn(new BigDecimal("9.00"));

        CheckoutService service = new CheckoutService(discount);
        Order order = new Order("ORDER-42", new BigDecimal("100.00"), "VN");

        Receipt receipt = service.checkout(order, tax);

        assertEquals(new BigDecimal("99.00"), receipt.total());
        verify(discount).apply(eq(new BigDecimal("100.00")));
        verify(tax).taxFor(eq(new BigDecimal("90.00")), eq("VN"));
    }
}
```

Here, `DiscountPolicy` is injected via the constructor because it is a stable dependency of the service. `TaxPolicy` is passed as a parameter because it is tied to a specific checkout call. Both mocks are configured at the test boundary; the business code does not need to know Mockito exists.

Do not turn every dependency into a method parameter. If multiple methods of an object need the same stable collaborator, passing it to the constructor usually expresses the design more clearly. Conversely, if a dependency serves only one operation and can change per call, method parameter injection avoids holding unnecessary state on the object.

## 5. Comparing the Three Injection Approaches

| Injection style | When dependency is received | Best suited when | Points to watch out for |
| --- | --- | --- | --- |
| **Constructor** | When creating the object | Required, stable dependencies | An unusually long constructor may signal the class is carrying too many responsibilities |
| **Setter** | After creating the object | Optional or replaceable dependencies | Can create an unconfigured state; must have a default value or clear rules |
| **Method parameter** | On each method call | Context-specific dependencies or used in a single operation | Avoid bloating method signatures with services that are always the same |

A practical rule of thumb is: **constructor for what is required, setter for what is optional, method parameter for what belongs to a single execution**. This is a design guideline, not a rigid law; base your choice on the lifecycle and business meaning of the dependency.

## 6. Combining Dependency Injection with Mockito

DI determines where test doubles enter the object. Mockito provides the tools to control and observe test doubles once injected. Common operations include:

### Stubbing: Defining Needed Responses

```java
when(discount.apply(new BigDecimal("100.00")))
    .thenReturn(new BigDecimal("90.00"));
```

Stubbing fits when the code needs a specific value from a dependency to proceed. Configure only the calls that affect the scenario. Configuring too much unused behavior makes tests harder to read and can trigger unnecessary stubbing warnings when strict stubbing is enabled.

### Argument Matchers: Describing Flexible Arguments

When you do not need to compare an exact value, you can use matchers:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

when(tax.taxFor(any(BigDecimal.class), eq("VN")))
    .thenReturn(new BigDecimal("9.00"));

verify(tax).taxFor(any(BigDecimal.class), eq("VN"));
```

In any call that uses a matcher, **all arguments must use matchers**. Therefore, do not write `taxFor(any(BigDecimal.class), "VN")`; use `eq("VN")`. `any(BigDecimal.class)` matches any non-`null` object of the corresponding type. If you need to match `null`, use `isNull()`; for primitive types, choose the corresponding matcher such as `anyInt()` to avoid unboxing errors.

Matchers should express meaningful conditions. If the test needs an exact value, `eq(...)` or passing the value directly in stubbing is usually clearer than an overly broad `any()`.

### Verify: Checking Meaningful Interactions

```java
verify(discount).apply(eq(new BigDecimal("100.00")));
```

By default, `verify` checks for an exact count of one invocation. Only verify interactions that belong to the contract or are meaningful to the behavior under test. If the goal is the return value, assertions on the result are usually the focus; there is no need to verify every internal call just to prove the test ran through those lines of code.

### ArgumentCaptor: Inspecting Actual Values Passed

When you need to inspect the contents of complex arguments, you can use `ArgumentCaptor` during the verify step:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

ArgumentCaptor<String> eventCaptor = ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> orderIdCaptor = ArgumentCaptor.forClass(String.class);

verify(audit).record(eventCaptor.capture(), orderIdCaptor.capture());

assertEquals("PRICE_CALCULATED", eventCaptor.getValue());
assertEquals("ORDER-42", orderIdCaptor.getValue());
```

A captor helps inspect the data the service sends to a dependency. For simple arguments, `verify(audit).record("PRICE_CALCULATED", "ORDER-42")` is more concise. Use a captor when multiple assertions are needed on the passed object, or when separating the capture step makes the test easier to read. Typically, a captor fits best in `verify`; use matchers in stubbing when the goal is determining the response.

## 7. Wiring Dependencies in the Application and in Tests

The application needs a place responsible for instantiating objects and connecting them. For example, a startup class or DI container can create `DatabaseDiscountPolicy`, `RegionalTaxPolicy`, and `CheckoutService`, supplying the real adapters. The business class depends only on the interfaces it needs.

In unit tests, the test acts as a mini composition root:

```java
DiscountPolicy discount = mock(DiscountPolicy.class);
TaxPolicy tax = mock(TaxPolicy.class);
CheckoutService service = new CheckoutService(discount);

// Configure mock behavior, then call service.checkout(order, tax).
```

Explicit wiring makes the test show which dependencies are required, which belong to each operation, and which are replaced by test doubles. It also helps spot constructors or methods taking on too many responsibilities.

## 8. Designs That Make Testing Difficult

**Instantiating dependencies inside methods.** Calls like `new DatabaseDiscountPolicy()` or `new HttpClient()` inside business logic bind the service to concrete implementations. Instantiate objects at the composition root and inject them via appropriate interfaces.

**Using global static state or a service locator.** Dependencies are hidden from constructors and method signatures. Tests have to mutate shared state, risking cross-test interference and making parallel execution difficult. Pass dependencies explicitly.

**Using setters for required dependencies.** The object can exist in an invalid state. Move required dependencies into the constructor and keep fields `final` when possible.

**Passing too many dependencies through every method.** If multiple operations need the same service, consider making that service a dependency of the object. If a constructor has too many parameters, check whether the class is taking on multiple responsibilities or whether genuinely related business concepts can be grouped; do not create a parameter-wrapper class just to hide the problem.

**Mocking everything.** Simple values, data objects, collections, or pure calculations can usually be used directly. A small fake with clear state is sometimes more natural than a mock with many stubs. Choose test doubles by role: dummy merely fills a parameter, stub provides canned answers, fake has a simple implementation, mock serves interaction verification, and spy wraps a real object when partial observation is needed.

**Verifying implementation details.** Checking every call, call order, or invocation count that is not part of the contract makes tests brittle during refactoring. Prefer observable outcomes and only verify critical interactions with external boundaries.

## 9. Checklist When Designing Dependencies for Testability

Before adding a dependency, ask yourself:

1. Does the object need this dependency in every valid state? If yes, put it in the constructor.
2. Is the dependency genuinely optional with safe default behavior? If yes, a setter may fit.
3. Does the dependency change per request or serve only one operation? If yes, consider a method parameter.
4. Does business code instantiate infrastructure or read static state to look up dependencies? If yes, move creation and wiring to the composition root.
5. Can tests construct the object with `new` and pass mocks/fakes directly? If not, revisit where the dependency is hidden.
6. Is the test stubbing and verifying only the necessary parts of the contract? Remove redundant configuration and interactions so tests stay stable during refactoring.

Testable design usually starts from clear boundaries: the object declares what it needs, the instantiation site supplies implementations, and unit tests can replace collaborators with test doubles. Constructors, setters, and method parameters are three simple tools for creating those boundaries in Java; Mockito helps verify them without pulling real infrastructure into unit tests.
