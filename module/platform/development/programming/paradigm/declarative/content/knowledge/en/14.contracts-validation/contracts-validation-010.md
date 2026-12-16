# Distinguishing Validating Data from Executing Business Actions

A request may be syntactically valid, conform to schema, and contain complete information, yet the action requested by the user is still not permitted. For example, a money transfer command has a valid amount and two well-formatted account IDs, yet the source account may lack sufficient balance; the sender may lack permission; or the transaction may have already been processed earlier.

Therefore, we must distinguish **validation** (*checking validity*) from **business action execution**. Validation evaluates data or a request against defined conditions. Execution carries out a command that changes business state or external systems.

The two steps are often related, yet not synonymous. A request passing validation is not guaranteed to succeed on execution; conversely, an action may need to recheck conditions right at write time to avoid data changing between check time and execution time.

## 1. Two Different Questions

Validation and execution answer two different questions:

- **Validation:** Does this request have the right shape, satisfy conditions, and qualify under the current checking context?
- **Execution:** Does the system carry out the requested command, update state, and handle related effects?

For example, an order-placement request:

```json
{
  "customerId": "C1024",
  "items": [
    { "productId": "P10", "quantity": 2 }
  ],
  "shippingAddressId": "ADDR-8"
}
```

Validation may check:

- JSON has valid structure and data types.
- `customerId`, `productId`, and `shippingAddressId` have valid formats.
- Each `quantity` is a positive integer.
- The customer exists and is active.
- The address belongs to the customer or is allowed for use.
- The product is currently permitted for sale.

Execution may:

- Confirm prices and quantities against effective data.
- Reserve or deduct inventory.
- Create the order.
- Record payment or create a payment request.
- Emit events to send emails, update shipping, or notify other systems.

A request may pass initial checks yet fail when reserving stock because another order just took the remaining quantity. That is not contradictory: validation evaluated a state at check time, while execution must protect the condition at data-mutation time.

## 2. Validation Is Typically Condition Evaluation; Execution Is a Command

In system design, validation is usually structured as condition evaluation returning a result. Given the same data and context, checks should produce explainable, testable outcomes.

Execution is usually represented by a command: `PlaceOrder`, `TransferFunds`, `ApproveInvoice`, or `CancelBooking`. A command expresses intent to change state.

```text
Request / Command
       |
       v
Parse + Schema Validation
       |
       v
Domain / Policy Validation
       |
       v
Check result
   |           |
   | valid     | invalid
   v           v
Execute      Return structured error
   |
   v
State change
   |
   v
Commit / Events / Side effects
```

The diagram shows a common organization. In real systems, certain checks must be repeated or placed inside the transaction to ensure safety when data changes concurrently.

### 2.1. Validation Should Not Silently Perform Actions

A function named `validateOrder()` should not simultaneously deduct inventory, create orders, charge payments, or send emails. If a function both validates and produces side effects, callers have trouble knowing what happened when it fails midway.

Separating responsibilities helps:

- Check data without creating business mutations.
- Display errors before users confirm actions.
- Reuse rules across APIs, UIs, batch jobs, and admin tools.
- Test conditions without mocking every external integration.
- Clarify transaction boundaries and commit points.

This does not mean every validation has strictly zero I/O. A check may read from a database or call a lookup service. However, clearly distinguish **reading to evaluate** from **writing to mutate**, while understanding that read data may change before execution.

### 2.2. Execution Is Not Just Calling One Function

A business action may involve multiple coordinated steps:

- Rechecking conditions at write time.
- Updating one or more aggregates or tables.
- Writing history/audit records.
- Writing events to an outbox.
- Committing the transaction.
- Dispatching events to external systems.

Therefore, execution needs a clear contract for atomicity, retryability, error handling, and result states.

## 3. Distinguishing Types of Conditions to Check

Not all validations share the same information source or timing.

| Check Type | Example | Typical Execution Location |
|---|---|---|
| Syntax/parse | JSON with misplaced braces | Parser before constructing request object |
| Schema | Missing `customerId`, `quantity` is a string | API boundary, DTO, or schema validator |
| Static domain rules | Quantity must be greater than 0 | Domain value object or validator |
| Current-state rules | Order can only be cancelled while `PENDING` | Domain service/aggregate, inside an appropriate transaction |
| Authorization | Does caller have permission to approve this invoice? | Security/policy layer and resource checks |
| Concurrency conditions | Inventory still sufficient at deduction time | Database transaction, locks, or conditional updates |
| Integration conditions | Payment provider accepts transaction | Execution workflow and external response handling |

