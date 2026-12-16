# Distinguishing Framework Assertions from the Java `assert` Keyword

A tester writes a test for a fee-calculation function and wants to verify the result equals 125,000 VND. In the test, they write the Java statement `assert actual == 125_000;`. The test runs locally and passes. Yet on the pipeline, a fee-calculation bug appears while the test still passes. The reason is that Java can disable `assert` statements at runtime unless assertions are explicitly enabled. When disabled, the conditional expression is not evaluated and the test performs none of the checks the author thought they had written.

In the same project, the JUnit library provides methods such as `assertEquals`, `assertTrue`, and `assertThrows`. Those methods are testing framework assertions. They are invoked whenever the test runs and report failure if conditions are unmet. They do not depend on JVM flags enabling Java assertions.

The two constructs share similar names yet belong to two different mechanisms. **The `assert` keyword is a Java language construct that can be disabled at runtime. Framework assertions are testing APIs invoked inside tests to compare actual against expected and report results.** Confusing the two mechanisms can yield tests that check nothing while still reporting pass.

This lesson belongs to the **Assertions and Observation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It focuses on differences in syntax, execution timing, purpose, and failure reporting; using Java assertions to check internal invariants; using JUnit assertions to verify behavior; and ensuring tests actually run the required checks.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain assertions in testing and distinguish the assertion concept from concrete mechanisms.
2. Identify Java's `assert` keyword and framework assertion APIs like JUnit.
3. Describe when Java assertions execute, when they are skipped, and how to enable them via JVM options.
4. Use Java assertions to check internal invariants in application code when appropriate.
5. Use JUnit assertions to verify expected results, exceptions, multiple conditions, and values with tolerances.
6. Avoid using Java `assert` to validate inputs or replace framework assertions in tests.
7. Choose error messages and evidence clear enough to diagnose failed assertions.
8. Distinguish assertion failures, unexpected exceptions, and unexecuted tests.
9. Review test execution configurations to spot disabled Java assertions or unexecuted test frameworks.

## 2. What Is an Assertion in Testing?

An **assertion** is an evaluable statement asserting that a condition must be true at a point in a program or test. If the condition is false, the assertion signals that an assumption or expected result has been violated.

Examples:

- Order total must equal expected total.
- Unauthenticated users must not receive an access token.
- After successful payment, a booking must be in `CONFIRMED` status.
- A parsing function must reject invalid date formats.
- Duplicate callbacks must not create additional logical transactions.

Assertions turn test objectives into evaluable conditions. A test containing action steps without checking outcomes may prove only that the program walked through those steps, not that behavior is right.

### 2.1. Assertions and Expected Results

The expected result is the outcome or behavior anticipated from the test basis. An assertion is the check comparing the actual result against the expected result or a property.

Example:

| Component | Content |
|---|---|
| Test objective | Verify discount codes do not discount shipping fees |
| Test data | Subtotal 800,000 VND, shipping fee 30,000 VND, 10% item discount |
| Expected result | 80,000 VND discount, total 750,000 VND |
| Actual result | Application returns total 747,000 VND |
| Assertion | Check actual total equals 750,000 VND |
| Result | Assertion fails because actual differs from expected |

Expectations must rest on requirements, business rules, API contracts, or trustworthy oracles. Assertions merely execute comparisons; they do not make expectations right on their own.

### 2.2. Assertions Are Not Logs

Logs record events or data for observation and investigation. Assertions decide whether a condition is satisfied.

Examples:

- Log: `payment status=DECLINED`.
- Assertion: checkout result must be `PAYMENT_FAILED`.
- Log: `session created for user 123`.
- Assertion: no session may be created when an account is locked.

A test with logs and no assertions can finish without catching discrepancies. Conversely, an assertion may fail without logs or context, making root-cause analysis hard. Good tests pair targeted checks with sufficient evidence.

## 3. Two Different Mechanisms: Java `assert` and Framework Assertions

