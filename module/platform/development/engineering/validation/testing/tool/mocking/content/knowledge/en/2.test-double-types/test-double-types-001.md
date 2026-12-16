# Dummy: an object used only to satisfy a parameter list

In unit tests, some methods or constructors require an object to be passed in, even though the execution branch under test **does not use that object at all**. We still have to provide a value of a compatible type in order to invoke the code under test. An object passed in solely for this purpose is called a **dummy** (or *dummy object*), a type of **test double**.

This is a fundamental concept in isolating dependencies when writing Java unit tests with Mockito. Understanding dummies properly helps you choose the right level of dependency substitution, distinguish them from stubs, fakes, mocks, and spies, and avoid unnecessary configuration or interaction verification that makes tests brittle during refactoring.

## 1. What is a Dummy?

**A dummy is an object passed in to satisfy the signature of a method or constructor, but is not used along the execution path of that test.**

For example, a function takes two parameters, `email` and `notificationGateway`, but when `email` is invalid, the function returns immediately without calling `notificationGateway`. A test verifying the result for an invalid email still needs to pass the second argument. The object in that position can be a dummy.

Three characteristics to remember:

- **Only fills a parameter or dependency slot:** a dummy must have a valid type so the code compiles and reaches the branch under test.
- **Provides no behavior for the scenario:** the test does not need to define return values, state, or responses from the dummy.
- **Not observed by the test:** the test does not need to check invocation counts, passed arguments, or interaction order on the dummy.

The deciding factor is **how the object is used in a specific test**, not how it is created. An object created by `Mockito.mock()` can *act as a dummy* if the test simply passes it in without stubbing or verifying it. That very same object, in another test, can act as a mock when the test verifies interactions.

> **Important condition:** a dummy is truly a dummy only if the executed branch does not read state from it, does not call methods on it, and does not need a result from it. If the code needs to interact with it, re-identify the appropriate type of test double.

## 2. Java example: validating input before sending a notification

Suppose `RegistrationService` takes an email-sending gateway during account registration. Invalid input is rejected before the email gateway is ever used.

```java
interface NotificationGateway {
    void sendWelcome(String email);
}

enum RegistrationResult {
    INVALID_EMAIL,
    CREATED
}

final class RegistrationService {
    RegistrationResult register(String email, NotificationGateway notificationGateway) {
        if (email == null || !email.contains("@")) {
            return RegistrationResult.INVALID_EMAIL;
        }

        notificationGateway.sendWelcome(email);
        return RegistrationResult.CREATED;
    }
}
```

The email check here is simplified to focus on test doubles; a real application needs more appropriate input validation rules.

### Test using a dummy with JUnit 5 and Mockito

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;

class RegistrationServiceTest {
    private final RegistrationService service = new RegistrationService();

    @Test
    void rejectsInvalidEmail() {
        NotificationGateway dummyGateway = mock(NotificationGateway.class);

        RegistrationResult result = service.register("invalid-email", dummyGateway);

        assertEquals(RegistrationResult.INVALID_EMAIL, result);
    }
}
```

Step-by-step analysis:

1. `register` requires a `NotificationGateway`; omitting the parameter prevents calling the method.
2. `mock(NotificationGateway.class)` supplies an object of the right type to pass in. The variable name `dummyGateway` expresses its **role in the test**.
3. Because `"invalid-email"` does not contain `@`, the method exits on the `INVALID_EMAIL` branch.
4. `sendWelcome` is not executed on this branch; the test does not need `when(...)`, `doNothing(...)`, `verify(...)`, or `ArgumentCaptor`.
5. The single assertion focuses on the business behavior being tested: an invalid email is rejected.

Even though the object-creation API is named `mock`, in this test the object **is used as a dummy**. You should not infer a test double's role solely from the factory method name or the `@Mock` annotation.

### The execution path determines the role

```mermaid
flowchart TD
    A[register receives email and NotificationGateway] --> B{Is email valid?}
    B -- No --> C[Return INVALID_EMAIL]
    B -- Yes --> D[Call notificationGateway.sendWelcome]
    D --> E[Return CREATED]
    C -.-> F[Gateway is only a dummy in this test]
