# Defining a Business Behavior and Expected Outcome

## 1. Where Should the First Test Start?

When starting to write Java unit tests with Mockito, it is easy to open with the question: "How should I call `mock()` or `when(...).thenReturn(...)`?". But Mockito is only a tool for **controlling dependencies**. The real task of a test is: **Given a specific input condition, what business behavior must the system execute and what outcome can we observe?**

A meaningful test needs to answer four questions:

1. **Behavior to guarantee:** Which business rule is being verified?
2. **System Under Test (SUT):** Which method or class is responsible for that behavior?
3. **Context and inputs:** What are the direct conditions and the data coming from dependencies?
4. **Expected outcome:** What return value, exception, state, or observable effect proves that the rule was executed?

For example, "test the `totalToPay()` method" is still vague. "If an order has not reached the free-shipping threshold and the shipping fee gateway quotes 30,000 VND, the total amount must equal the subtotal plus 30,000 VND" is a behavior that can be turned into a test.

In the **First Test** chapter of the test doubles and Mockito practice module, the goal here is to **choose and express a business expectation first**, and only then decide whether a stub, mock, matcher, or `verify(...)` is needed. This keeps tests focused on the class contract rather than becoming brittle when internal structure changes.

## 2. From Vague Requirements to Testable Rules

Consider a feature that calculates the total payment amount for a shopping cart. The initial requirement is often written as:

> "Calculate the total amount, applying the free-shipping policy."

To write tests, we need to refine this into concrete rules. Suppose the product has the following requirements:

- The item subtotal (`subtotalVnd`) **must be greater than 0**; the destination region code must not be blank.
- Orders with a subtotal of **500,000 VND or more** qualify for free shipping; there is no need to query the external shipping fee.
- If the subtotal is **below 500,000 VND**, the system queries `ShippingFeePort` to get the fee for the destination region.
- The shipping fee must be non-negative. The total to pay equals **subtotal + shipping fee**.

The numbers above are **hypothetical lesson rules**, not universal e-commerce regulations.

From there, we can build a behavior table before writing Java:

| Scenario | Subtotal | Region | Fee Returned by Dependency | Expected Outcome |
| --- | ---: | --- | ---: | --- |
| Below free-shipping threshold | 250,000 | HCM | 30,000 | Return 280,000 |
| Exactly at threshold | 500,000 | HCM | No call needed | Return 500,000 |
| Just below threshold | 499,999 | HCM | 1,000 | Return 500,999 |
| Invalid subtotal | 0 | HCM | No call needed | Throw `IllegalArgumentException` |
| Invalid shipping fee | 250,000 | HCM | -1 | Throw `IllegalStateException` |

**Note:** This table describes **multiple scenarios**, but each test should have one clear primary objective. We will pick the first row as the **first test**; the remaining rows represent controlled expansion.

## 3. Writing Expectations with Given – When – Then

A phrasing that is easy to discuss among developers, testers, and domain experts is **Given – When – Then**:

- **Given:** The subtotal is 250,000 VND, the destination region is `HCM`, and the shipping fee port returns 30,000 VND for that region.
- **When:** The user requests the total payment calculation.
- **Then:** The total to pay must be **280,000 VND**.

The expected calculation here is derived from the requirements, not by reading the implementation and copying its logic:

```text
Subtotal           = 250,000 VND
Shipping fee       =  30,000 VND
Total to pay       = 280,000 VND
```

If the expectation were obtained by calling the very method under test again, the test would lack an independent "source of truth" to detect defects.

### 3.1. Distinguishing Direct Inputs from Indirect Inputs

In this example:

| Data Kind | Example | Who Controls It? |
| --- | --- | --- |
| **Direct input** | `subtotalVnd = 250_000L`, `regionCode = "HCM"` | Passed into the SUT method by the test |
| **Indirect input** | `shippingFeePort.quoteFor("HCM")` returns `30_000L` | A dependency; controlled by the test using a stub |
| **Outcome to assert** | `280_000L` | Computed and returned by the SUT |

This is where Mockito is genuinely useful: instead of calling a real shipping-fee service over HTTP, the test uses a mock to **stub** the fee quote result. The SUT still executes its real business logic.

```mermaid
flowchart LR
    T[JUnit test] -->|"subtotal=250000, region=HCM"| S[CheckoutTotalService]
    S -->|"quoteFor(HCM)"| P[ShippingFeePort]
    P -.-> M[Mockito mock returns 30000]
    S -->|"280000"| A[assertEquals]
```

