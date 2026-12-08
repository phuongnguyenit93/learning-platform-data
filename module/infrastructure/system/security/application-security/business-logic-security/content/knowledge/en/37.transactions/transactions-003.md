# Commit failure behavior: handling uncertainty about whether a transaction committed

## 1. Why is commit failure a business security issue?

In the **Transactions** chapter, commit is the step that finalizes a transaction's changes. An API can check permissions properly, compute the right price, and update balances accurately, yet still double-charge if it interprets every error at `commit()` as "no changes were made".

Consider an internal wallet purchase:

1. The server verifies the order is eligible and the payable amount is 100,000 configured currency units.
2. Inside a transaction, the service debits the wallet, transitions the order to `PAID`, and persists an operation receipt.
3. The application sends `COMMIT`.
4. The database commits successfully, but the connection drops before the application receives the response.
5. The application sees an exception. If it creates a new operation and debits the wallet again, the customer can be charged twice for the same purchase.

Within the scope of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, this bug directly relates to business invariants, state machines, object-level authorization, and idempotency. A user does not need to exploit SQL injection: resending requests, inducing load, or leveraging timeouts can expose an unsafe error-handling flow.

The goal of this lesson is to determine **what is known**, **what is unknown**, and how retries converge to a single business outcome without creating extra effects.

## 2. Separating true DB state from what the application observes

At the data layer, a transaction has either committed or rolled back. When the connection drops right at commit, the application may not know which outcome occurred.

| Observed outcome | What can be asserted | Primary action |
|---|---|---|
| `COMMITTED` | Commit acknowledgment was received, or a committed receipt was read per system protocol | Return or recover the persisted result |
| `NOT_COMMITTED` | Reliable evidence shows the transaction did not commit, such as a confirmed rollback prior to any commit | May terminate as failed or retry if error permits |
| `UNKNOWN` | Insufficient evidence to conclude commit or rollback | Query and resolve using the same operation identity |

`UNKNOWN` is the application's state of knowledge, not half a transaction committed by the DB. If all changes truly belong to the same transaction, they still commit together or roll back together; the caller simply lacks information about that outcome.

```mermaid
flowchart TD
    A[Transaction in progress] --> B[Send COMMIT]
    A --> C[Confirmed rollback]
    B --> D[Receive success acknowledgment]
    B --> E[DB rejects with non-commit guarantee]
    B --> F[Lost response or unclassified error]
    D --> G[Known committed]
    E --> H[Known not committed]
    C --> H
    F --> I[Outcome unknown]
    I --> J[Look up receipt and resolve same operation]
    J --> G
    J --> K[Retry same identity under unique constraint]
```

The diagram illustrates the application's viewpoint. There is no direct edge from "receipt not found on a single read" to "definitely rolled back", because the first transaction may still be processing or the read source may not yet reflect recent data.

Guarantees in this lesson assume all involved tables support transactions, share the same local transaction, and have no hidden out-of-transaction effects. Autocommit, separate connections, or calls to other services change the scope requiring analysis.

## 3. Classifying failures by timing and evidence

### 3.1. Outcome matrix

| Failure point | Example | Safe interpretation |
|---|---|---|
| Before writing data | Invalid permissions, disallowed order state | No effect started; return appropriate business error |
| In transaction, before commit | An SQL statement fails, application rolls back and receives confirmation | Transaction rolled back; no remaining effect from that attempt in that transaction |
| At commit, explicit DB rejection | Deferred constraint check or conflict aborted by the engine | Conclude non-commit only per specific DB and driver guarantees |
| At commit, connection lost | DB may have processed commit while response never arrived | Outcome unknown; do not create a new operation |
| Client-side timeout or cancellation | Request expires while DB side may still be running | Timeout does not prove the transaction rolled back |
| After successful commit | JSON serialization error, logging error, or HTTP send error | Business transaction still committed |
| Post-commit event emission | Publishing or calling another service fails | Must recover post-commit step; do not blindly undo committed data |

Some engines can report serialization, constraint, or other errors at the commit boundary. Consult documentation and error classifications for the deployed engine/driver. Do not infer from a message string containing "commit failed" that every error type shares the same outcome.

