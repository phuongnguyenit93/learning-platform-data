# Data for Pre-Existing States and Action Sequences

> **Test Data** — A lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. Many tests do not start from an empty system. They require an account with prior history, an order in a specific state, reserved inventory, an expired login session, or an event sequence that has already occurred. Test data must therefore capture both the **initial state** and the **action sequence that creates or alters that state**. This lesson guides designing, creating, managing, reproducing, and cleaning up data for stateful and ordered-action scenarios.

## Learning Objectives

After this lesson, you can:

1. Explain why test data must represent initial state, history, and action ordering.
2. Distinguish static data, fixtures, scenario-generated data, and runtime data produced during execution.
3. Describe the state of an entity under test via attributes, relationships, and related conditions.
4. Design data for a pre-existing state without manually executing a long sequence on every test run.
5. Identify action sequences, events, timestamps, and intermediate results to verify.
6. Prepare data for success, failure, cancellation, retry, and concurrent execution flows.
7. Manage uniqueness, consistency, reproducibility, and data lifecycle.
8. Choose among seed data, fixtures, factories, API setup, database setup, and UI actions based on test objectives.
9. Handle cleanup, reset, data isolation, and risks when multiple tests share state.
10. Document data and action sequences clearly enough for others to reproduce outcomes.

## 1. Opening Scenario: Testing Cancellation of a Delivered Order

An e-commerce application has an order cancellation feature. A tester creates a new account, logs in, and opens the orders page. The list is empty, so cancelling an order cannot be tested.

To test, the tester needs a pre-existing order. Yet creating any order is not enough. If the order is awaiting payment, cancellation rules may differ from those for a delivered order. The team must determine the appropriate initial state and history.

For example, one case to test:

1. The order has been paid.
2. The warehouse confirmed the items.
3. The order was handed over to the carrier.
4. Delivery status transitioned to Delivered.
5. The user submits a cancellation request.
6. The system rejects the request per business rules.

If the tester merely creates an order record and directly edits the status field to Delivered, the data may lack transaction history, shipment records, timestamps, or required relationships. The UI might display Delivered, yet the cancellation service may rely on other records and yield an unrepresentative result.

Here is the key point: **the visible state of an entity and the action history that produced that state are not always interchangeable.**

To test reliably, the team must know:

- What is the required initial state?
- Which attributes and relationships must remain consistent?
- What action sequence produces that state?
- Can the state be seeded directly, or must it flow through the business workflow?
- Can the data be recreated, run repeatedly, and cleaned up safely?

## 2. What Are Pre-Existing States and Action Sequences?

### 2.1. Pre-Existing State

A **pre-existing state** is the state of the system or entity under test that already exists before the test case executes its primary step.

Examples:

- An account with a verified email.
- A logged-in user holding a valid session.
- An account locked after repeated failed attempts.
- A shopping cart already containing three items.
- An order awaiting payment.
- A delivered order.
- A product with only one unit left in stock.
- An expired discount code.
- An approved application.
- An expired contract.
- A transaction awaiting reconciliation.

This state may be established by a prior test case, seed data, fixtures, API setup, business workflows, or an auxiliary system.

### 2.2. Action Sequence

An **action sequence** is an ordered series of actions or events that can alter an entity's state or produce observable results.

Examples:

- Create account → verify email → log in.
- Add product → apply code → place order → pay.
- Send request → timeout → retry → receive callback.
- Create order → reserve stock → confirm payment → hand over for shipping.
- Enter wrong password multiple times → account locks → request unlock.
- Create session → expire → send request → receive re-login prompt.

An action sequence may involve user actions, API requests, asynchronous events, external service responses, or administrator operations.

### 2.3. Relationship Between State and Action Sequence

State can be viewed as the result of preceding events. Conceptually:

~~~text
Initial state
    + sequence of actions / events
    + state transition rules
    = resulting state
~~~

Account example:

~~~mermaid
stateDiagram-v2
    [*] --> PendingVerification
    PendingVerification --> Active: Verify email
    Active --> Locked: Exceed failed login limit
    Locked --> Active: Unlock per policy
    Active --> Disabled: Admin disables
~~~

If the goal is to test behavior when an account is locked, the test needs the `Locked` state before attempting login. That state can be reached via a sequence of wrong-password attempts or via a controlled fixture. The choice depends on what the test needs to prove.

### 2.4. State Is More Than a Single Field

An order may have `status = SHIPPED`, yet its full business state may still depend on:

- Payment records.
- Line-item details.
- Reserved or deducted stock quantities.
- Shipment records.
- Timestamps.
- Who or which service performed the transition.
- Event history.
- Relationships to customer and address.

