# Balance ownership: protecting balance ownership

## 1. Why is balance ownership a monetary rule?

In the **Monetary Rules** chapter, *balance ownership* answers the question: **whom does this balance belong to, and who is permitted to change that principal's available funds?** This is a business invariant, meaning a condition the system must uphold across all business flows, even when users tamper with requests, bypass the UI, replay APIs, or send multiple concurrent requests.

An API can require authentication, verify signatures, and check for positive amounts and still be critically flawed if it lets the caller debit someone else's money. An e-wallet can calculate down to the smallest currency unit accurately and still be insecure if the refund endpoint transfers funds to an account chosen arbitrarily by the caller.

For example, user An owns wallet `wallet-an` and Binh owns `wallet-binh`. An sends:

~~~http
POST /wallet-transfers
Authorization: Bearer <an-token>
Idempotency-Key: transfer-2026-001
Content-Type: application/json

{
  "sourceAccountId": "wallet-binh",
  "destinationAccountId": "wallet-an",
  "amountMinor": 300000,
  "currency": "VND"
}
~~~

`300000` here represents 300,000 VND because the example model uses whole-dong minor units for VND. Do not generalize this representation to every currency.

If the backend only checks that `wallet-binh` exists and has sufficient funds, the transfer can still succeed technically. The flaw lies in the permission to act on the balance object: An is not authorized to debit the source wallet.

This lesson falls within business logic security: designing invariants, object-level authorization, account states, transactions, idempotency, and testing workflow bypasses. The goal is to prevent the system from executing a well-formed monetary movement that has the wrong authority or an invalid business basis.

## 2. Distinguishing the owner, the actor, and the source of authority

### 2.1. Balance owner

The owner is the person or organization recorded by the business system as holding rights over the balance. In a simple model, each account has one clearly identified owning principal:

~~~text
BalanceAccount
  id
  tenantId
  ownerType       // USER or ORGANIZATION in this model
  ownerId
  currency
  status
  postedMinor
  reservedMinor
  version
~~~

In real-world systems, an account may represent escrow funds, funds awaiting settlement, or obligations owed to multiple parties. In those cases, an appropriate entitlement model or sub-ledger is needed; do not assume a single `ownerId` column is sufficient to express legal ownership. This lesson uses a single owning principal per internal account to focus on authorization enforcement mechanisms.

`tenantId` defines the data isolation boundary. `ownerId` identifies the owning principal within that boundary. Two accounts in the same tenant do not necessarily share the same owner; two records with the same `ownerId` value in two different tenants do not necessarily represent the same principal. Identifiers and constraints must reflect the actual data model.

### 2.2. The actor is not necessarily the owner

The actor is the identity requesting the action. An actor can be:

- A user spending money from their personal wallet.
- An employee granted spending authority by an organization within limits.
- A settlement service transferring funds according to a recorded transaction.
- A fee collection, refund, or reconciliation process with specialized permissions.

An actor differing from the owner is not automatically a bug. A bug arises when the system fails to prove **the basis permitting the actor to perform that exact action, on that exact account, under those exact conditions**.

Do not use a single rule `account.ownerId == authenticatedUserId` for every case. That rule fits simple personal wallets, but it cannot express organizational accounts, delegated authority, contract-based fee collection, or refunds tied to an original transaction.

### 2.3. Permissions must be action-specific

| Action | Authorization basis to verify | What cannot be inferred automatically |
|---|---|---|
| View balance | Read permission on the account in the current tenant | Read access does not imply spending permission |
| Transfer from an account | Debit permission, limits, status, and approval conditions | Knowing an account ID does not create permission |
| Hold funds for an order | Hold permission and relationship between the account and purchase transaction | Being allowed to create an order does not mean holding funds on any wallet |
| Capture from a held amount | Capture permission tied to the exact hold and original business operation | A valid hold does not allow capturing more than the held amount |
| Refund | Permission to process the original transaction, refund limit, and recipient selection rules | Sending `refundAccountId` does not mean freely choosing the recipient |
| Adjust balance | Specialized adjustment permission, reason, and required approval | A customer support role is not implicitly allowed to alter funds |

