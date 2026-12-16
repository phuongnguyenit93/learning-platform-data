# Choosing Stable Entry Points and Observation Points for Tests

## Objective

An automated test needs a way to start an action and a way to confirm the result. If the entry point changes with internal structure, the test easily breaks during refactoring. If the observation point only reflects implementation details, the test may fail even when user behavior is still correct or pass even when business outcomes are wrong.

Test automation design therefore needs to choose two boundaries intentionally:

- **Entry point:** where the test feeds an action or data into the system through a sufficiently stable contract.
- **Observation point:** where the test confirms a meaningful result according to a published contract, state, or behavior.

These two points do not necessarily reside at the same layer. A test can call a public API, track state via a query API, verify an emitted event, or observe the user interface. What matters is choosing boundaries that fit the test objective and the required level of confidence.

Within the scope of VALIDATION_TESTING_TEST_DESIGN, this lesson guides you on choosing stable entry points and observation points; distinguishing external contracts from internal details; choosing boundaries across unit, component, API, integration, and UI levels; designing fixtures and test data; observing synchronous or asynchronous results; using durable selectors; and avoiding techniques that make tests depend on timing, execution order, or implementation structure. The goal is to create tests that are readable, reproducible, maintainable, and traceable to requirements.

## 1. What Are an Entry Point and an Observation Point?

An entry point is the point at which a test initiates an action. An observation point is the point at which a test reads evidence to decide whether the action produced the expected result.

For example, with an order creation feature:

1. The test sends an order creation command via an API.
2. The application validates, calculates pricing, and saves the order.
3. The system emits an OrderCreated event.
4. The UI displays the new order.
5. The test queries the order-reading API and confirms the status.

In this example, the order creation API is the entry point. The order-reading API is the primary observation point. The event and the UI can serve as additional observation points if the requirement specifies verifying event emission or user-facing display.

### 1.1. One Action Can Have Multiple Observation Points

Results can be observed across multiple layers:

- API response.
- Business state via a query API.
- Records or transactions at the persistence boundary.
- Emitted messages/events.
- Metrics or audit events.
- Content displayed on the UI.

Not every test needs to check all of them. Choose the observation point that directly proves the requirement, then supplement with lower-layer evidence when diagnostics or invariant checks are needed.

### 1.2. Boundary Stability

A stable boundary typically has:

- A published contract with a clear owner.
- Business-meaningful inputs and outputs.
- Clear semantics for errors, state, and side effects.
- Invocation and observation capabilities that do not depend on private structure.
- Isolatable and reproducible test data.
- Changes managed through versioning or a compatibility policy.

A private function, an auto-generated CSS class, or a thread name is usually not a stable boundary. They can change when the implementation is refactored without changing product behavior.

## 2. Choosing Boundaries by the Test Question

There is no single best entry point for every kind of test. Start from the question that needs to be answered.

### 2.1. Business Logic Tests

If the question is whether a pricing rule, authorization rule, or state transition is correct, an entry point at a domain service or public application interface may suffice. The observation point is the returned business result and state.

There is no need to open a browser or boot the entire infrastructure if the goal is only a pure rule.

### 2.2. API Contract Tests

If the question is whether an API accepts input, validates it, returns status/body/headers, and produces side effects according to the contract, the entry point should be the published HTTP endpoint or client contract. The observation point is the response and the state/events required by the contract.

### 2.3. Integration Tests

If the question is how a service coordinates with a database, queue, or provider, the entry point lies at the integration boundary. The observation point needs to confirm both the business outcome and key interactions at that boundary.

### 2.4. User Journey Tests

If the question is whether a user can complete a critical journey through the interface, the entry point is the UI control the user interacts with. The observation point is visible and understandable content or state.

### 2.5. Operations and Observability Tests

If the requirement concerns audits, metrics, alerts, or traces, the observation point can be the telemetry contract. However, telemetry should not replace assertions on business outcomes if the primary goal is user behavior.

### 2.6. Boundary Selection Table

