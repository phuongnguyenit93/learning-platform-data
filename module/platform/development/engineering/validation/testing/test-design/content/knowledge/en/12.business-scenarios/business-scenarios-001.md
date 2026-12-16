# Designing Tests from Use Cases, User Stories, or User Journeys

## Objectives

Product requirements are often described in multiple forms: a use case describes how an actor achieves a goal, a user story states a user's need and value, and a user journey shows the experience across multiple stages and touchpoints. Each form provides a different perspective. A test designer needs to turn them into executable scenarios, concrete data, expected results, and traceability links back to the source.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, designing tests from business scenarios helps identify the user behaviors that must be guaranteed, alternative and exception branches, decision rules, pre-/post-states, and cross-component impacts. The goal is to build a test suite that reflects business objectives and real risks, rather than merely turning every sentence in a document into a click step.

This lesson presents how to read use cases, user stories, and user journeys; distinguish business scenarios from test cases; decompose main flows, alternative flows, and exceptions; choose data and oracles; construct traceable test cases; and inspect limitations when requirement sources are incomplete or only describe the experience at a high level.

## 1. Three Business Description Sources and Their Testing Value

Use cases, user stories, and user journeys may describe the same feature, yet they serve different purposes. They should not be used completely interchangeably.

| Source | Focus | Typical information | Value for test design |
|---|---|---|---|
| Use case | Interaction between an actor and the system to achieve a goal | Actors, preconditions, trigger, main flow, alternative flows, exceptions, postconditions | Creating test scenarios per flow and condition |
| User story | Need and value of a user role | Role, need, benefit, acceptance criteria | Identifying behaviors to verify and acceptance criteria |
| User journey | Experience across stages and touchpoints | Stages, actions, channels, expectations, obstacles, perceptions, improvement opportunities | Detecting cross-channel breakpoints, continuity issues, and real-world situations |

One use case may encompass multiple user stories; one user story may appear in one or more journeys; one journey may traverse multiple use cases and systems. When converting them into tests, preserve the links among sources to avoid losing context.

### 1.1. Use case: goal and interaction flows

A use case describes how one or more actors interact with a system to achieve a goal. A good use case typically includes:

- **Name and goal:** the business outcome the actor wants to achieve.
- **Primary actor:** the person or system that initiates the interaction.
- **Secondary actor:** a supporting system or service.
- **Trigger:** the event that starts the use case.
- **Preconditions:** what must be true before starting.
- **Minimal guarantees:** what the system must preserve even if the use case does not complete.
- **Success guarantees:** the state that must be reached when the use case completes successfully.
- **Main flow:** the interaction sequence leading to the goal.
- **Alternative flows:** valid ways of handling the goal that differ from the main flow.
- **Exceptions:** error conditions or situations that prevent the goal from completing.

For testing, the main flow typically produces the first successful test scenario. Alternative flows and exceptions provide sources for negative tests, condition tests, state tests, and integration tests. Preconditions together with minimal guarantees help determine which data must remain unchanged when an operation fails.

### 1.2. User story: need and acceptance criteria

A user story is commonly expressed in the structure:

> As a [role], I want [capability], so that [value achieved].

Example:

> As a customer, I want to view my order status so that I know which step my order is currently being processed at.

A user story states value, but it is not yet sufficient to create detailed test cases. Acceptance criteria must clarify data, conditions, permissions, states, and outcomes. They can be expressed using Given–When–Then:

```gherkin
Scenario: Customer views the status of an order they are authorized to access
  Given the customer is logged in
  And the order belongs to the customer's account
  And the order is in SHIPPED status
  When the customer requests to view the order status
  Then the system displays the SHIPPED status
  And displays the shipping information permitted to be viewed
```

A story without concrete acceptance criteria is usually only sufficient for discussion, not yet sufficient to conclude pass/fail. The test designer needs to point out missing questions instead of inventing rules.

### 1.3. User journey: experience across multiple stages

A user journey describes the stages a user goes through to achieve a goal, potentially across multiple channels and multiple systems. For example, a purchasing journey may consist of discovering a product, adding to cart, paying, tracking delivery, and receiving the order.

A journey map may contain emotions, expectations, questions, pain points, or improvement opportunities. This information is very useful for finding risks, but not all of it constitutes testable expected results. Statements like "the customer feels reassured" must be translated into observable behaviors if the product has specific requirements, such as clear delivery status, notifications sent as committed, or an accessible tracking code.

