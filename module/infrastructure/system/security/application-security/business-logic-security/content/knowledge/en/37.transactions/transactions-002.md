# Atomic rule enforcement

## 1. What is atomic rule enforcement?

A business rule only provides protective value when it cannot be broken by mid-flight failures, concurrent requests, or alternate update paths. Writing a correct `if` statement is insufficient if the data can change between the time of checking and the time of applying the effect.

**Atomic rule enforcement is the design ensuring that condition checks and rule-enforcing mutations form a single valid transition step, preventing concurrent transactions from interleaving and invalidating the decision.** If the transition cannot be completed in full, related uncommitted changes must be aborted.

In Business Logic Security, rules needing protection can include:

- Do not refund more than the captured amount.
- An approved request may only be executed once.
- Only a principal authorized on the exact object may modify it.
- Do not pay an unapproved order or alter a finalized amount.
- Balances, ledger entries, and business states must reflect the exact same effect.

The Transactions topic helps learners define the boundary for recording those changes. However, a transaction does not automatically infer business rules nor prevent every concurrency race by default. It must be combined with conditional updates, locking or version control, appropriate isolation levels, and data constraints.

## 2. Scenario: two individually valid requests cause over-refunding

A payment captured 1,000,000 VND and has already refunded 700,000 VND. The remaining refundable limit is 300,000 VND.

Two different refund requests, each for 250,000 VND, are submitted nearly simultaneously. An attacker can intentionally construct this timing; the system can also encounter it when two staff members or two workers act at once.

| Time | Request A | Request B |
|---|---|---|
| T1 | Reads already refunded 700,000 VND | |
| T2 | | Reads already refunded 700,000 VND |
| T3 | Checks 700,000 + 250,000 does not exceed 1,000,000: passes | |
| T4 | | Same check: passes |
| T5 | Creates refund and credits wallet 250,000 VND | |
| T6 | | Creates refund and credits wallet 250,000 VND |

Total actually refunded becomes 1,200,000 VND. Each request can pass authentication, input validation, and even the prior limit check, yet the combined result is wrong.

If both requests increment the counter via addition, the counter reaches 1,200,000 VND. If each overwrites it with a precomputed value of 950,000 VND, the counter may show only 950,000 VND while the ledger and balance recorded two refunds. The latter case even hides the discrepancy rather than preventing it.

Wrapping each request in a transaction does not automatically fix this execution schedule. You must protect the "sufficient remaining limit" condition itself when updating contended data.

## 3. Write invariants before choosing mechanisms

Suppose the customer wallet, payment, refund request, refund record, and ledger reside in the same database. This example performs a synchronous internal refund; there is no external payment gateway call yet.

Core invariants:

```text
0 <= payment.refunded_minor <= payment.captured_minor

payment.refunded_minor
    = sum of successful refunds belonging to payment

Each approved_refund_request has at most one successful execution.

Each successful refund has its exact corresponding ledger effect.

Wallet balance changes must match the recorded ledger entries.
```

Beyond data invariants, there are state transition conditions:

```text
APPROVED -> EXECUTED

Only allowed to transition when:
  - actor has permission on the exact tenant, payment, and refund request;
  - request belongs to the exact payment;
  - amount and currency match the approval decision;
  - sufficient refundable limit remains;
  - beneficiary wallet is obtained from a trusted business link.
```

Amounts use an exact representation, such as the currency's minor unit with explicit bounds. Do not use floating-point numbers with precision loss to guard monetary limits. Key identifiers and amounts need non-null rules; do not allow `NULL` to cause conditions to evaluate unexpectedly.

Listing invariants helps separate three problems: which data must always hold true, who is allowed to make changes, and which changes must commit together.

## 4. Atomicity and isolation serve different roles

| Mechanism or property | What it protects | What it does not protect on its own |
|---|---|---|
| Transaction atomicity | Changes in the same transaction commit or roll back together | Whether a read condition still holds when another transaction updates |
| Isolation | Controls visibility and interaction between concurrent transactions | Business rules if the application does not express them properly |
| Unique constraint | Prevents two records with duplicate constrained identifiers | Aggregate limits or object-level permissions |
| Check constraint | Data conditions the database can verify directly | Cross-table aggregate rules or external effects |
| Conditional update | Binds the condition to the contended update itself | Other changes if they are not in the same transaction |
| Locking or version check | Coordinates access and detects decisions based on stale data | Writers that do not follow the protection protocol |
| Idempotency | Links retries to the same intent | Distinct requests competing for the same limit |