### 3.1. Static Checks and State-Dependent Checks

Some conditions depend only on the request, e.g., `quantity` must be a positive integer. These can be checked before accessing data.

Some conditions depend on mutable state, e.g., inventory, balance, active permissions, or order status. Check results can become stale right after reading.

### 3.2. Authorization Does Not Equal Schema Validation

A schema can verify `actorId` is a valid string, yet cannot conclude from that alone that the sender is allowed to modify a resource. Authorization requires authenticated identity, permissions, resource relationships, and current policies.

Do not trust `userId`, `role`, or `isAdmin` sent by the client as proof of authority. Such data must be established from a trusted security context.

## 4. Action Contracts: Preconditions, Postconditions, and Invariants

A precise way to describe an action is stating its preconditions, postconditions, and invariants to preserve.

- **Precondition:** condition that must hold before the action runs.
- **Postcondition:** condition guaranteed after the action completes successfully.
- **Invariant:** condition that must always hold for valid domain states.

Example money transfer command:

**Preconditions:**

- Source and destination accounts exist and are active.
- Caller has permission to use the source account.
- Amount is greater than 0.
- Available balance covers the amount and fees.

**Postconditions on success:**

- Source balance decreases by amount and fees.
- Destination balance increases by received amount.
- One transfer transaction is recorded.

**Invariants:**

- Never create a transaction with negative or zero amount.
- Never let source balance exceed the defined overdraft limit.
- One idempotency key represents only one logical request within its defined scope.

Validation can check some preconditions beforehand. Execution must ensure critical preconditions still hold at update time and postconditions hold after commit.

## 5. Example: Validating an Order vs. Executing an Order

Suppose a product has 8 units remaining. A customer sends a request to buy 3 units.

### 5.1. Initial Validation

```java
ValidationResult validate(PlaceOrderRequest request) {
    if (request.items().isEmpty()) {
        return ValidationResult.invalid("ORDER_ITEMS_REQUIRED");
    }

    for (OrderItemRequest item : request.items()) {
        if (item.quantity() <= 0) {
            return ValidationResult.invalid("QUANTITY_MUST_BE_POSITIVE");
        }

        if (!productCatalog.isSellable(item.productId())) {
            return ValidationResult.invalid("PRODUCT_NOT_SELLABLE");
        }
    }

    return ValidationResult.valid();
}
```

This is illustrative code. It checks structure and some lookup conditions. Even if inventory were checked here, the result would still only be an observation at read time.

### 5.2. Execution Must Reserve Stock Atomically

Do not follow a plain sequence of "read inventory, see enough, then subtract" when multiple requests can run concurrently. Two requests both reading 8 units and each wanting 6 units could both pass separate checks, leading to a total allocation of 12.

One protection approach is a conditional update in the database:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
```

The application checks the updated row count. If it is 1, the quantity was reserved successfully; if it is 0, the condition no longer holds or the product does not exist. Distinguish those causes if business contracts require different messages.

Creating the order and reserving stock usually belong in the same transaction or a workflow with explicit compensation. The SQL statement above is an illustrative technique; real implementation also depends on schema, isolation level, and reservation model.

### 5.3. Pre-Checking Does Not Replace Write-Time Checking

Initial validation helps report errors early, such as discontinued products or invalid quantities. However, volatile conditions like inventory must be protected right when reserving stock.

This is the difference between pre-check user experience and execution correctness. A system may pre-check many times, yet only an atomic operation or proper transaction protects invariants against competing requests.

## 6. TOCTOU: State Changing Between Check and Use

TOCTOU (*Time Of Check To Time Of Use*) is a bug occurring when a condition is checked at time T1 but state changes before use at T2.

```text
Request A                 Request B
---------                 ---------
Read stock = 8
                          Read stock = 8
Check need 6: pass
                          Check need 6: pass
Subtract 6
                          Subtract 6
