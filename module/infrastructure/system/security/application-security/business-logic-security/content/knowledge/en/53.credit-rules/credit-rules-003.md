# Credit consumption — Safe credit consumption

## 1. What is credit consumption?

In a credit-based system, **credit consumption** is the process of recording and deducting usage entitlements when a user performs a billable action: running a job, calling a service, generating a report, sending notifications, or consuming a metered resource.

Credits in this lesson are application usage entitlement units, not automatically money or a loan limit. Regardless of how they are converted, credit consumption must still adhere to clear business rules. An API returning `200 OK` does not prove the system charged the right credits; correct arithmetic subtraction also does not prove it charged the right party, at the right price, and the right number of times.

In the **Credit Rules** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, the objective is to protect the credit consumption mechanism against logic abuse. Core concerns include client-side price tampering, bypassing checks, consuming another principal's credits, sending duplicate requests, and exploiting concurrency.

After this lesson, you will be able to:

- Distinguish available credits, reserved credits, and consumed credits.
- Express business invariants for a consumption operation.
- Choose between direct deduction and reserve-then-settle.
- Design object-level authorization, transactions, and idempotency for charging flows.
- Construct test scenarios capable of detecting business logic vulnerabilities.

## 2. Balance model and invariants to protect

### 2.1. Three distinct quantities

A credit account can be represented by:

| Quantity | Meaning | Example |
|---|---|---|
| `available` | Credits still allowed to be allocated to new requests | 70 |
| `reserved` | Credits earmarked for in-progress work | 30 |
| `consumed` | Credits settled as actual usage | 100 |

In the example, the user cannot start a task requiring 80 credits because only 70 available credits remain, even though the 30 reserved credits have not yet been formally consumed.

To keep things easy to follow, first assume an account was granted exactly 200 credits, with no additional grants, credit returns, adjustments, or expirations:

```text
available + reserved + consumed = 200
available >= 0
reserved >= 0
consumed >= 0
```

This is a simplified model for explanation. In systems with credit returns or expirations, define whether `consumed` represents gross or net consumption and include all movement types in the reconciliation equation. Do not apply the simple equation above to every product.

For example, if using gross consumption and returning credits via a re-grant entry, the equation can be:

```text
available + reserved
  = opening_balance
  + grants
  + credit_returns
  + signed_adjustments
  - gross_consumption
  - expirations
```

Every variable must have a consistent definition. Do not both reduce `gross_consumption` and increase `credit_returns` for the same refund, as that would credit the balance back twice.

### 2.2. Business-level invariants

The invariants below matter more than table or framework names:

1. **Right principal:** only an account authorized to pay for that resource may be debited.
2. **Right price:** credits to charge are calculated from server-controlled rules.
3. **Sufficient credit:** a request is accepted only when enough available credits remain, unless the product has an explicit debt/overdraft policy.
4. **One billable event has one financial effect:** retries do not create additional deductions for the same event.
5. **Right state:** only jobs or reservations in a valid state may be settled, released, or refunded.
6. **Consistency:** balances, ledger entries, and business state cannot commit separately when they must change together.
7. **Traceability:** every deduction links to the job, account, pricing policy, and usage basis.

These invariants must be enforced at an authoritative service or data layer. Hiding UI buttons or checking balances in JavaScript does not protect them.

## 3. Threats and trust boundaries

Suppose an application allows running a report-generation job. A dangerous design lets the client supply all billing details:

```http
POST /reports
Content-Type: application/json

{
  "projectId": "project-A",
  "payerAccountId": "credit-account-B",
  "quantity": 10,
  "unitCost": 0,
  "totalCredits": 0,
  "approved": true
}
```

The caller can alter every field in the request. If the backend trusts `totalCredits`, they can buy for free. If the backend trusts `payerAccountId`, they can shift charges onto another account. If the backend trusts `approved`, they can bypass the approval workflow.

The API should accept only the inputs required for the job itself, such as:

```http
POST /projects/project-A/report-jobs
Idempotency-Key: create-report-7f0a
Content-Type: application/json

{
  "reportType": "SUMMARY",
  "quantity": 10
}
```

