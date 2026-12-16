# Structuring Tests with Arrange–Act–Assert

> **Learning Objectives:** After completing this lesson, learners will be able to (1) explain Arrange–Act–Assert (AAA) and the purpose of each phase; (2) prepare fixtures, preconditions, and dependencies without obscuring the behavior under test; (3) place one primary action in the Act phase and verify outcomes in the Assert phase; (4) distinguish assertions on return values, state, and side effects; (5) organize setup/teardown in JUnit 5 so tests remain independent and clean up safely; (6) write clear assertions with diagnostic messages tied to the contract; (7) split tests by meaningful behavior or rule; (8) use parameterized tests for cases sharing the same structure; (9) test asynchronous behavior using conditions and deadlines instead of arbitrary sleeps; (10) refactor a long, hard-to-read test into descriptive AAA tests; and (11) spot anti-patterns that make tests hard to understand, flaky, or falsely reassuring.

This lesson belongs to the **Comprehensive Practice** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing fundamentals from distinguishing *error – defect – failure* and *verification – validation*, testing levels and types, to designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and assessing risk-based coverage. This lesson introduces a simple structure for organizing test cases so readers immediately recognize initial conditions, the executed behavior, and the evidence proving the outcome.

## 1. What is Arrange–Act–Assert?

**Arrange–Act–Assert (AAA)** is a way of structuring a test into three phases:

1. **Arrange:** prepare objects, dependencies, data, and initial state.
2. **Act:** execute the behavior under test.
3. **Assert:** verify observed outcomes against expected results.

Basic pattern:

~~~java
@Test
void waivesShippingFeeAtThreshold() {
    // Arrange
    ShippingFeeCalculator calculator =
        new ShippingFeeCalculator(500_000, 30_000);
    int orderTotal = 500_000;

    // Act
    int actualFee = calculator.calculate(orderTotal);

    // Assert
    assertEquals(0, actualFee);
}
~~~

The Arrange phase creates a calculator with a 500,000 VND free-shipping threshold and prepares an order total right at the threshold. The Act phase invokes the fee calculation once. The Assert phase verifies the result is 0 per the stated rule.

AAA is not mandatory syntax of JUnit or any framework. It is a mental convention that keeps tests structured, readable, diagnosable, and reviewable.

### 1.1. Why split into three phases?

When a test fails, readers need quick answers to:
- What were the initial conditions?
- Which behavior was just executed?
- What was the expected result and where did the actual result differ?

If setup, actions, assertions, and cleanup are tangled together, readers must trace many lines just to understand the test. AAA creates clear visual and cognitive boundaries, cutting reading and investigation time.

### 1.2. AAA does not require each phase to be a single line

Arrange can span multiple steps if a behavior needs several preconditions. Assert can contain multiple assertions if they jointly verify one outcome or invariant.

Key points:
- Arrange should not silently execute the primary behavior under test;
- Act should highlight the target action;
- Assert should verify the right contract and related side effects;
- a test should not chain multiple independent scenarios together.

## 2. Arrange: preparing conditions and fixtures

Arrange establishes the input state a test needs to exercise a behavior. This is where you place:
- the object or service under test;
- inputs;
- fixtures and test data;
- fake or real dependencies suited to the test level;
- controllable clocks, random sources, or ID generators;
- initial state in repositories/databases;
- required configuration and permissions.

### 2.1. Prepare preconditions explicitly

A good test makes it obvious why the inputs lead to the expected result.

Example rules:
- orders of 500,000 VND or more get free shipping;
- orders below the threshold pay 30,000 VND.

~~~java
@Test
void chargesShippingBelowFreeShippingThreshold() {
    // Arrange
    ShippingFeeCalculator calculator =
        new ShippingFeeCalculator(500_000, 30_000);
    int orderTotal = 499_999;

    // Act
    int actualFee = calculator.calculate(orderTotal);

    // Assert
    assertEquals(30_000, actualFee);
}
~~~

The test name, input data, and assertion all describe one behavior: an order below the threshold pays a fee. Readers do not have to guess why 499,999 was chosen.

### 2.2. Test data must fit the goal

Do not use a large, complex dataset when a test only needs a simple condition. Extra data increases:
- investigation noise on failure;
- unnecessary dependencies;
- setup errors;
- difficulty understanding expected results.

