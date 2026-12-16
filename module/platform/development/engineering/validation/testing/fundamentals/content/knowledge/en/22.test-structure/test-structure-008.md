# Helper Functions and Balancing Reuse with Readability

A team building a ticketing system has hundreds of tests for the reservation flow. Many tests need to create a customer, trip, available seat, booking, and mock payment. To avoid repetition, the team puts all setup into a function named `prepareEverything()`. This function creates an account, logs in, generates a trip, adds a seat, creates a coupon, configures payment, sends an event, and returns a massive object. When reading a three-line test, reviewers cannot tell what states the initial data holds, which action is under test, or why the assertion passes.

In another test, a developer uses no helpers at all. Every test repeats 25 lines to construct the same customer and trip. When the customer schema changes, dozens of tests have to be updated. Both approaches raise maintenance costs: one hides the test's story, while the other duplicates setup details.

**Good helper functions let readers see the test's intent while hiding unimportant details.** Poor helper functions lose preconditions, hide actions, or introduce an abstraction harder to understand than the original code. The goal is finding just enough reuse so the test still tells its story: what the initial state is, what action occurs, and what outcome proves the behavior is right.

This lesson belongs to the **Test Structure** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Content focuses on structuring tests with Arrange–Act–Assert, designing helpers, fixtures, factories, and builders, deciding when to extract shared logic, avoiding overly generic helpers, and keeping tests readable as the suite grows.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why test structure affects readability, reviewability, and maintainability.
2. Organize a test using Arrange–Act–Assert or Given–When–Then.
3. Distinguish inline setup, fixtures, factories, builders, object mothers, and assertion helpers.
4. Decide when to extract repeated code into a helper function and when to keep code inline.
5. Name helpers by business intent, design clear parameters, and avoid cryptic boolean flags.
6. Keep preconditions, the main action, and expected results visible in the test.
7. Safely organize setup/teardown, shared data, and state between tests.
8. Use parameterized tests when multiple cases verify the same rule.
9. Identify over-abstraction, oversized helpers, helpers with hidden side effects, and hard-to-diagnose tests.
10. Refactor tests incrementally without altering verification meaning.

## 2. Why Does Test Structure Matter?

Tests are executable code, yet also documentation describing expected behavior. A good test helps readers quickly answer:

- What are the initial conditions?
- Which action is being tested?
- What behavior is expected?
- What evidence shows the behavior is right?
- If the test fails, which data or step should be inspected first?

If understanding a test requires opening multiple helpers, tracing setup layers, or reading generic variable names, review and modification costs increase.

### 2.1. Readable Tests Reduce Maintenance Risk

When requirements change, developers need to find tests describing the affected behavior. Tests with clear names, purposeful setup, and specific assertions help:

- Locate the exact affected scope.
- Spot which tests rely on old states or rules.
- Update data without breaking unrelated tests.
- Understand failures without reconstructing full code history.
- Catch tests checking implementation details instead of behavior.

### 2.2. Reuse Is Not the Sole Goal

Reducing line count does not automatically raise quality. A short helper with a vague name can make a test harder to understand. Conversely, repeating a few simple lines of data can let each test explain its own intent.

Evaluate a helper with three questions:

1. Does it express a stable intent with a clear name?
2. Does it remove repetitive details without hiding critical information?
3. Can readers understand the test without opening too many other definitions?

If the answers are mostly no, do not extract yet.

## 3. Arrange–Act–Assert Structure

**Arrange–Act–Assert (AAA)** divides a test into three parts:

1. **Arrange:** prepare objects, data, and initial state.
2. **Act:** perform the action under test.
3. **Assert:** verify results or side effects against expected.

Example:

~~~java
@Test
void confirmsBookingWhenPaymentIsApproved() {
    // Arrange
    BookingRepository repository = new InMemoryBookingRepository();
    PaymentGateway payment = new ApprovedPaymentStub();
    BookingService service = new BookingService(repository, payment);
    Booking booking = aPendingBooking();

    // Act
    BookingResult result = service.confirm(booking.id());

    // Assert
    assertEquals(BookingStatus.CONFIRMED, result.status());
    assertEquals(
        BookingStatus.CONFIRMED,
        repository.findById(booking.id()).orElseThrow().status()
    );
}
~~~