The **SUT** is `CheckoutTotalService`; `ShippingFeePort` is a collaborator. Do not mock `CheckoutTotalService` itself, because doing so would fail to test the real logic of the class being studied.

## 4. Designing the Class for Easy Test Creation

The example uses Java 17. Place the production source files in `src/main/java/com/example/checkout/`, with each `public` declaration in a file of the same name.

### 4.1. Shipping Fee Contract

```java
// ShippingFeePort.java
package com.example.checkout;

public interface ShippingFeePort {
    long quoteFor(String regionCode);
}
```

`ShippingFeePort` expresses the role needed by the total-calculation logic without locking tightly into a specific SDK or shipping provider. In the real application, an adapter can query an API; in unit tests, Mockito supplies scenario-specific return values.

There is no need to create interfaces for every data object or pure calculation function. The interface here has a clear reason: **isolating an external data source**.

### 4.2. The Class Under Test

```java
// CheckoutTotalService.java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutTotalService {
    private static final long FREE_SHIPPING_FROM_VND = 500_000L;

    private final ShippingFeePort shippingFeePort;

    public CheckoutTotalService(ShippingFeePort shippingFeePort) {
        this.shippingFeePort =
                Objects.requireNonNull(shippingFeePort, "shippingFeePort");
    }

    public long totalToPay(long subtotalVnd, String regionCode) {
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("Subtotal must be positive");
        }
        if (regionCode == null || regionCode.isBlank()) {
            throw new IllegalArgumentException("Region is required");
        }

        if (subtotalVnd >= FREE_SHIPPING_FROM_VND) {
            return subtotalVnd;
        }

        long shippingFeeVnd = shippingFeePort.quoteFor(regionCode);
        if (shippingFeeVnd < 0) {
            throw new IllegalStateException("Shipping fee cannot be negative");
        }

        return Math.addExact(subtotalVnd, shippingFeeVnd);
    }
}
```

A few notable design choices:

- **Constructor injection:** The test passes `ShippingFeePort` in; the SUT does not instantiate an HTTP client itself.
- **Explicit input preconditions:** A `0` value or blank region is rejected before calling the dependency.
- **Free-shipping boundary:** Uses `>= 500_000L`, so at exactly 500,000 VND there is no shipping charge.
- **Invalid data handling:** A negative fee raises an exception instead of nonsensically reducing the total.
- **Integer currency amounts:** Uses `long` in VND units so the lesson is not distracted by `double` rounding behavior. `Math.addExact` also detects integer overflow.

These details are one implementation that satisfies the stated contract, **not something to be used to self-define the test's expected outcome**. If internals later move to a policy class, the business outcome must remain the same.

## 5. Writing the First Test with Mockito and JUnit Jupiter

In a project with `junit-jupiter`, `mockito-core`, and `mockito-junit-jupiter` on the test classpath, create `src/test/java/com/example/checkout/CheckoutTotalServiceTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutTotalServiceTest {
    @Mock
    ShippingFeePort shippingFeePort;

    @Test
    void addsQuotedFeeWhenOrderIsBelowFreeShippingThreshold() {
        // Given: subtotal 250,000, fee for region HCM is 30,000.
        when(shippingFeePort.quoteFor("HCM")).thenReturn(30_000L);
        CheckoutTotalService service =
                new CheckoutTotalService(shippingFeePort);

        // When: calculate total payment.
        long actualTotal = service.totalToPay(250_000L, "HCM");

        // Then: total to pay must be exactly 280,000.
        assertEquals(280_000L, actualTotal);
    }
}
```

Re-reading the test from a business perspective:

1. **Test name** describes the case to guarantee; avoid generic names like `test1`.
2. **Arrange/Given:** `when(...).thenReturn(...)` sets up the **indirect input**, which is the shipping fee.
3. **Act/When:** Only calls the real logic under test via `service.totalToPay(...)`.
4. **Assert/Then:** `assertEquals(280_000L, actualTotal)` compares the actual result against the number determined from the requirements.

Mockito creates a **mock object**, but here we use it in a **stub role**: supplying a pre-arranged value. The test **does not need** `verify(shippingFeePort).quoteFor("HCM")` to prove the calculation is correct. If calling it exactly once is not a condition of the contract, adding an invocation-count assertion only couples the test more tightly to the implementation.

To run it, you can use `./gradlew test`, `.\gradlew.bat test` on Windows, or `mvn test` when JUnit Platform/Surefire is properly configured. This Markdown file illustrates the source code; execution needs to be performed in a Java project with the corresponding dependencies.

