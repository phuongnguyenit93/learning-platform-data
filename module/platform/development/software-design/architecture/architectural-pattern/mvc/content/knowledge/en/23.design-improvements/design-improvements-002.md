# Protecting Existing Behavior with Characterization Tests

When improving a long-running MVC application, the development team often lacks complete documentation of all existing behaviors. A Controller might return a special status code, a form might preserve certain fields after validation errors, a service might round money according to an old rule, or an operation might send emails and update multiple tables. These behaviors are sometimes undocumented in the original requirements yet are still depended upon by users or other systems.

A **characterization test** records the observable behavior of the system at a given point in time. The team uses these tests as a baseline before refactoring, then re-runs them to know whether structural changes accidentally altered behavior. They are especially useful for legacy MVC applications where Controllers, Models, Views, repositories, and external integrations may have become intertwined over many years.

Characterization tests describe what the system currently does; they do not by themselves prove that behavior is business-correct. Therefore, they must be combined with observation, evaluation, and clear decisions on which behaviors must be kept, which are bugs to fix, and which lack enough information to conclude.

## 1. What Problem Do Characterization Tests Solve?

A refactor changes how source code is organized while being expected to preserve behavior. Without tests, it is difficult for a team to know whether splitting a Controller, moving logic into a service, changing an ORM, or rewriting a template introduces unintended differences.

For example, an order detail page currently has these behaviors:

- An authenticated and authorized user receives HTML with the order number, status, and total amount.
- An unauthorized user receives 404 so as not to reveal whether the order exists.
- A request with a malformed ID receives 400.
- A cancelled order still appears in history, without a cancel button again.
- The total amount is displayed according to the current rounding rule.

A characterization test suite can record these outcomes before the team changes the structure. After refactoring, if the status, data, or side effects change, the tests will point out the differences for the team to review.

| Test | Primary Goal |
|---|---|
| Characterization test | Record current observable behavior |
| Acceptance/contract test | Verify behavior against agreed requirements or contracts |
| Regression test | Prevent known bugs from reoccurring |
| Unit test | Test a unit of logic in isolation |
| Integration test | Test collaboration between real components |
| End-to-end test | Test a user flow across the entire system |

Once evaluated, a characterization test can become a regression test or part of a contract suite. However, the two concepts are not identical: behavior observed today may be incorrect and in need of change.

## 2. Principle: Record What Is Observable

A good characterization test describes inputs, initial conditions, and external outcomes that users or other systems can perceive. It should not lock onto private method names, helper call ordering, or the current package structure.

For an MVC request, observable aspects include:

- HTTP method, URL, query parameters, and headers.
- Status code, redirects, response headers, and body.
- Selected View and important attributes placed into the View.
- JSON fields, data types, error codes, and response format.
- Data state after the operation.
- Meaningful events, notifications, or side effects emitted.
- Access permissions and behavior on invalid input.

You do not need to record every detail. Focus on behavior that users, clients, reports, or integrating systems are likely to depend on.

For example, if a Controller currently calls three internal helpers before returning a View, that order is not a contract unless it changes the outcome or side effects. Conversely, creating an order sending only one confirmation email is meaningful behavior because duplicate emails affect users.

## 3. Process for Creating Characterization Tests

A workflow applicable to each use case:

1. Pick a working flow with a sufficiently small scope.
2. Identify the entry point, initial data, and caller identity.
3. Run the system with representative cases and observe responses along with side effects.
4. Record outcomes with clear assertions or controlled snapshots.
5. Classify behaviors: keep, fix, unclear, or unstable.
6. Turn behaviors to keep into tests named to describe the requirement.
7. Refactor in small steps and re-run tests after each change.
8. When behavior changes intentionally, update the test along with the decision and rationale.

~~~mermaid
flowchart TD
    A[Select an existing MVC flow] --> B[Prepare data and preconditions]
    B --> C[Execute request and observe]
    C --> D[Record status, response, state, and side effects]
    D --> E{Evaluate behavior}
    E -->|Must keep| F[Write characterization test]
    E -->|Bug to fix| G[Log defect and write new target test]
    E -->|Unclear| H[Verify with business or owner]
    F --> I[Refactor step by step]
    I --> J[Re-run tests and review diffs]
    G --> I
    H --> I