```

If the two subtractions are not protected by a transaction or conditional update, the system can oversell inventory.

Solutions depend on the problem:

- Transactions with an appropriate isolation level.
- Row or resource locking during updates.
- Optimistic concurrency via version numbers.
- Conditional updates with predicates inside the write statement.
- Time-limited reservations, later confirmed or released.
- Database constraints protecting invariants at the storage layer.

There is no single universal solution for every workload. Choose based on contention level, transaction duration, retryability, and consistency requirements.

## 7. Actions Are State Transitions, Not Merely Field Checks

Many business rules depend on an object's current state. For example, an invoice may transition from `DRAFT` to `SUBMITTED`, and then to `APPROVED` or `REJECTED`.

An `ApproveInvoice` request may pass schema yet be invalid if the invoice was already cancelled. The domain model can describe allowed state transitions:

```text
DRAFT ----submit----> SUBMITTED
                         |
              +----------+----------+
              |                     |
           approve                reject
              |                     |
              v                     v
          APPROVED               REJECTED
```

Validation can answer "does the invoice currently appear to be in `SUBMITTED` state?". Execution must perform the state transition in a consistency-preserving manner, e.g., conditional update `WHERE status = 'SUBMITTED'` or checking version inside a transaction.

Do not let clients send arbitrary target states like `status: APPROVED` directly to write into the database. Accept a meaningful command (`ApproveInvoice`) and let domain logic decide whether the state transition is valid.

## 8. Validate Early, Decide Finally at the Execution Boundary

A design often has two checking levels:

1. **Pre-validation:** catch early-determinable errors before the user confirms or before starting a transaction.
2. **Execution-time checks:** recheck critical conditions inside the same transaction or atomic operation as the state mutation.

For example, the UI might display "3 items available" based on read quantities. When the user clicks Place Order, the backend must check and reserve quantity inside a transaction. If stock is gone, the backend returns a handleable failure, and the UI refreshes information.

Pre-validation improves responsiveness. Execution-time checks protect invariants. The two steps complement each other.

## 9. Dry-Run, Preview, and Validate-Only

Many systems offer `validate-only`, `dry-run`, or `preview` modes. These modes let users preview intended actions without applying changes.

For example, with configuration deployment:

- Parse and check schema.
- Check policy.
- Compute resources needing modification.
- Compare current state against desired state.
- Return the projected plan.

Dry-run helps with reviews and early error detection, yet does not guarantee subsequent execution will succeed. System state can change, permissions can be revoked, quotas can run out, or external APIs can fail.

### 9.1. Clarify the Scope of Preview Results

Preview results should state clearly:

- Which checking layers ran.
- Which data or state snapshot was evaluated.
- Which conditions could not yet be verified.
- Which changes are projected.
- Whether the result is an estimate or a reservation-backed commitment.

Do not display a generic `"Valid"` badge when only schema was checked if users might interpret it as meaning the action is guaranteed to succeed.

### 9.2. Reservation Is a Separate Action

If resources must remain available after preview, the system can create a reservation. However, reservation mutates state and occupies resources; it is no longer a pure check.

Reservations need expiration times, release mechanisms, expiry handling, and duplicate prevention. API names should reflect the impact clearly, such as `ReserveInventory`, rather than hiding it under a `validate` function.

## 10. Safe Retries and Idempotency

Execution can appear to fail on the client even though the server finished. For instance, the server creates an order and commits, yet the response is lost on the network. The client retries; without duplicate protection, the system might create two orders.

Idempotency ensures multiple submissions of the same logical request produce the effect of one submission within a defined scope.

A request can carry an idempotency key:

```http
POST /orders
Idempotency-Key: 8f2b1d...
Content-Type: application/json
```

The server typically stores the key alongside caller identity, action type, request fingerprint, and processed result. When receiving the same key again:

- If the request matches and already finished, return the stored result.
- If the key matches but payload differs, reject per the contract.
- If the request is still in progress, return an appropriate status or tell the client to retry later.

Key storage must be protected by transactions and unique constraints so two concurrent requests cannot execute simultaneously. Idempotency does not replace validation; it protects execution against retries.

## 11. Transactions and External Side Effects

An action may update the database and then call an external system. If the database commits successfully yet sending the email fails, state can become out of sync.

Do not assume a database transaction can automatically roll back emails, HTTP requests, or payment-provider operations. Side effects outside the database need dedicated strategies.

### 11.1. Transactions for Internal Data Changes

Updates that must succeed together or fail together should be placed in a transaction where possible. For example, creating an order, writing line items, and reserving quantities in the database may require one unified transaction.

### 11.2. Transactional Outbox

A common way to coordinate database updates with event publishing is writing the event into an outbox table within the same transaction as business data. A separate worker reads the outbox and dispatches events to a broker or external service.

```text
Business command
       |
       v
Database transaction
  - update order
  - update inventory
  - insert outbox event
       |
       v
     Commit
       |
       v