Atomicity handles partial failures. Isolation and access protocols handle interleaving. Enforcing rules atomically requires understanding both.

An isolation level lower than serializable can still support a correct design if the application uses proper conditional updates, locks, and constraints. Conversely, choosing a high isolation level does not fix missing permission checks or calling an external system outside the transaction.

## 5. Approach one: bind the condition to the update statement

Instead of reading the limit and writing an application-computed value, you can ask the database to update only if the condition still holds at the point of update.

The SQL illustration below uses bind parameters. Specific syntax and conflict behavior must be implemented according to the database in use:

```sql
UPDATE payment
SET refunded_minor = refunded_minor + :amount_minor,
    version = version + 1
WHERE id = :payment_id
  AND tenant_id = :tenant_id
  AND state = 'CAPTURED'
  AND currency = :currency
  AND :amount_minor > 0
  AND :amount_minor <= captured_minor - refunded_minor;
```

The premise of the example is that `captured_minor` and `refunded_minor` are non-null, non-negative, constrained by `refunded_minor <= captured_minor`, and within the supported numeric range. The amount is validated and taken from the approved request, not an arbitrary client value.

The application must check the updated row count:

- Exactly one row: the limit was claimed for the operation in the current transaction; related changes still need to be completed.
- Zero rows: the operation must not be treated as successful; it may be lack of permission within query scope, wrong state, currency mismatch, or insufficient limit.
- Contention error or aborted transaction: roll back and handle according to the appropriate retry policy.

With two requests each adding 250,000 VND, both must never commit a state exceeding the limit. Depending on the database mechanism and isolation level, the later request will either evaluate the condition on the coordinated updated data or receive a conflict error requiring retry. The application must handle these outcomes rather than assuming a stale read remains valid.

If recording the refund or crediting the wallet fails after updating the counter, the entire transaction must roll back. A single atomic `UPDATE` statement is not enough if the rest is committed separately.

Do not return overly detailed errors to unauthorized callers to avoid leaking the existence or state of a payment. Deeper root causes can be classified via authorized checks and internal logs, without re-executing effects just to find the cause.

## 6. Approach two: lock a coordinating record before checking

When a decision depends on multiple fields or tables, you can lock a stable coordinating record—such as the payment—then read and update within the same transaction:

```text
BEGIN TRANSACTION

payment = loadPaymentForUpdate(tenantId, paymentId)
refundRequest = loadRefundRequestForUpdate(tenantId, refundRequestId)

requireCurrentObjectPermission(actor, payment, refundRequest)
requireRequestBelongsToPayment(refundRequest, payment)
require(refundRequest.state == APPROVED)
require(refundRequest.amount <= payment.remainingRefundableAmount)

applyRefundAndAllRelatedChanges()

COMMIT
```

This is pseudocode; `loadForUpdate` represents the corresponding database locking mechanism, not a standard API.

A critical condition is that every writer affecting the same limit must follow the same coordination protocol. If the API path locks the payment while a batch job inserts refunds directly without equivalent locking or checks, the invariant can still be broken.

Do not read decision data from a lagging replica and only lock when writing the result. Relevant values must be re-read within the protected transaction context with appropriate consistency.

### 6.1. Locking a row does not automatically lock every condition

If you check "no refunds exist yet" via a query returning zero rows, do not assume that absence is locked. Another transaction can insert after the check, depending on isolation level and locking behavior.

Options include a unique constraint on the business identifier, locking an always-present parent row, appropriate range locking, or serializable isolation with retry handling. Choose based on actual rules rather than blindly adding a lock to an arbitrary query.

### 6.2. Lock ordering and lock duration

Define a consistent order across interacting flows, such as payment before refund request, then wallets; if multiple wallets are involved, lock in stable identifier order. Every related write path needs to follow the matching order.

Keep transactions short. Do not wait on user approval or slow network calls while holding locks and assume locking solves everything. Deadlocks can still happen; the application needs to roll back and retry with bounds rather than ignoring errors.

## 7. Approach three: optimistic version control

If an object was read with `version = 12`, the application can require the update to succeed only if the version is still 12:

```sql
UPDATE payment
SET refunded_minor = :new_refunded_minor,
    version = version + 1
WHERE id = :payment_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
```

This example only illustrates the version condition. You must still check invariants from consistent data beforehand; additional data conditions or appropriate database constraints can be added. Never deduce that a version match proves the refund amount is allowed.

If the updated row count is zero, do not proceed to commit a refund created based on the stale version. Roll back all changes from that attempt and decide whether to re-read, recompute, or return a conflict.

This mechanism only protects changes actually tracked by the version. If an approval decision or limit changes in another table without participating in the version or locking protocol, the payment's version may fail to detect that related data changed.

Do not resolve conflicts by swapping `expected_version` to the new value and blindly writing the old decision. A new attempt must re-evaluate business conditions on the fresh data.

## 8. Data constraints as the final line of defense

Illustrative constraints may include:

```sql
-- Related monetary columns also need NOT NULL and valid value ranges.
CHECK (captured_minor >= 0)
CHECK (refunded_minor >= 0 AND refunded_minor <= captured_minor)

-- Only one successful execution per approved request.
UNIQUE (tenant_id, refund_request_id)

-- Only one ledger entry per refund effect.
UNIQUE (refund_id, ledger_effect_type)
```

These lines represent constraints on their respective tables, not a complete DDL placed onto one table. The unit of uniqueness must accurately reflect the product. If failed attempt records exist, separate them from successful execution records or design uniqueness to match that lifecycle.

A `CHECK` on payment can prevent the counter from exceeding captured funds, but it does not prove the counter equals the sum of refunds in another table. Synchronizing totals, ledger, and balances still requires transactions and proper write protocols.

Constraints also do not replace object-level permissions. A refund executed only once can still be an unauthorized refund if the backend takes `tenant_id`, beneficiary wallet, or approval decision from unverified client data.

Each constraint must be placed where authoritative data is stored. A set of IDs in cache is not equivalent to a durable unique constraint for recorded funds.

## 9. Complete atomic refund flow

The following example combines payment lock coordination, conditional state transition, limit protection, idempotency, and data constraints. This is an illustrative design for internal effects within the same database, not a requirement that every system use every mechanism in this exact manner.

```text
actor = authenticate(request)
command = parseAndValidateSchema(request)
scope = trustedScope(actor, "refund.execute.v1")
digest = fingerprint(command)

result = inDatabaseTransaction:
    idem = reserveOrFindIdempotencyAtomically(scope, command.key, digest)

    if idem refers to a completed existing operation:
        requireSameIntent(idem, digest)
        requireCurrentPermissionToReceiveResult(actor, idem.target)
        return savedResult(idem)

    payment = loadPaymentForUpdate(trustedTenant(actor), command.paymentId)
    approval = loadRefundRequestForUpdate(trustedTenant(actor), command.refundRequestId)

    requireCurrentExecutionPermission(actor, payment, approval)
    require(approval.paymentId == payment.id)
    require(approval.currency == payment.currency)
    requireClientIntentMatchesApprovedRequest(command, approval)

    amount = approval.approvedAmountMinor
    walletId = trustedCustomerWalletFor(payment)

    changedRequest = markApprovedRequestExecutedConditionally(approval)
    requireExactlyOneRow(changedRequest)

    changedBudget = consumeRefundBudgetConditionally(payment, amount)
    requireExactlyOneRow(changedBudget)

    refund = insertSuccessfulRefundWithBusinessUniqueness(approval, payment, amount)
    ledger = insertRefundCreditLedger(refund, walletId, amount)
    requireExactlyOneWalletUpdatedAtomically(walletId, amount)

    appendBusinessAudit(actor, approval, refund, ledger)
    appendOutboxWithStableEventIdentity(refund)

    receipt = buildStableReceipt(refund)
    saveCompletedIdempotencyResult(idem, receipt)
    return receipt

# Only return success after knowing the transaction committed.
return result
```

In-progress or uncertain-outcome idempotency branches, if the model has those states, must be resolved under their own contract; they must never default to permission for a new execution. In a synchronous single-transaction model, the registration record and result usually only appear durably together after commit.

Every function inside the transaction block must genuinely use the same transaction scope as designed. Writing audit logs, ledger entries, or balances via an independent auto-committing connection can break guarantees even when the source code sits inside the same service method block.