Java includes the `assert` keyword in the language. Testing frameworks like JUnit provide dedicated assertion methods. Both can cause a program to fail when a condition is false, yet their operation and intent differ.

| Criterion | Java `assert` Keyword | Framework Assertions |
|---|---|---|
| Nature | Java language construct | Testing API/library |
| Syntax | `assert condition;` | `assertEquals(expected, actual);` |
| Primary purpose | Check internal assumptions/invariants in code | Check test outcomes against expected values or properties |
| Can JVM flags disable it? | Yes | Independent of Java assertion flags |
| When condition is false | Throws `AssertionError` if assertions enabled | Throws framework assertion error; runner marks test failed |
| Diagnostics | Detail usually supplied manually | Usually provides expected, actual, and message overloads |
| Typical placement | Application code checking internal invariants | Test methods |
| Use for validating external input? | No | Can verify inputs in tests; application validation needs explicit business logic |

### 3.1. Identifying by Syntax

Java language assertion:

~~~java
assert total >= 0 : "total must not be negative";
~~~

Framework assertion with JUnit:

~~~java
assertEquals(125_000, actualTotal);
assertTrue(order.isConfirmed());
assertNotNull(response.getBody());
~~~

In the first example, `assert` is a Java keyword. In the later examples, `assertEquals`, `assertTrue`, and `assertNotNull` are methods imported from a testing library.

### 3.2. Similar Names Do Not Mean the Same Mechanism

A test method might contain both forms:

~~~java
@Test
void calculatesTotal() {
    int actual = calculator.total(100_000, 25_000);

    assert actual >= 0;
    assertEquals(125_000, actual);
}
~~~

Here, `assert actual >= 0` can be skipped by the JVM if Java assertions are not enabled. `assertEquals` remains a JUnit call and runs whenever the test method executes. In normal tests, use framework assertion APIs for checks to avoid depending on JVM configuration.

## 4. How Does the Java `assert` Keyword Work?

Java supports two forms of assertion statements:

~~~java
assert condition;
assert condition : detailExpression;
~~~

`condition` must be a boolean expression. The second form supplies an expression producing detail information when the condition is false.

### 4.1. When the Condition Is True

If Java assertions are enabled and `condition` evaluates to `true`, execution continues past the `assert` statement. `detailExpression`, if present, does not need to be evaluated.

### 4.2. When the Condition Is False

If Java assertions are enabled and `condition` evaluates to `false`, the JVM throws `AssertionError`. If `detailExpression` exists, its value becomes the detail message for the error.

~~~java
int remainingSeats = inventory.remaining("TRIP-01");
assert remainingSeats >= 0 : "remaining seats became negative";
~~~

If `remainingSeats` is negative, an internal invariant is violated and `AssertionError` is thrown.

### 4.3. When Java Assertions Are Disabled

When assertions are disabled, `assert` statements perform no checks. Neither `condition` nor `detailExpression` is evaluated.

This is the critical pitfall of using Java `assert` in tests: a test can run to completion without evaluating any condition written with this keyword.

Example:

~~~java
int actual = calculator.total(100_000, 25_000);
assert actual == 125_000;
System.out.println("test method continued");
~~~

When Java assertions are disabled, the `assert` line is skipped. The print statement still runs even when `actual` is wrong.

### 4.4. Enabling Java Assertions

The JVM provides `-ea` or `-enableassertions` to enable assertions at runtime:

~~~bash
java -ea -cp target/classes com.example.Main
~~~

You can enable them for a specific package or class:

~~~bash
java -ea:com.example.service... -cp target/classes com.example.Main
java -ea:com.example.service.OrderService -cp target/classes com.example.Main
~~~

The `-da` or `-disableassertions` flag disables assertions per scope. Without explicit enabling, Java assertions are disabled by default for application code.

Enabling/disabling applies per class loader and specified scope. When diagnosing, inspect the exact JVM command used by the pipeline or execution environment rather than checking only IDE settings.

### 4.5. Enabling Assertions Does Not Turn Java `assert` into a JUnit Assertion

