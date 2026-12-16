# Postconditions and Side Effect Verification

**Chapter:** Test Cases and Suites  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain postconditions and distinguish them from preconditions, immediate results, final state, and side effects.
2. Identify state changes that must occur and effects that must not occur after an action.
3. Design assertions for data, states, events, notifications, transactions, and related resources.
4. Verify synchronous and asynchronous side effects, including occurrence count, content, ordering, timing, and idempotency.
5. Select appropriate observation points across UI, API, database, events, logs, or external systems to gather evidence.
6. Distinguish business postconditions from test environment cleanup operations.
7. Write test cases and organize test suites to detect both missing effects and unintended effects.

## 1. Why Must We Check What Happens After an Action?

Imagine a user clicking the "Place Order" button. The interface displays a success message and returns an order ID. If a test checks only that message, it might PASS while:

- The order record was never saved.
- Inventory was not reserved or was deducted twice.
- The Payment Gateway collected funds yet the order remains pending.
- Confirmation email was sent twice.
- An `OrderCreated` event was emitted with the wrong total amount.

One action can produce multiple changes across different components. Therefore, a test case must describe what must hold after the action completes and what must not happen.

A **postcondition** is a condition that must hold true after an operation, use case, or scenario completes, assuming preconditions and execution conditions were met. Postconditions can describe return results, data state, business state transitions, emitted events, sent notifications, or effects that must be prevented.

A **side effect** is an impact of an operation beyond its direct return value, typically including changes to persisted state, sending notifications, emitting events, calling external services, writing audit logs, or consuming resources. Side effects can be required, unwanted, or effects requiring control.

For example, cancelling an order has the immediate result of a "cancellation request received" response. Business postconditions may be that the order transitions to CANCELLED if eligible, the reservation is released, and a refund request is created exactly once. An unwanted side effect might be sending an "order shipped" email or refunding twice.

Verifying postconditions validates the full meaningful impact of an action, rather than looking solely at the immediate response.

## 2. Preconditions, Actions, Outcomes, and Postconditions

A test case can be expressed using the model:

1. **Precondition:** state required before execution.
2. **Action:** operation or triggering event.
3. **Immediate result:** response returned immediately by the operation.
4. **Postcondition:** state and effects that must hold after processing completes.
5. **Evidence:** how to observe and confirm those conditions.

| Component | Question | Order Cancellation Example |
|---|---|---|
| Precondition | Before running, what state is the system in? | Order is CONFIRMED, unshipped, has inventory reservation |
| Action | What does the user or system do? | Buyer submits valid cancellation request |
| Immediate result | What response does the request receive? | API returns cancellation request accepted |
| Postcondition | After processing, what must hold true? | Order CANCELLED, reservation released, refund request created per policy |
| Forbidden effect | What must not happen? | Do not emit OrderShipped, do not refund twice, do not delete order history |
| Evidence | Where to inspect? | API, order status, reservation, refund record, events, and audit log |

### 2.1. A Success Response Does Not Always Mean Business Completion

With asynchronous processing, an API may return `202 Accepted` to indicate the request was received. This is not proof that all downstream effects have finished.

For example, an order cancellation API returns 202, and then a worker handles the reservation and refund. The test must determine:

- Which postconditions must hold immediately after the response?
- Which postconditions hold only after background tasks finish?
- What are the valid intermediate states?
- What are the wait timeout and final-outcome criteria?

Do not check final state immediately if the contract permits asynchronous processing. Equally, do not mark PASS simply because the request was accepted when the real requirement is that the order must be cancelled and refunded properly.

### 2.2. Postconditions Can Be a Set of Conditions

One operation may require multiple simultaneous postconditions:

- Order transitions to the right state.
- Amounts do not change outside rules.
- An audit record is created.
- An event is emitted.
- No duplicate transactions exist.
- Other users' access permissions are not expanded.

Test cases must select key postconditions based on requirements and risk. Do not pick only one easy-to-write assertion and treat it as proof for the entire behavior.

## 3. Categorizing Postconditions and Side Effects

Categorization helps identify observation points and verification methods.

