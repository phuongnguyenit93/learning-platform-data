# Testing Normal, Exception, and Recovery Flows

**Chapter:** Test Design Mindset  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Distinguish normal flows, alternate flows, exception flows, and technical failure scenarios.
2. Define expected results for both successful paths and conditional branches.
3. Analyze state, preconditions, actions, postconditions, and invariants of a user journey.
4. Design test cases for invalid data, insufficient permissions, scarce resources, timeouts, retries, and interruptions.
5. Verify recoverability: whether the system preserves consistency, permits safe continuation, and avoids duplicate effects.
6. Choose checkpoints and appropriate evidence to verify outcomes at key steps.
7. Build a risk-balanced test suite, avoiding happy-path-only testing or giant hard-to-diagnose tests.

## 1. Why Is Testing Only the Happy Path Not Enough?

Consider an online ordering journey. A buyer selects an in-stock item, enters a valid address, applies an active promo code, and pays successfully. If a test runs that exact sequence, it proves the system handles one common scenario.

Yet users can enter a wrong postal code, an item can just go out of stock, a card can be declined, the network can drop after the payment gateway processes the transaction, or the buyer can click pay twice. A reliable system must respond properly in those cases too.

Test design should examine at least four flow categories:

- **Normal flow:** the typical journey with valid conditions and primary expected outcomes.
- **Alternate flow:** another valid way to complete the goal, or another required business branch.
- **Exception flow:** situations where conditions fail or issues require rule-based handling.
- **Recovery flow:** how to resume, retry, roll back, or restore safe state after interruption.

These categories can intersect. For example, paying with an e-wallet instead of a card is a valid alternate flow; a declined payment is an exception flow; a dropped connection after processing followed by status lookup is a recovery flow.

**The goal of testing is not only proving actions succeed.** It must verify the system handles varied conditions properly, protects data and state, communicates accurately, and recovers safely when work is interrupted.

## 2. Distinguishing the Four Flow Categories

| Flow category | Characteristics | Ordering example | Test question |
|---|---|---|---|
| Normal | Common conditions, valid data, no incidents | Buy in-stock item and payment approved | Does the main journey complete accurately? |
| Alternate | Valid branch differing from the main path | Use promo code or choose in-store pickup | Does this branch produce the right outcome and state? |
| Exception | Invalid conditions or issues preventing the action | Expired code, missing permission, gateway declined | Does the system reject or handle it per rules? |
| Recovery | Resuming or stabilizing after interruption | Retry after timeout, restore reservation | Can it continue safely without losing or duplicating effects? |

### 2.1. Alternate Flows Are Not Necessarily Errors

Users may pay by card, e-wallet, or bank transfer. If all are product-supported, each choice is a valid branch with its own conditions and postconditions. Tests must not mark FAIL simply because a user diverges from the primary path.

### 2.2. Exception Flows Are Not Necessarily Software Bugs

A declined card can be a normal business outcome. The system behaves correctly when it shows the declined state, keeps the order in an appropriate state, and does not record a successful payment. The test verdict is PASS if rejection matches expected behavior.

### 2.3. Recovery Flows Check What Happens After a Problem

A timeout does not guarantee a transaction failed. The payment gateway may have charged the customer while the response was lost. Recovery flows must look up the transaction or retry using an idempotency key to avoid creating a second charge.

### 2.4. One Journey Can Span Multiple Flow Categories

For example, a user picks an e-wallet (alternate), the gateway returns PENDING (intermediate state), the callback arrives late (operational exception), and the system reconciles later (recovery). Analyze by events and states rather than forcing an entire journey under a single label.

## 3. Starting from Objectives and Journey Models

Before writing tests, know why the journey exists and which outcomes matter to users or the business.

### 3.1. Defining Business Objectives

For instance, "buyers can place orders" is too broad. Clarify it into:

- Buyers can create an order from a valid cart.
- Totals calculate accurately from prices, discounts, fees, and taxes.
- Inventory cannot be oversold beyond available stock.
- Orders are marked PAID only upon valid payment confirmation.
- Buyers receive a clear, queryable status.

Objectives must reflect confirmed requirements and decisions. Never turn a tester's personal assumption into a product rule.