Three distinct sections help readers see that setup is not the main action, and which outcome assertions verify. Writing `Arrange`, `Act`, `Assert` comments in every test is not mandatory; if blank lines and variable names already clarify the structure, comments may be redundant.

### 3.1. Given–When–Then

Given–When–Then expresses scenarios closer to business language:

- **Given:** under the condition...
- **When:** when the user or system performs...
- **Then:** the expected result is...

Example:

~~~text
Given a booking is PENDING and payment is approved
When the service confirms the booking
Then the booking transitions to CONFIRMED and issues a ticket code
~~~

AAA and Given–When–Then can be used together. Given maps to Arrange, When maps to Act, and Then maps to Assert. Given–When–Then is often helpful when test names and data directly describe business rules.

### 3.2. Each Test Should Have One Main Action

A test may check multiple related outcomes, yet should have one easily identifiable main action. If a test creates a booking, pays, cancels, refunds, and resends notifications all together, failures make it hard to pinpoint which behavior broke.

Split into tests per rule:

- Confirm booking when payment succeeds.
- Do not confirm booking when payment is declined.
- Cancel booking per policy.
- Refund when cancellation is eligible.

Tests can share fixtures or factories for background data.

## 4. Test Methods Should Tell a Story

The test name and body should reinforce each other. The name states the behavior, while the body displays preconditions, action, and evidence.

### 4.1. Name by Behavior

Vague names:

~~~java
@Test
void testBooking() { ... }

@Test
void test2() { ... }
~~~

Names expressing behavior:

~~~java
@Test
void rejectsConfirmationWhenPaymentIsDeclined() { ... }

@Test
void doesNotIssueTwoTicketsForTheSameSeat() { ... }
~~~

A common naming convention is `methodUnderTest_condition_expectedOutcome`, though you need not force every name into a rigid template if a natural sentence is clearer.

### 4.2. Use Variable Names Expressing State

Variable names like `x`, `data`, `obj`, or `result2` force readers to trace back to definitions. Prefer names expressing roles:

~~~java
Booking pendingBooking = aPendingBooking();
PaymentResult approvedPayment = anApprovedPayment();
BookingResult confirmation = bookingService.confirm(pendingBooking.id());
~~~

Slightly longer names pay off when they clarify state and business meaning.

### 4.3. Avoid Comments Substituting for Clear Structure

Comments help explain why a special condition is necessary. If every test needs multiple comments to explain a vague helper, revisit the helper name and test organization.

Comments should not repeat what code already makes obvious:

~~~java
// Create a booking.
Booking booking = aPendingBooking();
~~~

If the helper is named clearly, this comment adds no information.

## 5. What Are Helper Functions in Tests?

A **test helper** is a function or method supporting data preparation, state creation, repeating an operation, or checking a meaningful concept in tests.

Helpers can:

- Create a customer in ACTIVE state.
- Create a PENDING booking with valid trip and seat.
- Create an approved payment response.
- Log in with a test role.
- Wait for an asynchronous condition.
- Verify a booking is confirmed according to domain attributes.

Helpers should serve test intent. Do not turn test helpers into an orchestration layer across the whole system performing actions invisible from the test.

### 5.1. Helpers Hide Unimportant Details

For example, if most tests do not care how a valid customer is constructed, a helper can encapsulate that part:

~~~java
Customer customer = anActiveCustomer();
~~~

Readers can focus on the ACTIVE state. If a test checks email normalization or phone number validation, those fields belong explicitly inside the test rather than hidden in a helper.

### 5.2. Helpers Must Preserve Critical Information

A helper like `prepareBookingScenario()` may create many states and side effects. Readers cannot tell if the booking is PENDING or CONFIRMED, whether the seat is available or reserved, or whether payment was called.

Replace it with small, state-named functions:

~~~java
Customer customer = anActiveCustomer();
Trip trip = aTripWithAvailableSeat("A12");
Booking booking = aPendingBooking(customer, trip, "A12");
~~~

Each call states one part of the preconditions. If a test needs a complex state, a builder can express important attributes inline.

## 6. When to Extract a Helper?

Extract a helper when repeated code expresses a stable intent and naming it makes tests clearer.

### 6.1. Signs to Extract

- The same precondition appears in multiple tests.
- A data creation rule needs to stay consistent.
- An operation has many technical steps yet one business meaning.
- A domain assertion repeats with a unified expression.
- Schema changes would force updating the same setup in many places.
- A long block of code obscures the main action.

### 6.2. Signs to Keep Code Inline

- The snippet is only one or two lines and very easy to understand.
- It appears in only one test.
- Specific values are the focus of the test.
- The helper needs many parameters to serve different cases.
- The helper name takes longer to explain than the code itself.
- Readers must open multiple helpers to understand a simple test.

### 6.3. No Need to Wait for Arbitrary Duplication Counts

There is no magic repetition count before extracting. Two identical complex setups may warrant a helper immediately. Conversely, three simple variable assignments appearing in multiple tests can stay more readable inline.

Decide based on shared intent and comprehension cost, not line count or occurrence count alone.

## 7. Designing Helpers Whose Names Express Intent

Helper names are the interface test readers see. Good names answer what the helper creates or checks.

### 7.1. Names by Domain and State

Weak names:

~~~java
createData();
setup();
doBooking();
check();
~~~

Clear names:

~~~java
anActiveCustomer();
aTripWithAvailableSeat("A12");
aPendingBooking(customer, trip, "A12");
assertBookingIsConfirmed(booking);
~~~

Names need not be long. They need to distinguish key states and intents.

### 7.2. Distinguish Data-Creation Helpers from Action Helpers

Data-creation helper names should express creation:

- `aPendingBooking()`
- `aLockedCustomer()`
- `aTripWithAvailableSeat()`

Action helper names should use verbs:

- `confirmBooking()`
- `signInAs()`
- `publishBookingEvent()`

Assertion helper names should express what is verified:

- `assertBookingIsConfirmed()`
- `assertNoTicketWasIssued()`

Do not name a data-creation helper `bookTrip()` if it actually seeds an existing booking; readers may mistake it for the action under test.

### 7.3. Avoid Generic Names

Names like `common()`, `helper()`, `data()`, or `prepare()` fail to convey intent. If a helper can only be understood by opening its body, the name is not fulfilling its interface role.

## 8. Designing Parameters and Default Values

Helpers with too many parameters or boolean flags are often hard to read and easy to misuse.

### 8.1. Avoid Long Parameter Lists

Hard to read:

~~~java
Booking booking = createBooking(
    customer, trip, "A12", true, false, true, 750000, "VND"
);
~~~

Readers cannot tell what the three boolean values mean. Use a builder with named properties:

~~~java
Booking booking = aBooking()
    .forCustomer(customer)
    .forTrip(trip)
    .withSeat("A12")
    .withStatus(BookingStatus.PENDING)
    .withTotal(750_000, Currency.getInstance("VND"))
    .build();
~~~

Builders show which attributes are modified. Only use builders when field counts or state combinations are complex enough to pay off.

### 8.2. Avoid Boolean Flags That Change Helper Meaning

Unclear:

~~~java
createCustomer(true, false);
~~~

Clearer:

~~~java
anActiveCustomer();
aLockedCustomer();
~~~

When two variants carry distinct business meaning, separate names let readers spot them immediately. A single named argument like `sendEmail = false` is occasionally fine in configuration, yet if a helper takes multiple flags, consider a config object or specialized functions.

### 8.3. Default Values Must Be Safe and Predictable

Factories can provide valid defaults:

~~~java
Customer customer = aCustomer()
    .withStatus(CustomerStatus.ACTIVE)
    .build();
~~~

