# `RETURNS_DEFAULTS` and Verifying Behavior by Return Type

When creating a mock with Mockito without configuring `when(...).thenReturn(...)` or other forms of stubbing, the mock's methods **can still be called**. For a method that returns a value, Mockito needs to supply something. That value comes from the mock's **default answer**. In the standard case, the default answer is `RETURNS_DEFAULTS`.

This directly affects how Java unit tests are written. A method returning `boolean` can automatically return `false`; a method returning `List` can return an empty list; a method returning `Optional` can return `Optional.empty()`. If a test does not intentionally stub dependencies, these default results sometimes steer the test into an unintended branch or **accidentally pass assertions**.

This lesson belongs to the **Default Behavior** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will look at default values by return type, how to verify them with JUnit 5, how to move from observing defaults to intentional stubbing, and then how to use `verify` or `ArgumentCaptor` at the right time. The goal is to isolate dependencies with test doubles without creating tests that break easily on refactoring.

## 1. What is `RETURNS_DEFAULTS`?

`RETURNS_DEFAULTS` is the default answer normally used by Mockito for **calls without a matching stub** on a standard mock. Example:

```java
import static org.mockito.Mockito.mock;

PriceGateway gateway = mock(PriceGateway.class);
```

The `mock(PriceGateway.class)` call above uses the default answer Mockito configures for standard mocks. To state the intent explicitly, you can specify it directly:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

PriceGateway gateway = mock(PriceGateway.class, Answers.RETURNS_DEFAULTS);
```

In many modern versions of Mockito, `Answers.RETURNS_DEFAULTS` provides basic values such as zero, `false`, empty common collections, or `Optional.empty()`. For reference types without a supported empty value, it normally returns `null`. This is a **mock operating rule**, not a promise that real business behavior returns those values.

Three things to distinguish:

1. **Calls with a matching stub:** Mockito uses the answer configured via `when(...).thenReturn(...)`, `thenThrow(...)`, or a custom `Answer`.
2. **Calls without a matching stub:** Mockito uses the default answer, usually `RETURNS_DEFAULTS`.
3. **Interaction verification:** Mockito still records calls so `verify(...)` can be used, regardless of whether the call received a default value or a stubbed value.

```mermaid
flowchart TD
    A["Call a method on the mock"] --> B{"Is there a matching stub?"}
    B -- "Yes" --> C["Return result provided by stub"]
    B -- "No" --> D["Use default Answer: RETURNS_DEFAULTS"]
    D --> E["0, false, empty, or null depending on type"]
    A --> F["Record invocation for verify if needed"]
