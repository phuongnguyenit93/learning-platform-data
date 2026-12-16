# Listing Inputs, Outputs, States, and Side Effects

When analyzing a requirement for test design, testers must identify what data the system accepts, what it returns, which state it occupies, and what changes it produces beyond the immediate response. These four categories describe the observable behavior of a feature. They turn a business description into concrete test conditions, enabling test cases with defined data, expected results, and verification evidence.

Within **VALIDATION_TESTING_TEST_DESIGN**, listing inputs, outputs, states, and side effects is a core part of requirements analysis. The output provides the basis for choosing equivalence partitioning, boundary value analysis, decision tables, state transition testing, and risk-based testing. Checking only visible responses while ignoring stored state or side effects allows a test suite to report pass while the system records corrupted data, sends duplicate notifications, or mutates resources unexpectedly.

## 1. Four Perspectives on Feature Behavior

A feature can be described through four questions:

| Perspective | Question to Answer | Example Information to List |
|---|---|---|
| Input | What data and context does the system receive? | Parameters, payload content, user, permissions, config, timestamp, existing data |
| Output | What result does the system return or provide? | Response data, status codes, messages, files, reports, published events |
| State | Before and after the operation, what state is the entity in? | Current state, transition guards, next state, prohibited transitions |
| Side effect | What else does the operation change or trigger? | Database writes, stock holds, deductions, emails, emitted events, cache updates |

These four perspectives are interrelated and cannot substitute for one another. For instance, an order-creation API may accept a product list and shipping address as input, return an order ID as output, transition the order to **PENDING_PAYMENT**, and simultaneously reserve stock and emit an event to downstream systems. Checking only the returned order ID fails to verify whether the order was saved accurately, stock was over-reserved, or events were emitted multiple times.

### 1.1. Defining Feature Boundaries

Before listing the four categories, define where the feature under analysis starts and ends. A single operation may traverse a UI, API, business service, database, and integrated systems. Testers must agree which components are inside test scope and which are external dependencies.

For example, when analyzing order creation:

- Inputs may originate from a client app or another sales system.
- The order service validates requests, calculates totals, and creates order records.
- The inventory service reserves required stock quantities.
- The event system receives new order notifications.
- The notification service may alert customers after consuming the event.

These boundaries determine where verification evidence is collected. API status codes are read from the client; order status is verified via query API or test database; stock holds are verified via available counts or reservation records; events are verified via event logs or integration test tooling.

### 1.2. Distinguishing Outputs from Side Effects

An output is a result delivered by the feature under its published contract, typically an immediate response or explicitly defined artifact. A side effect is a change or action produced during processing that affects data, resources, or other components.

This boundary depends on the feature's contract. If an API is designed to return a generated report, the report file is an output. If it returns a request ID and quietly queues a background job to build the report, creating the job is an observable side effect. An order record can be both a primary business result and a storage state mutation; when listing items, explicitly record **return values**, **created/updated data**, and **effects on other systems** rather than debating labels.

## 2. Listing Inputs

Inputs include both directly passed data and context affecting processing decisions. A request might omit a field from its payload while the feature still depends on it—such as logged-in user identity, access permissions, system configuration, current timestamp, or existing record state.

### 2.1. Common Input Categories

| Category | Details to Document | Example |
|---|---|---|
| Business data | Field names, types, formats, meaning | Product ID, quantity, shipping address |
| Control parameters | Options altering processing behavior | Page, page size, view mode, preview flag |
| Identity and permissions | Who acts, role, and permitted scope | Customer ID, admin role, order-create permission |
| System context | Values pulled from environment or config | Time zone, default currency, quantity limits |
| Existing state | Current data read during processing | Inventory, account status, redeemed vouchers |
| External signals | Events or responses from dependencies | Auth result, payment gateway status |

For each input, record at minimum:

- Field name or data source.
- Business meaning and supplier.
- Data type, format, unit of measure, and normalization rules.
- Required vs. optional; default value when omitted.
- Valid value domain, lower/upper bounds, and invalid data classes.
- Dependencies with other fields.
- Access permission rules and sensitive-data rules.
- System response when missing, malformed, or conflicting.

