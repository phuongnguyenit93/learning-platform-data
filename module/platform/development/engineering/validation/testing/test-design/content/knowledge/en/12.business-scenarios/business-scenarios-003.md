# Inputs, Roles, and Preconditions for Each Scenario

A business scenario describes a situation meaningful to a user or an organization: who executes it, in what context they are operating, what data they provide, what actions occur, and what outcome the system must produce. If a scenario only lists steps without clarifying roles, inputs, and initial conditions, testers may run the same step sequence across different states and receive different results.

Test design needs to clarify three components before describing actions: **business inputs**, **participating roles**, and **preconditions**. These three components define the meaning of the situation, constrain what an actor is permitted to do, and establish the state the system must process. They also help others prepare data, reproduce tests, and understand why expected results are reasonable.

Within the scope of test design, scenarios must reflect the rules and behavior of the `VALIDATION_TESTING_TEST_DESIGN` module: turning requirements and business rules into test cases with clear inputs, expected results, and traceability. Therefore, inputs are not merely technical values; roles are not merely account names; and preconditions are not merely the phrase "data is ready". Each part should be expressed in business semantics and be verifiable.

## 1. Three Components Forming Scenario Context

A scenario can usually be analyzed into three questions:

1. **Who participates?** Identify actors, roles, permissions, and the data scope each actor is allowed to use.
2. **What data does the actor work with?** Identify inputs, origins, states, formats, units, and relationships among them.
3. **What must be true before starting?** Identify preconditions regarding accounts, data, business state, time, environment, and dependencies.

Example booking scenario:

> An active customer with permission to create bookings selects an open room with sufficient capacity, enters a valid guest count, and submits the request within the allowed time slot.

To be testable, this description must be converted into clearer data and conditions:

| Component | Example content |
|---|---|
| Actor | Customer `CUST-TEST-021` |
| Role / permission | Customer with `BOOKING_CREATE` permission |
| Inputs | Room `ROOM-TEST-03`, booking date, time slot, guest count `2` |
| Preconditions | Account is active; room is open for sale; at least 2 spots remain; time slot is not closed |
| Action | Customer submits the booking request |
| Observable outcome | Booking is created per workflow and linked to the right customer, room, time, and guest count |

The IDs and values are dummy data. Projects must use fixtures and identifiers created for the test environment.

### Why separate the three components?

- If the actor is unclear, a test might accidentally use an admin account to verify customer behavior.
- If inputs are unclear, two runs might use different data while still being treated as the same test.
- If preconditions are unclear, a data or environment error might be misreported as a product defect.

An understandable scenario states precisely who is acting, on which data, and what initial state makes the action meaningful.

## 2. Identifying Actors by Business Role

An actor is a person, system, or external agent that initiates or participates in a business behavior. A scenario can have one or multiple actors.

Examples in a booking system:

- Customer creates, views, or cancels their booking.
- Staff approves a pending request.
- Manager adjusts capacity or policies.
- Payment service sends a transaction result.
- Automated scheduler closes expired time slots.

Do not treat all actors as "users". A callback from an external service or a scheduled job can also trigger behavior that requires testing.

### Distinguishing user, account, role, and permission

These concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| User | The individual or entity using the system | A customer |
| Account | The identity managed by the system for authentication | `CUST-TEST-021` |
| Role | Group of business responsibilities or functions | `CUSTOMER`, `STAFF`, `MANAGER` |
| Permission | Specific allowed action | `BOOKING_CREATE`, `BOOKING_APPROVE` |
| Data scope | Set of resources an account can access | Bookings belonging to the customer themselves or an assigned branch |
| System actor | Service or process executing an action | `PAYMENT_CALLBACK_SERVICE` |

An account can have multiple roles; a role can contain multiple permissions; permissions can be restricted by data scope. During test design, record the exact factor that governs behavior.

For example, "staff is allowed to confirm bookings" is insufficient if the permission applies only to an assigned branch. The test needs to state both the confirmation permission and the branch scope.