```

The default answer applies to the **mock** being created with that configuration. Do not mechanically apply this table to a `spy`: spies normally invoke the real method unless stubbed; mocks using `CALLS_REAL_METHODS` or `RETURNS_DEEP_STUBS` also behave differently.

## 2. Default values table by return type

The following table describes common behavior of `RETURNS_DEFAULTS` on modern Mockito versions. Certain types and implementation details may depend on version; when deciding test design, rely on the business contract and active configuration.

| Declared return type | Value when unstubbed | Example |
| --- | --- | --- |
| `boolean`, `Boolean` | `false`, `Boolean.FALSE` | `isEnabled()` |
| `byte`, `short`, `int`, `long` and corresponding wrappers | Type-appropriate `0` | `count()`, `getTotal()` |
| `float`, `double` and corresponding wrappers | `0.0f`, `0.0d` | `ratio()` |
| `char`, `Character` | NUL character `'\0'` | `separator()` |
| `List`, `Set`, `Collection`, `Map`, and supported common collection interfaces | Empty collection/map | `findAll()` |
| `Optional<T>`, `OptionalInt`, `OptionalLong`, `OptionalDouble` | Empty Optional | `findById(id)` |
| `Stream<T>` and certain primitive streams | Empty stream | `streamAll()` |
| `Duration`, `Period` | Corresponding zero value | `timeout()` |
| `String` | Normally `null` | `findName()` |
| Domain classes, DTOs, `BigDecimal`, or other reference types without special support | Normally `null` | `loadCustomer()` |
| Arrays, `CompletableFuture<T>`, or types without a corresponding empty rule | Do not assume an empty array/future; normally `null` under `RETURNS_DEFAULTS` | `loadBatch()` |
| `void` | No return value; calls on mock normally do nothing | `send(message)` |

Do not confuse `RETURNS_DEFAULTS` with `RETURNS_MORE_EMPTY_VALUES` or `RETURNS_SMART_NULLS`: other answers may add results such as empty strings/arrays or clearer diagnostic error objects in some cases. Special methods inherited from `Object` (such as `toString`, `equals`, `hashCode`) are also handled specially by Mockito; do not use the table above to infer their behavior.

**Make the distinction clear:** primitive `int` returns `0`, while boxed `Integer` also normally receives the numeric object `0` through Mockito's default mechanism. This differs from Java initializing an unassigned `Integer` reference variable, which has the value `null`.

## 3. Verifying directly with JUnit 5 and Mockito

The example below shows typical return types. Interfaces and classes are placed in the same package scope as the test for readability; the test uses `Mockito.mock(...)` directly so neither `MockitoExtension` nor `MockitoAnnotations.openMocks(this)` is required.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.OptionalInt;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Stream;

interface ReturnTypesGateway {
    boolean enabled();
    Boolean enabledBoxed();
    int quantity();
    Long totalBoxed();
    double ratio();
    char marker();
    String title();
    List<String> names();
    Set<String> tags();
    Map<String, Integer> counts();
    Optional<String> note();
    OptionalInt attempt();
    Stream<String> lines();
    Duration timeout();
    BigDecimal amount();
    Customer customer();
    int[] samples();
    CompletableFuture<String> loadAsync();
    void publish(String event);
}

final class Customer {
    private final String id;

    Customer(String id) {
        this.id = id;
    }

    String id() {
        return id;
    }
}
```

Test observing return values from an unstubbed mock:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class ReturnsDefaultsTest {
    @Test
    void observesReturnTypeDefaults() {
        ReturnTypesGateway gateway = mock(ReturnTypesGateway.class);

        assertFalse(gateway.enabled());
        assertEquals(Boolean.FALSE, gateway.enabledBoxed());
        assertEquals(0, gateway.quantity());
        assertEquals(Long.valueOf(0L), gateway.totalBoxed());
        assertEquals(0.0d, gateway.ratio());
        assertEquals('\0', gateway.marker());

        assertNull(gateway.title());
        assertTrue(gateway.names().isEmpty());
        assertTrue(gateway.tags().isEmpty());
        assertTrue(gateway.counts().isEmpty());
        assertTrue(gateway.note().isEmpty());
        assertFalse(gateway.attempt().isPresent());
        assertEquals(0L, gateway.lines().count());
        assertEquals(Duration.ZERO, gateway.timeout());

        assertNull(gateway.amount());
        assertNull(gateway.customer());
        assertNull(gateway.samples());
        assertNull(gateway.loadAsync());

        gateway.publish("CREATED");
        verify(gateway).publish("CREATED");
    }
}
```

Explanation of notable assertions:

- `names()` returns an empty collection, so `isEmpty()` is `true`. The test should not depend on that collection being `ArrayList`, `LinkedList`, or a specific internal class.
- `note()` returns `Optional.empty()`, so `isEmpty()` is `true` (you can use `!isPresent()` on Java 8).
- `title()` and `customer()` are unstubbed, so they normally return `null`. Immediately calling `gateway.customer().id()` afterward may cause a `NullPointerException`.
- `samples()` and `loadAsync()` do not automatically become arrays/futures containing valid results. If business logic uses those values, stub them explicitly.
- `publish(...)` returns `void`: the invocation is recorded for `verify`, but no real event is sent.

This is a **test observing Mockito mechanics**, useful when learning or diagnosing an environment. In business unit tests, you do not need to write a test solely to prove Mockito always returns `0` or `false`. Test **the behavior of the class under test**.

## 4. Why can default values mask test bugs?

Consider a service querying a repository for account status and deciding whether a person can join a program:

```java
import java.util.Optional;

