# System and E2E: Selecting Entry Points and Observable End Outcomes

## 1. Why entry points and end outcomes determine E2E quality

System testing and end-to-end (E2E) testing validate product behavior through a flow meaningful to a user or calling system. An E2E scenario must answer two core questions: **where does the test begin, and what proves the journey completed properly?**

If the entry point is too low, the test may skip critical parts of the journey. For example, calling an internal order-processing function directly does not prove a user can create an order through the UI or public API. If the entry point is too broad, the test may pull in unrelated systems and conditions, making execution slow, hard to reproduce, and difficult to diagnose.

Similarly, checking only an immediate message or a successful HTTP status code can end the test before the business process actually finishes. A transaction might return an accepted status while a worker has not yet updated data, payment has not been reconciled, or notifications have not been sent.

Within **VALIDATION_TESTING_STRATEGY**, choosing the right entry point and end outcome helps:

- Accurately define the product boundary under validation.
- Cover meaningful journeys rather than checking fragmented technical steps.
- Establish reproducible initial conditions and appropriate data.
- Select oracles based on observable business states or effects.
- Properly handle asynchronous flows, intermediate states, and dependency failures.
- Reduce duplicate tests, flaky tests, and passes lacking sufficient evidence.

A solid scenario clearly specifies the actor, entry point, preconditions, actions, expected outcome, observation deadline, and evidence collection method.

## 2. Distinguishing entry point, execution steps, and end state

These concepts are often lumped together in a scenario, yet they serve distinct roles.

| Element | Meaning | Example in a booking journey |
| --- | --- | --- |
| Entry point | Boundary where the test injects the action into the system | User confirms booking in UI or client calls public API |
| Preconditions | State and data required before the action starts | User logged in, slot available, account has booking permission |
| Execution steps | Interactions and processing occurring during the journey | Check slot availability, create booking, invoke payment, process callback |
| End state | Business state or effect required to draw a conclusion | Booking confirmed exactly once, transaction linked, and user can look up booking |
| Evidence | Observable data compared against the oracle | API response, booking status, transaction ID, events, and traces |

The entry point does not have to be the first screen a user sees. It must be the boundary matching the test's objective. An API E2E test can start at the public API; a UI E2E test can start at the login page; a background-processing test can start by publishing a valid event through the supported broker.

Nor is the end state necessarily the last UI step. It is the state or effect proving the business goal has been satisfied. In asynchronous flows, the end state may appear after the initial response.

## 3. Selecting an entry point matching the validation goal

### 3.1. Starting from the journey or risk to validate

Before choosing a URL, screen, or API, write the scenario's objective as an outcome:

- A buyer completes an order and receives confirmation.
- A user only views resources within their own permissions.
- A duplicate payment callback does not generate duplicate transactions.
- A request is rejected when the time slot has already been booked by someone else.
- An event is processed and updates state within the agreed deadline.

Next, identify the first action within the scope requiring verification. If the risk involves user experience, starting from the UI may be necessary. If the risk lies in an API contract between two systems, the appropriate entry point may be the API. If verifying consumer message handling, starting from a valid event at the message broker boundary may be suitable.

The entry point should be high enough to cover the SUT's responsibilities without dragging in parts irrelevant to the objective. For instance, if the test validates the order service's callback handling logic, re-running the entire journey from the home page may add no extra evidence toward that risk.

### 3.2. Common entry point types

| Entry point | When appropriate | Considerations |
| --- | --- | --- |
| User interface (UI) | Validating user journeys, navigation, state rendering, and real interactions | Sensitive to UI changes, browser speed, and displayed data |
| Public API | Validating contracts used by clients or partners, auth, authorization, and API business logic | Does not prove overall UI behavior or usability |
| Published integration interface | Validating SUT communication with external systems per contract | Must clearly define provider, consumer, and scope of responsibility |
| Event or message | Validating asynchronous processing from message receipt | Requires managing schema, correlation ID, ordering, retries, and seed data |
| Scheduled job or operational command | Validating batch, scheduler, import/export, or background tasks | Requires controlling time, prior state, and repeated execution effects |
| Physical device or real client | Validating flows dependent on devices, sensors, or user environments | Requires managing devices, versions, states, and reproducibility |