An organization administrator may be allowed to add members without being allowed to withdraw funds. If the product lets administrators grant themselves spending permissions, that must be an explicit policy decision with corresponding controls, not an implicit side effect of the `ADMIN` role.

## 3. Invariants to protect

For a prepaid account model that prohibits overdrafts, the following invariants can be defined.

**Authority invariant:** every entry that reduces a principal's monetary entitlement must be tied to a valid actor and business basis. The basis can be an authorized transfer order, an approved charge, or an approved adjustment.

**Scope invariant:** the source account, destination account, delegated authority, and related transactions must be resolved within the right tenant and asset domain. If the product supports cross-tenant transfers, a dedicated flow with its own policy and reconciliation is required; do not drop tenant checks on standard endpoints.

**Currency invariant:** amounts must be positive, have an unambiguous unit representation, and share the same currency in an internal transfer without foreign exchange. When fees or currency conversion exist, fees, exchange rates, and intermediary accounts must be modeled explicitly.

**Balance invariant:** held funds or funds not yet recorded as available must not be spent. In this lesson's model:

~~~text
availableMinor = postedMinor - reservedMinor
postedMinor >= 0
reservedMinor >= 0
reservedMinor <= postedMinor
~~~

This is the convention for the prepaid model under consideration. Other accounting accounts, overdraft-enabled accounts, or credit products require different invariants; do not mechanically apply the non-negative balance condition.

**Validity invariant:** permissions and states must be valid at the transaction decision point under the defined concurrency rules. A permission check before starting the transaction is insufficient if permissions can be revoked during processing.

**Multiplicity invariant:** an accepted business command must produce a monetary movement only once. Retries must reference the same original command; changing the payload while reusing a key must not silently be treated as the same command.

**Traceability invariant:** every balance movement must be traceable to the transaction, actor, owner at the relevant point in time, and authorization basis. Do not change an account's owner to legitimize a transaction that originally lacked proper authority.

## 4. Trust boundary: the client proposes the action, the server decides authority

The client can send a source account, destination account, and amount as a proposal. All of those values are untrusted data until the server verifies them.

| Data | Acceptable source | How it is used |
|---|---|---|
| Actor identity | Authentication context verified by the backend | Look up permissions and record audit logs |
| Operating tenant | Tenant context after verifying membership or service permissions | Scope queries and verify object relationships |
| `sourceAccountId` | Request | Look up the account and verify debit permission |
| `destinationAccountId` | Request or stored business data | Verify ability to receive funds, scope, and currency |
| `ownerId`, `isAdmin`, `canDebit` in body | Has no evidentiary value for permissions | Reject or exclude from the command DTO |
| New balance in body | Not a trusted calculation result | Never use to overwrite the balance |
| Refund amount and recipient | Original transaction together with refund policy | Verify permissions, remaining refundable amount, and money path |

Dangerous design example:

~~~java
// Buggy example: client-supplied data is deciding the owner and balance.
account.setOwnerId(request.ownerId());
account.setPostedMinor(request.newBalanceMinor());
repository.save(account);
~~~

An account profile update endpoint must also never use mass-assignment of full JSON directly into an entity containing sensitive fields such as `ownerId`, `tenantId`, `postedMinor`, or `reservedMinor`. The DTO should contain only editable fields, such as display name.

For a default personal wallet, the server can resolve the source account from the authenticated identity instead of accepting `sourceAccountId`. This reduces attack surface, but does not replace authorization checks: a single person may still have multiple accounts, multiple currencies, or multiple organizational roles.

Hard-to-guess UUIDs do not replace authorization checks either. IDs can appear in transaction history, logs, shared links, or responses from another endpoint.

## 5. Permission models for personal and organizational accounts

### 5.1. Personal wallets

A minimal debit policy takes the form:

~~~text
actor is authenticated
AND account belongs to a tenant the actor is permitted to operate in
AND account belongs to the actor
AND action is allowed by product policy
AND account allows debits in its current state
AND transaction satisfies approval and limit conditions
~~~