Conversely, data must be sufficient to reproduce realistic conditions. If a test verifies a transaction between order and payment, an in-memory object cannot fully substitute for database integration.

### 2.3. What is a fixture?

A **fixture** is the data, objects, dependencies, or state prepared so a test can run. A fixture can be:
- objects created directly inside the test;
- builders or factories;
- fake repositories;
- test database records;
- temporary files;
- database/broker containers;
- test accounts;
- fake clocks;
- messages seeded onto a queue.

Fixtures should have clear ownership. Tests must know who creates, uses, and cleans up the resource.

### 2.4. Keep fixtures small and meaningful

Example builder for a booking:

~~~java
final class BookingFixture {
    static Booking pending(String id, String slotId) {
        return new Booking(
            id,
            slotId,
            BookingStatus.PENDING
        );
    }
}
~~~

Inside the test:

~~~java
@Test
void confirmsPendingBooking() {
    // Arrange
    Booking booking = BookingFixture.pending("B-101", "S-9");
    InMemoryBookingRepository repository =
        new InMemoryBookingRepository();
    repository.save(booking);

    // Act
    Booking result = service.confirm("B-101");

    // Assert
    assertEquals(BookingStatus.CONFIRMED, result.status());
}
~~~

This illustrative example assumes `service` and fixtures are configured in the test class. Factories should only hold common defaults; fields important to the test must remain visible at the call site so preconditions are not hidden.

### 2.5. Avoid overly clever fixtures

A fixture becomes hard to understand if it:
- calls multiple services on its own;
- creates unintended side effects;
- has unclear boolean flags;
- infers data from global state;
- embeds its own business logic;
- depends on the execution order of other tests.

Fixtures should help construct state, not replace the behavior under test.

## 3. Act: executing the behavior under test

Act is the step that triggers the behavior the test wants to verify. Normally, highlight a single primary call or operation.

Example:

~~~java
// Act
PaymentResult result = paymentService.charge(command);
~~~

Readers immediately see what is being tested: the `charge` behavior for that command.

### 3.1. One primary action keeps the test focused

If a single test sequentially:
1. creates an account;
2. logs in;
3. creates an order;
4. pays;
5. cancels the order;
6. issues a refund;

then when it fails, it is unclear which behavior is being protected. This may be a valid E2E workflow, yet it requires naming and assertions aligned with the workflow goal. For unit or service tests, split behaviors into independent tests.

### 3.2. Act can be asynchronous

An action may return:
- `Future`;
- `CompletableFuture`;
- `CompletionStage`;
- publisher/stream;
- background job ID;
- HTTP response acknowledging receipt.

In that case, Act triggers the behavior and captures the handle/reference needed. Assert must wait for the proper completion condition per contract, rather than assuming returning from the call means all side effects finished.

### 3.3. Do not place assertions in the middle of Act

Some tests invoke a behavior and check intermediate steps before calling another behavior. That may fit a multi-step workflow, but blurs AAA boundaries.

If a workflow involves multiple independently meaningful actions, consider:
- splitting into separate tests;
- using a descriptively named workflow test;
- or testing each transition through a focused abstraction.

Do not turn a test into a long script simply to test multiple features in one run.

## 4. Assert: verifying results and evidence

Assert compares actual results against expected results based on requirements, contracts, invariants, or the test basis.

You can verify:
- return value;
- exceptions or error codes;
- state after the action;
- persisted records;
- emitted events;
- dependency calls with expected arguments;
- non-occurrence of prohibited side effects;
- counts or ordering per contract;
- completion within a deadline;
- invariants across multiple objects.

### 4.1. Assertions must express what needs protection

Weak example:

~~~java
assertTrue(result != null);
~~~

This assertion only proves the object is non-null. It does not prove payment was approved, had the right amount, or linked to the right order.

Clearer assertions:

~~~java
assertEquals(PaymentStatus.APPROVED, result.status());
assertEquals(500_000, result.amount());
assertEquals("O-100", result.orderId());
~~~

Add only assertions belonging to the same behavior and contract. Do not assert every unrelated field, as that makes tests brittle.

### 4.2. Assert both return value and state

A method might return the right result without persisting state properly. If the behavior contract requires both, verify both.

Example:

~~~java
// Act
Booking result = service.confirm("B-101");

// Assert
assertEquals(BookingStatus.CONFIRMED, result.status());
assertEquals(
    BookingStatus.CONFIRMED,
    repository.findById("B-101").orElseThrow().status()
);
~~~

