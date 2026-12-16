# Separating Observable Behavior from Implementation Descriptions

In **VALIDATION_TESTING_TEST_DESIGN**, test design starts with understanding what the system must do for its users and integrated systems. A requirement may simultaneously describe business outcomes, UI elements, data structures, and how developers plan to build the feature. If all of those details are treated as acceptance criteria, the test suite easily becomes coupled to the current source code and misses what users actually need.

Separating observable behavior from implementation descriptions helps translate requirements into test cases with clear inputs, expected results, and verification evidence. This approach also lays the groundwork for applying equivalence partitioning, boundary value analysis, decision tables, state transitions, and risk-based testing.

## 1. Distinguishing Behavior from Implementation

**Observable behavior** is what an actor can perceive when interacting with the system through a defined interface or contract. The actor may be an end user, client application, integrated service, or operations staff. Behavior is typically expressed through:

- **Conditions and context:** who is acting, what the initial state is, what permissions apply, and whether related data is valid.
- **Inputs and actions:** data submitted, operations invoked, or events received.
- **Direct results:** displayed content, response codes, returned data, or error messages.
- **Observable changes:** business state changes, records visible through a query API, sent notifications, or integration events emitted per contract.
- **Constraints:** data limits, access permissions, response times, uniqueness, or required security rules.

**Implementation descriptions** explain how the system produces that behavior using internal structures and mechanisms—for example, class names, method names, internal call sequences, table names, SQL statements, cache types, libraries, frameworks, or directory layouts.

| Content in Description | Classification | Question During Test Design |
|---|---|---|
| User submits a valid order and receives an order ID | Behavior | Does the response contain a valid order ID that can be queried? |
| New order has status **PENDING** | Behavior | Can that status be observed through the order-reading contract? |
| System calls **OrderService.create()** | Implementation | Is there any public requirement mandating this internal call? |
| Data is stored in table **orders** | Usually implementation | Which order attributes do users or integrated systems need to observe? |
| Event **OrderCreated** is emitted per published schema | Integration behavior | Does the consumer receive the event matching the schema and data? |

The boundary depends on the contract. For instance, event names and schemas are internal details if they exist only as uncommitted technical choices. They become testable behavior when integration documentation specifies that another system will consume and rely on that event.

Not every internal property is excluded from testing. If a requirement mandates that sensitive data be encrypted at rest, that the system retain an audit trail, or that a specific implementation mechanism is a mandatory architectural constraint, the team must identify appropriate evidence to verify that requirement. What matters is grounding it in the requirements or contracts rather than inferring it from existing source code.

## 2. Finding Verifiable Behavior

When reading a requirement sentence, highlight phrases describing outcomes that an actor can verify. Then ask: "Who observes it?", "Through what channel?", "Under what conditions?", and "What evidence proves the result is correct?"

For example, the following sentence mixes behavior and implementation:

> When a customer confirms the cart, the system calls **OrderService.create()**, inserts a row into the **orders** table, decrements inventory in the database, and returns an order ID.

It can be separated into verifiable statements:

1. The customer is logged in, the cart contains items with sufficient stock, and the order data is valid.
2. When submitting the order request, the system returns a success result with an order ID.
3. The order can be queried using the returned ID and has an initial status matching the business rule.
4. Available inventory changes accurately according to the specified reservation or stock-deduction policy.
5. If the integration contract requires emitting an order-created event, the system emits the event with the order ID and schema-compliant payload.

These statements define outcomes meaningful to the customer or integrator. The team can refactor service classes, switch databases, or add caching without breaking acceptance tests, provided the observable contract remains intact.

To rewrite a requirement, you can use this structure:

| Element | Details to Clarify |
|---|---|
| Actor | Who or which system initiates the action? |
| Preconditions | What permissions, states, and initial data are required? |
| Action | What data does the actor send or what operation does it perform? |
| Success outcome | Which response and business changes must occur? |
| Failure outcome | Which error is returned and which state must remain unchanged? |
| Constraints | Which limits, timing, security, and rules apply? |
| Observation point | Which published API, UI, event, notification, or verification channel provides evidence? |

If an observation point or expected result cannot be identified, the requirement is not yet clear enough to create a reliable test case. Record questions to confirm with the business owner or contract owner; never choose an expected result simply because it matches how the current code happens to behave.