If `changedBudget` is zero, the request state change from the previous step must also roll back. If crediting the wallet fails, the uncommitted refund, ledger, limit consumption, business audit, and success result must roll back together. Do not mark idempotency as successful to mask a mid-flight failure.

For business rejections meant to be saved as a stable rejection outcome, design an explicit separate write branch that does not commit partial updates from the success path. Operational logs for a failed attempt may have a different policy than the audit trail of an executed refund.

## 10. Permissions and approvals are also vulnerable to TOCTOU

TOCTOU is the gap between checking a condition and using the result of that check. It does not happen only with balances.

Example:

1. The service reads a refund request in the `APPROVED` state.
2. An authorized person revokes the approval.
3. The service still uses the stale data to execute the refund.

If policy requires the approval to still be valid at the transition to execution, the revocation path and execution path must coordinate via the same lock, version, or conditional update. When two transactions contend, the system must have a valid ordering: either revocation happens first and execution is rejected, or execution is finalized first and revocation must handle the new state.

Similarly, ownership or tenant conditions need to be checked within the protected data scope, either through conditions in the write statement or re-reading the locked object. Checking permissions on a DTO read long ago and then writing by `id` without tenant scope is insufficient.

For permissions residing in an external IAM system, an internal database transaction cannot automatically synchronize every permission change in real time. A clear policy is needed: at what point permissions are evaluated, what version or expiration governs the permission decision, and what verification mechanism sensitive operations require. Do not claim revocation takes immediate effect at commit if the system lacks a corresponding coordination mechanism.

Idempotency replay has its own rule: still verify the current caller is allowed to receive the result, but do not require an already completed operation to revert to pre-execution state to be replayed. Access permission for a result and conditions for a new execution are two distinct responsibilities.

## 11. Multi-row rules and snapshot limitations

Some conditions do not live on a single record. For example, a policy requires at least two valid approvals from two different people, and the requester cannot count as an approver.

Running `COUNT` inside a transaction and then executing does not automatically protect the approval set. Another transaction can revoke or modify approvals while the decision is being used, depending on isolation level and write protocols.

Possible design approaches include:

- Locking a request record as a coordination point; every addition, revocation, and execution of approvals must follow the same protocol.
- Using a version of the decision set and ensuring all related changes update that version.
- Using serializable isolation along with retrying the entire transaction when conflicts are detected.
- Recording an immutable approval decision and executing against that exact finalized version, if that is the chosen business policy.

A consistent snapshot lets you read a consistent state at a point in time, yet does not always prevent concurrent transactions from writing to different rows and breaking an aggregate invariant. That is why rules must be examined over the entire relevant dataset, not just whether a transaction has dirty reads.

Serializable ensures committed transactions produce an outcome equivalent to some serial order within its protected scope. It still requires code that checks the right invariants, objects, and transaction boundaries; the application must also handle concurrency aborts.

## 12. Retries and uncertain commit outcomes

A proper protection mechanism can reject or abort a transaction during contention. That is an expected outcome to handle, not a reason to drop checks so requests always succeed.

When retrying due to a deadlock, serialization failure, or version conflict:

1. Roll back the failed attempt per the database's mechanism.
2. Start a new transaction, re-read data, and re-evaluate all necessary conditions.
3. Preserve the business intent identifier or idempotency key of the operation being resolved.
4. Bound the number of attempts and use appropriate backoff under high contention.
5. Do not emit out-of-transaction effects in each attempt hoping rollback will recall them.

Do not retry only the final statement if prior decisions relied on stale data. Do not generate a new idempotency key after each network error, as doing so can turn one uncertain operation into multiple independent intents.

If the connection drops during commit, the service may not know whether the transaction succeeded. Look up by business code or resend the same key to fetch the outcome. Do not assume failure and credit back; also do not assume success without evidence.

Idempotency stops the same intent from repeating. Constraints on `refund_request_id` and payment limits continue to protect when an attacker changes keys or submits multiple distinct requests.

## 13. Internal transactions do not cover external systems

If refunding via a payment gateway, making an HTTP call inside a transaction block does not enroll the provider in the internal database's rollback.

A dangerous failure schedule:

1. Provider completes the refund.
2. Service fails before committing internal data.
3. Transaction rolls back, yet the external refund still exists.
4. A retry sends yet another new refund command.