## 6. Expanding from One Behavior to Key Cases

After the first test, there is no need to write dozens of tests just to cover every line. Choose scenarios that have business meaning or are prone to bugs:

- **Exactly at threshold 500,000:** No fee is charged; per the requirement, the shipping port must not be called.
- **Just below threshold 499,999:** The shipping fee must still be added.
- **Subtotal equal to 0:** Rejected without interacting with the fee port.
- **Negative fee from dependency:** Invalid data must be detected instead of returning an incorrect total.

The following methods can be placed **inside the same `CheckoutTotalServiceTest`**, adding imports for `assertThrows` and `verifyNoInteractions` if not already present:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void freeShippingStartsAtExactlyFiveHundredThousand() {
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    long actualTotal = service.totalToPay(500_000L, "HCM");

    assertEquals(500_000L, actualTotal);
    verifyNoInteractions(shippingFeePort);
}

@Test
void shippingStillAppliesJustBelowThreshold() {
    when(shippingFeePort.quoteFor("HCM")).thenReturn(1_000L);
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    assertEquals(500_999L, service.totalToPay(499_999L, "HCM"));
}

@Test
void rejectsZeroSubtotalWithoutRequestingShippingFee() {
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    assertThrows(IllegalArgumentException.class,
            () -> service.totalToPay(0L, "HCM"));
    verifyNoInteractions(shippingFeePort);
}

