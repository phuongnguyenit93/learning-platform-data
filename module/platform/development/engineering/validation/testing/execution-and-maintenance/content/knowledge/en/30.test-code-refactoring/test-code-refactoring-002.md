# Separating Test Behaviors So Failures Report the True Root Cause

A failing test is only useful when readers can quickly tell which behavior failed and why. If a single test creates an account, grants permissions, places an order, processes payment, sends notifications, and then checks multiple unrelated states, a failure in the final assertion could originate from any preceding step. Maintainers must read logs, run a debugger, and trace through the entire scenario just to find where the bug lies. The longer and more multi-responsibility a test is, the less accurate its diagnostic signal becomes.

Refactoring test code requires separating behaviors and test conditions along meaningful boundaries. Each test should focus on a single behavior or a contract that can be described with a clear name; assertions should check the exact outcome of that behavior; helpers should hide repetitive details without obscuring the cause of failure. A test may have multiple assertions if they verify a single consistent outcome together. The goal is not to force every test to have only one assert line, but to ensure every failure points to a single actionable reason.

## 1. Why Must Tests Report Failures at the Right Root Cause?

A test suite serves as a diagnostic tool alongside its role in verifying quality. When a test fails, the team needs to quickly answer:

- Which behavior is being tested?
- Which input conditions were used?
- Where do expected and actual results differ?
- Does the failure belong to the product, test setup, fixture, environment, or assertion?
- Can the test be run in isolation and reproduce the failure?

A test containing multiple independent behaviors increases the number of potential causes leading to the same failure. It also makes it hard for readers to tell which contract the test is protecting. When an early assertion fails, subsequent behaviors may not execute; when uncontrolled soft assertions are used, later steps may continue on an already corrupted state and produce noisy secondary failures.

Example of an overly broad test:

```java
@Test
void customerCanShopAndReceiveNotifications() {
    Customer customer = customerService.register(validCustomer());
    assertEquals(CustomerStatus.ACTIVE, customer.status());

    permissionService.grant(customer.id(), Permission.PURCHASE);
    assertTrue(permissionService.canPurchase(customer.id()));

    Order order = checkoutService.placeOrder(customer.id(), validCart());
    assertEquals(OrderStatus.CONFIRMED, order.status());

    paymentService.capture(order.id());
    assertEquals(PaymentStatus.CAPTURED, paymentService.status(order.id()));

    notificationService.sendOrderConfirmation(order.id());
    assertTrue(notificationRepository.existsFor(order.id()));
}
```

If the test fails at payment or notification, the test name and report only indicate that the entire journey did not complete. It is unclear which contract was violated or whether the failure was caused by an earlier step leaving bad state behind.

## 2. A Test Should Focus on One Clearly Expressible Behavior

A good test can usually be summarized as: "When [condition], [subject] performs [action], then [outcome]". If the description requires chaining multiple independent business actions with "and then", consider splitting it into multiple tests.

Example of splitting by behavior:

```java
@Test
void registeringValidCustomerCreatesActiveAccount() {
    Customer customer = customerService.register(validCustomer());

    assertEquals(CustomerStatus.ACTIVE, customer.status());
}

@Test
void customerWithPurchasePermissionCanStartCheckout() {
    Customer customer = customerFixtures.activeCustomerWithPurchasePermission();

    assertTrue(permissionService.canPurchase(customer.id()));
}

@Test
void placingValidOrderCreatesConfirmedOrder() {
    Customer customer = customerFixtures.eligibleForPurchase();

    Order order = checkoutService.placeOrder(customer.id(), validCart());

    assertEquals(OrderStatus.CONFIRMED, order.status());
}

@Test
void capturingPaymentChangesPaymentStateToCaptured() {
    Order order = orderFixtures.confirmedOrder();

    paymentService.capture(order.id());

    assertEquals(PaymentStatus.CAPTURED, paymentService.status(order.id()));
}
```

