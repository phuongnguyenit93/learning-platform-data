# Returned Results, State Changes, and Side Effects to Observe

Within **VALIDATION_TESTING_TEST_DESIGN**, a test case can only conclude pass or fail when expected results are clearly described and have reliable observation mechanisms. An operation may return a successful response yet fail to save data, update state incorrectly, or create unintended side effects. Therefore, when designing tests, you must fully specify what the system must return, what business state must be reached, and what other effects must occur or must not occur.

An **expected result** is the comparison standard derived from requirements, business rules, communication contracts, or agreed criteria. It tells the test executor what to observe, when the operation is considered successful, and provides sufficient evidence to explain the conclusion.

## 1. What Do Expected Results Consist Of?

An action typically produces multiple kinds of results. Do not write only a single sentence like "the system processes successfully." Break it down into verifiable parts:

| Component | Content to Specify | Example |
|---|---|---|
| Direct response | Response code, data structure, content, or returned message | API returns order ID and acknowledgement status |
| State change | Business state after the action | Order transitions to **PENDING_PAYMENT** |
| Recorded data | Which attributes are created, updated, or preserved | Order total and line items are correct |
| Side effects | Affected events, notifications, transactions, or resources | Stock is reserved; order creation event is emitted |
| Timing and order | When the result must appear and order between steps | Event is emitted within the committed deadline |
| Invariants to preserve | What must not change or occur | No second order is created when resending the same request |

For example, the requirement "customer places an order successfully" may need to be decomposed into:

- The system returns a success response per API contract with a valid order ID.
- The order can be looked up using the received ID.
- Line items, quantities, and total amount match input data and pricing rules.
- The order is in the required initial state.
- Available inventory changes according to the stock reservation or deduction policy.
- Notifications or integration events are emitted if specified by contract.
- No duplicate order is created and inventory is not deducted multiple times.

Not every test needs to check all components. Select the results within the requirement scope and test objective, while not omitting high-risk side effects.

## 2. Distinguishing Responses, State, and Side Effects

These three result groups are related yet cannot substitute for one another.

### Direct Response

A response is the information the system sends back to the actor after receiving a request or completing a processing step. For an API, the response may include:

- Protocol status code per contract.
- JSON structure or published data format.
- Required fields, data types, and values.
- Error codes or error details safe to display to users.
- Headers, continuation tokens, pagination info, or correlation IDs if required.

For a user interface, the response may be messages, control states, page content, or the ability to perform the next action. Tests should check exact wording, ordering, and presentation only when specified by UI requirements.

A successful response does not by itself prove the business operation completed. For example, an API may return a request acknowledgement ID while actual processing is still pending. Expected results must distinguish "acknowledged" from "completed".

### State Changes and Data

State describes the business condition of an object after the action. Relevant data may include:

- Newly created objects or updated existing objects.
- Current state and state transition timestamp.
- Relationships between the object and users, orders, or transactions.
- Computed values such as total amount, quantity, or expiration date.
- Data that must remain unchanged when the operation fails.

Verify state through the UI or supported read contracts. For integration-level or data testing, dedicated defined observation channels may be used. Do not turn internal table names or storage structures into expected results of acceptance tests if they are not part of the contract.

### Side Effects

Side effects are impacts outside the direct response and the object's primary state. Examples:

- Sending emails, SMS, push notifications, or webhooks.
- Emitting events onto a queue.
- Reserving, releasing, or deducting resources.
- Creating payment, refund, or audit log records.
- Updating counters, limits, or states of related objects.
- Calling external services or creating background jobs.

Side effects can be mandatory outcomes or behaviors to prevent. When a request is rejected, a test may need to verify that no new order exists, no stock is deducted, no success notification is sent, and no transaction is created.

## 3. Deriving Expected Results from Authoritative Sources

Expected results must have a basis independent of how the current program happens to behave. Common sources include:

1. **Functional requirements:** describe behavior, conditions, data, and outcomes to achieve.
2. **Business rules:** calculation formulas, limits, permissions, policies, and exceptions.
3. **Communication contracts:** API schemas, response codes, events, webhooks, and integration commitments.
4. **State models:** source state, events, guards, transitions, and target state.
5. **Non-functional requirements:** time thresholds, load, availability, security, and resilience.
6. **Agreed standards:** UI rules, formats, accessibility, or compliance requirements.

If sources conflict, record the discrepancy and request owner confirmation. Do not pick a result simply because it matches the application's current response.

### Writing Results at a Verifiable Level

Compare these two styles:

| Weak Description | Verifiable Description |
|---|---|
| Login succeeds | Login session is created; user is navigated to the page matching granted permissions; credentials do not appear in the response |
| Order placed properly | Response includes order ID; order is queryable with correct line items and total; inventory changes per reservation rule |
| Email is sent | System creates an email send request to the verified address per contract; delivery status is observable via supported channel |
| Order cancelled successfully | Order transitions to cancelled state; reserved stock is released exactly once; no new shipping request is created |

A good expected result usually specifies:

- **Target object:** which user, order, transaction, or resource the result applies to.
- **Value or condition:** which field must equal what value, belong to what set, or lie in what range.
- **State:** state after the operation or state that must remain unchanged.
- **Timing:** whether the result must appear immediately or within a deadline.
- **Count:** whether the effect must happen once, at most once, or per request count.
- **Observation source:** which API, UI, event, report, or check channel proves the result.

## 4. Choosing Comparison Methods Appropriate to Each Data Type

Not every result should be compared using exact equality. Define comparison methods according to business rules and data characteristics.

| Result Type | Appropriate Verification Method | Notes |
|---|---|---|
| Fixed value | Exact comparison | Use when contract specifies a concrete value |
| Computed value | Independent calculation from agreed rules | Avoid using the product's own function as the oracle |
| Decimals, currency | Per specified precision and rounding rules | Do not invent arbitrary tolerances |
| Value range | Check lower bound, upper bound, and bound inclusivity | Tie to units and thresholds in requirements |
| Time | Compare with time zone, precision, and allowed margin | Control clocks in tests |
| Unordered list | Compare element set and occurrence counts | Ignore order only when contract does not specify ordering |
| Auto-generated ID | Verify format, uniqueness, and lookupability | Do not hard-code random values |
| Dynamic content | Verify stable parts and required conditions | E.g., message contains display name or reference code |

For example, if a requirement specifies that the total amount is rounded to whole VND after applying the discount, expected results must apply that exact order of operations and rounding rule. Do not use a generic error margin across all monetary calculations.

For time, clearly determine whether timestamps are stored in UTC or local time zone, precision is seconds or milliseconds, and which event starts the deadline. If a contract only promises "within 30 seconds", the test must measure from the agreed start point and accept completion within that limit.

## 5. Using Test Oracles to Decide Right or Wrong

A **test oracle** is the source or method for determining whether actual results satisfy expected results. A good test oracle must be sufficiently independent from the logic under test and suited to the test scope.

Ways to construct an oracle include:

- **Rule-based oracle:** compute results using confirmed formulas or rule tables.
- **Contract-based oracle:** compare responses and events against published schemas, values, and conditions.
- **Model-based oracle:** determine target state based on source state, event, and guards.
- **Reference oracle:** compare against an approved golden dataset.
- **Invariant-based oracle:** verify conditions that must always hold, e.g., total allocated quantity does not exceed available quantity.
- **Relational oracle (metamorphic):** check relations across multiple runs when an absolute output value is hard to know. E.g., reordering inputs does not change cart total.
- **Expert or user evaluation:** used when results are subjective, yet requires clear criteria and evaluation procedures.

### Independent Oracle Example

Suppose a requirement specifies that order total equals the sum of line item values after applying line-level discounts. The test should compute the expected total from prices, quantities, and confirmed discount rules. If the test merely calls the application's own total calculation function to get the expected value, a bug in that function can appear in both actual and expected results.