These are two observations of the same booking confirmation behavior: the response and persisted state. Checking only the return value can miss a database persistence bug.

### 4.3. Assert side effects

A side effect is an external change or interaction beyond the return value:
- database writes;
- event publishing;
- sending notifications;
- calling a payment provider;
- creating files;
- updating caches;
- writing audit records.

For example, if confirming a booking must publish an event:

~~~java
assertEquals(1, publisher.publishedEvents().size());
assertEquals("B-101", publisher.publishedEvents().get(0).bookingId());
~~~

Verify meaningful side effects per contract. Avoid asserting every private helper call or unpromised internal call order.

### 4.4. Assert that prohibited side effects did not occur

Important behaviors often involve preventing actions:
- declined payment does not charge;
- unauthorized user cannot read data;
- failed validation writes no records;
- duplicate request creates no second transaction.

Example:

~~~java
assertEquals(PaymentStatus.DECLINED, result.status());
assertEquals(0, gateway.chargeCount());
assertTrue(repository.findByOrderId("O-100").isEmpty());
~~~

Do not check only error messages. Verify invariants and prohibited side effects when protecting against those risks.

### 4.5. Assertions need an independent oracle

Expected values should not come from the implementation under test in a way that repeats the same bug.

For example, do not call the fee calculator again to get expected fees if it shares the same production logic. Compute expected values from confirmed rules or an independent decision table.

## 5. JUnit 5: common assertions

JUnit Jupiter provides assertions suited to various result types.

### 5.1. Equality checks

~~~java
assertEquals(expected, actual);
assertEquals(expected, actual, "Description of expected condition");
~~~

For money, align representation and rounding. Whether using integer minor units or decimals, assertions must follow the currency contract.

### 5.2. Multiple assertions on one outcome with `assertAll`

~~~java
assertAll(
    () -> assertEquals("O-100", result.orderId()),
    () -> assertEquals(PaymentStatus.APPROVED, result.status()),
    () -> assertEquals(500_000, result.amount())
);
~~~

`assertAll` runs every assertion in the group and reports all failures together. Group only assertions checking the same behavior or result object. Do not use `assertAll` to bundle unrelated scenarios.

### 5.3. Checking exceptions

~~~java
@Test
void rejectsNegativeAmount() {
    // Arrange
    PaymentService service = new PaymentService(fakeGateway);
    PaymentCommand command =
        new PaymentCommand("O-100", -1);

    // Act + Assert
    InvalidAmountException error = assertThrows(
        InvalidAmountException.class,
        () -> service.charge(command)
    );

    assertEquals("AMOUNT_MUST_BE_NON_NEGATIVE", error.code());
}
~~~

When an exception itself is the expected outcome, action and assertion can sit inside `assertThrows`. Still prepare inputs clearly in Arrange and verify meaningful error type/code in Assert.

### 5.4. Checking collections

~~~java
assertEquals(2, results.size());
assertIterableEquals(expectedIds, actualIds);
assertTrue(results.stream().allMatch(Order::isValid));
~~~

Choose assertions reflecting the contract:
- if order matters, compare order;
- if the contract only specifies a set of elements, compare sets;
- if no ordering is guaranteed, do not enforce an arbitrary order.

### 5.5. Failure messages

Good assertions tell readers expected, actual, the test case or business rule, and relevant data IDs.

~~~java
assertEquals(
    30_000,
    actualFee,
    () -> "Shipping fee for orders below threshold must be 30,000 VND"
);
~~~

Do not dump entire logs or sensitive data into failure messages.

## 6. One behavior per test

The “one behavior per test” principle ensures each test answers one clear question. It does not mean each test may have only one assertion.

For example, the behavior “reject payment when amount is negative” may verify:
- exception type;
- error code;
- gateway was not called;
- order state remained unchanged.

These assertions jointly prove one behavior and one invariant.

### 6.1. Split tests by distinct condition or rule

Avoid writing tests like:

~~~java
@Test
void paymentScenarios() {
    assertEquals(PaymentStatus.APPROVED, service.charge(validCommand()).status());
    assertEquals(PaymentStatus.DECLINED, service.charge(declinedCommand()).status());
    assertThrows(InvalidAmountException.class,
        () -> service.charge(negativeCommand()));
}
~~~