The design typically needs to create an operation and reserve the refund limit inside the internal transaction, write an outbox job in the same transaction, and let a worker make the external call with a stable identifier. Pending operations must occupy the appropriate limit share so other requests cannot spend that share simultaneously.

Upon completion, the reservation state and refund state transition per designed conditions. Release reservations only when there is proper evidence that the effect did not occur or has been compensated; a timeout does not prove failure.

Outbox ensures jobs are persisted with internal data, though they may be redelivered. The receiving side needs idempotency or an equivalent mechanism if supported; the system needs lookup and reconciliation when outcomes are unknown. Business reversal is a new operation that can fail, not a physical rollback of what already occurred externally.

Similarly, sending an email right after commit still has a failure gap between commit and sending. If delivery is an obligation that must be recoverable, persist a durable job such as an outbox record and process it subsequently, rather than relying only on an in-process callback.

## 14. Test matrix for atomic rule enforcement

Tests should observe final data states and effects, not just inspect responses. Concurrent schedules and stopping points must be actively created to expose bugs that sequential tests routinely miss.

| Scenario | Result to assert |
|---|---|
| One valid request, sufficient limit | Refund, ledger, wallet, refunded total, and request state all match |
| Two 250,000 VND requests sharing a 300,000 VND limit | At most one request executes; never over-refunds captured funds |
| Two requests executing the same approved request with different keys | Only one successful execution for that request |
| Retry with same key after lost success response | Returns existing result, no extra refund or wallet credit |
| Altering amount or beneficiary wallet in request | Cannot bypass approval decision and server-side linkage |
| Tenant A staff submits tenant B's ID | No effect on tenant B's data |
| Approval revocation racing with execution | Valid ordering per policy; no execution on a state invalidated before finalization |
| Error after incrementing refunded total but before ledger insert | Uncommitted changes roll back, no partial limit consumption |
| Error after ledger insert but before wallet credit | No refund committed without corresponding wallet effect |
| Wallet update matches zero rows | Does not return success; all uncommitted operations are aborted |
| Version conflict | Does not commit changes based on a stale decision |
| Deadlock or isolation-aborted transaction | Bounded full retry without duplicate effects |
| Connection loss at commit | Resolved using the same identifier, never assuming failure and executing anew |
| API and batch job updating payment concurrently | Both adhere to the invariant protection mechanism |
| Two transactions modifying different approvals | Rules on the approval set remain true at execution |
| External worker times out after recipient executed | Does not arbitrarily release limit and send a new command |

For the limit example, reconcile at least three sources: total successful refunds, sum of refund ledger entries, and wallet balance deltas. Also check that the counter on payment equals the exact sum per the data model. A counter staying under the cap does not prove no extra wallet credit occurred elsewhere.

These are scenarios for designing business tests. Test implementation must use real transaction and concurrency mechanisms matching the system under protection.

## 15. Design warning signs to review

Signs prone to vulnerabilities include reading conditions at the start of a request and writing unconditionally; locking only within a single instance; ignoring updated row counts; continuing after constraint errors; or checking permissions on data read prior to the transaction.

Another sign is treating a transaction solely as a container for write statements without listing competing writers. APIs, webhooks, workers, batches, operational tools, and data-fix flows can all affect the same invariant. A rarely used write path can still be the path that bypasses approval, alters prices, or spends limits twice.

When reviewing a sensitive operation, identify the protected decision point, the data forming the conditions, the changes that must commit together, and how other writers are forced to comply. If these points have not been identified, a transaction declaration in source code is not enough to prove the rule is enforced atomically.

## 16. Self-check questions

1. Why can the total refunded amount still exceed the captured amount even when every request has a transaction?
2. What does a conditional update protect that an earlier `if` check cannot?
3. Why must zero updated rows prevent the success path from continuing to commit?
4. Does a check constraint on `payment` prove balances and ledger entries match?
5. When an approval set changes, which object's version actually protects the execution decision?
6. Why does a timeout on commit or payment gateway call not prove the effect did not occur?
7. If a batch job bypasses the API's locking protocol, what still protects the invariant?

A safe business operation must uphold three commitments simultaneously: only authorized principals can make changes, conditions still hold at the protected transition step, and all data reflecting the effect is finalized consistently. Transactions are the foundation for fulfilling these commitments once data boundaries, concurrency, and recovery mechanisms are clearly designed.