Updating only one field can leave data inconsistent. Tests might fail due to a broken fixture or pass falsely if code inspects only that single field. Understand the entity and its related data invariants.

## 3. Distinguishing Data Types Used in Stateful Scenarios

| Data Type | Meaning | Example |
| --- | --- | --- |
| Static data | Slowly changing background data shared under control | Product catalog, currencies, test tax settings |
| Seed data | Data loaded into the environment to create baseline state | Sample accounts, products, roles, store configs |
| Fixture | Dataset and state prepared for a test or test group | Paid order with line items and transaction |
| Factory / data builder | Mechanism to generate parameterized data | Create an `ACTIVE` account or an order with a given amount |
| Scenario data | Data tailored to a specific scenario and action sequence | Active coupon, eligible cart, and sandbox payment |
| Runtime data | Data generated while the test executes | Order ID, test session token, transaction code |
| Historical data | Prior history needed to reproduce a state | Login history, payment events, delivery attempts |
| Reference data | Lookup data used to evaluate rules | Country codes, statuses, account types |

These categories can be combined. A fixture may rely on seed data, invoke factories to create isolated entities, and produce runtime data during execution.

### 3.1. A Fixture Is More Than a Set of Records

A quality fixture must define:

- Which objects are created.
- Which attributes hold specific values.
- Relationships across objects.
- Required states and history.
- Timestamps or cutoffs.
- How the test accesses the data.
- How data is cleaned up afterward.

For example, a "delivered order" fixture may include a test customer, order, line items, paid transaction, parcel, tracking code, and state-transition events. Missing a required relation can render the fixture invalid.

### 3.2. Factories and Builders Help Create Variants

Instead of copying a large dataset for every test, factories or builders create objects with the required attributes.

Illustrative example:

~~~text
createCustomer(status = ACTIVE)
createOrder(customer = customer, status = PAID)
createShipment(order = order, status = DELIVERED)
~~~

This is pseudocode illustrating a data-creation API, not syntax of any specific framework. Factories should assign valid defaults, permit overriding fields under test, and avoid creating obscure hidden data.

## 4. Describing Initial State Accurately

### 4.1. Identify the Entity and State Owner

Before preparing data, identify:

- Primary entity: account, order, transaction, profile, or session.
- Owner: which user, organization, store, or tenant.
- Related entities: line items, payments, shipments, permissions, or history.
- Current state and dependent states.
- Invariants that must always hold.

For example, an order belonging to customer A must have valid line items, a total matching item details, a payment linked to that order, and a corresponding shipment record if the status is Delivered.

### 4.2. Identify Required Attributes

Attributes can be grouped into:

- **Identity:** unique ID, reference code.
- **State:** current business state.
- **Ownership:** owner or tenant.
- **Relationship:** links to other entities.
- **Time:** `created_at`, `updated_at`, `expires_at`, or event time.
- **Quantity/value:** counts, amounts, limits.
- **Version:** data version, schema, or optimistic lock.
- **History:** event or change log.
- **Access:** relevant roles and permissions.

You do not need to populate every attribute if it does not affect the test. However, identify every attribute the system inspects to decide behavior.

### 4.3. Identify Data Invariants

An invariant is a condition that must hold for data in a valid state.

Examples:

- Order total equals line items plus fees minus discounts per rules.
- A `PAID` transaction must have a valid payment reference.
- A `DELIVERED` order must have matching delivery information.
- A `LOCKED` account must carry lock status and reason per policy.
- An expired session must not grant access to protected resources.
- A processed idempotency key must not create a new transaction when the request is resent under the same contract.

If a fixture violates an invariant, the test may be exercising a state impossible in real production. Before execution, verify background data is either valid or intentionally invalid per the test objective.

### 4.4. Valid States vs. Abnormal States

Not all test states need to be valid. You may need:

- Valid states to test normal flows.
- Boundary states to test transition conditions.
- Intentionally inconsistent states to verify detection and recovery.
- Interrupted states mid-way between two steps.
- Legacy states after upgrades or migrations.

When creating abnormal data, document why that state exists and which behavior the test verifies. Never accidentally use broken data in a test meant for normal flows.

## 5. Choosing How to Create Pre-Existing States

There are several ways to prepare state. No single method suits every testing level.

### 5.1. Creating via User Interface

The tester executes steps like a real user to reach the state.

**Suitable when:**

- The objective covers the user journey.
- You need to confirm earlier steps work properly.
- End-to-end or acceptance testing.
- State can be reached only via a controlled business workflow.

**Advantages:**

- Exercises the real flow.
- Can uncover defects in prerequisite steps.
- Easy to relate to user behavior.

**Limitations:**

- Time-consuming.
- Coupled to UI and environment stability.
- Makes tests long and prone to flakiness.
- Difficult to produce rare or very old historical states.

