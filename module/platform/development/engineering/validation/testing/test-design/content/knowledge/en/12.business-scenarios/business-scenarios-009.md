# Avoiding Covering Only the End-to-End Happy Path

## Objectives

A successful end-to-end journey shows that components can collaborate for a user to achieve a goal under favorable conditions. However, a product must also handle cases where the user changes selections, data is invalid, permissions are insufficient, state changes mid-way, dependencies are disrupted, responses arrive late, or part of a transaction completes before an error occurs. If a test suite contains only one end-to-end happy path, the team can miss scenarios that cause severe damage in real-world usage.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, designing tests from business scenarios must cover meaningful behaviors throughout the lifecycle of a user goal. That includes the main flow, alternative choices, rejection branches, interruptions, partial processing, retries, recovery, and post-operation states. Every scenario needs conditions, actions, expected results, and links to source requirements or risks.

This lesson focuses on identifying gaps when testing only the happy path, building a scenario catalog from decision points and failure points, selecting non-main-flow paths by risk, checking integrity when a journey is interrupted, and maintaining explainable coverage without generating hordes of low-value combinations.

## 1. Happy Path Is Only Part of Product Behavior

The happy path is the path where all favorable conditions hold: the user has permission, data is valid, resources are available, dependencies respond on time, and every step finishes as expected. It is an essential baseline scenario because it confirms the business goal can be achieved.

However, a use case or user journey usually has many more branches. Users may cancel, go back, change choices, resend requests, or leave the workflow. The system may reject, wait for processing, lose connectivity, receive duplicate events, or complete only partially. These branches are part of the required behavior, not optional edge cases.

For example, a successful purchasing journey may be:

1. Customer selects products.
2. Adds products to cart.
3. Enters shipping address.
4. Selects shipping method.
5. Completes payment successfully.
6. Order is created and confirmed.
7. Customer views delivery status.

This path leaves key questions unanswered:

- What happens if a product goes out of stock after being added to the cart?
- If the customer changes the address, are fees and delivery availability recalculated?
- What response does a user without access rights receive when trying to view an order?
- If the payment provider processed the transaction while the response was lost, does the system create a second transaction on retry?
- If the order is created while the notification service is temporarily down, is order status rolled back?
- If the customer leaves the page mid-processing, can they check the outcome without creating a duplicate order?
- If shipping status events arrive out of order, does the system revert to an older status?

A test suite that verifies only the happy path cannot answer these questions.

### 1.1. Distinguishing a completed journey from possible behaviors

A completed journey is one event sequence leading to the goal. Business scenarios must also examine points where the sequence can branch or stop.

| Situation group | Example | What to verify |
|---|---|---|
| Success | All conditions met | Goal and success postconditions |
| Alternative choice | Changing address or payment method | New rule is applied properly |
| Business rejection | Insufficient stock or insufficient permissions | Accurate response and protected data |
| Interruption | Network loss, timeout, or app closure | State is retained and outcome can be re-queried |
| Partial failure | Payment succeeded while notification step fails | Business state and side effects handled properly |
| Retry or duplicate send | User clicks confirm multiple times | No business effects created outside rules |
| Recovery | Dependency comes back online | System resumes or reconciles properly |
| Concurrency | Two people contend for the last resource | Invariants and consistency are maintained |

### 1.2. Not every branch is an error

An alternative flow can be a valid completion path, such as a customer choosing cash on delivery instead of card. A rejection flow can be correct behavior, such as the system disallowing cancellation of an order already handed over to a carrier. A timeout may lead to an indeterminate state rather than complete failure.

When designing tests, classify by business outcome and rules, not merely by differing from the happy path. Expected results must state what the system must do in that branch.

## 2. Mapping Potential Branch or Interruption Points

To avoid testing only the happy path, read through the use case or journey and mark points where behavior can change.

### 2.1. Decision points

A decision point occurs when the system evaluates conditions and picks an action. Examples:

- Does the user have permission to perform the operation?
- Is the data valid?
- Is the resource still available?
- Was the transaction confirmed?
- Is the object in a state allowing the operation?
- Has the deadline or usage limit been reached?

For each decision point, determine possible outcomes such as accept, reject, request more info, wait, or escalate. If a condition has multiple values, partition or use a decision table to choose representative data.

