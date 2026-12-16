# Inputs, Outputs, State, and Observable Side Effects

> **Learning Objectives:** After this lesson, learners can (1) define the boundary of the system under test (SUT) and the test basis; (2) identify explicit inputs, context, and states affecting behavior; (3) describe direct and asynchronous outputs; (4) verify pre/post states and business invariants; (5) specify required side effects and strictly forbidden side effects; (6) design test cases with clear expected results across all four dimensions; and (7) collect sufficient evidence to conclude whether behavior is right or wrong.

In module **VALIDATION_TESTING_FUNDAMENTALS**, learners build testing foundations from distinguishing *error – defect – failure*, *verification – validation*, test levels, and test types to test case design, data/environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage assessment. This lesson focuses on one practical question: **When testing an operation, what must you feed in, what outputs must you observe, which states changed, and which side effects occurred?**

## 1. Why Is Checking Only a Success Message Insufficient?

Consider the operation **placing an order** in an online store. A user selects products, enters an address, clicks "Place Order," and sees the message "Order placed successfully."

If you only check that message, you do not yet know:

- Did the inputs carry the exact product, quantity, price, and address the user selected?
- Did the output include the proper order ID, total amount, and status?
- Was the order actually persisted with the right status?
- Was inventory reserved or deducted according to agreed rules?
- Were duplicate charges, emails, or notifications triggered?
- If the payment service timed out, was the order marked paid without confirmation?
- If the operation failed, did the system leave partial data or wipe out cart items?

A UI can show success while the order record was never saved; an API can return HTTP 200 with the wrong amount; a system can save the right order yet send two emails. Each situation is a distinct failure mode requiring distinct evidence.

**A valuable test case verifies behavior against a contract**, not merely that a line of text appeared. That contract typically covers four groups:

1. **Input:** which data and conditions drive the system to execute the behavior?
2. **Output:** what response or result does the system return or publish?
3. **State:** how do data and business states change before and after the operation?
4. **Side effect:** which external actions or additional effects are produced, and which effects must never occur?

All four groups are tightly linked. Wrong input checks render expected results meaningless; checking output without state may accept an unsaved transaction; checking state without side effects may miss double charges or duplicate notifications.

## 2. Identifying the Test Object and Observation Boundary

### 2.1. What Is the SUT?

**System under test (SUT)** is the system, component, API, feature, or process currently being tested. Before writing tests, state clearly what is being checked and where its boundary lies.

For an order-placement operation, the SUT might be:

- The function calculating an order's total amount.
- The order-creation API.
- The service orchestrating orders and inventory.
- The full journey from cart to order confirmation.
- The workflow spanning application, payment gateway, warehouse, and notification system.

For the same operation, different SUT boundaries lead to different evidence types. Unit tests may check a function's return value; integration tests may check persisted records and emitted events; end-to-end tests may check user journeys and cross-system outcomes.

### 2.2. Distinguishing Test Basis, Test Condition, and Test Case

| Concept | Meaning | Order-placement example |
|---|---|---|
| **Test basis** | Information source used to identify what to test and what results are right. | Order-creation requirements, pricing rules, API contract, order state diagram. |
| **Test condition** | An aspect or scenario requiring verification. | Valid order is created; missing address is rejected; retries create no duplicate order. |
| **Test case** | Specific preconditions, data, execution steps, and expected results to check one condition. | Create an order with one in-stock item, quantity 2, valid address; verify order ID and state. |
| **Test data** | Data used to run tests, including inputs and prepared state data. | Product SKU, quantity, price, inventory, test customer, and address. |
| **Test oracle** | Independent mechanism or source to evaluate actual against expected. | Business decision table, approved API contract, total-price and quantity invariants. |

Never take the output of the function under test as its own expected result. Expected results require an independent basis, such as confirmed business examples or reviewed reference calculations.

### 2.3. Internal and External Boundaries

~~~mermaid
flowchart LR
  U["User / Client"] --> A["API / SUT"]
  A --> D["Database"]
  A --> P["Payment Service"]
  A --> Q["Event Queue"]
  Q --> N["Notification Service"]
  P --> A
  D --> O["Order and Inventory State"]
  N --> E["Email / SMS / Push"]
~~~

If the SUT is **the order-creation API**, then the database, payment, and notifications may be external dependencies or systems. If the SUT is **the entire ordering journey**, those components may fall inside the scope requiring integration verification. Document clearly:

- Which components are in test scope?
- Which components are mocked/stubbed?
- Which components run real in a sandbox environment?
- Which APIs, logs, or reports allow observing external component states?
- Which side effects can be verified without causing real-world impact?

