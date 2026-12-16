# Analyzing Preconditions, Postconditions, and Invariants

## Objectives and Scope

In test design, business requirements must be expressed as verifiable conditions. Three concepts—**precondition**, **postcondition**, and **invariant**—help define which state allows an operation to begin, which outcomes must be guaranteed after the operation, and which properties must always hold throughout the lifecycle of data or a workflow.

Within **VALIDATION_TESTING_TEST_DESIGN**, analyzing these three concepts bridges requirements and business rules to test cases with clear inputs, expected results, and traceability links. Explicit analysis helps teams uncover missing conditions, conflicting rules, and easily overlooked failure cases.

After this lesson, learners can:

- Distinguish preconditions, postconditions, and invariants.
- Identify conditions tied to actors, data, state, and environment.
- Write an operation contract covering both success outcomes and failure cases.
- Translate conditions into test cases with data, execution steps, and expected results.
- Use invariants to verify consistency across multiple operations and state transitions.
- Link conditions to requirements, risks, and test evidence.

## 1. Three Foundational Concepts

### 1.1. Precondition

A precondition is what must be true **before an operation is executed** so that it can run under the defined contract. Preconditions may relate to:

- **Actor and permissions:** the user is logged in, the account is active, and it holds permission to perform the action.
- **Input data:** required fields have values, data types and formats are valid, and quantities lie within allowed domains.
- **Current state:** the order is pending payment, the record is unlocked, or the resource is unreserved.
- **Business conditions:** quota/balance is sufficient, the product is active for sale, or the promo code is valid.
- **Environment and dependencies:** required services are available, configuration is appropriate, or the session has not expired.

For example, a "place order" operation may require an authenticated user, a cart containing at least one item, sufficient stock per item, and a shipping address within the supported service area.

Preconditions must be written specifically enough for others to determine how to construct data that satisfies or violates each condition. "Valid user" is too vague without defining what makes an account valid. It can be broken down into: the account exists, is verified, is not locked, and has permission to create orders.

Preconditions also establish responsibility boundaries. If an operation is meant to be called only when preconditions hold, the contract might not promise a business outcome when they fail. In real products, however, requirements usually must specify clearly that the system rejects the call, which error code it returns, and whether any data may be modified when invalid input arrives. This is a key part of negative test design.

### 1.2. Postcondition

A postcondition is what must be true **after an operation completes**, assuming preconditions were met and the operation executed per contract. Postconditions describe observable results, such as:

- Return values or API responses.
- The entity's new state.
- Data created, updated, or preserved unchanged.
- Effects on related resources.
- Emitted events or notifications.
- Guarantees of consistency and uniqueness.

For example, when placing an order succeeds:

- The system returns a unique order ID.
- The order is created with status **PENDING_PAYMENT**.
- Line items store the exact product, quantity, and unit price at order time.
- Total payable amount is calculated per published rules.
- Required item quantities are reserved per the inventory policy.

Postconditions should describe verifiable outcomes. "Order is created successfully" lacks sufficient detail if it omits expected status, identifier, total amount, and inventory effect.

An operation can have **success postconditions** and **failure postconditions**. For example, if the cart is invalid, the system returns an appropriate error, creates no order, and reserves no stock. Failure conditions must be explicitly documented in requirements because not all failures have identical effects: a validation error may change no data, whereas a request interrupted after recording a transaction may require compensation or status lookup.

For asynchronous operations, distinguish immediate results from final results. An API may return a request ID with status **PROCESSING**; the immediate postcondition is that the request was accepted, while the final payment outcome is determined only after receiving the payment gateway callback or processing events. Do not require the final state to appear immediately if the architecture specifies asynchronous processing.

### 1.3. Invariant

An invariant is a property that must always hold across all valid states of an entity or business domain. An invariant is not tied to just one operation; it must be preserved whenever valid operations mutate state.

Examples in order and inventory management:

- Quantity on every order line must be a positive integer.
- Order total is non-negative and equals the result computed by the business formula.
- Available stock quantity must never be negative.
- Every order has a unique identifier.
- Order status must belong to the allowed set of states.
- A successful payment transaction must reference the exact order and amount for that transaction.

Invariants catch defects not only in a single API's output, but also in data across a sequence of operations. For example, an order cancellation operation might return success while failing to release reserved stock. A test case checking only the response would miss that bug; checking the inventory invariant after cancellation exposes it.