Matching `ownerId` alone is not enough. The account may be debit-frozen, the transaction may exceed limits, or step-up confirmation may be required. Even the owner must not bypass these conditions.

### 5.2. Organizational accounts

For organizational accounts, authority often comes from a delegation relationship:

~~~text
SpendingGrant
  tenantId
  accountId
  actorId
  action
  status
  validFrom
  validUntil
  perTransactionLimitMinor
  version
~~~

This is only an illustrative model. If cumulative daily or project-based limits exist, the system also needs limit consumption tracking and an atomic update mechanism. Checking `amount <= dailyLimit` alone does not enforce a daily limit when multiple transactions run concurrently.

Validity windows must be checked against the server's time source. Do not accept `approvedAt`, `grantValid`, or `remainingLimit` sent by the client as proof.

If the workflow requires the creator and approver to be distinct, both identities and the approval decision must be bound to the exact command contents. Changing the source account, amount, or recipient after approval must invalidate the prior approval or create a new command version that requires re-approval.

### 5.3. The destination account also has policy rules

The sender does not need to own the destination account in a peer-to-peer transfer service. However, the backend must still verify whether that account is permitted to receive funds under the current flow: matching currency, scope, account type, and receiving state.

A debit-frozen state might still allow receiving funds, whereas a closed state might not. Permissions should be modeled by action, such as `canDebit` and `canReceive`, or an equivalent policy, rather than treating every non-`ACTIVE` state identically.

When looking up a recipient, return only the information necessary for the sender to confirm. Permission to transfer money to an account does not grant permission to view its balance or the account holder's full personal details.

## 6. Enforcing permissions and updating funds within the same consistency boundary

### 6.1. The problem with check-then-write

Consider the following flow:

~~~text
T1: reads employee's permission → allowed to spend
T2: administrator revokes permission → commits
T1: starts transaction to update balance → still spends funds
~~~

The system must clearly define which transaction is considered to happen first. If the requirement is "every debit transaction must consistently order either before or after a permission revocation," both the debit and the revocation must participate in a shared synchronization mechanism, such as locking the permission record inside the same transaction.

If the debit command acquires the lock first, the revocation may wait and the command is processed as occurring before revocation. If the revocation takes effect before the command checks permissions within that boundary, the command must be rejected. One cannot promise that clicking revoke will retroactively undo every transaction already accepted prior to it.

If permissions live in another service, a local database transaction alone cannot solve this. A versioned permission design, durable approval proof, or coordination protocol matching the documented revocation latency is needed. Storing a remote check result in a boolean variable does not provide atomicity.

### 6.2. Processing sequence for an internal transfer

When both accounts reside in the same transactional database, a reference sequence is:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Permission Policy
    participant D as Database
    C->>A: Transfer command + idempotency key
    A->>A: Authenticate actor, establish tenant
    A->>D: Begin transaction; claim lock handling
    A->>D: Lock accounts and required permission data
    A->>P: Check permissions, status, approval, limits
    P-->>A: Allow or deny
    A->>D: Write source, destination, ledger movements and command result
    A->>D: Commit all changes
    A-->>C: Committed command result
~~~

Idempotency keys, accounts, and permission records must follow a consistent lock acquisition order across write flows. When locking multiple accounts, they can be ordered by identifier key. Exact behavior depends on the database; you must verify that the statements and access paths actually acquire locks in the intended order.

Not only the transfer flow must follow this mechanism. Permission revocation, account state changes, holds, and limit updates must also use compatible consistency boundaries if they can alter command acceptance conditions.

### 6.3. Java illustration of the business boundary

The following code is a design sketch, not a copy-pasteable class ready to run directly. The transaction, repository, policy, and idempotency components must be implemented under the same consistency contract; method names do not create safety on their own.

~~~java
record TransferCommand(
        String sourceAccountId,
        String destinationAccountId,
        long amountMinor,
        String currency,
        String idempotencyKey) {}