If the objective is solely to test cancelling a delivered order, rebuilding the entire history via the UI on every run is unnecessary. A verified fixture can save time.

### 5.2. Creating via API or Setup Service

A test-support API or setup service creates required objects and states.

**Suitable when:**

- Fast and repeatable data creation is needed.
- Controlled internal APIs are available.
- You want to avoid UI coupling prior to the main test.
- Many data variants are required.

Distinguish public product APIs from test-support APIs. Setup APIs must never accidentally become shortcuts bypassing security rules in production. Permissions and availability must be restricted to appropriate environments.

### 5.3. Seeding or Fixtures via Database

Data can be loaded directly via migration seeds, fixture scripts, or test data management tools.

**Suitable when:**

- Historical states or large data volumes are required.
- State must exist before the test starts.
- Testing focuses on a behavior occurring after that state.
- Stable repeatable data is needed in an isolated environment.

**Risks:**

- Bypasses state-creation business logic.
- Can create inconsistent records.
- Couples to internal schema.
- Breaks when schemas evolve.
- Can distort audit trails or triggers.

Use this approach only with team-approved mechanisms, clear schema knowledge, and integrity checks. Avoid directly editing production databases or real user data.

### 5.4. Using Factories or Data Builders

Factories encapsulate valid data-creation rules and produce common states.

Example:

~~~text
customer = CustomerFactory.active()
order = OrderFactory.paid(customer)
shipment = ShipmentFactory.delivered(order)
~~~

This keeps tests readable and data consistent. Ensure factories do not hide too much behavior or create unintended relationships. Key values should remain explicit in the test or factory name.

### 5.5. Creating State via Action Sequences

If the objective is to verify state transitions or event history, execute the real action sequence.

Example:

~~~text
Create order
  -> sandbox payment
  -> confirm payment
  -> create shipment
  -> update delivery
  -> confirm delivered
  -> attempt cancel request
~~~

This supplies evidence for the transitions themselves. However, if a test only needs to start in the Delivered state, create a valid fixture and keep a separate test to verify the transition sequence.

### 5.6. Combining Multiple Methods

A common strategy:

1. Seed shared baseline data and configuration.
2. Use factories to create test-specific entities.
3. Use API setup to establish pre-existing states.
4. Execute core steps via UI or API depending on objective.
5. Verify outcomes and clean up data.

Combining methods balances speed, representativeness, and reproducibility.

## 6. Designing Action Sequences by Test Objective

### 6.1. Define Start and End Points

An action sequence should specify:

- Starting state.
- Ordered events or actions.
- Conditions between steps.
- Expected result after each key step.
- Ending state.
- Side effects and related data.
- Stopping conditions or alternate branches.

Order placement example:

| Step | Action | Expected State |
| --- | --- | --- |
| 1 | Create cart | `CART_OPEN` |
| 2 | Add items | `CART_WITH_ITEMS` |
| 3 | Confirm address | `ADDRESS_CONFIRMED` |
| 4 | Create order | `PENDING_PAYMENT` |
| 5 | Payment succeeds | `PAID` |
| 6 | Warehouse confirms | `PROCESSING` |
| 7 | Handed to carrier | `SHIPPED` |
| 8 | Confirm delivery | `DELIVERED` |

A test case may stop at Step 5 if the objective is verifying payment. Not every test needs to run to the end of the chain.

### 6.2. Distinguish Actions from Events

An action is usually an operation requested by an actor, such as a user clicking Pay. An event is something that happens within the system, such as `PaymentAuthorized` or `ShipmentDelivered`.

One action may emit one or multiple events. Events may arrive late, repeat, or arrive out of order. Tests must clarify whether they are checking the outgoing action, the incoming event, or the final outcome.

### 6.3. Record Ordering and Timestamps

Some rules depend on time:

- Coupon expiration.
- Login session expiration.
- Payment deadlines.
- Stock hold duration.
- Notification SLAs.
- Callback ordering.
- Contract start and end dates.

Time data should explicitly state timezone, clock source, and relative offsets. Where possible, use simulated clocks or controlled time in tests instead of waiting on wall-clock time. Never assume client and server clocks always agree.

### 6.4. Inspect Intermediate Outcomes

Do not check only the final state. An action sequence can end in the right final state even after intermediate steps went wrong and masked a bug.

Payment example:

1. Request is sent.
2. System records `PROCESSING`.
3. Gateway returns success.
4. Backend updates to `PAID`.
5. Order is permitted to proceed to fulfillment.

Determine which intermediate steps must be observed to catch premature recording, duplicate sends, or out-of-order updates.

## 7. Data for Success, Failure, and Recovery Sequences