| Question to answer | Suitable entry point | Primary observation point |
|---|---|---|
| Is the pricing formula correct? | Domain/application interface | Returned price and breakdown |
| Does the API reject invalid input? | HTTP endpoint | Status, error code, and unchanged state |
| Is the transaction committed exactly once? | Command/API boundary | Transaction state and idempotency outcome |
| Is the event emitted after the order commits? | Application/service boundary | Event contract and order status |
| Does the user see the success message? | UI control | Accessible role/name or status content |
| Does the worker complete the job? | Queue/job submission boundary | Job status via public query or event |

## 3. Preferring Contracts Over Implementation Details

Tests should describe what the system commits to. They should not pin down how the code implements that commitment.

### 3.1. Meaningful Contracts

Contracts can include:

- Accepted or rejected inputs.
- Outputs, status codes, and error codes.
- State transitions.
- Effective side effects.
- Published events or messages.
- Access permissions.
- Deadlines and processing conditions.
- Idempotency rules.

### 3.2. Volatile Implementation Details

Examples:

- Private method names.
- Call order of internal helpers that have no contract.
- Framework-generated CSS classes.
- Number of times an internal function is called when it does not affect semantics.
- Thread names or unguaranteed scheduling order.
- Table structures or column names when the test is not intended to verify the schema.

If tests assert these details, harmless refactoring can cause tests to fail.

### 3.3. State Verification and Interaction Verification

**State verification** checks the state after an action, for example, whether the order has the Confirmed status.

**Interaction verification** checks an interaction at a boundary, for example, whether the payment gateway receives the correct amount and idempotency key.

Choose state verification when the business outcome is what matters. Use interaction verification when the call to a dependency is itself the contract under test or when the final state alone is insufficient to prove the behavior.

Do not assert every internal call. One test confirming that an order was created correctly and one contract test confirming that the adapter sends the right request are usually more durable than one test checking the entire helper chain.

### 3.4. Avoiding Overspecification

Tests should not require:

- An unpromised internal call order.
- A specific helper call count just because current code calls it that way.
- An internal JSON structure that is not part of the response contract.
- A selector based on DOM position if it has no meaning to the user.

Keep assertions focused on meaningful outcomes, invariants, and boundaries.

## 4. Choosing Entry Points for Each Test Level

### 4.1. Unit Tests

The entry point is usually a public method of a small unit or a domain interface. Dependencies are replaced with test doubles when input and side-effect control is needed.

The observation point is the return value, exception, object state, or calls to collaborators at the boundary.

Unit tests should be fast, isolated, and numerous enough to cover multiple rule branches. Avoid using reflection or calling private methods just to test the implementation.

### 4.2. Component Tests

A component test runs a relatively complete component with controlled dependencies. The entry point is the interface exposed by the component. The observation point is the response, state, or message the component is responsible for.

For example, testing an order creation service with a test database instance and a simulated message broker. It checks transaction and event contracts without needing the full UI.

### 4.3. API Tests

An API test calls an endpoint over HTTP or a transport contract. It checks routing, authentication, validation, serialization, responses, and integrated side effects.

Use public APIs to set up or query data if that is a stable contract. Avoid hitting the database directly to verify everything if the goal is verifying API behavior; direct database access can bypass logic or mask mapping bugs.

### 4.4. Integration Tests

An integration test uses real or equivalent dependencies to verify boundaries such as database transactions, broker delivery, cache semantics, and external adapters.

The entry point should be on the application side or a published adapter. The observation point needs to reflect the real semantics of the dependency, such as a committed record, a consumed message, or a request/response contract.

### 4.5. End-to-End/UI Tests

UI tests walk through critical user journeys. Keep their count reasonable because these tests are typically slow and sensitive to the environment.

The entry point is a control meaningful to the user: button, link, textbox, menu item. The observation point is accessible content, page state, or data published on the interface.

### 4.6. Test Pyramid and Boundaries

A commonly used strategy:

- Many unit/domain tests to verify rules.
- A moderate number of component/API/integration tests to verify contracts and coordination.
- Few UI/end-to-end tests for high-value journeys.

This is an organizational guideline, not a rigid ratio. Counts depend on risk, architecture, and product testability.

## 5. Choosing Observation Points That Prove the Right Result

The observation point must be close enough to the requirement to prove what needs to be known.

### 5.1. Responses Do Not Always Prove Side Effects