This test checks multiple scenarios. If the second assertion fails, the negative case never runs. The test name also hides which scenario is protected.

Split into:
- `approves a valid payment`;
- `returns declined for a declined provider response`;
- `rejects a negative amount without calling the gateway`.

### 6.2. One test can check multiple related consequences

For instance, after a `confirm` command:
- booking transitions to confirmed;
- one `BookingConfirmed` event is emitted;
- the event carries the right booking ID.

These are related consequences of one command. They belong in one test because they collectively verify the `confirm` behavior.

### 6.3. Do not split mechanically too finely

If a test has only a trivial assertion yet requires standing up an entire system, excessive splitting duplicates fixtures and hurts maintainability. Use fixtures or parameterized tests to keep structure without losing focus.

## 7. Setup, fixtures, and teardown in JUnit 5

JUnit 5 provides lifecycle annotations to organize preparation and cleanup.

### 7.1. `@BeforeEach` and `@AfterEach`

- `@BeforeEach`: runs before every test method.
- `@AfterEach`: runs after every test method, even if the test fails.
- Ideal for creating fresh fixtures and cleaning up per-test resources.

~~~java
class BookingServiceTest {
    private InMemoryBookingRepository repository;
    private RecordingEventPublisher publisher;
    private BookingService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryBookingRepository();
        publisher = new RecordingEventPublisher();
        service = new BookingService(repository, publisher);
    }

    @AfterEach
    void tearDown() {
        repository.clear();
        publisher.clear();
    }
}
~~~

This example uses in-memory fixtures that can be reset. For resources with explicit lifecycles like files, sockets, or containers, prefer try-with-resources, JUnit extensions, or dedicated resource management APIs.

### 7.2. `@BeforeAll` and `@AfterAll`

- `@BeforeAll`: runs once before all tests in the class.
- `@AfterAll`: runs once after all tests.

By default, these methods must be `static`. You can use `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` to use instance methods, provided you understand instance lifecycle and shared state.

Use for expensive, immutable, or safely shareable resources, such as a shared database container. Do not store shared mutable test data if tests could interfere with each other.

### 7.3. `@TestInstance` and shared state

With the default `PER_METHOD` lifecycle, JUnit creates a new test class instance per test method. With `PER_CLASS`, the same instance is reused across test methods.

If using `PER_CLASS`:
- avoid holding mutable state across tests;
- reset fixtures explicitly;
- never depend on execution order;
- ensure parallel test execution has no data contention.

Never use class-level state to pass results from one test to another.

### 7.4. `@TempDir` and temporary resources

JUnit 5 supports `@TempDir` to create a temporary directory for a test:

~~~java
@Test
void writesReportToTemporaryDirectory(@TempDir Path tempDir) throws IOException {
    // Arrange
    Path report = tempDir.resolve("report.txt");
    ReportWriter writer = new ReportWriter();

    // Act
    writer.write(report, "daily-summary");

    // Assert
    assertTrue(Files.exists(report));
    assertEquals("daily-summary", Files.readString(report));
}
~~~

The temporary directory's lifecycle is managed by JUnit. This keeps tests independent and prevents overwriting files in a shared workspace.

### 7.5. Teardown must not mask the original failure

If a test fails in Assert and cleanup also fails, cleanup errors can obscure logs. Cleanup should:
- clean only resources owned by the test;
- be idempotent so running multiple times is safe;
- never delete another run's data;
- log clearly which resource failed to clean up;
- avoid masking the original exception if the framework manages exception suppression.

For shared databases, clean up by namespace or transaction; never wipe entire tables to clean a test.

## 8. Fixtures, factories, and helpers: where to put them?

There are three common organization levels.

### 8.1. Fixture inline inside the test

Best when data is small and specific:

~~~java
@Test
void rejectsExpiredCoupon() {
    // Arrange
    Coupon coupon = new Coupon(
        "SAVE10",
        LocalDate.of(2030, 1, 1),
        LocalDate.of(2030, 1, 31)
    );
    LocalDate today = LocalDate.of(2030, 2, 1);
    CouponValidator validator = new CouponValidator();

    // Act
    ValidationResult result = validator.validate(coupon, today);

    // Assert
    assertEquals(ValidationCode.EXPIRED, result.code());
}
~~~

Dates are fixed so the test does not depend on when it runs. If logic reads the system clock, inject a `Clock` dependency and use `Clock.fixed`.