A clear boundary avoids two extremes: testing too narrowly and missing critical side effects, or pulling every external system into every test and making tests slow, flaky, and hard to diagnose.

## 3. Inputs: More Than Just Request Fields

**Input** is all data, events, and context that can influence SUT behavior. A test recording only a JSON request without prior state, user permissions, or time may be irreproducible.

### 3.1. Input Categories to Identify

| Input category | Examples | Test questions |
|---|---|---|
| **Payload/body** | productId, quantity, couponCode, addressId | Are required fields, types, value ranges, and cross-field rules valid? |
| **Path/query parameters** | orderId, page, sort, filter | Does the ID exist? Are pagination and filter bounds sensible? |
| **Headers/protocol** | Authorization, Content-Type, Idempotency-Key, locale | Are auth and protocol contracts honored? How are duplicate or missing headers handled? |
| **Identity and permissions** | customer, staff, admin, tenant | Does the caller have permission on that exact resource? |
| **Pre-operation state** | cart holds items, order is draft, stock available | Are preconditions genuinely satisfied? |
| **Time/context** | current timestamp, timezone, expiration date | Which clock/timezone evaluates time conditions? |
| **Dependency responses** | payment succeeded, timeout, service returned 503 | How does the SUT handle responses from external systems? |
| **Ordering and concurrency** | two near-simultaneous requests, late callbacks | Does behavior depend on order or resource contention? |
| **Configuration/environment** | feature flags, currency, region, schema version | Does output vary by config? Does test env match target version? |

### 3.2. Explicit Inputs and Implicit Inputs

**Explicit** inputs appear in the request or user actions: quantity, coupon code, order ID. **Implicit** inputs come from context: logged-in user's role, current time, region settings, database records, payment service state, or event ordering.

For example, two identical requests:

~~~json
{
  "productId": "SKU-101",
  "quantity": 2
}
~~~

can yield different results if:

- Customer A is allowed to buy while Customer B is suspended.
- Stock holds 3 units versus only 1 remaining.
- Another order already reserved stock earlier.
- A feature flag is enabled in Environment A yet disabled in Environment B.

Therefore, test cases must record **all influential implicit conditions**, not just copy the request body.

### 3.3. Equivalence Partitioning and Boundary Value Analysis

Inputs typically have valid and invalid domains. Instead of trying every value, divide into **equivalence partitions**, pick representatives, and test **boundary values** where behavior typically shifts.

Example: product quantity must be an integer from 1 to 10:

| Partition | Representative value | Expected |
|---|---:|---|
| Below minimum | 0 | Rejected per validation rule. |
| Lower boundary | 1 | Accepted if product is in stock. |
| Inside valid range | 5 | Accepted if other conditions hold. |
| Upper boundary | 10 | Accepted if policy allows. |
| Above maximum | 11 | Rejected; no order created or stock deducted. |
| Non-integer | 1.5 | Rejected or handled per defined contract. |
| Wrong type/missing | "two", null, missing field | Structured error response; no partial state created. |

Never assume every API returns 400 for every invalid input. Exact expected output follows the contract: 400, 422, or a domain error response. What matters is verifying the rule and ensuring state is not altered unintentionally.

### 3.4. Validating Input Combinations

Individually valid fields do not guarantee a valid combination:

- `quantity = 5` while stock only has 2 left.
- Valid coupon yet inapplicable to items in the cart.
- Existing address ID belonging to a different customer.
- Valid token yet lacking permission to cancel orders.
- Existing `orderId` yet order is already delivered and locked from edits.
- Placement time outside the service's operating hours.

Express business rules via decision tables or Given–When–Then examples so all parties share one interpretation.

### 3.5. Invalid Inputs Still Need Clear Expected Results

Negative testing is not just sending garbage data. Every case should specify:

1. Why is the input considered invalid?
2. At which layer must the SUT reject it?
3. What output tells the caller the reason?
4. Is state preserved unchanged?
5. Which side effects must strictly never occur?

Example for quantity 11 exceeding limit 10: system returns validation error per contract; no order is created; stock is not deducted; no `OrderCreated` event is published; payment is not called.

This checks **both the rejection output and the absence of wrong actions**.

## 4. Outputs: Observing the Contract Beyond HTTP Status

**Output** is the results the SUT provides after an operation. There are synchronous and asynchronous outputs; outputs for users and outputs for other systems.

### 4.1. Output Forms