The server must perform these steps itself:

- Authenticate the caller and determine the tenant from trusted context.
- Verify the caller has permission to create reports in `project-A`.
- Determine the valid payer account for the project and authorization to use that account.
- Check approval against persisted system data if the business requires it.
- Read the applicable pricing policy and calculate credits to reserve or deduct.
- Record the changes under a transaction and deduplication policy.

Some products let users choose a payment account. In that case, `payerAccountId` can still be an input, but only as a selection requiring authorization verification, not proof of permission to debit.

| Data | Trust level | Safe usage |
|---|---|---|
| Client-entered quantity | Untrusted | Validate type, bounds, permissions, and compute cost server-side |
| Client-entered price or total credits | Not an authoritative pricing source | Ignore or reject if API does not support these fields |
| Resource ID in URL | Does not prove ownership | Verify resource belongs to tenant and caller has permission |
| Usage sent by worker | Needs source authentication and anti-spoofing | Reconcile against job, caps, and billable event |
| Idempotency key | Client-controlled | Use only to identify retries within the defined scope |
| Server-locked pricing policy | Authoritative business data | Store version and basis for auditing |

UI price estimation remains helpful for user experience. However, displaying prices and authorizing debits are two separate responsibilities.

## 4. Calculating credits to consume

### 4.1. Validating inputs before charging

A simple rule:

```text
requiredCredits = quantity × unitCost
```

can still be broken if bounds are missing:

- `quantity = -10` turns subtraction into adding credits.
- `quantity = 0` can open a path to run background-cost jobs without being charged.
- Extremely large values can cause numeric overflow.
- Unsupported decimals may be truncated or rounded differently across layers.
- Inconsistent units, such as seconds versus minutes, can miscalculate costs by multiples.

For integer credits, use appropriately bounded integer types and overflow-detecting arithmetic. If the product allows fractional credits, define precision and rounding rules using exact decimal types; avoid binary floating-point numbers as a billing source.

A Java example illustrating a task type that accepts only positive integers:

```java
record CreditCost(long quantity, long unitCost, long total) {}

CreditCost calculateCost(long quantity, long unitCost) {
    if (quantity < 1 || quantity > 10_000) {
        throw new IllegalArgumentException("INVALID_QUANTITY");
    }
    if (unitCost < 0) {
        throw new IllegalStateException("INVALID_PRICING_RULE");
    }

    long total = Math.multiplyExact(quantity, unitCost);
    return new CreditCost(quantity, unitCost, total);
}
```

`unitCost` in the example must come from the server's pricing policy. When multiplication overflows, the error handler must reject the operation and not create the job. A price of 0 is only valid if product policy genuinely allows free usage; even then, deduplication and appropriate resource quotas are still required.

### 4.2. Locking prices at a defined point

If a job is reserved at 5 credits/unit but settled at 8 credits/unit after a price list change, the user could be charged beyond what they accepted.

An explainable policy is to persist at job acceptance time:

```text
pricing_version = "report-price-v3"
unit_cost = 5
credit_unit = "REPORT_CREDIT"
requested_quantity = 10
reserved_credits = 50
```

At settlement, use the locked pricing policy and verified actual usage. If the business chooses pricing at usage time, design explicit notification, reservation, and cap mechanisms so users are not charged beyond accepted terms.

Do not lump different credit types together merely because both are numbers. Promotional credits may have feature restrictions or expire sooner than purchased credits. Source-selection rules must be explicit, such as consuming the earliest-expiring eligible lot first, while recording how much was taken from each lot.

## 5. Two ways to structure credit consumption

### 5.1. Direct deduction inside a transaction

This approach fits when the credit amount is known upfront and the business outcome lives in the same database, able to commit together with the deduction.

Example: unlocking an existing document priced at 20 credits. One transaction can simultaneously grant access, deduct credits, and write the ledger entry. If any step fails, the entire transaction rolls back.