There is no single best entry point for every test. Choose based on target consumers, risks, system boundaries, and required evidence.

### 3.3. Avoiding entry points that are too low or too broad

**Too low:** calling an internal method directly or writing straight to the database can bypass authentication, validation, routing, transaction boundaries, and the contracts users actually traverse. This suits unit or component tests, but is insufficient to claim an end-to-end journey has been validated.

**Too broad:** starting from the home page, logging in across multiple providers, and navigating through unrelated features before reaching the target action increases runtime and unrelated failure points. If the objective is only validating a payment callback, long login and navigation steps become an unnecessary source of flakiness.

Pick the smallest entry point that still covers the boundaries and behaviors relevant to the objective. When a risk demands validating the entire experience, starting at the UI may be essential; when the risk sits at an integration contract, starting at the API or event boundary may fit better.

## 4. Defining reproducible initial conditions

An entry point is meaningful only when prior state is well-defined. If data, permissions, or configuration are unclear, the same action can produce different results across runs.

### 4.1. Precondition categories

Before execution, define:

- **Identity and permissions:** account, role, tenant, login session, or service identity.
- **Business data:** resources, order state, balance, time slots, records, or data relationships.
- **Configuration:** feature flags, endpoints, locale, timezone, limits, and retry policies.
- **Environment:** SUT version, artifacts, browser, device, database schema, and dependencies.
- **Time:** system date/time, token expiration, business windows, and run schedules.
- **Dependencies:** sandbox, stub, real provider, or message broker state.
- **Isolation conditions:** dedicated data per run, non-conflicting with other tests, and cleanup mechanisms.

Never place secrets, tokens, or real personal data in scenarios or logs. Use test accounts and data with the minimum required privileges.

### 4.2. Preparing data without bypassing tested behavior

Initial data preparation must align with the test objective:

- If testing account creation, start from a state without an account and create it through the supported UI or API.
- If testing processing of an existing order, fixtures or admin APIs can set up the prior state, provided setup does not replace the behavior under test.
- If testing migrations, seed data at the prior schema version and run the actual upgrade procedure.
- If testing a consumer, send the message through the broker boundary or published adapter rather than calling the internal handler directly if the goal is validating message receipt.

Document how data is created. If setup bypasses a critical step, the test cannot serve as evidence for that step.

### 4.3. Isolation and cleanup

E2E tests frequently create stateful data and affect multiple services. Ensure you:

1. Use unique identifiers per run or per worker.
2. Avoid sharing accounts, orders, time slots, or resources subject to concurrent modification.
3. Set timeouts and retry limits for setup steps.
4. Clean up data after testing or use controlled environment reset mechanisms.
5. Retain evidence long enough to investigate failed tests.

If cleanup fails, record it as a separate finding. Leftover data can affect subsequent runs and create hard-to-reproduce defects.

## 5. Defining observable end outcomes

### 5.1. End outcomes must tie to business goals

A good end outcome describes a meaningful state, not merely that a technical step executed. For example:

| Goal | Insufficient outcome | More meaningful end outcome |
| --- | --- | --- |
| Create order | API returns HTTP 200 | Order has reference ID, right status, required data persisted, and can be queried |
| Payment | Provider returns accepted | Transaction is reconciled per rules and order moves to expected status |
| Send notification | Worker invoked provider | Notification shows delivery/receipt status per observability and defined contract |
| Book slot | Screen shows "Success" | Booking created exactly once, slot reserved, and user can look up booking |
| Cancel subscription | Cancel button clicked | Subscription in canceled state, related access updated, and no invalid side effects |

An HTTP 2xx or UI message can be part of the evidence, but does not automatically prove the business task finished.

### 5.2. Sources for observing outcomes

End outcomes can be observed through one or more sources:

- **UI:** displayed status, reference ID, messages, and ability to proceed to next steps.
- **API:** response body, status code, resource state, and identifying headers.
- **Business data:** records or invariants permitted to be checked via test-supporting interfaces.
- **Events/messages:** events emitted, processed, or routed to dead-letter per rules.
- **External systems:** confirmations from sandbox or provider reconciliation APIs.
- **Telemetry:** logs, metrics, traces, audit events, and correlation IDs.

Select observation sources matching the objective's boundary. When testing user-visible behavior, UI or public API should be the primary source; internal data can supplement evidence when verifying consistency. When testing an integration contract, boundary responses or events may serve as the primary oracle.

### 5.3. Avoiding reliance on unstable implementation details

An E2E test becomes brittle if it asserts too many internal details such as table names, query ordering, thread names, or non-contractual log formats. Prefer states and outcomes committed by the product.

Checking databases or logs is acceptable when they are suitable and permitted evidence sources, but keep them separated:

- **Business assertions:** the product produces the right outcome.
- **Technical assertions:** a service calls the right endpoint, writes the right event, or follows internal structure.

Technical assertions are highly useful in component and integration tests. In E2E, retain only internal checks required to prove risks unobservable through public interfaces.

## 6. Handling asynchronous results and eventual consistency

Many system journeys do not finish within the initial request. An API may return accepted or pending while a queue consumer, scheduler, or callback updates the final state later.

### 6.1. Distinguishing acknowledgment from business completion

For instance, an order creation API might return an order ID and pending status. This proves the request was accepted per contract, but does not yet prove payment succeeded or the order was confirmed.

Scenarios must separate:

1. Synchronous outcome: request accepted or rejected.
2. Intermediate state: order awaiting processing, payment pending.
3. Final outcome: order confirmed, payment failed, or workflow canceled per rules.

Never place final assertions immediately after the initial response if the system is designed for asynchronous processing.

### 6.2. Waiting on conditions rather than fixed sleeps

A fixed sleep can be too short when the system slows down and waste time when it is fast. Instead, poll an observable condition with an overall timeout:

~~~text
deadline = start_time + defined_timeout

while current_time < deadline:
    read state via appropriate observation interface
    if state reaches expected result:
        PASS
    if state transitions to terminal error:
        FAIL with state evidence
    wait a short bounded polling interval

FAIL due to timeout, with final state and trace
~~~

Polling intervals should be controlled to avoid adding significant load. Timeouts must be grounded in commitments or journey characteristics, not picked arbitrarily to help tests pass.

### 6.3. Defining terminal states and unexpected states

An E2E monitor should know:

- Which states represent success.
- Which states represent terminal failure.
- Which states are intermediate and warrant continued waiting.
- Maximum duration allowed in intermediate states.
- Whether transactions can be canceled or compensated.
- How to detect duplicate or conflicting outcomes.

For example, an order may take states `CREATED`, `PAYMENT_PENDING`, `CONFIRMED`, `PAYMENT_FAILED`, or `CANCELLED`. The scenario must define valid state transitions and must not treat `PAYMENT_PENDING` as complete.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAYMENT_PENDING
    PAYMENT_PENDING --> CONFIRMED: Payment confirmed
    PAYMENT_PENDING --> PAYMENT_FAILED: Payment terminal failure
    PAYMENT_PENDING --> CANCELLED: Expired or canceled per rules
    CONFIRMED --> [*]
    PAYMENT_FAILED --> [*]
    CANCELLED --> [*]
~~~

This diagram is illustrative only. Actual states and transitions must come from the product's business rules.

## 7. Designing oracles for final outcomes

An oracle is the basis for deciding whether observed results are correct. An E2E journey may require multiple oracles across different boundaries.

### 7.1. Single and composite oracles

A single oracle might be a resource status or API response. A composite oracle might simultaneously require:

- The user receives a reference ID.
- The resource holds the right final state.
- The associated transaction is linked properly.
- No duplicate records exist.
- Required events have been processed.
- The user can query or continue actions according to rules.

Do not add unrelated assertions merely to inflate check counts. Every assertion must support a specific requirement or risk.

### 7.2. Using business invariants

Invariants describe conditions that must always hold after the journey finishes. Examples:

- A transaction ID is recorded as paid only once.
- A resource is not confirmed for two overlapping bookings.
- Total allocations never exceed available quantity.
- Users cannot read resources outside their permitted scope.
- A canceled order cannot revert to paid without a defined restoration workflow.

Invariants are often more durable than UI-detail assertions, though they must be expressed accurately per product policy.

### 7.3. Checking side effects as well

An action can produce multiple side effects: sending email, emitting events, updating inventory, or recording audit logs. Determine which side effects are mandatory for the journey and which must not happen.

For instance, canceling an order may require releasing inventory and emitting a cancel event. Checking only order status might miss unreleased inventory. Conversely, if email is best-effort and not a business-blocking condition, do not force every E2E run to wait for an email to reach a real inbox.

## 8. Complete example: selecting entry and end points for an ordering journey

### 8.1. Objective

Validate that a customer can order an in-stock product, pay successfully, and look up the confirmed order.

### 8.2. Entry point

Because the goal includes the purchasing experience, the right entry point is the product page or cart inside the web application using a logged-in test account. If the goal were solely validating the order-creation API, the public API could serve as the entry point in a separate scenario.

### 8.3. Preconditions

- Test account has purchasing permissions.
- Product has sufficient inventory and a known price.
- Cart contains no leftover data from previous runs.
- Payment gateway is in sandbox mode with an accept-transaction scenario.
- Application version, configuration, and data are recorded.
- Each run carries its own reference ID for traceability.

### 8.4. Actions and final outcome

| Stage | Action | Observation |
| --- | --- | --- |
| Entry point | Open product page and add to cart | Product and quantity displayed correctly |
| Order creation | Confirm shipping details and place order | Order ID issued, initial status accurate |
| Payment | Select sandbox method and confirm | Transaction carries reference ID and scenario outcome |
| Async processing | Wait for callback/event processing | Order transitions to `CONFIRMED` within deadline |
| Final outcome | Open order detail page | User sees confirmed order, accurate amount, and products |
| Supplemental check | Cross-check transaction state and inventory | No duplicate transaction; inventory updated per rules |

### 8.5. Illustrative scenario

~~~gherkin
Feature: Order completion

  Scenario: Customer pays successfully
    Given the customer is logged in
      And the product has sufficient inventory
      And the sandbox payment gateway accepts the transaction
    When the customer adds the product to the cart
      And confirms the order
      And completes payment
    Then the system creates an order with a unique reference ID
      And the order transitions to the CONFIRMED state
      And the payment transaction is linked properly to the order
      And the customer can look up order details
      And inventory is updated according to sales rules
~~~

### 8.6. Conclusion boundaries

This scenario validates one happy path with one account type, one sandbox configuration, and one product type. It does not prove:

- Declined or timed-out payments are handled properly.
- Duplicate callbacks do not create duplicate transactions.
- Concurrent buyers do not drive inventory negative.
- All shipping methods or user roles work.
- Performance holds under high load.

Those risks require separate scenarios or testing at appropriate layers. Stating boundaries prevents reports from overgeneralizing one successful journey into a conclusion about the entire product.

## 9. Example: E2E for asynchronous event processing

Not all E2E tests start at the UI. Suppose the goal is validating that the notification service processes an order-confirmed event.

**Entry point:** send a valid event via the supported topic or integration endpoint with a unique event ID and correlation ID.

**Preconditions:** consumer is running, event schema is valid, notification environment is sandboxed, and recipient is a test address.

**Final outcome:** event is processed per rules, delivery status is recorded, and no duplicate notification exists for the same event ID.

The scenario should validate:

1. Valid event is accepted.
2. Consumer processes it and creates a notification request.
3. Sandbox provider returns expected response.
4. Processing status is updated and queryable.
5. Resending the same event causes no side effects beyond idempotency rules.
6. If the provider hits a transient error, retries and dead-letter handling follow policy.

Here, the entry point is the message boundary rather than the order screen. That fits because the test targets consumer contract and behavior. Another product-level E2E test may start from the UI and trace the entire path through to notification.