Do not simply write "quantity is an integer". Specify whether quantity must exceed 0, the maximum limit, whether huge numbers are permitted, and how out-of-range numbers are handled. These details form the basis for equivalence partitioning and boundary value testing.

### 2.2. Distinguishing Required, Optional, and Derived Inputs

These three input kinds are frequently confused:

- **Required:** must be supplied or present before processing, such as the product list in an order request.
- **Optional:** may be omitted; if omitted, the system applies a default or follows a defined branch, such as delivery notes.
- **Derived:** obtained from context or computed from other data, such as taking **customerId** from the login session rather than trusting a client-supplied field.

For optional fields, clarify differences among omitting the field, sending **null**, sending an empty string, and sending the default value. Each representation may carry distinct semantics. For derived data, check trusted data sources and access control. For example, if a user can alter **customerId** in a payload to place orders under another user's identity, that is a critical authorization defect.

### 2.3. Checking Value Domains and Cross-Input Relationships

Individual fields may be valid while their combination is invalid. Analysis must examine both per-field rules and cross-field rules.

Examples:

- End date must follow start date.
- Ordered quantity must not exceed sellable stock.
- Promo codes apply only to certain product categories.
- Shipping address must belong to a supported service zone.
- Total quantity across order lines must remain within per-order limits.

These relationships underpin decision tables and combination testing. When multiple conditions apply, clarify which are independent, which are dependent, and expected results when multiple conditions fail simultaneously.

## 3. Listing Outputs

Outputs must be described thoroughly enough for testers to know what to observe and compare against expectations. Outputs are more than "success" or "failure" messages; they include data structures, status codes, error codes, pagination metadata, files, events, and asynchronous results.

### 3.1. Success Outputs

For each success branch, identify:

- Structure and field names returned.
- Data types, formats, units, and precision.
- How values are computed, converted, or normalized.
- Which fields are always present versus conditional.
- Response codes or completion status.
- When results become ready and how to query them if asynchronous.

For example, an order-creation response may include **orderId**, **status**, **totalAmount**, and **currency**. Clarify whether **totalAmount** includes shipping and tax, where currency comes from, and what the initial status is. Checking only that **totalAmount** is present still lets calculation bugs slip through.

### 3.2. Error Outputs and Unsuccessful Cases

For each rejection condition, identify:

- Stable error codes clients can parse programmatically.
- Corresponding HTTP status codes or result types for APIs.
- User-facing messages and system diagnostic info.
- Which error fields return when multiple fields are invalid.
- Whether only the first error or a full list of errors is returned.
- Whether sensitive data or internal details are leaked.
- Whether the system retains any partial changes before returning the error.

For instance, if a product does not exist, an API may return **PRODUCT_NOT_FOUND**. If quantity exceeds stock, it may return **INSUFFICIENT_STOCK**. Know which error takes precedence when a single request has both a bad product ID and an invalid quantity. This rule affects API stability and how test assertions are written.

### 3.3. Synchronous and Asynchronous Outputs

Synchronous features typically return processing results directly in the response. Asynchronous features may return a request ID or job ID before the final result is ready. In that case, identify:

- Initial task state.
- How to poll or receive notifications upon completion.
- Intermediate states and terminal states.
- Maximum wait time and timeout handling.
- How errors occurring after an initially successful response are represented.

For example, a report-generation API may return **202 Accepted** with a **jobId**. This confirms only that the job was accepted. Test cases must query by **jobId** to verify transition to **COMPLETED** and downloadable output; if it moves to **FAILED**, verify defined error codes or failure metadata.

## 4. Listing States and State Transitions

State represents the current condition of an entity or process. It determines which operations are permitted, which conditions must hold, and which outcomes are expected at each moment.

### 4.1. Identifying Current and Target States

For each business entity, list:

- Possible states.
- Business meaning of each state.
- Initial state upon creation.
- Triggering events or actions.
- Transition guards.
- Target state after transition.
- Which roles are permitted to trigger the action.
- Terminal or irreversible states.

For example, an order lifecycle might include **PENDING_PAYMENT**, **CONFIRMED**, **CANCELLED**, and **EXPIRED**. Upon creation, the order enters **PENDING_PAYMENT**. Successful payment moves it to **CONFIRMED**; valid user cancellation moves it to **CANCELLED**; payment expiration moves it to **EXPIRED**.