### Do not infer permissions solely from role names

Names like `STAFF` or `ADMIN` do not prove an account has a permission. Actual permissions can vary by configuration, group, branch, account status, or authorization policy.

Verify permissions via an authoritative source in the test environment, such as role-management fixtures, test admin APIs, or approved configuration. Do not write "admin account" if the actual goal is to test the `BOOKING_APPROVE` permission.

## 3. Identifying Primary Actors and Supporting Actors

In a scenario, the primary actor is the subject executing the business action under test. Supporting actors can provide services, confirmations, or generate events on which the primary actor depends.

Example order payment:

1. Customer sends payment request.
2. System creates transaction request.
3. Payment gateway processes transaction.
4. Payment gateway sends callback.
5. System updates order status.

The primary actor can be the customer if the goal is paying for the order. The payment gateway is an external actor generating the callback. If the test objective is handling duplicate callbacks, the primary actor in the trigger phase may be the payment service; direct customer actions are not necessary in every step.

### Describing responsibilities rather than only listing names

| Actor | Responsibility in scenario | What to verify |
|---|---|---|
| Customer | Initiates payment for their order | Pays only orders within authorized access |
| Payment gateway | Sends signed transaction result | Signature, transaction ID, and status are verified |
| Order service | Updates order status | Updates only on valid results and does not double-process |
| Notification service | Sends event-based notifications | Does not send wrong or duplicate confirmations per policy |

If an actor does not participate in the goal or affect the outcome, do not add it to the scenario merely to describe the entire architecture.

## 4. Modeling Roles and Permissions for a Scenario

When a scenario tests permissions, describe the protected action, required role or permission, and resource scope.

Example simple permission matrix:

| Action | Customer | Staff | Manager |
|---|---:|---:|---:|
| Create booking | Yes | Possible per business rules | Possible per business rules |
| View own booking | Yes | Yes | Yes |
| View another customer's booking | No | Within assigned scope | Within management scope |
| Confirm large-group booking | No | Yes if granted permission | Yes |
| Edit room capacity | No | No | Yes |

This is an illustrative example, not a default permission matrix for every product. Actual permissions must come from approved requirements and policies.

### Three dimensions to consider when testing permissions

1. **Identity and role:** whom does the account belong to and which roles does it currently hold?
2. **Action:** what action is the actor attempting to perform?
3. **Resource and scope:** on which record is the action applied, and which customer, branch, or organization does it belong to?

An account with `BOOKING_VIEW` permission may still not be allowed to view every booking. If allowed to view only its own bookings, the test needs at least two records belonging to two different owners to verify access boundaries.

### Checking both UI and service paths

Hiding a button in the UI is not enough to prove a permission is enforced. If the API still accepts direct requests, a user can bypass the UI.

For sensitive actions, a scenario should verify:

- The UI displays only actions matching permissions, if that is a UX requirement.
- The API or service rejects unauthorized operations.
- Data and state remain unchanged when the operation is rejected.
- Audit logs record the event per policy.

Do not use a high-privilege account to prepare data and forget to switch to the actor under test. Setup and test execution may use different actors, but clearly state who executes each part.

## 5. Identifying Business Inputs

Business inputs are data and selections meaningful to the rule under test. They may include:

- Information on participating individuals or organizations.
- Products, services, resources, or objects being processed.
- Quantities, values, currencies, units of measure, and limits.
- Dates, times, time zones, or deadlines.
- Request types, channels, methods, or user choices.
- Prior states or outcomes affecting the current action.
- Reference IDs, evidence, or information from external systems.

Not every technical field in a request is a business input. Correlation headers or auth tokens may be needed for automation, but scenario descriptions should focus on the semantics relevant to users or rules.

### Recording values, units, and meaning