An API returning 202 Accepted may only confirm that the request was received. It does not prove the job has completed. If the requirement is that the job generates a report successfully, you must observe the job status or artifact after processing.

Similarly, a 200 OK response does not prove a payment was captured if the contract only confirms that the request was recorded.

### 5.2. State Does Not Always Prove Events

An order might be in Confirmed status while the OrderConfirmed event has not yet been emitted. If downstream consumers depend on the event, verify the event contract separately.

### 5.3. Events Do Not Always Prove Final State

An event may be published before the consumer updates the read model. If the requirement is that the user sees the new state, observe the read model or UI after consumer processing.

### 5.4. Telemetry as Supporting Evidence

Logs, metrics, and traces help explain execution flow. They are useful for diagnostics, but they can arrive late, be sampled, or be misconfigured. Do not use an internal log message as the sole assertion for business behavior when a clearer state contract exists.

### 5.5. Choosing One Primary Assertion

Each test should have one primary outcome representing its goal. Secondary assertions can be added to protect side effects or invariants. If a test has too many unrelated assertions, failures make it hard to tell which requirement was violated.

## 6. Designing Stable Test Data and Fixtures

A reliable test needs control over its initial state and the data it creates.

### 6.1. Arrange, Act, Assert

Organize tests into three parts:

1. **Arrange:** create fixtures, configure dependencies, and set initial state.
2. **Act:** invoke the entry point once or according to a defined scenario.
3. **Assert:** read the observation point and check the expected result.

Example:

~~~text
test "customer can place an order":
    customer = fixture.customer(status = Active)
    product = fixture.product(stock = 3, price = 120)

    response = api.createOrder(customer, product, quantity = 2)

    assert response.status == 201
    order = api.getOrder(response.orderId)
    assert order.status == Confirmed
    assert order.total == 240
~~~

Fixtures must create sufficient state for the scenario and not depend on data left over from a previous run.

### 6.2. Using Semantically Named Data

Prefer `activeCustomer`, `expiredSubscription`, or `productWithLimitedStock` over generic variables like `data1` and `recordA`. Fixture names help readers understand the business conditions right inside the test.

### 6.3. Isolating Data Between Tests

Use separate IDs, separate tenants, separate schemas, or per-test-run namespaces. If tests run in parallel, avoid fixed keys that could be overwritten or deleted by another test.

### 6.4. Setup via API, Factory, or Database?

- Use factories/domain builders to create objects for unit tests.
- Use API setup when needing to verify data creation flows through the contract.
- Use database fixtures or migration seeds when tests depend on schema/transactions.
- Use managed test helpers when multi-step setup is too expensive, provided the helper has a clear contract.

Do not use a single setup approach for every test level. Setup should match the boundary being tested.

### 6.5. Teardown and Leftover Data

Cleanup must delete only the test's own data or use a separate database/schema that can be destroyed after the run. For asynchronous work, wait for workers to finish before cleaning up fixtures so old tasks do not write to deleted data.

## 7. Stable Entry Points for APIs and Services

### 7.1. API Endpoints

Call APIs according to their published contract:

~~~text
POST /orders
Authorization: test-user-token
Idempotency-Key: test-run-order-001

{
  "productId": "product-123",
  "quantity": 2
}
~~~

Tests need to know the endpoint, authentication, schema, and response semantics. Do not rely on private routes that only exist in the test environment if those routes are not supported contracts.

### 7.2. Domain/Application Interfaces

For internal services, expose stable interfaces such as `placeOrder(command)` or `calculateQuote(input)`. This interface keeps tests from having to call private methods or boot a framework.

### 7.3. Dependency Injection

Inject clocks, repositories, payment gateways, or message publishers through interfaces so tests can control dependencies. These seams help create error scenarios and verify side effects at boundaries.

Do not add hooks into production just so tests can mutate state arbitrarily if dependency injection or managed fixtures can be used instead.

### 7.4. Contract Versioning

If an API changes, use versioning or compatibility rules. Tests need to specify which contract version they are verifying. Do not rely on an unpromised field just because the current response happens to contain it.

## 8. Stable Entry Points for UI

UI automation is brittle when selectors are tied to DOM structure or styling.

### 8.1. Prefer Semantic Locators

Prefer finding controls by:

- Accessible role.
- Accessible name.
- Form control label.
- Meaningful and unique visible content.

Example:

~~~text
getByRole("button", name = "Place order")
getByLabel("Email address")
getByRole("heading", name = "Order confirmation")
~~~

Semantic locators reflect how users or assistive technologies recognize controls.

### 8.2. Test IDs When Needed

If a control lacks a suitable accessible name or its content changes with localization, a stable test ID such as `data-testid="order-submit"` can be provided.

Test IDs should:

- Have functionally descriptive names.
- Be treated as part of the automation contract.
- Not encode DOM position or CSS layout.
- Only be added where semantic locators are not clear enough.

### 8.3. Avoiding Brittle Selectors

Avoid relying on:

- CSS classes generated by build tools or frameworks.
- Long XPaths spanning many ancestor levels.
- `div:nth-child(4)`.
- Item position in a list when position carries no meaning.
- Random text or timestamps.
- A selector matching multiple elements when the test expects only one.

If the UI layout changes while functionality remains intact, the test should continue working.

### 8.4. Checking Uniqueness and Visibility

A locator needs to identify exactly one element in context. Before acting, verify the element is visible, enabled, and interactive according to the contract. Do not pick the first element merely to bypass a selector matching multiple results.

### 8.5. Accessibility Improves Automatability

Accessible labels and roles help users with screen readers while providing clear locators for tests. If a control lacks an accessible name, that may be a usability/accessibility issue rather than merely an automation difficulty.

## 9. Stable Observation Points for UI

UI observation should be based on state that a user can understand.

### 9.1. Confirming State Instead of Presentation Effects

For example, after placing an order:

- A heading or status indicates the order is confirmed.
- The order number is displayed.
- The total amount is correct.

Do not assert pixel colors or CSS classes if the requirement is unrelated to visual design.

### 9.2. Loading and Completion

If the action is asynchronous:

- Verify the loading state appears if that is a requirement.
- Wait for the loading state to disappear or the final result to appear.
- Verify the error message when the operation fails.
- Check that the button prevents duplicate submission while the request is in flight if required by the contract.

Do not use fixed sleeps to wait for the UI. Use condition-based waits with finite timeouts.

### 9.3. UI and Backend State

The UI may display an optimistic state before the backend commits. If the test needs to confirm the transaction committed, check through an additional API/state boundary. If the goal is only immediate feedback experience, UI state can be the primary observation point.

### 9.4. Localization

If tests run across multiple locales, text locators may change. Use locale-fixture-based roles/names or stable test IDs for interactive elements. For translated content, still write separate tests confirming that translations and displayed copy are accurate.

## 10. Observing APIs, Databases, and Events

### 10.1. API Responses

Check status, schema, error codes, and meaningful headers. Do not assert the entire JSON payload if many fields are volatile metadata like request IDs or auto-generated timestamps.

### 10.2. Database State

Reading the database directly can be an appropriate observation point in repository/integration tests. For API contract tests, prefer read APIs or public queries to check what consumers actually see.

When querying the database directly is necessary:

- Use the key of the record created by the test.
- Read only fields relevant to the invariant.
- Do not rely on record order without an `ORDER BY` contract.
- Wait for transaction commit or visibility according to isolation level.
- Do not modify data after the test in a way that masks transaction bugs.

### 10.3. Events/Messages

Observe events on the broker or via a test consumer to check:

- Event type and schema.
- Aggregate/entity ID.
- Correlation ID.
- Event version.
- Business payload.
- Duplicate and ordering rules if specified by contract.

Do not just assert message count. Two events of the same type may belong to two different entities; correlate by key and correlation ID.

### 10.4. Outbox and Publish Semantics

If the system uses a transactional outbox, tests can verify that outbox records commit alongside state. Another integration test checks that the publisher turns records into messages. Separating the two boundaries helps pinpoint whether failures occur in the transaction or in delivery.

### 10.5. Logs, Metrics, and Traces

Telemetry supports diagnostics and verifies observability requirements. Use correlation IDs to link requests, events, and workers. Avoid asserting exact internal log phrasing if messages are not part of a stable contract.

## 11. Observing Asynchronous Results and Eventual Consistency

An entry point may return before the final result is ready.

### 11.1. Distinguishing Accepted from Completed