Yet defaults must never silently decide something critical that the test aims to verify. If the test relies on role ADMIN, status PAID, or refund permission, display it explicitly inside the test.

### 8.4. Do Not Use Null as an Ambiguous Signal

A helper taking many optional parameters might treat `null` as "keep default," "do not create," or "not applicable." That makes behavior hard to predict.

Prefer:

- Clearly named overloads.
- Builders with specific methods.
- Config objects with documented defaults.
- `Optional` only when semantics genuinely mean presence/absence of a value.

## 9. Fixtures, Factories, Builders, and Object Mothers

These techniques support data preparation with different scopes.

### 9.1. Fixture

A **fixture** is prepared data or state for tests to use. Fixtures can be built in code, loaded from files, or provisioned through setup.

Example:

~~~java
class BookingServiceTest {
    private InMemoryBookingRepository repository;
    private BookingService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryBookingRepository();
        service = new BookingService(repository, new ApprovedPaymentStub());
    }
}
~~~

Fixtures can be shared across a test class if state is initialized fresh for each test. Understand the framework's lifecycle to avoid accidentally sharing mutable data.

### 9.2. Factory

A **factory** creates valid objects with a set of defaults. Tests can override needed attributes:

~~~java
final class CustomerFactory {
    static Customer anActiveCustomer() {
        return new Customer(
            uniqueCustomerId(),
            "buyer@example.test",
            CustomerStatus.ACTIVE
        );
    }

    static Customer aLockedCustomer() {
        return new Customer(
            uniqueCustomerId(),
            "locked@example.test",
            CustomerStatus.LOCKED
        );
    }
}
~~~

Factories should generate data with valid relationships and reproducibility when needed. If using random IDs, tests must either not depend on specific values or log those values for investigation.

### 9.3. Builder

A **builder** supports creating objects with many fields or optional combinations:

~~~java
Booking booking = BookingBuilder.aBooking()
    .forCustomer(customer)
    .forTrip(trip)
    .withSeat("A12")
    .withStatus(BookingStatus.PENDING)
    .build();
~~~

Builders shine when a test needs to highlight a few key fields and leave the rest at valid defaults. If there are only two fields, a constructor or simple factory suffices.

### 9.4. Object Mother

An **object mother** supplies pre-built objects for named scenarios:

- `aPendingBooking()`
- `aPaidBooking()`
- `aBookingReadyForRefund()`

This is convenient for common domain states. However, an object mother can bloat into dozens of hard-to-maintain scenarios. When combining multiple variants, builders or explicitly parameterized factories are usually more flexible.

### 9.5. Choosing Tools by Complexity

| Need | Typically suitable approach |
|---|---|
| Simple data, a few fields | Direct instantiation |
| Common state, meaningful name | Factory or object mother |
| Many customizable fields | Builder |
| Background state for test class | Fixture/setup |
| Same behavior across many inputs | Parameterized test |
| Repeated domain assertions | Assertion helper |

No need to use all patterns in one suite. Pick the least complex option meeting the need.

## 10. Helpers for Assertions and Observation

Assertion helpers can group checks that jointly express a domain concept. Example:

~~~java
static void assertBookingIsConfirmed(Booking booking) {
    assertAll("confirmed booking",
        () -> assertEquals(BookingStatus.CONFIRMED, booking.status()),
        () -> assertNotNull(booking.ticketId()),
        () -> assertNotNull(booking.confirmedAt())
    );
}
~~~

This helper works well when many tests verify the same definition of "confirmed booking." If each test only needs to check one specific field, calling the helper might over-check or obscure the objective.

### 10.1. Assertion Helpers Must Provide Helpful Messages

When a helper fails, error details must point out which object and which condition failed. Include non-sensitive IDs or descriptions:

~~~java
static void assertBookingIsConfirmed(Booking booking) {
    assertAll("booking " + booking.id(),
        () -> assertEquals(
            BookingStatus.CONFIRMED,
            booking.status(),
            "booking status"
        ),
        () -> assertNotNull(booking.ticketId(), "ticket id")
    );
}
~~~