| Output form | Examples | How to observe |
|---|---|---|
| **Synchronous response** | HTTP status, JSON, error codes, response headers | API tests, contract assertions. |
| **UI/UX** | messages, result pages, button states | Browser tests, user observation, accessibility checks. |
| **Files/documents** | PDF invoices, CSV exports, reports | Verify filename, format, content, checksum, or schema. |
| **Events/messages** | OrderCreated, PaymentRequested | Queue/event tests, consumers, schemas, correlation IDs. |
| **External notifications** | email, SMS, push notification | Sandbox, test inbox, notification provider mock, or delivery logs. |
| **Time-delayed results** | job status, polling responses, callbacks | Track state until terminal state within a justified timeout. |
| **Metrics/logs/traces** | transaction counts, errors, processing latency | Telemetry tests, structured log assertions. |

An API returning HTTP 200 does not prove success. The body may carry a domain error, the order might not be saved, or an async event might not be emitted. Conversely, HTTP 202 usually confirms acceptance for processing, not completion of work.

### 4.2. Checking Both Structure and Meaning

For JSON responses, inspect:

- Required fields, data types, formats, and values.
- Identifiers and links to the request.
- Domain status and error codes.
- Whether sensitive fields were leaked unnecessarily.
- Monetary values, currency units, precision, and rounding rules.
- No leakage of data belonging to other users/tenants.

Example:

~~~json
{
  "orderId": "ORD-T-1001",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": 450000,
  "createdAt": "2026-12-14T10:15:00Z"
}
~~~

Expected is not just "body has an `orderId` field." Verify `orderId` refers to the newly created order, `status` matches the workflow step, `currency` matches, `totalAmount` is computed from submitted items, and `createdAt` conforms to the specified clock/format.

### 4.3. Synchronous and Asynchronous Outputs

In an event-driven system:

1. Client sends order-creation request.
2. API returns 202 Accepted with `operationId`.
3. Worker processes payment and updates state.
4. Client polls or receives a callback/event for final outcome.

Tests must separate two expectations:

- **Immediately after request:** system accepted validly, returned an operation ID, and did not promise completion without evidence.
- **After processing:** final state, outputs, events, and side effects match expectations.

Never use a fixed sleep hoping a job finished. Wait for an observable condition with a reasonable timeout, bounded polling, or test-synchronized event listeners. If timeout expires, record **incomplete/blocked/inconclusive** per contract—never treat it as success.

## 5. State: What Must Hold Before and After an Operation?

**State** is system data or conditions at a point in time that affect behavior. It can reside in a database, cache, session, process memory, queue, or external service.

### 5.1. Common State Layers

| State type | Examples | What to observe |
|---|---|---|
| **Business domain state** | Draft, PendingPayment, Paid, Shipped, Cancelled | Are transitions valid and compliant with rules? |
| **Persistent data state** | Order row, order items, inventory quantity | Stored properly without loss or duplication? |
| **User/session state** | login, cart, permissions, temporary basket | Altered unexpectedly or leaked across accounts? |
| **Dependency state** | payment transaction, reservation, job status | Consistent across systems? |
| **Async processing state** | queued, processing, completed, failed | Progresses or terminates per contract? |
| **Configuration state** | feature flags, locale, schema version | Do run conditions match expectations? |

### 5.2. Comparing Pre-State and Post-State

A test should explicitly state:

- **Pre-state:** data and state before the operation.
- **Action:** operation or request executed.
- **Post-state:** data/state expected after the operation.
- **Invariant:** conditions that must hold before, during, or after the operation.

Order example:

| Observation | Before operation | After successful operation |
|---|---|---|
| Order | Does not exist | Exactly one new order with unique ID. |
| Status | None | `PENDING_PAYMENT` per illustrative workflow. |
| Stock quantity | 5 | 3 if rule deducts/commits 2 immediately here; if reserved only, observe `reserved` quantity separately. |
| Total amount | None | Matches price list and fee/promo rules. |
| Shopping cart | Contains 2 items | Retained or cleared per agreed behavior. |
| Payment transaction | None | No charge yet if order is still awaiting payment. |

This table shows one operation can mutate multiple states. **Never guess inventory or cart rules**; pull them from the test basis and specify when reservation counts as succeeded.

### 5.3. State Transitions and State Models

~~~mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> PendingPayment: Confirm order
  PendingPayment --> Paid: Payment succeeded
  PendingPayment --> PaymentReview: Timeout / unclear result
  PaymentReview --> Paid: Reconciliation succeeded
  PaymentReview --> Cancelled: Confirmed failed and expired
  Paid --> Fulfillment: Start fulfillment
  Fulfillment --> Shipped: Handed to carrier
  Shipped --> Delivered: Delivered successfully
  Draft --> Cancelled: Cancelled before confirmation