Fixtures establish known initial states, allowing each test to verify a single contract. If you need to test the full purchase journey, you can still keep a separate end-to-end test with a name clearly describing the journey goal; do not use a journey test to replace smaller tests for each critical rule.

### 2.1. One Behavior May Require Multiple Assertions

"One test, one behavior" should not be misunderstood as "one test, one assertion". For order creation behavior, the fields `status`, `total`, `currency`, and `customerId` may together form a single output contract. Checking them together ensures the object is created properly.

```java
@Test
void placingOrderReturnsConfirmedOrderWithExpectedTotals() {
    Order order = checkoutService.placeOrder(customer.id(), cartWithTwoItems());

    assertAll(
        () -> assertEquals(OrderStatus.CONFIRMED, order.status()),
        () -> assertEquals(customer.id(), order.customerId()),
        () -> assertEquals(new BigDecimal("125.00"), order.total()),
        () -> assertEquals("USD", order.currency())
    );
}
```

These assertions verify a single outcome together: the order was created according to contract. If you need to check payment capture, notification, or inventory reservation, those are usually separate behaviors and should have separate tests.

### 2.2. Split by Contract, Not Mechanically by Lines of Code

There is no need to create a separate test for every getter or every line of implementation. Split when you can identify an independent behavior, rule, or failure cause. Too many tiny tests can make a suite harder to read if they only verify internal details meaningless to users.

## 3. Name Tests to Express Condition and Outcome

The test name is the first diagnostic line in a CI report. Names like `test1`, `shouldWork`, `checkoutTest`, or `testCustomer` do not communicate what was verified.

Useful naming structures include:

- `method_condition_expectedResult`
- `when_condition_then_expectedBehavior`
- `action_returnsOutcome_forScenario`

Examples:

| Vague Name | Descriptive Name |
|---|---|
| `testCheckout` | `placingOrderWithExpiredVoucherRejectsVoucher` |
| `testPayment2` | `capturingAlreadyCapturedPaymentDoesNotChargeAgain` |
| `testUser` | `lockedCustomerCannotStartNewSession` |
| `shouldFail` | `negativeQuantityIsRejectedBeforeInventoryReservation` |
| `testNotification` | `orderConfirmationIsPublishedAfterOrderCommit` |

Names should describe behavior and condition, rather than tying themselves to implementation class/method names if the contract outlives the code. Avoid long names listing every step; choose the most important distinguishing condition.

## 4. Keep the Arrange – Act – Assert Structure Clear

AAA helps readers distinguish setup, the action under test, and the outcome. If setup is too long or mixed into the action, failures become difficult to interpret.

```java
@Test
void expiredVoucherIsRejectedDuringCheckout() {
    // Arrange
    Customer customer = customerFixtures.eligibleCustomer();
    Voucher voucher = voucherFixtures.expiredVoucher();
    Cart cart = cartFixtures.withVoucher(customer, voucher);

    // Act
    CheckoutResult result = checkoutService.checkout(customer.id(), cart);

    // Assert
    assertEquals(CheckoutStatus.REJECTED, result.status());
    assertEquals("VOUCHER_EXPIRED", result.rejectionCode());
}
```

### 4.1. Arrange Should Create Only Necessary Conditions

Setup should contain only the data and state needed to trigger the behavior. If setup must call multiple services to create an account, subscription, payment, invoice, and notification, consider using a fixture builder or factory that constructs a known state. Fixtures should not silently perform the very behavior the test is verifying.

### 4.2. Act Should Have One Primary Action Point

A test may invoke multiple technical steps for preparation, but it should have one primary action being verified. If there are two independent business commands and each has its own outcome, consider splitting the test.

### 4.3. Assert Should State Business Outcomes

Prefer asserting public state or contracts rather than internal details like how many times a private method was called, unless that interaction itself is the collaborator's contract. Asserting on implementation details makes tests brittle when refactoring code without changing behavior.