Outbox publisher
       |
       v
Message broker / External service
```

An outbox reduces the risk of committed data with lost events. Publishers may send duplicates, so consumers still need idempotent handling or deduplication.

### 11.3. Sagas and Compensation

If an action spans multiple services outside a shared transaction, a saga can be used: each step has a forward action and a compensating action if the workflow cannot complete. Compensation is not a perfect physical rollback; it is a new business action bringing the system back to an acceptable state.

For instance, booking a ticket and charging payment across two services: if payment succeeds yet ticket confirmation fails, the workflow may request a refund. Refunds themselves can fail transiently and need retries, auditing, and workflow state tracking.

## 12. Validation Outcomes and Execution Outcomes Should Be Distinguished

Do not use a single Boolean for every workflow outcome.

Example validation outcomes:

- `VALID`: data passed the executed rules.
- `INVALID`: one or more conditions failed.
- `INDETERMINATE`: unable to conclude due to missing data or unavailable checking services.

Execution outcomes may include:

- `SUCCEEDED`: action completed per contract.
- `REJECTED`: action was not executed due to business conditions.
- `CONFLICT`: state changed or version no longer matches.
- `RETRYABLE_FAILURE`: transient error retryable per policy.
- `FAILED`: uncompletable error not classified as retryable.
- `PENDING`: action accepted, asynchronous workflow not yet complete.

Exact status names vary by system. What matters is not equating "validation passed" with "execution succeeded", or "accepted" with "completed".

### 12.1. Example Responses Separating Both Meanings

Validate-only result:

```json
{
  "validationStatus": "VALID",
  "checks": [
    { "name": "schema", "status": "PASSED" },
    { "name": "customer", "status": "PASSED" },
    { "name": "product", "status": "PASSED" }
  ],
  "execution": "NOT_STARTED"
}
```

Execution result:

```json
{
  "executionStatus": "REJECTED",
  "reasonCode": "INSUFFICIENT_STOCK",
  "message": "The available quantity changed before reservation."
}
```

Both responses can be simultaneously accurate: the request passed earlier checks, yet inventory conditions changed before the reservation executed.

## 13. Connection to Declarative Programming

In declarative programming, we often describe conditions, invariants, desired states, or criteria that a result must satisfy. An engine or runtime is responsible for interpreting the description and performing work per its model.

Validation is where conditions are evaluated: does data meet schema, does state permit transition, do invariants still hold?

Execution is where the system carries out commands: updating data, transitioning state, allocating resources, or calling external services. A declarative description can be used by an engine for planning, yet when applying state, the system must still manage transactions, concurrency, and side effects.

### 13.1. Rules Can Be Declarative, Actions Still Have a Lifecycle

For example, a policy may state:

```text
approveInvoice is allowed when:
  invoice.status == SUBMITTED
  actor has permission "invoice:approve"
  invoice.total <= actor.approvalLimit