### 7.1. Success Flow

Data must satisfy conditions at every step:

- Active account.
- In-stock product.
- Valid discount code.
- Complete shipping address.
- Sandbox accepts payment.
- Shipping service responds validly.

The success flow acts as a baseline for comparing error flows.

### 7.2. Failure Flows

State or data can be arranged to force a step to fail:

- Insufficient account permissions.
- Out-of-stock product.
- Expired discount code.
- Payment declined.
- External service timeout.
- Callback with invalid signature.
- Expired session.
- Unsupported address.

During design, identify at which step failure occurs, how prior state should be preserved, and which side effects must not happen.

### 7.3. Cancellation and Compensation Flows

A workflow may require cancellation or compensation after partial execution.

Examples:

- Hold stock → payment fails → release stock.
- Create transaction → request cancelled → do not create paid order.
- Create order → find undeliverable → cancel order and refund per policy.
- Update one service successfully → next service fails → execute compensating action.

Data must allow inspecting states before, during, and after compensation. Checking only a "cancelled" notification can miss unreleased inventory or unreversed transactions.

### 7.4. Retry Flows

To test retries, clarify:

- How far was the first request processed?
- Did the timeout happen before or after the service produced side effects?
- Does the second request share the same idempotency key?
- Does the system return the prior result or create a new operation?
- Is there a retry count limit or backoff interval?
- What are the final state and count of side effects?

A good retry test inspects transaction counts, order counts, or notification counts—not just the HTTP response.

### 7.5. Asynchronous and Callback Flows

With message queues or callbacks:

- Events may arrive late.
- Events may be delivered repeatedly.
- Ordering may differ from expectations.
- Consumers may partially process and then fail.
- Messages may be routed to a dead-letter queue.
- An older event may arrive after a newer state.

Test data needs event IDs, timestamps, versions, and prior states to verify duplicate handling, ordering, and recovery.

## 8. Test Case Examples with Pre-Existing State

### 8.1. Testing Cancellation of a Delivered Order

Assume the product owner confirmed this policy: orders in `DELIVERED` status cannot be cancelled directly; users must go through a separate return workflow.

| Field | Content |
| --- | --- |
| ID | ORDER-CANCEL-DELIVERED-01 |
| Objective | Verify cancellation request is rejected for a delivered order |
| Basis | ORDER-CANCEL-REQ-04 |
| Preconditions | Customer A owns order `ORD-TEST-001`; order has valid payment and shipment; status `DELIVERED` |
| Data | Test order with at least one line item; `PAID` transaction; `DELIVERED` shipment |
| Step 1 | Log in as Customer A |
| Expected 1 | User sees only orders belonging to account A |
| Step 2 | Open order `ORD-TEST-001` |
| Expected 2 | Order details display status Delivered |
| Step 3 | Submit order cancellation request |
| Expected 3 | System rejects cancellation per policy; order status unchanged; no refund created |
| Cleanup | Keep baseline fixture or delete all related data per procedure |
| Evidence | Order ID, before/after state, response, and sanitized audit event |

If a test also needs to verify the transition chain up to `DELIVERED`, write a separate test executing the payment and shipping steps. The current test focuses on cancellation behavior given the pre-existing state.

### 8.2. Testing a Locked Account

| Field | Content |
| --- | --- |
| ID | AUTH-LOCK-02 |
| Objective | Verify a `LOCKED` account cannot establish a login session |
| Preconditions | Test account exists, status `LOCKED`, no active valid session |
| Data | Test username; valid password managed in test secret store |
| Step | Open login page, enter valid credentials, and submit |
| Expected | Login rejected per policy; no session created; event logged appropriately |
| Cleanup | Reset account status per fixture; revoke tokens/sessions if any |

There are two ways to prepare the `LOCKED` state:

- Execute wrong-password attempts until reaching the lock threshold. This also verifies the account-locking mechanism.
- Create a `LOCKED` account fixture. This focuses on login behavior once already locked.

If the goal is to test the account-locking feature itself, using a `LOCKED` fixture bypasses the exact behavior under verification. If the goal is solely testing login against a locked account, a fixture may be more suitable.

## 9. Data for Action Ordering and State Transitions

### 9.1. Same Actions, Different Order

Two sequences with the same set of actions in different orders can produce different outcomes:

- Apply discount code → modify cart.
- Modify cart → apply discount code.

If the system does not re-evaluate eligibility after the cart changes, the two sequences can yield inconsistent totals.

Similarly:

- Submit payment → cancel order.
- Cancel order → submit payment.

The team must specify which sequence is valid, which must be rejected, and the expected final state.

### 9.2. Designing Data Around States and Events

An event table helps describe history:

| Event ID | Entity | Event | Timestamp | Resulting State |
| --- | --- | --- | --- | --- |
| EVT-01 | ORD-01 | `OrderCreated` | 09:00:00 | `PENDING_PAYMENT` |
| EVT-02 | ORD-01 | `PaymentAuthorized` | 09:00:05 | `PAID` |
| EVT-03 | ORD-01 | `StockReserved` | 09:00:06 | `PROCESSING` |
| EVT-04 | ORD-01 | `ShipmentDispatched` | 11:30:00 | `SHIPPED` |
| EVT-05 | ORD-01 | `DeliveryConfirmed` | 15:45:00 | `DELIVERED` |

Timestamps and event names are illustrative only. In real projects, use confirmed event schemas and rules.

### 9.3. Testing Duplicate and Out-of-Order Events

Datasets can be prepared for:

- Same event ID delivered twice.
- Older event arriving after a newer event.
- Missing intermediate event.
- Event carrying a timestamp earlier than the recorded state.
- Two conflicting events arriving nearly simultaneously.

Expected results depend on policy: drop duplicate, process idempotently, keep latest state, route to investigation queue, or require reconciliation. Do not assume one universal policy across all systems.

## 10. Time Data and Time-Dependent States

### 10.1. Using Purposeful Time Milestones

For example, a discount code expires at 23:59:59 in a specified timezone. Tests may need:

- Before expiration time.
- Exactly at boundary time.
- After expiration time.
- Client sends request before cutoff, server receives it after.
- Callback arrives after state has already changed.

Always state whether time is UTC or local time and which clock the system treats as authoritative.

### 10.2. Controlling the Clock

Where possible, use a clock abstraction or time-control mechanism in the test environment. This enables:

- Testing session expiration without long waits.
- Creating historical timestamps in the past.
- Testing month/year rollovers.
- Testing timezones and daylight saving where applicable.
- Reproducing late-arriving events.

Avoid altering a shared system clock in an environment where other tests are running concurrently.

### 10.3. Avoiding Unintended Data Expiration

Fixtures containing tokens, discount codes, or login sessions with lifetimes can expire before the test executes. You should:

- Create data close to execution time.
- Use controlled clocks.
- Renew according to test policy.
- Document lifetimes clearly.
- Avoid long-lived fixtures for short-lived states.

## 11. Uniqueness, Isolation, and Parallel Execution

### 11.1. Creating Isolated Data Per Test

If multiple tests share the same account, cart, or order, they can mutate each other's state.

Example:

- Test A cancels the order.
- Test B tests updating the address on that very order.
- Test C runs in parallel and deletes shared data.

Results become flaky or non-reproducible.

Solutions:

- Create isolated data per test or worker.
- Use namespaces/prefixes for test IDs.
- Do not share mutable entities without locking or isolation.
- Design owner-scoped cleanup.
- Use read-only fixtures only for truly immutable baseline data.

### 11.2. Uniqueness and Stable IDs

Data may need:

- Unique IDs per run.
- Traceable reference codes.
- Correlation IDs for request chains.
- Event IDs for messages.
- Idempotency keys for operations with side effects.
- Prefixes identifying suite or test run.

Avoid generating random IDs without recording them. When a test fails, you need the exact IDs to trace logs and clean up data.

### 11.3. Isolation by Tenant and Permissions

In multi-tenant systems, data must bind to the right tenant. Access-control tests must have at least two distinct principals and distinguishable data.

Example:

- Tenant A has order `A-01`.
- Tenant B has order `B-01`.
- User A has permission in Tenant A.
- User B has permission in Tenant B.

Expected result may be that User A cannot read or edit order `B-01`. Never use a global admin account to test normal user behavior.

### 11.4. Parallel Execution

When suites run in parallel:

- Each test needs its own namespace.
- One test's cleanup must not delete another test's data.
- Avoid sharing quotas or single-use codes.
- Control resource contention.
- Record the test run ID.
- Design data so ownership and creation time can be identified.

If the main objective is testing concurrent contention, intentional data sharing must be managed explicitly as part of the scenario; never let sharing happen accidentally.

## 12. Reset, Cleanup, and Data Lifecycle

### 12.1. Why Is Cleanup Needed?

Residual data can alter subsequent runs:

- Accounts left locked.
- Discount codes already used up.
- Orders transitioned to different states.
- Inventory quantities altered.
- Sessions or tokens still active.
- Queues holding stale messages.
- Temporary files or records left behind.

Cleanup keeps tests independent and reduces failures from stale state.

### 12.2. Reset Strategies