## 5. Specific Assertions Make Failure Messages Useful

Generic assertions like `assertTrue(result != null)` only confirm that an object exists, not that the behavior is correct. If `status=REJECTED` is expected but only non-null is checked, the test may pass even if the system wrongly accepts the transaction.

Prefer direct assertions:

```java
assertEquals(PaymentStatus.DECLINED, result.status());
assertEquals("INSUFFICIENT_FUNDS", result.reasonCode());
```

Instead of:

```java
assertTrue(result != null);
assertTrue(result.toString().contains("DECLINED"));
```

### 5.1. Check Specific Values and Units

For money, time, sizes, and rates, assertions must specify units/scale clearly. Avoid comparing floating-point numbers with exact equality when results have representation error; use a tolerance appropriate for the contract.

```java
assertEquals(12.5, quote.taxRate(), 0.0001);
assertEquals(new BigDecimal("125.00"), quote.total());
```

With `BigDecimal`, scale can affect equality depending on the comparison method; choose a matcher/comparison suited to monetary rules. Do not round results inside the test if rounding itself is the behavior under test.

### 5.2. Assertion Messages Should Add Valuable Context

Messages should explain the condition or ID being checked, rather than repeating "assertion failed".

```java
assertEquals(
    OrderStatus.CONFIRMED,
    actual.status(),
    () -> "Order " + orderId + " should be confirmed after inventory reservation"
);
```

Do not include tokens, personal data, or sensitive payloads in assertion messages. Internal IDs needed for traceability may be used if logging them is permitted.

## 6. Choose Assertions Matching Result Structure

Assertion libraries such as AssertJ can make failure messages clearer and reduce boilerplate. Choose expressions close to the contract being verified.

```java
assertThat(result)
    .isNotNull()
    .extracting(CheckoutResult::status)
    .isEqualTo(CheckoutStatus.REJECTED);
```

For collections:

```java
assertThat(response.items())
    .extracting(OrderItem::sku)
    .containsExactly("SKU-101", "SKU-205");
```

`containsExactly` verifies both content and order. If order is not part of the contract, use an order-independent assertion such as `containsExactlyInAnyOrder`. Choose matchers matching the semantics; do not force tests to check unguaranteed internal ordering.

### 6.1. Avoid Overly Broad Assertions

```java
assertTrue(response.toString().contains("success"));
```

This kind of string check can pass when other fields are wrong or fail due to formatting changes. Parse the response into an object/schema and assert the exact fields.

### 6.2. Avoid Checking Too Many Non-Contract Details

If a test verifies that an API returns a valid invoice, it may need to check status, total, and currency. It does not necessarily need to assert JSON property order, internal variable names, or every timestamp if they are not part of the contract. Excess assertions turn valid refactorings into test failures.

## 7. Split Branches into Independent Tests or Parameterized Tests

When the same behavior has multiple inputs, parameterized tests avoid duplication while still generating a separate invocation/report for each case.

```java
@ParameterizedTest(name = "quantity {0} is rejected")
@ValueSource(ints = {0, -1, -10})
void nonPositiveQuantityIsRejected(int quantity) {
    assertThrows(
        InvalidQuantityException.class,
        () -> cartService.addItem(validSku(), quantity)
    );
}
```

Each value is an input case for the same contract. When one value fails, the report can pinpoint the failing parameter.

If each branch has significantly different setup, expected behavior, or business reasons, use separate tests with distinct names instead of cramming all cases into a loop and a single generic assertion.

### 7.1. Do Not Stop a Loop at the First Assertion When Per-Case Reporting Is Needed

Hand-written loops over multiple cases with assertions inside usually only report the first failing case. Parameterized tests let the runner record separate results per input, making retries and statistics easier.

### 7.2. Each Parameter Must Have Independent Meaning