Even when a pipeline uses `-ea`, Java `assert` remains a language construct lacking full framework comparison and diagnostic APIs. It does not create test methods, register tests with JUnit, or replace framework lifecycles.

`-ea` only enables execution of Java `assert` statements within scope. It is not required for JUnit's `assertEquals` to function.

## 5. How Do Testing Framework Assertions Work?

Testing frameworks provide APIs to express pass/fail conditions in tests. When a test method runs under a test runner, assertion methods evaluate actual results against expected values or properties. If unmet, the framework throws an assertion failure and the runner marks the test failed.

JUnit Jupiter example:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void addsShippingFeeAfterDiscount() {
        PriceCalculator calculator = new PriceCalculator();

        int actual = calculator.total(800_000, 30_000, 10);

        assertEquals(750_000, actual,
                "shipping fee must not be discounted");
    }
}
~~~

When `actual` does not equal `750_000`, JUnit reports an assertion failure with expected, actual, and the message. The check still executes even when the JVM has Java assertions disabled.

### 5.1. Framework Assertions Run Only When Tests Execute

Assertion APIs do not guarantee a test ran. If a test class is not discovered, a test is disabled, tags/filters exclude it from the suite, or the pipeline invokes the wrong task, assertions are never called.

Distinguish therefore:

- Java `assert` disabled in the JVM.
- Framework assertions never called because the test method did not run.
- Framework assertions called and passing.
- Framework assertions called and failing.
- Test throwing an unexpected exception before reaching assertions.

A "0 tests found" report is not a passing test run.

### 5.2. Framework Assertions Provide Diagnostic Information

APIs typically supply:

- Expected and actual values.
- Custom messages.
- Collection, object, or exception comparisons.
- Assertion grouping.
- Message suppliers evaluated only on failure.
- Matchers or fluent assertions depending on the library.

Good diagnostic information identifies which condition failed and which data was involved.

## 6. Common Assertion APIs in JUnit

Examples here use JUnit Jupiter. API names and overloads vary across frameworks, while verification goals remain similar.

### 6.1. Comparing Expected and Actual

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

assertEquals(125_000, actualTotal);
assertEquals("CONFIRMED", order.getStatus());
assertEquals(expectedItems, actualItems);
~~~

For comparison assertions, JUnit's convention puts `expected` first and `actual` second. Using the right argument order keeps failure messages readable.

### 6.2. Checking Booleans

~~~java
assertTrue(order.isConfirmed());
assertFalse(order.isCancelled());
~~~

Where possible, specific assertions such as `assertEquals("CONFIRMED", status)` yield better diagnostics than generic booleans.

### 6.3. Checking Null

~~~java
assertNotNull(response.getBody());
assertNull(payment.getFailureReason());
~~~

Checking only not-null does not prove an object holds valid content. When required by the objective, inspect key fields as well.

### 6.4. Checking Exceptions

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

assertThrows(
    IllegalArgumentException.class,
    () -> calculator.total(-1, 100)
);
~~~

`assertThrows` verifies the action throws an exception of the expected type. If you need to verify the exception's message or attributes:

~~~java
var exception = assertThrows(
    IllegalArgumentException.class,
    () -> calculator.total(-1, 100)
);

assertEquals("amount must be non-negative", exception.getMessage());
~~~

Expected exceptions must match the contract. Avoid asserting only that "some exception occurred" when a specific error is required.

### 6.5. Checking Multiple Conditions with `assertAll`

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

assertAll("confirmed order",
    () -> assertEquals("CONFIRMED", order.getStatus()),
    () -> assertNotNull(order.getConfirmationCode()),
    () -> assertEquals(750_000, order.getTotal())
);
~~~

JUnit Jupiter's `assertAll` executes all grouped assertions and reports any failures after the group finishes. This is helpful when multiple conditions jointly describe one state or objective. Do not lump unrelated independent checks together just to run them at once.

### 6.6. Comparing Floating-Point Numbers

