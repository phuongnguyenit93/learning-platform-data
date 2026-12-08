# Double spend race — Preventing a value source from being over-consumed

## 1. What is a double spend race?

A **double spend race** is a situation where competing operations simultaneously consume a single value source or usage right, causing the total accepted effect to exceed the allowed amount.

In business applications, that source may be an internal credit balance, reward points, a gift card, a remaining refundable amount, or a promotion redemption right. You do not need a blockchain for double spend to occur.

This lesson belongs to the **Race Conditions** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The focus is on protecting balances, object states, object-level permissions, and single-effect guarantees when requests arrive concurrently or are resent.

After this lesson, you will be able to:

- Recognize the gap between checking a balance and recording consumption.
- Distinguish between double spend, lost update, and duplicate request.
- Identify invariants that must be protected with transactions and atomic operations.
- Combine balance limits, business locks, and idempotency.
- Design holding, capturing, and releasing value without creating two conflicting effects.
- Test actual stored outcomes under concurrency and timeouts.

## 2. Scenario: a credit wallet paying for two orders

An application has an internal credit wallet W with an available balance of 100,000 currency units. Two orders, O-1 and O-2, each require 80,000 in the same currency as the wallet.

The user has permission to pay both orders, opens two windows, and sends the requests almost simultaneously.

A flawed design might look like this:

```java
// Bug illustration: balance check and deduction are two unprotected operations.
Wallet wallet = wallets.find(walletId);
if (wallet.availableMinor() >= order.payableMinor()) {
    wallets.saveBalance(
            walletId,
            wallet.availableMinor() - order.payableMinor());
    orders.markPaid(order.id());
}
```

Execution schedule:

| Step | Paying O-1 | Paying O-2 |
|---|---|---|
| 1 | Read balance 100,000 | |
| 2 | | Read balance 100,000 |
| 3 | Check sufficient 80,000 | |
| 4 | | Check sufficient 80,000 |
| 5 | Write balance 20,000, mark O-1 paid | |
| 6 | | Write balance 20,000, mark O-2 paid |

Both orders are accepted for a total of 160,000, yet the balance only decreases by 80,000. The user has received effects exceeding the allowed value.

Notably, the final balance is still non-negative. A check that only looks at `balance >= 0` can miss the bug. Both the deductions and the paid orders must be reconciled together.

## 3. Distinguishing three bugs often lumped together

### 3.1. Lost update

Two operations read the same balance and overwrite it with a result computed from the stale copy. The example above ends at 20,000 even though two 80,000 charges were accepted.

Switching to direct subtraction in the database avoids writing a value computed from a stale copy:

```sql
UPDATE wallet_account
SET available_minor = available_minor - :amount
WHERE tenant_id = :tenantId AND id = :walletId;
```

However, without a sufficient-funds condition, the statement can drive the balance negative. Avoiding a lost update does not mean avoiding double spend.

### 3.2. Duplicate request

A payment attempt for O-1 committed, but the response was lost. The client resends the same intent.

This is a case where the old command must be recognized so the balance is not deducted a second time. Idempotency helps return the already stored result.

### 3.3. Two distinct intents sharing a balance

Paying O-1 and paying O-2 are two distinct intents. They can have two completely valid idempotency keys.

Both still must compete for the shared value pool. An idempotency table cannot decide whether the wallet has enough funds for the sum of both orders.

| Protection layer | Question solved |
|---|---|
| Atomic balance condition | Is there still enough value for this new operation? |
| Business lock per order | Does this order already have a successful payment? |
| Idempotency | Has this same intent already produced an effect? |
| Authorization | Is the principal allowed to use this wallet and pay this order? |
| Version and state machine | Are this content and state still eligible for payment? |

Each layer has its own responsibility. Success at one layer does not permit skipping the remaining layers.

## 4. Write down invariants before fixing code

### 4.1. Balance and ledger invariants

The direct payment model in this lesson has no pending holds:

```text
availableMinor >= 0

availableMinor
    = openingMinor
    + sum of committed credits
    - sum of committed debits
```

Every debit must be tied to a specific business effect, matching the right wallet, tenant, and currency.

Integer values must have their domain, units, and conversions validated. Negative numbers, zeros disallowed by policy, integer overflow, or currency mismatches can turn a deduction into incorrect behavior even without a race.