### 2.2. Component handoff points

Every time the SUT sends a request to a dependency or transfers data to another system, errors can arise. Record:

- Sent data and sending conditions.
- Success responses and business-rejection responses.
- Technical errors, timeouts, or contract-violating responses.
- SUT state before and after the call.
- Effects that occurred in the dependency even when the SUT received no response.
- How outcomes are determined and recovered.

Handoff points are especially critical for payment, inventory, identity, notifications, and shipping because components may hold independent states and processing timelines.

### 2.3. Points where users can change their minds

Users may go back, edit data, switch choices, cancel, or exit the workflow. Examine:

- Is the change permitted in the current state?
- Is old data replaced or preserved?
- Are related calculations updated?
- Do prior effects need undoing?
- When returning, what state does the system display?

For instance, changing shipping address before order confirmation may require recalculating fees. Changing address after handover may be rejected or require creating a separate change request. Two timings produce two distinct behaviors.

### 2.4. Time- or state-dependent points

An action may be valid at one moment and invalid later. For example, a promo code expires, a login session expires, the seat was just booked, or the order transitioned to a non-cancellable state.

Clearly state decision timing, time zone, initial state, and intervening events. If concurrent contention is possible, define invariants to preserve and aggregated outcomes to observe.

### 2.5. Flow diagram with branches

The diagram below illustrates an ordering journey and several critical branch points:

```mermaid
flowchart TD
    A[Customer confirms cart] --> B{Cart valid and stock available?}
    B -->|No| C[Notify invalid item or quantity]
    C --> D[Customer updates cart]
    D --> A
    B -->|Yes| E[Select address and delivery method]
    E --> F{Address serviceable?}
    F -->|No| G[Notify and allow choosing another address]
    G --> E
    F -->|Yes| H[Send payment request]
    H --> I{Definite outcome?}
    I -->|Succeeded| J[Create or confirm order]
    I -->|Declined| K[Display decline and allow follow-up]
    I -->|Timeout| L[Mark as verifying]
    L --> M[Query or reconcile]
    M --> N{Final outcome}
    N -->|Paid| J
    N -->|Unpaid| K
    J --> O[Emit notification request]
    O --> P{Notification accepted?}
    P -->|Yes| Q[Complete journey]
    P -->|No| R[Record and handle resend per policy]
    R --> Q
```

The diagram is an analysis framework, not a contract for every product. States, compensating actions, and retry policies must be confirmed from actual requirements.

## 3. Building a Scenario Catalog Beyond the Happy Path

A scenario catalog should be built from decision points, alternative flows, exceptions, and interruption points. The goal is ensuring every important behavior has a corresponding verification scenario.

### 3.1. Grouping scenarios by variant type

| Group | Guiding question | Example scenario |
|---|---|---|
| Invalid data | What if data is missing, wrong type, out of bounds, or inconsistent? | Cart has quantity 0 |
| Business rule unmet | Which rule causes the operation to be rejected? | Order does not meet promo minimum threshold |
| Access control | Which role or owner is permitted? | User views another account's order |
| Invalid state | Is the action valid in the current state? | Cancelling an order already handed to shipping |
| Alternative choice | Can the user pick another valid path? | Switching delivery method |
| Dependency failure | What if a supporting component errors or is unresponsive? | Payment service times out |
| Partial failure | One step completed, the next failed—what then? | Order created while notification sending fails |
| Retries and duplicates | What if the same operation is resent? | Resending order creation request after lost response |
| Concurrency | What if multiple actors mutate a resource together? | Two customers buy the last unit of stock |
| Recovery | How does the system resume or reconcile after interruption? | Dependency recovers and state synchronizes |
| Time and quantity boundaries | At what threshold does behavior change? | Confirming right at promo code expiration time |
| Channel and session | Switching devices, session expiration, or multiple tabs? | Cart updated across two devices |

### 3.2. Creating scenarios for each main-flow step

For each step in the main flow, ask "what if this step cannot finish?" and "what if the outcome happened while the caller does not know?".

Example for the step "send payment request":

- Provider declines payment.
- Provider does not respond before timeout.
- Provider recorded payment while the response was lost.
- Response arrives twice.
- Callback arrives before the synchronous response.
- Callback has invalid signature or mismatched transaction ID.
- User resends the same request.
- User opens another session and sends a similar request.