| Insufficient phrasing | Clear phrasing |
|---|---|
| Amount is 100 | Merchandise value is 100,000 VND |
| Tomorrow | Booking date is `2027-02-12`, time zone `Asia/Ho_Chi_Minh` |
| Valid quantity | `party_size = 2`, allowed range 1 to 8 |
| Valid code | Code `SAVE10` active at test time and applicable to this customer group |
| Correct account | `CUST-TEST-021`, status Active, with permission to create bookings |

Values without units or context easily cause differing interpretations. For money, record both number and currency. For dates/times, record format and time zone. For rates, distinguish 10% from decimal 0.10.

### Direct inputs and derived inputs

Some values are entered directly by users; others are derived by the system from other data.

For example, payable total may be calculated from:

\[
payable = subtotal - discount + shipping + tax
\]

If the test checks the total-calculation rule, `subtotal`, `discount`, `shipping`, and `tax` are source data; `payable` is an observable outcome. Do not supply `payable` as an input if the system is supposed to compute it, unless the goal is testing an API that accepts a client-submitted total.

Distinguish:

- **Input:** data or choices provided to the action.
- **Derived value:** value computed by the system from inputs or state.
- **Expected output:** value that must appear if the rule is executed properly.

Confusing a derived value for an input can cause a test to hardcode expected outcomes instead of verifying the system computes them correctly.

## 6. Classifying Inputs by Source and Control Method

Inputs can come from multiple sources. The source determines how to prepare, control, and reproduce the test.

| Source | Example | Preparation method |
|---|---|---|
| User | Guest count, address, delivery option | Enter via UI or send via API |
| Stored data | Accounts, orders, permissions | Create fixtures or seed data |
| External services | Payment results, verification codes | Sandbox, mock, or contract fixture |
| Configuration | Limits, feature flags, deadlines | Set in test environment and record version |
| Time | Current time, expiration date | Fixed clock or controlled timestamp |
| System events | Callbacks, scheduled jobs, queue messages | Emit events with deterministic correlation IDs and data |

Do not let a scenario depend on unstable external sources if the goal is not testing that integration. Mocks can be used for local logic testing, while dedicated integration tests verify that real services meet contracts.

### Documenting data provenance

For pre-staged data, record how it is created and its identifier. Example:

```text
Fixture: booking-room-with-capacity
Version: 2
Created for: TC-BOOK-CREATE-004 / current test run
Room ID: generated by setup
Initial capacity: 2
Booking records in selected time slot: 0
```

Fixtures should be versioned if their contents can change over time. Writing only a fixture name without describing the state it creates makes tests hard to understand when fixtures are updated.

## 7. Defining Preconditions

Preconditions are facts that must be true before the main action of the scenario begins. They establish a valid context for testing the objective.

Common precondition groups:

- **Actor:** account exists, is active, authenticated, and has appropriate roles or permissions.
- **Resource:** room, product, inventory, or service exists and is in the needed state.
- **Data:** related records have been created with specific values.
- **Business state:** order is Pending, transaction succeeded, or request has not been processed yet.
- **Time:** execution time lies within validity intervals, deadlines, or allowed time slots.
- **Configuration:** feature flags, limits, policies, or parameters are set properly.
- **Dependencies:** sandboxes, external services, queues, or callback endpoints are ready.
- **Isolation:** test data and resources are not unexpectedly altered by another test.

### Preconditions must be verifiable

| Vague condition | Verifiable condition |
|---|---|
| Valid user | Account `CUST-TEST-021` is Active and has `BOOKING_CREATE` permission |
| Room has spots | Room `ROOM-TEST-03` has exactly 2 spots remaining before the action |
| Order is paid | Transaction `PAY-TEST-...` has Succeeded status and links to the right order |
| Coupon is valid | Test time falls within the configured validity window in the specified time zone |
| Service is ready | Sandbox health check passes and callback endpoint can receive requests |

If a precondition cannot be verified, the test is not ready to draw conclusions. Mark it Blocked or record setup failure rather than continuing and reporting Fail on the main behavior.

## 8. Distinguishing Preconditions, Execution Steps, and Expected Results