~~~

### 3.1. Choosing a Valuable Flow

Do not start by snapshotting the entire application. Pick a use case that users or systems clearly depend on, for example:

- Login and post-login redirect.
- Creating an order from a form.
- Viewing transaction history.
- Updating a profile.
- Cancelling an undelivered order.
- A REST endpoint returning product details.

Each flow can be divided into cases: success, invalid input, not found, insufficient permissions, state conflict, and integration error.

### 3.2. Recording Initial Conditions

Request outcomes depend on state before execution. Explicitly record:

- Caller's user, role, tenant, and permissions.
- Related product/order/account data.
- Current state of the aggregate.
- Time or locale if they affect the response.
- Relevant feature flags or policy configuration.
- Whether external services are mocked or running for real.

A test that only notes "POST returns 302" without stating the data and caller identity is usually insufficient to explain why that behavior is right.

## 4. Placing Characterization Tests at the Right MVC Boundaries

Record behavior at meaningful boundaries. Not every detail needs an end-to-end test.

| Boundary | What to Record |
|---|---|
| Controller/HTTP | Status, redirect, headers, JSON, View name, validation, and authorization |
| Application service/use case | Business outcome, state changes, and ports called for side effects |
| Domain model | Invariants, calculations, state transitions |
| Repository/database | Read/write data, mapping, constraints, and transactions |
| View/browser | Content and actions visible to the user |
| External integration | Requests sent, messages published, and error handling |

A balanced strategy usually uses unit tests for domain rules, MVC slice tests for HTTP mapping, integration tests for the database, and a few end-to-end tests for critical journeys. Using the right boundaries keeps tests fast, understandable, and less coupled to internal structure.

### 4.1. Characterization Test for a Controller with MockMvc

Suppose a Spring MVC application has an endpoint to view an order. Before refactoring, we want to record the HTML response for an authorized user:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderPageCharacterizationTest {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    OrderRepositoryTestSupport testOrders;

    @Test
    void customerSeesOrderNumberStatusAndTotal() throws Exception {
        long customerId = 7L;
        long orderId = testOrders.createPlacedOrder(
                customerId,
                "ORD-42",
                new BigDecimal("125000.00"),
                "VND"
        );

        mockMvc.perform(get("/orders/{id}", orderId)
                        .with(authentication(customerAuthentication(customerId))))
                .andExpect(status().isOk())
                .andExpect(view().name("orders/detail"))
                .andExpect(model().attributeExists("order"))
                .andExpect(content().string(
                        containsString("ORD-42")
                ));
    }
}
~~~

This is a skeleton example: `OrderRepositoryTestSupport` and `customerAuthentication` are project-specific fixtures; authentication must be configured with the exact principal type the application uses. If Spring Security has CSRF enabled, write requests need to send a CSRF token in the test. This test records status, View, and key content. It does not check service method names or mapper call order.

If the page has a lot of dynamic data, avoid comparing the entire HTML verbatim. Check meaningful parts such as order number, total amount, status, links, and action buttons.

### 4.2. Recording the JSON Contract

For REST APIs, fields and status may be a contract with clients:

~~~java
@Test
void apiReturnsTheCurrentOrderRepresentation() throws Exception {
    long orderId = testOrders.createPlacedOrder(
            7L,
            "ORD-42",
            new BigDecimal("125000.00"),
            "VND"
    );

    mockMvc.perform(get("/api/orders/{id}", orderId)
                    .with(authentication(customerAuthentication(7L))))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON
            ))
            .andExpect(jsonPath("$.orderNumber").value("ORD-42"))
            .andExpect(jsonPath("$.status").value("PLACED"))
            .andExpect(jsonPath("$.total.amount").value(125000.00))
            .andExpect(jsonPath("$.total.currency").value("VND"));
}
~~~

The fields in the example represent the current response. When recording a real system, capture the exact observed structure rather than assuming the response has nested objects or specific status codes. If JSON key order is not part of the contract, do not compare raw JSON strings verbatim.

### 4.3. Recording Validation and Redirects

For HTML forms, behavior may include returning the input page, preserving user-entered data, showing errors, and not creating a record:

~~~java
@Test
void invalidQuantityReturnsFormWithErrorsAndDoesNotCreateOrder()
        throws Exception {
    mockMvc.perform(post("/orders")
                    .with(authentication(customerAuthentication(7L)))
                    .with(csrf())
                    .param("productId", "9")
                    .param("quantity", "0"))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/new"))
            .andExpect(model().attributeHasFieldErrors("form", "quantity"));

    assertThat(testOrders.countForCustomer(7L)).isZero();
}
~~~

If the current application redirects on error, use the observed status and redirect URL. Characterization tests record running behavior; deciding to change UX is a separate requirement change.

For successful operations following Post/Redirect/Get, record the redirect target and that only one order is created. If the contract specifies 303, assert 303 specifically; if it only requires a redirect, checking the 3xx group may suffice.

## 5. Recording Business Rules Before Moving Logic

When refactoring a large Controller, business logic may sit directly inside action methods. Before moving it to a service or domain model, record representative inputs and outputs.

Example of a legacy total calculation:

~~~java
@Test
void currentOrderCalculationUsesTheObservedRoundingRule() {
    Order order = legacyOrderWithLine(
            3,
            new BigDecimal("10.005"),
            new BigDecimal("2.00")
    );

    BigDecimal total = legacyCalculator.total(order);

    assertThat(total).isEqualByComparingTo("32.02");
}
~~~

The expected value in the example only illustrates a result confirmed by running the old implementation. Do not take this number as a universal rule for all monetary systems. Rounding rules must be determined according to business contracts, currency units, scale, and when rounding occurs.

Once tests are in place, the team can move the calculation into `Order.total()` or a policy. The tests will indicate whether the refactor preserves the recorded results.

### 5.1. Using a Case Table Instead of a Single Example

A calculation or state transition usually needs multiple cases:

| Input | Behavior to Observe |
|---|---|
| Quantity 1 | Base total amount |
| Quantity greater than 1 | Multiplying quantity and unit price |
| Valid discount | How it is applied and rounded |
| Zero shipping fee | Whether fee is added or not |
| Different currencies | Rejected or converted |
| Boundary values | Handling of zero, negative numbers, or limits |

For state machines, record both valid and rejected transitions. Do not only test the happy path if users rely on legacy states.

## 6. Characterization Tests and Golden Masters

A golden master (also called approval testing or snapshot testing in some tools) saves a reference output and compares subsequent runs against that result. It is useful when outputs are complex and hard to write manual assertions for, such as documents, reports, or a large HTML block.

Workflow:

1. Run the current implementation with stable fixtures.
2. Save the normalized output as a baseline.
3. Review the baseline to understand which contents are meaningful.
4. Re-run after refactoring and inspect the diff.
5. Update the baseline only after confirming the difference is an approved change.

~~~mermaid
flowchart LR
    A[Fixed fixture] --> B[Current implementation]
    B --> C[Observed output]
    C --> D[Normalize dynamic data]
    D --> E[Golden master]
    F[Refactored implementation] --> G[New output]
    G --> H[Normalize same as baseline]
    H --> I[Compare and review diff]
    E --> I
~~~

Do not automatically accept every new snapshot just because a test is red. If a snapshot changes, determine:

- Was the change requested?
- Did any sensitive field or personal data appear?
- Did the change come from time, randomness, locale, or unstable ordering?
- Is there a difference in status, fields, or content that users actually see?
- Is an old bug being fixed?

A golden master is evidence of output at capture time. It is not a complete business specification.

### 6.1. Normalizing Dynamic Data Before Comparison

Outputs can vary between runs even when business behavior is unchanged:

- Timestamps read from the system clock.
- Auto-incrementing database IDs.
- Random UUIDs or tokens.
- CSRF tokens and session identifiers.
- Element ordering not specified by the contract.
- Locale- or timezone-dependent content.
- Absolute URLs depending on test host and port.

Inject a `Clock`, ID generator, or source of randomness when control is needed; use fixed fixtures; normalize dynamic fields properly before creating snapshots. Do not strip out all differences arbitrarily, as that can mask real bugs.

### 6.2. HTML Snapshots Need Narrow Scope

HTML can change due to whitespace, CSS attributes, attribute order, or accessibility markup. Instead of snapshotting the whole page, you can:

- Parse HTML and assert elements by role, label, or content.
- Snapshot a stable component or fragment.
- Strip timestamps, nonces, and dynamic tokens using an explicit normalizer.
- Keep separate assertions for form actions, target links, and key content.

When using browser tests, prefer locators by accessible role/name rather than CSS selectors deeply tied to DOM structure.

## 7. Putting Legacy Code Behind a Testable Seam

Legacy code is often hard to test because it instantiates dependencies directly, reads the system clock, calls static APIs, or creates connections in constructors. A seam is a point where the team can substitute or observe a dependency without rewriting the entire module.

Common seams:

- Constructor injection for repositories, clocks, or gateways.
- Small interfaces wrapping external APIs.
- Adapters wrapping static calls or legacy libraries.
- Factories for hard-to-construct objects.
- HTTP endpoints or application services acting as integration boundaries.

For example, instead of calling the system clock directly:

~~~java
public class SubscriptionService {
    private final Clock clock;

    public SubscriptionService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Subscription subscription) {
        return !subscription.expiresAt().isAfter(Instant.now(clock));
    }
}
~~~

Test using a fixed clock:

~~~java
@Test
void subscriptionExpiresAtTheObservedBoundary() {
    Clock clock = Clock.fixed(
            Instant.parse("2026-11-19T10:00:00Z"),
            ZoneOffset.UTC
    );
    SubscriptionService service = new SubscriptionService(clock);
    Subscription subscription = subscriptionExpiringAt(
            Instant.parse("2026-11-19T10:00:00Z")
    );

    assertThat(service.isExpired(subscription)).isTrue();
}
~~~

Injecting `Clock` does not change business rules; it makes time controllable in tests. With legacy code, create the smallest seam needed to observe behavior before doing larger structural refactors.

## 8. Recording Side Effects Without Calling Real Systems

An MVC request may send emails, emit events, call a payment gateway, push messages, or write files. Characterization tests need to know which side effects occur, without sending real emails or creating real transactions.

External dependencies can be replaced with fakes or test doubles capable of recording:

~~~java
final class RecordingNotificationGateway implements NotificationGateway {
    private final List<Notification> sent = new ArrayList<>();

    @Override
    public void send(Notification notification) {
        sent.add(notification);
    }

    List<Notification> sentNotifications() {
        return List.copyOf(sent);
    }
}
~~~

Test verifying side effects at the contract level:

~~~java
@Test
void successfulOrderSendsOneConfirmation() {
    RecordingNotificationGateway notifications =
            new RecordingNotificationGateway();
    PlaceOrderService service = serviceWith(notifications);

    service.execute(validPlaceOrderCommand());

    assertThat(notifications.sentNotifications())
            .hasSize(1)
            .first()
            .extracting(Notification::type)
            .isEqualTo(NotificationType.ORDER_CONFIRMATION);
}
~~~

The test does not need to assert that a private helper named `buildEmail` was called. It verifies that the integrated recipient receives one confirmation notification.

For payments, do not call the production provider in tests. Use a fake gateway or a controlled sandbox/test environment, and ensure tests can never accidentally point to real accounts. For message brokers, use testcontainers or fake publishers depending on the test goal.

### 8.1. Distinguishing Side Effects Inside and Outside Transactions

If the application sends an email before the transaction commits and the transaction then rolls back, the user may receive a notification about a nonexistent order. Characterization tests can uncover the current ordering, but the team must evaluate whether that is desired behavior.

For events that must be emitted after commit, transactional events or an outbox can be used. When refactoring, check:

- Is the event emitted when the transaction commits successfully?
- Is it suppressed on rollback?
- Can retries cause duplicate sends?
- Are consumers idempotent?
- Does the message contain sensitive data?

## 9. Classifying Observed Behaviors

This is a critical step to avoid turning every legacy behavior into an unchangeable contract.

| Category | How to Handle |
|---|---|
| Correct and actively used behavior | Preserve with characterization/regression tests |
| Unclear behavior with dependents | Record, ask the owner, and keep temporarily while verifying |
| Known bug | Write a test documenting the bug or create a target test for the fix; do not treat the bug as a desired contract |
| Unstable behavior | Find the source of nondeterminism and control it before freezing |
| Unused behavior | Verify no client/flow depends on it, then consider removing |
| Security-hazardous behavior | Do not preserve just because it exists; determine the fix and write security tests |