| Category | Content | Example |
|---|---|---|
| Immediate result | Return value or response | API returns order ID and ACCEPTED status |
| Business state | Object state after operation | Order transitions from CONFIRMED to CANCELLED |
| Data state | Records, fields, relations, or constraints changed | Reservation transitions from HELD to RELEASED |
| Financial impact | Charging, refunding, ledger entries | Creates exactly one refund for remaining refundable amount |
| Events/messages | Events emitted or messages sent | OrderCancelled emitted with exact order ID |
| Notifications | Email, SMS, push, or in-app alerts | Buyer receives cancellation email per approved template |
| Audit and history | Recording who did what, when, and from which state | Audit record stores actor, timestamp, and reason |
| Resources | Locks, reservations, sessions, files, or quotas allocated/released | Held inventory is released |
| Security and permissions | Rights or access capabilities after action | User permissions revoked upon deactivation |
| Forbidden effects | Side effects that must be absent | Do not send shipping email when order is cancelled |

A side effect is not inherently good or bad. Sending a confirmation email can be a required effect in a registration journey; sending the same email three times is a defect if the contract requires once. Assessment must rest on grounded rules, not tester guesswork.

## 4. Identifying Postconditions from Requirements

Do not invent postconditions solely from button labels or UI messages. Find authoritative sources and decompose the behavior.

### 4.1. Grounding Sources

- Business requirements and acceptance criteria.
- Use cases, user stories, and state rules.
- API contracts and event schemas.
- Data models, constraints, and transaction boundaries.
- Payment, refund, notification, and retention policies.
- Authorization, audit, and security rules.
- SLAs/SLOs for async processing or notifications.

### 4.2. Questions to Ask for Every Action

When analyzing an action, ask:

1. Which objects are modified?
2. Which states must transition and which states must remain unchanged?
3. Which data is created, updated, or deleted?
4. Must any events or notifications be emitted?
5. Are any external services called?
6. Which effects may occur at most once?
7. If an intermediate step fails, how are prior data and effects handled?
8. Is an audit trail or trace required to be saved?
9. Are there effects that must never happen?
10. When is the action considered complete?

### 4.3. Writing Verifiable Postconditions

A statement like "order processed correctly" is not specific enough. You can write:

- Order has status CANCELLED after the cancellation request finishes.
- Reservations for order line items are released in exact quantities.
- If already captured, a refund request with the policy-defined amount is created.
- No second successful refund exists for the same cancellation request.
- Event `OrderShipped` is not emitted.
- Audit record stores actor and cancellation timestamp.

Each statement should specify the object, condition, value or limit, and deadline to meet. If postconditions depend on background jobs, state the deadline or completion condition.

## 5. Comparing Before and After States

A practical way to verify postconditions is capturing the pre-action state, performing the action, and comparing the final state.

### 5.1. State Delta

**State delta** is the change between before and after states. For an order, you can compare:

| Attribute | Before | Expected After |
|---|---|---|
| Order status | CONFIRMED | CANCELLED |
| Payment status | CAPTURED | REFUND_PENDING or policy-defined status |
| Reserved quantity | 2 | 0 or exactly 2 released |
| Refund records | 0 | 1 refund request |
| Cancellation audit | None | 1 record with actor and timestamp |
| Shipment event | None | Still none |

Do not check only fields expected to change. Certain fields must stay intact, such as order ID, transaction history, order owner, and reconciliation info. Checking invariant fields helps catch unintended side effects.

### 5.2. Checking Invariants

An invariant must hold before and after the operation or across all valid states.

For example:

- Total refunded amount does not exceed total captured amount.
- An order cannot be simultaneously CANCELLED and SHIPPED.
- Inventory quantity is non-negative.
- One idempotency key does not create multiple successful charge transactions.
- Users cannot modify data belonging to another account.

A test can verify specific state deltas and related invariants. If you only check the `status` field while ignoring financial invariants, the test might PASS while the system creates wrong refunds.

### 5.3. Snapshots Must Be Scoped

There is no need to snapshot the entire database before and after every test. Pick the records, fields, relationships, and events relevant to the action. Overly broad snapshots create brittle assertions and couple tests to details outside the contract.

## 6. Verifying Expected Side Effects

Side effects often live outside the direct response. Verify whether they occur accurately.

### 6.1. Verifying Record Creation or Data Updates

For example, after creating an order:

- Exactly one order was created for the operation.
- Owner and line items are correct.
- Subtotal, discount, and fees are accurate.
- Initial state is appropriate.
- Relationship between order and transaction is linked properly.

Avoid checking only that record count increased without verifying contents. A malformed record can still make a count assertion PASS.

### 6.2. Verifying Events and Messages

For events, check:

- Correct event type.
- Correct entity ID and correlation ID.
- Payload conforms to schema.
- Compatible schema version.
- Event emitted at the right time per contract.
- Appropriate emission count.
- No events emitted belonging to other states.

For example, when an order transitions to PAID, the `OrderPaid` event must contain the exact order ID and payment reference. If the gateway returns PENDING, `OrderPaid` must not be emitted.

### 6.3. Verifying Notifications

For email, SMS, or push, do not merely check that a send request occurred. Verify:

- Correct recipient.
- Notification type matches the state.
- Content and allowed personal data are accurate.
- No duplicates beyond policy.
- Not sent when business conditions are unmet.
- Delivery timing falls within the agreed threshold.

In tests, use a sandbox mailbox or dedicated notification sink. Never send test notifications to real customers.

### 6.4. Verifying Resource Impacts

An action may allocate or release:

- Inventory reservations.
- Locks or leases.
- Sessions and tokens.
- Files, exports, or object storage items.
- Usage limits or quotas.
- Queued jobs.

Verify both allocation and release. For example, when cancelling a booking, the reservation must be released per policy; otherwise, resources may remain locked indefinitely.

## 7. Verifying Unwanted Side Effects

A vital part of postconditions is confirming what **must not occur**.

### 7.1. Negative Assertions

Negative assertions check the absence of an effect, for example:

- Do not create an order if validation fails.
- Do not deduct inventory if payment is declined and rules require not holding stock.
- Do not send shipping email when the order was only just created.
- Do not emit `OrderPaid` while the transaction is PENDING.
- Do not create a second refund when a callback arrives repeatedly.
- Do not allow unauthorized users to read data.

Negative assertions are often harder than checking an existing value. Not seeing a record immediately after an action does not prove it will not appear a few seconds later due to async jobs.

### 7.2. Defining the Observation Window

To conclude a side effect did not occur, you must know:

- How late can the system emit the effect?
- Are events or jobs processed asynchronously?
- Does the observation source have lag or eventual consistency?
- What deadline is permitted by contract/SLO?
- Must queue, database, and provider sandbox all be checked?

For example, if an email can be sent within 60 seconds, a test should not check "no email" 100 milliseconds later and PASS. Wait through the defined window or inspect queue state via an observable mechanism.

### 7.3. Absolute Absence Cannot Be Proven by One Observation

A test only proves that the side effect was not observed within the checked sources and time window. Reports must state this limitation. For high-risk effects, add controls such as idempotency constraints, unique keys, audits, reconciliation, or monitoring.

## 8. Consistency When Multiple Side Effects Co-Occur

One action can update multiple systems. Not every step completes within a single transaction.

### 8.1. Atomicity and Business Consistency

For example, order creation may involve:

1. Creating an order record.
2. Reserving inventory.
3. Creating a payment intent.
4. Emitting `OrderCreated`.

If step 3 fails after steps 1 and 2 succeed, the system must have recovery rules: rollback, release reservation, keep order in pending state, or allow retry. Expected results must derive from agreed design and requirements.

Tests should check post-partial-failure states, not just the happy path. Key questions:

- Are there orphan records?
- Are reservations held past expiration?
- Do retries create duplicate records/transactions?
- Do emitted events reflect true state?
- Is there a compensation mechanism?

### 8.2. Eventual Consistency

Some systems update components over time. Immediately after writing an order, the read model or user history may not yet be updated. Tests must distinguish:

- Permitted intermediate states.
- Mandatory final states.
- Deadline to reach final state.
- Error state if deadline is exceeded.

Do not use immediate assertions for data designed to update asynchronously, yet do not wait indefinitely or accept a wrong final state.

### 8.3. Outbox, Retry, and Idempotency

A system may store events in an outbox within the same transaction as data changes, then a publisher dispatches events later. Tests can verify:

- Business changes and outbox records succeed or fail together by design.
- Publisher emits events with accurate payloads.
- Retries do not lose events.
- Consumers process duplicate events without duplicating side effects.
- Final state remains consistent.

Idempotency is especially critical for payments, order creation, notifications, and webhooks. When a request or event arrives repeatedly, the system must yield an outcome equivalent to single execution per contract.

## 9. Verifying Side Effects by Test Level

Not every level checks side effects the same way.