SQLState, vendor error codes, and exception types are classification inputs. They become outcome evidence only when tied to known DBMS guarantees. A "transient" label or connection exception does not prove the operation was never finalized.

### 3.2. Rollback after a commit error does not erase the past

After `commit()` throws an exception, applications often try `rollback()` to clear any still-open transaction. That can be reasonable cleanup for connection state, but it is not an outcome verification step.

If commit genuinely succeeded on the DB, a subsequent rollback cannot reverse the finished transaction. Even if the rollback call returns normally, it does not turn the previous transaction into "not committed". If rollback also errors, the application gains even less evidence about the prior outcome.

Similarly, closing or evicting a broken connection does not prove the transaction failed to commit. Resource cleanup and determining business outcomes are two separate tasks.

## 4. Error-handling patterns prone to duplicate effects

The following pseudocode equates an unknown outcome with proven failure:

```java
try {
    debitWallet();
    markPurchasePaid();
    connection.commit();
} catch (SQLException failure) {
    connection.rollback();
    retryPurchaseWithANewOperationId();
}
```

The problems lie in the behavior after the exception:

- The first commit may have succeeded.
- A new Operation ID makes the retry look like an independent business action.
- Without business constraints on the order or debit, the wallet can be debited again.
- A rollback error can mask the original exception and hinder investigation.
- If the `try` block also contains post-commit operations, exceptions from those operations may be misinterpreted as transaction failures.

Another unsafe fix is immediately crediting back the wallet whenever `commit()` errors. If the first attempt actually rolled back, the compensating credit creates phantom money in the model; if the first attempt committed but the compensation process repeats, it can credit multiple times.

Compensation may only run after accurately determining the effect to compensate, via a separate business operation with authorization, state checks, and deduplication locks. Never use compensation as a substitute for resolving an unknown outcome.

## 5. Designing receipts alongside business invariants

### 5.1. Invariants for a wallet purchase

In this example, one order is paid in full by one wallet, with no installments or refunds in the same flow. Protect:

```text
Wallet balance is non-negative.
One purchase has at most one successful wallet debit receipt.
Receipt, wallet balance, and order PAID state commit or roll back together.
Same idempotency key with different request content cannot be reused.
Only principals authorized on the order and wallet may execute or look up results.
Amount and currency come from authoritative order data.
```

The idempotency key identifies a resent request. The business key on the order protects against a client changing keys to request paying the same purchase again. Both are needed, because a new key does not grant permission to debit funds a second time.

### 5.2. Illustrative schema

```sql
CREATE TABLE wallet (
    tenant_id VARCHAR(64) NOT NULL,
    wallet_id VARCHAR(64) NOT NULL,
    owner_id VARCHAR(64) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    balance_minor BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, wallet_id),
    CHECK (balance_minor >= 0)
);

CREATE TABLE purchase_order (
    tenant_id VARCHAR(64) NOT NULL,
    purchase_id VARCHAR(64) NOT NULL,
    buyer_id VARCHAR(64) NOT NULL,
    wallet_id VARCHAR(64) NOT NULL,
    total_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    status VARCHAR(16) NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, purchase_id),
    FOREIGN KEY (tenant_id, wallet_id)
        REFERENCES wallet (tenant_id, wallet_id),
    CHECK (total_minor > 0),
    CHECK (version >= 0),
    CHECK (status IN ('OPEN', 'PAID', 'CANCELLED'))
);

CREATE TABLE wallet_debit_receipt (
    operation_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    actor_id VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    purchase_id VARCHAR(64) NOT NULL,
    wallet_id VARCHAR(64) NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    UNIQUE (tenant_id, actor_id, idempotency_key),
    UNIQUE (tenant_id, purchase_id),
    FOREIGN KEY (tenant_id, purchase_id)
        REFERENCES purchase_order (tenant_id, purchase_id),
    FOREIGN KEY (tenant_id, wallet_id)
        REFERENCES wallet (tenant_id, wallet_id),
    CHECK (amount_minor > 0)
);
```

`balance_minor` and `amount_minor` represent integer monetary amounts in the minor unit defined by the system for the respective currency. Conversion, rounding, and limits must be predefined; do not use binary floating-point numbers to derive payment amounts.