Floating-point numbers can carry representation error. Use an appropriate tolerance/delta:

~~~java
assertEquals(0.3, calculator.add(0.1, 0.2), 0.000001);
~~~

Do not pick a delta so wide that tests ignore meaningful discrepancies. For currency, prefer decimal types or integer minor units per business rules instead of `double`.

### 6.7. Checking Collections

~~~java
assertEquals(List.of("A12", "A13"), availableSeats);
assertTrue(availableSeats.contains("A12"));
assertEquals(2, availableSeats.size());
~~~

If ordering is not part of the contract, comparing two lists directly can be overly strict. Convert to sets or verify contents per the semantics you need to protect. Do not ignore ordering if it is part of the requirement.

### 6.8. Error Messages and Message Suppliers

~~~java
assertEquals(
    expectedTotal,
    actualTotal,
    () -> "orderId=" + orderId + ", coupon=" + couponCode
);
~~~

Message suppliers construct messages only when an assertion fails, useful when building context is expensive. Messages should include context to locate test data and run details without exposing passwords, tokens, or sensitive data.

## 7. Using Java `assert` in Application Code

Java `assert` serves a distinct purpose: checking internal assumptions or invariants that developers expect always to hold at a point in the program.

### 7.1. Checking Internal Invariants

Example of an internal data structure maintaining a non-negative count:

~~~java
class SeatCounter {
    private int remaining;

    void releaseOne() {
        remaining++;
        assert remaining >= 0 : "remaining must not be negative";
    }
}
~~~

This example merely illustrates syntax. Invariants must sit where state has been updated and the condition is meaningful. If negative state can occur due to invalid external input, use explicit validation and business handling—not `assert`.

### 7.2. Checking Assumptions About Internal State

An internal algorithm may assume a prior branch already checked a condition:

~~~java
void finalizePayment(Payment payment) {
    // Caller must have verified that payment is approved.
    assert payment.status() == PaymentStatus.APPROVED;

    // Continue with internal finalization.
}
~~~

If state is wrong, a defect may exist in the internal call flow. However, if a method is called via a public API or can receive bad external state, validate explicitly and return appropriate errors.

### 7.3. Do Not Use Java `assert` to Validate Inputs

Do not write:

~~~java
public void transfer(Account source, Account target, long amount) {
    assert amount > 0;
    assert source != null;
    // Transfer money.
}
~~~

If assertions are disabled, these conditions are never checked. The method could proceed with a negative amount or null source and corrupt data.

Use explicit validation:

~~~java
public void transfer(Account source, Account target, long amount) {
    if (source == null || target == null) {
        throw new IllegalArgumentException("accounts are required");
    }
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    // Transfer money.
}
~~~

Explicit validation always runs and forms part of the contract with callers. Depending on design, the application may return validation errors, exceptions, or appropriate responses.

### 7.4. Do Not Use Java `assert` for Normal Operating Conditions

The following scenarios generally require business-logic handling:

- User enters a wrong password.
- Insufficient balance.
- Expired promo code.
- Out-of-stock resource.
- Request missing required fields.
- Unauthorized user.

These are expected operating conditions, not internal invariants a developer can assume always hold.

### 7.5. Avoid Side Effects Inside `assert` Expressions

Do not write:

~~~java
assert repository.save(order);
~~~

If Java assertions are disabled, `save` is never called. Side effects embedded inside the expression get skipped.

Separate action from check:

~~~java
boolean saved = repository.save(order);
assert saved : "order should be saved";
~~~

If persistence is required behavior being verified in a test, use a framework assertion:

~~~java
boolean saved = repository.save(order);
assertTrue(saved, "order should be saved");
~~~

General rule: never place state-mutating actions, network calls, database writes, or data creation inside Java `assert` expressions.

## 8. Why Are Framework Assertions Better Suited for Tests?

### 8.1. Independent of JVM Assertion Flags

JUnit assertion APIs are invoked as regular Java methods. Whenever a test method runs, assertion methods run without needing `-ea`.

### 8.2. Clear Expected and Actual