### 4.2. Using State Transition Tables

A state transition table clarifies valid and invalid actions:

| Current State | Event / Action | Condition | Expected State |
|---|---|---|---|
| Does not exist | Create order | Valid data, stock reserved | **PENDING_PAYMENT** |
| **PENDING_PAYMENT** | Payment succeeds | Transaction confirmed | **CONFIRMED** |
| **PENDING_PAYMENT** | User cancels | Payment not yet confirmed | **CANCELLED** |
| **PENDING_PAYMENT** | Payment expires | Specified deadline elapsed | **EXPIRED** |
| **CONFIRMED** | Request cancellation | Per post-confirmation policy | Requires dedicated approved rule |
| **CANCELLED** | Late payment succeeds | Order already canceled | Must follow late-payment rule |

The final two rows highlight scenarios needing requirement clarification. Do not guess whether confirmed orders can be canceled or how late transactions are refunded. Once rules are confirmed, add target states, side effects, and expected results.

### 4.3. Testing Both Valid and Invalid Transitions

Testing only one happy flow is insufficient for verifying a state machine. Design cases for:

- Every important initial state.
- Every valid transition.
- Actions prohibited in the current state.
- Duplicate events, such as receiving a payment callback twice.
- Out-of-order or late-arriving events.
- Two competing requests modifying the same entity.
- Terminal states and attempts to mutate afterward.

For instance, sending a payment-success event twice should not double-record payments or trigger duplicate order confirmations. If a user cancels an order simultaneously with a payment callback, the system must have a clear conflict-resolution rule. This is where state testing, data consistency, and side effects intersect.

## 5. Listing Side Effects

Side effects are changes or actions occurring outside the direct return value. They may happen within the same transaction or asynchronously afterward. Side effects are common hiding places for subtle bugs because the primary response can still look correct.

### 5.1. Common Side Effect Categories

| Category | Example | Verifiable Evidence |
|---|---|---|
| Data persistence | Create, update, delete records | Data queries, read-back APIs, change history |
| Business resources | Reserve stock, deduct points, consume quota | Balances, available counts, reservation records |
| Financial | Create transaction, hold funds, refund | Transaction IDs, ledgers, payment statuses |
| Integration | Call external APIs, emit events | Request logs, event logs, downstream system results |
| Notifications | Send email, SMS, push notifications | Delivery records, message IDs, provider statuses |
| Cache and search | Invalidate cache, update index | Cached values, search query results |
| Audit and observability | Write audit logs, metrics, traces | Audit records, logs, metrics, trace IDs |

Not every technical log is a business side effect. However, if requirements mandate recording change history, audit logs become a verifiable output. Distinguish product requirements from implementation details to select appropriate evidence.

### 5.2. Defining Conditions and Occurrence Counts

For each side effect, document:

- Affected actor or receiving system.
- Triggering condition.
- Timing: before, during, or after the response.
- Permitted occurrence count.
- Transmitted payload.
- Behavior if the side effect fails.
- Retry, rollback, or compensation mechanisms.
- How to observe and verify outcomes.

For example, when creating a valid order, the system may reserve stock once and emit one **OrderCreated** event. If a client retries the same request due to a timeout, the system should not create a new order or reserve stock a second time if the contract supports idempotency. If events are delivered at-least-once, consumers must handle duplicate events safely; requirements must specify where uniqueness is enforced.

### 5.3. Verifying Side Effects on Failure

A vital question is: if processing fails mid-way, which changes are allowed to persist?

For example, the system reserved stock but failed to create the order due to a storage error. Requirements must define how the reservation is released. If order creation succeeded but sending the notification failed, is the order canceled or is notification retried? Those two cases follow different policies and require separate test cases.

Also distinguish:

- **Rollback:** undoing changes within a recoverable transaction.
- **Compensation:** executing a business offsetting action when steps already completed in another system and cannot be rolled back directly.
- **Retry:** re-attempting a failed operation with controlled counts and conditions.
- **Idempotency:** processing the same repeated request without producing extra unintended business effects.