```

A policy engine can evaluate conditions and return allow/deny decisions. Yet an `ALLOW` decision does not itself transition the invoice to `APPROVED`. The command handler must still perform controlled state transition, check version, and write audit records.

If conditions change between when the policy returned `ALLOW` and write time, execution must detect conflicts or re-evaluate per the contract. An allow decision is not an indefinite guarantee.

### 13.2. Validation Can Be Used Across Multiple Execution Paths

The same rule can be used by:

- UI to display conditions early.
- API to return input errors.
- Batch jobs to filter records before processing.
- Command handlers to guard actions.
- Policy engines to decide permissions.

However, the final authoritative point must recheck critical conditions at the state-mutation boundary. A UI check cannot replace backend checks.

## 14. Clear API Design Between Validate and Execute

If a product needs to let users pre-check an action, provide separate endpoints:

```http
POST /orders/validate
POST /orders
```

The validate endpoint returns checking results and possibly warnings. The execute endpoint accepts the command, performs final necessary checks, and mutates state.

Another API might share one endpoint with a `dryRun` mode, while making explicit that the mode creates no changes and reserves no resources. If reservation is required, make it a separate action with its own lifecycle and API.

### 14.1. Do Not Let Endpoint Names Mislead

- `GET /orders/validate` is usually unsuitable if the body carries a complex command; choose an appropriate method and contract.
- `POST /orders/validate` should not create orders or reserve stock if its name and docs promise checking only.
- `POST /orders` should clarify whether results return synchronously completed or accepted for asynchronous processing.
- `POST /inventory/reservations` is a side-effecting command and should return a reservation ID and expiration.

### 14.2. Distinguishing Data Errors and State Errors

Different error codes can be used:

- `400` or `422` for data failing request contract/conditions per API convention.
- `403` when the subject is not permitted to perform the action.
- `404` when the resource does not exist or is hidden by policy.
- `409` when current state conflicts with the action or submitted version.
- `503` or an appropriate code when dependent services are temporarily unavailable.

Exact status code choice depends on the API contract; what matters is that clients can distinguish payload fixes, permission errors, state conflicts, and retryable errors.

## 15. Testing Validation and Execution Separately

The two responsibilities require different kinds of tests.

### 15.1. Testing Validation

Verify:

- Valid data is accepted.
- Schema-invalid data is rejected.
- Static domain conditions work properly.
- Disallowed states or policies report proper error codes.
- Multiple independent errors aggregate when appropriate.
- Validators produce no out-of-contract side effects.

For state-dependent checks, use fixtures or test doubles controlling read results. Document clearly which snapshot the result depends on.

### 15.2. Testing Execution

Verify:

- Valid commands produce exact expected state changes.
- Rejected commands leave no partial changes outside the contract.
- Transactions roll back when internal steps fail.
- Two competing commands do not break invariants.
- Resubmitting the same idempotency key does not duplicate effects.
- Outbox events are written in the same transaction and consumers handle duplicates safely.
- Timeouts or external errors transition into trackable states.

### 15.3. Testing TOCTOU and Concurrency

Write integration tests with two concurrent requests competing for one resource. For instance, stock has 5 units and two requests each order 4. Valid outcomes must guarantee total reservations do not exceed 5.

Such tests require a real database or concurrency environment; simple mock repositories rarely prove transactions and locks work properly.

### 15.4. Testing Side Effects

Verify emails, messages, webhooks, or payment calls are dispatched only according to defined states. With a transactional outbox, verify business data and outbox rows commit together. With sagas, test both compensation steps and retries.

## 16. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| A valid request means the action will surely succeed. | State, permissions, or resources can change before execution. |
| Validation and execution are just two names for one function. | Validation evaluates conditions; execution performs commands and side effects. |
| Checking stock before placing an order is enough. | Stock must be protected at reservation/write time via transactions or atomic updates. |
| Dry-run guarantees apply will succeed. | Dry-run reflects only data and conditions observed at check time. |
| A validate function can hold resources without renaming. | Reservation mutates state and must be modeled as a separate command. |
| If the database transaction commits, emails are also sent atomically. | Effects outside the database require outbox, retries, idempotency, or compensation. |
| Once the client validates, the server need not check. | Clients are not trust boundaries; servers must enforce rules. |
| `ALLOW` from a policy remains valid forever. | Permissions and state can change; execution must recheck required conditions. |
| Retrying a command is always safe. | Idempotency or deduplication is required to prevent repeated execution. |

## 17. Design Process from Validation to Execution

When implementing a business action, follow these steps:

1. **Define the command:** clarify mutation intent, subject, and target resource.
2. **Define the data contract:** schema, types, and required fields.
3. **List preconditions:** static, domain, authorization, and state conditions.
4. **Identify invariants:** what must never be violated even with concurrent requests?
5. **Design early validation:** which errors can be caught upfront and how should they be reported?
6. **Design atomic execution:** which transaction, conditional update, lock, or version check protects state?
7. **Design side effects:** are outbox, idempotency, retries, or sagas needed?
8. **Define outcomes:** distinguish valid, rejected, conflict, pending, succeeded, and failure.
9. **Test each layer separately:** schema/domain validation, command execution, concurrency, and side effects.
10. **Record and observe:** audit actor, command ID, correlation ID, status, and failure reasons without leaking sensitive data.

## Conclusion

Validation confirms that data or a request satisfies defined conditions within the scope and time of checking. Execution performs the command, mutates state, and manages related effects. Passing validation is not a guarantee that the action will succeed, especially when conditions depend on mutable stock, balances, permissions, or state.

Good design separates early checks from actions while still protecting preconditions and invariants at the write boundary via transactions, atomic updates, or suitable concurrency mechanisms. When external side effects exist, use idempotency, outboxes, retries, or compensation as required. Separating the two phases clearly keeps declarative systems explainable, prevents unintended mutations, and preserves correctness when multiple actions happen concurrently.