For a search result list, if requirements only specify records matching a filter, the test can check that all items satisfy the condition and no duplicates exist. If requirements specify sorting descending by date, the test must additionally verify order.

## 6. Defining Results for Success and Failure Cases

Expected results must describe both what is allowed to occur and what is not allowed to occur. For failed operations, state and side effects are often more important than a single error message.

### Success Cases

Verify:

- Response conforms to contract.
- Objects or data are created/updated accurately.
- State transitions correctly.
- Mandatory side effects occur the right number of times on the right objects.
- The user can continue the business flow per granted permissions.

### Rejected or Error Cases

Verify applicable points:

- Response reflects the right error category per contract.
- Error information does not expose sensitive data or internal details.
- Object state remains unchanged or transitions to the specified error state.
- No invalid data is created.
- No unauthorized side effects occur.
- If partial effects already happened, the system performs rollback, compensation, or records pending state per policy.

For example, when order quantity exceeds available stock, the expected result may be that the request is rejected, no new order is created, and inventory is not reduced. If the system reserves stock first and later detects an error at the next step, determine the stock release policy and check the final state.

### Decision Table for Results

| User Has Permission | Valid Data | Sufficient Stock | Expected Result |
|---|---|---|---|
| Yes | Yes | Yes | Accept; create order and reserve stock per rules |
| Yes | Yes | No | Reject; no order created; no stock reserved |
| Yes | No | Not applicable | Reject data validation; no order created |
| No | Not applicable | Not applicable | Reject permission; expose no data and change no state |

The table above is an example. In real tests, response codes and permission/data validation order must follow the security contract. A system may intentionally return the same response for multiple scenarios to avoid leaking information about resource existence.

## 7. Verifying State Changes and Invariants

When an operation affects a lifecycle object, expected results need to clearly state source state and target state.

Example:

~~~text
Initial state: PENDING_PAYMENT
Event: paymentConfirmed
Guard:
  - Order ID matches.
  - Amount and currency match.
  - Transaction has been verified.
Expected state: PAID
Side effects:
  - Record transaction for the exact order.
  - Emit payment event if required by contract.
  - Do not record the same transaction a second time.
~~~

Beyond target state, define **invariants**: conditions that must always hold before and after the operation. Example:

- Total reserved and sold stock does not exceed allocatable stock.
- One transaction ID is linked to only one recorded outcome per published policy.
- Users can only read or modify resources within their permission scope.
- Recorded total payment matches the amount due or reconciliation rules.
- Cancelled orders must not proceed into normal delivery workflows.

Checking invariants is especially useful when multiple events occur concurrently or multiple steps update related objects. A test might see the right final state while an invariant was violated during an intermediate step; for consistency or safety requirements, that condition must also be observed.

## 8. Specifying Side Effects and Execution Counts

For each side effect, explicitly state:

1. Target actor or receiving system.
2. Data content sent or updated.
3. Trigger condition.
4. Allowed occurrence count.
5. Deadline or order to satisfy.
6. Observation and verification method.
7. Behavior when the side effect fails.

Example with confirmation email:

- Recipient is the verified email address on the profile.
- Content contains the exact reference code of the request.
- Send request is created after successful registration.
- Resending the same request does not generate multiple notifications outside policy.
- If the email service is temporarily unavailable, job status and retry policy must follow contract.

Tests do not always need to verify an email reached the user's inbox. If the goal is integration testing with the mail sender, observing the send request at a test receiver suffices. If the goal is end-to-end testing, specify the delivery check channel and environmental limits.

### Side Effects That Must Not Occur

Negative assertions must be stated specifically:

- No new record created.
- No success notification sent.
- No money deducted or stock reserved.
- No success business event emitted.
- No other user's object modified.
- No duplicate transaction recorded.

"Did not occur" still needs evidence. Specify an appropriate check channel and observation window. You cannot conclude an event was never emitted merely because you did not see it immediately after sending the request.