### 4.2. Per-order invariants

In a model where each order has only one final payment:

1. Only an order awaiting payment may transition to PAID.
2. The price must come from the authoritative total of the exact order version.
3. An order has at most one successful payment record.
4. PAID must have a corresponding debit and payment record.
5. There must be no successful debit for a rolled-back payment.

If the product supports partial payments or splitting across multiple payment methods, the unique key must change to match that model, such as per payment obligation or payment split. Do not blindly apply a "one row per order" rule to a different business model.

### 4.3. Permission and context invariants

- A wallet belonging to another tenant or user must not be used simply by knowing the wallet ID.
- Having permission to use a wallet does not automatically grant permission to pay an arbitrary order.
- The client must not self-declare the amount to deduct, the PAID state, or the owner.
- Decisions must verify the exact target object, currency, and content version.

These checks must apply across every API path, worker, import, and admin tool capable of producing the same effect.

## 5. Balance limits must live at the atomic write point

### 5.1. Conditional update

The example uses PostgreSQL; parameter names follow data-access layer conventions:

```sql
UPDATE wallet_account
SET available_minor = available_minor - :amount
WHERE tenant_id = :tenantId
  AND id = :walletId
  AND currency = :currency
  AND status = 'ACTIVE'
  AND :amount > 0
  AND available_minor >= :amount;
```

The amount and currency are taken from the verified order, not from client-chosen fields.

- One row updated: the deduction succeeded within the current transaction.
- Zero rows updated: the order must not be marked paid.
- Only after commit does a successful payment result exist.