If the unlock already exists, return the outcome according to product policy rather than deducting again. A unique constraint on the access entitlement helps prevent two concurrent requests from buying the same access twice.

### 5.2. Reserve then settle

This approach fits long-running jobs, external provider calls, or cases where actual usage is only known upon completion.

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Sufficient credit and authorized
    RESERVED --> SETTLED: Valid chargeable result
    RESERVED --> RELEASED: Confirmed no billing obligation remains
    RESERVED --> EXPIRY_REVIEW: Wait timeout exceeded
    EXPIRY_REVIEW --> SETTLED: Usage verified
    EXPIRY_REVIEW --> RELEASED: Verified safe to release
    SETTLED --> [*]
    RELEASED --> [*]
```

In this simple model, a reservation terminates only once. Refunding credits after settlement is a new operation referencing the prior settlement, not transitioning the reservation back to `RESERVED`.

The name `EXPIRY_REVIEW` reflects a design choice: exceeding a timeout alone does not prove zero cost was incurred. If a worker already consumed resources while its callback was delayed, automatically releasing all credits could enable free usage.

### 5.3. Balance example

An account starts with 100 credits. A job needs to reserve up to 30 credits; upon completion it uses only 24 credits.

| Milestone | `available` | `reserved` | `consumed` | Explanation |
|---|---:|---:|---:|---|
| Initial | 100 | 0 | 0 | No work yet |
| Reserve | 70 | 30 | 0 | Earmark 30 credits for the job |
| Settle | 76 | 0 | 24 | Consume 24 and return 6 unused |

If the job is confirmed to have incurred no chargeable usage, releasing the reservation restores balances to `100 / 0 / 0`. If the job fails after incurring 12 chargeable credits per policy, 12 can be settled and 18 returned.

Do not infer the credits to charge solely from a technical status name like `FAILED`. Job completion status and billing obligation must be linked by concrete business rules.

## 6. Transactions and concurrency handling

### 6.1. Check-then-deduct bugs

The following flow can fail when multiple requests run concurrently:

```text
balance = readAvailable(accountId)
if balance >= cost:
    runBusinessAction()
    writeAvailable(accountId, balance - cost)
```

If the balance is 50 and two requests each require 40, both may read 50 and both get accepted. Depending on the update style, the system may create a negative balance or record only one deduction while allowing use twice.

In-process Java locks are insufficient if the service runs multiple instances. Credit allocation decisions must coordinate at the authoritative state store or via an equivalent distributed mechanism with clear guarantees.

### 6.2. Conditional updates

The following SQL illustrates reserving on an account row:

```sql
BEGIN;

UPDATE credit_account
SET available = available - :amount,
    reserved  = reserved + :amount
WHERE tenant_id = :tenant_id
  AND id = :account_id
  AND status = 'ACTIVE'
  AND available >= :amount;

-- Application must verify affected row count equals 1.
-- If not equal to 1: ROLLBACK, do not accept job creation.

INSERT INTO credit_reservation (
    tenant_id, id, account_id, job_id, amount, status, pricing_version
) VALUES (
    :tenant_id, :reservation_id, :account_id, :job_id,
    :amount, 'RESERVED', :pricing_version
);

INSERT INTO credit_ledger (
    tenant_id, account_id, operation_id, entry_type,
    available_delta, reserved_delta, consumed_delta
) VALUES (
    :tenant_id, :account_id, :operation_id, 'RESERVE',
    -:amount, :amount, 0
);

-- Create job record, save idempotency result and outbox if needed,
-- also inside this transaction.