| Strategy | Execution | When Appropriate |
| --- | --- | --- |
| Transaction rollback | Run operations inside a transaction and roll back afterward | Tests at layers supporting transactions with no external side effects |
| Truncate/reset schema | Wipe test database and reload seed | Isolated environments where suites hold reset permission |
| Delete by test run ID | Delete objects belonging to a single run | Data spanning multiple services or un-rollbackable |
| Snapshot restore | Restore baseline state snapshot | Large, complex, repeatable states needed |
| API cleanup | Call authorized APIs to delete/close test data | Safe test-data management APIs exist |
| Expiration/TTL | Data auto-expires per policy | Ephemeral data, caches, or fixtures with clear lifecycles |

No strategy is safe for every system. Before resetting, verify environment and data scope; never execute deletions against production or shared regions outside authorized bounds.

### 12.3. Cleanup Must Be Verifiable

After cleanup, verify:

- Test entities were deleted or restored to baseline state.
- Related records and dependencies were handled.
- No stray messages or jobs remain.
- Sessions/tokens are revoked.
- Files, caches, and temp data are cleared as needed.
- Cleanup did not accidentally affect non-test data.

If cleanup fails, log it as a test-infrastructure or data-management issue. Do not silently ignore it, as it can corrupt subsequent runs.

## 13. Choosing Data Preparation Approaches by Objective

| Test Objective | Commonly Suitable Preparation | Rationale |
| --- | --- | --- |
| Test full order-creation journey | Actions via business UI/API | Need to verify entire state-creation sequence |
| Test cancelling delivered order | Verified `DELIVERED` fixture | Focuses on cancellation behavior |
| Test account-lock logic | Failed-login sequence up to threshold | Need to verify locking mechanism |
| Test login on locked account | `LOCKED` fixture | Locked state is a precondition |
| Test duplicate callback events | Event fixture or message test harness | Need control over event IDs and ordering |
| Test data migration | Legacy-version snapshot/seed | Need reproducible historical state |
| Test large data volume | Controlled factory or generator | Need volume and distribution |
| Test retry/idempotency | Request sequence with same key & side-effect checks | Need to confirm no duplicate operations created |

Base the choice on the objective. If a test aims to verify the state-creation sequence itself, using a fixture skips the very behavior under test. If a test focuses solely on post-state behavior, repeating the full sequence every time adds cost and flakiness.

## 14. Workflow for Designing and Managing Stateful & Sequential Data

~~~mermaid
flowchart TD
    A["Define test objective"] --> B["Determine initial state"]
    B --> C["List attributes, relations, and invariants"]
    C --> D["Define action / event sequence"]
    D --> E["Choose creation method: fixture, factory, API, or UI"]
    E --> F["Create isolated data and verify validity"]
    F --> G["Execute sequence and observe intermediate states"]
    G --> H["Verify final outcome and evidence"]
    H --> I["Cleanup / reset / retain needed state"]
    I --> J["Record data version and reproducibility info"]
~~~

### Step 1. Start from the Test Objective

Write one clear sentence stating the behavior to verify. For example: "A user cannot cancel a delivered order."

### Step 2. Determine the Initial State

List required states and conditions. For instance, a `DELIVERED` order owned by a test customer, with a `PAID` transaction and valid shipment.

### Step 3. Define Invariants and Relationships

Check related records, totals, states, history, and permissions. Identify which attributes are allowed to change during the test.

### Step 4. Choose How to Create the State

Choose a fixture if the state is a precondition; choose an action sequence if state transition itself is under test; combine when necessary.

### Step 5. Create and Verify Data

Generate unique IDs, store references, and verify data meets conditions before executing the main test. If setup fails, mark the test blocked due to data preparation.

### Step 6. Execute and Observe

Run actions in order. Record important intermediate states, responses, event IDs, and side effects.

### Step 7. Compare Outcomes

Compare actual results against expected results per the basis. Verify both primary state and related side effects.

### Step 8. Clean Up and Record

Clean up data using the chosen strategy, verify cleanup, and save test run ID, fixture version, build, and evidence.

## 15. End-to-End Example: Payment Retry After Timeout

### 15.1. Context and Assumed Rules

An online store calls a payment gateway. The gateway may process a transaction successfully, yet the response is lost to a network timeout.

Agreed business and technical assumptions:

- Every payment intent carries an idempotency key.
- Resending the same key does not create an additional transaction.
- While outcome is unknown, the order stays in `PAYMENT_PENDING` or equivalent state.
- The system can query or reconcile status with the payment gateway.
- Only upon valid confirmation does the order transition to `PAID`.

These are illustrative rules. Real projects must follow approved contracts and policies.

### 15.2. Data to Prepare