Journeys are especially useful for uncovering cross-stage issues: data lost when switching devices, inconsistent state between an app and email, a customer unable to resume after a login session expires, or a manual support step not receiving information from the previous step.

## 2. Reading Requirement Sources Before Creating Tests

Do not convert every line in a use case or journey directly into a test case. First, determine the scope and clarity of the source.

### 2.1. Identify boundaries and business goals

Answer the following:

- Who wants to achieve what goal?
- Which systems are within the test scope?
- Which actors or dependencies participate?
- Which conditions must be true before starting?
- By which state or outcome is success defined?
- When completion is not possible, what must the system preserve or recover?

Boundaries are critical for multi-channel journeys. For example, if a test only verifies the e-commerce application, the shipping service may be a dependency. If the test verifies the entire delivery experience, the application, shipping service, and notification channel may all fall within the integration scope.

### 2.2. Distinguish events, actions, and outcomes

A line in a scenario may describe an external event, a user action, or a system response. Distinguish them to identify the right triggers and oracles.

| Type | Example | Testing question |
|---|---|---|
| Event | The shipping provider updates that the package was delivered | Does the system receive and process the event correctly? |
| User action | The customer requests to cancel an order | How are permissions and cancellation conditions checked? |
| System processing | The order transitions to DELIVERED status | Are the status and related data correct? |
| Observable outcome | The customer sees the delivered status | Does the displayed information match the confirmed status? |

### 2.3. Find hidden rules in natural language

Words such as "only when", "unless", "before", "after", "if", "simultaneously", "at most", "at least", and "within" often indicate conditions or limits that need testing.

Examples:

- "Only the order owner may cancel" indicates an authorization rule.
- "Cancel before the order is handed over to shipping" indicates a state-dependent condition.
- "Refund requests are processed within N days" indicates a time limit.
- "If payment has already been recorded, do not create a new transaction on retry" indicates uniqueness or idempotency.

Put these phrases into the question list or condition list in a decision table. Do not overlook them because they appear inside a long descriptive sentence rather than an acceptance criteria heading.

### 2.4. Identify unclear points

Phrases such as "process quickly", "appropriate message", "valid order", or "the user can continue" do not fully specify conditions and outcomes. Ask about:

- Exact values, thresholds, or deadlines.
- Roles, permissions, and ownership relationships.
- Valid states and allowed state transitions.
- Exact response content or result codes to observe.
- What happens when a dependency is slow or unresponsive.
- Which data must remain unchanged when an action is rejected.

Record the question, the authoritative person to confirm it, and the affected test cases. If no answer is available yet, mark the test condition as awaiting clarification or blocked according to the project process.

## 3. Decomposing a Use Case into Test Scenarios

A use case typically has multiple flows. Each flow should be examined as a source for creating test scenarios, though not every interaction step has to become an independent test case.

### 3.1. Main success flow

The main flow describes the normal path leading to a successful goal. Use it to create at least one scenario verifying:

- Preconditions are satisfied.
- The actor performs the actions properly.
- The system responds according to the rules.
- State and data reach the success postconditions.
- Required side effects are produced correctly.

Do not verify only the success message. If the use case commits to creating an order, reserving inventory, or recording a payment, verify the corresponding business state.

### 3.2. Alternative flow

An alternative flow is a way of completing or continuing the use case under conditions different from the main flow. Examples:

- The user chooses a different payment method.
- The user saves the cart to continue later.
- The system applies a different delivery option.
- The customer updates the address before confirmation.

An alternative flow may still succeed. Do not classify every branch that diverges from the main path as an error. Determine whether the end goal is achieved and which state is expected.

### 3.3. Exception flow

An exception flow describes conditions that cause an action to be rejected or unable to complete, for example:

- Invalid data or missing required fields.
- The user lacks permission.
- The resource is no longer available.
- A dependency returns an error or times out.
- The login session expires.
- The object's state does not allow the operation.

For each exception, identify the detection point, response, post-handling state, side effects, and how the user can continue or recover.

### 3.4. Decomposing by extension points and loop conditions

Some use cases have optional steps, repeated steps, or steps invoked from another use case. For example, a user can add multiple products to a cart before checkout. Determine the loop limits, stopping conditions, and the impact of each iteration.

