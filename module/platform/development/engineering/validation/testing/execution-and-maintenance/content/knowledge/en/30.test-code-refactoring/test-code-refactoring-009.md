# Refactoring Incrementally While Preserving Verification Value

Test code requires maintenance just like production code. Over time, tests accumulate duplicated data setup, unclear names, run-order dependencies, or helpers that obscure conditions and verification targets. These problems make tests hard to read, hard to modify, and prone to unreliability. However, test refactoring carries a special requirement: structure may change, yet verification value must be preserved.

Verification value is a test's ability to detect the faulty behavior it was designed to guard against. A test remaining green after refactoring does not by itself prove that value was kept. Assertions may have been removed, data may no longer trigger failure conditions, mocks may bypass critical dependencies, or CI may no longer select the test to run.

Within **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, incremental test code refactoring keeps test suites readable, stable, and traceable while continuing to protect existing contracts, invariants, and business flows. This lesson explains how to identify what must be preserved, establish a baseline, execute small changes, verify equivalence, and avoid refactorings that weaken verification evidence.

## 1. Purpose of Refactoring Test Code

Refactoring test code means changing its internal structure to improve readability, maintainability, reusability, and diagnosability while keeping verification meaning intact.

Common goals:

- Clarify which behavior a test verifies.
- Eliminate duplicated setup while preserving key data and conditions.
- Name tests, fixtures, and helpers after business meaning.
- Reduce coupling between tests.
- Separate preparation, action, and assertions.
- Make failures easier to diagnose.
- Reduce test complexity without hiding the logic under test.
- Keep tests discoverable, selectable, and executable in CI.

Refactoring is not an opportunity to alter expected behavior, remove inconvenient assertions, or make tests pass by relaxing conditions. When product requirements change, that is a behavioral change requiring separate review and acceptance evidence.

## 2. Verification Value That Must Be Preserved

Before editing a test, identify what gives the test its value:

1. **Objective:** Which requirement, contract, or invariant does the test protect?
2. **Condition:** Which state and data trigger the behavior under test?
3. **Action:** Which API, command, or interaction does the test invoke?
4. **Expected result:** Which outcome must hold?
5. **Assertions:** Which parts of the outcome and side effects does the test verify?
6. **Scope:** At which layer does the test run, and which components does it depend on?
7. **Sensitivity:** If the faulty behavior returns, will the test fail?
8. **Executability:** Will CI still discover and select the test?

Do not merely count assertions before and after. One comprehensive assertion can replace several detailed assertions if it checks the exact same invariant; conversely, a single assertion can be weaker than multiple specific ones. Compare the meaning of the evidence, not just lines of code.

## 3. Distinguishing Test Refactoring from Requirement Changes

Three types of changes must be distinguished:

| Change Type | Example | How to Handle |
|---|---|---|
| Structural test refactoring | Extracting fixtures, renaming tests, splitting helpers | Preserve behavior and assertions |
| Verification scope change | Adding boundary cases, adding side-effect assertions | Document the new goal and evidence |
| Expected behavior change | API contract change, pricing rule change | Update requirements and expected results via review |

If a single PR both changes production behavior and restructures the entire test suite, it becomes very hard to tell where new passes or failures originate. Whenever possible, separate behavioral changes and structural changes into distinct review steps.

If combining them is unavoidable, state clearly which assertions changed due to the new contract and which were only moved or rewritten.

## 4. Establishing a Baseline Before Editing

A baseline is evidence of test suite state prior to refactoring. It helps catch unintended shifts and identify tests that were already flaky or unstable.

Record:

- Commit SHA and test suite revision.
- Test inventory and selection policy.
- Planned, selected, discovered, and executed test counts.
- Pass, fail, skipped, blocked, and interrupted results.
- First-attempt pass rate and retry rate, if available.
- Runtime by suite or shard.
- Artifacts from any existing failures.
- Coverage or mutation results if the project tracks those metrics.
- Currently quarantined tests and active exceptions.