APIs like `assertEquals(expected, actual)` express the comparison directly. Runners can display expected and actual separately in reports.

### 8.3. Rich Specialized Checks

Frameworks typically offer assertions for:

- Equality and inequality.
- Booleans.
- Nulls.
- Exceptions.
- Timeouts.
- Iterables/collections.
- Grouped assertions.
- Extended data types and matchers.

### 8.4. Integration with Test Runners

Runners link assertion failures to test methods, stack traces, durations, and reports. CI tools aggregate pass/fail/skip counts and tie them to build results.

### 8.5. Easy to Extend and Standardize

Teams can build reusable domain assertion helpers:

~~~java
static void assertConfirmedBooking(Booking booking) {
    assertAll("confirmed booking",
        () -> assertEquals(BookingStatus.CONFIRMED, booking.status()),
        () -> assertNotNull(booking.ticketId()),
        () -> assertNotNull(booking.confirmedAt())
    );
}
~~~

Helpers should group domain-meaningful conditions, give clear messages, and avoid hiding too much detail in ways that obscure tests.

## 9. Distinguishing Assertion Failures, Exceptions, and Unexecuted Tests

When a test does not produce the expected outcome, classify it accurately.

| Situation | Meaning | Example |
|---|---|---|
| Assertion failure | A checked condition evaluated false | Expected total 125,000, actual 120,000 |
| Unexpected exception | Code threw an unforeseen exception before/after assertions | `NullPointerException` inside service |
| Test setup failure | Environment/data could not be prepared | Database container failed to start |
| Test skipped/disabled | Test discovered but not executed | Disabled annotation or skip condition |
| Test not discovered | Runner did not find the test | Wrong naming/configuration or task |
| Java assert disabled | Java `assert` statement skipped | Missing JVM `-ea` option |

These situations require different actions. Do not alter expected values to make tests pass when the real cause is a setup failure; do not report pass when tests were skipped; do not treat skipped Java assertions as evidence.

### 9.1. Java `AssertionError` and Framework Failures

When Java assertions are enabled and a condition fails, the JVM throws `AssertionError`. JUnit and other frameworks catch assertion errors and mark tests failed. JUnit Jupiter uses JUnit/OpenTest4J assertion failure types to supply expected/actual details.

`AssertionError` is a subclass of `Error`, not `Exception`. Therefore, `catch (Exception e)` does not catch it. Never catch or swallow `AssertionError` in tests to let execution continue as if passing.

### 9.2. Do Not Catch Assertion Errors to Mask Failures

Avoid:

~~~java
try {
    assertEquals(expected, actual);
} catch (Throwable ignored) {
    // Continue.
}
~~~

This hides failures and produces false reports. To test expected exceptions, use `assertThrows` to catch only the expected behavior.

## 10. Complete Example: Same Test with Both Assertion Types

Suppose a total calculation function returns subtotal minus discount plus shipping fee. Expected is computed from approved rules:

~~~text
item amount   = 800000
discount      = 80000
shipping fee  = 30000
expected total = 750000
~~~

### 10.1. Inappropriate Approach in a Test

~~~java
@Test
void calculatesTotal() {
    int actual = calculator.total(800_000, 30_000, 10);
    assert actual == 750_000;
}
~~~

This test relies on Java assertions. If the JVM disables assertions, the condition is never evaluated and the test can pass even when `actual` is wrong.

### 10.2. Approach with JUnit

~~~java
@Test
void calculatesTotal() {
    int actual = calculator.total(800_000, 30_000, 10);

    assertEquals(
        750_000,
        actual,
        "shipping fee must not be discounted"
    );
}
~~~

JUnit assertions always execute when the test method runs. If `actual` is wrong, the test fails with expected, actual, and message.

### 10.3. Using Java `assert` for Internal Invariants, JUnit for Expectations

Inside application code, an internal invariant can be checked using Java `assert`:

~~~java
int total = itemAmount - discount + shippingFee;
assert total >= 0 : "calculated total must be non-negative";
return total;
~~~