Do not create a separate test case for every iteration if behavior does not change. Instead, select representative data, loop boundaries, and cases that change decisions—such as an empty cart, a cart with one item, or exceeding the item count limit.

### 3.5. Flow decomposition matrix

| Flow group | Question | Typical test scenarios needed |
|---|---|---|
| Main | How is the goal achieved? | Success flow with full postconditions |
| Alternative | Is there another valid way to achieve the goal? | Each option that alters outcomes or interactions |
| Exception | What prevents the operation? | Rejection, dependency failure, invalid data, permissions, or state |
| Boundary | Where does a condition change the outcome? | Just below, at, and just above the threshold |
| Loop/concurrency | What happens during repetition or concurrent actions by multiple actors? | Loop limits, duplicate requests, resource contention |
| Recovery | How does the user or system continue? | Retry, cancel, undo, or resume after interruption |

## 4. Converting User Stories and Acceptance Criteria into Tests

User stories are usually brief, so it is necessary to mine acceptance criteria and discuss with the product owner to clarify behavior.

### 4.1. Identify role and value

The role helps determine permissions and the data the user is allowed to access. Value helps identify important business outcomes. For example, the story "a customer wants to view order status to know where the order is" implies:

- The customer needs to be identified.
- Only orders within authorized scope may be viewed.
- The status must be updated from an authoritative source.
- Shipping information must be displayed according to policy.
- Non-existent or unauthorized orders must be handled safely.

Do not treat all implications as approved rules. Use them as analysis questions and confirm them with the requirement source.

### 4.2. Convert acceptance criteria into test conditions

Example acceptance criteria:

> A logged-in customer can view the status of their own order. If the order does not belong to the customer, the system denies access.

This can be decomposed into:

| ID | Condition | Action | Expected result |
|---|---|---|---|
| AC-ORDER-01 | Logged in; order belongs to user | Request to view order | Return status and permitted information |
| AC-ORDER-02 | Logged in; order belongs to someone else | Request to view order | Deny per policy; do not leak order data |
| AC-ORDER-03 | Not logged in | Request to view order | Require authentication per contract |
| AC-ORDER-04 | Order does not exist | Request to view order | Respond per not-found rule without disclosing other data |

AC-ORDER-02 through AC-ORDER-04 are conditions that must be confirmed if the original story does not describe them in detail. The table highlights situations that should be clarified rather than turning assumptions into requirements on your own.

### 4.3. Use Given–When–Then to clarify each scenario

```gherkin
Feature: View order status

  Scenario: Order owner can view shipping status
    Given the customer is logged in
    And order ORD-100 belongs to the current account
    And the order status is SHIPPED
    When the customer requests to view ORD-100
    Then the system returns status SHIPPED
    And displays only the permitted shipping information

  Scenario: User cannot view another account's order
    Given customer A is logged in
    And ORD-200 belongs to customer B's account
    When customer A requests to view ORD-200
    Then the system denies access per the access policy
    And does not disclose the contents or shipping information of ORD-200
```

The second scenario tests data protection behavior. Specific error codes and response payloads must follow the applicable security policy and API contract.

## 5. Converting User Journeys into Test Scope

A journey map provides an end-to-end view, but not every touchpoint is a test case. Identify which touchpoints correspond to verifiable product commitments and the handoffs between stages.

### 5.1. Read a journey by stages and touchpoints

For a purchasing journey, the stages may include:

1. Exploring products.
2. Selecting products and adding to cart.
3. Providing shipping information.
4. Paying.
5. Tracking the order.
6. Receiving the order or requesting support.

At each stage, record:

- The user's goal.
- The channels and touchpoints used.
- Data created or passed to the next stage.
- User expectations.
- Obstacles or pain points.
- Participating systems and dependencies.
- Risks if information or state is not preserved.

### 5.2. Convert pain points into test questions

| Pain point in journey | Test question that can be formed |
|---|---|
| Cart disappears when logging in on another device | What is the rule for syncing carts across sessions and devices? How are duplicate items merged? |
| Customer does not know whether payment completed | How are pending, succeeded, and indeterminate states displayed? |
| Delivery status updates slowly | Which status source is authoritative and what update latency is committed? |
| Customer must re-enter information | Which data is saved, for how long, and under what recovery conditions? |
| Support cannot find the order the customer is referring to | Which reference code links a support ticket to an order and what are the access permissions? |