~~~

Test questions:

- Is jumping straight from Draft to Shipped allowed?
- Can a Paid order be reverted to PendingPayment by an old callback?
- Do two simultaneous cancel requests trigger two refunds?
- Is a PaymentReview order shown as paid to the customer?
- Can terminal states like Cancelled be modified, and under what conditions?

Every transition needs a **trigger**, **guard condition**, **expected state**, **output**, and **side effect**. Test both valid and invalid transitions; do not inspect states in isolation.

### 5.4. Invariants to Preserve

An invariant is a condition that must always hold within a defined scope and timeframe. Examples:

- One order ID represents only one order.
- Order total equals the sum of its components per approved calculation rules.
- Fulfillment cannot be confirmed for an ineligible order.
- One payment intent never produces two successful charges.
- Users read/modify data only within their authorized scope.
- Sold plus reserved quantities never exceed distributable stock per inventory model.

Invariants shine when expected outputs of single cases are hard to enumerate completely. Verify invariants across multi-step sequences, property-based tests, or integration tests.

### 5.5. Eventual Consistency

Distributed systems may not update all components simultaneously. For instance, an order-creation API returns success while a reporting dashboard updates a few seconds later.

Distinguish:

- **Immediate:** result must appear right away in synchronous response or state.
- **Within an allowed window:** events process and states converge.
- **Never allowed:** e.g., creating two successful charges for one intent, even if final totals appear to settle.

Eventual consistency tests must state **wait condition**, **timeout**, **valid intermediate states**, and **terminal condition**. Neither assert failure after a brief fixed sleep if a worker is slightly slower, nor wait forever hanging the test.

## 6. Side Effects: What Happens Beyond Direct Output?

**Side effects** are effects outside a call's direct return value, usually mutating state or triggering actions in other components. Side effects are not inherently bad; many are required. The question is whether they are **right, complete, singular, and timely**.

### 6.1. Common Side Effects

| Side effect | Examples | Questions to verify |
|---|---|---|
| **Data writes** | Create order, save history, audit record | Right count, relationships, and timestamps? |
| **Resource mutations** | Reserve/deduct stock, lock seats, decrement quota | Exceeds limit or deducts twice? |
| **Financial transactions** | Authorize, capture, refund | Right amount, currency, status, and count? |
| **Event emission** | OrderCreated, PaymentRequested | Right schema, IDs, and emitted only when conditions met? |
| **Notifications** | Email, SMS, push, webhook | Right recipients, content, count, and timing? |
| **Background jobs** | Generate invoice, build report, sync | Job created, processed, and outcome saved? |
| **Audit/telemetry** | Change history, trace logs | Sufficient trail without leaking sensitive data? |
| **Calls to external systems** | Warehouse, shipping, CRM APIs | Right request sent and results/errors handled? |

### 6.2. Expected Side Effects vs. Forbidden Side Effects

For a new order awaiting payment:

| Effect | Expected | To avoid |
|---|---|---|
| Save order | Create exactly one order in pending-payment state | Creating two orders on client retry. |
| Inventory | Reserve or update per approved rule | Deducting stock twice or going negative. |
| Payment | Create payment request per contract | Capturing money before confirmation. |
| Notification | May send **order received** email if business requires | Sending **payment confirmed** email while still pending. |
| Event | Emit appropriate event like OrderCreated | Emitting false PaymentSucceeded or uncontrolled duplicates. |
| Audit | Record actor, action, time, correlation | Logging tokens, passwords, or sensitive card data. |

**Testing negative side effects** is as important as positive ones. When a request is rejected for insufficient permission, prove no record changed, no event fired, no email sent, and no unauthorized payment call ran.

### 6.3. Idempotency – Avoiding Duplicate Side Effects on Retry

A client may resend a request when it misses a response. Treating each attempt as a new intent can create duplicate orders or charges.

A contract-compliant idempotency mechanism recognizes the same intent consistently. Tests should check:

- Same key and same payload: returns consistent result or state without duplicate side effects.
- Same key but different payload: handles per contract, usually rejecting as conflict or clear error.
- Different keys: treated as distinct intents; never silently merged.
- Concurrent duplicate requests: no race condition causing duplicate side effects.
- Retry after timeout: distinguishes client missing a response from server never executing.

Never assume all APIs share the same header name or idempotency rule. Read the actual contract.