### 3.2. Identifying Actors, Conditions, and Boundaries

Specify:

- Who starts the journey: buyer, administrator, or background job?
- Initial states of account, order, inventory, and transaction?
- Which conditions count as valid?
- Which systems or dependencies participate?
- What marks the journey complete?
- What evidence confirms the final state?

### 3.3. Sketching the Journey Before Listing Tests

~~~mermaid
flowchart TD
    A["Buyer opens cart"] --> B["Check items and prices"]
    B --> C{"Valid data and in stock?"}
    C -->|No| X["Show error, keep cart editable"]
    C -->|Yes| D["Select shipping and payment"]
    D --> E{"Payment method"}
    E -->|Card| F["Send request to gateway"]
    E -->|E-wallet| G["Redirect to wallet"]
    F --> H{"Transaction outcome"}
    G --> H
    H -->|APPROVED| I["Confirm order"]
    H -->|DECLINED| J["Keep order unpaid"]
    H -->|PENDING or timeout| K["Query and await confirmation"]
    K --> L["Reconcile / safe retry"]
    L --> H
    I --> M["Display completed order"]
~~~

The diagram shows how a main flow branches into multiple paths. For each branch, define triggers, immediate outcomes, postconditions, and return paths if any.

## 4. Designing Normal Flows

The normal flow is the starting point to confirm core functionality works under valid conditions.

### 4.1. Characteristics of Normal-Flow Tests

- Clear, reproducible preconditions.
- Valid data representative of typical usage.
- Steps follow business order.
- Concrete expected results at key checkpoints.
- Postconditions reflect complete outcomes.
- Independent from other tests or shared data.

### 4.2. Example Successful Purchase Test Case

| Attribute | Content |
|---|---|
| ID | ORD-NORMAL-01 |
| Objective | Verify a buyer can create and pay for a valid order |
| Preconditions | Active account; sufficient stock; valid address; sandbox gateway ready |
| Data | Product P-100, quantity 2, sandbox payment method APPROVED |
| Step 1 | Log in and add item to cart |
| Step 2 | Verify prices and total amount |
| Step 3 | Select address and shipping method |
| Step 4 | Confirm payment |
| Step 5 | Open order details in order history |
| Expected | Order created; accurate total; transaction status APPROVED; order PAID; inventory updated per policy; buyer sees order ID |
| Evidence | Order ID, sandbox transaction ID, response, order state, and trace |

### 4.3. Do Not Check Only the Final Message

Checking only that the UI displays "Order placed successfully" can miss:

- Wrong total amount.
- Unconfirmed transaction.
- Order not persisted.
- Inventory decremented twice.
- Wrong order owner info.

Pick checkpoints based on business invariants, while avoiding brittle assertions on internal implementation details outside the contract.

## 5. Designing Alternate Flows

Alternate flows typically arise when users have multiple valid ways to reach the same goal or take another business branch.

### 5.1. Finding Valid Alternatives

For a journey, consider:

- Different payment methods.
- Saved shipping address vs. new address.
- Purchasing with vs. without promo codes.
- Regular users vs. privileged users.
- Home delivery vs. in-store pickup.
- Completing immediately vs. resuming from saved draft.

Test only options within product scope. Do not assume every imaginable variant must be supported.

### 5.2. Separating Shared and Branch-Specific Parts

Alternate flows may share:

- Account preconditions.
- Cart creation.
- Price calculation.
- Order creation.
- Final outcome verification.

Branch-specific steps may be method validation, provider redirect, or fee rules. Factoring out shared setup reduces duplication; still verify each branch's own conditions and postconditions.

### 5.3. Example: In-Store Pickup

Suppose the product supports two methods:

- Home delivery: needs valid address, delivery fee, and recipient details.
- In-store pickup: needs pickup location, time slot, and store stock check.

Expected results for in-store pickup might include:

- Order persists the selected pickup location.
- No home-delivery fee charged if policy waives it.
- Inventory reserved at the chosen store.
- Pickup instructions generated.
- No home-delivery shipment created.

Checking only that an order was created does not prove the alternate branch executed properly.

### 5.4. Avoid Unnecessary Test Duplication