For example, if an endpoint currently returns another user's account info due to missing authorization, do not create a snapshot treating that data as the expected output. Document the vulnerability, write a test expressing the desired access control, and fix it according to the security decision.

If a response currently has a legacy field used by external clients, verify usage before removing it. An undocumented field can still be a de facto contract.

## 10. Handling Nondeterminism and Flaky Behavior

A test is only useful if the same conditions produce repeatable results. Legacy MVC applications may depend on:

- The system clock or default timezone.
- The locale of the machine running tests.
- Record ordering returned by the database without `ORDER BY`.
- Shared data between tests.
- Randomness, UUIDs, or auto-incrementing IDs.
- Caches holding leftover data from prior runs.
- Background jobs or message consumers processing asynchronously.
- Race conditions in concurrent updates.

Ways to stabilize:

1. Use `Clock.fixed` for time-dependent logic.
2. Set locale/timezone explicitly in tests if part of the contract.
3. Assert ordering only when order is required; otherwise compare sets/collections.
4. Create isolated data per test and clean up explicitly.
5. Use fake queues or await conditions with timeouts instead of fixed sleeps.
6. Disable or control schedulers in test slices.
7. Isolate caches and databases between tests.
8. For concurrency, use barriers/latches to create reproducible scenarios.

Do not use test retries as a way to hide an unexplained race condition. If a test only passes on re-run, find the source of instability before trusting the baseline.

## 11. Characterization Tests for Data and Transactions

When refactoring Models or repositories, HTTP responses may stay the same while stored data changes. Important postconditions must be recorded:

- Which records are created or updated?
- What is the aggregate state after the operation?
- Are there secondary records, audit entries, or outbox events?
- When an error occurs, which changes are rolled back?
- Are unique constraints or relationships still protected?

Example:

~~~java
@SpringBootTest
class OrderPersistenceCharacterizationTest {
    @Autowired
    PlaceOrderUseCase placeOrder;

    @Autowired
    OrderRepository orders;

    @Test
    void successfulPlacementPersistsOnePlacedOrder() {
        PlaceOrderResult result =
                placeOrder.execute(validPlaceOrderCommand());

        Order saved = orders.findById(result.orderId()).orElseThrow();

        assertThat(saved.status()).isEqualTo(OrderStatus.PLACED);
        assertThat(saved.lines()).hasSize(1);
        assertThat(saved.customerId()).isEqualTo(7L);
    }
}
~~~

This test requires isolated database fixtures and explicit cleanup. Transaction rollback can be used for some integration tests, but do not assume rollback covers async operations, other threads, or external systems. For tests over HTTP, be clear whether the transaction is opened in the test or in the request to avoid reading data before commit.

## 12. Separating Characterization Tests from New Target Tests

During refactoring, an existing behavior may turn out to be no longer appropriate. Do not silently edit expected values in a characterization test and lose track of the decision.

A clear approach:

1. Keep the old test describing the observed behavior and mark it as behavior to change.
2. Write a target test describing the new required behavior.
3. Update the implementation so the new test passes.
4. Remove or replace the old characterization test once migration is confirmed complete.
5. Update contract documentation or release notes if clients are affected.

For example, an old endpoint returns 200 with an empty body when a resource is not found, while the new contract requires 404. Write the test for 404 before changing it. Once migration completes, remove the old assertion from the regression suite; do not keep two contradictory outcomes in the same contract.

## 13. Using Differential Testing When Two Implementations Exist

If replacing an old service with a new implementation, you can run the same set of inputs through both and compare results. This is differential testing.

~~~java
@ParameterizedTest
@MethodSource("orderCases")
void newImplementationMatchesApprovedLegacyBehavior(OrderCase input) {
    OrderResult oldResult = legacyService.execute(input.command());
    OrderResult newResult = refactoredService.execute(input.command());

    assertThat(newResult).usingRecursiveComparison()
            .isEqualTo(oldResult);
}
~~~