Not every product supports all these cases. Use integration contracts and architecture to identify plausible situations and expected behavior.

### 3.3. Checking before, during, and after an action

A scenario can be analyzed across three moments:

- **Before action:** preconditions, permissions, data, states, and limits.
- **During action:** call order, responses, timeouts, contention, and interruptions.
- **After action:** final state, side effects, preserved data, retryability, and traceability.

Checking only the final screen can miss errors happening between steps. When business impact is high, verify intermediate states or suitable evidence as required.

## 4. Covering Alternative Flows and Rejection Branches

### 4.1. Alternative flows can still achieve the goal

For example, a customer can choose to pay by e-wallet or card. Both can lead to a confirmed order while using different contracts and integration points.

Test scenarios must verify:

- The chosen method is saved accurately.
- The system calls the right dependency or processing path.
- Fees and payment terms are applied accurately.
- Final status follows the chosen method's contract.
- Effects belonging to unselected methods do not appear.

If two options share identical business logic with different protocols, data scenarios can be shared while contract or integration tests cover protocol differences separately.

### 4.2. Rejection branches must verify what did NOT happen

When a request is rejected, expected results are not just an error code or message. Verify states and effects that must not be created.

For example, a customer lacks permission to cancel an order:

- System rejects the operation per contract.
- Order status stays unchanged.
- No cancellation event is emitted.
- No refund is generated.
- No cancellation notice is sent to customer or partners.
- No unauthorized data is disclosed.

These assertions jointly verify the rejection decision and data integrity. If a side effect follows its own policy, link it to the corresponding source rule.

### 4.3. Multiple conditions failing together

Testing each cause individually is insufficient if the system enforces precedence. For example, an order both lacks stock and lacks permission. If the product must reject for permissions before disclosing stock info, a scenario with both invalid conditions is needed to test precedence.

Use decision tables to enumerate combinations and outcomes. Collapse combinations with "don't care" (`-`) only when observable outcomes are truly identical and there is no requirement to test each condition separately.

## 5. Testing Interruptions and Partial Failures

A multi-step journey can fail after some effects have occurred. This scenario group is commonly missed when testing only invalid inputs and successful outputs.

### 5.1. Identifying impact boundaries

For each step that writes data or calls a dependency, determine:

- Which effects completed before the next step began?
- Can those effects be undone?
- If they cannot be undone, is there a compensating process?
- Which intermediate states are permitted to exist?
- How can the user learn the final outcome?

For example, the payment service confirms a transaction while order creation in the internal system fails. The system needs a designed handling path, such as safely retrying order creation or executing a refund/reconciliation. Never invent a compensating mechanism; expected results must match approved rules and architecture.

### 5.2. Distinguishing failure before vs. after a dependency acts

Two timeout situations carry different meanings:

1. Request never reached the dependency; no business effect occurred on the dependency side.
2. Dependency performed the effect while the response was lost; SUT does not yet know the outcome.

If using only a mock that always times out without acting, the team tests only the first situation and misses the risk of an already-completed transaction going unrecorded. Simulate both cases when contracts and systems support it.

### 5.3. Checking recovery points

After an interruption, the system may:

- Continue from the unfinished step.
- Query outcome before retrying.
- Replay events safely.
- Execute compensating operations.
- Transition to a state requiring manual handling.

Test cases must define the final state and completion criteria. Do not conclude recovery succeeded simply because the dependency came back online; verify data and business effects converged per requirements.

### 5.4. Partial failure test example

**TC-ORDER-INT-04 — Payment confirmed while order creation step is interrupted**

- **Objective:** Verify the system handles consistency when the provider confirmed payment while the order-creation service did not complete.
- **Preconditions:** Valid cart; payment request has correlation ID; test environment can simulate payment succeeding and failure during internal order persistence.
- **Action:** Submit order confirmation; let provider return success; interrupt internal order recording step.
- **Expected result:** System records an incomplete state or recovery process per design; does not charge twice; does not show a completed order without a valid record.
- **Assertions:** Only one payment transaction ID exists; payment status and order status are linked; retry or compensation mechanism triggers per contract; after recovery, no duplicate order is created.
- **Evidence:** Transaction ID, correlation ID, payment status, order status, and recovery processing history.