### 6.4. Transactions and Rollbacks Cannot Undo External Side Effects

A database transaction rolls back changes within that transaction, yet cannot unsend an email or un-capture a charge already executed in an external system. Distributed systems require mechanisms like **outbox**, **saga**, compensating actions, or reconciliation depending on design.

When testing mid-operation failures, ask:

- Which internal states rolled back?
- Which external side effects already occurred?
- Is there a compensating action or recovery process?
- Are intermediate states observable and recoverable?
- Do users receive accurate notification about uncertain outcomes?

Example: order is saved, payment times out, yet a "payment succeeded" email still goes out. Even if the API returns an error, the system produced a wrong side effect requiring investigation.

## 7. Combining All Four Dimensions in One Observation Model

Use the frame:

**Given (pre-state + context) – When (input/action) – Then (output + post-state + side effects).**

| Component | Question | Example |
|---|---|---|
| **Given** | Before action, what data, permissions, state, config exist? | Customer A logged in; cart has 2 items; stock 5; valid coupon. |
| **When** | What input is sent / action performed? | POST create order with 2 items and coupon. |
| **Then – Output** | What are direct and async responses? | Returns orderId, status PENDING_PAYMENT, accurate total. |
| **Then – State** | What data was saved/changed? | One new order; right items; stock reserved per rule. |
| **Then – Side effects** | What did other systems receive? | One PaymentRequested; order-received email if required; no capture. |

A good test case separates assertions across dimensions so failures pinpoint **wrong output, wrong state, or wrong side effect**.

### 7.1. Full Test Case Template

~~~text
ID: ORDER-CREATE-VALID-01
Objective: Create a valid order and observe all outcomes
Test basis: Acceptance criteria ORD-AC-01; Order API contract v2

PRE-STATE / CONTEXT:
  Customer C-TEST-01 is active and authorized to order
  SKU-101 has 5 units in stock, business-approved price
  Test cart holds SKU-101, quantity = 2
  Valid coupon per test conditions
  Payment provider in sandbox; notification sink is test mailbox

INPUT / ACTION:
  POST /orders with valid cart and address data
  Send unique request ID; use no real transactions

EXPECTED OUTPUT:
  HTTP status and body per API contract
  Unique orderId; status = PENDING_PAYMENT
  Correct total and currency; no sensitive fields exposed

EXPECTED POST-STATE:
  One new order and exactly two order items
  Order status awaiting payment
  Inventory/reservation updated per approved rules

EXPECTED SIDE EFFECTS:
  One OrderCreated event or contract equivalent
  One PaymentRequested call if workflow requires
  Order-received confirmation email to right recipient if specified
  No PaymentCaptured before payment confirmation

EVIDENCE:
  Response; orderId; DB/API readback; event trace; sandbox record
  Notification sink; correlation ID; timestamp

CLEANUP:
  Cancel test order per sandbox procedure; release reservations
  Clean up test data and verify no real transactions/notifications remain
~~~

Details such as deducting vs. reserving stock, event timing, and emails must match the **specific system's test basis**. Never turn example details into default rules for every store.

## 8. Negative Test Cases: Checking More Than Error Output

A properly rejected request must not cause unintended mutations. Suppose Customer A tries to view Customer B's order.

| Dimension | Expected |
|---|---|
| Input | Customer A's token, `orderId` belonging to Customer B. |
| Output | Rejected per contract, without revealing order contents or confirming existence beyond policy. |
| State | B's order unchanged; no business-significant access record created outside rules. |
| Side effect | No fulfillment triggered, no notification to B, no payment calls. Security audit event may still be logged per policy. |

Subtle point: **"No side effect" does not mean zero logging**. A security audit event may be a required side effect. Distinguish forbidden business side effects from required control trails.

### 8.1. Illustrative Decision Table

| Caller | Caller owns order? | Order exists? | Expected output | Business state | Side effect |
|---|---|---|---|---|---|
| A | Yes | Yes | Return allowed data | Unchanged | Read audit if required |
| A | No | Yes | Reject per policy | Unchanged | No business notifications; security audit if required |
| A | No | No | Respond per anti-enumeration policy | Unchanged | No data leaked |
| Authorized support staff | Within granted scope | Yes | Return permitted fields | Unchanged | Log actor/action audit |
| Unauthorized staff | Any | Yes | Reject | Unchanged | Security audit per policy |

Never guess between 403 and 404 when policy is silent; some systems return identical responses to prevent resource enumeration. Expected results must come from approved contracts and security requirements.