interface CustomerDirectory {
    Optional<CustomerAccount> findById(String customerId);
}

final class CustomerAccount {
    private final boolean active;

    CustomerAccount(boolean active) {
        this.active = active;
    }

    boolean isActive() {
        return active;
    }
}

final class EligibilityService {
    private final CustomerDirectory directory;

    EligibilityService(CustomerDirectory directory) {
        this.directory = directory;
    }

    boolean canJoin(String customerId) {
        return directory.findById(customerId)
            .map(CustomerAccount::isActive)
            .orElse(false);
    }
}
```

The following test can **pass**, yet the reason is unclear:

```java
@Test
void deniesUnknownCustomerButDoesNotDescribeRepositoryResponse() {
    CustomerDirectory directory = mock(CustomerDirectory.class);
    EligibilityService service = new EligibilityService(directory);

    assertFalse(service.canJoin("missing"));
}
```

The test does not say how the repository responded. When `findById("missing")` is unstubbed, `RETURNS_DEFAULTS` returns `Optional.empty()`, sending the service into `orElse(false)`. Readers find it hard to tell whether the test is modeling a non-existent customer or accidentally leaning on Mockito's default value.

You should explicitly stub the condition for each scenario:

```java
import org.junit.jupiter.api.Test;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class EligibilityServiceTest {
    @Test
    void deniesCustomerThatDoesNotExist() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.findById("missing"))
            .thenReturn(Optional.empty());
        EligibilityService service = new EligibilityService(directory);

        assertFalse(service.canJoin("missing"));
    }

    @Test
    void permitsActiveCustomer() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.findById("C-1"))
            .thenReturn(Optional.of(new CustomerAccount(true)));
        EligibilityService service = new EligibilityService(directory);

        assertTrue(service.canJoin("C-1"));
    }

    @Test
    void deniesInactiveCustomer() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.findById("C-2"))
            .thenReturn(Optional.of(new CustomerAccount(false)));
        EligibilityService service = new EligibilityService(directory);

        assertFalse(service.canJoin("C-2"));
    }
}
```

In each test, stubbing describes **inputs from the dependency**, while assertions confirm **the business decision**. That is the difference between testing a default value and testing meaningful behavior.

## 5. When should you override `RETURNS_DEFAULTS` with stubbing?

Stub whenever the return value from a dependency participates in the decision under test. For example:

| Dependency method | If unstubbed | What should a business test do? |
| --- | --- | --- |
| `boolean isAvailable(sku)` | `false` activates the rejection branch | Stub `true`/`false` according to the order scenario |
| `int remainingSeats()` | `0` may cause it to always report sold out | Stub the available seat count you want to test |
| `List<Order> findOrders()` | Empty list can leave reports empty | Stub a populated list when testing aggregation |
| `Optional<User> findById(id)` | `Optional.empty()` represents "not found" | Explicitly stub `Optional.of(user)` or `Optional.empty()` |
| `PaymentResult charge(...)` | `null` can cause `NullPointerException` | Stub `PaymentResult` matching the success/error branch |
| `void sendNotification(...)` | Performs no behavior | Only `verify` if sending is a contract that must be checked |

Example with a collection:

```java
import java.util.List;

interface ProductCatalog {
    List<String> eligibleSkus(String market);
}

final class ListingService {
    private final ProductCatalog catalog;