Verify these mechanisms with concrete evidence. For example, do not merely assert that an API returns an error after retries; check actual record counts, reservation counts, and event counts.

## 6. Process for Analyzing a Requirement

Apply the following process to user stories, acceptance criteria, API contracts, or business rules.

### Step 1: Identify Actors, Goals, and Boundaries

Record who initiates the operation, the business goal, responsible components, and participating dependencies. Clearly define entry points, exit points, and observable channels.

### Step 2: Extract Inputs

Read each requirement sentence and document direct data, context, existing state, config, and external signals. Mark required, optional, default, and derived fields. Record types, formats, domains, and cross-field relationships.

### Step 3: Identify Outputs

List all success and error branches. Record response structures, result codes, computed values, messages, and async outcomes. Distinguish immediately observable data from data requiring follow-up queries.

### Step 4: Model States

Identify initial states, events, transition guards, target states, and prohibited transitions. Look for duplicate, out-of-order, late, or competing events.

### Step 5: Identify Side Effects

Across each processing branch, identify created/updated/deleted records, reserved or consumed resources, integration calls, events, and notifications. Specify counts, timing, retries, rollbacks, and evidence.

### Step 6: Find Ambiguities and Risks

Flag rules lacking deterministic outcomes, conflicting requirement sources, or missing observability. Assess impact if inputs are wrong, states transition improperly, or side effects occur excessively/insufficiently. Submit questions for business or technical owners to confirm.

### Step 7: Turn Results into Conditions and Test Cases

Link each confirmed rule to one or more test conditions. Choose fitting techniques: equivalence partitioning for data groups, boundary values for limits, decision tables for condition combinations, state transitions for entity lifecycles, and risk-based testing for high-impact areas.

## 7. End-to-End Example: Analyzing Order Creation

This section uses an illustrative contract to show how the four categories form a test design basis. Suppose the business confirmed these rules:

- Logged-in customers can create an order from a non-empty cart.
- Each line item must have a valid product ID and a positive integer quantity.
- The system accepts an order only when inventory suffices for all line items.
- On creation success, the order status is **PENDING_PAYMENT**.
- The system holds matching stock quantities for 15 minutes.
- Re-sending the same idempotency key with identical request payload must return the same order without creating another order or holding stock again.
- **OrderCreated** event is emitted after the order is successfully persisted.
- If validation or stock reservation fails, no partial order may be created.

These are specific assumptions for this example. In real projects, hold durations, inventory rules, event emission mechanics, and retry behavior must come from approved requirements.

### 7.1. Input List

| Input | Source | Rules to Verify |
|---|---|---|
| Customer identity | Login session / token | Auth mandatory; do not trust client-declared **customerId** if disallowed |
| Line item list | Request body | Non-empty; each line has product ID and quantity |
| Product ID | Each line item | Must exist and be sellable |
| Quantity | Each line item | Positive integer; within limits and stock |
| Shipping address | Request body or customer profile | Required per policy; valid format and supported zone |
| Idempotency key | Header or request field | Must be handled consistently on request retries |
| Current inventory | Inventory service | Must suffice for full order per reservation rules |

Values to test include empty cart, non-existent product, zero quantity, negative quantity, quantity equal to stock, quantity exceeding stock, and missing login authorization. For idempotency keys, test a fresh key, a reused key with identical payload, and a reused key with a different payload. The last case needs a defined outcome, such as rejecting due to payload conflict.

### 7.2. Output List

| Branch | Expected Output |
|---|---|
| Order created successfully | Order ID, status **PENDING_PAYMENT**, total amount, currency, and line summary |
| Missing authentication | Rejection response per auth contract; no order data returned |
| Invalid product | Deterministic error code; indicates affected line or product ID if supported |
| Invalid quantity | Deterministic error code; no order created |
| Insufficient stock | Rejection response; stock details per published policy |
| Resent with same key and payload | Returns ID/result of already-created order per idempotency contract |
| Resent with same key but different payload | Conflict error if this is the confirmed rule |

When verifying total amounts, check per-line and order-level arithmetic, rounding rules, taxes, shipping fees, and discounts if in scope. If requirements omit calculation rules, clarify before judging any value correct.