TransferResult transfer(AuthContext auth, TransferCommand command) {
    if (command.amountMinor() <= 0) {
        throw new InvalidAmount();
    }
    if (command.sourceAccountId()
            .equals(command.destinationAccountId())) {
        throw new InvalidTransfer();
    }

    // auth is constructed by the backend from verified identity and tenant.
    // The fingerprint is built from a canonical representation covering every field
    // that affects the command; do not hash raw JSON whose field order may vary.
    var scope = new CommandScope(
            auth.tenantId(), auth.actorId(), "INTERNAL_TRANSFER");
    var fingerprint = fingerprints.ofCanonicalTransfer(command);

    return transactions.execute(() -> {
        // Claim execution rights using a unique constraint in the DB.
        // Same scope/key with a different fingerprint must be rejected.
        var claim = idempotency.claimOrLoad(
                scope, command.idempotencyKey(), fingerprint);

        if (claim.completed()) {
            // Do not repeat the monetary movement. Reading the result
            // must still obey current access policies.
            resultAccess.requireCanRead(auth, claim.resultReference());
            return claim.savedResult();
        }

        var accounts = accountRepository.lockBothInStableOrder(
                auth.tenantId(),
                command.sourceAccountId(),
                command.destinationAccountId());

        var source = accounts.require(command.sourceAccountId());
        var destination = accounts.require(command.destinationAccountId());

        // Participates in the same locking protocol as permission revocation,
        // permission edits, limit updates, and approvals.
        var authority = authorityRepository.lockForDebit(auth, source);
        var approval = approvals.lockIfRequired(auth, command);

        debitPolicy.requireAllowed(auth, source, authority, approval, command);
        creditPolicy.requireAllowed(auth, destination, command);
        moneyPolicy.requireSameCurrency(source, destination, command.currency());

        long available = Math.subtractExact(
                source.postedMinor(), source.reservedMinor());
        if (available < command.amountMinor()) {
            throw new InsufficientFunds();
        }

        long sourceAfter = Math.subtractExact(
                source.postedMinor(), command.amountMinor());
        long destinationAfter = Math.addExact(
                destination.postedMinor(), command.amountMinor());

        // Also check cumulative limits inside this transaction.
        limits.consumeIfAllowed(auth, source, command);
        approvals.consumeIfRequired(approval, command);

        var transferId = transferIds.next();
        accountRepository.updatePosted(source, sourceAfter);
        accountRepository.updatePosted(destination, destinationAfter);
        ledger.appendTransfer(transferId, auth, source, destination, command);

        var result = TransferResult.accepted(transferId);
        idempotency.complete(claim, result);
        outbox.recordTransferCommitted(transferId);
        return result;
    });
}
~~~

Key takeaways from the example:

- No client-supplied `ownerId`, `newBalance`, or `approved` is used to decide authority.
- Spending authority can be based on ownership or delegation, but is always bound to a specific source account.
- Status, available funds, limits, and approvals are checked inside the same consistency boundary as the update.
- `Math.addExact` and `Math.subtractExact` help detect integer overflow in the illustrative calculation. Errors must trigger rollback; business bounds and appropriate database column types are still required.
- Ledger entries, balances, consumed limits, consumed approvals, idempotency results, and outbox records all commit together or roll back together in this model.

If decimal numbers are used, precision and rounding rules must be specified per business operation. Do not use `double` to represent money that requires exact arithmetic. Using integers is also only correct when all parties agree on the unit and conversion rules.

In Java, actual transaction boundaries depend on framework configuration and how methods are invoked. A transaction annotation or a method named `execute` does not replace verifying that all operations above truly run in the same transaction and roll back properly on failure.

### 6.4. Conditional SQL as an additional layer of protection

The following example illustrates updating a prepaid account after validating positive amount, value bounds, permissions, currency, and business rules inside the transaction:

~~~sql
UPDATE balance_account
SET posted_minor = posted_minor - :amount_minor,
    version = version + 1