    ListingService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    int countEligible(String market) {
        return catalog.eligibleSkus(market).size();
    }
}
```

```java
import org.junit.jupiter.api.Test;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ListingServiceTest {
    @Test
    void countsEligibleProducts() {
        ProductCatalog catalog = mock(ProductCatalog.class);
        when(catalog.eligibleSkus("VN"))
            .thenReturn(List.of("SKU-01", "SKU-02", "SKU-03"));

        ListingService service = new ListingService(catalog);

        assertEquals(3, service.countEligible("VN"));
    }
}
```

If `when(...)` is omitted here, `eligibleSkus("VN")` is normally an empty list and `countEligible` returns `0`. The `assertEquals(3, ...)` assertion exposes that omission; an overly weak assertion like `assertTrue(service.countEligible("VN") >= 0)` could pass without checking anything useful.

## 6. Default interactions do not equate to business verification

Mockito records calls on a mock even without stubbing. Example:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

AuditSink audit = mock(AuditSink.class);
audit.record("ORDER_PAID");
verify(audit).record("ORDER_PAID");
```

In this example, `AuditSink` looks like:

```java
interface AuditSink {
    void record(String event);
}
```

There is no need for `doNothing().when(audit).record(...)`: a `void` call on a standard mock already executes no real behavior. If a test needs to simulate an error when sending an audit event, we can intentionally use:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Audit unavailable"))
    .when(audit).record("ORDER_PAID");
```

Now the method's answer is configured to throw an exception. It is no longer simply default behavior.

Use `verify(...)` when **the interaction is part of the guaranteed contract**: for instance, the service must send a notification after payment succeeds. For a computation with a return value, asserting on the result is usually more valuable than verifying every internal call. Overusing `verifyNoMoreInteractions(...)` or checking call ordering for unimportant details makes tests brittle when refactoring.

### Matchers and `ArgumentCaptor` in realistic scenarios

If the outgoing message is an object with multiple fields, `ArgumentCaptor` can be used to inspect meaningful fields:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

ArgumentCaptor<PaymentEvent> eventCaptor =
    ArgumentCaptor.forClass(PaymentEvent.class);

verify(auditSink).record(eventCaptor.capture());

assertEquals("ORDER-42", eventCaptor.getValue().orderId());
```

The snippet above illustrates a test where `auditSink` has a `record(PaymentEvent)` method and `PaymentEvent` has an `orderId()` accessor; these types must be declared in the corresponding business code. The captor captures the passed argument; **it does not control the default return value**.

When using argument matchers in a multi-parameter call, you must use matchers for **all parameters** in the same invocation. Example:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

when(paymentGateway.charge(eq("ORDER-42"), anyString()))
    .thenReturn("RECEIPT-1");
```

Here assume `paymentGateway.charge(String orderId, String paymentToken)` returns `String`. `eq` and `anyString` only determine which invocation is stubbed; they do not change the `RETURNS_DEFAULTS` mechanism for remaining calls.

## 7. Other default answers: use only when genuinely needed

Mockito lets you change the default answer when creating a mock:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

CustomerDirectory directory =
    mock(CustomerDirectory.class, Answers.RETURNS_SMART_NULLS);
```

Brief comparison:

| Answer | Main meaning | Notes |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Returns type-based default values | Usually sufficient for mocks in unit tests |
| `RETURNS_SMART_NULLS` | Attempts to provide easier-to-diagnose details for some null results | Does not replace stubbing business-accurate data |
| `RETURNS_MOCKS` | Can return further mocks for some reference types | Easily masks missing stubs; should not be chosen by default |
| `RETURNS_DEEP_STUBS` | Supports stubbing nested method call chains | Can encourage deep, hard-to-maintain dependency designs |
| `CALLS_REAL_METHODS` | Uses real implementations for some calls | Can cause side effects; completely different from `RETURNS_DEFAULTS` |

Example with deep stubs:

```java
// Illustrates syntax; not recommended by default.
ServiceClient client = mock(ServiceClient.class, Answers.RETURNS_DEEP_STUBS);
when(client.connection().session().token()).thenReturn("TEST-TOKEN");
```

The snippet above assumes `ServiceClient` and its dependent types have `connection()`, `session()`, and `token()` methods respectively. If you have to use a deep method chain just to test a service, consider splitting the interface at the right boundary or injecting the needed collaborator directly.