These three parts are often mixed together, making test cases hard to read.

| Information type | Question | Example |
|---|---|---|
| Preconditions | What must be true before starting? | Room has exactly 2 spots remaining |
| Test step | What action does the person or system perform? | Customer sends a request to book 2 spots |
| Expected result | What must happen after the action? | Request is accepted; booking has 2 guests and links to the right room |

Unclear example:

```text
Given the customer books successfully
When the customer sends a booking request
Then the booking is created
```

The `Given` already contains the outcome of the action under test, making the test circular. Readers do not know what state is needed before sending the request.

Clearer phrasing:

```gherkin
Scenario: Customer books when sufficient capacity remains
  Given the customer account is active and has permission to create bookings
  And the room is open for sale and has exactly 2 spots remaining
  And the time slot is open for booking
  When the customer submits a request to book 2 spots
  Then the system creates a booking per the defined workflow
  And the booking links to the right customer, room, and time slot
```

## 9. Identifying Initial States and Required State Transitions

Many business behaviors make sense only when an object is in a specific state. For example, only paid orders can be refunded; only pending requests can be approved; only active codes can be applied.

When recording preconditions, specify:

- What state is the object currently in?
- How was that state created?
- Do any timers or events alter that state?
- Does the actor have permission to operate on that state?
- Are there dependent states or related records that must be synchronized?

Example refund test:

| Component | Condition |
|---|---|
| Actor | Staff with `PAYMENT_REFUND` permission within the order's scope |
| Order | `PAID` |
| Transaction | `SUCCEEDED`, amount and currency match the order |
| Refund history | No prior refund if policy allows only one refund |
| Inputs | Requested refund amount and reason |
| Action | Staff submits refund request |
| Outcome | Refund transaction is recorded and order status updates per workflow |

If the test needs to check behavior from another state, such as an unpaid order, create a separate scenario. Do not use a vague precondition like "order exists" for both cases.

## 10. Preconditions That Depend on Time

Time-based rules easily produce flaky tests if uncontrolled real time is used.

For example, a discount code is valid from June 1 through June 30. Preconditions must specify:

- Date or timestamp used to evaluate validity.
- Business time zone.
- Whether the interval includes endpoints.
- Whether the test environment clock is fixed.
- Whether deadline configurations can change during the test.

For reproducible tests, use a simulated clock or fixed timestamp data if architecture supports it. When testing integration with real time, record execution timestamp and time zone to explain results.

Do not use phrases like "valid code" without stating the reference timestamp. A code might be valid during setup yet expire before the action executes.

## 11. Multi-Actor Scenarios and Responsibility Handoffs

A workflow may transfer from one actor to another. The scenario must specify who executes each action and their permissions at that moment.

Example large-group booking request:

1. Customer creates a booking request for 13 guests.
2. System places the request in manual-review pending status.
3. Staff with approval permission views request details.
4. Staff approves the request.
5. System updates status and sends notification per policy.

Conditions and roles can be described as follows:

| Step | Actor | Required conditions | Action / outcome to verify |
|---|---|---|---|
| Create request | Customer | Account Active; create permission; room can accept large-group requests | Request created in pending-review status |
| View request | Staff | View permission and within branch scope | Views only requests within scope |
| Approve | Staff | `BOOKING_APPROVE` permission; request still pending review | Transitions state per workflow |
| Send notification | Notification service | Valid confirmation event exists | Sends notification once per policy |

Each step has a clear actor. Do not write "user confirms" if the requester and the authorized approver are two different roles.

### Checking unauthorized actors at handoff steps

A negative scenario can be added:

- Customer creates a valid request.
- Staff has view permission only, without approval permission.
- Staff submits an approval request via UI or API.
- System rejects it, request status remains unchanged, and no approval notification is emitted.

This scenario tests permissions right at the handoff point. That the customer successfully created the request does not mean any subsequent actor is permitted to approve it.