Name parameters and display their values in the test display name. Avoid creating opaque input lists like `{1, 2, 3, 4}` without stating which boundary each value represents. Use `@MethodSource` with records that have clear field names for complex cases.

## 8. Verify Exceptions for the Right Cause

Exception tests must verify both the right error type and the condition causing it. Asserting merely that "an exception was thrown" can mask an unrelated error such as a `NullPointerException`.

```java
@Test
void expiredVoucherIsRejectedWithSpecificReason() {
    Voucher expired = voucherFixtures.expiredVoucher();

    VoucherExpiredException error = assertThrows(
        VoucherExpiredException.class,
        () -> voucherService.validate(expired)
    );

    assertEquals("VOUCHER_EXPIRED", error.code());
}
```

With AssertJ:

```java
assertThatThrownBy(() -> voucherService.validate(expired))
    .isInstanceOf(VoucherExpiredException.class)
    .hasMessageContaining("expired");
```

Prefer stable error codes if messages can change or be localized. Do not catch an overly broad `Exception` and assert on a generic message, as that causes failures to report the wrong reason.

### 8.1. Separate Setup Exceptions from Action Exceptions

Put only the call under test directly inside the `assertThrows` lambda. Do not wrap both setup and act in the same lambda if setup could throw a different exception; otherwise, the test could pass due to an error in preparation.

## 9. Helpers Should Reduce Duplication While Preserving Semantics

Test helpers are useful when they group repetitive operations and have names expressing intent. Helpers become harmful when they hide actions or assertions, leaving readers unable to tell what the test is checking.

Good helpers:

```java
private Customer activeCustomer() {
    return customerFixtures.create(CustomerStatus.ACTIVE);
}

private void assertOrderRejectedForExpiredVoucher(CheckoutResult result) {
    assertEquals(CheckoutStatus.REJECTED, result.status());
    assertEquals("VOUCHER_EXPIRED", result.rejectionCode());
}
```

Hard-to-diagnose helper:

```java
private void verifyEverything(Object value) {
    assertNotNull(value);
    assertTrue(value.toString().contains("OK"));
    // Many checks with unclear contract.
}
```

### 9.1. Helper Names Must Say What They Create or Verify

Names like `setup()`, `process()`, `check()`, or `verify()` are too generic. Names like `createCustomerWithExpiredVoucher()` or `assertRejectedForExpiredVoucher()` express the fixture/contract clearly.

### 9.2. Helpers Should Not Swallow Failures

Do not catch assertion exceptions, log them, and continue as if the test were still valid. If a helper wraps an exception, preserve the cause and add context. A helper must not turn a failure into a warning unless the test explicitly uses soft assertions with a clear goal.

### 9.3. Avoid Single-Use Abstractions

Do not build a complex helper framework for a single simple assertion. Good abstractions make multiple tests clearer; unnecessary abstractions only add indirection and make failure stack traces harder to follow.

## 10. Use Soft Assertions Selectively

Soft assertions collect multiple failures before ending the test. They fit well when independent fields of the same response need to be checked together so reviewers see all discrepancies at once.

```java
SoftAssertions.assertSoftly(softly -> {
    softly.assertThat(response.status()).isEqualTo("REJECTED");
    softly.assertThat(response.reasonCode()).isEqualTo("VOUCHER_EXPIRED");
    softly.assertThat(response.currency()).isEqualTo("USD");
});
```

Do not use soft assertions to continue a workflow after a critical precondition has failed. For example, if the customer was not created, do not continue calling payment and notification to collect noisy follow-on failures. Verify critical preconditions with hard assertions first; only group independent assertions on an already obtained result.

### 10.1. Do Not Merge Multiple Behaviors Using Soft Assertions

Soft assertions do not turn a multi-behavior test into a good test. If a test registers a user, grants permissions, creates an order, and pays, collecting all failures does not clarify the contract. Separate behaviors first, then decide whether soft assertions are needed for each result.