When two branches share many steps, reuse data helpers or setup utilities. However, do not cram everything into one branching mega-test that makes failures hard to diagnose. Organize tests around business objectives and meaningful branch differences.

## 6. Designing Exception Flows

Exception flows verify the system responds properly when conditions are unmet or problems occur.

### 6.1. Exception Categories to Consider

| Category | Examples | Behavior to verify |
|---|---|---|
| Invalid data | Missing fields, bad format, out-of-range values | Clear rejection, no corrupt state |
| Insufficient permissions | User accesses another user's order | Deny without leaking data |
| Resource unavailable | Out of stock, quota full, zero seats | Never exceed limits, appropriate message |
| Unmet business rules | Expired code, shipped order cannot cancel | Reject per policy |
| Dependency rejection | Gateway DECLINED, API returns 4xx | Keep consistent state, guide next steps |
| Dependency failure | Timeout, 5xx, connection drop | Handle error, retry/reconcile per rules |
| Contention | Two buyers buy the last unit | Never oversell stock |
| Repeated actions | Double-click, request retry, duplicate callback | No duplicate side effects |
| Timing scenarios | Expired token, schedule changes, late job | Verify thresholds and time-based states |

### 6.2. Expected Results of an Exception

Expected behavior is not simply "an error occurs." Specify:

- Is the action rejected?
- Is the response or message accurate?
- Was any data modified unintentionally?
- Did any side effects happen before the failure?
- How does the system preserve or revert state?
- Can the user fix data or retry?
- Do logs/audits capture enough diagnostic info without leaking sensitive data?

### 6.3. Example: Out of Stock During Checkout

Precondition: cart holds two units, yet inventory drops before the buyer confirms.

Action: buyer submits order request.

Expected:

- System detects insufficient stock at reservation time.
- Order is not confirmed for quantities exceeding stock.
- Customer is not charged if rules require checking stock before charging.
- Cart or draft order reflects unavailable quantity.
- User gets guidance such as lowering quantity or picking another item.
- No erroneous OrderPaid or OrderConfirmed event is emitted.

This test needs controlled contention or prepared stock state. Never rely on a lucky run hoping to reproduce a race condition.

## 7. Designing Recovery Flows

Recovery flows verify the system can continue or return to a safe state after an interruption.

### 7.1. Common Recovery Scenarios

- User loses network after submitting a request.
- Worker stops mid-processing.
- Dependency times out after processing the request.
- Callback or event is delivered multiple times.
- Database is temporarily unavailable.
- Job reruns after node restart.
- Reservation expires while the user is paying.
- One step succeeds while the next step fails.

### 7.2. Properties to Verify

1. **Consistency:** final data violates no invariants.
2. **Idempotency:** repeating the same operation causes no extra effects beyond the contract.
3. **Resumability:** users or systems can query status and proceed safely.
4. **Rollback/compensation:** prior effects roll back or are compensated when needed.
5. **Observability:** logs, events, and states show how far processing progressed.
6. **Retry bounds:** no infinite retries or cascading load storms.
7. **Communication:** users see truthful states, never fake success.

### 7.3. Retry Is Not Always Safe

When a request times out, the system may not know whether the dependency processed it. Resending a create-transaction request could double-charge.

Before retrying, verify:

- Does the operation carry an idempotency key?
- Can status be queried by request ID?
- Does the dependency support retrying with the same key?
- Is the error transient or permanent?
- What are the retry count and backoff policies?
- Once retries exhaust, what are the resulting state and handling path?

### 7.4. Example: Timeout After Payment

Scenario: buyer confirms payment. Gateway processes the charge, yet the response is lost in transit.

Expected recovery flow:

- System does not create a new charge solely because no response arrived.
- System queries by transaction reference or safely retries with the same idempotency key.
- Once confirmed APPROVED, the order updates exactly once.
- While outcome remains undetermined, order stays in pending/reconciling state per policy.
- Do not display "payment failed" without proof of failure.
- Users have a way to check status without blindly being asked to pay again.

## 8. Intermediate States and State Machines

A flow does not consist solely of start and end states. Intermediate states describe what is valid while processing is underway.