## 12. Checking an Actor's Data Scope

Permission to perform an action and permission to access data are two dimensions that must be tested separately. A staff member may be allowed to view bookings, but only within their assigned branch.

Example:

| Actor | Permitted scope | Test resource |
|---|---|---|
| Branch A staff | Bookings belonging to Branch A | `BOOKING-BR-A` |
| Branch A staff | Out of scope | `BOOKING-BR-B` |
| Regional manager | Branches within assigned region | `BOOKING-BR-A`, `BOOKING-BR-B` |

To test scope, resources both inside and outside scope are required. Creating only a booking in Branch A does not prove the system denies access to Branch B.

When rejected, verify that data is not leaked in responses, search results, exports, error messages, or logs accessible to the actor. Expected results must match the product's security policy.

## 13. Preconditions and Scenario Independence

A scenario should be able to run independently and in different orders. Preconditions should not depend on another scenario having executed beforehand.

Example of implicit dependency:

```text
Scenario A: Create order ORD-001.
Scenario B: Pay for ORD-001.
Scenario C: Refund ORD-001.
```

Scenarios B and C can only run if A and previous scenarios succeeded, in the right order, without altering data. When run individually, they lack their initial state.

An end-to-end flow can be kept as a single integrated scenario if the goal is testing the entire journey. If each test targets isolated payment or refund behavior, prepare the corresponding state independently:

- Payment test creates its own Pending order.
- Refund test creates its own Paid order with a Succeeded transaction.
- Each test stores record IDs created within its own test run.
- Cleanup affects only data created by that test.

### Reusable setup must still describe state

Fixtures or helpers can create complex states, but helper names do not replace precondition descriptions.

Example:

```text
Fixture: paid-order-with-successful-transaction
  - Order status: PAID
  - Payment status: SUCCEEDED
  - Currency: VND
  - Paid amount: matches order payable total
  - Refund count: 0
  - Owner: generated customer for current test run
```

Readers need to know what state the fixture produces to understand why the refund scenario can start.

## 14. Avoiding Turning Preconditions into Unverified Assumptions

A precondition may be set up by test setup, yet there must be evidence that it was set up properly.

Avoid writing:

```text
Precondition: Account has sufficient permissions.
```

If setup creates an account without verifying permissions, the test could run with a misconfigured account. A better approach:

```text
Precondition:
  - Account is created with BOOKING_APPROVE permission.
  - Setup reads back effective permissions and confirms BOOKING_APPROVE is active within Branch A scope.
```

Similarly, "in stock" must be verified by actual quantity at start time. If concurrent transactions are possible, specify locking or isolated inventory creation so state does not change between check and action.

### Distinguishing blockers from product defects

If a precondition fails—for example, the sandbox is down or a fixture fails to create data—the main test has not yet executed. Record Blocked or Setup Failed according to team convention.

Only when preconditions are verified and the product mishandles the action is there evidence for Fail. Distinguishing the two keeps quality reporting accurate.

## 15. Inputs and Preconditions for Negative Testing

Negative testing needs to create a situation that violates exactly the target rule while keeping other conditions valid. If multiple conditions fail at once, the outcome may be governed by validation order, making it hard to identify which rule is being tested.

Example testing unauthorized approval:

| Component | Value |
|---|---|
| Actor | Staff `STAFF-TEST-014` |
| Permissions | Has `BOOKING_VIEW`, lacks `BOOKING_APPROVE` |
| Resource | Booking in the assigned branch, pending review |
| Inputs | Request to approve booking `BOOKING-TEST-...` |
| Other conditions | Booking is valid, active, and not cancelled |
| Expected result | Rejected due to missing permission; status unchanged; no approval notification emitted |

Only the permission condition is violated. If the booking were also already cancelled, the test would no longer isolate the permission target.

### Creating negative tests for conflicting inputs