Invariants must be defined at the right scope. A property may be an invariant of an order line, a single order, the entire warehouse, or a payment workflow. For transactional systems, clarify whether the invariant must hold at all instants or across all committed, externally observable states. A system may pass through internal intermediate states while a transaction is in flight, but must never expose or durably persist an invalid intermediate state in violation of the contract.

## 2. Relationship Among Preconditions, Postconditions, and Invariants

These three concepts are related yet answer different questions:

| Concept | Question | Timing / Scope |
|---|---|---|
| Precondition | What must hold to begin the operation? | Immediately before the operation. |
| Postcondition | What must hold when the operation finishes? | After the operation succeeds or fails per contract. |
| Invariant | Which property must always hold across every valid state? | Throughout the lifecycle of the entity or business domain. |

An operation's contract can be expressed using a Hoare triple:

\[
\{P\}\; Operation \;\{Q\}
\]

Where P is the precondition, Operation is the action, and Q is the postcondition. When considering invariant I, we ensure the initial state satisfies I and that after every valid operation, the new state still satisfies I. This requirement can be conceptualized as:

\[
P \land I \quad\xrightarrow{\ Operation\ }\quad Q \land I
\]

This expression is a way to model contracts; it does not replace defining details of errors, transactions, concurrency, or asynchronous outcomes. In practice, one operation may have multiple preconditions, multiple postconditions, and distinct postconditions per branch.

Example for a "pay for order" operation:

- **Preconditions:** the order exists, belongs to the current user, is in a payable state, the payable amount is determined, and the payment method is supported.
- **Success postconditions:** a successful payment transaction is linked to the exact order; amount and currency match; order status is updated per workflow.
- **Invariants:** one transaction cannot be recorded against two different orders; transaction amount is non-negative; provider transaction IDs are handled per defined uniqueness rules.

If preconditions are not met, the operation must follow the specified rejection branch. If payment fails, the system must preserve state and data per error rules. If the same payment notification arrives multiple times, uniqueness invariants and anti-duplication rules must continue to hold.

## 3. Process for Analyzing Requirements into Conditions

Analyze per operation or business event rather than merely reading requirements as general prose.

### Step 1: Identify Actors, Goals, and Entities

Clarify who performs the action, which entities the action affects, and what business outcome must be achieved.

Example:

- Actor: logged-in customer.
- Action: create order from cart.
- Entities: cart, order, products, inventory, and shipping address.
- Goal: record a valid order and reserve required quantities.

When multiple actors exist—such as customers, operations staff, and payment systems—distinguish each party's permissions and responsibilities.

### Step 2: Identify Initial State and Preconditions

Ask: before the operation begins, what must be true? Check across each category:

1. Account and access permissions.
2. Required data and formats.
3. Current entity state.
4. Business rules and quotas.
5. Conditions from dependent systems.
6. Timing, session, or configuration conditions.

Do not bundle independent conditions into one vague sentence. Separating conditions enables designing test cases for each valid and invalid class as well as high-risk combinations.

### Step 3: Identify Post-Operation Outcomes

For every success, failure, and exception branch, ask:

- What response is returned?
- Which state does the entity transition to?
- Which data is created, updated, or left unchanged?
- How do related resources change?
- Are external events, notifications, or side effects emitted?
- Do outcomes appear immediately or after asynchronous processing?

Explicitly define postconditions for failure branches as well. In particular, determine whether the operation is atomic: if one step in the workflow fails, must prior changes be rolled back?

### Step 4: Identify Invariants

Examine data and state across multiple different operations. Useful questions include:

- Which values must never be negative or null/empty?
- Which relationships between fields must always hold?
- May an identifier appear more than once?
- Which states may transition to which other states?
- Which data must remain consistent across two systems?
- What must hold when operations are retried or executed concurrently?

Invariants often surface in data rules, business domain models, database constraints, API contracts, and operational policies. Identify the authoritative source whenever descriptions disagree.

### Step 5: Clarify Violations and Exceptions

Do not test only when all conditions are satisfied. Analyze:

- One condition fails.
- Multiple conditions fail simultaneously.
- Data changes between validation time and commit time.
- Events arrive late, duplicated, or out of order.
- A dependent service drops connection or responds slowly.
- Operations are submitted concurrently.
- A user attempts an action after the entity has already transitioned state.

For each case, determine expected results, error codes or messages, final state, and permitted side effects.

### Step 6: Convert to Test Conditions and Traceability Links

Attach each condition to a requirement or rule ID. From there, build test conditions, test cases, and corresponding evidence. When a condition changes, traceability links show which cases need updating or re-execution.

## 4. Analysis Example: Creating an Order from a Cart