## 11. Organize Fixtures So Setup Does Not Hide Causes

Overly long setup is often a sign that the test knows too much about how to construct system state. Fixture factories can provide meaningful initial states, but they must be transparent and not produce side effects beyond what their name states.

Example:

```java
Order confirmedOrder = orderFixtures.confirmedOrderFor(customer);
Payment capturedPayment = paymentFixtures.capturedFor(confirmedOrder);
```

These are known states for testing a downstream behavior. Do not call `placeOrderAndCapturePaymentAndSendEmail()` as a fixture for a payment test if that helper silently performs the very payment being tested.

### 11.1. Name Fixtures by State

Names like `eligibleCustomer()`, `expiredVoucher()`, or `orderAwaitingPayment()` indicate preconditions. Avoid `testData1()` or `defaultObject()`.

### 11.2. Setup Failures Must Point to the Failing Step

If a fixture factory creates multiple resources, when one step fails it must identify the specific resource/step and clean up what was already created. Do not wrap every exception in `RuntimeException("setup failed")` and lose the root cause.

### 11.3. Fixtures Must Isolate Tests

Mutable data should be namespaced by test/run. Shared fixtures are only safe if immutable or backed by clear synchronization/lease mechanisms. One test must never clean up another test's data.

## 12. Separate Synchronous and Asynchronous Checks

For async behavior, tests must define clear completion conditions and check only results belonging to their invocation.

Avoid:

```java
service.submit(command);
Thread.sleep(2_000);
assertTrue(repository.findAll().stream()
    .anyMatch(item -> item.status() == Status.COMPLETED));
```

Prefer:

```java
Job job = service.submit(command);

await()
    .atMost(Duration.ofSeconds(8))
    .untilAsserted(() ->
        assertThat(jobRepository.findStatus(job.id()))
            .hasValue(JobStatus.COMPLETED)
    );
```

The behavior being tested is "this job completes", not "some arbitrary job completes". If you need to verify event publishing, consumer acknowledgment, or other side effects, write a separate test or an assertion belonging to the same clearly described contract.

### 12.1. Separate Timeout Causes from Assertion Failures

If waiting for a job times out, the report should state that the job did not reach the terminal state within the deadline and include the job ID. Do not turn a timeout into a generic `assertTrue(false)`. If the job reaches `FAILED`, the test should assert the failure state/reason explicitly instead of continuing to wait for `COMPLETED` until timeout.

## 13. Refactor Tests Safely Without Changing Product Behavior

Refactoring tests can accidentally alter fixtures, setup order, assertions, or data. You must ensure structural changes do not alter what the test verifies.

Suggested workflow:

1. Run existing tests and save baseline results.
2. Identify tests containing multiple behaviors or vague assertions.
3. Write new test names expressing each behavior.
4. Extract setup into clearly named fixtures while keeping preconditions identical.
5. Separate act and assertions according to the contract.
6. Run the new tests against the same code and baseline data.
7. Compare behavioral coverage before/after; ensure no important branches or assertions are dropped.
8. Run related suites to detect test order or shared-state issues.
9. Remove the old test only after the new tests fully replace the contract.

### 13.1. Do Not Change Assertions Just to Make Tests Pass

When refactoring, do not relax expected values, remove inconvenient assertions, or turn exceptions into warnings just to make the suite green. If an old assertion conflicts with the contract, there must be a business/design rationale and separate review.

### 13.2. Keep a Mapping from Old Tests to New Tests

In the PR, document which new tests each old test was split into and which contracts are protected. This mapping helps reviewers confirm no coverage was lost and aids in tracing defect history.

### 13.3. Verify Failure Messages After Refactoring

Intentionally run a case with bad input in a local/test fixture environment to verify whether the report pinpoints the right test, parameter, expected, and actual values. Do not commit intentionally failing tests to the main suite; the goal is to review assertion diagnostic quality.

## 14. Before and After Example of Splitting a Test