### 8.1. Example Order States

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: confirm checkout
    PENDING_PAYMENT --> PAID: gateway APPROVED
    PENDING_PAYMENT --> PAYMENT_DECLINED: gateway DECLINED
    PENDING_PAYMENT --> RECONCILING: timeout / unclear result
    RECONCILING --> PAID: lookup APPROVED
    RECONCILING --> PAYMENT_DECLINED: confirmed DECLINED
    RECONCILING --> PENDING_PAYMENT: safe continuation per policy
    PAID --> FULFILLING: start fulfillment
    FULFILLING --> SHIPPED: hand off to carrier
    DRAFT --> CANCELLED: valid cancel
    PENDING_PAYMENT --> CANCELLED: cancel per policy
~~~

This diagram is illustrative only. Actual states and transitions must match the product's business model.

### 8.2. Verifying Valid State Transitions

For each transition, specify:

- Source state.
- Triggering event.
- Enabling conditions.
- Target state.
- Required side effects.
- Forbidden side effects.

For instance, PENDING_PAYMENT to PAID is allowed only upon valid confirmation. Spoofed or duplicate callbacks must not alter state unlawfully.

### 8.3. Verifying Invalid State Transitions

Try:

- Cancelling a SHIPPED order if policy forbids it.
- Confirming payment for a CANCELLED order.
- Moving an order from PAYMENT_DECLINED to SHIPPED.
- Sending a callback with a mismatched transaction ID.
- Resending an old event after reaching a terminal state.

Expected behavior may be rejection, ignoring repeated events, or routing to investigation. Confirm the exact rule instead of guessing.

## 9. Finding Scenarios via Condition and Risk Analysis

To avoid missing branches, analyze conditions that influence behavior.

### 9.1. Equivalence Partitioning

Group data expected to behave similarly. Example order quantity:

| Group | Representative | Expected |
|---|---:|---|
| Below domain | 0 | Reject |
| Inside domain | 2 | Accept if stock suffices |
| Above domain | 101 when limit is 100 | Reject |
| Wrong type | "two" | Validation error |
| Missing data | null | Missing-field error |

### 9.2. Boundary Values

With quantity limit 1 to 100, test 0, 1, 2, 99, 100, and 101. For time, try just before, at, and just after expiration. For money, clarify units and rounding rules.

### 9.3. Decision Tables

When multiple conditions combine, decision tables reveal branches.

Example order cancellation eligibility:

| Condition | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Requester is order owner | Yes | Yes | Yes | No |
| Order already shipped | No | Yes | No | No |
| Cancellation deadline passed | No | No | Yes | No |
| **Expected** | Allow | Reject | Reject | Reject |

This table assumes no administrative exceptions. If special roles or exceptions exist, add approved rules.

### 9.4. Risk Analysis

Prioritize branches with:

- Financial impact or data loss.
- Access permissions and private data.
- Multi-system coordination.
- Retries, timeouts, or concurrency.
- Low recoverability.
- Defect or incident history.

You do not need tests for every imaginable combination. Choose scenarios with plausible likelihood and meaningful impact, applying design techniques to keep counts manageable while preserving evidence.

## 10. Designing Test Cases by Branch

### 10.1. Test Case Structure

| Field | Content |
|---|---|
| ID / name | Unique identifier and branch description |
| Objective | Behavior or risk to verify |
| Basis | Requirement, acceptance criteria, policy, or contract |
| Flow category | Normal, alternate, exception, or recovery |
| Preconditions | State, permissions, data, and dependencies |
| Action | Steps or event |
| Immediate expected | Direct response or feedback |
| Postconditions | Final state and invariants |
| Negative assertion | What must not happen |
| Evidence | UI, API, DB, events, logs, traces |
| Cleanup | How to clean up test data |

### 10.2. Example Payment Test Suite