If the product follows a different sequence—such as creating a held order first and charging later—adjust order and expectations to match the actual flow.

## 6. Retries, Duplicate Sends, and Repeated Operations

Users may click buttons multiple times, browsers may resend requests, proxies may retry, or systems may redeliver messages. A journey tested with a single send does not verify safety under repetition.

### 6.1. Distinguishing retries from new operations

- **Retry:** resending the exact same request because no response was received or a transient error occurred.
- **New operation:** user intentionally creates a different business request.
- **Duplicate delivery:** the exact same message delivered multiple times.
- **Concurrent requests:** multiple similar requests processed simultaneously.

Each case can have different outcomes. Idempotency keys may apply to retries of one request while not merging two intentional new operations.

### 6.2. Identifying idempotency keys and scopes

Before writing tests, confirm:

- Who generates the key and which components propagate it?
- Is the key scoped by user, order, operation type, or globally?
- How long is the key valid?
- How are identical keys with differing payloads handled?
- When the first request succeeded but its response was lost, what does a resend return?

If these points are absent from the contract, raise them as questions. Do not invent expiration windows or uniqueness rules for keys.

### 6.3. Duplicate-send scenarios

| Scenario | Situation | Outcome to verify |
|---|---|---|
| Retry before dependency receives request | First attempt failed prior to effect | Next attempt processed per retry policy |
| Retry after dependency completed | First response lost | No duplicate business effect created per contract |
| Same key, identical payload | Exact content resent | Consistent result or already-processed response returned |
| Same key, different payload | Data changed while key kept | Rejected or handled per key contract |
| Different key, same business goal | Two new requests attempt to book one resource | Uniqueness, stock, or contention rules applied |
| Message delivered multiple times | Consumer receives same event repeatedly | Disallowed effects are not repeated |

### 6.4. Assertions for repeated operations

Do not inspect only the resend response. Verify final effect counts—such as order count, transaction count, held quantity, notification count, or processed event count per contract. For asynchronous systems, specify observation criteria after processing finishes.

## 7. Access Permissions, Data, and States Across the Journey

A journey passing for one user does not prove it is safe for all users. Verify permissions and data wherever objects are read, modified, shared, or exported.

### 7.1. Changing roles or access scopes

Scenarios to examine:

- Unauthenticated user.
- Authenticated user without permission.
- User authorized for their own objects.
- User belonging to another organization.
- Permission revoked between two steps of a journey.
- Login session expires mid-operation.

When permissions change mid-journey, determine when the system rechecks permissions. Do not assume permissions are checked only at login if requirements mandate per-operation checks.

### 7.2. Data that must remain unchanged or update

When a step is rejected, identify which data must stay untouched. When a step succeeds, identify which fields update and which stay untouched.

For example, on invalid order cancellation:

- Order status stays unchanged.
- Payment transaction is not altered outside rules.
- No cancellation event is emitted.
- No refund request is created.

On valid address update before confirmation:

- New address is saved.
- Shipping fee is recalculated.
- Total amount updates.
- Product line items remain unchanged unless rules dictate otherwise.

### 7.3. Checking boundaries between users and data

Add scenarios accessing objects using valid identifiers belonging to another user. This tests server-side authorization rather than only whether the UI hides a button. If the product includes sharing or admin roles, use approved permission relationships.

## 8. State, Time, and Concurrency

Business journeys often span multiple points in time. State can change via users, internal systems, or external dependencies. Thus, test actions occurring before, during, and after state transitions.

### 8.1. Testing actions across different states

For example, an order cancellation request may be valid while `PENDING` yet rejected once `SHIPPED`. The same action must be tested across relevant states.

| Prior state | Action | Illustrative outcome |
|---|---|---|
| `PENDING` | Cancel order | Accepted if rules permit |
| `CONFIRMED` | Cancel order | May be accepted or require a dedicated flow, per policy |
| `SHIPPED` | Cancel order | Rejected or routed to return workflow |
| `CANCELLED` | Cancel again | Idempotent result or rejection per contract |

Do not infer behavior from state names alone. Every state transition must follow the confirmed state model.

### 8.2. Testing boundary timestamps

For promo codes, sessions, or processing deadlines, determine:

- Just before expiration.
- Exactly at expiration.
- Just after expiration.
- Whether system receipt timestamp or processing-completion timestamp governs the decision.
- Time zones and clock precision.

Here scenario testing combines with Boundary Value Analysis. Use a controllable clock when supported so results remain reproducible.

### 8.3. Testing concurrent operations

For instance, two customers buy the last unit of stock together. Aggregated outcomes must obey the invariant: if overselling is disallowed, at most one request is confirmed. It does not necessarily matter which customer wins if the contract states no priority order.

Test cases must define initial data, request synchronization method, actor count, and final-state evidence. Also verify that the failed request does not alter the successful request's quantity outside rules.

## 9. Recovering and Resuming the Journey

A reliable system needs clear handling when a journey is interrupted. Depending on business rules, users may resume, restart, look up status, or seek support.

### 9.1. Resuming from saved state

For example, a customer closes the app after creating an order but before viewing confirmation. Upon logging back in, the system must allow finding the created order per permissions and displaying accurate status. A new order must not be created just because the user returned to the confirmation page.

### 9.2. Cancelling or undoing

If a user cancels an in-progress workflow, identify which steps can be cancelled and which effects must be undone. For irreversible operations, a compensating process may be needed instead of erasing traces.

### 9.3. Reconciling states

When two systems hold differing states, identify which source is authoritative and how discrepancies are resolved. Tests must verify final state after reconciliation and ensure no duplicate effects arise.

### 9.4. Recovering after a dependency comes back online

Test backlog queue processing, event replay, failed-message retries, or fallback to manual handling per policy. Verify both message counts and business impacts to catch lost or duplicated data.

## 10. Example Scenario Catalog for an Ordering Journey

Suppose a product lets customers place orders, pay, and track delivery. Specific rules for payment, inventory, cancellation, and notifications come from approved docs. The table below illustrates building a catalog beyond the happy path.

| ID | Category | Situation | Key outcome to verify | Reference priority |
|---|---|---|---|---|
| ORD-01 | Happy path | Valid cart, payment succeeds | Order created once, status and total accurate | High |
| ORD-02 | Alternative | Change address before confirmation | Fees and delivery scope recalculated | High |
| ORD-03 | Rejection | Quantity exceeds stock | Do not confirm beyond stock; data stays accurate | Very high |
| ORD-04 | Rejection | User lacks access to view order | Denied without leaking data | Very high |
| ORD-05 | Dependency | Payment declined | Order not marked paid | Very high |
| ORD-06 | Interruption | Timeout before provider processes | Status and retry per contract | High |
| ORD-07 | Interruption | Provider charged funds while response lost | No second charge or duplicate transaction | Very high |
| ORD-08 | Partial failure | Payment succeeded, order save failed | Proper recovery or compensation; no lost transaction trail | Very high |
| ORD-09 | Retry | Same request resent | No duplicate order or transaction per contract | Very high |
| ORD-10 | Concurrency | Two users buy last stock unit | Inventory invariant preserved | Very high |
| ORD-11 | State | Cancel order after handover to carrier | Handled per state and policy | High |
| ORD-12 | Recovery | App closed after order created | User can look up order, no duplicate created | High |
| ORD-13 | Notification | Notification service temporarily fails | Order keeps accurate business status; notification handled per policy | Medium to high |
| ORD-14 | Sync | Shipping events arrive late or out of order | Status does not regress outside rules | High |
| ORD-15 | Boundary | Confirm order at promo code expiration timestamp | Decision based on specified timestamp | High |

This catalog shows one journey spans many scenario categories. Not every row must run at the end-to-end layer; several can be verified via API, component, or contract tests. Priorities are illustrative and must be calibrated to product risk.

### 10.1. Selecting an end-to-end smoke suite

An end-to-end smoke suite might keep a few representative journeys:

- One standard order confirmed successfully.
- One high-impact rejection case, such as missing permissions or insufficient stock.
- One indeterminate-payment situation with lookup or retry handling.
- One status-lookup journey after returning to the app.

Remaining detailed branches are tested at appropriate layers. A small smoke suite does not imply total coverage consists solely of those scenarios; report coverage at other layers separately.

### 10.2. Detailed test case for retry after timeout

**TC-ORD-07 — Preventing duplicate transactions when payment response is lost**