A pain point is a signal to investigate, not an expected result. Convert it into an observable requirement or criterion before finalizing tests.

### 5.3. Check continuity across stages

A journey may succeed on individual screens yet fail during stage transitions. For example, payment succeeds but the order is not created; the order is created but the confirmation email lacks the order code; delivery status is updated but the tracking page still shows the old status.

Cross-journey test design should verify critical links:

- Identifiers are preserved across systems.
- User data is not lost or altered incorrectly.
- State transitions follow the proper business sequence.
- Events and notifications are emitted only when conditions are met.
- Users can resume after switching channels or experiencing an interruption, if the product commits to that.

### 5.4. Do not turn emotions into arbitrary assertions

A journey map may note "customer is confused", "feels reassured", or "distrusts". These descriptions reflect user research and should be kept as context. For software testing, find observable signals: is the message clear, is the state consistent, can the task be completed, does the needed information appear at the right time.

If a requirement concerns satisfaction or usability, use appropriate evaluation methods such as usability testing or criterion-based surveys; do not use a technical assertion to claim that the user is satisfied.

## 6. Process for Turning Business Scenarios into Test Cases

### Step 1: Select the source and identify the version

Record the source type (use case, story, or journey), ID, version, approval status, and product scope. If multiple sources describe the same behavior, identify their relationship and which source is authoritative when they conflict.

### Step 2: Identify goals and actors

Record the business goal, primary/secondary actors, permissions, channels, and data objects. Identify the SUT and dependencies for each test.

### Step 3: Decompose flows and branches

Separate the main flow, alternative flows, exceptions, boundary conditions, states, retries, and dependency interactions. For a user journey, mark stage transition points and where data/state is handed off.

### Step 4: Determine conditions and data

Turn conditions into constructible values: roles, states, monetary amounts, quantities, timestamps, object IDs, configurations, and dependency responses. Use equivalence partitioning, boundary value analysis, or decision tables where appropriate.

### Step 5: Define oracles and expected results

Every scenario must have a basis to judge right/wrong: acceptance criteria, business rules, contracts, states, or invariants. State both the outcomes that must occur and the effects that must not occur.

### Step 6: Choose the test level

Select unit, component, API, integration, UI, or end-to-end depending on the question to be verified. A business behavior can be tested at multiple layers with different goals; avoid repeating all logic at the UI layer if lower layers already verify it thoroughly.

### Step 7: Attach traceability and priority

Link test cases to source IDs, branches, rule IDs, and risks. Prioritize flows with high impact, sensitive data, access permissions, transactions, and critical integration points.

### Step 8: Review for gaps

Cross-check the source against the test list: which flow lacks a test, which condition lacks representative values, which exception lacks an oracle, which touchpoint lacks evidence, and which assumptions remain unconfirmed.

## 7. End-to-End Example: Placing and Tracking an Order

Suppose an approved use case is named "Place Order and Track Delivery". The goal is for a customer to create an order from a valid cart, pay via a supported method, and view processing status.

Illustrative rules:

- The customer must have a valid session to confirm an order.
- The cart must contain at least one available item.
- Prices and fees are calculated according to rules at confirmation time.
- An order is only created when payment conditions for the chosen method are met.
- Resending a confirmation request with the same request ID does not create a duplicate order if the idempotency contract specifies so.
- Delivery status is updated from the integrated shipping source.

This is a hypothetical set of rules for illustration. A real system may allow unpaid orders, cash on delivery, or holding an order in a pending state; always use the actual product rules.

### 7.1. Use case summary

| Component | Description |
|---|---|
| Use Case ID | UC-ORDER-01 |
| Name | Place Order and Track Delivery |
| Primary actor | Customer |
| Secondary actors | Payment service, shipping service, notification service |
| Trigger | Customer requests to confirm the cart |
| Preconditions | Valid session; cart has items; shipping address is provided |
| Success guarantee | Order is created with a unique ID and proper initial status |
| Minimal guarantee | When confirmation cannot proceed, no duplicate order or transaction is created outside rules |

### 7.2. Main flow