Never put access tokens, personal info, or secret data in messages.

### 10.2. Do Not Hide Actions Inside Assertion Helpers

Avoid a function named `assertBookingIsConfirmed()` that internally calls the service to confirm the booking before checking status. The name `assert` leads readers to expect pure observation. Separate action and assertion:

~~~java
BookingResult result = service.confirm(booking.id());
assertBookingIsConfirmed(repository.findById(booking.id()).orElseThrow());
~~~

If a helper both executes an action and verifies it, the name must state both clearly, though keeping them separate is usually clearer.

## 11. Reuse vs. Readability: Finding the Balance

There is no rule that every duplicated snippet must become a helper. Good reuse lowers change cost without raising comprehension cost.

### 11.1. Duplication Can Beat Premature Abstraction

Two tests:

~~~java
Customer customer = new Customer("C-01", "a@example.test", ACTIVE);
~~~

If this line is short, clear, and the specific data matters to the test, repeating it can be reasonable. A generic 8-parameter helper can make the test harder to read.

### 11.2. Extract When There Is a Shared Concept

If many tests need an ACTIVE customer with the same invariants, a clearly named factory centralizes the rule:

~~~java
Customer customer = anActiveCustomer();
~~~

When the schema changes, the factory updates in one place. The test still displays the important state.

### 11.3. Do Not Extract Merely Because Code Looks Alike

Two syntactically identical snippets may carry different meanings. For example, creating an account for an authorization test and creating an account for an onboarding test may carry different preconditions. Merging them into one shared helper can lose business meaning.

Extract by **shared intent**, not merely identical lines.

### 11.4. Keep Focal Details in the Test

If a test checks that a PENDING booking rejects payment, keep the PENDING status visible:

~~~java
Booking booking = aBooking().withStatus(PENDING).build();
PaymentResult result = service.pay(booking.id());
assertEquals(PAYMENT_REJECTED, result.status());
~~~

Do not hide critical state inside a generic helper like `prepareInvalidData()`.

## 12. Parameterized Tests Instead of Repetitive Helpers

When multiple tests differ only in input and expected output under the same rule, parameterized tests can express intent more clearly.

~~~java
@ParameterizedTest
@CsvSource({
    "1, 1000, 1000",
    "2, 1000, 2000",
    "3, 1000, 3000"
})
void calculatesLineTotal(int quantity, int unitPrice, int expected) {
    assertEquals(expected, calculator.lineTotal(quantity, unitPrice));
}
~~~

Each row is a case of the same rule. This avoids creating near-identical test methods.

### 12.1. When Parameterized Tests Fit

- Same behavior tested across multiple inputs.
- Expected results expressible as a data table.
- Shared test name still accurately describes the objective.
- Each case is independent and diagnosable via parameters.

### 12.2. When Separate Tests Are Better

- Each case has different preconditions or actions.
- Each case tests a distinct business rule.
- Setup and expected results differ substantially.
- Separate names help readers understand risks more clearly.

Do not turn a complex test into a giant data table just to avoid duplication. Parameterized tests should help readers see the single rule under test.

## 13. Controlled Setup and Teardown

Setup/teardown are lifecycle mechanisms in test frameworks to prepare and release resources.

### 13.1. Use Setup for Truly Shared State

Example:

~~~java
@BeforeEach
void setUp() {
    repository = new InMemoryBookingRepository();
    paymentGateway = new ApprovedPaymentStub();
    service = new BookingService(repository, paymentGateway);
}
~~~

This setup makes sense if every test in the class needs these dependencies. If one test needs payment declined, configure that explicitly inside that test instead of making shared setup unpredictable.

### 13.2. Do Not Hide Test-Specific Preconditions in @BeforeEach

If only one test needs a LOCKED customer or EXPIRED booking, place that state inside that test. Shared setup should only establish the baseline needed by all tests.

### 13.3. Teardown and Resources

For database containers, servers, files, or message brokers:

- Create resources in the right lifecycle phase.
- Close connections and stop processes after test/suite.
- Delete data owned by the current run.
- Do not delete shared resources actively used by other tests.
- Ensure cleanup still runs when assertions fail or exceptions occur.

### 13.4. Avoid Order Dependencies

Each test should establish its required state and run independently. Test B must not assume test A created data or modified a static variable. Running tests in another order or in parallel should not alter outcomes unless the contract specifies ordering.

## 14. Shared State, Random Data, and Time

Helpers easily introduce hidden state if they use global variables, mutable singletons, real clocks, or shared random generators.

### 14.1. Avoid Mutable Static State

Do not store test bookings in a static list and let multiple tests add/remove entries without resetting. That easily creates order dependencies and parallel failures.

Prefer fresh objects per test or dedicated namespaces per run ID.

### 14.2. Control Time

If a helper sets a default deadline relative to current wall-clock time, test outcomes can vary when run at different times. Pass a clock or fixed timestamp whenever time is part of the test basis.

~~~java
Instant now = Instant.parse("2026-12-14T10:00:00Z");
Booking booking = aBooking().createdAt(now).build();
~~~

### 14.3. Control Random Data

If a factory generates random IDs or data:

- Ensure tests do not depend on specific values unless required by the objective.
- Log seeds/inputs when randomness can expose defects.
- Do not share mutable random generators across parallel tests.
- Use fixed values when readable expected results are needed.

### 14.4. Helpers Must Not Silently Call External Services

A factory named `aCustomer()` should never call production APIs, send emails, or create real payments. If a helper creates data via HTTP or database, its name and docs must clarify side effects, environment, and cleanup.

## 15. Organizing Helpers in a Project

Helper placement should reflect reuse scope.

### 15.1. Local Helpers Inside a Test Class

If used by only one test class, placing private helpers inside that class lets readers locate definitions quickly and avoids premature project-wide abstractions.

### 15.2. Shared Helpers in a Test Package

If multiple test classes share a factory or domain assertion, place it in a clearly named test support package:

~~~text
src/
  main/
    java/
      ...
  test/
    java/
      booking/
        BookingServiceTest.java
        BookingCancellationTest.java
      support/
        CustomerFactory.java
        BookingBuilder.java
        InMemoryBookingRepository.java
~~~

This is an illustrative layout. Real organization should match your project's modules and test boundaries.

### 15.3. Keep Test Helpers Out of Production Source

Test-only helpers belong in the test source set. Never bundle test factories, fake repositories, or test-only assertions into production artifacts without a genuine runtime requirement.

### 15.4. Avoid One Giant Helpers Folder

A package holding hundreds of generically named classes makes searching hard. Organize by domain or role:

- `booking.testdata`
- `payment.testdoubles`
- `assertions`
- `fixtures`

Small projects do not need many packages. Organize so developers can locate helpers from where they are used.

## 16. Refactoring Example: From Opaque Helper to Readable Test

Suppose the initial test is:

~~~java
@Test
void test1() {
    Scenario scenario = prepareEverything(true, false, true);
    scenario.execute();
    assertTrue(scenario.isOkay());
}
~~~

Issues:

- Test name states no behavior.
- `prepareEverything` hides states.
- Booleans have no meaning at the call site.
- `execute` does not express a business action.
- `isOkay` does not tell which expected outcome is verified.

### 16.1. Refactor to Intent-Revealing Helpers

~~~java
@Test
void rejectsPaymentForAnExpiredBooking() {
    Customer customer = anActiveCustomer();
    Trip trip = aTripWithAvailableSeat("A12");
    Booking expiredBooking = aBooking()
        .forCustomer(customer)
        .forTrip(trip)
        .withSeat("A12")
        .withStatus(BookingStatus.EXPIRED)
        .build();
    PaymentGateway payment = new ApprovedPaymentStub();
    BookingService service = new BookingService(
        new InMemoryBookingRepository(expiredBooking),
        payment
    );

    BookingResult result = service.pay(expiredBooking.id());

    assertEquals(BookingResultStatus.REJECTED, result.status());
    assertEquals(BookingStatus.EXPIRED, expiredBooking.status());
}
~~~