- **Objective:** Verify the system handles safely when the provider completed payment while the SUT received no response.
- **Source:** Ordering use case, idempotency rule, and applicable payment contract.
- **Preconditions:** Valid cart; request ID and idempotency key generated; simulation environment can confirm the transaction on the provider side while dropping the response to the SUT.
- **Data:** Order with fixed total; same request ID and same key used on resend.
- **Action:** Send payment request; let provider record success; block response; resend the same request via product mechanism.
- **Expected result:** SUT queries or retrieves the already-processed outcome per contract; no second charge transaction occurs; order status updates consistently once outcome is confirmed.
- **Assertions:** Successful payment transaction count for the request equals one; transaction ID links to the right order; final states do not conflict; resend does not create a second order.
- **Evidence:** Correlation ID, sanitized idempotency key, transaction ID, order record count, and final status.
- **Exit condition:** System has resolved the payment outcome and completed or recorded recovery per contract.

This test simulates a hard situation that the happy path cannot cover: the effect occurred at the dependency while the caller remains unaware of the outcome.

## 11. Managing Scenario Count and Avoiding Infinite Combinations

Adding every variant to every step causes scenario counts to explode quickly. The goal is not testing every imaginable sequence, but covering meaningful rules, risks, and behaviors.

### 11.1. Select by objective and decision branches

Every scenario should answer one concrete testing question. If two scenarios share the same conditions, actions, outcomes, and do not test distinct risks, they may overlap. If one scenario tests multiple unrelated branches, split it.

### 11.2. Use partitioning and boundary values

For numeric or string inputs, pick representatives for valid and invalid classes, plus boundary points where behavior changes. Do not create scenarios for every value.

### 11.3. Use decision tables for multiple conditions

When outcomes depend on multiple conditions, build a decision table to see combinations and precedence. Collapse rules with `-` only when observable outcomes are truly identical. Document feasible combinations, infeasible ones, and exclusion reasons.

### 11.4. Use constrained pairwise testing

Pairwise can reduce parameter combinations when interactions are primarily pairwise. However, it does not replace high-risk three-way or multi-condition combinations, mandatory rules, or areas with defect history.

### 11.5. Select by risk

Prioritize scenarios with severe consequences, high likelihood, low detectability, or difficult recovery. Areas commonly warranting attention include permissions, money, sensitive data, transaction states, external integrations, and concurrent operations.

### 11.6. Distribute across test levels

Not every variant needs to run end-to-end. Check rules and data at unit/component/API levels; check contracts and error handling at integration; reserve end-to-end for selected high-value cross-system journeys. This distribution increases branch coverage while keeping end-to-end suites stable.

## 12. Measuring and Explaining Scenario Coverage

A coverage report must state clearly what the denominator is. Saying "90% of tests ran" fails to show whether the remaining 10% is a minor branch or a high-risk payment situation.

Track separately:

| Coverage type | Question |
|---|---|
| Main flow | Have core success goals been tested? |
| Alternative flows | Have valid choices affecting outcomes been tested? |
| Exceptions and rejections | Do key unmet conditions have scenarios? |
| Decision points | Are decision-table branches represented? |
| States | Have critical state transitions and invalid actions been tested? |
| Interruptions and recovery | Have failure points, retries, and partial processing been tested? |
| Risks | Do high risks have appropriate tests and evidence? |
| Cross-channel journeys | Are data and state preserved across touchpoints? |

### 12.1. Path coverage is not rule coverage

A use case with loops or many branches can produce vast numbers of paths. Testing every path is usually infeasible. Select representative branches and combinations by rules, states, and risks. State selection criteria rather than claiming "100% path coverage" if unprovable.

### 12.2. Tracking untested branches

For each branch without a test, record:

- Source ID and situation description.
- Reason not tested, such as environment, data, or dependency constraints.
- Risk level and potential consequences.
- Alternative evidence if available.
- Who accepts the residual risk and when it will be revisited.

Do not count a branch as covered solely because a test case was written. Distinguish designed, executed, passed, and reliably evidenced scenarios.

## 13. Traceability from Journeys to Scenarios and Evidence

Each scenario should link to a specific part of a business source or risk. A useful traceability chain is:

`Use Case / User Story / Journey → Rule / Acceptance Criteria → Decision Point / Flow → Scenario → Test Case → Assertion → Evidence`