| Level | Appropriate Verification Approach | Example |
|---|---|---|
| Unit | Verify return values, collaborators called rightly, and not called when conditions fail | Validation function does not request email sending on invalid data |
| Component | Fakes/spies to verify module interactions and state | Order component emits right event when transitioning to PAID |
| Integration | Verify real persistence, transactions, queues, or adapters | An order creates proper outbox event and reservation |
| System/E2E | Verify business outcomes and observable effects across systems | Buyer receives right order state, no duplicate charges |
| Acceptance | Verify postconditions against user needs and acceptance criteria | Course unenrollment frees seat per policy |

### 9.1. Test Doubles Are Not Proof of Real Side Effects

A spy can prove an email-sending function was called with expected recipient and content in a unit test. It does not prove the real provider accepted or sent the email. Contract/integration tests against a sandbox are needed if risk requires verifying adapters and protocols.

### 9.2. Avoid Inspecting Internal Details Too Deeply

Do not force an E2E test to know table names or private methods if those are not the contracts under test. Checking via APIs, UI, events, or meaningful business state is more resilient. Internal data queries may be necessary to verify invariants, but should be restricted to test-designed observation points.

## 10. Designing Test Cases with Postconditions

### 10.1. Test Case Template

| Field | Content to Record |
|---|---|
| ID / name | Unique code and behavior under test |
| Objective | Risk or rule to verify |
| Basis | Requirement, AC, contract, and version |
| Preconditions | Initial state, permissions, data, and dependencies |
| Action | Execution steps or request/event |
| Immediate result | Direct response or feedback |
| Positive postconditions | States/effects that must appear |
| Negative postconditions | States/effects that must not appear |
| Completion window | Time point or deadline to reach |
| Observation points | UI, API, DB, events, audit, provider sandbox |
| Evidence | IDs, logs, traces, responses, and states |
| Cleanup | How to clean test data after saving evidence |

### 10.2. Example Test Case: Cancelling a Paid Order

Suppose confirmed policy states:

- Unshipped CONFIRMED orders can be cancelled.
- If captured, the system creates one full refund request.
- Order transitions to CANCELLED when cancellation is accepted.
- Inventory is released per policy.
- Cancellation email is sent once via sandbox.

| Attribute | Content |
|---|---|
| ID | ORD-CANCEL-006 |
| Objective | Verify postconditions and side effects when cancelling a paid order |
| Preconditions | Order CONFIRMED, payment CAPTURED, reservation HELD, unshipped |
| Action | Order owner submits cancellation request |
| Immediate result | API returns request-accepted status |
| Positive postconditions | Order CANCELLED; one refund request for exact amount; reservation RELEASED; audit records actor and timestamp; sandbox email sent |
| Negative postconditions | Do not emit OrderShipped; no second refund; do not delete order history |
| Completion window | Within defined cancellation and notification SLA |
| Evidence | Order ID, refund ID, reservation ID, event ID, sandbox email ID, trace ID |
| Cleanup | Close test data and sandbox transactions per procedure |

### 10.3. Assertions Should Be Split by Meaning

Instead of writing one generic assertion "cancel succeeded", verify:

1. Order state reached CANCELLED.
2. Exactly one refund request exists with exact amount.
3. Reservation released in exact quantity.
4. Audit record has actor and timestamp.
5. Notification sent to right recipient exactly once.
6. No shipment event or unauthorized side effects.

If an assertion fails, the report pinpoints which postcondition failed. This eases triage and bug fixing.

## 11. Another Example: Updating User Profile

Not all side effects involve money or transactions. For changing an email address:

**Preconditions**

- User is logged in.
- New email does not belong to another account.
- User can complete verification per policy.

**Action**

- User requests changing email to the new address.

**Positive postconditions**

- New email stays in `PENDING_VERIFICATION` until verified successfully.
- Old email remains usable for login while pending if policy specifies.
- One verification message is generated for the new address.
- Audit records the email change request without storing plaintext secret tokens.

**Negative postconditions**

- Do not replace primary email before verification if policy requires prior verification.
- Do not send verification notice to a different address.
- Do not alter password, role, or session outside rules.
- Do not expose verification tokens in logs.

**After verification**

- Primary email switches to the new address.
- Old token is no longer usable.
- Session or security details update per policy.
- Audit records the verification result.

This example shows postconditions can evolve across stages. Tests must explicitly specify post-request state and post-verification state, rather than collapsing them into one step.

## 12. Distinguishing Postconditions from Cleanup

Cleanup is the operation of restoring or removing test data after a test finishes. It serves the test environment, not the business postconditions of the action under test.