Now readers see the EXPIRED booking is the precondition, `pay` is the action, REJECTED is expected, and status remains EXPIRED. Factories hide details of building valid customers/trips while keeping key state visible in the test.

### 16.2. When to Extract Further?

If many tests create an EXPIRED booking the same way, you can add:

~~~java
Booking anExpiredBooking(Customer customer, Trip trip, String seat) {
    return aBooking()
        .forCustomer(customer)
        .forTrip(trip)
        .withSeat(seat)
        .withStatus(BookingStatus.EXPIRED)
        .build();
}
~~~

Yet if only one test uses it and key fields need to stay visible, keeping the builder inline can be better. Do not extract just to shave a few lines off a test.

## 17. Smells of Problematic Test Structure

| Smell | Why it causes difficulty | How to handle |
|---|---|---|
| Test names like `test1`/`test2` | Does not state behavior | Name by condition and expected outcome |
| Helpers named `prepareEverything` | Hides preconditions and side effects | Split by state/intent |
| Multiple booleans in call | Unclear what each flag means | Dedicated function names or builder |
| Helper with too many parameters | Hard to use and error-prone | Config object or smaller API |
| Test requires opening many helper layers | Main flow is fragmented | Keep focal details in test |
| Single helper does setup, act, and assert | Hard to tell what test verifies | Separate the three parts |
| `@BeforeEach` builds special state for one test | Precondition is hidden | Move specific setup into that test |
| Global mutable fixture | Order-dependent tests | Create fresh state per test |
| Factory has external side effects | Name does not match action | Clarify name and separate data creation |
| Object mother has too many scenarios | Hard to search and combine | Domain builders/factories |
| Parameterized test has heavy branching | Data table no longer expresses one rule | Split tests by behavior |
| Assertion helper checks too much | Hard to pinpoint failure | Split assertions by small concepts |
| Defaults decide what is under test | Test hides preconditions | Show key attributes in test |

## 18. Safe Test Refactoring Process

When a test is hard to read, refactor incrementally to preserve verification meaning.

1. **Identify behavior:** rewrite in one sentence stating condition and expected result.
2. **Identify AAA:** mark current setup, action, and assertion parts.
3. **Name clearly:** rename tests, variables, and helpers by domain.
4. **Expose preconditions:** bring key states out to the call site.
5. **Extract helpers by intent:** extract only repeated snippets with shared meaning.
6. **Simplify parameters:** remove boolean flags and unpredictable defaults.
7. **Check lifecycle:** verify setup/teardown creates no shared mutable state.
8. **Keep expected results independent:** do not replace assertions with vague checks to make tests pass easily.
9. **Re-run related tests:** confirm refactoring preserved behavior.
10. **Review from a newcomer's eyes:** try reading the test without opening helpers first; if unclear, revisit names and abstraction levels.

### 18.1. Refactoring Does Not Mean Rewriting Everything

Often renaming, extracting one helper, or surfacing one precondition in the test is enough. Big structural rewrites increase risk and can mask unintended changes in test meaning.

### 18.2. Verify Evidence After Refactoring

Compare:

- Tests are still discovered and executed.
- Same data and expected results are used.
- Assertions still verify the original behavior.
- No order dependencies were introduced.
- Failure messages remain diagnosable.

If the change is purely code organization, no need to write new tests just to test the helper you wrote; run the behavioral tests protecting the rule.

## 19. Practice Exercises

### Exercise 1 – Identify AAA Structure

A test creates a customer, creates a booking, calls confirm, and checks status. Classify each operation into Arrange, Act, or Assert.

**Suggested answer:** Creating customer and booking belongs to Arrange; calling confirm belongs to Act; checking status and ticket ID belongs to Assert.

### Exercise 2 – Name a Helper

Rename `setup()` that creates an ACTIVE customer with a valid email.

**Hint:** `anActiveCustomer()` or `anActiveCustomerWithVerifiedEmail()` if verified email status matters.