If a test verifies that `child_count` does not exceed `party_size`, keep other fields valid and break only this relationship. For example, `party_size = 2`, `child_count = 3`, account has booking creation permission, room has availability, and time is valid. Then the rejection response can be attributed to the cross-field constraint.

## 16. Scenarios with Inputs from External Systems

When an actor is an external service, describe service identity, data contract, trust source, and dependent state.

Example payment callback:

| Component | Condition / input |
|---|---|
| Actor | Payment gateway sandbox |
| Identity | Configured merchant and test keys |
| Transaction | Unique `transaction_id`, linked to the right order |
| Status | Callback reports `SUCCEEDED` |
| Signature | Valid per contract signing mechanism |
| Amount | Matches order amount and currency |
| Preconditions | Order awaiting payment; callback endpoint ready |
| Action | Send callback to receiving service |
| Outcome | Transaction is verified and order updates per rules |

Fields like signatures and correlation IDs are technical details, yet they carry business semantics regarding trust origin and transaction linkage. They can be placed in the technical input section of a test case while titles and descriptions stay in business language.

For forged callbacks, keep all other fields valid and change only the signature or sender origin. When rejected, verify the order is not updated and no successful payment is recorded.

## 17. Context Description Template for a Business Scenario

The following template can be used before writing Given–When–Then steps or test procedures:

| Field | Content to fill in |
|---|---|
| Scenario ID / Title | Code and business behavior to test |
| Business objective | Why the situation matters |
| Requirement / Rule / Risk | Source link |
| Primary actor | Primary actor and role |
| Supporting actors | Supporting actors or external services |
| Permissions / Scope | Required permissions and resource scope |
| Business inputs | Input values, units, choices, and states |
| Input source | UI, API, fixture, config, callback, or clock |
| Preconditions | States that must be true before the action |
| Dependencies | Services, environments, data, or resources that must be ready |
| Main action | Primary action or event |
| Expected outcome | Observable results |
| Negative / alternate conditions | Invalid cases, exceptions, or alternative branches |
| Cleanup | How to restore data and resources |
| Evidence | IDs, logs, responses, timestamps, and verification outcomes |

Not every field must be filled in for every scenario. Use fields that affect understanding, running, and judging the test. Non-applicable fields should be explicitly marked or omitted by convention rather than leaving readers guessing.

## 18. Complete Example: Staff Approving a Large-Group Booking

Suppose the confirmed business rules are:

- Customers can create booking requests for 1 to 16 guests.
- Requests for 13 to 16 guests require manual staff approval.
- Only staff with `BOOKING_APPROVE` permission belonging to the branch managing the room may approve.
- A request can only be approved while still in `PENDING_REVIEW` status.

### Success scenario

| Attribute | Value |
|---|---|
| Scenario ID | SCN-BOOK-GROUP-001 |
| Objective | Authorized staff approves a large-group booking request within assigned scope |
| Primary actor | Staff `STAFF-TEST-014` |
| Role / permission | Has `BOOKING_APPROVE` permission in Branch A |
| Prior actor | Customer `CUST-TEST-021` already created the request |
| Inputs | Booking for 13 guests, room belonging to Branch A |
| Precondition 1 | Staff account is Active and authenticated |
| Precondition 2 | Approval permission is active within Branch A scope |
| Precondition 3 | Booking is in `PENDING_REVIEW` and not expired |
| Precondition 4 | Room still has capacity to accept the request and booking data is valid |
| Action | Staff opens the request and selects Approve |
| Outcome | Request transitions to approved status per workflow; approving actor is recorded; notification is sent per policy |
| Evidence | Booking ID, before/after status, actor ID, effective permissions, audit log, and notification ID |
| Cleanup | Cancel test-created booking data or restore fixture |

### Rejected scenario due to missing permission