COMMIT;
```

This is illustrative code, not a deployment script. It assumes `amount` has been validated, debit permission has been verified, the account has a unique identifier key, and the database supports transactions and conditional row updates. Locking behavior, isolation levels, and retryable errors must be verified on the actual database engine.

Mandatory aspects of this approach:

- Never treat an error-free `UPDATE` as a successful deduction; verify the affected row count.
- Reservation, ledger, job, and deduplication records must commit together with balance changes when in the same database.
- If an error occurs after the balance update step, roll back the entire transaction.
- Data constraints such as non-negative balances and unique keys provide an extra layer of defense for application rules.
- If multiple records must be read before deciding, choose appropriate locking or isolation; mechanically wrapping `SELECT` and `UPDATE` in a transaction is not enough.

Authorization checks can also race with concurrent changes—for example, a project switching its payer account while a request is in flight. If security requirements demand decisions based on the latest relationship, the transaction must protect or re-verify the version of that relationship before debiting.

### 6.3. Settlement must protect reservation state

You cannot merely add/subtract balances while ignoring the source state. A settlement operation needs to:

1. Authenticate the usage report source and reconcile the reservation with job, tenant, and account.
2. Lock the reservation or use a conditional state update so only one operation can terminate it.
3. Verify `0 <= actualCost <= reservedAmount` in models that forbid exceeding the reservation.
4. Decrease `reserved` by the entire reserved amount, increase `consumed` by `actualCost`, and return the surplus to `available`.
5. Record the ledger, terminal state, and processing outcome in the same transaction.

With `r = reservedAmount` and `c = actualCost`, the deltas are:

```text
available_delta = r - c
reserved_delta  = -r
consumed_delta  = c
```

If two settlement callbacks arrive, only one may transition the state. The other reads the stored outcome and writes no additional entries.

If a settlement callback races with a cancellation request, both must contend to update the same reservation state atomically. The losing operation must inspect the current outcome and apply policy; it must never proceed to credit funds back based on an earlier read.

## 7. Idempotency: retrying without double-charging

### 7.1. Scope of an idempotency key

An idempotency key should have a well-defined scope, such as:

```text
(tenant_id, authenticated_subject_id, operation_type, idempotency_key)
```

Depending on the product, the principal in scope may be an authenticated user or service client. What matters is avoiding collisions across tenants and across operation types, while preventing a key from becoming a way to read someone else's outcomes.

A deduplication record typically stores:

```text
scope
idempotency_key
request_fingerprint
operation_id
status
result_reference
created_at
retention_until
```

The fingerprint must be computed from canonicalized business inputs, including choices affecting the outcome such as project, task type, and quantity. Do not hash raw JSON strings and treat whitespace or property-order differences as different requests.

### 7.2. Expected behavior

| Scenario | Behavior |
|---|---|
| New key, valid request | Execute one operation and store result |
| Same key, same content, operation finished | Return corresponding stored result after permission check |
| Same key, same content, in progress | Return in-progress status or operation reference |
| Same key, different content | Reject conflict, do not deduct further |
| Key belongs to another tenant's scope | Neither access nor reveal outcomes from that scope |

For example, `409 Conflict` can be used when the same key has different content. Specific error codes are an API contract choice; the property to guarantee is that no new effect occurs when a valid retry arrives after a previous commit.

### 7.3. Only a unique key protects concurrent requests

A `SELECT key -> not found -> INSERT key` flow still suffers from race conditions. A unique constraint in the authoritative store or an equivalent mechanism is required so only one request claims the key.

For business logic inside a single database, one organization pattern is:

```text
BEGIN
  claim idempotency key via operation protected by unique constraint
  verify permissions and business conditions
  reserve or deduct credits
  write ledger and job
  store result/result reference for the key