@Test
void rejectsNegativeShippingFee() {
    when(shippingFeePort.quoteFor("HCM")).thenReturn(-1L);
    CheckoutTotalService service =
            new CheckoutTotalService(shippingFeePort);

    assertThrows(IllegalStateException.class,
            () -> service.totalToPay(250_000L, "HCM"));
}
```

**Note when copying into the file:** The two `import static ...` lines must stay with the import group at the top of the file; the `@Test` methods must reside **inside** the test class, not after the class's closing `}`. The snippets above are extensions of the complete test in section 5.

In the free-shipping test, `verifyNoInteractions(shippingFeePort)` makes sense **because the requirement explicitly states that the fee must not be queried on this branch**. If the requirement were only that the total remain unchanged and allowed querying the fee port for telemetry, verifying that interaction would be overly strict. This is the difference between **contract testing** and **testing an implementation step**.

## 7. Choosing the Right Thing to Observe: Output, Exception, or Interaction

A business behavior does not always have a return value. Choose the corresponding kind of check:

| Behavior Type | Example | Usually Appropriate Assertion |
| --- | --- | --- |
| Returns a computed result | Total amount 280,000 | `assertEquals(expected, actual)` |
| Rejects invalid input | Subtotal equal to 0 | `assertThrows(IllegalArgumentException.class, ...)` |
| No side effects when rejected | Does not call fee port on invalid subtotal | `verifyNoInteractions(...)`, if required |
| Must send a request to an external port | Sends confirmation email to the right recipient | `verify(...)` or `ArgumentCaptor` to inspect the payload |
| Fetches data from a collaborator | Fee for region HCM is 30,000 | Stub with `when(...).thenReturn(...)` then assert SUT behavior |

`ArgumentCaptor` is especially useful when the outgoing payload is a complex object, such as `PaymentRequest`. However, **do not use `ArgumentCaptor` just because the API exists**. For a calculation where callers only care about the result, checking the output is usually easier to understand and less affected by refactoring.

Do not confuse test double roles:

- **Stub:** Configures responses so the SUT passes through a scenario; in the example, the shipping fee `30_000L`.
- **Mock:** Emphasizes verifying that expected interactions occurred.
- **Fake:** A simple yet working implementation, such as an in-memory repository.
- **Spy:** Tracks/records calls; a Mockito spy can also invoke real methods, so caution is needed regarding side effects.

An object created with `Mockito.mock(...)` can be used as a **stub** or to **verify interactions** depending on the test's purpose; the role type is not determined solely by the factory method name.

## 8. Common Mistakes When Defining Expected Outcomes

### 8.1. Checking Something That Does Not Prove the Business Rule

```java
CheckoutTotalService service = new CheckoutTotalService(shippingFeePort);
assertNotNull(service); // Only proves the object can be constructed.
```

The test above does not verify the total amount. Likewise, `verify(shippingFeePort).quoteFor("HCM")` without asserting the total will miss an addition bug.

### 8.2. Using the SUT's Own Output as the Expectation

```java
long expected = service.totalToPay(250_000L, "HCM");
long actual = service.totalToPay(250_000L, "HCM");
assertEquals(expected, actual); // Both can be wrong and still pass.
```

The expectation must come from the clarified rule: `250_000 + 30_000 = 280_000`, not from two invocations of the same algorithm.

### 8.3. Forgetting to Stub While the Test Still Passes Due to Default Values

On an unstubbed mock, a method returning `long` typically yields `0L`. If a test only checks a free-shipping order or a zero-fee case, forgetting `when(...)` can go unnoticed. When testing the **fee-charging** branch, pick a non-zero fee like `30_000L` so the test distinguishes between "properly using the quoted fee" and "falling back to default 0".

### 8.4. Bundling Multiple Behaviors Under One Vague Test Name

If one test checks discounts, fee addition, saving the order, sending email, retries, and network error handling, it becomes hard to tell which contract broke when it fails. A good first test should have **one primary goal**, enough data to reproduce, and one clear expected outcome. Independent requirements can be split into separate tests.

### 8.5. Mocking Everything and Verifying Every Call

There is no need to mock value objects, simple arithmetic, or the class we actually want to test. There is no need for `verifyNoMoreInteractions(...)` in every test just because Mockito supports it. Tests tightly bound to internal call order or counts often break during refactoring even while the business outcome remains correct.

### 8.6. Only Checking "No Exception Thrown"

A method that does not fail can still return the wrong total. For calculation problems, `assertEquals` on a concrete result is much stronger evidence than merely running the method and seeing no exception thrown.

## 9. Test Design Workflow Before Writing Mockito

1. **Write a rule sentence:** For example, "orders under 500,000 VND must add the shipping fee quoted for the destination region."
2. **Choose a concrete dataset:** `subtotal=250_000`, `region="HCM"`, `shippingFee=30_000`.
3. **Calculate the outcome independently:** `expectedTotal=280_000`.
4. **Select the SUT and boundary:** Test `CheckoutTotalService`; double `ShippingFeePort`, never double the SUT itself.
5. **Write Given – When – Then:** State the inputs, action, and observable outcome.
6. **Translate to Arrange – Act – Assert:** Use Mockito only to supply indirect data, call the real method, and assert the result.
7. **Add key boundaries:** Test right at the threshold, just below the threshold, invalid inputs, and abnormal values from the dependency.
8. **Review for brittleness:** Remove any `verify`/`when` that does not serve the declared rule.

## 10. Self-Check Exercises

**Exercise A — From requirement to test cases.** A delivery fee calculation service has the policy: orders from 300,000 VND get free shipping; lower orders use the partner-quoted fee. Write three Given – When – Then statements with subtotals of 299,999, 300,000, and 300,001 respectively. For the 299,999 case, assume the partner quotes 15,000; the expected result is **314,999**. For the other two cases, the result equals the subtotal.

**Exercise B — Identifying the Mockito boundary.** A `RegistrationService` takes `UserRepository` and `EmailSender`: when the email already exists, the service rejects registration and sends no email. Identify the direct inputs, the value to stub from the repository, the expected exception or outcome, and which interaction needs to be verified **if the requirement explicitly forbids sending an email**.

**Exercise C — Spotting a weak test.** A test only writes `verify(shippingFeePort).quoteFor("HCM")` without checking the total amount. Can it catch a bug where the SUT adds the shipping fee twice? Fix it with an assertion based on business data.

**Exercise D — Testing an unmistakable difference.** Try changing `thenReturn(30_000L)` to `thenReturn(31_000L)` while keeping `assertEquals(280_000L, ...)`. The test must fail; then restore the stub. This is a simple way to see that the assertion is genuinely sensitive to the calculated result.

### Pre-Completion Checklist

- [ ] Can describe the test with a clear Given – When – Then statement.
- [ ] Expected outcome is calculated from requirements, not taken from the implementation itself.
- [ ] Direct inputs are distinguished from indirect data coming from dependencies.
- [ ] Mockito replaces only the dependencies that need isolation, while the SUT runs real code.
- [ ] Assertions verify outputs/exceptions/side effects that carry genuine business meaning.
- [ ] Interaction verifications only check what the contract demands.
- [ ] Error-prone boundaries (at threshold, just below threshold, invalid data) have been considered.

**Key takeaway:** A good unit test starts with **an expressible business behavior and a concrete expected outcome**. Test doubles and Mockito simply help set up the conditions so that behavior can be verified in isolation. When expectations do not depend on implementation details, tests both catch real defects and remain resilient through refactoring.