Run the baseline in an appropriate environment and save the run ID. If tests are already failing, investigate or record that status before refactoring. Never use an unstable baseline as proof that new edits degraded or improved the suite.

## 5. Choosing Small, Reviewable Scopes

Start with a cluster of tests sharing the same issue, such as duplicated setup in one class or a shared fixture in one module.

A small scope should have:

- One concrete structural goal.
- One group of tests with clear ownership.
- One clear before/after verification method.
- One independently reviewable change.
- A simple rollback if verification value is found to drop.

Do not begin by renaming files, moving directories, rewriting fixtures, and changing frameworks simultaneously. Overly broad changes make diffs hard to read and obscure semantic shifts.

## 6. Incremental Refactoring Workflow

A safe cycle:

1. Pick a test or small group of tests.
2. Read related requirements, defect links, and current assertions.
3. Run tests before refactoring and save results.
4. Identify duplicated or hard-to-read sections.
5. Make one small structural change.
6. Re-read the test as someone unfamiliar with the implementation.
7. Run the modified test.
8. Run related tests.
9. Inspect the diff to confirm key assertions and data remain intact.
10. Run discovery/selection checks and suites per policy.
11. Record results before moving to the next group.

If a step breaks a test, determine whether the failure came from the refactoring, environment, or a pre-existing defect. Do not immediately edit expected results just to make the test green.

## 7. Keep Arrange–Act–Assert Structure Clear

Arrange–Act–Assert (AAA) divides a test into three parts:

- **Arrange:** establish initial state and data.
- **Act:** execute the action under test.
- **Assert:** verify outcomes and side effects.

Example:

~~~java
@Test
void rejectsOrderWithoutShippingAddress() {
    // Arrange
    Customer customer = CustomerFixtures.activeCustomer();
    OrderRequest request = OrderFixtures.withoutShippingAddress();

    // Act
    ApiResponse response = orderApi.createOrder(customer, request);

    // Assert
    assertEquals(400, response.statusCode());
    assertEquals("SHIPPING_ADDRESS_REQUIRED", response.errorCode());
}
~~~

This structure makes error conditions and expected outcomes easy to spot. If setup is too long, extract fixtures or builders while keeping important conditions clearly visible in the test.

Avoid helpers that simultaneously create data, call services, catch exceptions, and perform hidden assertions. Readers then struggle to see what the test verifies and which step failed.

## 8. Name Tests After the Protected Behavior

Good test names describe the condition and outcome rather than the implementation or ticket.

Examples:

- rejectsOrderWhenShippingAddressIsMissing
- returnsExistingOrderForRepeatedIdempotencyKey
- deniesReadAcrossTenantBoundary
- preservesCommittedDataAfterWorkerRestart

Less helpful names:

- testOrder2
- testBug4821
- shouldWork
- testServiceMethod

A common convention is: method or scenario + condition + expected behavior. Do not force every test into an overly long name; the goal is for failure reports to explain themselves what the test protects.

When renaming, check test selectors, tags, dashboards, test management mappings, and impact analysis. A test still present in source yet excluded by old CI filters loses its verification value.

## 9. Eliminate Duplication Without Creating Over-Abstraction

Duplication in tests can force a single rule change to be edited in many places. However, not every similar code block should be extracted into a shared abstraction.

Extract when:

- Tests create the same business state.
- Setup data and behavior share the same meaning.
- The helper has a clear, purposeful name.
- Changing the helper does not break unrelated suites.
- Readers can still see each test's distinguishing conditions.

Keep separate when:

- Two blocks look alike yet represent different contracts.
- Parameterizing the helper strips away business meaning.
- The helper needs too many booleans or nullable arguments.
- Readers must open multiple helper layers to understand a test.
- Changing one fixture shifts semantics across dozens of tests at once.

Test code prioritizes transparency. A bit of duplication can be better than an overly complex internal test framework.

## 10. Extract Fixtures Named After Business Meaning

A fixture is data or state prepared so a test runs under defined conditions.

Fixture names should express roles:

- activeCustomer
- customerWithoutVerifiedEmail
- orderAwaitingPayment
- cartEligibleForPromotion
- accountAtCreditLimit

Generic names like data1, defaultObject, or validEntity do not explain which rules the data satisfies.

If a test depends on a special state, the fixture name must make that state explicit. Never let a helper named createValidOrder silently create an already-paid order while the test is verifying a transition from pending to paid.

## 11. Use Object Mother and Test Data Builders Appropriately

Object Mothers provide pre-built fixtures for commonly used states. Test Data Builders let tests create data with customized properties.

Builder example:

~~~java
public final class CustomerBuilder {
    private String id = "customer-test-1";
    private boolean active = true;
    private boolean emailVerified = true;

    public CustomerBuilder inactive() {
        this.active = false;
        return this;
    }

    public CustomerBuilder withUnverifiedEmail() {
        this.emailVerified = false;
        return this;
    }

    public Customer build() {
        return new Customer(id, active, emailVerified);
    }
}
~~~

Usage:

~~~java
@Test
void rejectsInactiveCustomer() {
    Customer customer = new CustomerBuilder()
        .inactive()
        .build();

    ApiResponse response = customerApi.createOrder(customer);

    assertEquals("CUSTOMER_INACTIVE", response.errorCode());
}
~~~

Builders should have sensible defaults, minimal hidden state, and avoid pulling in unintended dependencies. If a test needs distinct data, express that difference directly in the test rather than building a massive builder with dozens of options.

## 12. Keep Assertions in the Test Case

Assertions are direct evidence of behavior. Keep critical assertions inside the test case so readers see expected results.

Repeated assertions can be extracted when they express a clear invariant and the helper name states precisely what is verified. Avoid generic helpers like verifyEverything or assertValid that leave readers unsure which conditions are checked.

A good assertion helper might be:

~~~java
static void assertOrderIsConfirmed(Order order) {
    assertEquals(OrderStatus.CONFIRMED, order.status());
    assertNotNull(order.confirmedAt());
}
~~~

Test usage:

~~~java
@Test
void confirmsPendingOrder() {
    Order order = orderService.confirm(pendingOrder());

    assertOrderIsConfirmed(order);
}
~~~

If a defect involves timestamps, the test should make clear that confirmedAt is checked. Do not bury critical assertions deep inside generically named helpers.

## 13. Do Not Weaken Assertions During Cleanup

Certain edits make tests pass more easily yet weaken defect detection:

- Changing assertEquals on specific values to assertNotNull.
- Dropping side-effect checks because setup is complicated.
- Checking only HTTP 2xx instead of the response contract.
- Using contains instead of full comparison when the contract requires exact values.
- Replacing specific exceptions with assertThrows(Exception.class).
- Dropping assertions on record or event counts.
- Loosening tolerances without requirement justification.

Before altering an assertion, write down the original invariant and the new invariant. If the invariant did not change, the refactored test must have equal or stronger discriminatory power.

Never use the code under test to compute expected values and compare against its own output. Expected results must come from requirements, independent examples, or separately verified calculations.

## 14. Organize Tests by Behavioral Groups

A test class can be grouped by capability, state transition, or contract. In JUnit 5, @Nested groups related scenarios:

~~~java
class OrderConfirmationTests {

    @Nested
    class WhenOrderIsPending {

        @Test
        void confirmsOrderWithValidPayment() {
            // scenario and assertions
        }

        @Test
        void rejectsConfirmationWithoutPayment() {
            // scenario and assertions
        }
    }

    @Nested
    class WhenOrderIsAlreadyConfirmed {

        @Test
        void repeatedConfirmationDoesNotDuplicateEvent() {
            // scenario and assertions
        }
    }
}
~~~

Grouping by behavior makes tests easier to locate. Avoid excessive nesting levels or classes with a single test if that structure adds no clarity. Group names should describe the shared condition, while test names describe the specific outcome.

## 15. Use Parameterized Tests When Scenarios Share the Same Rule

Parameterized tests fit when multiple inputs check the same invariant. Example testing invalid values:

~~~java
@ParameterizedTest
@ValueSource(ints = {0, -1, -100})
void rejectsNonPositiveQuantity(int quantity) {
    ApiResponse response = orderApi.createOrder(
        OrderFixtures.requestWithQuantity(quantity)
    );

    assertEquals("QUANTITY_MUST_BE_POSITIVE", response.errorCode());
}
~~~

Each parameter must have clear meaning, and reports must pinpoint the failing value. If scenarios differ substantially in preconditions, expected results, or side effects, use separate tests or a method source with descriptive names.

Do not merge unrelated cases into a single parameterized test just to reduce method count. Test reports become harder to read if one parameter represents a completely different business flow.

## 16. Keep Exception and Error-Path Checks Clear

Exception tests are often weakened during refactoring by wrapping too many operations inside a broad lambda.

Example:

~~~java
@Test
void rejectsExpiredToken() {
    Token expiredToken = TokenFixtures.expiredToken();

    AuthenticationException exception = assertThrows(
        AuthenticationException.class,
        () -> authenticationService.authenticate(expiredToken)
    );

    assertEquals("TOKEN_EXPIRED", exception.code());
}
~~~

Place only the action that may throw the exception inside the lambda. Including setup or assertions in the lambda allows the test to pass if an unexpected preparation step throws.

Keep assertions on exception type and error code when they are part of the contract. Do not replace them with "any exception thrown" if the system must return a defined error.

## 17. Extract Helpers While Keeping Boundaries Clear

A helper should do one clearly named job:

- Create a customer in a defined state.
- Initialize a service with test dependencies.
- Send an authenticated request.
- Wait for an operation to complete.
- Create an isolated namespace for a test.

Avoid helpers that do too much—creating data, starting a server, sending requests, awaiting events, asserting the database, and cleaning up in a single call. If a helper is complex, break it into observable steps and let the test orchestrate the sequence.

Never let helpers catch and ignore exceptions. Never let helpers return default values when setup fails. Setup failures must fail the test with enough information for investigation.

## 18. Manage Fixture Lifecycles and Shared State

Refactoring fixtures can accidentally widen data scope from per-test to per-class or per-suite. This creates order dependencies and can cause parallel-run failures.

Check:

- At what scope fixtures are created fresh.
- Which objects are mutable and shared across tests.
- Whether databases/schemas/queues have separate namespaces.
- Whether reset/cleanup runs when assertions fail.
- Whether tests rely on records created by other tests.
- Whether parallel execution could write to the same keys or files.

Immutable data can be shared safely if it holds no mutable state. Database records, mock invocations, clocks, and queues usually require resetting or isolation. Do not optimize setup time by sharing mutable state at the cost of independence.

## 19. Keep Tests Deterministic

Deterministic tests produce consistent outcomes given the same inputs and controlled conditions. Refactoring must not introduce new sources of randomness or wall-clock time.

Sources of nondeterminism:

- Unrecorded random seeds.
- Current time and timezones.
- Fixed sleeps.
- Unguaranteed iteration order.
- Shared mutable state.
- External networks/services.
- Race conditions and concurrency.
- Colliding test data across runs.
- Leftover caches or filesystem state from previous runs.

Use fixed clocks, reproducible seeds, per-run namespaces, deadline-bounded polling, and controllable test dependencies. If randomness is part of the test objective, record the seed and bound the input space.

## 20. Refactoring Asynchronous Tests

Asynchronous tests often contain repeated wait blocks. You can extract a polling helper, provided completion conditions and deadlines remain explicit.

Example:

~~~java
static <T> T awaitValue(
    Supplier<T> read,
    Predicate<T> isComplete,
    Duration timeout
) throws InterruptedException {
    long deadline = System.nanoTime() + timeout.toNanos();

    while (System.nanoTime() < deadline) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Wait interrupted");
        }
        T value = read.get();
        if (isComplete.test(value)) {
            return value;
        }
        LockSupport.parkNanos(Duration.ofMillis(100).toNanos());
    }

    throw new AssertionError("Condition was not met before timeout");
}
~~~