## 3. Selecting Observation Points and Expected-Result Sources

A behavior may be observable at multiple layers. Choose the point closest to the contract the test is verifying:

- **User interface:** text content, control states, messages, and ability to proceed to the next action. Verify exact coordinates or colors only when UI requirements mandate them.
- **API:** HTTP status codes, response structure, data fields, error codes, and input validation rules.
- **Business state:** lookup results via supported APIs or UI, such as an order transitioning to **PENDING**.
- **Integration:** events, webhooks, exported files, or notifications sent to consumers per published contracts.
- **Non-functional requirements:** response time, load capacity, security, or resilience, with predefined thresholds and measurement conditions.

A **test oracle** is the source used to decide whether actual results are right or wrong. This source must come from agreed requirements, business rules, UI standards, or integration contracts. Never use incidental behavior of the implementation as the expected baseline.

For example, if a requirement states the total equals the sum of line items after applying discounts, tests must compute the result from the agreed rule. Do not take the value returned by an existing internal function directly as the expected result, as doing so can replicate the same defect in both the program and the test.

For asynchronous processing, define completion conditions and wait limits according to requirements. For example: after an order-creation request is accepted, the event must appear on the integration channel within the specified SLA. Avoid using arbitrary wait timeouts and concluding the system is faulty without committed timing criteria.

## 4. From Behavior to Test Cases

Consider an illustrative requirement:

> A logged-in customer can place an order when the cart is non-empty and all products have sufficient stock. The system returns an order ID; the new order has status **PENDING**. If any product lacks sufficient stock, the system rejects the order and creates no new order.

First, translate the requirement into observable conditions:

- Cart is empty or non-empty.
- Requested quantity of each product is within available stock or exceeds it.
- Response indicates success or rejection according to rules.
- Whether an order is created.
- Whether order status and available stock update according to rules.

Next, apply appropriate design techniques:

**Equivalence partitioning and boundary values.** For order quantity, partitions may include valid quantity, zero quantity, negative quantity, and quantity exceeding available stock. If a rule allows at most **M** items per line, test at least **M - 1**, **M**, and **M + 1**. Use these boundaries only after the limit **M** is confirmed in the requirements.

**Decision tables.** When outcomes depend on multiple conditions, list combinations to avoid gaps:

| Cart Has Items | All Products Have Sufficient Stock | Expected Result |
|---|---|---|
| Yes | Yes | Accept order, return order ID |
| Yes | No | Reject, create no order |
| No | Not applicable | Reject, create no order |

**State transitions.** For orders, identify valid states and transitions, such as **PENDING** to **PAID** upon successful payment. Verify both valid transitions and actions prohibited by business rules. Do not assume all states or state names are valid unless documented.

**Risk-based testing.** Prioritize high-impact scenarios such as duplicate orders when a customer resubmits a request, accepting orders despite insufficient stock, or reporting success when the order cannot be queried. Weigh likelihood, impact, and detectability to determine test depth.

A test case should explicitly state preconditions, input data, actions, expected results, and source requirements. For example:

~~~text
ID: TC-ORD-002
Requirement: REQ-ORD-01
Objective: Reject order when a product lacks sufficient stock
Preconditions:
  - Customer is logged in.
  - Cart contains product A with requested quantity of 3.
  - Available stock for product A is 2.
Execution:
  - Submit the order placement request with the current cart.
Expected Results:
  - System returns a rejection response per the published error contract.
  - No new order is created for this request.
  - Available stock is not reduced due to the failed request.
Evidence:
  - API response.
  - Order lookup result via supported channel.
  - Inventory state observed via UI or business API.
~~~

Specific error codes and response payloads must come from the actual API contract. The example above does not invent an unspecified HTTP code or error message.

## 5. Keeping Tests Stable When Implementation Changes

Tests at each level have different observation targets:

- **Unit tests** can inspect functions, classes, and execution branches directly because their goal is to verify small units of code. Internal details fit this scope.
- **Integration tests** verify that components or systems collaborate properly across integration boundaries. They may inspect data contracts, transactions, events, or cross-component error handling.
- **Acceptance / end-to-end tests** focus on behavior visible to users or integrators through supported interfaces.