### 8.2. Factory or builder

Use when an object has many fields, mostly with valid defaults:

~~~java
final class OrderBuilder {
    private String id = "O-100";
    private int total = 300_000;
    private OrderStatus status = OrderStatus.DRAFT;

    OrderBuilder withId(String value) {
        id = value;
        return this;
    }

    OrderBuilder withTotal(int value) {
        total = value;
        return this;
    }

    OrderBuilder withStatus(OrderStatus value) {
        status = value;
        return this;
    }

    Order build() {
        return new Order(id, total, status);
    }
}
~~~

Inside the test, override only meaningful properties:

~~~java
Order order = new OrderBuilder()
    .withTotal(500_000)
    .build();
~~~

Avoid builders with dozens of obscure defaults. Fields affecting expected results must remain visible in the test.

### 8.3. Helper methods

Helpers are useful when:
- a setup snippet repeats often;
- the helper name describes the state created;
- the helper does not hide the primary behavior;
- changing the helper does not unexpectedly alter the meaning of other tests.

Examples of clear names:
- `aPendingBooking()`;
- `anActiveMember()`;
- `aPaymentProviderReturningTimeout()`;
- `anOrderWithTotal(500_000)`.

Vague names like `prepare()`, `setupData()`, or `doStuff()` do not help readers understand the fixture.

## 9. Parameterized tests: many inputs, one behavior

Parameterized tests let you run the same test structure across multiple datasets. This is ideal when several cases check the same rule.

JUnit 5 provides `@ParameterizedTest` and sources like `@ValueSource`, `@CsvSource`, `@MethodSource`, and `@EnumSource`.

### 9.1. `@CsvSource` for small input/output tables

~~~java
@ParameterizedTest
@CsvSource({
    "0, 30000",
    "499999, 30000",
    "500000, 0",
    "500001, 0"
})
void calculatesShippingFeeAtBoundaries(int total, int expectedFee) {
    // Arrange
    ShippingFeeCalculator calculator =
        new ShippingFeeCalculator(500_000, 30_000);

    // Act
    int actualFee = calculator.calculate(total);

    // Assert
    assertEquals(expectedFee, actualFee);
}
~~~

Each row is a case of the same behavior: fee calculation around the threshold. The test name and parameters distinguish the inputs.

### 9.2. `@MethodSource` for objects or complex data

~~~java
static Stream<Arguments> invalidAmounts() {
    return Stream.of(
        Arguments.of(-1, "AMOUNT_NEGATIVE"),
        Arguments.of(Integer.MIN_VALUE, "AMOUNT_NEGATIVE")
    );
}

@ParameterizedTest
@MethodSource("invalidAmounts")
void rejectsInvalidAmounts(int amount, String expectedCode) {
    // Arrange
    PaymentService service = new PaymentService(fakeGateway);

    // Act + Assert
    InvalidAmountException error = assertThrows(
        InvalidAmountException.class,
        () -> service.charge(new PaymentCommand("O-100", amount))
    );

    assertEquals(expectedCode, error.code());
}
~~~

Method sources suit data needing object builders or multiple fields. Use clear argument names or display names so test reports remain readable.

### 9.3. When not to use parameterized tests?

Do not use parameterized tests just to cram unrelated behaviors into one method. If each case needs vastly different setup, actions, or assertions, separate tests are clearer.

Nor should parameterized tests generate hundreds of unreadable rows from a giant CSV. For complex datasets, use named arguments or clearly structured test factories.

### 9.4. Boundary data and decision tables

Parameterized tests fit well for:
- below threshold;
- at threshold;
- above threshold;
- empty input;
- maximum input;
- valid/invalid states;
- combinations of logical conditions.

However, test cases must derive from requirements and risks, not random extra inputs added just to inflate numbers.

## 10. Testing asynchronous behavior with conditions and deadlines

An asynchronous action may finish after the initiating method returns. Tests must wait for a meaningful condition while bounding wait time so they never hang indefinitely.

### 10.1. With `CompletableFuture`

~~~java
@Test
void completesPaymentWithinDeadline() throws Exception {
    // Arrange
    PaymentService service = new PaymentService(fakeGateway);
    PaymentCommand command = new PaymentCommand("O-100", 500_000);

    // Act
    CompletableFuture<PaymentResult> future =
        service.chargeAsync(command);

    // Assert
    PaymentResult result = future.get(2, TimeUnit.SECONDS);
    assertEquals(PaymentStatus.APPROVED, result.status());
}
~~~