A 202 Accepted or job ID usually indicates that work has been accepted. The test needs to query job status or wait for a completion event to verify the outcome.

### 11.2. Condition-Based Polling

Use time-bounded polling:

~~~text
deadline = now + 30 seconds

repeat:
    state = api.getJob(jobId)
    if state == Completed:
        break
    if state == Failed:
        fail("job failed")
    waitBriefly()

assert state == Completed
~~~

The polling interval should avoid creating excessive load. Timeouts must reflect the contract and environment. Upon expiration, report the final state and relevant IDs for investigation.

### 11.3. Avoid Fixed Sleeps

A 5-second sleep can be too long when a job finishes quickly or too short when the environment is slow. Polling on a condition both reduces wait time and produces clearer expected results.

### 11.4. Eventual Consistency

If a read model updates with lag, the test must wait for the expected state within a specified consistency window. If the window expires without updating, fail with evidence including command ID, event ID, consumer position, and observed state.

Do not accept "eventually it will probably be right" without a time bound.

### 11.5. Duplicate and Out-of-Order Events

Observation points need to check final invariants and event semantics. If the broker allows redelivery, message count may exceed one; what needs protection may be that only one business effect takes effect.

## 12. Creating Test Seams Without Distorting Product Behavior

A test seam is a place where a dependency can be swapped or behavior controlled to test a component.

### 12.1. Useful Seams

- Clock/time provider.
- Random number generator.
- Repository or storage interface.
- HTTP client/provider adapter.
- Message publisher/consumer.
- File system abstraction.
- Scheduler or executor.
- Feature/configuration provider.

### 12.2. Qualities of a Good Seam

- Located at a meaningful boundary.
- Has a small interface and clear contract.
- Used in production with the same semantics.
- Lets tests swap dependencies without altering business logic.
- Does not expose arbitrary access to private state.

### 12.3. Test-Only Endpoints

Endpoints dedicated to testing can be useful for seeding or observing state in an isolated environment. However, they require control:

- Must never be accidentally enabled in production.
- Have appropriate authentication and authorization.
- Do not bypass business validation that the test needs to verify.
- Are kept distinct from public product contracts.
- Have an owner and maintenance lifecycle.

Prefer controlled fixture APIs or test support layers. Do not create backdoors that alter production semantics.

### 12.4. Test Hooks Must Not Replace Real Paths

If a hook allows directly setting the Paid state, it does not prove that the payment flow can transition properly from Pending to Paid. Hooks are only appropriate for setting up another test that requires an existing initial state.

## 13. Choosing Observation Points for Errors and Negative Cases

Negative tests need to verify that the system rejects properly and produces no unintended side effects.

### 13.1. Error Responses

Check status, error code, field path, or message contract. Avoid depending on exact full wording if content can change or be localized.

### 13.2. Unchanged State

For invalid requests, verify that business state remains unchanged. For example, balance, inventory, or order status must stay intact.

### 13.3. No Emitted Events or Side Effects

If a request is rejected, verify that no success event is emitted, no charge occurs, and no valid record is created. Checking for an audit rejection may be necessary if required.

### 13.4. Do Not Assert "Nothing Happened" Too Early

In asynchronous systems, checking a queue immediately after a request might not see a message yet because the publisher runs with delay. Use an observation point capable of determining transaction outcome or wait out an appropriate processing window. If absence cannot be proven by a single read, design the test at the boundary where side effects are committed.

## 14. Choosing Observation Points for Security and Authorization

Security tests need to verify permission decisions at the protected boundary.

### 14.1. Entry Point Is the Protected Resource/Action

Call the API or interact with the UI as a real actor. Provide appropriate identity/role to verify authorization.

### 14.2. Observation Points

- 401/403 response or redirect per contract.
- Resource remains unmodified.
- No unauthorized data leaked.
- No protected side effects emitted.
- Audit/security event logged if specified by requirements.

### 14.3. Do Not Bypass the Layer Under Test

If testing authorization in the UI while calling the backend with an admin token, the test does not prove the backend rejects an under-privileged actor. If calling a domain service directly, the test may bypass API gateway middleware or policies.

Choose the entry point at the exact boundary where enforcement is required.

