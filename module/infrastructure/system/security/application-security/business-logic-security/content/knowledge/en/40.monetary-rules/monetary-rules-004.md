# Insufficient balance handling

## 1. Objectives and scope

In the **Monetary Rules** chapter, insufficient balance handling is a business logic security rule: the system must record a payment only when a valid funding source genuinely covers the payment obligation at the decision point. Checking properly in the UI yet getting data writes wrong can still lead to overspending, fulfilling unpaid orders, or charging multiple times.

This lesson uses a prepaid wallet without overdrafts, paying an entire order in a single currency. Loans, credit limits, partial payments, or splitting across multiple funding sources require separate policies; never silently enable those behaviors to make an underfunded transaction succeed.

After this lesson, learners can:

- Determine available balance and invariants that must hold when funds are insufficient.
- Place authorization checks, business state checks, and balance checks into a transactionally sound payment flow.
- Prevent two concurrent requests from spending the same funds and prevent duplicate requests from debiting again.
- Design rejection responses, holds, and logic abuse tests.

## 2. Which balance is used to decide?

A single number labeled `balance` is rarely enough to decide whether a customer can pay. In this lesson's simplified model:

| Quantity | Meaning |
| --- | --- |
| `posted_minor` | Posted balance, expressed in the smallest currency unit supported by the system |
| `held_minor` | Portion of balance currently reserved for pending obligations |
| `available_minor` | Available balance, equal to `posted_minor - held_minor` |
| `required_minor` | Server-determined total payable, including fees due on this payment |

Example in VND with a one-dong storage unit convention:

```text
Posted balance:              100,000
Held for other transactions:  30,000
Available:                    70,000
Order amount:                 68,000
Fee due:                       5,000
Total payable:                73,000
Result: rejected, short by 3,000
```

Comparing only the order price against the posted balance would allow a transaction that lacks sufficient funds. Fees, holds, and currency units must participate in the same decision.

`available_minor` can be computed from consistently updated columns. Balances in the browser, caches, or lagging replicas are for display only; spending decisions must rely on authoritative data and proper concurrency control.

A ledger-based model may represent balances differently. When applying one, explicitly identify which component is responsible for authorizing spends; never treat an arbitrary-time sum of read entries as a protection against overspending.

## 3. Writing invariants before writing error branches

For the prepaid wallet in this lesson, the invariants are:

```text
posted_minor >= 0
held_minor >= 0
held_minor <= posted_minor
available_minor = posted_minor - held_minor
required_minor > 0
```

When a direct debit succeeds:

```text
available_before >= required_minor
posted_after = posted_before - required_minor
held_after = held_before
```

When rejected for insufficient funds:

```text
posted_after = posted_before
held_after = held_before
no successful collection entry exists for this attempt
order does not transition to PAID
no fulfillment-enabling event is emitted by this attempt
```

The system may still persist the rejected attempt and audit logs. Those records must accurately reflect that no funds were collected.

Additional invariants connecting monetary rules to business security:

1. The caller is permitted to use that wallet, in that tenant, to pay that order.
2. The order is in a payable state; mandatory approvals are complete.
3. Price, fees, discounts, and currency are determined or verified on the server under the appropriate business version.
4. One full-order payment intent produces at most one successful collection, even if the caller changes the idempotency key.
5. Balance changes, payment records, ledger entries, and business events within the same database must share a consistent commit boundary.

A non-negative balance is only part of correctness. For example, two payments both marked succeeded while the system deducted money only once still violates business rules even though the final balance is non-negative.

## 4. Why check-then-debit is easy to bypass

### 4.1. The gap between read and write

The following illustrative code has a race condition:

```java
// Illustrative code unsafe under concurrent requests.
long available = walletRepository.readAvailable(walletId);
if (available < requiredMinor) {
    return PaymentResult.insufficientFunds();
}
walletRepository.subtract(walletId, requiredMinor);
orderRepository.markPaid(orderId);
```

Suppose the wallet has 100,000 dong with no holds, and two different requests both try to spend 80,000 dong:

| Time | Request A | Request B |
| --- | --- | --- |
| T1 | Reads available 100,000 | |
| T2 | | Reads available 100,000 |
| T3 | Concludes sufficient funds | Concludes sufficient funds |
| T4 | Subtracts 80,000, leaving 20,000 | |
| T5 | | Continues subtracting based on stale conclusion |