Using `get` with a timeout ensures the test finishes within a defined deadline. If exceeded, it throws `TimeoutException`. Distinguish the test's timeout from dependency timeouts permitted by contract.

### 10.2. With eventual consistency

If a command emits an event and a read model updates afterward, do not use a fixed sleep followed by a single read:

~~~java
Thread.sleep(1000);
assertEquals(expectedStatus, repository.findStatus(id));
~~~

The test may fail when the environment runs slower than a second, or waste time when updates complete sooner.

Instead, wait for the condition with a deadline:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertEquals(
            BookingStatus.CONFIRMED,
            repository.findStatus("B-101")
        )
    );
~~~

This example uses Awaitility, which requires adding its dependency to the test project. Without it, you can write a polling helper with a deadline based on a monotonic clock. Either way, timeouts must come from contracts or defined environment bounds.

### 10.3. Wait for the right condition, not arbitrarily

The condition can be:
- future completion;
- job reaching `completed` status;
- event with a specific correlation ID arriving;
- record reaching expected state;
- queue holding expected message count;
- callback received.

Do not wait on generic conditions like “some data exists” when the test needs to verify a specific operation ID or state.

### 10.4. Verifying asynchronous side effects

When checking emails/events/jobs:
- correlate via correlation ID;
- wait for the exact message or record;
- verify side-effect count;
- verify duplicate handling per contract;
- enforce a deadline;
- clean up resources after collecting evidence.

If the test runner retries the entire test after a timeout, side effects from the first attempt may linger. Use idempotency or dedicated namespaces before retrying a scenario.

## 11. Refactoring a long test into AAA structure

### 11.1. Before refactoring: mixed behaviors

~~~java
@Test
void bookingFlow() throws Exception {
    var repository = new InMemoryBookingRepository();
    var publisher = new RecordingEventPublisher();
    var service = new BookingService(repository, publisher);

    repository.save(new Booking("B-101", "S-9", BookingStatus.PENDING));

    var result = service.confirm("B-101");
    assertNotNull(result);
    assertEquals(BookingStatus.CONFIRMED, result.status());

    var events = publisher.publishedEvents();
    assertEquals(1, events.size());
    assertEquals("B-101", events.get(0).bookingId());

    repository.save(new Booking("B-102", "S-10", BookingStatus.PENDING));
    var second = service.cancel("B-102");
    assertEquals(BookingStatus.CANCELLED, second.status());

    assertEquals(2, repository.count());
}
~~~

This test checks at least two behaviors: confirm and cancel. The name `bookingFlow` hides the goal. If the event assertion fails, the cancel scenario never executes. The final `count == 2` assertion does not clarify any meaningful invariant.

### 11.2. After refactoring: one behavior per test

~~~java
class BookingServiceTest {
    private InMemoryBookingRepository repository;
    private RecordingEventPublisher publisher;
    private BookingService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryBookingRepository();
        publisher = new RecordingEventPublisher();
        service = new BookingService(repository, publisher);
    }

    @Test
    void confirmsPendingBookingAndPublishesEvent() {
        // Arrange
        Booking booking =
            new Booking("B-101", "S-9", BookingStatus.PENDING);
        repository.save(booking);

        // Act
        Booking result = service.confirm("B-101");

        // Assert
        assertAll(
            () -> assertEquals(
                BookingStatus.CONFIRMED,
                result.status()
            ),
            () -> assertEquals(
                BookingStatus.CONFIRMED,
                repository.findById("B-101").orElseThrow().status()
            ),
            () -> assertEquals(1, publisher.publishedEvents().size()),
            () -> assertEquals(
                "B-101",
                publisher.publishedEvents().get(0).bookingId()
            )
        );
    }

    @Test
    void cancelsPendingBooking() {
        // Arrange
        repository.save(
            new Booking("B-102", "S-10", BookingStatus.PENDING)
        );

        // Act
        Booking result = service.cancel("B-102");

        // Assert
        assertEquals(BookingStatus.CANCELLED, result.status());
    }
}
~~~

After refactoring:
- test names describe behaviors;
- Arrange creates only the booking needed;
- Act holds one primary command;
- Assert checks outcomes and related side effects;
- a confirm failure no longer blocks the cancel test;
- shared setup holds only dependencies, while key preconditions remain visible inside each test.