## 15. Making Tests Easy to Diagnose

A good test does not just pass/fail; it provides evidence upon failure.

### 15.1. Attaching Identifiers

Use traceable test run IDs, entity IDs, request IDs, correlation IDs, and idempotency keys. Do not reuse the same fixed ID across parallel runs.

### 15.2. Contextual Assertion Messages

When failing, report:

- Test scenario and requirement ID.
- Invoked entry point.
- Non-sensitive inputs or fixture keys.
- Expected and observed results.
- Entity/request/correlation IDs.
- Deadline or consistency window if applicable.

Do not print secrets, access tokens, or personal data into logs.

### 15.3. Retaining Useful Artifacts

UI tests can save screenshots, DOM snapshots, or browser console logs on failure. API/integration tests can save sanitized requests/responses, event IDs, and state snapshots.

Artifacts must be sufficient for diagnosis without exposing credentials or sensitive payloads.

### 15.4. Distinguishing Assertion Failures from Infrastructure Failures

A test runner failing to start the database is an infrastructure failure. An API returning the wrong status is an assertion failure. Classifying them separately prevents the team from attributing every red test to a product defect.

## 16. Complete Example: Creating an Order and Verifying Outcomes

### 16.1. Requirement

An active customer can place an order if the product has sufficient stock. When the order is confirmed, the total price is accurate, inventory is reserved, and an OrderConfirmed event is emitted.

### 16.2. Entry Point and Observation Points

| Component | Choice | Reason |
|---|---|---|
| Entry point | POST /orders | Public order creation contract |
| Primary observation | GET /orders/{id} | Verify state and total |
| Secondary observation | Inventory query | Verify reserved quantity |
| Event observation | Test consumer on topic | Verify event contract |

### 16.3. Success Test Case

**Arrange**

- Create an Active customer.
- Create a product with stock 3 and price 120.
- Issue a token for the customer.
- Generate a unique correlation ID.

**Act**

- Send an order creation command with quantity 2.

**Assert**

- Response returns the accepted/created status per the API contract.
- Order query returns Confirmed.
- Total equals 240.
- Available inventory decreases by exactly 2 or reservation increases by exactly 2 per the data model.
- Exactly one OrderConfirmed event is attached to the right order ID.

### 16.4. Out-of-Stock Test Case

- Create a product with stock 1.
- Send a request with quantity 2.
- Verify the API returns the specified business error.
- Verify no Confirmed order exists.
- Verify inventory is not negative and has not decreased.
- Verify no OrderConfirmed event is emitted.

### 16.5. Separating Tests

One API test checks the response and order state. One integration test checks transactions/inventory. One contract test checks the event schema. One small UI test verifies the user sees the order confirmation. This separation gives each test one primary objective and makes failures easy to localize.

## 17. Complete Example: Asynchronous Report Generation Job

### 17.1. Requirement

A user requests report generation. The API accepts the request and returns a job ID. A worker processes it in the background. The user can view status and download the artifact once the job completes.

### 17.2. Entry Point

`POST /reports` is the starting point. The 202 Accepted response contains the job ID.

### 17.3. Observation Points

- `GET /jobs/{jobId}` for status.
- `ReportCompleted` event if needed by downstream consumers.
- Download endpoint for the artifact.
- UI displaying status and download link.

### 17.4. Test Flow

1. Create input data and an authorized user.
2. Call the report creation API.
3. Verify the job ID and initial status.
4. Poll job status until Completed or Failed within the deadline.
5. If Completed, download the artifact and check core metadata/content.
6. Verify the event if the event is a requirement.
7. Clean up the job and artifact after the worker finishes.

Do not assert the job is completed immediately after the 202 response. Nor should an emitted event be treated as proof the artifact is ready if the contract separates the two steps.

## 18. Entry Point and Observation Point Selection Matrix

| Test type | Entry point | Observation point | What to avoid |
|---|---|---|---|
| Domain rule | Public domain/application method | Result and state | Calling private methods |
| API contract | HTTP endpoint | Response contract | Bypassing middleware by calling service directly |
| Repository integration | Repository interface | Database state/transaction | Fake database that does not simulate needed semantics |
| Message contract | Publisher/consumer boundary | Schema, key, event content | Counting invocations only |
| Async job | Job submission API | Job status and artifact | Treating Accepted as Completed |
| UI journey | Accessible control | Visible/accessibility state | CSS classes and DOM positions |
| Authorization | Protected endpoint/action | Denial and absence of side effects | Using a higher-privilege actor |
| Observability | Measured operation | Metric/log/trace contract | Asserting volatile internal log phrasing |