Suppose an e-commerce system has the following illustrative rules:

- Only logged-in customers with active accounts may create orders.
- The cart must contain at least one line item.
- Each line's quantity must be a positive integer and not exceed reservable quantity.
- The shipping address must be within the supported service area.
- Unit prices come from authoritative server-side data at order-creation time.
- On success, the system creates the order in **PENDING_PAYMENT** status and reserves stock consistently.
- Total amount is calculated as: item subtotal minus discount, plus shipping fee and tax per policy.

These rules are assumptions for a learning example; real projects must substitute approved policies and requirement IDs.

### 4.1. Preconditions

| ID | Precondition | Verification Method |
|---|---|---|
| P-01 | User is authenticated. | Valid session or token. |
| P-02 | Account is active and authorized to create orders. | Account status and current permissions. |
| P-03 | Cart has at least one line item. | Line item count greater than or equal to one. |
| P-04 | Each product is sellable and requested quantity is a positive integer. | Product status and quantity data. |
| P-05 | Reservable inventory is sufficient for requested quantities at commit time. | Inventory check via appropriate synchronization or locking mechanism. |
| P-06 | Shipping address is valid and inside the service area. | Address structure and delivery zone checks. |

Condition P-05 must hold at inventory-update time, not just when the user opens the cart. If two customers order the last unit simultaneously, an earlier inventory check may become stale. Therefore, the reservation operation must handle concurrency appropriately and protect the inventory invariant.

### 4.2. Postconditions

| ID | Postcondition on Successful Order Creation | Verification Method |
|---|---|---|
| Q-01 | A new order with a unique identifier is created. | Response and order record. |
| Q-02 | The order's initial status is **PENDING_PAYMENT**. | Stored status and response. |
| Q-03 | Line items store the exact product, quantity, and server-confirmed unit price. | Cross-check order details with source data at order time. |
| Q-04 | Total amount matches the specified formula and rounding rules. | Independent calculation from monetary components. |
| Q-05 | Required quantities are reserved exactly once per inventory policy. | Compare reserved counts before and after the operation. |

Failure postconditions must be specified separately. For example, if the cart has no line items, the system returns a validation error, creates no order, and leaves reserved quantities unchanged. If an error occurs while recording the order after stock was reserved, requirements must define rollback or compensation to avoid holding stock without a valid order.

### 4.3. Invariants

| ID | Invariant | Testing Significance |
|---|---|---|
| I-01 | Quantity per order line is a positive integer. | No line items with zero, negative, or fractional quantities. |
| I-02 | Order total is non-negative and matches the agreed formula. | No discrepancy between line details and order total. |
| I-03 | Available stock is non-negative. | Never reserve more than supply capacity. |
| I-04 | Each order ID references exactly one order. | Never create two distinct orders sharing the same identifier. |
| I-05 | Order status belongs to the valid state set and transitions only via allowed rules. | No unknown states or invalid workflow transitions. |
| I-06 | A successful payment transaction references the exact order and payable amount. | No payment logged against the wrong order or wrong amount. |
| I-07 | Within the defined idempotency key scope, resending the same request creates no extra order or duplicate reservation. | Compare order counts and reserved quantities after retries. |

For I-03, the team must clearly define how inventory is calculated. If on_hand is physical stock and reserved is held quantity, a verification formula may be:

\[
available = on\_hand - reserved \geq 0
\]

If the system also tracks inbound stock, damaged goods, or multiple warehouses, the formula must reflect actual allocation policy. Do not guess formulas from field names.

For I-02, clarify the order of applying discounts, tax, shipping fees, and rounding rules. For example:

\[
total = subtotal - discount + shippingFee + tax
\]

This formula is valid only if business policy defines these components in that exact order and calculation method. Test cases must use approved rules as the authoritative baseline.

## 5. Translating Conditions into Test Cases

Once you have P, Q, and I, construct test cases along three directions:

1. **Test preconditions:** set up state and data that satisfy or violate each condition.
2. **Test postconditions:** run valid operations and verify responses, data, and side effects.
3. **Test invariants:** verify properties hold before and after one or more operations, including under errors, retries, or concurrency.

Example test cases:

| Test Case ID | Objective / Data | Expected Result |
|---|---|---|
| TC-ORD-001 | Active account, cart with one product, sufficient stock, valid address. | Order created; status **PENDING_PAYMENT**; line details and total accurate. |
| TC-ORD-002 | Unauthenticated user submits order creation request. | Request rejected per auth contract; no order created and no stock reserved. |
| TC-ORD-003 | Empty cart. | Appropriate business error returned; no order created; reserved stock unchanged. |
| TC-ORD-004 | Requested quantity equals exact reservable stock. | Order created successfully; exact quantity reserved; available stock remains non-negative. |
| TC-ORD-005 | Requested quantity exceeds reservable stock by one unit. | Rejected per inventory rule; no valid order created and no contract-violating partial reservation. |
| TC-ORD-006 | Client submits unit price lower than server price. | Server uses authoritative price; total and order details are not manipulated by client input. |
| TC-ORD-007 | Resend identical order creation request with the same idempotency key. | System follows deduplication contract: no duplicate order and no double reservation. |
| TC-ORD-008 | Two customers concurrently order the last available unit. | At most one request succeeds in reserving; available stock remains non-negative; other request follows rejection or waitlist policy. |
| TC-ORD-009 | Order recording step fails after reservation begins. | System rolls back or compensates per contract; leaves no orphaned stock reservation without a valid order. |

The results in this table are examples. If the system allows temporary reservations prior to finalizing an order, or uses asynchronous compensation workflows, adjust expected results to match the approved design. Test cases must verify both the final state and the completion deadline of that workflow.

### 5.1. Combining Design Techniques

Preconditions, postconditions, and invariants combine naturally with several techniques:

- **Equivalence partitioning:** split accounts into active, locked, unauthenticated; split quantities into valid, zero, negative, wrong type.
- **Boundary value analysis:** test quantity equal to 1, equal to available stock, and one unit above limit; test maximum caps if any.
- **Decision tables:** combine account status, inventory, address, and permissions to determine acceptance or rejection.
- **State transition testing:** test order transitions from **PENDING_PAYMENT** to allowed states; verify invalid events do not break invariants.
- **Use case testing:** execute end-to-end flows for placing orders, canceling orders, failed payments, and retries.
- **White-box testing:** add branch coverage across validation, reservation, order persistence, and rollback logic.
- **Exploratory testing and error guessing:** try duplicate requests, connection drops, stock changes between checks, or missing data.

You do not need every technique for every condition. Choose techniques based on rule nature, risk level, and defect-detection power.

## 6. Testing Invariants Across Operation Sequences

An invariant often reveals defects only when an entity undergoes multiple changes. Therefore, test sequences of operations rather than isolated API calls alone.

Example order lifecycle sequence:

| Step | Action | Post-Action Checks |
|---|---|---|
| 1 | Create order successfully. | Valid order exists; quantity reserved; total accurate. |
| 2 | Payment fails. | Status and reserved quantity follow retry or expiration policy. |
| 3 | Retry payment. | No duplicate transaction created; amount still matches order. |
| 4 | Validly cancel order. | Order moves to permitted status; reserved quantity released exactly once. |
| 5 | Resend stale cancellation or payment event. | Duplicate handled per contract; does not make stock negative or cause duplicate mutations. |

Test questions to answer:

- Does the invariant hold before starting?
- Does every valid operation preserve the invariant?
- When an operation fails, does data return to a valid state?
- When an event is resent, does the system create duplicate side effects?
- Under concurrent operations, does the final outcome still satisfy the invariant?
- When a dependent service recovers, does data synchronize per rules?

For invariants spanning multiple systems, identify the consistency model. Some systems guarantee atomic updates within one transaction; others use events and accept eventual consistency within a time bound. In the latter case, requirements must state which intermediate states are permitted, completion conditions, and convergence time limits. Test cases must verify both final state and committed deadlines.

## 7. Writing Clear and Traceable Conditions

A well-defined condition should have an ID, scope, source requirement, and verification method. Use this structure:

| Field | Content |
|---|---|
| Condition ID | Unique ID, e.g., P-ORD-01, Q-ORD-02, or I-INV-03. |
| Type | Precondition, postcondition, or invariant. |
| Description | A clear statement verifiable as true or false. |
| Scope | Applicable actor, entity, operation, or data domain. |
| Source | Requirement ID, business rule, or acceptance criterion. |
| Verification method | Data fields, responses, states, events, or calculations to check. |
| Violation cases | Data or states that fail the condition. |
| Related test cases | Test cases verifying the condition. |
| Risk | Consequence if the condition is violated. |

Example traceability matrix:

| Requirement | Conditions | Illustrative Test Cases |
|---|---|---|
| REQ-ORD-01: Only active accounts may create orders | P-01, P-02 | TC-ORD-001, TC-ORD-002 |
| REQ-ORD-02: Cart must contain items | P-03 | TC-ORD-001, TC-ORD-003 |
| REQ-INV-01: Do not reserve beyond stock | P-05, I-03 | TC-ORD-004, TC-ORD-005, TC-ORD-008 |
| REQ-ORD-03: New orders start pending payment | Q-01, Q-02, I-05 | TC-ORD-001 |
| REQ-ORD-04: Order total follows formula | Q-03, Q-04, I-02 | TC-ORD-001, TC-ORD-006 |
| REQ-ORD-05: Duplicate requests cause no duplicate effects | I-07 | TC-ORD-007, TC-ORD-009 |

One requirement can link to multiple conditions, and one condition can be tested by multiple test cases. A bidirectional traceability matrix exposes:

- Requirements lacking test conditions.
- Conditions lacking test cases.
- Test cases lacking clear links to requirements or risks.
- Invariants left unchecked after operations capable of mutating them.

When requirements change, review both linked conditions and test cases. Do not update input data alone; expected results, failure conditions, and invariants may change as well.

## 8. Risk-Based Prioritization

Not all conditions have equal impact. Prioritize conditions whose violation can cause severe harm or affect many workflows.

| Condition Group | Typical Risk | Prioritization Approach |
|---|---|---|
| Permissions and authentication | Unauthorized users create or modify data. | Test valid roles, invalid roles, and per-resource permissions early. |
| Inventory and resources | Over-reservation, double allocation, or data loss. | Test boundaries, concurrency, and mid-workflow failure scenarios. |
| Money and payments | Wrong charges, misapplied payments, or duplicate entries. | Test formulas, currencies, rounding, idempotency, and reconciliation. |
| Business state | Illegal state transitions or skipped mandatory steps. | Test valid transitions, invalid transitions, and late-arriving events. |
| Low-impact content | Display discrepancies or secondary info. | Test according to assessed scope and impact. |

Risks can be ranked by likelihood and impact using an agreed scale. Scores help order execution, but must be combined with defect history, complexity, recent changes, and system dependencies.

Invariants covering money, inventory, access permissions, and uniqueness generally carry broad impact. A defect in these properties can corrupt many operations and records. Therefore, check them at key state transitions and after failure or retry flows.

## 9. Common Analysis Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing vague preconditions like "valid data". | Cannot determine test data to prepare or cases to reject. | Separate data types, value ranges, states, and business rules. |
| Documenting only success postconditions. | Misses effects on failure or interruption. | Specify outcomes for success, rejection, and mid-flow failures. |
| Confusing preconditions with invariants. | Checks only initial state, missing bugs emerging after sequences. | Bind invariants to all valid states and check after mutating operations. |
| Describing invariants without scope. | Unclear whether to check one record, one transaction, or the whole system. | State entity, observation moment, and consistency boundary. |
| Checking API responses without checking data. | Misses cases returning success while recording wrong or incomplete effects. | Verify response, durable data, and related events. |
| Assuming operations always run sequentially. | Misses race conditions and concurrent submission bugs. | Design concurrency tests for limited resources and critical updates. |
| Leaving async outcomes undefined. | Tests fail by checking final state too early or miss hung workflows. | Specify immediate state, final state, and completion deadline. |
| Failing to link conditions to requirements. | Difficult to assess impact when business rules change. | Use condition IDs and a bidirectional traceability matrix. |

## 10. Pre-Test-Case Creation Review Checklist

Before turning analysis into test cases, confirm:

- [ ] Actors, entities, and operations are identified.
- [ ] Each precondition is testable and has data to satisfy or violate it.
- [ ] Success postconditions clearly describe responses, states, and data effects.
- [ ] Rejection and failure branches have concrete expected results.
- [ ] Invariants have explicit scope and applicability timing.
- [ ] Boundary values, condition combinations, and state transitions are examined.
- [ ] Retries, out-of-order events, and concurrency are analyzed where risky.
- [ ] Immediate and final outcomes are defined for asynchronous workflows.
- [ ] Each condition links back to a source requirement or rule.
- [ ] Each critical condition has appropriate test cases and verification evidence.

## Conclusion

Preconditions define the state required to start an operation; postconditions define the outcomes required when the operation finishes; invariants define properties that must be preserved across every valid state. Analyzing each separately clarifies operation contracts, error branches, and data relationships.

When conditions are written concretely, tagged for traceability, and translated into test cases with verifiable inputs and expected results, the testing team can catch defects in single operations as well as long mutation sequences. Verifying invariants across success, failure, retry, and concurrent flows strengthens the trustworthiness of test evidence.