### 11.3. Do not refactor just to add three comments

AAA is a tool for clarity. Adding `Arrange`, `Act`, `Assert` comments while keeping multiple behaviors, hidden side effects, and vague helpers does not genuinely improve the test.

Blank lines or descriptive helpers can replace comments. What matters is readable structure.

## 12. Common anti-patterns

| Anti-pattern | Why it is problematic | Improvement |
|---|---|---|
| Multiple unrelated behaviors in one test | Failure masks later scenarios, vague test name | Split tests by behavior |
| Overly complex Arrange logic | Setup is hard to read and can harbor bugs | Use small fixtures, clear factories |
| Multiple independent commands in Act | Unclear which command caused failure | One main action or clearly named workflow |
| Weak assertions like not-null | Fails to protect the contract | Assert values, state, and invariants |
| Expected derived from the same implementation | Test repeats the same bug | Independent expected from rules |
| Asserting every internal field | Test breaks easily on refactoring | Assert only promised behaviors |
| Fixed sleep | Flaky and wastes time | Wait for conditions with deadlines |
| Shared mutable fixtures | Order-dependent or parallel failures | Fresh fixtures or dedicated namespaces |
| Global teardown wipes | Can break other tests | Clean up by resource owner |
| Vague helper names | Hides preconditions | Names describing created state |
| Catching exceptions and passing | Masks real failures | Use `assertThrows` or let exceptions fail |
| Retrying until pass | Masks flaky or product defects | Preserve first attempt and classify |
| One test spanning too many layers | Slow and hard to localize | Split evidence by test level |
| Parameterizing different behaviors | Messy setup/assertions | Separate tests or structured data sources |
| Assertions relying on unguaranteed order | Random failures | Check sets or contracted ordering |
| Cleanup inside Assert | Mixes verification with teardown | Use lifecycle/resource management |

## 13. AAA test review checklist

**Arrange**
- [ ] Are test objective and preconditions clear?
- [ ] Do inputs accurately represent the case under test?
- [ ] Are fixtures minimal with clear ownership?
- [ ] Are dependencies chosen properly (real/fake/stub)?
- [ ] Are clock/random/state controlled when needed?
- [ ] Are any setup side effects documented?

**Act**
- [ ] Does the primary action stand out clearly?
- [ ] Does the test invoke the exact behavior under test?
- [ ] Are multiple independent scenarios avoided in one test?
- [ ] Do async operations provide a handle or correlation ID to observe?

**Assert**
- [ ] Do expected values have an independent source?
- [ ] Do assertions verify the contract accurately?
- [ ] Are required state or side effects verified?
- [ ] Are prohibited side effects verified when risky?
- [ ] Are failure messages sufficiently diagnostic?
- [ ] Are non-contract implementation details avoided?

**Lifecycle and stability**
- [ ] Are fixtures freshly created or safely reset?
- [ ] Does teardown clean only the test's resources?
- [ ] Is the test stable both standalone and in parallel?
- [ ] Do async tests use conditions and deadlines?
- [ ] Are arbitrary sleeps, masking retries, or catch-alls avoided?
- [ ] Can others understand the test without reading all production code?

## 14. Practice exercise: writing tests for booking confirmation

### Context

A `BookingService` has these behaviors:
- only `PENDING` bookings can be confirmed;
- upon successful confirmation, booking transitions to `CONFIRMED`;
- service emits exactly one `BookingConfirmed` event;
- `CANCELLED` bookings cannot be confirmed;
- if booking does not exist, service throws `BookingNotFoundException`;
- event processing may be asynchronous in integration tests.

### 14.1. Tasks

1. Write an AAA test for successful confirmation.
2. Identify the fixtures needed in Arrange.
3. Write assertions for return value, persisted state, and event.
4. Write a separate test for an already-cancelled booking.
5. Write a separate test for a non-existent booking using `assertThrows`.
6. Identify which tests could use parameterized testing.
7. If events are processed asynchronously by consumers, pick the condition and deadline to await.
8. Define safe cleanup for bookings and events.
9. Name assertions that are implementation details to avoid checking.
10. Explain why confirm and cancel should not be merged into one test.

### 14.2. Design hints