In tests using a spy, unstubbed calls normally run real code. For example, `when(spy.calculate()).thenReturn(...)` can call `calculate()` right during configuration; where appropriate, use `doReturn(...).when(spy).calculate()` to avoid that. Do not treat a spy as a mock using `RETURNS_DEFAULTS`.

## 8. Common mistakes when relying on default values

**1. Concluding "mocks return null for all types."** Wrong, because primitives/wrappers usually default to 0 or `false`, and standard collections/Optionals/streams are usually empty. Look at the specific return type.

**2. Concluding "all reference types return an empty object."** Wrong, because `String`, many domain classes, arrays, and asynchronous types can be `null`. Do not chain method calls on the result unless stubbed or properly null-checked.

**3. Not stubbing the success branch so tests only run the error branch.** Default `false`, `0`, or `Optional.empty()` can send the service down the rejection branch. Tests must describe dependency inputs with explicit stubbing.

**4. Confusing a verified invocation with executing real behavior.** `verify(audit).record(...)` only confirms the mock recorded the call; the mock does not automatically send data to the audit system.

**5. Using `lenient()` to hide missing stubs or bad configuration.** `lenient()` alters certain strict stubbing checks; it does not synthesize business data and does not resolve classpath/plugin issues.

**6. Assuming default values are a stable contract across every version.** Mockito handles certain special types differently across versions. In business tests, actively stub important results and do not assert on internal collection implementation classes.

**7. Verifying every unstubbed invocation.** A mock can record many operations, yet a test should only verify truly meaningful interactions; this helps reduce brittle tests during refactoring.

## 9. Workflow for choosing assertions and stubbing by return type

When writing unit tests with Mockito, you can follow this sequence:

1. **Identify what needs to be proven:** a return value, exception, state, or interaction with an external system?
2. **List dependency calls on that branch:** what data type does each call return, and does that value affect the decision in the code under test?
3. **Stub the data needed for the scenario:** use `when(...).thenReturn(...)` or `thenThrow(...)` to create meaningful inputs, especially for `boolean`, `Optional`, and collections.
4. **Call the real method on the object under test:** Mockito only replaces appropriate dependencies.
5. **Assert observable behavior:** such as total amount, result list, exception, or state.
6. **Verify selectively:** use `verify`, matchers, or `ArgumentCaptor` when the interaction or call payload is a contract requirement.
7. **Check whether the test could pass by mistake:** consider whether removing an important stub would allow `RETURNS_DEFAULTS` to produce a result that still passes assertions.

### Self-check

**Question 1.** What do `int remaining()` and `Integer remainingBoxed()` normally return on an unstubbed mock?

**Answer:** both normally return `0` in their respective types; the wrapper `Integer` does not default to `null` under `RETURNS_DEFAULTS`.

**Question 2.** An unstubbed `Optional<User> findById(id)` lets the "user not found" test pass. Should that be considered a complete test?

**Answer:** you should explicitly stub `Optional.empty()` to document the branch under test, and add an `Optional.of(user)` scenario for the found branch.

**Question 3.** Does an unstubbed `void send(event)` need `doNothing()` to avoid sending a real event?

**Answer:** no. A `void` call on a standard mock executes no real behavior by default; only use `verify` if sending the event is a contract that must be checked.

**Question 4.** `customerService.load().getName()` throws `NullPointerException` on an unstubbed mock. What is the most immediate cause?

**Answer:** `load()` returns an unstubbed domain object, normally `null`. Stub an appropriate result for `load()` or redesign the dependency boundary; do not turn on deep stubs just to mask missing configuration.

**Remember:** `RETURNS_DEFAULTS` gives mocks safe baseline answers when unstubbed, but **default values do not replace business data**. Read return types to predict behavior accurately, stub genuinely important conditions, assert observable outcomes, and verify only meaningful interactions. That is how to use Mockito to isolate dependencies while keeping Java unit tests understandable and resilient to refactoring.