If the final operation is `balance = balance - 80000`, the wallet can go negative unless blocked by a constraint. If the application overwrites `balance = 20000` from a precomputed value, a lost update occurs: both orders are considered paid while only 80,000 dong was deducted.

This is a **time-of-check to time-of-use** bug, commonly abbreviated TOCTOU. Wrapping the code with `@Transactional` alone does not define how two transactions contend on the same balance. You need a mechanism ensuring the sufficiency decision and fund deduction cannot be interleaved in a way that breaks invariants.

### 4.2. Common bypass paths

- The pay button is disabled in the UI, yet the API still accepts direct requests.
- The API trusts `amount`, `fee`, `currency`, or `availableBalance` sent by the client.
- A service reads balance from cache and debits the primary database.
- The web channel checks rules, while background jobs, admin APIs, or consumers do not enforce the same rules.
- The order is marked `PAID` before the debit actually succeeds.
- Database errors are caught and execution proceeds as if payment succeeded.
- Negative amount requests turn subtraction into addition; huge amounts overflow arithmetic.

Hiding buttons, rate limiting, or in-process locks within a single instance may help UX or operations. They do not replace protection of shared funding sources across multiple instances.

## 5. Standardizing money and trusted data sources

### 5.1. Using explicit currency units

One option for wallets is `long` in Java and `BIGINT` in the database, representing the smallest supported unit. Always pair values with the currency code and the product's decimal-place configuration; never assume every currency has two decimal places.

For integers, use overflow-checked arithmetic when summing components:

```java
long requiredMinor = Math.addExact(orderTotalMinor, feeMinor);
if (requiredMinor <= 0 || requiredMinor > MAX_PAYMENT_MINOR) {
    throw new InvalidPaymentAmountException();
}
```

`orderTotalMinor` and `feeMinor` here come from server rules. They must be range-checked beforehand. If discounts apply, summing must also use overflow-checked arithmetic and validated discount rules, not just checking the final result.

For decimal representations, `BigDecimal` supports exact arithmetic and rounding control. Compare values with `compareTo`; `equals` also compares scale. You can use `setScale(..., RoundingMode.UNNECESSARY)` and `longValueExact()` to reject values that cannot be represented exactly in the chosen unit. See [Java SE 21: BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).

Example converting a server-calculated USD value into cents:

```java
BigDecimal total = new BigDecimal("73.00");
long cents = total
        .setScale(2, RoundingMode.UNNECESSARY)
        .movePointRight(2)
        .longValueExact();
```

Never pass through `double` mid-flow. For string inputs, bound length and format before parsing to avoid out-of-range values or unnecessary parsing cost. Rounding policy belongs in pricing rules; never round down the payable amount merely to pass a balance check.

### 5.2. Recalculating the payment obligation on the server

Usually the client only needs to send intent fields like `orderId`, `walletId`, and a quote version if quotes are used. The server must retrieve or verify:

- The order belongs to the user or authorized scope.
- Pricing and discounts match a still-accepted version.
- Applicable fees, fee payer, and currency code.
- Payable state and mandatory approval steps.

If a quote has expired, return a result requesting re-confirmation per the API contract. Never silently accept a client-lowered amount as the new payment obligation.

## 6. Atomic debit via conditional update

### 6.1. Illustrative data model

This is a minimal PostgreSQL balance table, not a complete accounting system:

```sql
CREATE TABLE wallet (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    currency CHAR(3) NOT NULL,
    state TEXT NOT NULL
        CHECK (state IN ('ACTIVE', 'FROZEN', 'CLOSED')),
    posted_minor BIGINT NOT NULL CHECK (posted_minor >= 0),
    held_minor BIGINT NOT NULL CHECK (held_minor >= 0),
    CHECK (held_minor <= posted_minor)
);
```

In the example, one wallet has one owner. Systems with multi-user delegation need a matching authorization model checked at processing time; never substitute a client-declared `ownerId`.

Database constraints block certain invalid states even if a buggy write path exists. However, they do not automatically verify permissions, order states, or whether the ledger matches balances.

### 6.2. Combining the balance check with subtraction

After validating inputs and the payment obligation, the following statement can be used for a direct debit:

```sql
UPDATE wallet
SET posted_minor = posted_minor - :required_minor
WHERE id = :wallet_id
  AND tenant_id = :authenticated_tenant_id
  AND owner_id = :authenticated_user_id
  AND currency = :server_currency
  AND state = 'ACTIVE'
  AND :required_minor > 0
  AND posted_minor - held_minor >= :required_minor
RETURNING posted_minor, held_minor;
```

`:...` names are bind parameters of the data-access layer, not strings concatenated into SQL. `authenticated_*` comes from the verified auth context; `server_currency` and `required_minor` come from verified business logic.

In PostgreSQL `READ COMMITTED`, a contending `UPDATE` on the same row waits for the updating transaction. After that transaction commits, the `WHERE` predicate is re-evaluated against the updated row version. Thus, two requests spending 80,000 from the same 100,000 wallet cannot both pass the sufficiency check in this single-row example. See [PostgreSQL 18: Read Committed](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-READ-COMMITTED).

Results must be interpreted accurately:

- One row returned: the debit was applied **within the current transaction**; related records must still be completed and committed.
- Zero rows returned: no wallet satisfied all conditions; you cannot conclude solely from this that funds were insufficient.
- Error raised or commit uncertain: handle under the corresponding technical state; never turn it into success or an insufficient-funds rejection.

Zero rows returned can also happen if the wallet does not exist, belongs to another tenant, has a different owner, uses a different currency, or is frozen. To return a specific error to an authorized caller, lock and inspect the wallet row inside the transaction before deciding. A subsequent read outside the transaction cannot reliably reconstruct the exact cause at failure time.

### 6.3. Completing the business operation in one transaction

Updating the wallet safely is insufficient if ledger writes or order updates occur independently:

```text
BEGIN
  verify and protect payable order state
  claim attempt processing rights / check duplicate request
  conditional debit or lock wallet then check and debit
  if sufficient funds:
      insert payment record and balanced ledger entries
      transition order to PAID via valid transition
      save attempt as succeeded
      insert PaymentSucceeded event into outbox
  if insufficient funds confirmed:
      save attempt as rejected
      perform none of the success mutations above
COMMIT
```

Detailed lock ordering must be consistent across system flows; section 8 describes a more specific order. Never report success to the client before commit succeeds. If writing the ledger, updating the order, or writing the outbox fails after debiting, the transaction must roll back the entire success branch.

An outbox is an event table written in the same transaction as business changes and forwarded later by another processor. Fulfillment consumers must still deduplicate, because event delivery can repeat.

## 7. Choosing concurrency mechanisms suited to the invariant

| Implementation approach | When suitable | Points to handle |
| --- | --- | --- |
| `UPDATE ... WHERE available >= amount` | Spend decision depends on a single balance row | Check row count; update related business records in same transaction |
| `SELECT ... FOR UPDATE` then check and write | Need to read wallet and classify rejection reasons under the same lock | Keep transaction short; use consistent lock ordering |
| Optimistic locking with `version` | Want to detect concurrent modifications before writing | On conflict, re-read and re-decide; never reuse old sufficiency decision |
| `SERIALIZABLE` | Invariant spans multiple rows or result sets | Design bounded full-transaction retry on serialization errors |

With optimistic locking, a single statement often checks `version = :expected_version` and balance sufficiency while incrementing version on write. Zero affected rows may be a version conflict rather than insufficient funds.

If total available funds are computed across multiple rows, such as multiple credit grants or sub-buckets, a single-row predicate does not protect the sum. You need a shared coordinator row, locks covering the scope, or an isolation level matching the entire invariant.