1. Customer reviews the cart.
2. System checks items and available quantities.
3. Customer confirms shipping address and delivery method.
4. System calculates total amount and fees per rules.
5. Customer selects a payment method.
6. System sends a payment request or processes according to the chosen method.
7. When payment conditions are met, system creates the order and returns the order ID.
8. System emits a confirmation notification request per contract.
9. Customer opens order details and views current status.

### 7.3. Alternative flows and exceptions

| ID | Situation | Behavior to verify |
|---|---|---|
| ALT-01 | Customer changes address before confirmation | Fees and delivery coverage are recalculated for the new address |
| ALT-02 | Customer selects another payment method | System applies the contract of the selected method |
| EX-01 | An item no longer has sufficient quantity | Do not confirm order exceeding available stock; cart info is handled per rules |
| EX-02 | Payment is declined | Do not mark order as paid; status and retry capability follow rules |
| EX-03 | Payment times out with indeterminate result | System does not draw a wrong conclusion; queries or reconciles per contract |
| EX-04 | Confirmation request is sent repeatedly | Do not create duplicate order or transaction if idempotency key applies |
| EX-05 | User views an order they are not authorized to access | Deny access and do not disclose order data |
| EX-06 | Shipping service has no new update yet | Display status and update timestamp per rules without inferring a new status |

### 7.4. Matrix from flows to test scenarios

| Scenario ID | Source | Flow / branch | Key data | Expected result |
|---|---|---|---|---|
| TS-ORDER-01 | UC-ORDER-01 | Main flow | Valid cart; successful payment | Create unique order, return order ID and correct status |
| TS-ORDER-02 | UC-ORDER-01 | ALT-01 | New address in a zone with different fee tier | Recalculate fees and total before confirmation |
| TS-ORDER-03 | UC-ORDER-01 | EX-01 | Requested quantity greater than available | Reject or require cart update per rules; do not reserve beyond stock |
| TS-ORDER-04 | UC-ORDER-01 | EX-02 | Provider declines payment | Reflect decline; do not mark order paid |
| TS-ORDER-05 | UC-ORDER-01 | EX-03 | Timeout after sending payment request | Indeterminate status handled via query/reconciliation mechanism |
| TS-ORDER-06 | UC-ORDER-01 | EX-04 | Resend with same request ID | No duplicate side effects per contract |
| TS-ORDER-07 | AC-ORDER-SEC-01 | EX-05 | User A requests B's order | Deny and do not disclose data |
| TS-ORDER-08 | UC-ORDER-01 | EX-06 | No new shipping event received yet | Display last confirmed status and update timestamp |

### 7.5. One detailed test case

**TC-ORDER-05 — Handling timeout when payment outcome is indeterminate**

- **Objective:** Verify the system does not draw a false status conclusion when a payment response is not received on time.
- **Link:** UC-ORDER-01 / EX-03 and the applicable payment contract.
- **Preconditions:** Valid cart; customer session is active; integration environment can simulate the provider receiving the request while the response is lost.
- **Data:** Order with fixture total amount; unique payment request ID; idempotency key per contract.
- **Action:** Send payment request and cause the response not to arrive within the timeout window.
- **Expected result:** System records a pending or indeterminate status per contract; UI does not announce payment success or failure without basis; request ID is retained for lookup.
- **Assertions:** No second payment transaction is created when reprocessing with the same key; order status is not marked `PAID` without confirmation; cart and order data are not duplicated.
- **Evidence:** Correlation ID, request ID, transaction status, business record counts, and user-facing response.
- **Notes:** If the contract specifies a different status or lookup workflow, expected results must be adjusted to match that contract.

This example does not merely check a timeout message. It checks behavioral correctness across payment, order state, retry handling, and traceability.

## 8. Selecting Data for Business Scenarios

Scenarios describe behavior; test data makes scenario conditions reproducible. Data must be sufficient to establish the right state without unintentionally triggering an out-of-target rule.

### 8.1. Specify data by role and state

For each scenario, specify:

- Actor account and role.
- Ownership relationship or access scope.
- Business object and initial state.
- Numeric values, dates/times, configurations, or identifiers.
- Dependency data or simulated responses.
- Related objects that must exist or must not exist.

For example, testing access to another user's order requires two separate accounts and an order belonging to the second account. Using only one account and one order cannot prove the authorization rule.

### 8.2. Keep out-of-target data in a valid state