WHERE id = :source_account_id
  AND tenant_id = :tenant_id
  AND currency = :currency
  AND debit_enabled = TRUE
  AND posted_minor - reserved_minor >= :amount_minor;
~~~

You must verify that the number of updated rows is exactly one. If it is zero, do not proceed to credit the recipient. Do not return overly detailed errors that allow an unauthorized caller to infer the balance or status of someone else's account.

This statement does not contain the entirety of ownership or delegation logic. On its own, it is not sufficient to make a transfer endpoint secure. The destination account, limits, ledger, and related records must still be processed atomically; other write paths must also protect the same invariants.

You can use pessimistic locking, conditional updates, version checks, or an appropriate isolation level. Choose the approach based on the invariants and database guarantees; on conflict, perform bounded retries while preserving the business command identity.

## 7. Ledger proves under which authority funds moved

With only a `balance` column, it is hard to explain why a balance changed. A ledger records justified movements, enabling reconciliation and discrepancy detection.

In a fee-free internal transfer example, using the **user balance delta** convention:

| Transaction | Account | Delta | Basis |
|---|---|---:|---|
| `tx-001` | Source wallet | `-300000 VND` | Authorized transfer command |
| `tx-001` | Destination wallet | `+300000 VND` | Recipient of the same command |

The sum of deltas is zero within the scope of this internal transfer. This illustrates balance movements, not a complete definition of double-entry accounting. In double-entry accounting, whether debit and credit increase or decrease an account depends on the account type; do not equate every debit with a negative sign.

Each transaction should trace at least:

~~~text
transactionId
businessOperationType
businessReference
actorId
actorType
tenantId
sourceAccountId
destinationAccountId
amountMinor
currency
authorizationReference
approvalReference (if needed)
idempotencyRecordId
committedAt
~~~

Owner information can be stored via a snapshot or a versioned historical reference. Simply joining to the current `ownerId` loses context if ownership legitimately changes later. Do not place access tokens, signing secrets, or unnecessary sensitive payment details in audit records.

When a wrong transaction is discovered, use an adjustment or reversal entry with its own permissions and a link to the original transaction. Do not delete history or directly edit balances to make the ledger appear balanced. The correction flow itself must also protect permissions, limits, approvals, and duplicate execution prevention.

## 8. Common bypasses that break balance ownership

### 8.1. Holding, capturing, and releasing holds

Holding funds reduces available balance even before reducing `postedMinor`. Therefore, creating a hold on someone else's account is also a form of unauthorized balance manipulation.

In a simple model:

~~~text
Hold x:
  reserved' = reserved + x
  posted'   = posted

Full capture of hold x:
  reserved' = reserved - x
  posted'   = posted - x

Release hold x:
  reserved' = reserved - x
  posted'   = posted
~~~

These steps must be tied to the same valid hold and updated atomically. A hold must be bound to the account, tenant, currency, remaining amount, state, and originating business operation. Do not allow the client to change `accountId` during capture or release.

Minimal state machine example, before considering partial captures:

~~~mermaid
stateDiagram-v2
    [*] --> HELD: Authorized hold
    HELD --> CAPTURED: Capture exact held amount
    HELD --> RELEASED: Release per policy
    HELD --> EXPIRED: Expire and release
    CAPTURED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
~~~

Do not capture after release or release twice. If partial capture is supported, track the remaining capturable or releasable amount and enforce the total across all requests, including concurrent ones. The hold state machine works together with ownership permissions; it does not replace authorization checks.

### 8.2. Refunding to the wrong principal

An endpoint accepting both `paymentId` and an arbitrary `refundAccountId` can turn refund request permission into permission to transfer money to oneself.

The rule should be: the recipient is determined from the original transaction and controlled refund policy. If policy allows changing the destination, that must be a separate workflow with proper verification and approval.

You must simultaneously verify:

- The actor has permission to request or approve a refund for the original transaction.
- The original transaction belongs to the right tenant and is in a refundable state.
- The sum of refunded, pending-refund, and newly requested amounts does not exceed the remaining refundable amount under the product's state model.
- The recipient matches the money path allowed by policy.
- Re-sending the request does not create an additional refund.