The receipt is proof of committed success, not a `PENDING` row committed separately before starting the wallet debit. The receipt row may be inserted early in the transaction to claim the unique lock, but must not commit if debiting the wallet or changing the order state fails.

`request_hash` is computed from normalized request content, such as purchase ID, requested version, and operation type. Actor/tenant identities come from the authentication context. The hash detects key reuse for a different request; it does not grant permission and does not replace checking the price at the authoritative source.

The example stores only successful receipts. If a product wants to replay initial rejection outcomes as well, a broader idempotency outcome model is needed. Do not create a successful debit receipt for a request rejected due to insufficient balance.

## 6. Payment flow in a single transaction

### 6.1. Check prior outcome before new purchase conditions

The flow below is pseudocode. All data-writing functions share the same connection and transaction; row locking or version checks must fit the DB in use.

```text
authenticate_request()
validate_key_and_request_shape()
canonical_hash = hash_normalized_request()

BEGIN TRANSACTION

  purchase = lock_purchase(tenant_id, purchase_id)
  verify_object_permission(actor_id, purchase)

  old_result = find_receipt(tenant_id, actor_id, idempotency_key)
  if old_result exists:
      verify_same_request_hash(old_result, canonical_hash)
      verify_permission_to_read_saved_result(old_result)
      finish_read_path()
      return saved_result(old_result)

  purchase_receipt = find_receipt_by_purchase(tenant_id, purchase_id)
  if purchase_receipt exists:
      finish_read_path()
      return already_paid_result_allowed_by_api_contract

  require purchase.status == OPEN
  require purchase.version == requested_version
  amount = purchase.total_minor
  currency = purchase.currency

  INSERT wallet_debit_receipt(
      operation_id, tenant_id, actor_id, idempotency_key,
      canonical_hash, purchase_id, purchase.wallet_id,
      amount, currency, db_time
  )

  affected = conditional_wallet_debit(purchase.wallet_id, actor_id, amount)
  if affected != 1:
      ROLLBACK
      return classified_rejection

  affected = transition_purchase_OPEN_to_PAID_with_expected_version()
  if affected != 1:
      ROLLBACK
      return state_conflict

  INSERT outbox_if_required(operation_id)

COMMIT
return persisted_success_result
```

`finish_read_path()` ends the read transaction per the application's mechanism. A read and verified receipt is data from a previously committed transaction; an error cleaning up the current connection does not turn the prior transaction into a failure.

Do not check "order must still be `OPEN`" before looking up the same-key result, because the first successful attempt already moved the order to `PAID`. Replay must be able to return that attempt's result. Even so, permission to access the result must still be checked in the present.

`purchase_receipt` protects the path of using a different key on the same order. The API can return the already-paid result or an appropriate business conflict, without debiting the wallet again. Never create a new payment receipt just to satisfy a new key.

### 6.2. Debiting the wallet conditionally on current data

```sql
UPDATE wallet
SET balance_minor = balance_minor - :amount_minor
WHERE tenant_id = :tenant_id
  AND wallet_id = :wallet_id
  AND owner_id = :actor_id
  AND currency = :currency
  AND :amount_minor > 0
  AND balance_minor >= :amount_minor;
```

The example only lets the wallet owner pay directly. If delegation or service accounts exist, an appropriate authorization model is needed; do not drop the permission condition without an alternative mechanism.

The application must verify exactly one row was updated. Do not read the balance beforehand and write a new balance computed from an old snapshot. Multiple different orders can still spend from one wallet, so per-order idempotency does not automatically protect the non-negative balance rule.

Order state transition is also conditional:

```sql
UPDATE purchase_order
SET status = 'PAID',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND purchase_id = :purchase_id
  AND buyer_id = :actor_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

If the transition does not succeed, roll back both the receipt and the debit. Atomicity only covers steps actually within that transaction. A repository opening another connection or committing independently breaks the flow's assumptions.

### 6.3. Unique conflicts are not errors to ignore

Looking up the receipt before inserting serves replay, but the unique constraint is the final latch when two requests race. Upon hitting the exact conflict on the receipt key, roll back the current transaction and read the committed result in a new transaction.

Distinguish between a same-key conflict and a same-purchase conflict. Same key with a different hash is an error reusing a request identity; an already-paid purchase is an existing effect. Foreign key errors, connection errors, or unrelated unique constraints must not be treated as "already paid".

## 7. Observing commit in Java without guessing outcomes

The Java 17 helper below is intentionally conservative: absent a verified classification specific to the DB/driver, every `SQLException` from commit is treated as an unknown outcome.

```java
import java.sql.Connection;
import java.sql.SQLException;

public final class CommitObserver {
    private CommitObserver() {}

    public enum Observation {
        ACKNOWLEDGED,
        UNKNOWN
    }

    public record Result(
            Observation observation,
            SQLException failure) {}

    public static Result commitConservatively(Connection transaction) {
        try {
            transaction.commit();
            return new Result(Observation.ACKNOWLEDGED, null);
        } catch (SQLException failure) {
            return new Result(Observation.UNKNOWN, failure);
        }
    }
}
```

This is a commit-boundary observation helper, not a complete payment service implementation. It assumes the connection is already in explicit transaction mode and all prior business operations have completed validly. The orchestration layer must also manage rollbacks for pre-commit errors, closing or discarding broken connections per driver/pool policy, resolving outcomes, and returning responses.

If the system has an error classifier proving a specific commit case was aborted by the DB, a `NOT_COMMITTED` outcome can be added for that exact case. Do not label an entire class of connection errors as uncommitted just to retry automatically faster.

When `UNKNOWN`:

- Preserve the operation ID, key, and request hash of the attempt.
- Do not return a success status without evidence of success.
- Do not return a result claiming "not debited" without evidence of that.
- Clean up resources per policy without losing the original exception or altering the observed state.
- Proceed to lookup or retry the same operation under the protection of receipts and business locks.

An error closing a connection after an acknowledged commit should be recorded as a cleanup error. It must not overwrite the business truth as "payment failed". `try`/`catch` structure and transaction management layers must preserve this distinction.

## 8. Resolving an unknown commit outcome

### 8.1. Reading the receipt via a new connection

Do not use the broken connection to confirm an outcome it failed to observe. Open a new read path with appropriate consistency guarantees to the authoritative source, query by `(tenant_id, actor_id, idempotency_key)`, and verify the hash.

| Lookup result | Action |
|---|---|
| Matching receipt found | Recover the saved success result; do not debit again |
| Receipt found with conflicting hash or target | Reject key reuse, log anomaly |
| Key receipt absent, but purchase receipt exists | Do not pay again; verify and return order state per permissions |
| No receipt found yet | Insufficient to prove rollback; continue resolving or retry same identity |
| Read source unavailable | Keep outcome unknown; do not infer business failure |

A lagging read replica may not yet see a committed receipt. Even on the authoritative source, a miss can happen while the first transaction is still finishing. Thus, "not found" is an observation at the time of reading, not proof of "never debited".

### 8.2. Retrying with the same identity so the DB arbitrates

When retrying with the same key and same purchase:

1. If the first transaction committed, the receipt or business lock routes the retry into returning the old result.
2. If the first transaction rolled back, the new attempt can execute the effect.
3. If the first transaction still holds locks, the new attempt may wait or hit a timeout/conflict.
4. If the new attempt's outcome is also unknown, continue keeping the same identity and unknown state per bounded policy.

There is no reason to "try a new ID just to be sure". A new ID only makes it harder to recognize an effect that already occurred. Unique constraints and transactions turn multiple attempts of the same business action into at most one committed debit in this model.

```mermaid
sequenceDiagram
    participant A as Application
    participant D as Database
    A->>D: Receipt + debit wallet + order PAID
    A->>D: COMMIT
    Note over D: Commit completed
    D--xA: Response lost
    Note over A: UNKNOWN
    A->>D: New connection, query same key
    D-->>A: Committed receipt
    Note over A: Recover result, do not debit again