PostgreSQL may require aborting and retrying an entire transaction on serialization errors under strict isolation levels. Retries must be bounded and keep the same payment intent identity. See [PostgreSQL 18: Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

Never perform slow network calls while holding wallet locks. A database transaction cannot roll back an operation already completed at an external payment provider.

## 8. Idempotency: insufficient funds and duplicate requests are separate problems

Concurrency control stops different transactions from overspending shared funds. Idempotency stops the same intent from being reprocessed after duplicate submission or lost responses. A payment flow needs both.

### 8.1. Identifying and storing attempt results

An attempt record can contain:

```text
attempt_id
scope = (tenant_id, actor_id, operation, idempotency_key)
request_fingerprint
order_id, wallet_id, pricing_snapshot_id
result_state = SUCCEEDED | REJECTED
result_code, payment_id, response_payload
created_at, completed_at
```

`scope` must have a unique constraint in the database. The fingerprint binds the key to the canonicalized intent, such as requested order, wallet, and quote version. Do not include fluctuating balances in the fingerprint. Once a result is saved, do not recalculate current price and use that change to reinterpret a replay as a new request.

Ownership can be claimed by inserting under the unique key, handling contention, and locking the attempt row. The flow must verify the insert outcome and only process if it genuinely owns the attempt. Two `SELECT` checks seeing no key cannot prevent two transactions from both inserting.

A simple option is creating the attempt, processing funds, and saving the final result in the same transaction. If the process crashes before commit, all of those roll back together. If committing `PROCESSING` separately beforehand, you must add leases, recovery, and reconciliation; a bare `PROCESSING` flag does not handle crashed processes.

### 8.2. Replay policy after insufficient-funds rejection

This lesson chooses the policy: **same key and same intent return the stored result, including an insufficient-funds result**.

| Scenario | Behavior |
| --- | --- |
| Same key, same fingerprint, result exists | Check current permission then return old result; do not debit again |
| Same key, different fingerprint | Reject key conflict; do not switch key to another intent |
| Two concurrent requests with same key | Only one decides; the other waits or receives in-progress status per API contract |
| Rejected for insufficient funds, user tops up and resends same key | Still returns the old attempt's insufficient-funds result |
| User actively retries after topping up | Generates a new key for the new attempt and re-evaluates all conditions |

Communicate this behavior to clients to avoid pointless retry loops. A system may adopt a different policy, but must define clearly when a rejection is terminal.

Do not purge deduplication records earlier than the window in which clients or infrastructure may retry. When key retention expires, business constraints must still prevent repaying an already paid order.

### 8.3. Flow with locking and persisted rejection outcomes

The pseudocode below designs a full-order single payment within one database. Function names describe responsibilities, not complete Java code:

```text
authenticate actor
normalize request and bound its size
verify actor may access this order and wallet

BEGIN
  claim attempt using unique idempotency scope
  lock attempt row
  reject if request fingerprint differs
  if final result exists:
      revalidate access before returning its saved response
      COMMIT and return saved result

  lock order row
  verify ownership, approval, payable state and pricing version
  calculate required amount from trusted order and fee rules

  lock wallet row
  verify tenant, owner, ACTIVE state and currency
  available = posted_minor - held_minor

  if available < required_minor:
      save attempt as REJECTED / INSUFFICIENT_FUNDS
      COMMIT
      return declined result

  debit wallet while preserving invariants
  insert successful payment with unique business identity
  write balanced ledger entries for principal and fee
  transition order from payable state to PAID
  save attempt as SUCCEEDED
  insert PaymentSucceeded into outbox
COMMIT
return success
```

In this flow, lock order is attempt, order, then wallet. Other branches touching the same objects need a compatible order. A unique constraint on the order's payment identity adds protection when the client changes keys; constraint scope must match the assumption that an order is paid in full once.

The insufficient-funds branch is a normal business outcome that commits the attempt record. Throwing an exception that causes the framework to roll back this transaction would also lose the rejection record; you could then no longer claim replays always return the stored decision. HTTP response mapping must respect the chosen commit boundary.

## 9. Holds: avoiding false rejections at capture time

Many systems place a hold first and capture formally once the transaction is confirmed. Then the entire hold lifecycle must be protected, not just balance comparison at start.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> REJECTED: Insufficient available
    CREATED --> HELD: Atomic hold
    HELD --> CAPTURED: Capture held funds
    HELD --> RELEASED: Cancel and release
    HELD --> EXPIRED: Expire and release
    REJECTED --> [*]
    CAPTURED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
```

For a hold of full amount `a`, the changes are:

| Operation | Monetary condition | Balance change |
| --- | --- | --- |
| Hold | `available >= a`, `a > 0` | `held += a`, `posted` unchanged |
| Capture held funds | Hold still `HELD`, matching wallet, amount, and obligation | `posted -= a`, `held -= a` |
| Release | Hold still `HELD` and cancel/expire permitted | `held -= a`, `posted` unchanged |

A wallet has `posted = 100,000`, `held = 80,000`, so `available = 20,000`. Capturing the exact 80,000 hold must result in `posted = 20,000`, `held = 0`, `available = 20,000`. Re-checking `available >= 80,000` at capture would falsely reject because those funds were already set aside for that hold.

Capture must verify the **specific hold**, not merely that total `held_minor` is large enough. A hold for order A must never be used to capture order B. Actor permissions, expiration, and frozen-wallet policies must also be checked per the business contract.

Updating hold state, balance, and ledger entries must occur in the same transaction. Concurrent capture and release must contend on the same hold record; only one transition out of `HELD` may win. Hold and wallet locking rules must be consistent between APIs and expiration jobs.

An expiration timestamp does not reduce total holds by itself. You need an idempotent, recoverable release operation. If a capture arrives after expiration, check expiration per policy rather than relying solely on whether a background job has already run.

If the final amount exceeds the held amount, the increment must be checked and held additionally per policy before capture. This lesson does not assume overages may be automatically debited.

## 10. Distinguishing insufficient funds from errors and unknown outcomes

A technical error does not prove the customer has insufficient funds. Result contracts should separate these categories:

| Result category | Example | Required behavior |
| --- | --- | --- |
| Confirmed business decline | Wallet locked and verified, available below total payable | Persist rejection per policy; produce no success effects |
| Wrong permission or state | Different wallet owner, unapproved order, frozen wallet | Reject by permission/state; never use balance checks to leak data |
| Retryable contention | Deadlock, applicable serialization failure | Roll back, bounded retry of full transaction with same intent |
| Technical failure | Cannot connect to database | Return appropriate service error; never label as insufficient funds |
| Unknown outcome | Connection lost around commit or lost gateway response | Query or replay with same key; reconcile before creating new charge |

Example rejection response using an API contract choice of HTTP `409 Conflict`:

```json
{
  "code": "INSUFFICIENT_FUNDS",
  "message": "Available balance is insufficient to complete the payment.",
  "attemptId": "pay-attempt-7f3a",
  "retryable": false
}
```

`409` is this API's choice, not a mandatory HTTP code for all insufficient-funds cases. `retryable: false` here means do not auto-retry the same attempt; the user can still top up and actively initiate a new attempt. The API contract should explain this meaning.

Expose exact balance or shortfall amounts only to principals authorized to view the wallet, if the product requires it. Unauthorized requests must not distinguish a funded wallet from an empty one.

### When an external payment provider is involved

An authoritative insufficient-funds decline from a provider and a timeout calling the provider are two different outcomes. On timeout, the charge may already have succeeded. Persist an unknown state, query status, handle verified callbacks, and reconcile using a stable operation identifier.

An outbox prevents losing the intent to send after commit, yet resending must still use provider idempotency if supported or appropriate query/reconciliation mechanisms. Never assume an external effect happened once just because the internal transaction committed once.

## 11. Handling patterns that create business vulnerabilities

| Pattern | Why dangerous | Remediation |
| --- | --- | --- |
| Allow negative balance and fix later | Creates unbacked credit outside prepaid policy and risks unpaid fulfillment | Block immediately at debit or hold operation |
| Deduct partial amount when short | Turns full payment into out-of-contract partial payment | Reject in full or use a designed split-funding flow |
| Waive/reduce fees when short | Client receives service without paying full obligation | Compute and validate totals via server rules |
| Swap source wallet via arbitrary `walletId` | Spends another user's or tenant's money | Object-level authorization and scope checks in write flow |
| Debit succeeds, order update fails, still commit | Money and entitlement diverge | Use shared transaction for related internal records |
| Debit then refund via separate command on error | Process can crash in between; refund could also duplicate | Roll back if uncommitted; if committed, use identified refund with separate entries |
| Trust success callbacks unconditionally | Bypasses balance, approval, or allows forged states | Authenticate source, match obligation, enforce state transitions |
| Capture hold then release same hold again | Wrongly restores available funds or makes held total negative | Transition hold out of HELD once inside transaction |

Never use system accounts or admin privileges as a shortcut to bypass all invariants. A valid adjustment requires dedicated permissions, a reason, and an audit trail; it is not a default way to make an underfunded payment succeed.

## 12. Testing logic abuse scenarios

The following scenarios are test designs for payment flows, not merely checking message strings. Each case must verify balances, holds, order state, payment records, ledger, idempotency results, and events after transactions finish.

### 12.1. Boundary and monetary input tests

| Case | Expected outcome |
| --- | --- |
| `available = required` | Succeeds; post-transaction available equals 0 |
| `available = required - 1` minor unit | Insufficient funds; no success effects |
| `posted` sufficient but `posted - held` insufficient | Rejected based on available balance |
| Enough for order price, short after fee | Rejected; fee is not dropped |
| Negative or zero amount on debit API | Invalid input; no subtraction executed |
| Sum of price and fee overflows `long` | Rejected before write; never wraps negative |
| Wrong currency or excessive precision | Rejected or routed through defined conversion flow |

If the business supports free orders, design a dedicated flow for a zero total. Never relax the positive-debit condition just to accommodate that case.

### 12.2. Concurrency tests

1. Initialize a wallet with 100,000, zero holds, and two orders each requiring 80,000.
2. Use two independent connections and transactions; start requests nearly simultaneously via a barrier rather than relying solely on `sleep`.
3. Wait for both to finish and inspect committed state.
4. Expect at most one order paid, 20,000 remaining in wallet, and one successful collection effect.
5. If the transaction layer auto-retries conflicts, final expectations must still hold; if returning a technical conflict, the losing request must leave no success effect.

Run scenarios against the target database and isolation level, not just mocked repositories. Add a case where one flow holds funds while another debits directly to verify both share the same available pool.

### 12.3. Duplicate request and recovery tests

- Send same key and payload multiple times and concurrently: at most one collection effect.
- Send same key with changed wallet, order, or quote version: key conflict, no re-debit.
- Use multiple keys for an already paid order: no second successful payment appears.
- Insufficient-funds decline, top up, replay old key: returns old result per lesson policy.
- Create new key after top-up: re-evaluates order state, permissions, price, and balance.
- Lose response after commit then replay: returns existing payment, no second debit.
- Inject failure after debit but before ledger write or order update: entire success branch rolls back.
- Deliver event to consumer twice: fulfillment effect executes only once.

### 12.4. Authorization and state machine tests

Attempt to pay using someone else's wallet, another tenant's wallet, a frozen wallet, and an unapproved order. Even with sufficient balance, all must fail by permission or state; no bypasses via direct APIs, background jobs, or callbacks.

For holds, race two processes to capture and release the same hold. The result must be one valid terminal state, no double capture, no release after capture, and no negative held total. Include an expired hold whose background job has not yet run.

A useful invariant property when testing sequences of wallet operations is:

```text
After every committed state:
    posted_minor >= 0
    0 <= held_minor <= posted_minor
    held_minor matches sum of active holds in the model
    posted_minor changes match recorded ledger entries
    every PAID order has valid payment evidence
```

## 13. Observing and operating rejection outcomes

Record `attemptId`, result code, order/wallet identifiers per the system's data protection level, amount, currency, rule version, and correlation ID. Detailed financial records should reside in access-controlled storage; never log auth tokens, card details, or full sensitive payloads.

Useful signals include insufficient-funds decline rate, idempotency conflicts, transaction retries, lock wait times, constraint failure events, and reconciliation mismatches. A spike in rejections can be normal usage or abuse; evaluate context before blocking.

Reconciliation must detect discrepancies between balances, total holds, ledger entries, and payment states. When inconsistency is found, halt risky operations on the affected scope and resolve via an audited adjustment workflow. Never silently edit a single balance figure and assume all other entries are fine.

## 14. Criteria to consider the flow protected against insufficient funds

A trustworthy insufficient-balance handling flow should answer:

- Which components make up available balance, and where are fees included in the obligation?
- Who is authorized to use the wallet, pay the order, and perform each state transition?
- At which operation are funds atomically held or debited?
- When two requests run concurrently, which mechanism decides which one gets the funds?
- On duplicate submission or lost responses, by which identity is the saved result retrieved?
- On decline, which success effects are guaranteed not to exist?
- When funds are held, do capture and release contend on the same hold?
- On uncertain commits or provider timeouts, how does the system query and reconcile?

The focus of this lesson is preserving invariants throughout the payment lifecycle: authorized funding source, accurate obligation price, authorized state transitions, consistent persistence, and each intent producing effects strictly under published policy.