The example assumes the two implementations can run independently and results have been normalized. Do not compare objects containing timestamps, random IDs, or technical fields directly if they are not part of the behavior to preserve. For side effects, use separate fake gateways for each implementation and compare meaningful types/counts/effects.

Differential tests are very useful when replacing calculation algorithms, queries, or mappings. However, the old implementation is not an absolute oracle: if it has a bug, both versions returning the wrong result will still pass the test. Use business-confirmed cases to supplement with independent tests.

## 14. Using Production Data Safely

Real-world data can help uncover edge cases that synthetic fixtures miss. However, personal data or secrets from production must not be copied into test repositories.

Prefer:

- Synthetic fixtures simulating important states.
- Anonymized data approved for use.
- Keeping only fields needed for the behavior under test.
- Removing tokens, passwords, emails, phone numbers, and sensitive identifiers.
- Not committing raw production responses into snapshots.
- Never running characterization tests with write side effects against production.

If a production bug must be reproduced, create a minimal sanitized fixture that preserves the structure and triggering conditions while replacing identifying data.

## 15. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Snapshotting the whole app at the start | Large baseline, hard to review, noisy diffs | Start by use case and boundary |
| Treating every old behavior as right | Freezes bugs and vulnerabilities | Classify before preserving |
| Asserting method names and helper order | Tests break during behavior-preserving refactors | Assert responses, state, and side effects |
| Checking only status codes | Can miss wrong data or duplicate side effects | Check key fields and postconditions |
| Using unnormalized snapshots | Flaky tests due to timestamps, IDs, or tokens | Normalize dynamic fields deliberately |
| Auto-accepting new snapshots | Hides unintended changes | Review diffs and rationale |
| Calling real services in tests | Sends real emails/payments or depends on network | Fakes, stubs, or controlled sandboxes |
| Sharing database/cache across tests | Tests depend on execution order | Isolate fixtures and clean up |
| Using un-anonymized production data | Leaks sensitive data | Use synthetic or sanitized data |
| Deleting old tests immediately on refactor | Loses evidence of prior behavior | Keep tests until the change is approved |
| Retrying flaky tests | Masks races or nondeterminism | Find and eliminate the source of instability |

## 16. Applying Characterization Tests in an MVC Refactor

A practical plan for one use case:

**Before refactoring**

- Record route, request, principal, and initial data.
- Run success, validation error, not found, and unauthorized cases.
- Record the response contract and database postconditions.
- Record side effects via fakes or sandboxes.
- Classify behaviors to keep versus behaviors to change.

**During refactoring**

- Change one small boundary at a time: Controller, application service, domain model, repository, or View.
- Run the characterization suite after each step.
- If a diff appears, identify the cause before updating the baseline.
- Keep tests at the contract level; avoid modifying tests solely to fit the new structure.

**After refactoring**

- Re-run all relevant tests.
- Add tests for new behavior or fixed bugs.
- Verify responses and side effects with representative data.
- Confirm clients/integrations were not unexpectedly altered.
- Remove old baselines only when the old behavior has been intentionally replaced.

## 17. Characterization Test Review Checklist

Before using tests as a refactoring baseline, verify:

- Does the test describe an observable behavior?
- Are request, user/tenant, state, and initial fixtures clearly specified?
- Do assertions cover status, body/View, state, or important side effects?
- Does the test depend on private methods, variable names, or internal call order?
- Is there dynamic data that needs to be controlled or normalized?
- Are any side effects calling real services?
- Can the test run independently and repeatedly?
- Has the behavior been classified as keep, bug to fix, or unclear?
- Are snapshots/golden masters small in scope with easy-to-review diffs?
- Are there new target tests for behaviors that need to change?
- Is fixture data sanitized and free of secrets?

## 18. Conclusion

Characterization tests establish a practical baseline for improving MVC applications. By recording requests, responses, business states, persisted data, and side effects at meaningful boundaries, a team can refactor Controllers, Models, Views, or persistence while still detecting unintended changes.

The value of characterization tests lies in clarifying what the system currently does before deciding what to change. Keep behaviors confirmed as necessary, mark and fix known bugs with target tests, control dynamic data, and review every baseline change. Then testing becomes a tool for understanding the legacy system and improving it with control, rather than an unconditional capture of every existing bug.