## 10. Diagnosing failures and reducing flaky tests

### 10.1. When a test fails

When the final outcome is not reached, classify the failure:

- Input action was not accepted.
- Preconditions were wrong or setup data failed.
- SUT mishandled business rules.
- External dependency was unavailable or returned unexpected results.
- Asynchronous job did not finish within the deadline.
- Oracle or observation method was wrong.
- Cleanup or shared data affected the result.

Collect UI screenshots when appropriate, sanitized requests/responses, resource states, logs, traces, correlation IDs, and timestamps. Evidence must suffice to tell whether failure occurred at entry, during processing, or at the termination condition.

### 10.2. Common causes of flaky tests

| Cause | Symptom | Mitigation |
| --- | --- | --- |
| Fixed sleep waits | Sometimes passes, sometimes times out | Wait on conditions with deadlines |
| Shared data | Passes solo, fails in parallel | Isolate data and identify by run |
| Unstable sandbox dependencies | Provider returns random errors | Use stubs for deterministic tests; keep controlled sandbox tests |
| Oracle checks too early | Initial response passes while final state is incomplete | Separate intermediate states and final outcomes |
| Brittle UI locators | Breaks when layout changes | Use stable role/label locators and test user behavior |
| Incomplete cleanup | Later runs affected | Use idempotent cleanup, track leftover data, and reset cleanly |
| Clock or timezone differences | Wrong results at date/time boundaries | Control clocks, timezones, and temporal data |

Do not automatically retry every failure until green without preserving the first failure. Retries can help distinguish transient errors, yet they can also mask concurrency issues or unstable dependencies.

### 10.3. Keeping E2E tests focused

An E2E test should have a clear goal and just enough checkpoints to prove it. If one scenario bundles too many independent journeys, failures become hard to pinpoint and reruns become costly.

Split into:

- E2E for critical user journeys.
- E2E for specific risky contracts or integration flows.
- Component tests for internal logic and broad edge cases.
- Dedicated non-functional tests for load, resilience, or security.

Splitting by objective keeps signals crisp while preserving representative end-to-end journeys.

## 11. E2E scenario design template

Use this template when designing a scenario:

~~~text
Scenario ID / name:
Business objective or risk:
SUT scope:

Actor:
Entry point:
Rationale for entry point:

Preconditions:
- Identity and permissions:
- Initial data:
- Configuration and environment:
- Dependency state:

Main actions:
Key steps or events:

Expected final outcome:
Allowed intermediate states:
Terminal error states:
Wait timeout:

Oracle:
Observation sources:
Evidence to retain:
Correlation ID / reference ID:

Cleanup:
Conclusion boundaries:
Uncovered risks:
~~~

This template forces designers to lock down both entry and exit points before writing automation. If a field cannot be filled because a business decision is missing, record the question and owner rather than guessing.

## 12. Checklist for choosing entry points and end outcomes

- [ ] E2E objective describes the business outcome to validate.
- [ ] Entry point sits at the boundary matching the objective and SUT scope.
- [ ] Rationale for choosing UI, API, event, scheduler, or integration interface is clear.
- [ ] Entry point neither skips tested behavior nor pulls in excess scope.
- [ ] Preconditions for identity, permissions, data, config, and dependencies are defined.
- [ ] Setup data does not replace the step under validation.
- [ ] Data is isolated per run and has a cleanup plan.
- [ ] End outcome is an observable business state or effect.
- [ ] Acknowledgment responses, intermediate states, and business completion are clearly separated.
- [ ] Asynchronous flows have bounded wait conditions and overall timeouts.
- [ ] Oracles verify both primary outcomes and key side effects.
- [ ] Evidence links to version, environment, data, and correlation ID.
- [ ] Scenario explicitly states conclusion boundaries and uncovered risks.
- [ ] On failure, sufficient logs, traces, and states exist for diagnosis.

Choosing observable entry points and end outcomes ensures system/E2E tests prove the exact journey they were designed to validate. When entry points reflect true boundaries, preconditions are reproducible, and oracles verify final business states, test results become far more trustworthy and actionable for quality decisions.