| Entity | State / Attributes | Purpose |
| --- | --- | --- |
| Customer | `ACTIVE` | Valid buyer |
| Order | `PENDING_PAYMENT` | Order awaiting payment confirmation |
| Order line | In-stock product, known quantity and price | Verify total calculation |
| Payment intent | No final outcome yet; has idempotency key | Identify the same payment intent |
| Gateway sandbox | Capable of succeeding while simulating lost response | Reproduce timeout after side effect |
| Event log | Contains correlation ID | Track request and callback sequence |

### 15.3. Action Sequence

1. Create order and verify `PENDING_PAYMENT` state.
2. Submit payment request with key `K-TEST-001`.
3. Sandbox records transaction success yet withholds response past timeout.
4. Application catches timeout and shows processing state or policy-defined message.
5. Resend request with the same key `K-TEST-001`.
6. Gateway returns the already-processed transaction result or reconciliation retrieves it.
7. Backend updates order to `PAID` exactly once.

### 15.4. Outcomes to Verify

- Only one successful transaction exists.
- Two charges are not created.
- Order transitions to `PAID` after valid confirmation.
- State does not remain stuck indefinitely.
- Transaction history is traceable.
- Responses and messages do not claim failure while outcome is still undetermined.
- Retry produces no duplicate side effects.

### 15.5. Data Variants

- Timeout before the gateway processes.
- Timeout after the gateway processes successfully.
- Success callback arrives before the retry request.
- Callback arrives after the retry request.
- Same key with a different payload.
- New key sent for the same order.
- Duplicate callback delivered multiple times.

Each variant may require its own fixture and event sequence. Define the expected final state and side-effect count for every variant.

## 16. Recording Data to Reproduce Defects

A bug report involving state and action sequences requires more than a single screenshot.

### 16.1. Information to Record

- Test case ID and test run ID.
- Build, environment, and service versions.
- Sanitized IDs of test entities.
- Initial state.
- Fixture or factory version.
- Input data and configuration.
- Ordered sequence of actions.
- Timestamps and timezone.
- Request ID, event ID, correlation ID.
- Intermediate and final states.
- Expected result and actual result.
- Evidence: logs, traces, responses, screenshots, or videos.
- Cleanup status.

### 16.2. Sample Report

> **Title:** Payment retry after timeout creates a duplicate transaction despite using the same idempotency key.  
> **Preconditions:** Order `ORD-TEST-203` in `PENDING_PAYMENT` state; payment intent with key `K-TEST-203`.  
> **Action sequence:** Submit initial request; sandbox succeeds yet drops response; wait for client timeout; resend request with same key.  
> **Expected:** System returns prior transaction result or reconciliation result; only one transaction recorded.  
> **Actual:** Two distinct transaction references both marked successful.  
> **Evidence:** Correlation ID, gateway transaction references, event log, and order state with sensitive data stripped.  
> **Impact:** Risk of duplicate customer charges.  
> **Notes:** Verify sandbox and environment are properly configured to simulate post-side-effect timeout.

This report enables the team to recreate conditions and analyze the sequence, rather than merely reporting "retry failed."

## 17. Common Mistakes When Managing Stateful Data

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Editing only the `status` column in DB | Related data and history become inconsistent | Build valid fixtures and verify invariants |
| Not recording initial state | Others cannot reproduce | Document preconditions and entity IDs |
| Sharing one account across tests | Tests interfere with each other | Create isolated data or isolate per run |
| Running long action sequences for every test | Slow execution and increased flakiness | Use fixtures for preconditions, keep dedicated sequence tests |
| Using fixtures when goal is testing transitions | Skips the exact behavior to verify | Execute real event sequences |
| Omitting timestamps and timezone | Expiration or callback bugs hard to reproduce | Control clock and record timestamps explicitly |
| Skipping intermediate state checks | Misses wrong side effects before a valid final state | Verify key milestones |
| Cleanup deleting other tests' data | Causes random failures | Use owner IDs or test run namespaces |
| Not verifying cleanup | Stale data corrupts later runs | Verify reset and baseline state |
| Using unrecorded random IDs | Cannot trace logs and records | Save test run ID and entity IDs |
| Using real sensitive data | Privacy and security risks | Use synthetic or anonymized data |
| Ignoring duplicate or out-of-order events | Misses asynchronous bugs | Design duplicate, delayed, and out-of-order event data |

## 18. Practice Exercise: Preparing Data for a Return Workflow

### Context

An online store lets customers submit return requests after receiving their delivery. Confirmed hypothetical rules:

- Only delivered orders may submit a return request.
- Requests must fall within the specified return window.
- Each line item's return quantity cannot exceed purchased quantity.
- Approved requests proceed to the returned-item receipt step.
- After receiving and inspecting items, the system processes a refund per policy.

### Tasks