### 13.1. Sample traceability matrix

| Source | Branch or risk | Scenario | Evidence |
|---|---|---|---|
| UC-ORDER-01 | Success flow | ORD-01 | Order ID, status, and total amount |
| UC-ORDER-01 | EX-03: payment timeout | ORD-07 | Transaction ID, correlation ID, and status |
| BR-ORDER-SEC-01 | Order access permissions | ORD-04 | Rejection response and verification of no data leak |
| INV-STOCK-01 | No overselling under concurrency | ORD-10 | Stock count, reserved count, and per-request outcomes |
| BR-ORDER-STATE-02 | No cancellation after handover | ORD-11 | Before/after state and related events |
| JRN-ORDER-01 | Resume after leaving app | ORD-12 | Order ID and status upon re-login |

Codes are illustrative examples. Real projects must use official source IDs and versions.

### 13.2. Bidirectional traceability

- **From source to test:** does every flow, condition, touchpoint, and risk have a corresponding scenario or justified exclusion decision?
- **From test to source:** can every scenario be explained by a requirement, rule, or risk?

If multiple scenarios trace to the same rule, confirm they test distinct branches or risks. If a branch lacks a test, document the gap. If a test has no source, determine whether it is a technical check needing a risk link or should be removed for lacking a goal.

### 13.3. Updating when journeys change

When the product adds a payment method, changes shipping states, or alters cancellation policy, review scenarios depending on that decision point. Update data, expected results, assertions, and automation accordingly. Do not update only the happy path, as rejection or recovery branches may be affected even more.

## 14. Common Mistakes When Testing Only the Happy Path

| Mistake | Consequence | Fix |
|---|---|---|
| Having only one passing end-to-end test | No evidence for rejection and exception branches | Build a scenario catalog from decision points and failure points |
| Testing only invalid data upfront | Misses errors after partial effects occurred | Simulate interruptions at handoff points |
| Treating timeout as operation never happened | Can miss completed transactions whose responses were lost | Test timeouts both before and after dependency effects |
| Not testing retries or duplicate sends | Creates duplicate transactions, orders, or events | Test idempotency, duplicate delivery, and concurrent requests |
| Checking only rejection responses | Misses mutated data or unintended side effects | Add assertions on unchanged states and prohibited effects |
| Ignoring mid-journey state changes | Allows operations that are no longer valid | Test actions across critical before/after states |
| Using one outcome for all errors | Wrong messaging and recovery by cause | Distinguish business errors, technical errors, and indeterminate outcomes |
| Running all variants end-to-end | Slow, flaky, hard-to-diagnose suites | Distribute scenarios across appropriate test levels |
| Counting written tests instead of executed tests | Reporting higher coverage than actual evidence | Track design, execution, pass/fail, and evidence separately |
| Not recording excluded branches | Readers cannot tell which risks went untested | Document exclusion reasons and residual risks |

## 15. Checklist Before Finalizing a Scenario Suite

- [ ] Main flow has at least one scenario verifying the goal and success postconditions.
- [ ] Alternative flows that alter decisions or outcomes have been examined.
- [ ] Rejection conditions, permissions, and invalid states are covered per risk.
- [ ] Every dependency handoff has failure branches or a clear exclusion reason.
- [ ] Timeouts distinguish between no effect yet and effect completed with lost response.
- [ ] Partial failures have expected results for states, compensation, or recovery.
- [ ] Retries, duplicate requests, and repeated messages are tested per contract.
- [ ] Concurrent operations preserve business invariants.
- [ ] Boundary states and boundary timestamps are tested when they change behavior.
- [ ] Data that must stay intact and effects that must not occur are specified.
- [ ] Recovery scenarios verify final states and ability to resume the journey.
- [ ] Scenarios are distributed across appropriate test levels without relying solely on end-to-end.
- [ ] Each scenario traces back to a source requirement, rule, or risk.
- [ ] Untested branches and residual risks are reported honestly.

A good business test suite proves both how the system achieves its goal and how the system responds when conditions change, a step fails, or a journey is interrupted. Starting from the happy path and then deliberately expanding across decision points, handoff points, states, and risks enables the team to catch critical gaps without testing every imaginable combinatorial sequence.