## 9. Synchronous and Asynchronous Results

For synchronous processing, the response usually arrives within the same request. However, the response might only confirm that the system accepted the request, not that the entire job finished.

For asynchronous processing, separate:

- **Acknowledgement:** the system received the request.
- **Completion:** the work has finished.
- **Observable outcome:** final state, events, or outcomes that can be observed.

For example, an API returns a request ID after queuing a job. The immediate expected result is that the request is accepted with a reference ID. The final result may be that an email was sent or the job transitioned to completed within the committed deadline.

### Waiting on Conditions Rather Than Fixed Delays

Where possible, tests should poll a condition with a time bound rather than sleeping a fixed interval before checking. Example:

~~~text
Submit report generation request.
Extract job ID from response.
Within 30 seconds per requirement:
  - Query job status.
  - If status is COMPLETED, fetch result and verify content.
  - If status is FAILED, conclude per error contract.
  - If deadline expires before completion, record timeout.
~~~

The 30-second window here is only an example; real tests must use the specified limit. When testing asynchronously, distinguish test timeout from business failure state. A job may still complete after the test has timed out.

### Eventual Consistency

Some systems update data across multiple components and reach a consistent state only after some delay. If requirements allow eventual consistency, expected results must specify:

- Which fields may update with delay.
- Which intermediate states are valid.
- Maximum deadline to reach the final state.
- Handling when the deadline is exceeded.
- Whether stale reads are permitted during the transition window.

Do not flag a failure solely because an immediate read does not yet see the data if the contract allows delay. At the same time, do not use "eventual" as an excuse to ignore a committed time threshold.

## 10. Complete Test Case Examples

### Successful Order Placement

~~~text
ID: TC-EXP-001
Objective: Verify response, state, and side effects when placing a valid order
Requirement: REQ-ORDER-01
Preconditions:
  - User is logged in and authorized to place orders.
  - Product A has 5 available units.
  - Cart contains 2 units of A, unit price 100000 VND.
Inputs:
  - Submit order placement request with current cart.
Expected results:
  - Success response per contract, with a valid order ID.
  - Order is queryable with 2 units of product A.
  - Total amount equals 200000 VND assuming no other fees or discounts.
  - Order status is PENDING_PAYMENT per illustrative rule.
  - Available stock decreases or is reserved by exactly 2 units
    per confirmed inventory policy.
  - Order creation event is emitted if required by contract.
  - No second order is created for the same request.
Evidence:
  - API response.
  - Order lookup result.
  - Stock quantity via supported business channel.
  - Integration event if within test scope.
~~~

### Order Placement Failure Due to Insufficient Stock

~~~text
ID: TC-EXP-002
Objective: Do not create order when available stock is below requested quantity
Requirement: REQ-ORDER-02
Preconditions:
  - User is authorized to place orders.
  - Product A has 1 available unit.
Inputs:
  - Submit request to order 2 units of A.
Expected results:
  - Rejection response per contract.
  - No new order is created for this request.
  - Available stock remains 1 if policy specifies keeping it unchanged.
  - No order creation success event is emitted.
  - No order confirmation notification is sent.
Evidence:
  - API response.
  - Order lookup result.
  - Inventory status and event/notification observation channels.
~~~

### Duplicate Submission of the Same Request

~~~text
ID: TC-EXP-003
Objective: Prevent duplicate effects when client retries the same request
Requirement: REQ-ORDER-03
Preconditions:
  - User has a valid cart.
  - Idempotency mechanism is specified in the contract.
Inputs:
  - Send the same payload and the same idempotency key multiple times.
Expected results:
  - Responses adhere to the duplicate request result policy.
  - Only one order is created for that key.
  - Stock is reserved/deducted only once.
  - Side effects occur only as many times as permitted by contract.
Evidence:
  - Order IDs from responses.
  - Order lookup result.
  - Stock levels and related business events.
~~~

Values, states, and requirement IDs in these examples only illustrate how to write them. Real tests must use confirmed product rules and IDs.