Suppose a test checks login functionality:

```java
@Test
void loginWorks() {
    User user = userService.register(validUser());
    assertTrue(user.active());

    authService.login(user.email(), "correct-password");
    assertTrue(sessionRepository.existsFor(user.id()));

    authService.logout(user.id());
    assertFalse(sessionRepository.existsFor(user.id()));

    assertThrows(
        InvalidCredentialsException.class,
        () -> authService.login(user.email(), "wrong-password")
    );
}
```

This test checks at least four behaviors: registration, successful login, logout, and failed login. It can be split into:

```java
@Test
void registeringValidUserActivatesAccount() {
    User user = userService.register(validUser());

    assertTrue(user.active());
}

@Test
void validCredentialsCreateAnAuthenticatedSession() {
    User user = userFixtures.activeUser();

    Session session = authService.login(user.email(), TEST_PASSWORD);

    assertEquals(user.id(), session.userId());
    assertTrue(session.isAuthenticated());
}

@Test
void logoutRevokesTheActiveSession() {
    User user = userFixtures.activeUser();
    Session session = sessionFixtures.activeSessionFor(user);

    authService.logout(session.id());

    assertFalse(sessionRepository.existsById(session.id()));
}

@Test
void wrongPasswordIsRejectedWithoutCreatingSession() {
    User user = userFixtures.activeUser();

    assertThrows(
        InvalidCredentialsException.class,
        () -> authService.login(user.email(), "wrong-password")
    );

    assertFalse(sessionRepository.existsActiveFor(user.id()));
}
```

Fixtures must create user/session in known states. The wrong-password login test checks both the exception and the invariant that no active session exists, because both belong to the contract "reject invalid credentials without creating a session".

## 15. Reading Failure Reports as a Diagnostic Tool

A well-organized test enables reports to quickly answer:

- Does the test name indicate the behavior and condition?
- Which parameter/fixture ID was used?
- Which assertion failed?
- What were the expected and actual values?
- Did the failure occur in Arrange, Act, or Assert?
- Is there a trace/log/evidence ID for investigation?

| Failure Report | Diagnostic Value |
|---|---|
| `testCheckout failed: expected true` | Low; unclear which condition failed. |
| `placingOrderWithExpiredVoucherRejectsVoucher: expected REJECTED but was ACCEPTED` | High; shows behavior and discrepancy. |
| `quantity -10 is rejected: expected InvalidQuantityException` | High; identifies the specific parameter. |
| `job job-1842 did not reach COMPLETED within 8s; last state=PROCESSING` | High; provides object ID, deadline, and last state. |

If the stack trace points only into a generic assertion helper, consider adding the behavior name or context at the call site to identify which test invoked the helper.

## 16. Diagnosing Hard-to-Read Tests and Vague Failures

| Symptom | Common Cause | How to Refactor |
|---|---|---|
| One test failure prevents multiple behaviors from running | Test contains multiple independent actions. | Split tests by contract. |
| Test name does not reveal the failure | Generic name or merely repeats method name. | Name by condition and expected behavior. |
| Failure message is just `expected true` | Generic boolean assertion. | Assert specific field/enum/value and add context. |
| Test passes despite wrong response | Assertion only checks non-null or substring. | Assert schema and contract fields. |
| Exception test passes due to setup error | Lambda wraps both setup and act. | Put only the action under test in `assertThrows`. |
| Test has dozens of soft failures | Soft assertions used across multiple behaviors. | Split tests; group only fields of the same contract. |
| Helper hides the root cause | Generic name, catches exceptions, or vague assertions. | Name by behavior, preserve cause and context. |
| Test is order-dependent | Shared fixture/state or missing cleanup. | Create isolated fixtures, namespaces, and explicit teardown. |
| Parameterized report is hard to understand | Unnamed/meaningless inputs. | Add display names and labeled case objects. |
| Refactor reduces behavioral coverage | Old assertions/tests deleted too early. | Map old-to-new tests and review contract coverage. |