### 7.3. State List

| State | Event | Condition | Outcome |
|---|---|---|---|
| No order yet | Create order | Valid inputs, full stock held | Order created in **PENDING_PAYMENT** |
| **PENDING_PAYMENT** | Payment succeeds | Payment gateway confirms | Transitions to **CONFIRMED** |
| **PENDING_PAYMENT** | 15 minutes elapse | Payment incomplete | Transitions to **EXPIRED** and releases stock per rules |
| **PENDING_PAYMENT** | Customer cancels | Cancellation permitted | Transitions to **CANCELLED** and releases stock |
| **CONFIRMED** | Cancel order | Per post-confirmation policy | Requires dedicated rule |
| **EXPIRED** | Late payment callback arrives | Order already expired | Requires late-transaction rule |

Test cases cover creating an order in initial state, successful payment, expiration, valid cancellation, attempting payment or cancellation in disallowed states, duplicate callbacks, and late callbacks. For branches lacking rules, log them as items needing confirmation rather than inventing expectations.

### 7.4. Side Effect List

| Side Effect | When It Occurs | Verification Method |
|---|---|---|
| Write order record | On successful order creation | Read back order by **orderId**; verify data and status |
| Reserve inventory | When order creation criteria pass | Check reservation record and available quantity |
| Emit **OrderCreated** | After order is persisted | Inspect event log, payload, and emission count |
| Release stock | When order cancels or expires per rule | Verify reservation closed and available stock restored |
| Record idempotency key | Upon receiving request | Verify duplicate request creates no duplicate order or reservation |

Also test cases where side effects must NOT occur. For example, an unauthenticated request or negative quantity must create no order record, reserve no stock, and emit no **OrderCreated** event. These assertions are as important as checking error messages.

### 7.5. From Lists to Test Cases

| ID | Scenario / Data | Output Checks | State and Side Effect Checks |
|---|---|---|---|
| TC-ORD-01 | Valid user, cart has item with sufficient stock | Returns **orderId**, total, and **PENDING_PAYMENT** | One order exists; exact stock held; one **OrderCreated** emitted |
| TC-ORD-02 | Empty cart | Returns error per contract | No order created, no stock held, no event emitted |
| TC-ORD-03 | Quantity equals 0 | Returns invalid-data error | No business mutations |
| TC-ORD-04 | Quantity equals exact available stock | Succeeds if policy allows full reservation | Exact stock held; remaining available stock equals 0 |
| TC-ORD-05 | Quantity exceeds stock by one unit | Returns insufficient-stock error | No partial order created; no dangling reservation |
| TC-ORD-06 | Same idempotency key and payload resent | Returns existing order result per contract | Single order, single business stock hold |
| TC-ORD-07 | Same idempotency key with different payload | Returns conflict error if rule confirmed | No second order created |
| TC-ORD-08 | Create order successfully then let hold expire | Query shows **EXPIRED** status | Reservation released exactly once |
| TC-ORD-09 | Request lacks order-creation permission | Returns auth/authz error | No order saved, no stock held, no event emitted |

This suite verifies all four perspectives together. A single test case may hold multiple assertions, kept distinct so failures immediately indicate whether the bug lies in response, state, or side effects. For integration tests, retain order, reservation, and event IDs to cross-reference components.

## 8. Turning Lists into Test Design Techniques

The four lists feed directly into technique selection. Different structures suit different techniques:

| Listed Information | Typically Suitable Technique | Example |
|---|---|---|
| Inputs with value domains | Equivalence partitioning | Valid and invalid quantities |
| Inputs with limits | Boundary value analysis | Quantity 0, 1, maximum, and over-maximum |
| Multiple inputs affecting one decision | Decision tables | Logged in, valid product, sufficient stock, supported address |
| States and events | State transition testing | Pending-payment order moving to confirmed, canceled, or expired |
| High-impact side effects | Risk-based testing | Double reservation, duplicate events, unreleased stock |
| Retry- or concurrency-dependent behavior | Integration, idempotency, and race testing | Retrying identical requests; two requests competing for last stock |

Not every technique is needed for every requirement. Match techniques to data traits, decision logic, entity lifecycles, and failure consequences. Low-risk descriptive fields may need only basic format validation; side effects impacting money or inventory require deeper tests with evidence from linked systems.