| Aspect | Business Postcondition | Test Cleanup |
|---|---|---|
| Goal | Verify product performed right behavior | Return environment to reusable state |
| Timing | After action per contract | After evidence has been collected |
| Example | Order created, payment right, stock reserved properly | Cancel test order or reset data after checks |
| Deciding source | Requirements, policies, contracts | Test data/environment procedures |
| Can replace expected? | No | No |

Never clean up before verifying postconditions. For instance, if a test deletes an order immediately after the API returns success and then only asserts the order is gone, it destroyed the very evidence needed.

### 12.1. Cleanup Must Be Safe and Run Even on Test Failure

- Retain IDs and evidence before cleaning up.
- Use dedicated data per test run.
- Use fixture teardown or `finally` to clean up when assertions fail.
- Never delete shared data belonging to other tests.
- For financial transactions or notifications, clean up only through sandboxes/permitted mechanisms.
- If cleanup fails, report it separately so it does not mask the original test result.

### 12.2. Some Data Cannot Be Rolled Back Simply

Sent emails, received webhooks, or audit records may not be deletable. In that case, use sinks/sandboxes, tag test data, or design tests so side effects are isolated. Do not assume every effect can be rolled back.

## 13. Organizing Test Suites by Postconditions

A good test suite groups tests by behavior or risk for readability, execution, and maintenance.

### 13.1. Grouping by Business Behavior

Example `Order Cancellation` suite:

- Cancel unpaid order.
- Cancel paid order.
- Disallow cancelling shipped order.
- Cancel order with expired reservation.
- Retry cancellation request.
- Duplicate refund callback arrival.
- Cancellation notification sent exactly once.

Each test checks one meaningful branch or combination. Avoid creating one giant test packed with every state and multiple hard-to-read conditional branches.

### 13.2. Grouping by Side Effect

Additional check groups can be organized:

- Persistence: data created/updated/deleted.
- Events: event type, payload, count, and ordering.
- Notifications: recipient, content, count, timing.
- Financial: charges/refunds and reconciliation.
- Resources: reservations, locks, quotas, and sessions.
- Audit/security: actor, permissions, and trails.

Grouping by side effect helps uncover gaps, yet links to user journeys and requirements must remain intact to avoid disconnected tests with unclear objectives.

### 13.3. Tiering Suite Execution

| Group | Example | Cadence |
|---|---|---|
| Fast unit/component | Logic postconditions and interactions with fakes/spies | Every small change |
| Integration | Persistence, transactions, outbox, queues | CI on related changes |
| E2E/acceptance | Cross-system journeys and business outcomes | Pull request smoke, staging, or pre-release |
| Reliability/async | Retry, duplicates, timeouts, eventual consistency | Per risk and test schedule |

Not every test needs to run on every commit. However, critical tests must have clear execution cadences and release criteria.

## 14. Common Mistakes When Verifying Postconditions

| Poor Practice | Consequence | Improvement |
|---|---|---|
| Checking only 200 response | Misses wrong data or side effects | Check states and effects per contract |
| Checking only a single status field | May miss refunds, stock, events, or audits | List positive and negative postconditions |
| Checking side effects immediately | False failures with async processing | Wait by condition and deadline |
| Not checking forbidden effects | Wrong emails, charges, or events may slip through | Add negative assertions with observation window |
| Using mocks to conclude real provider ran | Evidence only reflects mock | Add contract/sandbox/integration tests |
| Cleaning up before gathering evidence | Loses state needing inspection | Verify and save artifacts before cleanup |
| Not checking side effect count | May send/deduct/refund repeatedly | Check counts, idempotency keys, and linked entities |
| Relying on a single DB table | May miss events or external impacts | Pick observation points by invariants and architecture |
| Assertions coupled too deeply to internals | Tests break easily on refactors | Prefer contracts and business states |
| Not recording completion time | Cannot evaluate SLA or latency | Record timestamps and deadlines |

## 15. Design and Execution Checklist

### Before Writing the Test

- [ ] Preconditions and actions identified.
- [ ] Expected results and postconditions clearly grounded.
- [ ] States that must change and states that must stay unchanged listed.
- [ ] Expected side effects and forbidden side effects identified.
- [ ] Observation points and test oracle defined.
- [ ] Sync/async handling and deadlines clarified.

### During Execution

- [ ] Record pre-action state.
- [ ] Perform action with proper data and permissions.
- [ ] Verify immediate result.
- [ ] Verify state delta and invariants.
- [ ] Verify count, content, and ordering of side effects.
- [ ] Verify negative assertions within an appropriate observation window.
- [ ] Save evidence before cleanup.