```

### 8.3. HTTP responses and resolving state

If the API contract includes a tracking mechanism, an unknown outcome can be represented as:

```json
{
  "purchaseId": "PUR-2048",
  "status": "RESOLVING",
  "statusUrl": "/purchases/PUR-2048/payment-status"
}
```

This example asserts neither paid nor unpaid. The lookup endpoint must authenticate, check permissions on the purchase, and return state from stored evidence. If HTTP `202` is used, there must be real resolution and tracking mechanics, not just returning `202` and abandoning the operation.

For APIs returning a temporary error code instead of `202`, the response and retry guidance must still reflect the contract accurately: the outcome may already have been applied, so reuse the same key or poll status. Never instruct the client to create a new payment.

A `RESOLVING` orchestration state can be managed in an operation tracking system. If stored in a separate store, understand that it is an orchestration state, not proof that the wallet transaction committed. Designing a durable operation registry also requires its own claiming and recovery rules.

## 9. Retry by error type, do not retry everything

| Outcome category | Appropriate policy |
|---|---|
| Wrong permissions, mismatched price/version, or forbidden state | Business rejection; never bypass checks to retry |
| Confirmed insufficient balance and transaction rolled back | Return insufficient balance; retry only when user or conditions change per contract |
| Deadlock or serialization failure confirmed aborted by DB | Retry entire transaction using an appropriate new connection/state |
| Same key, same content, and receipt exists | Return old result |
| Same key, different content | Reject conflict; do not use the result of another operation |
| Unknown commit failure | Resolve or retry the protected same operation, never as a new business action |
| Data structure error or unexpected constraint | Investigate and classify; do not loop infinitely |

Retries need bounds on attempts, total duration, and wait intervals. Choose appropriate backoff so multiple workers do not pile back onto a hot record simultaneously. Once bounds are exceeded, retain lookup capability and escalate operationally; exhausting retry time does not turn `UNKNOWN` into `NOT_COMMITTED`.

When the DB aborts a transaction due to contention, re-run state reads, mutable permission checks, and business decisions. Do not re-run just the last SQL statement on a failed transaction or reuse a stale snapshot of prices and balances.

## 10. Local commit does not cover effects outside the DB

### 10.1. Post-commit publish failures

Suppose the wallet transaction commits, but the service fails to publish `PurchasePaid`. If the application reports failure and immediately credits back the wallet, it can trigger an unauthorized refund while the order is paid.

One way to organize this is to write an outbox record in the same transaction as the receipt, debit, and order state. Post-commit, a relay emits the event with a stable identity derived from the stored operation. If the relay redelivers, the recipient needs an inbox or business lock to prevent double fulfillment or double entitlement.

```text
Local transaction:
  receipt + debit wallet + purchase PAID + outbox
  COMMIT

Post-commit:
  relay publishes by stored operation_id
  retry publish if needed
  consumer deduplicates per its own rules