**Successful confirm test**
- Arrange: create fresh repository, recording event publisher, save a `PENDING` booking.
- Act: call `service.confirm(id)`.
- Assert: result `CONFIRMED`, repository stores `CONFIRMED`, exactly one event with matching booking ID.

**Cancelled booking test**
- Arrange: save a `CANCELLED` booking.
- Act + Assert: `assertThrows(InvalidBookingStateException.class, ...)`; verify no `BookingConfirmed` event emitted.

**Not found test**
- Arrange: empty repository.
- Act + Assert: verify `BookingNotFoundException` and appropriate error code.

**Parameterized**
- Can be used for multiple input states sharing the “cannot be confirmed” rule, if all expect the same exception and side effects.
- Do not merge success and not-found cases if setup/assertions differ substantially.

**Async event**
- Await an event with the right correlation/booking ID within the contracted deadline.
- Avoid fixed `Thread.sleep`.
- Verify logical event count and duplicate semantics.

**Cleanup**
- Use dedicated repositories/test namespaces.
- Delete only bookings and events created by the test.
- Do not purge shared queues or databases.

### Self-check questions

1. What are the three phases of AAA?
2. Why must Arrange expose preconditions?
3. How does a fixture differ from single test data values?
4. What characteristics should Act have?
5. Is asserting the return value sufficient when a behavior creates side effects?
6. Can a test have multiple assertions and still follow one behavior per test?
7. When use `@BeforeEach` instead of creating fixtures per test?
8. What risk do `@BeforeAll` and `@AfterAll` carry with mutable shared state?
9. How does `@TempDir` help?
10. When use `assertAll`?
11. What does `assertThrows` verify?
12. When are parameterized tests appropriate?
13. Why do fixed sleeps cause flaky tests?
14. What conditions and limits should async tests await?
15. Why must teardown respect ownership?
16. When split a long test into multiple tests?
17. Why shouldn't expected values be computed by the same implementation?
18. Which assertions make tests brittle?

**Answer guide:** (1) Arrange prepares, Act executes, Assert verifies. (2) So readers know which input/state produces expected results. (3) A fixture is the supporting set of data/dependencies/state; test data is the specific values within it. (4) Highlight one primary behavior. (5) No, if the contract requires persistence/events/side effects. (6) Yes, if assertions jointly prove one behavior or invariant. (7) Use `@BeforeEach` for shared dependencies/baseline; keep test-specific data near each test. (8) Tests can interfere via state and order. (9) Creates a lifecycle-managed temporary directory. (10) When multiple assertions describe one outcome. (11) Exception type, plus details/codes if checked further. (12) When one behavior has many input/output cases. (13) Execution times vary and tests wait longer than necessary. (14) Await contracted state/event/future with a deadline. (15) Avoid deleting another test's or shared environment's resources. (16) When a test checks multiple independent behaviors or its name cannot describe a single goal. (17) Because the test may repeat the same defect. (18) Asserting private calls, unpromised ordering, or non-contract fields.

## 15. Final checklist: can a test be reviewed quickly?

- [ ] Does the test name state the behavior and key conditions?
- [ ] Can readers immediately spot Arrange, Act, and Assert?
- [ ] Does setup avoid obscuring the primary action?
- [ ] Is test data justified and reproducible?
- [ ] Do fixtures/helpers have descriptive names?
- [ ] Does Act focus on one command or named workflow?
- [ ] Do assertions verify independent expected results and needed side effects?
- [ ] Does failure output report actual/expected and resource IDs?
- [ ] Is the test independent of execution order and other tests?
- [ ] Does cleanup avoid harming data outside its ownership?
- [ ] Do parameterized cases remain readable?
- [ ] Do async waits use conditions and deadlines?
- [ ] Are sleeps, masking retries, and catch-alls absent?
- [ ] Does the test verify behavior rather than locking implementation?
- [ ] Can others understand the test without reading all production code?

---

**Key Takeaways:** Arrange–Act–Assert lets readers quickly see initial conditions, the executed behavior, and outcome evidence. Arrange prepares fixtures and preconditions; Act highlights one primary behavior; Assert checks outputs, state, and side effects per contract. Setup/teardown must manage lifecycle and ownership safely; assertions must be strong without locking implementation details. Use parameterized tests for multiple inputs to the same rule, and conditions with deadlines for asynchronous behaviors. **A good test does not merely run: readers must understand which behavior it protects, why the expected result is right, and what a failure points to for investigation.**