The current buyer of an order, the creator of a support ticket, or the new owner of an account after a transfer does not automatically become eligible to receive funds from an earlier payment. Transaction entitlements must be derived from historical business records, not solely from current relationships.

### 8.3. Top-ups via webhook

A signature-verified webhook must still be mapped to a top-up transaction recorded by the server. The backend must check the provider, associated merchant account or tenant, transaction ID, amount, currency, and appropriate state.

Do not credit an arbitrary `walletId` simply because that field appears in callback metadata. Metadata may originate from user-supplied data sent during payment creation. The signature proves message origin under the provider's scheme; it does not prove that every business relationship inside the message is valid.

Deduplication is needed by both an appropriate event identifier and the business payment transaction. One payment may generate multiple notifications. Recording callbacks and crediting funds must prevent the same payment from being credited multiple times.

### 8.4. Changing ownership or editing balances via admin endpoints

Do not treat `ownerId` as an ordinary profile field. If the product supports transferring account ownership, you must clearly define conditions for balances, holds, pending transactions, old permissions, new permissions, and liability history.

In many products, transferring funds to a new account and closing the old account preserves clearer history than changing the owner on the same ID. This is a design choice, not a mandatory rule for all systems.

Service accounts used for corrections or settlement should also not have permission to debit any account for any purpose. Restricting by business operation type and mandatory references prevents a leaked credential from becoming the ability to transfer money arbitrarily.

## 9. Idempotency must be bound to the right caller and command

Suppose the same transfer command is sent three times due to timeouts. The desired outcome is a single monetary movement and subsequent responses returning the result or continuing status lookup for that same command, according to the defined processing state.

One possible key scoping model is:

~~~text
unique(tenantId, actorId, operationType, idempotencyKey)
~~~

This is an illustrative choice. Another system may use a broader scope, but it must actively prevent collisions across users and leakage of another user's command results.

The record must store a fingerprint of the fields affecting the command, such as source account, destination account, amount, currency, and approval reference. For flows with fees or exchange rates, also bind the active quote or pricing version. Data must be canonicalized before generating the fingerprint.

| Scenario | Desired behavior |
|---|---|
| Same scope, same key, same payload, command committed | Return result subject to read permission; do not transfer again |
| Same scope, same key, different payload | Report command conflict; do not silently return the old result |
| Same key used by someone else | Must not read or hijack results outside permission scope |
| Two concurrent requests using the same key | One processes the command; the other waits or receives a controlled status |
| Client times out after commit | Retry retrieves the committed transaction instead of debiting again |
| Transaction fails before commit | No partial monetary movement remains; key state allows handling per retry policy |

Idempotency is not proof of ownership. The initial command must always undergo full authorization checks. Returning an old command's result does not execute a new debit, yet permission to read the result still needs protection.

Using a new key for the same business intent can bypass the request-level idempotency layer. For operations that must occur only once, such as capturing a full hold or processing a deposit, unique constraints and a state machine on the business reference are also required. Key retention duration must also match the retry and reconciliation windows.

## 10. When money moves through external systems

A database transaction does not span a bank API or payment gateway merely because an HTTP call is placed inside the transactional function.

A withdrawal flow typically requires:

1. Verifying permissions and holding or recording pending funds per the product model.
2. Saving the withdrawal command and the event to be sent within the same local transaction.
3. Dispatching the command externally via a retry-capable worker with a stable command identifier.
4. Confirming or handling failure based on substantiated provider status and reconciliation.

A timeout does not prove the provider did not pay out. Releasing a hold immediately upon timeout can allow the user to spend the funds again while the external withdrawal actually succeeded. Unknown outcomes must be treated as a dedicated business state.

An outbox helps durably persist the intent to publish an event within the transaction. It does not by itself guarantee once-only processing by the external system. The sender, receiver, and reconciliation process still need proper deduplication.

Across all pending states, ownership must remain intact: do not change the recipient or source account of an already-approved command just because the caller alters a retry request.