### After Execution

- [ ] Classify PASS/FAIL/BLOCKED/INCONCLUSIVE.
- [ ] Clearly state which postconditions passed/failed.
- [ ] Log defects if deviations exist.
- [ ] Clean up safely without affecting other tests.
- [ ] Record observation limitations and remaining risks.

## 16. Applied Exercises

### Exercise 1 — Postconditions for a Money Transfer Operation

**Scenario:** A user transfers 500,000 VND from account A to account B. List preconditions, positive postconditions, and negative postconditions.

**Suggested answer:**

Preconditions: account A active, user authorized, sufficient balance, account B valid, within limits.

Positive postconditions:

- One transfer transaction with unique ID is recorded.
- Balance A decreases by 500,000 VND and balance B increases by 500,000 VND per fee rules.
- Both ledger entries share the same transaction reference and remain consistent.
- Audit records actor, timestamp, and involved accounts.
- Notifications are generated per policy.

Negative postconditions:

- Do not debit twice on request retry.
- Do not create a successful transaction if balance is insufficient.
- Do not modify unrelated account C.
- Never leave A debited without corresponding handling for B.

### Exercise 2 — Checking Asynchronous Effects

**Scenario:** An account creation API returns 202. Verification email is sent by a background worker within 30 seconds. Identify the immediate result, postconditions, and verification approach.

**Suggested answer:**

- Immediate result: request accepted, returns registration ID or PENDING status.
- Postconditions: account is in pending verification state; one verification message is created/sent to the right email; token has expiration and is unused.
- Negative assertion: do not mark account VERIFIED before verification; do not send email to another address; do not expose token in logs.
- Verification approach: await sandbox email within deadline, verify recipient/template/token metadata; check account state before and after using token.

### Exercise 3 — Spotting Tests That Only Check Immediate Results

**Scenario:** An order cancellation test only verifies that the API returns 200. List at least six postconditions or side effects to consider.

**Suggested answer:**

- Order transitions to CANCELLED.
- Reservation is released.
- Refund request is created if order was captured.
- No duplicate refunds.
- `OrderCancelled` event emitted with proper payload.
- `OrderShipped` not emitted.
- Cancellation email sent to right recipient per policy.
- Audit record stores actor and timestamp.
- Order history remains accessible per permissions.

### Exercise 4 — Cleanup or Postcondition?

**Scenario:** A test creates an order successfully, immediately deletes the order, and then verifies no order record remains. The test reports PASS.

**Suggested answer:**

The test verified cleanup instead of order creation postconditions. Verify the order was created accurately, related data and side effects passed, save evidence, and only then clean up. Cleanup outcomes should be reported separately.

## 17. Self-Check Questions

**Question 1.** What is a postcondition?  
**Answer:** A condition that must hold true after an action or scenario, based on preconditions and defined rules.

**Question 2.** Why does an HTTP 202 response not prove a background job has completed?  
**Answer:** 202 typically only confirms the request was received; processing and side effects may happen afterward.

**Question 3.** Are side effects always defects?  
**Answer:** No. Side effects can be required outcomes; defects lie in wrong, missing, extra, mistimed, or miscounted effects.

**Question 4.** What requires attention with negative assertions?  
**Answer:** Define the observation source, time window, and async lag; not seeing an effect immediately does not prove it will not appear.

**Question 5.** How does cleanup differ from postconditions?  
**Answer:** Postconditions verify product behavior; cleanup restores or clears the environment after evidence is collected.

**Question 6.** Why must idempotency be tested on retries?  
**Answer:** To ensure repeated requests/events do not create duplicate side effects such as charges, refunds, orders, or notifications.

**Question 7.** Can a spy in a unit test prove the real email provider sent an email?  
**Answer:** No. A spy only proves the call within the test double's scope; adapters/providers must be tested via contracts or sandboxes if needed.

## Key Takeaways

A complete test case does not stop at the immediate response. It defines **preconditions, actions, positive postconditions, negative postconditions, and observable evidence**. Verify before/after states, invariants, data, events, notifications, audits, resources, and external impacts according to risk.

For async processing, distinguish accepted state from completed state and wait with grounded deadlines. Checking the absence of side effects requires clear observation windows and boundaries. Collect evidence before cleanup; never let data cleanup replace behavior verification. When designing test suites, group cases by behavior and impact for easier execution, diagnosis, and maintenance.