| ID | Flow category | Condition | Key expected result |
|---|---|---|---|
| PAY-01 | Normal | Gateway APPROVED | One successful transaction, order PAID |
| PAY-02 | Alternate | Pay via e-wallet | Order completes per same business rules |
| PAY-03 | Exception | Gateway DECLINED | Order not PAID, decline message |
| PAY-04 | Exception | Expired token | Safe rejection, no charge |
| PAY-05 | Recovery | Timeout before gateway receives request | No charge recorded; retry per policy |
| PAY-06 | Recovery | Gateway succeeds but response lost | Query/retry same key, no duplicate charge |
| PAY-07 | Recovery | Valid callback sent repeatedly | State and side effects applied once |
| PAY-08 | Exception | Callback with invalid signature | Reject, order state unchanged |
| PAY-09 | Exception | Unauthorized user views order | Access denied, no data leaked |

### 10.3. Keep Tests Independent and Easy to Diagnose

Each test should prepare its own data, define initial state, and have its own expected outcome. Do not force PAY-06 to run only after PAY-01 just because it needs a paid order, unless that dependency is the test objective. If dependencies exist, state them explicitly and manage via reproducible fixtures or setup.

## 11. Testing Recovery and Compensation

Some actions cannot simply roll back because they already produced external side effects. Distributed systems may require compensating actions.

### 11.1. Rollback and Compensation

- **Rollback:** undoing changes within a controllable transaction or scope.
- **Compensation:** executing a new business action to offset an effect that already occurred.

For example, if the system reserved stock but creating the payment intent failed, a local transaction can roll back or release the reservation. If the gateway already captured money yet confirming the order failed, the system may need a refund/reconciliation workflow rather than erasing transaction traces.

### 11.2. Testing Partial Failures

Design tests to interrupt processing at key points:

1. Before writing data.
2. After writing the order, before reserving stock.
3. After reserving stock, before calling payment.
4. After gateway processes, before receiving response.
5. After receiving callback, before updating the order.
6. After updating the order, before emitting events.

For each point, specify valid states, retry/compensation mechanisms, and forbidden effects. Use controlled fault injection or test doubles; never inject failures arbitrarily in production.

### 11.3. Do Not Accept Indefinite Half-Finished States

An intermediate state can be valid temporarily, yet rules must handle expiration:

- Reconciliation job reruns.
- Reservation expires or renews.
- User is guided to check status.
- Alert is raised for operations.
- Undetermined transactions enter a manual-review queue.

Tests should verify both normal progression and timeout behavior.

## 12. Testing Retries, Idempotency, and Duplicate Handling

### 12.1. Conditional Retries

Not all errors should be retried:

| Error type | Typical handling | What to verify |
|---|---|---|
| Transient network error | May retry per policy | Max attempts, backoff, no duplicated side effects |
| HTTP 429 | Honor retry-after or quota | Avoid exceeding rate limits |
| HTTP 5xx | Controlled retry possible | Transaction state stays clear |
| 4xx validation | Usually do not retry same data | User receives actionable error |
| Authentication/authorization | Do not retry indefinitely | Access control is never bypassed |
| Undetermined outcome | Query status before resending | No duplicate transactions |

Actual rules must match dependency contracts and system design.

### 12.2. Idempotency

An idempotent operation yields equivalent business outcomes when repeated with the same request identifier per contract. For example, resending a create-payment-intent request with the same idempotency key creates no extra charge.

Tests should check:

- Same key and same payload: appropriate response, no duplicated effects.
- Same key with different payload: handled per contract, typically conflict rejection.
- Different keys: treated as distinct requests if rules allow.
- Duplicate callbacks/events: consumer does not repeat updates or notifications.
- Retry after service restart: previously processed requests are not forgotten.

### 12.3. Backoff and Retry Limits

When many requests retry simultaneously, they can overload dependencies further. Systems often use increasing delays, jitter, and attempt caps. Tests should verify policy enforcement without asserting exact timings when design allows jitter ranges.

## 13. Observation, Evidence, and Outcome Classification

A test failing at the final step does not automatically reveal which branch broke. Keep linked checkpoints and evidence.

### 13.1. Observation Points

| Point | What to observe |
|---|---|
| UI | Messages, button states, guidance to fix or resume |
| API | Status, body, error code, request ID |
| Database | State and data before/after |
| Event/message | Event type, payload, ID, count, and ordering |
| Dependency | Sandbox request/response, transaction reference |
| Log/trace | Correlation ID, timestamps, steps, exceptions |
| Metric | Error rate, retries, latency, queue depth |