```

On the input-rejection branch, `NotificationGateway` is present only because the method signature requires it. On the successful registration branch, the gateway **is used**, so the same object is no longer a dummy for a test of that branch.

## 3. How does a dummy differ from a mock, stub, fake, and spy?

| Test double type | Primary purpose | Signs in the test | Example with `NotificationGateway` |
| --- | --- | --- | --- |
| **Dummy** | Satisfy parameters; never used | Created and passed in; no behavior configured, no interactions observed | Passing the gateway when email is invalid and the method returns early |
| **Stub** | Provide canned answers to the code under test | Configuring return data, such as `when(...).thenReturn(...)` | Stubbing a dependency that has a method to query email-sending status |
| **Fake** | Has a simplified but working implementation | Contains executable logic, often storing data in memory | A fake gateway storing sent messages in a list |
| **Mock** | Verify interactions between the code and its dependency | `verify(...)`, `verifyNoInteractions(...)`, checking arguments or call counts | Verifying `sendWelcome` is called exactly once |
| **Spy** | Wraps a real object to observe or partially alter behavior | `spy(realObject)`, may invoke real methods | Tracking calls on a gateway with a real implementation |

The names above describe **roles or strategies in a test**, whereas Mockito is a library that can create several kinds of test doubles. For instance, a default Mockito object can be used as a dummy, stub, or mock depending on how the test uses it. `Mockito.spy(...)` has distinct behavior: real methods may run if not overridden, so you should not choose a spy just to satisfy a parameter.

### Comparing two tests that both use `Mockito.mock()`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

@Test
void rejectsInvalidEmail() {
    NotificationGateway gateway = mock(NotificationGateway.class); // Role: dummy

    assertEquals(
        RegistrationResult.INVALID_EMAIL,
        service.register("invalid-email", gateway)
    );
}

@Test
void sendsWelcomeEmailOnSuccessfulRegistration() {
    NotificationGateway gateway = mock(NotificationGateway.class); // Role: mock

    assertEquals(
        RegistrationResult.CREATED,
        service.register("user@example.com", gateway)
    );
    verify(gateway).sendWelcome("user@example.com");
}
```

The two test methods in the comparison example are placed in the same test class that has the `service` field as in the previous section; JUnit imports and annotations must be kept in an actual test file. In the second test, the code **calls** `sendWelcome`, and the `verify` assertion checks the interaction. The gateway then acts as a mock; calling it a dummy would be misleading about the test's objective.

## 4. Is Mockito required to create a dummy?

No. A dummy is a **role**, so it can be created in several ways as long as the object is not used on the execution path under test and satisfies the API contract.

### Approach 1: Create with `Mockito.mock()`

```java
NotificationGateway dummyGateway = mock(NotificationGateway.class);
```

This is usually the most convenient approach for an interface or complex dependency type: there is no need to write an implementation class yourself. For a dummy, keep the test minimal: do not add `when(...)` to return data that the code does not read, and do not add `verify(...)` just because the object was created with Mockito.

### Approach 2: Minimal implementation with a lambda or dedicated class

Because `NotificationGateway` in the example has only one abstract method, we can write:

```java
NotificationGateway dummyGateway = email -> {
    throw new AssertionError("Gateway must not be used in this scenario");
};
```

This variable still fills the parameter as a dummy; if the code unexpectedly calls it, the test fails immediately. This *fail-fast dummy* technique is useful when the "must not be called" condition genuinely belongs to the contract of the branch under test. However, if the test only cares about the return value and whether a collaborator is called is an implementation detail, this approach can make the test brittle when refactoring.

### Approach 3: Pass `null` — only when the contract allows it

```java
// Valid only if the API allows null and this branch definitely does not dereference the parameter.
RegistrationResult result = service.register("invalid-email", null);
```

`null` sometimes acts as a placeholder value, but it is not a true dummy object. It also easily causes `NullPointerException` if the constructor checks `Objects.requireNonNull(...)`, the method changes how it handles it, or the code starts accessing the dependency. If the parameter type requires non-null, pass an object of the proper type. Do not use `null` just to avoid creating a test double when the API contract does not accept it.

## 5. When should you use a dummy?

A dummy is appropriate when **there is a required parameter in the signature, but the test branch does not need to interact with that parameter**. Typical situations include:

- Validating invalid data and returning an error before executing external dependencies.
- Testing an *early return* branch before calling a collaborating service.
- Testing a method of an object whose dependency is supplied via its constructor, when the method under test does not use that dependency.
- Passing a required parameter matching an interface, when in the specific scenario its behavior is not needed.

Example with a dependency passed through the constructor:

```java
interface AuditSink {
    void record(String event);
}

final class PriceService {
    private final AuditSink auditSink;

    PriceService(AuditSink auditSink) {
        this.auditSink = auditSink;
    }

    int discountedPrice(int originalPrice) {
        if (originalPrice < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }
        return originalPrice * 90 / 100;
    }

    void logCheckout() {
        auditSink.record("checkout");
    }
}
```