## 19. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Appropriate practice |
|---|---|---|
| Test calls private methods | Locks test to implementation | Use meaningful public boundaries |
| Asserting entire internal call sequence | Harmless refactoring breaks tests | Assert state and contracts |
| UI selectors using auto-generated CSS classes | Brittle locators | Roles, accessible names, or stable test IDs |
| Using `nth-child` as primary locator | Layout changes pick wrong elements | Semantic locators and uniqueness |
| Asserting only 202 response | Does not verify job completion | Observe job state/artifact |
| Asserting only database records | Misses response or event contracts | Choose observation based on requirements |
| Asserting only event count | Does not verify right entity/payload | Check keys, schema, and correlation |
| Fixed sleep to wait | Slow and flaky | Condition-based wait with deadline |
| Using shared fixtures | Tests interfere with each other | Separate namespaces and cleanup |
| Test-only hooks bypassing business rules | Masks real execution paths | Use hooks only for setup; test flow via real entry points |
| Internal logs as sole assertion | Logging changes break tests | Use state/contracts; telemetry for diagnostics |
| Admin token for authorization tests | Fails to test real actor permissions | Create identity and role matching scenario |

## 20. Automation Boundary Design Process

1. **Read the requirement:** identify actions, actors, conditions, and outcomes.
2. **Select test level:** unit, component, API, integration, or UI.
3. **Select entry point:** a public, stable boundary with sufficient behavioral coverage.
4. **Select primary observation:** where the requirement is directly proven.
5. **Add secondary observations:** state, events, side effects, or telemetry as needed.
6. **Define contracts:** inputs/outputs, errors, state transitions, and side effects.
7. **Prepare fixtures:** isolated data, clearly named, with cleanup.
8. **Create seams:** inject clocks, randoms, repositories, providers, or schedulers when control is needed.
9. **Write semantic assertions:** avoid locking to private implementations.
10. **Handle asynchrony:** poll conditions, event correlation, and finite deadlines.
11. **Verify stability:** run repeatedly, run in parallel, and validate selectors/fixtures.
12. **Add evidence:** request IDs, entity IDs, traces, and artifacts on failure.
13. **Trace:** link the test to requirements, risks, and tested boundaries.

## 21. Checklist Before Finalizing Test Automation

- [ ] Requirements and outcomes are observable.
- [ ] Entry point sits at the boundary matching the test question.
- [ ] Entry point has a clear and stable contract.
- [ ] Observation point proves the right outcome, not just an intermediate step.
- [ ] Accepted, committed, and completed are distinguished.
- [ ] State verification and interaction verification are chosen intentionally.
- [ ] Assertions do not depend on private methods or internal call sequences.
- [ ] Test level matches risk and semantics under test.
- [ ] Fixtures have business-meaningful names, isolated data, and reliable cleanup.
- [ ] UI locators prefer roles, accessible names, and labels.
- [ ] Test IDs are used only when semantic locators are insufficient.
- [ ] API assertions check contracts without locking onto random metadata.
- [ ] Database/event observations check the right boundary and correlation.
- [ ] Async tests wait on conditions with deadlines, without fixed sleeps.
- [ ] Negative tests check both responses and absence of side effects.
- [ ] Authorization tests use the right actor and protected boundary.
- [ ] Test seams do not alter production semantics.
- [ ] Test-only endpoints/hooks are controlled and used only for intended purposes.
- [ ] Failure output includes IDs and sufficient context for investigation.
- [ ] Secrets and sensitive data do not appear in artifacts.
- [ ] Tests are traced to requirements and risks.

Choosing the right entry point lets a test start from a meaningful and stable action. Choosing the right observation point bases conclusions on outcomes the contract genuinely promises. When both boundaries are designed purposefully, tests withstand refactoring, pinpoint failures at the right layer, and provide sufficient evidence for long-term team maintenance.