The helper above is illustrative; production test implementations should ensure each read invocation has its own timeout so the overall deadline is not exceeded, and include diagnostics on the last observed value. The isComplete predicate must be passed explicitly from the test. The function preserves interrupt status and throws InterruptedException so callers decide how to stop. Never replace an assertion waiting for operation COMPLETED with merely waiting for a fixed duration.

When refactoring wait helpers, verify timeouts, failure messages, and thread-interrupt handling. Wait helpers must not swallow dependency errors or turn errors into generic timeouts.

## 21. Use Mocks and Test Doubles at the Right Boundaries

Mocks help isolate a unit, yet over-mocking makes tests verify how implementations call each other rather than behavior.

When refactoring mocks:

- Keep interactions belonging to contracts requiring verification.
- Remove unused stubs that do not affect the scenario.
- Do not mock the component harboring the defect under test.
- Do not verify internal call order unless that order is part of the contract.
- Verify side effects across appropriate boundaries.
- Use fake/in-memory implementations when modeling simple real state.

If an integration test verifies transactions or unique constraints, replacing the real database with a mock destroys verification value. Every test double change must be evaluated against the dependencies the test is meant to protect.

## 22. Refactoring Page Objects and Helpers for UI Tests

In UI automation, Page Objects can consolidate selectors and repetitive actions. When refactoring:

- Keep locators attached to the right elements.
- Name methods after user actions.
- Never let Page Objects decide pass/fail for scenarios.
- Wait for UI conditions with deadlines and clear messages.
- Do not hide multiple navigation steps inside one generic method.
- Keep assertions on content or state inside tests or specifically named assertion helpers.

For example, a clickSubmit method performs the submit action; the test still verifies the confirmation message and order status. If a Page Object both clicks and asserts success, tests struggle to express expected behavior and reuse steps.

## 23. Preserving Test Discovery, IDs, and Selection After Structural Changes

Moving files or changing packages, classes, or method names can alter test identity. CI selectors, tags, test management mappings, and impact analyses may depend on those identifiers.

After refactoring, verify:

- Test classes/methods are still discovered.
- Tags and categories are preserved.
- Include/exclude patterns still match.
- Test IDs or requirement/defect mappings remain accurate.
- Selection manifests select the right tests.
- Shard assignments did not shift unexpectedly.
- Reports still link to the new test identities.

If tests are renamed, update mappings in a controlled way. Never let tests vanish from CI solely due to package or method name changes.

## 24. Using Coverage and Mutation Testing as Supporting Signals

Code coverage shows which code ran during a test run. It does not prove assertions can detect wrong behavior.

Mutation testing makes small modifications to production logic to see whether tests fail. If a mutation affects an invariant and the test still passes, the test may lack sensitivity.

These metrics are useful when comparing before and after refactoring:

- Line/branch coverage within relevant scope.
- Mutation score and surviving mutants.
- Discovered/executed test counts.
- First-attempt pass rate and flaky rate.
- Execution time and setup cost.
- Number of preserved critical assertions or invariants.

Do not optimize coverage metrics by executing code without asserting results. Do not treat mutation score as absolute proof; equivalent mutants or unrelated changes can make scores hard to interpret.

## 25. Using Characterization Tests for Legacy Systems

When current behavior is not fully documented, characterization tests record observed outcomes prior to refactoring. They catch accidental changes in legacy systems.

Workflow:

1. Select a risky flow.
2. Collect representative and boundary inputs.
3. Record outputs, side effects, and data state.
4. Verify outcomes are reproducible.
5. Write tests describing current behavior.
6. Review with domain experts to distinguish valid behavior from known defects.
7. Only then refactor test structures or production code.

Characterization tests do not automatically prove current behavior is right. If a test captures a known defect, label it and link the defect so faulty behavior does not become an accepted contract.

## 26. Handling Flaky Tests Before and During Refactoring

An already flaky test makes equivalence verification difficult. Before refactoring, classify:

- Intermittent product defect.
- Race condition or shared state in tests.
- Transient dependency/infrastructure issue.
- Non-deterministic test data or fixtures.
- Improper timeout or async wait.

If flakiness cannot be fixed immediately, record baseline attempt history and track its status separately. Never treat a pass after retry as a stable baseline.

During refactoring, avoid changing fixture lifecycles, timeouts, concurrency, and assertions at the same time. Changing multiple factors prevents identifying what stabilized a test or made it flaky.

## 27. Before and After Example: Eliminating Duplicated Setup

Two tests share customer and cart setup while testing different behaviors.

Before refactoring:

~~~java
@Test
void appliesPromotionToEligibleCustomer() {
    Customer customer = new Customer("C-100", true, true);
    Cart cart = new Cart();
    cart.add(new Item("SKU-1", 100));

    PricingService service = new PricingService();
    PriceResult result = service.calculate(cart, customer);

    assertEquals(90, result.total());
    assertEquals("PROMO10", result.promotionCode());
}

@Test
void doesNotApplyPromotionToInactiveCustomer() {
    Customer customer = new Customer("C-200", false, true);
    Cart cart = new Cart();
    cart.add(new Item("SKU-1", 100));

    PricingService service = new PricingService();
    PriceResult result = service.calculate(cart, customer);

    assertEquals(100, result.total());
    assertNull(result.promotionCode());
}
~~~

After refactoring, only shared setup is extracted:

~~~java
private Cart cartWithSubtotal(int amount) {
    Cart cart = new Cart();
    cart.add(new Item("SKU-1", amount));
    return cart;
}

private PricingService pricingService() {
    return new PricingService();
}

@Test
void appliesPromotionToEligibleCustomer() {
    Customer customer = new Customer("C-100", true, true);
    PriceResult result = pricingService().calculate(
        cartWithSubtotal(100),
        customer
    );

    assertAll(
        () -> assertEquals(90, result.total()),
        () -> assertEquals("PROMO10", result.promotionCode())
    );
}

@Test
void doesNotApplyPromotionToInactiveCustomer() {
    Customer customer = new Customer("C-200", false, true);
    PriceResult result = pricingService().calculate(
        cartWithSubtotal(100),
        customer
    );

    assertAll(
        () -> assertEquals(100, result.total()),
        () -> assertNull(result.promotionCode())
    );
}
~~~

The example assumes simple constructors and fixtures for illustration. Both tests preserve customer state, subtotal, expected total, and promotion code. Helpers remove only repeated setup; they do not hide assertions or alter expected results.

If post-refactor tests no longer catch a case where promotions are wrongly applied to inactive customers, review the data and assertions before accepting the change.

## 28. Reviewing Diffs to Verify Equivalence

Code reviews for test refactorings must inspect both diffs and execution results.

Review questions:

- Which assertions moved, changed, or were deleted?
- Are expected values still independent of the implementation?
- Do fixtures preserve exact preconditions?
- Did mocks replace real dependencies at critical layers?
- Do helpers hide actions or assertions?
- Are tests still isolated and deterministic?
- Did test identities, tags, or mappings change?
- Did any test fall out of discovery or selection?
- Do failure reports still carry sufficient diagnostic detail?
- Do the new tests still catch relevant mutations/defects?

Diffs consisting purely of code moves still require review, since extracting helpers can alter setup order, fixture scope, or exception handling.

## 29. Post-Refactoring Verification

Verification depth should match the scope of change:

1. Run the refactored tests.
2. Run the entire related test class or module.
3. Run suites depending on modified fixtures/helpers.
4. Run discovery/selection checks to ensure CI still picks up the tests.
5. Run regression scope per policy.
6. Compare failures, skips, retries, and durations against baseline.
7. Check coverage/mutation if assertions or test boundaries changed substantially.
8. Save run ID, commit, and artifacts for review.

If edits are purely local names or structure, related tests and discovery checks may suffice. If shared fixtures or base classes used across suites changed, broaden verification accordingly.