COMMIT
```

If a duplicate request hits the unique constraint, rollback, waiting, and reading the result must follow database semantics. Never continue issuing remaining statements inside a failed transaction.

If the application commits a `PROCESSING` record first and performs business work afterward, add a recovery mechanism in case the process dies mid-way. A `PROCESSING` record that stays stuck forever is not a complete idempotency design.

### 7.4. Business-level deduplication, not just key-level

Callers can submit the same billable event with multiple different keys. Therefore, beyond request keys, identify **the billable business event**.

Example:

```text
UNIQUE (tenant_id, billable_event_id, charge_type)
```

`billable_event_id` must link to a server-controlled and verified event. Do not treat an arbitrary client-supplied string as proof that an event exists.

For a job with multiple legitimate usage increments, each increment needs its own event ID, such as a segment or usage-interval ID. Do not place a unique constraint on `job_id` alone if the business legitimately permits charging multiple independent parts.

Creating two new jobs with identical inputs may be two legitimate purchases. Do not use a hash of report inputs as a global deduplication key unless the product strictly allows buying it only once.

Idempotency key retention must cover the committed retry window. After keys are purged, old retries may look like new requests; billable-event constraints and audit data need lifecycles matching the business, not relying solely on short-lived caches.

## 8. External tasks, outbox, and reliable usage

### 8.1. The gap between commit and dispatching work

If the application invokes a worker before committing the reservation, the worker might run even if the transaction rolls back. If it commits first and crashes before dispatching work, the user has credits held while the job never runs.

One way to close this gap is writing an outbox event in the same transaction as the reservation and job:

```text
Database transaction:
  reserve credits
  create job
  write ledger
  write JobAccepted outbox
  save idempotency result
  commit

Event publisher process:
  read committed outbox
  send JobAccepted
  record delivery status