## 9. Observing Inputs, Outputs, State, and Side Effects Across Test Levels

| Level | Inputs typically tested | Outputs typically tested | State typically tested | Side effects typically tested |
|---|---|---|---|---|
| **Unit test** | Function args, nulls, boundaries, enums | Return values, exceptions/domain results | Usually in-object state or no external state | Mocks/spies verifying dependency calls when part of unit contract |
| **Component test** | Requests into a component | Component API responses or events | Local DB/cache or fake repository | Outbound dependency calls via mocks/contracts |
| **Integration test** | Cross-service requests, messages, DB | Real responses/events | Persisted data and consistency | Messages, transactions, callbacks, test service calls |
| **System/E2E test** | User actions across a journey | UI and cross-system responses | Orders, carts, accounts, workflow states | Payment sandbox, email sink, inventory, events |
| **Acceptance test** | Tasks in realistic usage context | Outputs users understand and accept | States satisfying business workflow | Support steps, reconciliation, notifications, handoffs |
| **Performance/reliability test** | Load, concurrency, network faults, timeouts | Latency, throughput, error responses | Queue depth, backlog, state consistency | Background jobs, retries, circuit breakers, recovery |
| **Security test** | Identities, tokens, permissions, malformed payloads | Allow/deny per policy, zero data leaks | No unauthorized changes | Audits, alerts, protected actions never invoked |

You do not need the same tool for every dimension. Unit tests verify outputs and in-memory state; integration tests verify persisted data; E2E tests verify journeys and notification sinks. **Pick the test level where the contract needs proving.**

## 10. Preparing Data and Environments for Trustworthy Observation

### 10.1. Data Must Capture Input State

A solid test dataset specifies:

- Unique IDs to prevent collisions across runs.
- Entity relationships (customer–cart–order–item–payment).
- Pre-operation state and how that state was created.
- Time/clock and timezone.
- Currency units, locale, precision, and rounding rules.
- Permissions and tenant.
- Setup, reset, and cleanup procedures.
- Reproducible data containing no unnecessary real personal info.

For example, testing a paid-order state requires creating a payment transaction in a valid state linked properly to order and customer. Simply updating a `status = PAID` column via SQL can skip invariants or events the real system expects. If the goal is testing migrations or legacy data, direct seeding may fit, provided scope is stated.

### 10.2. Environments Determine What Can Be Observed

- **Unit:** no network or external service dependencies unless needed.
- **Integration:** schemas, API versions, and dependencies must match.
- **E2E/UAT:** configs, devices, browsers, data, and permissions must represent the conclusion scope.
- **Performance:** load, infrastructure, resources, and generators must be documented.
- **Security:** use authorized test accounts/roles and permitted privileges.

Never use production to create real transactions, send bulk SMS/emails, or affect customer data without proper approval and controls. Prefer sandboxes, mocks/doubles, synthetic data, and test mailboxes.

### 10.3. Cleanup Must Also Be Verified

A test may pass yet leave orders, reservations, jobs, or notifications that break later tests. Cleanup is part of test independence:

1. Track all test resources created.
2. Cancel/release via authorized APIs or workflows.
3. Verify state is clean.
4. Check external side effects that may have fired irreversibly.
5. If cleanup fails, log separately and avoid reusing dirty data.

## 11. Observing Asynchronous and Distributed Systems

### 11.1. Use Correlation IDs to Connect Traces

One action can produce requests, DB writes, events, worker jobs, and notifications. Without a correlation ID, proving which request caused a side effect is hard.

Illustrative trace:

~~~text
requestId = REQ-TEST-001
  API received
  -> order created: ORD-TEST-001
  -> event published: OrderCreated
  -> payment request created: PAY-TEST-001
  -> callback received: PaymentSucceeded
  -> order state changed: PENDING_PAYMENT -> PAID
  -> receipt notification queued: MSG-TEST-001
~~~

Steps may occur at different moments; tests should verify **linking to the same operation**, valid ordering, and final state. Never demand log lines appear in strict order if a distributed system does not guarantee log ordering; rely on timestamps, traces/spans, and event contracts.

### 11.2. Checking Events and Messages

For an event like `OrderCreated`, check:

- Are schema and version right?
- Do order ID, customer ID, and correlation ID match the request?
- Is the event emitted only after the commit condition per design?
- Can events be redelivered? How do consumers handle duplicates?
- When a consumer fails, how are messages retried or dead-lettered?
- Are business side effects applied once even under at-least-once delivery?

A message broker may deliver a message multiple times. Brokers do not always guarantee exactly-once delivery; what matters is whether consumers and business logic handle duplicates safely per contract.