## 30. Warning Signs That Refactoring Reduced Test Value

Re-review when you observe:

- Test count drops sharply without justification.
- Specific assertions turn into generic null/non-null checks.
- Multiple tests switch to sharing one mutable fixture.
- Mocks replace databases/brokers required by scenarios.
- New helpers contain multiple conditional branches.
- Tests no longer express expected behavior in names or bodies.
- Tests move under tags not selected by CI.
- Several tests start passing after assertions were deleted.
- Retries or timeouts increase to mask failures.
- Failure reports no longer indicate inputs and expected/actual results.

These signs do not automatically prove a refactoring is wrong, yet require evidence and explanation before merging.

## 31. Common Mistakes

**Refactoring too much at once:** hard to find what altered test results. Break into small changes.

**Extracting overly generic helpers:** tests become harder to read than before. Use domain-meaningful helpers.

**Hiding assertions in helpers:** readers cannot see protected conditions. Keep key assertions in tests or use specifically named assertion helpers.

**Relaxing expected results:** tests pass more easily at the cost of sensitivity. Keep invariants and expected values independent.

**Using shared mutable fixtures:** tests become order-dependent and fail in parallel. Isolate state per test.

**Mocking critical dependencies:** tests stop reproducing defects. Choose the right test layer and real dependencies where needed.

**Breaking selectors via renames:** tests vanish from pipelines. Verify discovery, tags, and selection manifests.

**Running only newly edited tests:** misses suites sharing helpers. Run based on dependencies and ownership.

**Equating higher coverage with better tests:** code executes without useful assertions. Review mutations and verification intent.

**Fixing flakiness by increasing timeouts/retries:** masks root causes instead of fixing them. Classify failures and preserve attempt history.

**Updating characterization tests to legitimize defects:** faulty behavior becomes expected. Link defects and review with domain owners.

## 32. Safe Test Code Refactoring Checklist

**Before refactoring**

- [ ] Define a small objective and scope.
- [ ] Record related requirements, contracts, defects, and invariants.
- [ ] Save baseline runs, revision, and test selection.
- [ ] Identify already flaky tests or pre-existing failures.
- [ ] List assertions, fixtures, and dependencies to preserve.

**During refactoring**

- [ ] Make small incremental changes.
- [ ] Keep Arrange–Act–Assert structure readable.
- [ ] Name after behavior and condition.
- [ ] Extract fixtures/helpers with specific purposes.
- [ ] Keep assertions and expected values independent.
- [ ] Preserve dependencies requiring verification.
- [ ] Keep test data and lifecycles isolated.
- [ ] Do not alter contracts without a separate requirement.

**After refactoring**

- [ ] Run edited tests and related suites.
- [ ] Compare results against baseline.
- [ ] Verify discovery, tags, and CI selection.
- [ ] Review diffs of assertions and fixtures.
- [ ] Verify failure diagnostics, duration, and retries.
- [ ] Save run ID and artifacts.
- [ ] Document any changes to verification scope.

## 33. Operational Principles

Refactoring incrementally while preserving verification value requires following these principles:

1. **Preserve purpose:** know which requirement, contract, or invariant the test protects.
2. **Establish a baseline:** record results and configuration prior to changes.
3. **Small changes:** refactor in parts for easier review and root-cause attribution.
4. **Preserve conditions:** fixtures and preconditions must still trigger the right scenario.
5. **Preserve assertion strength:** never relax expected results or drop critical side effects.
6. **Transparent helpers:** extract repetition without hiding behavior under test.
7. **Independent tests:** avoid shared mutable state and order dependencies.
8. **Maintain determinism:** control time, randomness, async operations, and dependencies.
9. **Preserve CI traceability:** tests remain discoverable, selectable, and executable.
10. **Verify equivalence:** review diffs, run related suites, and compare evidence against baseline.

A successful test refactoring makes tests easier to understand and maintain while continuing to catch the faulty behaviors they originally guarded. When every step has a baseline, a clear objective, and post-change evidence, teams can improve test suites without trading away regression detection.