## 11. Tracing Expected Results to Requirements and Evidence

A useful traceability chain is:

**Requirement → Rule → Expected Result → Test Case → Observation Point → Evidence**

Example:

| Illustrative Requirement | Expected Result | Test Case | Evidence |
|---|---|---|---|
| REQ-ORDER-01 | Valid order created and queryable | TC-EXP-001 | Response and order lookup result |
| REQ-ORDER-02 | No order created when stock insufficient | TC-EXP-002 | Response, order query, and inventory |
| REQ-ORDER-03 | Repeated request creates no duplicate order | TC-EXP-003 | Order ID, status, and side effects |

Bidirectional traceability helps detect:

- Requirements lacking expected results or tests.
- Test cases lacking clear expectation sources.
- Results having requirements yet lacking observation points.
- Evidence insufficient to conclude pass or fail.
- Requirement changes not yet reflected in related tests.

When a test fails, record actual values, expected values, input data, initial state, timestamp, and environment. For asynchronous failures, record send time, receive time, and observed intermediate states. Evidence must be sufficient for others to reproduce and verify the conclusion.

## 12. Common Mistakes When Writing Expected Results

1. **Writing only "success" or "failure".** This fails to tell which response, state, data, and side effects to check.
2. **Checking only direct responses.** The response may look right while data was not saved or side effects are missing.
3. **Checking only final state.** A duplicate or unauthorized side effect may still have happened along the way.
4. **Using source code as the oracle.** Expected results taken from the same logic under test can repeat the same defect.
5. **Setting arbitrary expected values.** Error codes, time thresholds, arithmetic tolerances, and data ordering need sources.
6. **Failing to describe what must not happen.** For failure cases, verify no data is created or wrong side effects emitted.
7. **Failing to distinguish acknowledgement from completion.** Especially critical for queues and background jobs.
8. **Using fixed waits without basis.** This causes flaky tests or hides deadline violations.
9. **Comparing dynamic data with fixed values.** Identifiers, timestamps, and personalized content require appropriate rules.
10. **Failing to record evidence.** Test conclusions cannot be reproduced or independently verified.

## 13. Pre-Execution Review Checklist

- [ ] Expected results trace back to agreed requirements, rules, or contracts.
- [ ] Direct responses are defined, distinguishing acknowledgement from completion.
- [ ] States and data that must change or stay unchanged are stated.
- [ ] Mandatory and prohibited side effects are identified.
- [ ] Values, formulas, tolerances, ordering, and deadlines have grounds.
- [ ] Appropriate observation points exist for each result.
- [ ] Failure cases verify state and unintended side effects.
- [ ] Asynchronous processing has clear completion conditions and wait limits.
- [ ] Test oracles are sufficiently independent of the logic under test.
- [ ] Test cases link to requirements and record evidence to collect.

## 14. Practice Exercise

An account registration feature has illustrative requirements:

- User submits a valid unused email and a password meeting policy.
- System creates an account in pending-verification state.
- System creates a request to send a verification email.
- If the email already exists, the system rejects per security policy and does not create a second account.

Perform the following:

1. Write separate expected results for response, account state, persisted data, and email-sending side effect.
2. Identify what must remain unchanged when the email already exists or data is invalid.
3. Choose observation points for the account and the email send request.
4. Identify oracles for email format, password policy, and account state.
5. Write one success test, one failure test, and one duplicate submission test.
6. Record requirement IDs, test IDs, actual values to collect, and evidence used to conclude.

**Self-assessment criteria:** Another executor can run the tests without guessing outcomes; each assertion has a basis and observation point; tests check both what must occur and what must not occur; asynchronous results have clear deadlines and traceable evidence.

Expected results must describe all meaningful behaviors of an operation: direct response, state changes, and side effects. When each part has an expectation source, observation point, and proper evidence, test cases yield clear conclusions, aid root-cause debugging, and maintain traceability as requirements or implementations evolve.