When testing a branch, fields not under test should be set to valid and stable values. For instance, when testing declined payment, the cart, address, and user permissions must be valid so the system reaches the payment step.

If multiple invalid conditions together are the test target, explicitly state them in the scenario and use a decision table to determine precedence. Do not accidentally introduce multiple errors at once and lose clarity on which branch is being tested.

### 8.3. Use reproducible and safe data

Prefer fixtures, synthetic data, or anonymized data. Record data IDs and setup instructions so others can rerun the test. Do not put real passwords, tokens, live payment details, or unnecessary personal data into test documentation and evidence.

### 8.4. Consider time and concurrency

Scenarios with deadlines or external events require fixed time and time zones. For concurrent operations, record the number of actors, initial state, how request timing is synchronized, and invariants to preserve. Do not rely on uncontrolled wall-clock time if a fake clock or controlled simulation environment can be used.

## 9. Choosing Test Levels Based on Scenario Objectives

A business scenario does not have to run at the UI layer. Choose the test level according to what needs to be proven.

| Level | When appropriate | Example |
|---|---|---|
| Unit | Pure rules or calculations with few dependencies | Calculating shipping fee by zone |
| Component | Behavior of a component with controlled dependencies | Confirming an order when inventory is sufficient |
| API | Contracts, permissions, and outcomes via service interfaces | Users can only view orders they are authorized for |
| Integration | Data and state across multiple components | Reconciling payment results and updating orders |
| UI | Presentation, interaction, and usability | Clearly displaying payment-pending status |
| End-to-end | High-value cross-system journeys | From cart to confirmed order and tracking |

Test rules as close to the logic layer as possible, then use selected integration or end-to-end scenarios to verify that components collaborate properly. If all branches run only through the UI, tests become slow, hard to diagnose, and overly environment-dependent.

### 9.1. When is end-to-end needed?

End-to-end is appropriate when business value depends on multiple components and cannot be inferred from testing each component in isolation. For example, an order is only considered complete when payment is confirmed, the order is persisted, events are emitted, and the customer can view the status.

Select only high-value, stable journeys to run frequently. Detailed logic variants can be tested at unit, component, or API levels, followed by representative paths to verify cross-system flow.

### 9.2. Separate product behavior from automation mechanics

A scenario should state "the customer confirms the order". Automation can execute it via browser, API, or fixture. When UI selectors or layouts change, the execution layer is updated; the business meaning of the scenario remains unchanged.

If the primary requirement is UI usability, create specific UI scenarios with touchpoints and display expectations. Keep them linked to the related business behavior.

## 10. Traceability from Business Sources to Test Results

Traceability shows which test cases prove which requirements, and which requirements still lack evidence. For business scenarios, use the link chain:

`User Journey / User Story / Use Case → Requirement / Acceptance Criteria → Scenario / Flow → Test Case → Assertion → Evidence`

### 10.1. Sample traceability matrix

| Source | ID | Branch or goal | Test case | Evidence |
|---|---|---|---|---|
| Use case | UC-ORDER-01 | Successful order placement flow | TC-ORDER-01 | Order ID, status, order data |
| Use case | UC-ORDER-01 | ALT-01 change address | TC-ORDER-02 | Updated address and recalculated fees |
| Use case | UC-ORDER-01 | EX-02 payment declined | TC-ORDER-04 | Payment response and order status |
| Use case | UC-ORDER-01 | EX-03 timeout | TC-ORDER-05 | Correlation ID and transaction status |
| User story | US-ORDER-STATUS-01 | View status of authorized order | TC-ORDER-07 | Response and permitted data |
| User journey | JRN-ORDER-01 | Track after placing order | TC-ORDER-08 | Status and update timestamp |

Codes are illustrative examples. In real projects, replace them with officially managed source IDs and versions.

### 10.2. Finding gaps with traceability

Review in both directions:

- **Source to test:** does every flow, acceptance criterion, and risky touchpoint have a test or an exclusion decision?
- **Test to source:** does every test case have a source or risk explaining why it exists?

If a test has no source, it may be testing an out-of-scope detail or need to be linked to an identified risk. If a requirement has no test, the team needs to add a test, document a limitation, or clarify why it is not tested.

### 10.3. Tracking changes