## 9. Traceability Recording Template

Use the following table in requirement analysis docs or test management tools. Each row describes one verifiable behavior or rule.

| Record Field | Content to Fill |
|---|---|
| Requirement ID | Source requirement or acceptance criterion ID |
| Actor / Trigger | Who or which event initiates processing |
| Input | Fields, sources, types, required/optional, value domains |
| Preconditions | States and conditions required prior to execution |
| Output | Success response, error response, result codes |
| State transition | Prior state, event, guard, next state |
| Side effects | Mutated data, resources, integrations, events, notifications |
| Failure behavior | What happens when individual steps or dependencies fail |
| Observability | Where to collect evidence and how to verify |
| Risk / Priority | Impact, likelihood, and priority level |
| Test condition / Test case | Links to test conditions and test cases |

This template supports backward tracing from test cases to requirements and forward tracing from requirements to evidence. When a case fails, the team sees which part of the contract broke. When a requirement changes, links highlight which inputs, outputs, states, side effects, and test cases need review.

## 10. Easily Overlooked Areas

| Overlooked Area | Why It Creates Risk | Review Question |
|---|---|---|
| Context absent from payload | Outcomes depend on permissions, config, time, or existing data | What external sources beyond the request does this feature rely on? |
| Default values | Omitting a field may behave differently from sending empty values | Do omitted, **null**, empty string, and default value behave differently? |
| Error branches | Describing only happy paths leaves rejection cases without an oracle | What does each invalid condition return, and does it change data? |
| Intermediate states | Async flows can stall or transition out of order | What pending, timeout, retry, and terminal states exist? |
| Duplicate side effects | Retries or duplicate callbacks can multiply effects | When the same request or event arrives multiple times, how many effects occur? |
| Partial failures | One service succeeds while another fails, leaving inconsistent state | Which changes are rolled back or compensated? |
| Observability | Without evidence, behavior beyond the response cannot be verified | Are there read APIs, logs, events, or correlation IDs to inspect? |
| Concurrency | Individually valid requests running together can break invariants | What happens when two actions contend for the same resource? |

In particular, identify business invariants: conditions that must always hold after every valid operation. For example, reserved stock must not exceed sellable stock; one idempotency key cannot create multiple orders; one order cannot be both **CONFIRMED** and **CANCELLED**. Invariants give tests clear targets for concurrency, retries, and partial failures.

## 11. Pre-Test-Design Review Checklist

**Inputs**
- Are direct data, context, permissions, config, and existing states listed?
- Are types, formats, units, default values, and valid domains defined?
- Are required, optional, and derived fields distinguished?
- Are cross-field relationships and dependencies identified?

**Outputs**
- Are success branches, error branches, and async outcomes described?
- Are structures, result codes, precision, and availability timing defined?
- Are precedence rules stated when multiple errors occur together?

**States**
- Are initial, intermediate, and terminal states listed?
- Are events, guards, and permissions defined for each transition?
- Have prohibited transitions, duplicate, late, and competing events been examined?

**Side Effects**
- Are data changes, resources, integrations, events, and notifications listed?
- Are timing, occurrence counts, and trigger conditions specified?
- Are retry, idempotency, rollback, or compensation rules defined?
- Is verification evidence defined for both allowed side effects and prohibited occurrences?

**Traceability and Risk**
- Does each rule have an ID or link to its source requirement?
- Are ambiguities logged as questions requiring confirmation?
- Have high-consequence side effects been risk-assessed and prioritized?
- Can you trace from requirements to test conditions, test cases, and execution results?

## 12. Conclusion

Listing inputs, outputs, states, and side effects lets testers view a feature as a complete behavioral contract. Inputs define what data the system accepts and relies upon. Outputs define observable results. States describe lifecycles and permitted transitions. Side effects reveal how related data, resources, and systems are impacted.

When all four categories are clearly documented, testers can derive test conditions, pick fitting techniques, and write test cases with concrete expected results. Maintaining traceability from requirements to execution evidence exposes gaps, aids change impact assessment, and keeps testing focused on high-risk behavior.