1. Describe the initial state required to test an accepted return request.
2. List the entities and data relationships to prepare.
3. Design one fixture for a delivered order and one for an order in transit.
4. Write an action sequence to test a successful return flow.
5. Design variants for an expired return window and return quantity exceeding purchased quantity.
6. Define cleanup approach and which data to retain as evidence.
7. Explain when to use fixtures versus when to execute the real action sequence.

### Suggested Analysis

**1. Initial State**

- `ACTIVE` customer who owns the order.
- Order in `DELIVERED` state.
- Valid payment transaction.
- Line items and purchased quantities present.
- Delivery timestamp present to compute the return window.
- No duplicate return request on the same line item, or existing state matching rules.

**2. Entities and Relationships**

`Customer → Order → OrderLine`; `Order → Payment`; `Order → Shipment → DeliveryEvent`; `OrderLine → ReturnRequest → ReturnItem`; `ReturnRequest → Refund`.

Exact relationships must follow the real schema.

**3. Fixtures**

- Fixture A: `DELIVERED` order, delivered within window, one line item with quantity 2, unreturned.
- Fixture B: `SHIPPED` order, no `DeliveryEvent` confirming delivery yet.

**4. Success Sequence**

Create return request → confirm quantity and reason → submit request → staff approves → record returned-item receipt → inspect items → process refund → verify final state.

After each key step, inspect state and related data.

**5. Variants**

- Order delivered past window: request rejected per policy.
- Return quantity greater than purchased quantity: system rejects.
- Undelivered order: creating return request disallowed.
- Resubmitted request: does not create two requests if policy specifies idempotency.
- Partial line item already returned: remaining returnable quantity must be calculated accurately.

**6. Cleanup and Evidence**

Use per-run IDs; clean up requests, mock refunds, and fixtures if retention is unnecessary. Save before/after states, event IDs, request IDs, and processing results with sensitive data stripped.

**7. Choosing Approach**

Use fixtures to test rejecting undelivered or expired orders in isolation. Execute the real action sequence when verifying approval, receipt, inspection, and refund transitions.

## 19. Knowledge Self-Check

**Question 1.** What is a pre-existing state?

**Answer:** A state of the system or entity that already exists before a test case begins its primary step, such as a locked account or a delivered order.

**Question 2.** How does an action sequence differ from a pre-existing state?

**Answer:** An action sequence is an ordered series of actions or events that modifies state; a pre-existing state is the starting point or state prepared prior to executing the main test.

**Question 3.** When should you use a fixture instead of executing the entire action sequence?

**Answer:** When prior states are merely preconditions and the test focuses on behavior occurring after that state. Fixtures must be valid and reproducible.

**Question 4.** When should you NOT use a fixture?

**Answer:** When the primary objective is verifying state transitions, event ordering, side effects, or state-creation rules. Using a fixture would bypass the exact behavior to verify.

**Question 5.** Why may updating only the `status` column in a database be insufficient?

**Answer:** Because state can depend on relationships, history, transactions, timestamps, and other data invariants. Editing one column can create invalid data.

**Question 6.** What must retry tests verify besides the response?

**Answer:** They must verify the count of created side effects, transactions, orders, or notifications, final state, and duplicate handling per contract.

**Question 7.** Why should each test have isolated data when running in parallel?

**Answer:** To avoid tests mutating or deleting each other's data, reduce flakiness, and keep results reproducible.

**Question 8.** How can failed cleanup affect testing?

**Answer:** Residual data can alter preconditions of subsequent runs, causing wrong results or corrupting other tests' data.

## 20. Summary

Data for pre-existing states and action sequences must capture the **starting point**, **required history**, and **how state changes**:

- A pre-existing state is a test precondition; an action sequence comprises actions/events that create or mutate state.
- Fixtures, seed data, factories, API setup, and UI actions are data-preparation methods with distinct strengths and limitations.
- Valid states require consistent attributes, relationships, timestamps, and invariants.
- When testing post-state behavior, fixtures keep tests fast and focused. When testing transitions themselves, execute the appropriate action sequence.
- Action sequences require controlling order, timestamps, duplicate events, late events, retries, and intermediate outcomes.
- Data requires unique IDs, test-run namespaces, isolation during parallel runs, and safe cleanup.
- Test results must record initial state, fixture version, data, action sequence, environment, evidence, and final state.
- Cleanup must be verified; test data must never impact users or environments outside authorized scope.
- Reports must contain enough detail for reproduction while protecting secrets and sensitive data.

**Guiding Principle:** Before preparing data, clarify whether the test needs a state as a precondition or needs to verify the action sequence that creates that state. Choosing the right setup, keeping data consistent, and recording necessary history make tests stable, reproducible, and backed by reliable evidence.