### 11.3. Checking Timing and Eventual Consistency

Avoid infinite waits or fixed sleeps. Example strategy:

- Send request and receive operation ID.
- Poll status at short bounded intervals.
- Stop when reaching a terminal state or hitting the deadline.
- Record convergence time and final state.
- On timeout, preserve intermediate states and traces for investigation.

Expected results must state **agreed SLOs or wait limits** if completion time is a requirement. Never invent a few-second threshold merely for test-runner convenience.

## 12. Writing Assertions Across All Four Dimensions

### 12.1. Output Assertions

Assert response against contract, not status code alone:

~~~ts
expect(response.status).toBe(202);
expect(response.body.operationId).toBeTruthy();
expect(response.body.status).toBe("PENDING_PAYMENT");
expect(response.body.totalAmount).toBe(450000);
expect(response.body.currency).toBe("VND");
~~~

These expected values apply only if the API contract defines async acceptance with that status. If the contract returns 201 and `PENDING_FULFILLMENT`, tests must match the real basis.

### 12.2. State Assertions

~~~ts
const order = await orderRepository.findById(response.body.orderId);

expect(order).not.toBeNull();
expect(order.status).toBe("PENDING_PAYMENT");
expect(order.totalAmount).toBe(450000);
expect(order.items).toHaveLength(1);
expect(order.items[0].quantity).toBe(2);
~~~

Read state via **APIs/read models or repositories fitting the test boundary**. Black-box tests do not always need internal DB access; if using DB readback, recognize that it verifies persistence rather than response alone.

### 12.3. Side Effect Assertions

~~~ts
expect(paymentSandbox.requestsFor("ORD-TEST-001")).toHaveLength(1);
expect(eventSink.count("OrderCreated", "ORD-TEST-001")).toBe(1);
expect(notificationSink.count("OrderConfirmed", "ORD-TEST-001")).toBe(0);
~~~

This is illustrative pseudocode, not a specific library. Distinguish a **payment request** from a **money capture**, and an order-received email from a payment-confirmed email. Verify exact effect type and state.

### 12.4. Negative Assertions and Observation Windows

Asserting "no event occurred" needs an **observation window or completion condition**. If a worker has not run yet, not seeing an event immediately does not prove it will never fire.

For rejected requests: after the rejection response, verify DB state is unchanged and within the agreed window/condition no `PaymentRequested` appears. Checking queues/outboxes or dependency spies in component tests gives clearer evidence.

## 13. Common Mistakes When Observing Only One Part

| Incomplete check | Failures easily missed | How to complement |
|---|---|---|
| Checking only HTTP 200 | Wrong body, unsaved state, failed side effects | Check body, persistence, events, and final state. |
| Checking only UI success message | Backend rollback, duplicate order, unconfirmed payment | Read back via API/DB/sandbox and verify workflow. |
| Checking only DB row exists | Wrong response, missing event, missing notification | Check outputs and side effects. |
| Checking only event exists | Duplicate events, wrong payload, emitted before commit | Check count, schema, correlation, and emission condition. |
| Checking only final state | Wrong intermediate transitions or premature side effects | Check transitions, audits, events, and invariants. |
| Checking only happy paths | Bad inputs still create records or trigger payment | Check negative paths and assert zero unintended side effects. |
| Reusing product function for expected | Implementation bug repeats in oracle | Independent expected results from test basis or approved examples. |
| Fixed sleep | Flaky tests and false async conclusions | Wait on observable conditions with deadlines and traces. |
| Shared data without cleanup | Subsequent tests polluted, false failures | Isolated data, deterministic setup/teardown. |
| Inspecting every internal in E2E | Brittle tests coupled to architecture | Pick right boundaries; use unit/component/integration for internals. |

## 14. Practice Exercise: Identifying All Four Dimensions for Refunds

### Scenario

A ticketing app lets customers request refunds for paid orders. Illustrative rules:

- Only paid orders within the refund window may submit a refund request.
- Submitting a request does not mean money has been refunded.
- When the partner confirms completion, the system updates transaction and ticket statuses per workflow.
- When the partner times out, state must stay pending verification/reconciliation; never report refunded without confirmation.
- Support staff may look up refunds, whereas other customers may not view refund info.

### 14.1. Tasks

1. List explicit inputs and implicit context for requesting a refund.
2. Describe outputs for valid, ineligible, and timeout cases.
3. Describe pre/post states for at least two scenarios.
4. List expected side effects and forbidden side effects.
5. Write a test case for timeout, including observable evidence.
6. Explain how to test that retrying a request does not create two refund requests for the same intent.
7. Identify which roles must help confirm expected results.