## 11. Testing with logic abuse scenarios

Do not test only HTTP responses. You must inspect balances, holds, ledger entries, consumed limits, approval states, and command records after execution. For rejected requests, a rejection audit entry may be created, but there must be no monetary movement or unauthorized limit consumption.

Suppose independent tests start with:

~~~text
Tenant A:
  An owns wallet-an:     posted = 1,000,000, reserved = 200,000 VND
  Binh owns wallet-binh: posted =   500,000, reserved =       0 VND
  Both accounts allow sending and receiving funds.
Tenant B:
  Contains an account outside An's operating scope.
~~~

| Test scenario | Required outcome to verify |
|---|---|
| An transfers 300,000 from own wallet to Binh | `wallet-an`: posted 700,000, reserved 200,000, available 500,000; `wallet-binh`: posted 800,000; one corresponding transaction exists |
| An changes source account to Binh's wallet | Rejected; both balances and monetary ledger unchanged |
| An sends Binh's `ownerId` or `canDebit=true` | Cannot grant authority; those fields are not used for authorization |
| An supplies an account ID from tenant B | Rejected and does not leak out-of-scope account data |
| Actor has read-only permission on org wallet | Can view per policy, but cannot hold or debit funds |
| Employee with 100,000 per-tx limit sends 100,001 | Rejected; consumed limit does not increase |
| An transfers 900,000 from own wallet | Rejected because only 800,000 is available |
| Two different-key commands both transfer 600,000 from An's wallet | At most one succeeds; available funds never become negative |
| Two requests with same key and same payload | Only one debit and one credit |
| Same key but changed recipient or amount | Conflict reported; no new movement created |
| Spending permission revoked concurrently | Outcome obeys defined validity ordering; does not rely on stale permission read outside consistency boundary |
| Zero, negative, wrong currency, or data-type overflow amount | Rejected; no partial updates |
| Error during credit after debit statement executed | Entire transaction rolls back, including ledger and limits |
| Client times out after transaction committed, then retries | Retrieves original command; does not transfer again |
| Capture using someone else's hold or a released hold | Rejected; does not alter funds |
| Refund changing recipient to caller's wallet | Rejected unless an authorized workflow permits it |
| Two concurrent refunds exceeding remaining refundable total | Only valid portion accepted; never over-refunds original transaction |
| Top-up callback replayed or wallet metadata altered | Does not credit twice or credit an arbitrary wallet outside saved transaction |
| Updating account profile with `postedMinor` or `ownerId` | Does not change balance or owner |
| Source account equals destination account | Rejected per illustrative transfer command policy |

Concurrency tests should synchronize when requests meet using barriers or latches in an appropriate test environment. Running two requests sequentially or adding arbitrary delays is insufficient to prove race condition protection.

Beyond specific examples, you can check the following properties after any generated sequence of commands within the model's scope:

~~~text
No successful debit entry lacks an authorization basis.
No prepaid account has reserved > posted or available < 0.
The total delta of a fee-free, same-currency internal transfer equals 0.
A completed business command creates no additional movement when retried.
Every balance movement traces back to a transaction and business basis.
~~~

Properties must be evaluated within their proper scope. Do not sum different currencies directly, and do not apply a two-wallet conservation rule to an operation with fees without including the fee account in the check.

## 12. An end-to-end money flow review method

When reading an endpoint or consumer that can alter funds, trace the chain:

~~~text
Authenticated identity
    → tenant and account relationship
    → ownership or delegation basis
    → action-specific permission
    → status, approval, and limits
    → available funds check
    → atomic update and deduplication
    → ledger, command result, and reconciliation
~~~

At each arrow, identify which data is proven by the server and which is merely a client proposal. Then determine what can change between read time and commit time, and which write flow is guarding that change.

A design that properly protects balance ownership lets you explain every monetary movement in one concrete sentence: **which actor, authorized by whom or which policy, performed what action, on whose funds, in which transaction, and how many times**. If you can only answer "the request was authenticated" or "the account exists," the ownership invariant is still missing.