Acceptance tests should not depend on internal function names, private method call order, table names, or cache keys if those details are not part of the contract. For instance, a test that passes only when **OrderService.create()** is called exactly once may fail after the team refactors to a different processing architecture, even though the customer still receives exactly one order. For acceptance goals, what must be verified is the final outcome and the rule against creating duplicate orders.

Mocks must also be used at the appropriate scope. In unit tests, mocking a payment gateway helps verify how a unit handles success or failure outcomes. In integration tests, however, replacing the entire payment gateway with a mock means the test no longer proves the real connection contract. Choose test doubles to match the test objective and document what was replaced.

## 6. Tracing from Requirements to Evidence

Every test case should link back to a requirement ID or business rule. A useful traceability chain is:

**Requirement → Observable Behavior → Test Condition → Test Case → Result and Evidence**

Example:

| Requirement | Behavior to Verify | Test Case | Evidence |
|---|---|---|---|
| REQ-ORD-01 | Order placed successfully when stock is sufficient | TC-ORD-001 | Order creation response and order lookup result |
| REQ-ORD-02 | Rejected when stock is insufficient | TC-ORD-002 | Error response, no new order, stock unchanged |
| REQ-ORD-03 | New order has correct initial status | TC-ORD-003 | Status via lookup API |

Bidirectional traceability helps detect untested requirements and unjustified tests. When requirements change, the team can identify which test cases need updating. When a test fails, the requirement ID and evidence help distinguish a business defect, an integration bug, or an issue in the test script itself.

## 7. Common Pitfalls

1. **Turning technical design into acceptance criteria.** For example, requiring a test to confirm a specific database table was updated even though the business contract only requires that the order can be queried. Verify through published observation points unless storage structure is an explicitly required constraint.
2. **Using program output as the expected result.** This can cause tests to replicate bugs in the program. Derive expected results from an agreed independent rule.
3. **Checking only the immediate response.** An API may return success while the business state fails to update. Verify meaningful side effects whenever the requirement mandates them.
4. **Ignoring failure cases and side effects.** When an operation is rejected, verify what must not happen, such as not creating a record or not deducting stock.
5. **Introducing unconfirmed assumptions into tests.** Error codes, quantity limits, processing times, and retry policies must have clear sources.
6. **Using internal inspection at the wrong level.** Spying on or mocking internal calls can be useful for unit tests, but usually fails to prove end-to-end behavior.

## 8. Pre-Test Writing Checklist

- [ ] Actors, preconditions, inputs, and actions are identified.
- [ ] Expected results describe grounded behaviors or constraints.
- [ ] Every outcome has a specific observation point and expected-result source.
- [ ] Success cases, failure cases, and critical side effects are considered.
- [ ] Equivalence partitioning, boundary values, decision tables, or state transitions are selected where appropriate.
- [ ] Priorities reflect business and technical risks.
- [ ] Test cases have traceability links to requirements and are reproducible with deterministic data.
- [ ] Implementation details are verified only when they are the target of the test level or an explicit requirement constraint.

## 9. Practice Exercise

A requirement states: "When a user enters a valid unused email and submits the registration form, the system creates an account and displays a registration success message. If the email is already in use, the system rejects the registration."

Perform the following steps:

1. Underline observable behaviors and circle implementation details, if any.
2. Rewrite the requirement into preconditions, inputs, actions, success outcomes, and failure outcomes.
3. Identify observation points to verify that the account was created and that a duplicate email does not create a second account.
4. Create equivalence partitions for valid emails, malformed emails, and existing emails; add boundary values if the requirement specifies length limits.
5. Assign requirement IDs and test case IDs, then record the expected-result source.

**Self-assessment criteria:** Someone else can execute the tests without reading the source code; pass/fail is decided from agreed requirements; each test has inputs, conditions, expected results, and evidence; changing storage mechanisms or class names does not invalidate acceptance tests as long as public behavior remains intact.

Separating behavior from implementation is an analytical step that keeps tests focused on the value the system commits to deliver. When each behavior is expressed with clear conditions, defined observation points, and independent expected-result sources, the team can design test cases with meaningful coverage, straightforward traceability, and resilience to technical change.