### Exercise 3 – Should We Extract?

Three tests repeat two lines creating an amount and a shipping fee. Both lines are clear with no complex logic. Is a helper needed?

**Answer:** Not necessarily. If the values are the focus of each test, keeping them inline helps readers understand faster.

### Exercise 4 – Fix a Helper with Booleans

The call `createCustomer(true, false, true)` does not indicate what the flags mean. Propose a fix.

**Hint:** Use named factories like `anActiveCustomer()`, `aLockedCustomer()`, or a builder with `withStatus` and `withVerifiedEmail` methods.

### Exercise 5 – Spot Hidden Setup

A `@BeforeEach` creates an EXPIRED booking, yet only one test needs this state. What should change?

**Answer:** Move creating the EXPIRED booking into that test's Arrange. Shared setup should only create dependencies or states needed by all tests.

### Exercise 6 – Choose Factory or Builder

A `Customer` has only three required fields, whereas a `Booking` has many relationships and optional states. Which should you pick?

**Hint:** Simple factory for `Customer`; builder for `Booking` if it helps show needed relationships and states.

### Exercise 7 – Parameterized Test

You need to test the same line-total calculation rule across many quantities and unit prices. Should you create multiple methods or one parameterized test?

**Answer:** If all cases test the same rule and differ mainly in input/expected, a parameterized test fits. If behaviors or preconditions differ, split into separate tests.

### Exercise 8 – Refactor an Oversized Helper

`prepareEverything()` creates customer, trip, booking, payment, sends email, and returns a scenario object. State how to make tests clearer.

**Hint:** Split factories for customer/trip/booking, create payment double separately, invoke the business action in Act, and place assertions directly in the test. Never let a setup helper execute the action under test.

### Exercise 9 – Find Hidden Preconditions

A test named `rejectsPayment()` calls `aReadyToPayBooking()`. You need to know which status the booking has and what the payment method is. How should you handle it?

**Hint:** Rename the helper or surface focal states via a builder in the test. Names and data must clearly show the booking is in a payable status with an appropriate payment method.

## 20. Test Structure Review Checklist

- [ ] Test name describes condition and expected behavior.
- [ ] Readers can recognize Arrange, Act, and Assert.
- [ ] Test has one easily identifiable main action.
- [ ] Important preconditions are visible at the call site.
- [ ] Helpers are named by business intent.
- [ ] Helpers group only logic with shared meaning, not merely similar lines of code.
- [ ] Parameters are few, clearly named, and avoid ambiguous boolean flags.
- [ ] Default values are valid, safe, and do not hide the condition under test.
- [ ] Fixture/factory/builder/object mother chosen to match complexity.
- [ ] Assertion helpers have clear scope and helpful messages.
- [ ] Helpers do not silently perform actions or side effects outside their name.
- [ ] Shared setup contains only state needed by every test.
- [ ] Tests have no order dependencies or mutable global state.
- [ ] Random data and time are controlled when affecting outcomes.
- [ ] Parameterized tests are used only for cases sharing the same rule.
- [ ] Test helpers live in the test source set and are organized by usage scope.
- [ ] Refactoring preserves expected results, behavior, and test evidence.
- [ ] Tests remain discoverable, runnable standalone, and diagnosable on failure.

## 21. Key Takeaways

**A maintainable test must show readers its initial state, main action, and expected result.** Arrange–Act–Assert or Given–When–Then keeps that story clear. Helpers, fixtures, factories, and builders should only hide unimportant details while keeping the conditions determining the test's meaning visible.

Extract by shared intent rather than line duplication count. Name helpers by domain, avoid long parameter lists and ambiguous boolean flags, keep test-specific setup inline when it is focal, and use parameterized tests when multiple inputs verify the same rule. A few clear duplicated lines often beat a confusing abstraction.

When refactoring, prefer small changes, keep expected results independent, and re-run related behavioral tests. Reuse is valuable when it lowers change cost while still helping readers understand the test faster. Good structure is not about making tests short at all costs; it makes test intent and evidence clear.