In tests, use JUnit to verify the outcome:

~~~java
int actual = calculator.total(800_000, 30_000, 10);
assertEquals(750_000, actual);
~~~

Both mechanisms can coexist because they serve different purposes: Java `assert` checks internal assumptions; JUnit assertions verify test outcomes.

## 11. Quality Assertions

Assertions must verify meaningful conditions, be specific enough, and support diagnosis.

### 11.1. Assertions Must Stay Aligned with Objectives

If the objective is "locked customers cannot log in," primary assertions might check:

- Response is rejected per contract.
- No access/refresh token is issued.
- No new session is created.
- Account remains in `LOCKED` status.

There is no need to assert button color or internal helper call order if those are outside the objective.

### 11.2. Verify Both State and Side Effects

An error response does not prove the system refrained from creating backend transactions. For high-risk flows, check state and side effects too:

- No payment transaction created.
- No ticket issued.
- No confirmation success email sent.
- Inventory unchanged.

Choose observations verifiable via trustworthy data or contracts.

### 11.3. Avoid Overly Weak Assertions

Weak assertion:

~~~java
assertTrue(response != null);
~~~

If the goal is verifying payment rejection, checking not-null is insufficient. Status, error code, order status, and side effects may be required.

### 11.4. Avoid Overly Strict Assertions

Overly strict assertions lock tests to details outside the contract:

- Comparing full JSON when certain ID/timestamp fields may vary.
- Checking collection ordering when the API guarantees no order.
- Checking exact unpublished internal messages.
- Asserting private helper call counts.

Compare fields and semantics belonging to the objective. Normalize unstable values only when allowed by contract; do not omit important fields just to make tests pass.

### 11.5. One Objective Can Have Multiple Assertions

Do not restrict every test to a single assertion. A test case has one primary objective and may require several related assertions to prove:

- Return value.
- Persisted state.
- Required side effects.
- Prohibited side effects.

If assertions check independent objectives, consider splitting tests for easier diagnosis.

## 12. Assertions for Invariants and Properties

Not every assertion compares against a single fixed value. Some check invariants or relationships across values.

### 12.1. Invariants

An invariant is a condition that must always hold within a state scope:

- Remaining seats are non-negative.
- A booking cannot hold two active tickets for the same seat/trip.
- Total allocated quantity does not exceed total supply.
- One logical transaction with an idempotency key is recorded once.

Java `assert` can catch internal invariant violations when assertions are enabled; in tests, use framework assertions to verify invariants on outcomes.

### 12.2. Property-Based Assertions

A property can be verified across multiple inputs:

~~~java
@ParameterizedTest
@ValueSource(ints = {0, 1, 10, 99})
void discountNeverExceedsCap(int itemAmount) {
    int discount = calculator.discount(itemAmount);

    assertTrue(discount >= 0);
    assertTrue(discount <= 100_000);
    assertTrue(discount <= itemAmount);
}
~~~

This example uses a JUnit parameterized test. For broad domains, combine with property-based frameworks to generate inputs. Properties must stem from business and mathematical rules.

### 12.3. Metamorphic Relations

When exact outputs for individual inputs are hard to calculate, verify relationships across runs:

- If shipping fee rises by 1,000 VND with no fee-discount rule, total must rise by 1,000 VND.
- If quantity increases under non-negative pricing and no tiered discount, total does not decrease.
- If the same idempotency key and request are resent, no additional logical transaction is created.

Assertions must verify specified relationships; never assume an "obvious" property if business rules include exceptions.

## 13. Assertions in Asynchronous Tests

With asynchronous processing, assertions can execute before the system finishes its work.

For instance, after publishing an event, a worker needs time to update booking status. Checking immediately can trigger false failures.

### 13.1. Avoid Arbitrary Fixed Sleeps

~~~java
Thread.sleep(5000);
assertEquals("CONFIRMED", repository.get(orderId).status());
~~~