## 17. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Alternative |
|---|---|---|
| One test covering the entire journey unnecessarily | Failures have multiple causes and vague reports. | Small tests per behavior; keep journey tests for end-to-end goals. |
| Forcing every test to have only one assert | Misses same-contract invariants or creates fragmented tests. | Allow multiple related assertions for one outcome. |
| Assertions checking only `not null` | Does not verify actual behavior. | Assert state, values, codes, and invariants. |
| Asserting `toString()` or substrings | Prone to false positives and format coupling. | Assert typed fields. |
| Catching all exceptions | Masks wrong exception types. | Assert specific exceptions and error codes. |
| Helper named `verifyEverything()` | Hides contract and stack trace. | Behavior-specific helpers keeping assertions clear. |
| Soft-asserting an entire workflow | Produces noisy failures after bad preconditions. | Hard-assert preconditions, soft-assert independent fields. |
| Fixture performing the behavior under test | Test no longer verifies the right boundary. | Fixtures should create only initial state. |
| Tests depending on other tests | Order-dependent and parallel-run failures. | Independent setup and isolated data namespaces. |
| Deleting old tests before proving replacement | Loss of behavioral coverage. | Map contracts and run the full suite after refactoring. |

## 18. Checklist for Reviewing Test Code Changes

### Behavior and Structure

- [ ] Test name describes the condition and expected outcome.
- [ ] Test focuses on one explainable behavior/contract.
- [ ] Arrange, Act, and Assert boundaries are clear.
- [ ] Setup does not silently perform the behavior under test.
- [ ] Independent behaviors have been split or justified for staying in one scenario.

### Assertions and Failure Reports

- [ ] Assertions verify the right fields/values/exceptions per the contract.
- [ ] Expected and actual values are sufficiently specific.
- [ ] Assertion messages include useful context and no secrets.
- [ ] Multiple assertions in a test verify a single outcome together.
- [ ] Soft assertions are used only for independent outcomes, never continuing past a failed precondition.
- [ ] Parameterized cases have easily identifiable names/values.

### Helpers and Fixtures

- [ ] Helpers have names stating clearly what they create or verify.
- [ ] Helpers do not swallow exceptions/failures.
- [ ] Fixtures create understandable and reusable initial states.
- [ ] Mutable data is isolated per test.
- [ ] Cleanup does not affect other tests.

### Refactoring and CI

- [ ] A pre-refactor baseline exists.
- [ ] Old tests are mapped to new tests by contract.
- [ ] Important assertions were not dropped just to make the suite pass.
- [ ] Tests pass both individually and in related suites.
- [ ] Failure reports have been checked for diagnostic quality.
- [ ] Attempts, test IDs, and evidence are still stored according to project conventions.

## 19. Maintaining Test Code Quality in CI/CD

Establish team guidelines for test naming, AAA structure, assertion libraries, fixture factories, and error messages. Use the review checklist to catch overly long tests, generic helpers, weak assertions, and setup with heavy side effects. When refactoring a large suite, break changes into reviewable behavioral groups and keep mappings to defects/requirements.

Track signals such as mean time to identify root cause after a test failure, flaky test rate, count of tests with generic names, count of vague boolean assertions, and count of order-dependent tests. Do not use test length or assertion count as standalone quality KPIs; they are only signals for review.

When a test fails in CI, reports should preserve the test display name, parameters, assertion location, expected/actual values, run/attempt ID, and related evidence. When shared helpers or fixtures change, run representative suites to ensure error messages remain clear and preconditions have not shifted.

A well-refactored test immediately helps readers understand the protected behavior and the cause when that behavior fails. Splitting by contract, keeping assertions specific, and using purposeful helpers make failures easy to diagnose, cut investigation time, and keep the test suite growing without turning into an unmaintainable block of scripts.