| Attribute | Value |
|---|---|
| Scenario ID | SCN-BOOK-GROUP-002 |
| Objective | Staff without permission cannot approve a large-group request |
| Actor | Staff `STAFF-TEST-019` |
| Role / permission | Has view permission, lacks `BOOKING_APPROVE` |
| Resource | Valid booking in Branch A, status `PENDING_REVIEW` |
| Action | Send approval request via API or UI |
| Outcome | System rejects; status remains `PENDING_REVIEW`; no approver recorded; no approval notification sent |
| Evidence | Request/response, before/after status, audit log, and recorded notifications |

Both scenarios use the same resource type and initial state to compare permissions. The intentional difference is the actor's permission. This helps pinpoint the exact cause if the outcome is wrong.

### Rejected scenario due to invalid state

Another scenario may use staff with sufficient permissions while the booking is already in `CANCELLED` status. The system must reject approval per the state model. This test checks state, not permissions; therefore the actor still holds permissions and all other conditions remain valid.

Separating these two scenarios distinguishes authorization defects from state-transition validation defects.

## 19. Common Mistakes When Describing Inputs, Roles, and Preconditions

- **Listing only role names:** omitting specific permissions or data scopes.
- **Using high-privilege accounts for all tests:** accidentally skipping rejection behaviors for lower-privilege actors.
- **Omitting supporting actors:** missing callbacks, scheduled jobs, or approval steps by other actors.
- **Inputs missing units:** unclear currency, time zone, precision, or unit of measure.
- **Confusing inputs with derived results:** supplying values the system is supposed to compute.
- **Generic preconditions:** writing "valid data" or "service ready" without verification.
- **Putting the action into preconditions:** `Given` already contains the outcome to be tested.
- **Depending on prior scenarios:** using IDs or states created by another test without independent setup.
- **Not controlling time:** codes expire or time slots shift between setup and action.
- **Multiple conditions failing together:** impossible to tell which rule caused the system to reject.
- **Not verifying scope:** testing action permissions while overlooking read permissions for out-of-scope resources.
- **Not checking post-rejection state:** a rejected request may still have created data or side effects.

## 20. Pre-Finalization Review Checklist

| Group | Review question |
|---|---|
| Objective | Which rule or risk is the scenario testing? |
| Actors | Who initiates, who supports, and who is responsible for each action? |
| Roles | Are roles distinguished from accounts and permissions? |
| Permissions | Are specific permissions and data scopes stated and verified? |
| Inputs | Are values, units, formats, and data sources clear? |
| Derived values | Are inputs separated from expected outputs? |
| Preconditions | Are initial states verifiable and reproducible? |
| Time | Are time zones, reference timestamps, and deadlines clear? |
| Dependencies | Are services, configurations, and resources ready? |
| Independence | Can the scenario run standalone without depending on other tests? |
| Isolation | Do data and resources avoid contention? |
| Outcomes | Are outcomes observable, measurable, and traceable? |
| Negative tests | Is only the target condition violated, or are multiple invalid conditions present? |
| Side effects | On rejection, are states, data, and notifications accurate? |
| Cleanup | Are data and resources safely restored? |

## 21. Practical Workflow

When designing inputs, roles, and preconditions for a business scenario, follow this sequence:

1. Identify the requirement, rule, or risk the scenario must test.
2. Identify the primary actor, supporting actors, and each actor's responsibilities.
3. Record roles, specific permissions, and required resource access scope.
4. List business inputs with values, units, formats, and provenance.
5. Distinguish supplied data from values the system must derive.
6. Specify the initial state of actors, resources, and related records.
7. Record time conditions, configurations, dependencies, and how to verify them.
8. Separate preconditions, actions, and expected results into distinct sections.
9. Design negative cases by intentionally altering one target condition while keeping other conditions valid.
10. Ensure scenario independence, isolated data, and safe cleanup.
11. Link inputs, actors, preconditions, and outcomes to requirements, test cases, and evidence.

A business scenario can only be executed consistently when testers know clearly who is acting, what data is being processed, and what state must be true before starting. Describing these three components thoroughly ensures tests accurately reflect rules, reduces false conclusions from setup issues, and provides a traceability basis from requirements to execution results.