Fixed sleeps slow tests down while remaining brittle: the system might finish earlier or take longer than 5 seconds.

### 13.2. Wait on Conditions with Bounded Timeouts

Use polling or condition-waiting libraries:

~~~java
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() ->
           assertEquals(
               "CONFIRMED",
               repository.get(orderId).status()
           )
       );
~~~

This uses Awaitility-style APIs. Choose appropriate timeouts, sensible polling intervals, and reliable observation conditions. On timeout, reports should capture final state, correlation ID, and relevant logs.

### 13.3. Do Not Retry Assertions to Mask Failures

Waiting conditionally is valid for systems designed asynchronously. Retrying a synchronous assertion merely to let a flaky test occasionally pass can hide race conditions or defects. Distinguish legitimate completion delays from unstable behavior.

## 14. Configuring and Verifying the Test Runner

Test assertions carry value only when test methods actually run and results are reported accurately.

### 14.1. Verify Tests Are Discovered

- Check test classes carry the right annotations.
- Check naming conventions and test source sets.
- Verify CI tasks execute the intended suite.
- Check whether tags, filters, or profiles exclude tests.
- Inspect counts of tests found, started, skipped, and failed.

### 14.2. Verify Java Assertions When Application Code Uses Them

If application code contains Java `assert` statements:

- Inspect JVM commands in IDE, Maven/Gradle, or runtime.
- Verify `-ea` is passed to the exact process.
- With forked test JVMs, verify fork process configuration.
- Do not infer CI enables assertions just because your IDE does.
- You may write a small configuration check in an appropriate environment to verify the flag, without using it to replace framework assertions in tests.

### 14.3. `-ea` Is Not Required for JUnit Assertions

JUnit's `assertEquals`, `assertTrue`, `assertThrows`, and other assertion APIs do not need `-ea`. If JUnit tests pass without `-ea`, that is normal behavior.

If a test passes only when `-ea` is enabled, look for Java `assert` statements inside the test or application code. Assess whether they should be JUnit assertions or runtime-checked internal invariants.

## 15. Common Mistakes When Writing Assertions

| Mistake | Consequence | How to Improve |
|---|---|---|
| Using Java `assert` instead of JUnit assertions | May be skipped when JVM disables assertions | Use framework assertion APIs in tests |
| Using Java `assert` to validate inputs | Validation may not run | Use explicit checks and handle per contract |
| Putting side effects inside `assert` expressions | Action may be skipped | Separate actions from assertions |
| Checking only that an object is non-null | Misses wrong content or state | Verify fields tied to the objective |
| Deriving expected from actual | Test confirms the product's bug | Use an independent oracle |
| Vague failure messages | Hard to locate data and cause | Include test ID, safe inputs, and context |
| Coupling assertions tightly to implementation | Refactors cause false failures | Verify behavior/contract |
| Overly broad or weak assertions | Tests pass despite wrong behavior | Verify concrete expected outcomes |
| Swallowing `AssertionError` | Hides test failures | Let the runner catch failures or use `assertThrows` purposefully |
| Undiscovered tests | No assertions execute | Inspect reports and runner configuration |
| Fixed sleeps in async tests | Slow and flaky tests | Wait on conditions with bounded timeouts |
| Omitting side-effect checks | Right response with wrong data | Observe important states and effects |

## 16. Practice Exercises

### Exercise 1 — Identify the Two Assertion Types

Classify these two lines:

~~~java
assert total >= 0;
assertEquals(125_000, total);
~~~

**Answer:** The first line is a Java language assertion. The second line is a testing framework assertion API such as JUnit.

### Exercise 2 — Why Did the Test Still Pass?

A test uses Java `assert actual == expected;` and passes on CI even though `actual` is wrong. Explain the likely cause and how to fix it.

**Answer:** The JVM may not have Java assertions enabled, causing the check to be skipped. Use the framework's `assertEquals(expected, actual)` inside the test.

### Exercise 3 — Choosing Validation

An API receives `amount` from a client and requires `amount` to be positive. Should Java `assert` be used to check this?