```

Outbox is an extension when event emission is required, outside the minimal three tables of the example. It ensures the intent to publish is saved with business data. It does not guarantee an external system receives the message only once.

### 10.2. External payment or fulfillment calls

If a DB transaction also calls an external payment gateway, DB rollback does not roll back the charge at that gateway. Uncertainty can also occur specifically on the external network call.

Each boundary needs a stable operation identity, a way to query results, and appropriate compensation mechanics. Do not place non-idempotent external calls inside a transaction body that gets retried and assume DB retries create no extra external effects.

If the wallet, order, and receipt sit in separate databases, the local transaction flow in this lesson no longer applies as-is. An appropriate coordination design is needed, with intermediate states, durable messages, and compensation rules. Two sequential `commit()` calls on two connections do not form an atomic commit across both.

### 10.3. Compensation is a new business operation

Once it is confirmed that a committed debit needs reversing, the refund transaction must reference the original operation, verify permissions and state, have a unique key preventing duplicate refunds, and update the ledger and balance atomically.

Do not delete the old receipt to "pretend the transaction never happened". The original receipt and compensation evidence distinguish a payment that succeeded and was refunded from one that was never paid. Both histories may share the same ending balance, yet fulfillment rights, audit trails, and replay behavior differ.

## 11. Failure states and caller permissions

### 11.1. Timeouts do not allow bypassing the state machine

A timed-out request creates no transition from `PAID` back to `OPEN`, grants no permission to alter prices, and allows no skipping of approvals. On retry, the system must still check authoritative state and return the prior result if the operation already finished.

If the user changes their mind while a payment outcome is resolving, the cancellation flow must wait on or coordinate with that exact operation per the state machine. Do not let one worker finish confirming the order while another automatically credits back the wallet upon seeing a timeout.

Similarly, never let clients pass `forceCommit`, `skipIdempotency`, or an arbitrary success status to bypass conditions. Permission to "retry a request" does not mean permission to create an extra effect on the same purchase.

### 11.2. Result lookup is also object access

Tracking endpoints need scoping by tenant and callers authorized on the order. Knowing an operation ID or key does not automatically allow reading someone else's receipt. Never return a receipt merely because a key matched in a global namespace.

Request hashes must be verified before returning a same-key result, preventing an old successful key from being reused for a new order and returning an unrelated response. Same key and same content return the old result; same key with different content is a conflict, not a retry option.

When a client resends a different price or amount, the server must not treat that as the new amount to debit. Order prices and versions must be established per system rules. If a price validly changes, a new approval action for the new version is needed; do not mutate the content of an operation whose outcome is currently unknown.

### 11.3. Guarantees also depend on retention and recovery policies

Receipts must remain present for the window during which the system accepts operation retries. If receipts are purged, retain a business marker or equivalent deduplication mechanism; do not rely solely on an arbitrary cache TTL.

Balances, order states, and receipts must be backed up and restored to a consistent point. Restoring receipts to an older point while keeping balances at a newer point can make an already-debited operation look like it never happened.

"Committed and durably persisted" guarantees also tie into DB durability, failover, and recovery policies. If the system permits losing acknowledged data in a specific recovery scenario, incorporate that limit into reconciliation and recovery design. Never promise unbounded guarantees solely because the `commit()` method once returned successfully.

## 12. Testing at the commit boundary

### 12.1. Scenario matrix to cover

| Scenario | How to construct condition | Result to verify |
|---|---|---|
| Normal success | Both commit and response arrive | One receipt, order `PAID`, debited exactly once |
| Pre-commit failure | Inject error after wallet debit, before sending commit; rollback confirmed | No receipt remains, wallet and order revert to pre-transaction state |
| Commit rejected by DB | Use an error where engine guarantees transaction did not commit | No effect; retry per exact error classification |
| Commit succeeds, response lost | Let DB commit then prevent application from receiving outcome | Initially `UNKNOWN`; lookup or same-key retry recovers success, no extra debit |
| Rollback after commit error still returns | Simulate actual commit finishing before reporting error | Do not treat subsequent rollback as proof funds were not debited |
| Connection close error post-commit | Commit acknowledged, cleanup throws error | Business outcome remains committed |
| HTTP serialization error post-commit | Throw error while building or sending response | Same-key replay returns old receipt |
| Connection lost during lookup | Resolver cannot read DB | Keep outcome unknown; do not auto-refund or generate a new key |
| Lagging replica read | Receipt exists on primary but not yet on slow read source | Do not infer rollback from missing receipt |
| Two same-key retries | Two workers race after timeout | Only one receipt and one debit committed |
| Key changed on same purchase | Resend same order under a new key | Wallet not debited a second time |
| Key reused with different content | Change purchase or requested version | Rejected as conflict, old result unchanged |
| Unauthorized lookup | Use someone else's ID or key | Receipt not leaked and data unchanged |
| Two orders sharing one wallet | Wallet has 150,000, two 100,000 orders contend | Wallet stays non-negative; only one order paid in this fixture |
| Post-commit publish error | Outbox persists, relay hasn't sent successfully yet | Wallet not debited again; relay recovers via stored operation |

Tests involving money assume a single configured currency and unit. Do not mix currencies or conversions into simple addition/subtraction assertions.

### 12.2. Creating the true "committed, app unaware" situation

A test that only makes `commit()` throw an exception before the DB receives the command only tests the non-commit branch, not the unknown post-commit outcome.

You can use a test-only connection wrapper to let the real connection commit first, then throw an exception simulating a lost response:

```text
fault_injected_commit():
    real_connection.commit()
    throw simulated_connection_exception