```

An outbox does not make delivery strictly once. If the process crashes after sending but before marking sent, the event may be redelivered. Workers must deduplicate by `job_id` or an appropriate command ID; when calling external providers, use provider-side deduplication where supported.

Do not hold a balance-locking transaction open across a long network call. Persist the accepted intent and coordinate work through recoverable states.

### 8.2. Usage events must link to an accepted job

A usage event may carry:

```json
{
  "eventId": "usage-event-812",
  "jobId": "job-420",
  "reservationId": "reservation-420",
  "meter": "REPORT_UNIT",
  "actualQuantity": 6,
  "executionId": "execution-91"
}
```

The backend must not merely see a valid `reservationId` and settle. It must also check that the sender is authorized to report usage for that job, the event has not been processed, the unit matches, the quantity is valid, and the execution belongs to the authorized job.

An `actualQuantity` sent by a browser is insufficient basis for charging server-executed resource consumption. Even internal messages need source authentication and object-relationship verification.

When using an inbox to deduplicate events, marking the event processed and updating balances must be atomic with each other. Marking first then failing deduction drops a charge; deducting first then failing to mark enables double-charging.

### 8.3. Distinguishing cumulative usage from incremental usage

If a source reports current total usage as 10, then sends 10 again, then sends 13, do not sum them into 33. For a monotonic cumulative meter within the same measurement period, the system can store the accepted high-water mark and bill only the increments `10`, `0`, `3`.

If a source emits individual incremental chunks `10` and `3`, each chunk must have a stable event ID for deduplication. Do not apply the cumulative-meter max-value approach to incremental meters.

Corrections, meter resets, or period rollovers need separate contracts. When the same `eventId` appears with different content, record a conflict and block automatic extra billing; do not arbitrarily treat the later message as truth.

## 9. Overruns, cancellations, and expirations

### 9.1. When actual usage exceeds the reservation

Do not silently deduct overruns from `available` while bypassing committed policy. Choose one of the following mechanisms:

| Mechanism | How it works | Conditions to protect |
|---|---|---|
| Hard cap | Worker stops before exceeding granted amount | Execution must respect allocated budget |
| Top-up reservation | Request additional credits before running the next part | Each top-up has its own operation ID and atomic balance check |
| Overdraft limit | Allow overrun up to an approved limit | Check total obligation against limit and overdraft permission |

For services that only report usage after resources are spent, checking balance only upon callback cannot prevent overruns. Enforce execution limits or budget buffers according to acceptable product risk.

If unauthorized usage overrun occurs, never truncate numbers to pretend only the reservation was spent. Preserve usage evidence, block further generation, and route the variance into policy-governed exception handling.

### 9.2. Cancellation does not equal full refund

A user may request cancellation while the worker is still running. If the system immediately releases the reservation without stopping the worker, the user could both reclaim credits and receive the output.

The cancellation flow must specify:

- Up to what point cancellation is permitted before costs accrue.
- Whether the worker has stopped or can still generate more usage.
- Which rule bills usage already incurred.
- Whether output may be published after cancellation.
- Who decides the final state when callback and cancellation arrive concurrently.

Never settle a late callback after a reservation is already `RELEASED` by bypassing the state machine. That case must be detected, evidenced, and handled via an authorized recovery or adjustment workflow.

### 9.3. Reservation expiration and credit-lot expiration

These two concepts differ:

- Reservation expiration is the end of the window holding budget for a job.
- Credit-lot expiration is when the usage entitlement of that credit source ceases to be valid per policy.

If promotional credits expired while the job was running, the released surplus must not automatically turn into fresh credits with a new expiration date. Track the origin of each lot and apply expiration rules when returning; otherwise, users can repeatedly reserve and cancel to extend credit lifespan.

## 10. Object-level permissions and special operational privileges

Permission to call an API does not replace permission on the debited account. A user with the `MEMBER` role might still only be allowed to spend credits within a specific project.

Authorization checks must answer:

```text
Which tenant does the caller belong to?
Is the caller permitted to run tasks in this project?
Which credit account is this project permitted to use?
Is the caller permitted to consume from that account?
Does this task require approval or stay within personal limits?
```

Lookups by `account_id` or `reservation_id` must include tenant scope and appropriate ownership relationships. Do not infer permission solely because an ID is hard to guess or the resource exists.

If both an overall balance and per-user or per-project quotas exist, protect both during allocation. Two requests must not together exceed a personal quota even if the account total suffices. When locking multiple rows, pick a consistent order and handle concurrency retries with bounded limits.

Support operations such as complimentary grants, credit refunds, balance adjustments, or approval overrides must have distinct permissions. Never expose a `skipCreditCheck` flag to public requests or accidentally bind internal fields from JSON into entities.

For credit refunds, link to the original charge, cap total refunds at the refundable portion, and deduplicate refund operations. Admin privileges do not remove the need to record reason, actor, and audit trail.

## 11. Ledger, reconciliation, and operational visibility

### 11.1. Record movements rather than only final balances

Current balances allow fast processing but cannot explain why an account dropped by 24 credits. A ledger records traceable movements:

| Entry type | `available_delta` | `reserved_delta` | `consumed_delta` |
|---|---:|---:|---:|
| Grant 100 credits | +100 | 0 | 0 |
| Reserve 30 | -30 | +30 | 0 |
| Settle 24, return 6 | +6 | -30 | +24 |

The rows above are three sequential steps. If all 30 were released instead of settled, the closing entry would be `+30 / -30 / 0`; never record both closing outcomes for the same reservation.

Each entry should link to tenant, account, operation, job or billable event, reservation, movement type, credit unit, pricing policy, and timestamp. When drawing from multiple lots, store lot-level breakdown details as well.

Recorded ledger entries should be protected against arbitrary edits. Corrections use offsetting entries with reasons and references, preserving history. In designs storing both ledger and aggregate balances, both must update atomically; if the ledger is the source of truth, provide appropriate projection recomputation and recovery mechanisms.

### 11.2. Signals that help detect abuse

Signals worth monitoring include:

- Repeated requests with the same key but differing fingerprints.
- Multiple distinct keys attempting to record the same billable event.
- Spikes in consumption requests rejected for insufficient credits.
- Jobs executed without a corresponding reservation or ledger entry.
- Long-lived reservations, repeated reserve-then-cancel loops, or releases after credit source expiration.
- Usage exceeding reservations, conflicting callbacks, or callbacks arriving after terminal states.
- Discrepancies between aggregate balances, total active reservations, and the ledger.

Rate limits can curb spam, but they do not replace transactions, authorization checks, or deduplication. A logically flawed request can still cause damage even when sent very slowly.

Logs should include correlation IDs for investigation while avoiding logging auth tokens or unnecessary sensitive input data. Endpoints querying status, consumption history, and idempotency results must also enforce object-level authorization.

## 12. Logic-attack test scenarios

The table below is a test design for this lesson, not test results from a specific system. Inspect response, balances, ledger, and job status; looking only at HTTP status can miss billing bugs.

| Scenario | Setup condition | Outcome to guarantee |
|---|---|---|
| Price tampering | Add `unitCost: 0` or `totalCredits: 0` | Server ignores or rejects fields; valid price unchanged |
| Negative or huge quantity | Send negative, out-of-bounds, or overflowing value | No accepted job created, no balance change |
| Switch payer | Substitute account with an unauthorized one | Rejected, no entries created on target account |
| Bypass approval | Call execution API directly before approval | No job granted or credits held out of workflow |
| Balance contention | Have two requests each reserve 40 when balance is 50 | Only one succeeds; final `available=10`, `reserved=40` |
| Retry after lost response | Commit successfully then simulate dropped connection | Resending same key returns same operation, no second hold |
| Same key different content | Change quantity while keeping key | Reports conflict, no new charge generated |
| Duplicate event, different key | Send same billable event under two keys | Only one billing effect for that charge type |
| Replayed callback | Send same event multiple times, including concurrently | One settlement and one corresponding set of entries |
| Cancel racing settlement | Have two operations contend for a reservation | Only one valid termination; never both full refund and consumption |
| Mid-transaction error | Inject error after balance update, before ledger write | Entire related change rolls back |
| Crash after commit before dispatch | Kill process before outbox delivery | Job recovers via outbox without extra credit hold |
| Promotional credit expiration | Reserve before expiry, release after expiry | Returned credits do not gain unauthorized lifespan extension |
| Usage overrun | Report usage exceeding reservation | Do not silently over-deduct; apply published mechanism |

Concurrency tests should use synchronization barriers so requests truly overlap at the decision point; running two requests sequentially does not verify race conditions. For transactions and database constraints, integration tests against a real engine and near-production configuration are more meaningful than mocked repositories.

Beyond fixed cases, generate random sequences such as grant, reserve, retry, settle, cancel, and expire. After each operation, verify invariants: valid balances, at most one termination per reservation, no duplicate charging per billable event, and the reconciliation equation holds per the chosen model.

## 13. Applied exercise

A document-generation service has these rules:

- Initial account balance is 120 credits.
- Each page costs 4 credits, price locked when accepting the job.
- A job requests up to 15 pages, requiring a hold of 60 credits.
- Upon completion, only confirmed billable pages consume credits.
- Neither debt nor exceeding the reservation is permitted.

Design the data and handling flow for these situations:

1. Two jobs are accepted concurrently while balance suffices. Then one request retries with the same key.
2. The first job finishes 12 pages; the callback is sent twice.
3. The second job receives a cancellation request while the worker reports 3 billable pages already produced.
4. Another callback reports 18 pages for a 15-page reservation.
5. A user switches `projectId` to a project in another tenant while keeping the same key.

In scenario 1, two reservations consume all 120 available credits. A retry with the same key must not create a third reservation. After the first job settles 12 pages, balances are:

```text
available = 12
reserved = 60
consumed = 48
```

If policy and evidence confirm the second job owes only 3 pages, settling 12 more credits and releasing the remaining 48 brings the account to:

```text
available = 60
reserved = 0
consumed = 60
```

This outcome is only valid when cancellation stopped further usage or a terminal state was confirmed. The callback reporting 18 pages must be identified as exceeding budget, not automatically charged 72 credits or masked. The cross-tenant request must fail authorization checks; the key grants no access to another project or old outcomes.

## 14. Design completion criteria

A credit consumption flow has a sound security basis when the entire chain can be explained:

```text
Who is permitted to request?
    -> Which account is permitted to pay?
    -> Which price and usage are authoritative?
    -> Which balance conditions must hold at allocation time?
    -> Which transaction protects related changes?
    -> How are retries and duplicate events identified?
    -> Which state machine blocks out-of-order settlement or refunds?
    -> Which evidence enables reconciliation and recovery?
```

These decisions must align across the API, workers, database, and recovery jobs. Whenever one entry point can bypass the invariant that other entry points enforce, the credit consumption mechanism remains vulnerable to abuse.