When a user story updates acceptance criteria or a use case adds a branch, locate test cases linked to that source ID and scenario. Update data, expected results, and assertions accordingly. Do not update only the test description while forgetting fixtures or automation.

## 11. Prioritizing Scenarios by Risk

Not all branches in a journey carry equal importance. Prioritize based on consequence of failure, likelihood, blast radius, and detectability or recoverability.

Scenarios that typically warrant high priority:

- Access permissions and data boundaries between users.
- Monetary calculations, transactions, refunds, and duplicate-processing prevention.
- Creation, cancellation, or state changes of critical entities.
- Data handoffs across systems or channels.
- Timeouts and indeterminate outcomes from dependencies.
- Recently changed branches or areas with defect history.
- Situations that prevent users from completing core goals.

An infrequent branch may still deserve high priority if its consequence is severe. Conversely, a frequent touchpoint that causes only minor inconvenience can be tested at an appropriate level.

### 11.1. Sample priority matrix

| Scenario | Impact if defective | Likelihood | Reference priority | Reason |
|---|---|---|---|---|
| View another user's order | Severe | Low to medium | Very high | Data leak and permission violation |
| Payment creates duplicate transaction | Severe | Medium | Very high | May cause double charging |
| Incorrect shipping fee calculation | High | Medium | High | Wrong amount charged to customer |
| Tracking status updates slowly | Medium | Medium | Medium | Affects information and experience |
| Secondary icon renders incorrectly | Low | Medium | Low | Does not alter main business goal |

Levels in the table are examples. Teams should score based on context, policy, and actual defect data. Record untested branches and residual risks.

## 12. Limitations and Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Turning every use case step into a separate test case | Fragmented suite, duplicated setup, unclear goal | Group steps by business behavior and outcome |
| Testing only the main flow | Misses alternative branches, rejections, and exceptions | List all flows before designing tests |
| Treating a user story as a complete specification | Expected results rely on guesswork | Use acceptance criteria and confirm unclear points |
| Treating every journey pain point as a software defect | Creates tests with no pass/fail criteria | Convert pain points into observable requirements or record them as experience hypotheses |
| Testing only individual screens | Misses data loss and state mismatches across stages | Add integration tests and selected end-to-end journeys |
| Merging multiple independent goals | Hard to diagnose and report | Split by behavioral goal while keeping related assertions together |
| Ignoring preconditions and postconditions | Tests are non-reproducible or conclusions are incomplete | Record initial state, final outcome, and minimal guarantees |
| Using data that fails to isolate a branch | Unclear why the system behaved as it did | Keep out-of-target conditions valid |
| Not identifying the authoritative source | Tests and product may follow two different interpretations | Record IDs, versions, and resolve conflicts |
| Running only end-to-end | Slow, flaky tests and difficult root-cause analysis | Distribute tests across appropriate levels |
| Not tracing journeys or stories | Hard to know which parts of the experience lack evidence | Use a bidirectional source-to-test matrix |

## 13. Checklist Before Finalizing a Business-Scenario Test Suite

- [ ] Source use case, user story, or journey has clear ID, version, and scope.
- [ ] User goal, actors, and SUT boundaries are defined.
- [ ] Preconditions, triggers, and postconditions are explicitly stated.
- [ ] Main flow, alternative flows, and key exceptions are decomposed.
- [ ] Hidden conditions, states, and rules in descriptions are identified.
- [ ] Pain points in journeys are converted into observable requirements or kept as questions for confirmation.
- [ ] Data is sufficient to reproduce each branch and isolate root causes.
- [ ] Expected results have oracles and include required states and side effects.
- [ ] Cross-stage scenarios verify proper handoff of data, identifiers, and states.
- [ ] Test levels fit the objectives; end-to-end covers only high-value journeys.
- [ ] Test cases and assertions trace back to corresponding sources and branches.
- [ ] High-risk scenarios are prioritized; gaps and residual risks are recorded.
- [ ] Unresolved assumptions, conflicts, and open questions have assigned owners.

Test design from business scenarios is high quality when each test case proves a meaningful behavior, has reproducible data, and has a clear oracle for judgment. Use cases help uncover flows and exceptions, user stories clarify roles and target value, and user journeys reveal handoff points and cross-channel experience. Combining these three perspectives with partitioning, decision tables, state models, and risk-based prioritization enables the test suite to reflect much more faithfully how users actually achieve their goals.