Under PostgreSQL READ COMMITTED, a competing UPDATE can wait for the earlier transaction and re-evaluate the condition against the updated row version. With a balance of 100,000 and two 80,000 charges, the second charge no longer satisfies the condition if the first commits. If the first rolls back, its value is not consumed. See [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

This property protects a simple condition on the wallet row being updated. Do not infer that it automatically protects every aggregate condition spanning multiple wallets or multiple tables.

### 5.2. Database constraints support defense in depth

```sql
CREATE TABLE wallet_account (
    tenant_id        uuid NOT NULL,
    id               uuid NOT NULL,
    currency         text NOT NULL,
    status           text NOT NULL,
    available_minor  bigint NOT NULL CHECK (available_minor >= 0),
    PRIMARY KEY (tenant_id, id)
);
```

`CHECK` does not replace the UPDATE condition and row-count handling. It is a guardrail so that a buggy write path cannot easily create a negative balance.

Consistency across the wallet, ledger, and order is a multi-row relationship. PostgreSQL does not support using CHECK as a general guarantee referencing data in other rows. Transactions, locks, and appropriate constraints are needed. See [PostgreSQL — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

### 5.3. One transaction must cover the entire effect

The following steps must commit together:

```text
debit wallet
+ append debit entry
+ record unique payment for order
+ transition order to PAID
+ save command receipt
+ record business audit and outbox
```

If the order hits a version conflict after debiting the wallet, the entire transaction must roll back. If ledger insertion fails, the deduction must not be kept while returning an error to the client.

Do not split steps into independent transactions merely to shorten lock duration without designing a recovery workflow.

## 6. Two distinct uniqueness scopes

### 6.1. Uniqueness per command

An idempotency scope may look like:

```text
(tenantId, authenticatedActorId, operation, idempotencyKey)
```

The receipt binds to the wallet ID, order ID, expected version, and meaningful parameters. The same key with a different intent must be rejected.

The client-supplied key is only a proposed identifier for the intent. The actor and tenant in the key scope are established by the server.

### 6.2. Uniqueness per business effect

Example:

```sql
CREATE UNIQUE INDEX one_payment_per_order
ON order_payment (tenant_id, order_id);

CREATE UNIQUE INDEX one_debit_per_effect
ON wallet_entry (tenant_id, effect_id);
```

Key columns need appropriate NOT NULL constraints. A complete schema also needs tenant-scoped foreign keys, positive amounts, and corresponding object constraints.

The per-order constraint prevents two different actors or two different keys from paying twice for one order in this model. The effect ID constraint prevents recording the same ledger effect twice.

Conversely, generating a new effect ID for every attempt does not prevent duplicates. The effect identifier must be tied to a stable business intent or obligation, not changed arbitrarily on every retry.

When a refund or cancellation occurs, preserve history and create the appropriate accounting entries. Deleting a receipt or payment record to "allow re-running" can reopen a path to spending value a second time.

## 7. Java payment service illustration

### 7.1. Contract and scope

```java
public record PayWithCredit(
        UUID orderId,
        UUID walletId,
        long expectedOrderVersion,
        String idempotencyKey
) {}
```

The code below illustrates paying with internal credit within a single PostgreSQL database. It does not call an external payment gateway.

The repositories, domain types, and receipts are application contracts to implement. This is not a standalone program you can copy and run directly.

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public PaymentResult pay(PayWithCredit command, AuthenticatedActor actor) {
    validation.requireValid(command);

    Order order = orders.lockByTenantAndId(
            actor.tenantId(), command.orderId())
            .orElseThrow(OrderNotAccessibleException::new);

    Wallet wallet = wallets.lockByTenantAndId(
            actor.tenantId(), command.walletId())
            .orElseThrow(WalletNotAccessibleException::new);

    access.requirePayOrderWithWallet(actor, order, wallet);

    CommandScope scope = new CommandScope(
            actor.tenantId(), actor.id(), "PAY_WITH_CREDIT");

    String intentDigest = fingerprints.forCreditPayment(scope, command);
    ReceiptClaim claim = receipts.claimOrLoad(
            scope, command.idempotencyKey(), intentDigest);

    if (claim.isReplay()) {
        claim.requireSameIntent(intentDigest);
        access.requireReadPaymentResult(actor, claim.resultId());
        return results.loadPayment(claim.resultId());
    }

    order.requireState(OrderState.AWAITING_PAYMENT);
    order.requireVersion(command.expectedOrderVersion());
    order.requirePayableQuote(clock.instant());
    order.requirePositivePayableAmount();
    wallet.requireSameCurrency(order.currency());

    long amount = order.payableMinor();
    UUID effectId = claim.effectId();

    int changed = wallets.debitIfSufficient(
            actor.tenantId(), wallet.id(), order.currency(), amount);

    if (changed != 1) {
        throw new CreditUnavailableException();
    }

    entries.appendDebitUnique(
            actor.tenantId(), wallet.id(), effectId,
            order.id(), order.currency(), amount);

    payments.insertUniqueForOrder(
            actor.tenantId(), order.id(), wallet.id(), effectId, amount);

    int paid = orders.markPaidIfVersionMatches(
            actor.tenantId(), order.id(),
            command.expectedOrderVersion(), effectId);

    if (paid != 1) {
        throw new PaymentConflictException();
    }

    PaymentResult result = results.createPayment(
            claim.commandId(), effectId, order.id(), amount);

    receipts.complete(claim, result.id());
    audit.appendCreditPayment(actor, order, wallet, effectId);
    outbox.appendOrderPaid(order.id(), effectId);

    return result;
}
```

### 7.2. Conditions repositories must satisfy

- Operations share the same database transaction and connection managed by the transaction manager.
- Locking the order row stabilizes state, amount, and version during the decision.
- Locking the wallet row in the example also stabilizes wallet attributes used for authorization. The conditional UPDATE remains where the balance limit is enforced.
- `claimOrLoad` relies on a unique constraint, not merely a SELECT before INSERT. A new receipt only commits alongside a successful result.
- When two claims compete, the side that fails to create the claim reads the committed result and verifies the digest; it must not overwrite the old digest.
- The deduction, entry, payment, order status, receipt, DB audit, and outbox all roll back together on failure.
- Unique or conflict errors after debiting must not be caught and ignored just to commit the remainder.
- The publisher only emits committed outbox records; the API only returns success after commit.

An implementation may use a conditional UPDATE without separately locking the wallet if authorization conditions and related attributes are properly protected by another mechanism. Do not omit the lock merely because the subtraction is atomic while forgetting other data participating in the decision.

### 7.3. Permissions and version must not be skipped on retry

Receipts must be read in the right scope and data returned only after checking permissions. One person must not read another person's result simply by knowing the idempotency key.

Prices and totals must bind to the order version. If prices, discounts, or items change, the relevant version must increment and stale decisions must be re-evaluated per contract.

An old command result is the history of one payment. If a refund occurred later, returning the old receipt does not mean the current state is still "never refunded".

### 7.4. Transactions must actually work

With Spring, calls must go through the configured transaction management mechanism. Self-invocation in proxy mode does not create a transaction from the annotation; rollback rules must also match the exception types used. See [Spring — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

Do not make slow network calls or wait on user input while holding wallet locks. Maintain a consistent lock ordering across write paths; in the example, order then wallet, followed by receipt and dependent records. Multi-object commands need a total ordering, deadlock handling, and whole-transaction retry when appropriate.

## 8. When value must be held before capture

### 8.1. The hold model

Some business flows must reserve value before final confirmation. In that case, you can use:

```text
postedMinor = posted ledger balance
heldMinor = total active holds
availableMinor = postedMinor - heldMinor

0 <= heldMinor <= postedMinor
```

For example, posted balance is 100,000, hold is 80,000:

```text
posted = 100,000
held = 80,000
available = 20,000
```

Placing a hold must verify sufficient available balance within the same atomic operation. Do not create multiple holds and then run a batch job to sum them up and check whether they exceeded the balance.

### 8.2. Competing capture and release

```mermaid
stateDiagram-v2
    [*] --> HELD: Hold placed successfully
    HELD --> CAPTURED: Finalize spend
    HELD --> RELEASED: Cancel or expire per policy
    CAPTURED --> [*]
    RELEASED --> [*]
```

In this simplified model:

- Capture: decreases both posted and held by the same amount.
- Release: decreases only held.
- A hold must never be both CAPTURED and RELEASED.
- Duplicate callbacks must not capture or release a second time.

The two commands must compete on the same hold via row locking or conditional state transition. Updating the hold state, counters, and related entries must happen in the same transaction.

Marking RELEASED first and restoring available balance in another transaction, or restoring first and checking hold state afterward, can break the invariant.

### 8.3. Do not auto-release when the external outcome is unknown

If an external system may have already captured but the callback is delayed, a local timeout does not prove the capture did not happen.

A real-world design may require a pending-capture or reconciling state, a stable operation identifier, and a cancel/confirm protocol with the external party. If a hold is released and a successful capture arrives late, the application may have already allowed the user to spend the same value again.

The three-state diagram above only fits a well-defined internal transition scope. Do not treat it as a complete protocol for every payment gateway.

## 9. Why single measures usually fail

| Measure | Limitation |
|---|---|
| Disabling the pay button after the first click | Does not block two windows, other clients, or direct requests |
| Reading balance from cache | Data may be stale; cache is not the authoritative write point |
| Adding `@Transactional` alone | Does not protect a check-before, update-after condition |
| Using idempotency keys alone | Two distinct intents still compete for the same balance |
| Using optimistic version on the order alone | Two different orders still share the same wallet |
| Checking only that balance is non-negative | Can miss ledger entries and orders written wrongly or missing |
| Locking within a single JVM | Other instances and workers do not share that lock |
| Using a single consumer per order | Multiple orders still share the same wallet |
| Using a Redis lease alone | An old worker can continue after lease expiry if the write point does not block it |
| End-of-day reconciliation only | Detects issues after goods or usage rights have already been granted |

Rate limiting and alerting can reduce abuse, but do not replace an atomic balance condition. An attacker does not need to send thousands of requests to exploit a gap when two requests suffice to break it.

If using fencing tokens for leases, the write target must actually reject stale tokens. Logging the token does not protect the balance.

## 10. Timeouts, retries, and effects outside the database

### 10.1. Committed but lost response

```text
debit wallet + record payment + update order + save receipt
-> COMMIT
-> response lost
-> client retries with same key
```

The expected outcome is returning the old receipt without creating a new entry or deducting money again.

Reconcile using a read source with appropriate guarantees, such as the transaction primary. Not seeing the receipt in a lagging replica or cache is insufficient to conclude the previous attempt did not commit.

If the previous attempt is still running, unique constraints and related locks must coordinate with that attempt. Not seeing an immediate result does not permit inventing a new key and re-invoking external effects.

### 10.2. Technical error retries differ from business conflict retries

- Rolled-back deadlock or serialization failure: can retry the whole transaction, re-reading and re-checking conditions, up to a limit.
- Stale order version: must re-verify intent; do not silently rewrite expected version to force payment.
- Insufficient credit: is a business outcome at evaluation time, not a reason to skip checks.
- Uncertain commit failure: preserve identity and reconcile.

Never keep using a failed transaction. A retry must open a new transaction outside the old attempt.

### 10.3. Outbox and consumers

Granting service access or shipping goods usually happens after payment. Write the outbox in the same transaction so events only exist for committed payments.

Publishers may redeliver events; receivers must prevent duplicate effects keyed by the payment effect ID or corresponding business identifier. One wallet deduction does not guarantee that a fulfillment system lacking idempotency will only deliver once.

If the wallet lives in a separate service, a transaction in the order service does not automatically cover it. You need debit/hold APIs with stable identity, status queries, reconciliation, and recovery workflows. Do not retain the "rolls back together" assumption when system boundaries change.

## 11. Testing based on committed effects

### 11.1. Two different orders sharing a wallet

Prepare a wallet with 100,000, two orders of 80,000 each, two distinct command identities, and valid permissions. Run two concurrent transactions through the real service.

Assuming no technical faults outside the test scenario:

```text
successful payment = 1
PAID order = 1
available = 20,000
total debit = 80,000
successful receipt = 1
successful payment outbox = 1
```

Also test with two 50,000 orders to verify the case where both are allowed to succeed: final balance is 0 and total debit is 100,000. A solution that blocks every second command also fails business requirements.

### 11.2. Scenario matrix

| Scenario | Expected outcome |
|---|---|
| Same wallet, two orders exceeding total balance | Only amounts within the limit commit |
| Same wallet, two orders summing exactly to balance | Both can succeed, final balance equals 0 |
| Same order, same key sent concurrently | One effect, same stored result |
| Same order, two different keys | Does not create two successful payments |
| Same order, using two different wallets | Per-order constraint prevents duplicate payment |
| Same key but changed order or wallet | Intent conflict |
| Client sends negative amount or self-applies discount | Rejected or field is not used as authoritative price |
| Wallet in another tenant or outside granted scope | Does not deduct or leak balance |
| Order price changes before payment | Expected version or quote condition blocks stale decision |
| Ledger write fails after deduction | Balance and entire effect roll back |
| Response lost after commit | Retry does not deduct a second time |
| Competing capture and release on same hold | Only one final state transition commits |
| Redelivered capture or release callback | Does not alter balance again |
| Old worker continues after losing lease | Write-point condition blocks invalid effect |
| Two instances using same wallet | Invariant still holds, independent of JVM locks |

This table states criteria for an implementation, not a claim that the example in this lesson has been executed as a test.

### 11.3. How to build useful concurrency tests

Use the same database engine as production and separate connections per transaction. Synchronize starting points with a latch or barrier; avoid placing a barrier where one transaction already holds a lock that the other transaction needs to reach the barrier.

For legacy buggy code, controlled injection points in the test environment can force both threads to read the balance before writing. Never add `sleep` to production as a "race fix".

Read state after attempts complete using a fresh transaction. Check balance, ledger, payment, order, receipt, and outbox together. Counting HTTP 200s or checking non-negativity alone is not enough.

A lost-response-after-commit scenario must simulate that exact boundary; throwing an exception before commit only proves rollback.

## 12. Audit and decisions to lock down

Successful audits should attach actor, tenant, wallet, order, command ID, effect ID, amount, currency, order version, and outcome. Do not log credentials or unnecessary sensitive data.

Monitor signals such as repeated attempts to overspend balance, same key with different payloads, multiple attempts on the same order, or unusual contention on the same wallet. Alerts aid investigation; the write point must still block invariant violations.

Before deployment, answer:

- Where is the authoritative source of value?
- Does available balance already subtract pending holds?
- What is the command key and what is the business effect key?
- Which version is the payable price bound to?
- How are permissions checked for both the wallet and the order?
- Do all debits, credits, holds, captures, releases, and refunds use a compatible protocol?
- When a commit or capture outcome is unknown, what evidence does the system reconcile with?
- Do external systems prevent duplicate effects and handle late events?

For the internal credit example, double spend protection requires simultaneously keeping the balance within bounds, recording complete ledger entries, and paying each obligation only as permitted by the model. Idempotency, state machines, and object-level permissions continue to protect that outcome across both concurrent requests and retries.