### 14.2. Suggested Solution

**Explicit inputs:** `orderId`, `refundReason`, `amount` if API permits, request ID/idempotency key per contract. **Context:** customer identity, order ownership, payment status, refund window, currency, clock, partner config, and service health.

**Outputs:**

- Valid: returns refund request ID and status like `REFUND_PENDING` or `REQUEST_ACCEPTED` per contract; does not claim funds returned.
- Ineligible: clear domain error, zero data leaks; no valid refund request created.
- Timeout: response/status reflects indeterminate or processing; provides lookup mechanism per contract.

**State:**

- Before: order `PAID`, payment capture succeeded, no refund yet.
- After acceptance: exactly one refund request in pending state; payment must not mark refunded before confirmation.
- After timeout: preserves reconcilable state; does not auto-transition to completed.
- After completion callback: records completed refund state and updates tickets per rules.

**Expected side effects:** audit record created, refund-requested event emitted if design specifies, partner called in sandbox, "request received" notification sent to right recipient. **Forbidden side effects:** new capture, double refund, sending "refund completed" notice prematurely, exposing data to other customers.

**Timeout test:** create a paid test order, submit refund request, drop sandbox response; check output, refund state, payment state, events, traces, and notification sink. Then query/reconcile to verify final state is not falsely confirmed.

**Retry:** resend the same intent per contract with the same identifier key; verify refund request count, outbound partner call count, and completed refund count. Test concurrent requests too if risk is significant.

**Roles:** BA/business/finance confirm refund rules; PO confirms needs and scope; QA designs evidence; developer/partner confirms contract; ops confirms reconciliation capability; security confirms access controls; support confirms lookup capability.

### Self-Check Questions

1. Why is a request body not the entire input of a test case?
2. Does HTTP 202 prove an asynchronous task finished?
3. Distinguish output from state in the order-creation example.
4. Which side effects need checking when a request is rejected?
5. Why does "seeing no event" right after a response not prove no event was emitted?
6. How does an invariant differ from a single test case's expected result?
7. When testing retries, why observe both state and side effects?
8. Can a database rollback unsend an email or reverse a captured payment?
9. When should you mock an external service versus run integration tests against a sandbox?
10. If UI shows success yet the database has no order, what evidence should you gather?

**Answer pointers:** (1) Inputs also include permissions, prior state, time, config, and dependency responses. (2) No; usually only confirms acceptance—verify final state. (3) Output is the response; state is system data/status after the action. (4) No records created, no stock changes, no unauthorized payment or business events; security audits may still be required. (5) Async processing has delay; an observation window/terminal condition is needed. (6) Invariants hold across many states/actions; expected describes one specific scenario. (7) Output may look fine while records or side effects duplicated. (8) No, external side effects require compensation/reconciliation. (9) Mock for isolated logic; sandbox to verify real contracts and integration. (10) Requests/responses, traces, logs, DB readback, events/outbox, and version/config.

## 15. Four-Dimension Test Case Design Checklist

- [ ] Defined **SUT and test boundary** clearly?
- [ ] Recorded test basis, conditions, and independent expected sources?
- [ ] Inputs include payload, identity/role, pre-state, time, config, and relevant dependencies?
- [ ] Selected equivalence partitions, boundaries, and risky input combinations?
- [ ] Outputs include responses, UI, error codes, events, or needed async results?
- [ ] Checked pre/post states, transitions, and invariants?
- [ ] Listed expected side effects **and forbidden side effects**?
- [ ] Verified counts, ordering, recipients, amounts, and correlation where relevant?
- [ ] For retries/concurrency, distinguished same intent from new intent?
- [ ] For negative tests, verified state did not mutate unintentionally?
- [ ] Data, environment, and sandbox are safe, reproducible, and isolated?
- [ ] Assertions distinguish wrong output, wrong state, and wrong side effect?
- [ ] Traceable evidence collected and test data cleaned up?
- [ ] Specified timeouts/terminal conditions for async processing?
- [ ] Documented residual risks and untested scope?

---

**Remember:** A software operation does not produce only a response. To verify thoroughly, define **inputs and context**, check **outputs**, compare **pre/post states and invariants**, and verify **allowed and forbidden side effects**. When these four dimensions connect to a test basis, test oracle, and traceable evidence, test cases reflect real system behavior and reduce the risk of missing bugs hidden behind a "Success" banner.