**Answer:** No. This is external input and a business rule that must always execute. Use explicit validation and return an error or throw an exception per contract.

### Exercise 4 — Expected and Actual

A test expects total `750,000` VND while actual is `747,000` VND. Write a JUnit assertion with a diagnostic message.

**Hint:**

~~~java
assertEquals(
    750_000,
    actualTotal,
    () -> "orderId=" + orderId + ", coupon=" + couponCode
);
~~~

### Exercise 5 — Checking Exceptions

A date parser must throw `IllegalArgumentException` on bad input. Write an appropriate assertion.

**Hint:**

~~~java
var error = assertThrows(
    IllegalArgumentException.class,
    () -> parser.parse("not-a-date")
);
assertEquals("invalid date", error.getMessage());
~~~

Exact message must match the parser's contract.

### Exercise 6 — Spotting Side Effects in `assert`

What is wrong with this code?

~~~java
assert repository.save(order);
~~~

**Answer:** If Java assertions are disabled, `repository.save` is never called. Separate the `save` call and use a framework assertion in tests or handle the result explicitly in application code.

### Exercise 7 — Weak Assertions

A payment test only checks that the response is non-null. Suggest additional assertions to verify payment rejection.

**Hint:** status/error code per contract, order is not `CONFIRMED`, no successful payment transaction created, no ticket issued, and no confirmation success email sent.

### Exercise 8 — Asynchronous Testing

A worker updates a booking after receiving an event. Why might a 5-second sleep be unreliable? Suggest an alternative.

**Hint:** Processing duration varies by load and environment. Use conditional polling/waiting with a bounded timeout, and capture final state and logs if timeout occurs.

### Exercise 9 — Checking the Test Runner

A pipeline reports build success while the test report reads `0 tests found`. Can you conclude tests passed?

**Answer:** No. Tests were never discovered or executed. Fix runner/source-set/filter configuration and verify the number of tests executed.

## 17. Assertion Review Checklist

- [ ] Does each test have assertions tied to its objective and expected results?
- [ ] Do tests use framework assertion APIs for checks inside test methods?
- [ ] Is Java `assert` avoided as the sole check in tests?
- [ ] Are expected values grounded in requirements, contracts, or independent oracles?
- [ ] Are expected and actual passed in the framework's required order?
- [ ] Do assertions verify sufficient important states and side effects?
- [ ] Are assertions neither too weak nor coupled too tightly to implementation details?
- [ ] Do messages provide useful context without leaking secrets or sensitive data?
- [ ] Are exceptions verified using appropriate APIs like `assertThrows`?
- [ ] Are multiple assertions grouped when serving one objective?
- [ ] Do float comparisons use appropriate tolerances, and does currency use suitable numeric types?
- [ ] Do async tests wait on conditions with bounded timeouts?
- [ ] Are Java `assert` expressions free of side effects?
- [ ] Is catching/swallowing `AssertionError` to fake passing tests avoided?
- [ ] Does the test runner genuinely discover and execute tests?
- [ ] If application code uses Java assertions, is JVM configuration verified separately?
- [ ] Do integration/contract tests cover behaviors that test doubles cannot prove?

## 18. Key Takeaways

**Java's `assert` keyword and testing framework assertion APIs are two distinct mechanisms.** Java's `assert condition` can be disabled at runtime, and when disabled its check expression is not evaluated. JUnit assertions like `assertEquals`, `assertTrue`, and `assertThrows` are API calls executed whenever a test method runs, without needing Java assertions enabled.

Use Java assertions for internal invariants developers expect always to hold—never to validate external inputs or hold side effects. In tests, prefer framework assertion APIs to compare expected/actual values, verify exceptions, and check critical states and effects with clear diagnostics.

Finally, verify that tests are actually discovered and run. A skipped test, undiscovered test, or test containing disabled Java assertions provides no passing evidence. Good assertions pair trustworthy expectations with accurate behavior observations and run under the actual configuration the team uses.