```java
@Test
void calculatesDiscountWithoutAudit() {
    AuditSink dummyAuditSink = mock(AuditSink.class);
    PriceService service = new PriceService(dummyAuditSink);

    assertEquals(900, service.discountedPrice(1_000));
}
```

`AuditSink` is required to instantiate `PriceService`, but the `discountedPrice` method does not touch it. In a test for `logCheckout`, the same dependency type will be used and may need a mock to verify the `record` call.

## 6. Important boundary: do not use a dummy to mask real interactions

An object created by Mockito normally accepts unconfigured calls and returns default values for methods with return types. Therefore, if the code accidentally starts calling a "dummy", the test might still pass without clearly reporting the error. You need to understand the meaning of the change:

| Situation | How to handle |
| --- | --- |
| Production code does not access the dependency on the branch under test | Use a dummy; only assert the relevant outcome |
| Production code needs a value from the dependency to proceed | Use a stub providing a deliberate value; it is no longer a dummy |
| The contract requires a method to be called or strictly never called | Use a mock and `verify(...)` / `verifyNoInteractions(...)` to check it |
| Need to simulate a collaborator with state and simple logic | Consider a fake instead of configuring many scattered stubs |
| Need to invoke real behavior and observe part of the interaction | Consider a spy only when real behavior is genuinely needed |

In the `RegistrationService` example, if the business requirement explicitly states *for an invalid email, no message must ever be sent*, the test can add:

```java
NotificationGateway gateway = mock(NotificationGateway.class);
service.register("invalid-email", gateway);

verifyNoInteractions(gateway);
```

At this point the test is checking **an interaction contract**, so the gateway plays the role of a **mock**. This is a reasonable choice if the absence of the call is a business requirement, but there is no need to add `verifyNoInteractions` to every test just because a dependency is unused in that test.

## 7. Common mistakes

**1. Stubbing a dummy.**

```java
NotificationGateway gateway = mock(NotificationGateway.class);
// No need to configure return values or behavior for gateway if the test branch does not use it.
assertEquals(RegistrationResult.INVALID_EMAIL,
             service.register("invalid-email", gateway));
```

Setting up unnecessary behavior makes readers think the test depends on the gateway, and can lead to unused configuration (unnecessary stubbing) under Mockito's strict stubbing mode.

**2. Verifying every dependency even when the test only cares about the result.** Checking interactions that are not part of the contract causes tests to break when internal collaboration changes, even when externally observable behavior remains correct.

**3. Calling an object a dummy while the code actually uses it.** Follow the execution path: if the function invokes methods on the dependency or reads data from it, the object is no longer a dummy for that case.

**4. Passing `null` despite a non-null contract.** This makes the test depend on the current absence of parameter validation or access, easily causing failures unrelated to business behavior.

**5. Using a spy or a fake with complex logic just to fill a parameter.** If the object is not used, the extra behavior only increases test maintenance cost.

## 8. Quick decision guide while writing unit tests

Before creating a substitute dependency, ask yourself in order:

1. **Does the test branch touch the dependency?** If not, a properly typed dummy is enough.
2. **If it does, what value does the code need from it?** If only fixed data is needed, use a stub.
3. **Does the test need to prove how the dependency was called?** If that is an important contract, use a mock and verify only the necessary interaction.
4. **Do you need to simulate state or realistic logic?** If so, consider a fake; only consider a spy if you need to run part of a real implementation.

When writing a test with a dummy, use a role-revealing variable name like `dummyGateway`, keep assertions focused on the outcome being tested, and only escalate to interaction testing when requirements genuinely call for it.

## 9. Self-check

Given the `register(email, gateway)` method from the opening example, identify the role of `gateway` in each case:

| Test scenario | Appropriate role | Explanation |
| --- | --- | --- |
| Pass `mock(NotificationGateway.class)`, call `register("invalid", gateway)`, only assert `INVALID_EMAIL` | **Dummy** | The gateway is not used on the rejection branch |
| Call `register("a@example.com", gateway)` then `verify(gateway).sendWelcome("a@example.com")` | **Mock** | The test observes the email-sending interaction |
| A dependency has `isAvailable()`, test sets `when(...).thenReturn(true)` to decide the branch | **Stub** | The code needs to read the configured answer |
| A fake gateway stores all sent emails in a `List<String>` for the test to inspect that list | **Fake** | Has simple implementation logic and state |

**Takeaway:** a dummy is the simplest test double in terms of responsibility: *present to satisfy the signature, but not participating in the behavior under test*. Choosing a dummy properly helps Java unit tests with Mockito stay focused on business outcomes, reduce unnecessary setup, and limit brittle interaction checks when implementations change.