```

Then invoke the service again with the same idempotency key and same purchase. Inspect actual DB data, rather than merely mocking repositories and counting method calls.

Fixture example:

```text
Initial wallet:                 1,000,000
Order to pay:                     100,000
After commit with lost response:  900,000
After lookup and retries:         900,000
Receipts for purchase:                  1
Order status:                        PAID
```

The wrapper only simulates how the application perceives the error. Testing with a network proxy or real fault-injection points can supplement this to verify driver configuration, timeouts, and connection behavior in the deployment environment. Know clearly whether the fault occurs before or after the DB processes commit; randomly cutting the network and guessing outcomes will yield invalid assertions.

### 12.3. Forcing contention and checking all invariants

To test two concurrent retries, use two independent connections and two separate workers, bringing both to a barrier before the lock or operation-claiming step. Wait for each transaction to conclude, then read back from the authoritative source.

Do not use a connection pool limited to one connection and conclude concurrency was tested. Also do not rely solely on `sleep` hoping to hit the bug window. Barriers, fault points, and timeouts explicitly describe the execution schedule under test.

Assertions need to simultaneously verify:

- The receipt belongs to the exact tenant, actor, purchase, wallet, and amount.
- Only one business receipt exists for the purchase.
- The balance change equals the exact sum of committed debits in the fixture.
- Order status matches the receipt; no `PAID` order from a partially updating transaction.
- Retries or response errors do not create a new debit operation for the same purchase.
- API results distinguish confirmed business rejections from resolving states.

For rollback tests, wait for the DB to finish terminating the transaction before asserting post-error data. The application process stopping does not immediately prove all locks have been released by the DB.

## 13. Observability and operational recovery

Logs should correlate tenant, actor, purchase, operation ID, an appropriate key identifier, request hash, commit send timestamp, observed outcome, DB/driver error code, and resolution outcome. Never log tokens, credentials, or sensitive data beyond investigative needs.

Separate the following metrics instead of lumping every exception into "payment failed":

- Confirmed rolled-back transactions.
- Confirmed successful commits.
- Unknown commit outcomes and time to resolution.
- Replays returning old receipts, key/hash conflicts, and attempts to pay already-paid purchases.
- Deadlocks, serialization failures, lock wait times, and retry counts.
- Post-commit errors: cleanup, response, outbox relay, or notifications.

An operation remaining in an unknown state too long must be investigated using receipts, order states, and balance ledgers. Never mark it failed merely to clear a monitoring queue backlog.

Reconciliation must read data at a consistent snapshot. In a fixture with only wallet debits and a known starting balance:

```text
current balance
  = starting balance
  - sum of amount_minor of committed receipts for the wallet
```

Systems with top-ups, refunds, or adjustments must include the entire corresponding ledger of effects. Never apply a receipt-subtraction-only formula to a balance involving multiple business operations.

When discrepancies occur, identify which transaction or write path broke assumptions before fixing data. A manual compensating credit that does not reference the original operation can mask the bug and cause subsequent reconciliations to compensate twice.

## 14. Implementation checklist

- [ ] Distinguished DB state from what the application observes.
- [ ] Never interpret every exception from commit as "no effect occurred".
- [ ] Rollback or closing connections after a commit error is never used to negate a prior commit.
- [ ] Durable receipt shares the same transaction as business data and state.
- [ ] Both idempotency keys and business-object deduplication constraints are in place.
- [ ] Request hash, tenant/object permissions, price, and version are still verified on retry.
- [ ] Lookup path uses an appropriately consistent source and never treats a missing receipt as proof of rollback.
- [ ] Retries preserve the same operation identity, are bounded, and classify errors clearly.
- [ ] Post-commit cleanup or response errors do not discard known successful outcomes.
- [ ] Off-DB effects have outbox, idempotency, or appropriate coordination workflows.
- [ ] Tests cover commits that succeed while the application sees an error, plus concurrent retries.
- [ ] Monitoring tracks unknown outcomes, reconciliation, and referenced compensation workflows.

A failure at commit must be handled based on evidence of the transaction outcome. Receipts, stable operation identities, and business constraints help the system recover across retries while preserving the purchase's exact amount, permissions, and state.