### 13.2. Outcome Classification

- **PASS:** all criteria of the tested branch succeeded.
- **FAIL:** at least one expected result failed with clear evidence.
- **BLOCKED:** could not execute due to missing conditions like environment or dependencies.
- **INCONCLUSIVE:** ran but evidence is insufficient to conclude.
- **NOT RUN:** not yet executed.

If a test verifies proper rejection behavior, the outcome can be PASS even when the system returns an error to the user. PASS/FAIL depends on expected results, not whether a response contains the word "error."

### 13.3. Scope Conclusions Clearly

A payment retry test passing on sandbox proves only that the tested scenario with that sandbox and configuration caused no duplicate charge. Do not generalize across all gateways, all timeouts, and production. State evidence limitations explicitly.

## 14. Organizing the Test Suite by Flow

### 14.1. Grouping by Journey

Example Checkout suite:

- Checkout – normal.
- Checkout – alternate payment.
- Checkout – invalid address.
- Checkout – out of stock.
- Checkout – payment declined.
- Checkout – timeout and recovery.
- Checkout – duplicate request.
- Checkout – access control.

Each group can hold multiple test cases varying by condition and data. Naming should reflect objective and branch for readable CI reporting.

### 14.2. Layering by Speed and Risk

| Layer | Examples | Cadence |
|---|---|---|
| Unit/component | Validation, state transitions, idempotency logic | Every small change |
| Contract/integration | Gateway contract, persistence, event processing | CI per changed component |
| E2E smoke | Successful purchase journey and key rejection branches | Pull request or integration build |
| Recovery/reliability | Timeouts, restarts, retries, partial failures | Scheduled or before risky releases |
| Exploratory | New scenarios, hard-to-predefine behavior | During refinement, test sessions, and pre-release |

You do not need to test every branch at E2E. Push detailed logic to lower levels; keep E2E focused on key cross-system journeys and invariants.

### 14.3. Order Independence

Each test should:

- Create or prepare its own data.
- Never assume another test ran beforehand.
- Clean up safely.
- Be independently rerunnable.
- Have timeouts and diagnostic info.

When a long event chain must be tested, design it intentionally as an integration scenario with explicit state management rather than relying on implicit test execution order.

## 15. Anti-Patterns When Designing Flows

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Testing only happy paths | Misses exceptions and recovery risks | Add branches for data, permissions, dependencies, and states |
| Treating every error response as FAIL | Valid rejections get misclassified | Compare against the branch's expected result |
| Packing all branches into one huge test | Hard to isolate failures | Split by business objective and outcome |
| Retrying every error | Can create duplicate transactions or effects | Classify errors, use idempotency and retry limits |
| Checking only responses | Misses state and side effects | Verify postconditions, invariants, and persisted data |
| Fixed long sleeps | Slow and still flaky tests | Wait on conditions with deadlines |
| Ignoring intermediate states | Misses buggy async handling | Verify transitions and deadlines |
| Sharing mutable test data | Contention and order dependence | Isolate data per run |
| Not testing partial-failure recovery | Leaves orphaned data | Inject controlled faults and test compensation |
| Deriving expected from current behavior | Can legitimize defects | Use confirmed requirements and decisions |

## 16. Test Case Design Checklist

### Before Writing Tests

- [ ] Business objectives and test basis are clear.
- [ ] Normal flow is defined.
- [ ] Valid alternate branches are listed.
- [ ] Exceptions for data, permissions, resources, and dependencies are analyzed.
- [ ] Timeouts, retries, duplicates, and interruptions are considered.
- [ ] Intermediate states, final states, and invariants are identified.
- [ ] Branches are selected by risk.

### While Writing and Running Tests

- [ ] Each test has its own preconditions, actions, and expected results.
- [ ] Data and environments are reproducible.
- [ ] Checkpoints exist at key business steps.
- [ ] Negative assertions guard forbidden side effects.
- [ ] Asynchronous flows have deadlines and observation points.
- [ ] Retries use safe mechanisms and explicit bounds.
- [ ] Evidence suffices for diagnosis.

### After Running

- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE verdicts have clear justification.
- [ ] Failures include reproduction steps and evidence.
- [ ] Tests can be rerun independently.
- [ ] Cleanup does not mask or destroy evidence.
- [ ] Untested risks are documented clearly.

## 17. Practice Exercises

### Exercise 1 — Classifying Branches of Medical Appointment Booking

**Scenario:** Patients book appointments with doctors. The system lets users pick open slots, reschedule, cancel, and sends reminders. Give one normal flow, two alternate flows, three exception flows, and one recovery flow.

**Suggested Answer:**

- Normal: pick an open slot, confirm, and receive an appointment ID.
- Alternate: reschedule to another slot; pick a different doctor in the same specialty.
- Exception: slot just booked by someone else; invalid insurance info; user lacks permission to access the profile.
- Recovery: lose connection after submitting request, then look up by request ID to see whether the appointment was created without creating a duplicate.

### Exercise 2 — Designing a Recovery Test After Timeout

**Scenario:** Order-creation API times out. Unknown whether the server saved the order.

State preconditions, actions, expected results, and evidence to collect.

**Suggested Answer:**

- Preconditions: valid cart, unique request ID/idempotency key.
- Actions: submit request, simulate lost response after server processing.
- Expected: client can query or retry with the same key; only one order created; consistent status returned; no duplicate charge.
- Evidence: request ID, order ID, transaction reference, record counts, logs/traces, and retry response.

### Exercise 3 — Out-of-Stock Exception Flow

**Scenario:** Two buyers concurrently order the last remaining item.

Define invariants and how to run a controlled test.

**Suggested Answer:**

- Invariant: confirmed quantity never exceeds stock; at most one order receives the last item per reservation rules.
- Prepare stock = 1 and two independent accounts.
- Synchronize request timing or use a barrier to force contention.
- Observe reservation outcomes, order states, responses, reservations, and stock levels.
- One request succeeds; the other receives out-of-stock or appropriate status; no negative inventory or over-allocated orders.

### Exercise 4 — Distinguishing Business Errors from System Defects

**Scenario:** Gateway returns DECLINED and the app displays "Unable to pay with this method."

Should the test FAIL?

**Suggested Answer:**

Not necessarily. If the objective is verifying declined-transaction handling, expected behavior may be rejecting payment, keeping the order unpaid, emitting no OrderPaid event, and letting the user choose another method. The test PASSES if all criteria match.

## 18. Self-Check Questions

**Q1.** How does an alternate flow differ from an exception flow?  
**Answer:** An alternate flow is another valid way to achieve the goal; an exception flow handles unmet conditions or issues per defined rules.

**Q2.** Can a test receiving a 4xx response PASS?  
**Answer:** Yes, if the goal is verifying the system rejects under the right conditions without causing unauthorized effects.

**Q3.** Why does a timeout not equal a failed transaction?  
**Answer:** The dependency may have processed it while the response was lost; query or safe retry is needed to avoid duplicate effects.

**Q4.** How does idempotency help recovery flows?  
**Answer:** It prevents repeated requests/events from creating unintended extra business effects.

**Q5.** Why verify intermediate states?  
**Answer:** To confirm the system accurately reflects asynchronous progress and does not transition prematurely to an incorrect final state.

**Q6.** Should every branch go into a single E2E test?  
**Answer:** No. Split by business objective and outcome, and push logic and boundary checks down to unit/component/integration levels where suitable.

**Q7.** When should compensation be tested instead of rollback?  
**Answer:** When side effects already happened outside the transaction or cannot be undone directly, such as a payment already processed by an external gateway.

## Takeaway

Test case design should cover normal flows, valid alternate branches, exceptions, and recoverability according to risk. Normal flows verify core value; alternate flows verify valid choices; exception flows verify the system rejects or handles abnormal conditions properly; recovery flows verify safe continuation after interruptions.

Model states and transition conditions, check both postconditions and forbidden effects, and collect evidence at key checkpoints. For timeouts, retries, duplicate callbacks, and partial failures, pay attention to idempotency, consistency, and compensation. A strong test suite asks not only "does the happy path work?" but also "when conditions change or failures occur, how does the system keep data, user rights, and states right?"
