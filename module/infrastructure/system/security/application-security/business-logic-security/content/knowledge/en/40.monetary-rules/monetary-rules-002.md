# Debit authorization

## 1. Objectives and scope

Debit authorization is the decision permitting a principal to perform a single debit against a specific funding source, with defined contents and conditions. In business logic security, the question to answer is: **who is allowed to reduce which balance, to pay for what, for how much, to whom, at what time, and at most how many times?**

This lesson belongs to the **Monetary Rules** chapter, focusing on protecting debit rules against source-account swapping, price tampering, approval bypass, reuse of granted authorizations, and concurrent requests. The scope is server-side logic for internal wallets or payment accounts; this is not a specification of a particular card network's authorization protocol.

After this lesson, you will be able to:

- Write business invariants for a debit command.
- Distinguish authentication, object authorization, transaction approval, and balance guarantees.
- Design transaction states and single-use debit authorizations.
- Combine transactions, concurrency control, and idempotency to preserve monetary invariants.
- Specify logic abuse test cases using observable data outcomes.

## 2. Successful login is not enough to debit funds

Suppose Lan has wallet `W-LAN`, with a balance of 1,000,000 VND. An order requires paying 175,000 VND plus a 5,000 VND fee. The total amount to debit is 180,000 VND.

An authenticated user can call the payment endpoint, yet still must not be allowed to use any wallet, any order, or any price. Even Lan must not be allowed to reuse a 180,000 VND approval to pay for a different order worth 800,000 VND.

| Control layer | Question to answer | Example condition |
| --- | --- | --- |
| Authentication | Who is the server talking to? | Lan's session is valid |
| Object authorization | Does the principal have rights on this object? | Lan is allowed to debit `W-LAN` within the right tenant |
| Transaction approval | What contents did the principal agree to? | Order, recipient, and total amount were confirmed |
| Monetary rules | Is the command monetarily valid? | Correct currency, positive amount, within available balance and limits |
| Execution control | Is the command executed exactly once? | Authorization unused; no posting exists for this transaction yet |

An access token with scope `payments:write` only solves part of access control. It does not prove the principal owns the specified wallet, does not prove the price was calculated by the server, and does not stop two requests from spending the same balance.

OWASP recommends enforcing transaction authorization on the server and performing a final check right before executing the transaction. These recommendations help place control barriers; the wallet design in this lesson is a concrete example of applying them. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 3. Distinguishing debit authorization, hold, and posting

In this lesson, a **debit authorization** is business evidence permitting execution of an identified command. A **hold** is reserving a portion of funds, reducing the available balance. A **posting** is recording an executed monetary movement into the ledger.

For a prepaid wallet without overdrafts, let:

```text
B = posted balance of the wallet
H = total funds currently under active holds
A = available balance = B - H
D = item amount + fee to be debited

B >= 0
0 <= H <= B
D > 0
```

A debit authorization can exist without a hold yet. Therefore, an approval succeeding at 10:00 does not guarantee sufficient funds remain at 10:05.

| Operation | Change to B | Change to H | Key condition |
| --- | --- | --- | --- |
| Direct debit D | `B := B - D` | Unchanged | `B - H >= D` |
| Create hold D | Unchanged | `H := H + D` | `B - H >= D` |
| Full capture of hold D | `B := B - D` | `H := H - D` | Hold matches transaction, active, uncaptured |
| Full release of hold D | Unchanged | `H := H - D` | Hold active, not captured or released |

If 180,000 VND was already held for the transaction being captured, do not re-apply the condition `A >= 180,000` as though it were a new spend. Those funds are already included in H. Instead, verify the corresponding hold itself and then reduce B and H in the same transaction.

This lesson implements the **direct debit** flow. A hold/capture flow requires an additional hold identifier, remaining amount, and dedicated invariants if partial captures are permitted. For credit or multi-currency accounts, available balance must be redefined per product; do not mechanically apply the prepaid wallet formula.

## 4. Writing invariants before writing endpoints

```text
allowDebit(actor, intent, account, grant, now) =
    actor is allowed to debit account in the current tenant
    AND intent belongs to actor's valid business scope
    AND account currently allows debits
    AND grant was issued to actor or a valid delegation mechanism
    AND grant matches the full contents of the current intent
    AND grant has status AUTHORIZED and is not expired
    AND intent is in a payable state
    AND intent's currency matches account's currency
    AND D is valid and determined by the server
    AND current available balance is sufficient for D
    AND current limits allow D
    AND no posting exists yet for the same payment business operation
```

All conditions must be checked where the debit is actually executed. Early checks at the API layer help UX and reduce load, but do not replace checking against the state used to commit.

| ID | Invariant | Intended protection |
| --- | --- | --- |
| I1 | Never debit a wallet outside the principal's authority | Verify tenant, relationship, and permissions on the actual account |
| I2 | D is positive, properly scaled, and does not overflow | Standardized money type, value bounds, checked arithmetic |
| I3 | Executed contents match approved contents | Immutable intent or version; grant bound to corresponding contents |
| I4 | A grant is single-use | Conditional state transition inside the transaction |
| I5 | Prepaid wallet available balance never goes negative | Locking or conditional balance update |
| I6 | One payment intent has at most one debit posting | Business-level unique constraint |
| I7 | No funds debited without accounting evidence | Commit balance, ledger, and state together |
| I8 | Do not exceed limits due to concurrent requests | Conditional limit counter update inside the transaction |
| I9 | Retries create no additional monetary movements | Durable idempotency combined with I4 and I6 |

Do not replace the entire table with `if (balance >= amount)`. Having sufficient money does not make an unauthorized transaction valid.

## 5. Identifying which data is trustworthy

The client sends an **intent**. The server decides authoritative data and constructs the debit command itself.

| Data | Authoritative source | Pitfall to avoid |
| --- | --- | --- |
| Actor, workload identity | Verified authentication context | Trusting `userId` in request body |
| Operating tenant | Session context plus membership/permission check | Trusting `X-Tenant-Id` header alone |
| Wallet debit permission | Server-side ownership or delegation relationship | Checking only role `USER` |
| Price, discount, tax, fee | Server-managed order or quote | Using browser-supplied `totalAmount` as final price |
| Recipient | Verified recipient, merchant, or intent record | Allowing recipient changes after approval |
| Approval status | Server-side grant and workflow | Trusting `approved: true`, `skipApproval: true` |
| Balance and holds | Authoritative transactional data | Using cache or lagging read replica to authorize debits |
| Time and limits | System clock, policy, and counters | Using arbitrary client-supplied date or timezone |

Example payment execution request:

```http
POST /payment-intents/pi-017/execute
Authorization: Bearer <access-token>
Idempotency-Key: <random-key-for-this-execution>
Content-Type: application/json

{
  "authorizationId": "da-081"
}
```

The server loads `pi-017` and takes the source wallet, recipient, principal amount, fee, and currency from the intent. The client knowing `pi-017` or `da-081` grants no permission to use them. Hard-to-guess IDs reduce enumeration risk, but do not replace object-level authorization checks.

For flows where the user enters a transfer amount, the client can propose the amount when creating the intent. The server must validate and store that amount, then approve the stored intent itself. The execute flow must not replace its contents with new client-supplied parameters.

## 6. Binding approval to transaction contents

A single-use grant can store the following fields. This is an illustrative logical model, not a complete schema for every product.

```text
debit_authorization
  id
  tenant_id
  authorized_actor_id
  source_account_id
  payment_intent_id
  intent_version
  recipient_id
  currency
  principal_minor
  fee_minor
  total_debit_minor
  purpose
  policy_version
  account_auth_epoch
  approved_at
  expires_at
  status: AUTHORIZED | CONSUMED | REVOKED | EXPIRED
  consumed_by_posting_id
```

- `intent_version` identifies the approved version of the contents.
- `purpose` distinguishes order payments from transfers or other operations.
- `policy_version` aids traceability; the server must still apply the current policy or defined transition rules.
- `account_auth_epoch` is an example version number used to invalidate old grants when delegations change or an account is frozen. Epoch changes and execution must coordinate on the same authoritative data source.
- `consumed_by_posting_id` links the approval evidence to the execution outcome.

For example, grant `da-081` authorizes Lan to use `W-LAN` to pay `pi-017`, version 3, to merchant `M-009`, totaling 180,000 VND, before expiration. It does not allow switching to a corporate wallet or paying another order for the same merchant.

If a fingerprint is used, compute it from a canonical representation of all meaningful fields: tenant, authorized principal, source account, recipient, amount, currency, purpose, intent ID, and intent version. Do not hash arbitrary JSON, because field ordering and number formatting can vary.

A fingerprint only helps match contents. A secretless hash is not proof of authorization. Nor does a signed token prevent replay on its own: the server still needs single-use state and a revocation mechanism if business rules require it.

If item amount, fee, recipient, or approved exchange rate changes, create a new intent version and re-approve per policy. Never silently debit a different total than what was approved. Designs allowing "up to X" must model an amount cap, recipient scope, validity window, and limit consumption; that is a different contract from the exact single-use grant in this lesson.

### Step-up approval and multi-party approval

When policy requires additional verification, the verification outcome must be bound to the corresponding intent's challenge. A generic flag like `session.otpVerified = true` could be reused to execute a different transaction in the same session.

When maker and approver must be distinct, check `maker_id != approver_id` using authoritative identities. Changing display names or adding roles in the request must not alter this check. All approvers must approve the same content version; do not carry approvals from an older version onto a new version.

## 7. State machines must be enforced on the server

There are two related but distinct lifecycles: the payment intent and the grant.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> AWAITING_APPROVAL: Server locks in contents
    AWAITING_APPROVAL --> AUTHORIZED: Approval conditions met
    AWAITING_APPROVAL --> CANCELLED: Cancel
    AUTHORIZED --> POSTED: Debit and commit
    AUTHORIZED --> CANCELLED: Cancel before debit
    AUTHORIZED --> EXPIRED: Execution deadline passed
    POSTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

In this diagram, `AUTHORIZED` means the intent has a valid grant, not that funds are held yet. When transitioning the intent to `POSTED`, the grant transitions from `AUTHORIZED` to `CONSUMED` in the same transaction.

Transitions such as `DRAFT -> POSTED`, `CANCELLED -> POSTED`, or `POSTED -> AUTHORIZED` do not exist. Execute endpoints, background jobs, and operational tools must all adhere to these edges.

A grant may expire even if the cleanup job has not yet updated `status` to `EXPIRED`. Execute must check both status and `expires_at` against the server's final check time. If it had to wait for a lock, do not reuse a timestamp captured before waiting. In PostgreSQL, `CURRENT_TIMESTAMP` reflects transaction start time; choose a time source matching your expiration rule. See [PostgreSQL — Current Date/Time](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

One viable design defines the grant deadline as the moment the grant transitions to `CONSUMED` at the execution barrier. If the product requires completion before another deadline, model that deadline separately; do not represent every time constraint with one ambiguous column.

Cancel and execute can arrive concurrently. Both must use the same locking or conditional update mechanism so that only one state transition wins. If execute has already committed, a cancel request must not make the posting vanish; use a refund or reversal workflow with its own authorization.

## 8. Money must have explicit types and value bounds

In this VND example, the system stores integers with the convention `1 minor unit = 1 dong`. For other currencies, the scale must come from supported currency configuration, never taken arbitrarily from the request and never assuming every currency has two decimal places.

```java
import java.util.Objects;

record DebitAmount(String currency, long principalMinor, long feeMinor) {
    DebitAmount {
        Objects.requireNonNull(currency, "currency");
        if (!"VND".equals(currency)) {
            throw new IllegalArgumentException("Unsupported currency in this example");
        }
        if (principalMinor <= 0 || feeMinor < 0) {
            throw new IllegalArgumentException("Invalid debit components");
        }
        Math.addExact(principalMinor, feeMinor);
    }

    long totalMinor() {
        return Math.addExact(principalMinor, feeMinor);
    }
}
```

The Java snippet only validates money structure for the example; it neither grants debit authority nor verifies the price source. The application must also enforce product maximum amount bounds before touching the database. Inputs that cannot be represented as `long` must be rejected cleanly during request parsing.

Avoid `double` for monetary calculations and avoid casting decimals to integers by truncating fractions. If taxes, fees, or exchange rates must be computed in decimals, define the calculation order and rounding mode, finalize exact results, and only then produce the approval contents.

Negative amounts are a classic logic vulnerability:

```text
balance := balance - (-100000)
```

This "debit" command instead increases the balance. Positivity constraints must appear in input validation, domain rules, and data update barriers. Refunds must have their own command, permissions, and records; never route them through a debit endpoint by flipping the sign.

## 9. Preventing overspending under concurrent requests

A transaction does not automatically make a "read, check, write" sequence safe under contention.

Faulty example with B = 100,000, H = 0, and two independent commands each requesting 80,000:

```text
T1 reads available = 100,000
T2 reads available = 100,000
T1 sees sufficient funds
T2 sees sufficient funds
T1 and T2 both record successful payment
```

If updated via direct subtraction, the balance can go negative. If storing an in-memory computed balance, a lost update can happen: the balance appears to have 20,000 left, while the ledger recorded two debits totaling 160,000. Both violate business rules.

### 9.1. Conditional balance updates

Minimal schema for a prepaid wallet balance projection:

```sql
CREATE TABLE wallet_balance (
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    currency VARCHAR(3) NOT NULL,
    debit_enabled BOOLEAN NOT NULL,
    auth_epoch BIGINT NOT NULL DEFAULT 0,
    posted_minor BIGINT NOT NULL CHECK (posted_minor >= 0),
    held_minor BIGINT NOT NULL CHECK (held_minor >= 0),
    PRIMARY KEY (tenant_id, account_id),
    CHECK (held_minor <= posted_minor)
);
```

After loading and checking permissions, grant, and intent, use the following parameterized statement as a balance barrier:

```sql
UPDATE wallet_balance
SET posted_minor = posted_minor - :total_debit_minor
WHERE tenant_id = :tenant_id
  AND account_id = :source_account_id
  AND currency = :currency
  AND debit_enabled = TRUE
  AND auth_epoch = :approved_auth_epoch
  AND :total_debit_minor > 0
  AND posted_minor - held_minor >= :total_debit_minor
RETURNING posted_minor, held_minor;
```

Exactly one row must be returned to proceed. Zero rows returned means at least one precondition no longer holds; no successful posting may be created. Remaining write steps must run in the same transaction, and an error in any step must roll back the entire transaction.

In PostgreSQL under Read Committed, a concurrent `UPDATE` on the same row may wait; the `WHERE` condition is re-evaluated against the updated version of the row. This is the basis for a single-row balance barrier, not an automatic guarantee across multi-table conditions. See [PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

The SQL statement does not replace object-level authorization or approval checks. `tenant_id` and `approved_auth_epoch` must come from verified context and the grant.

### 9.2. When multiple objects must be locked

When a decision depends on intent, grant, wallet, and limits, row locks can be used to read and mutate them under a unified protocol. `SELECT ... FOR UPDATE` locks selected rows against conflicting writes or locks; it does not block ordinary plain reads. See [PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

An illustrative lock order is: idempotency record, intent, grant, authorization relations if needed, accounts in ascending ID order, then limit counters in ascending key order. All related write paths must obey the chosen order, including cancellation, revocation, and operational tasks. This is an example design choice, not a mandatory order for all systems.

Locking the wallet does not automatically lock permission tables or limit counters elsewhere. If permissions can be revoked concurrently, revocation and execution flows must lock the relevant records together or coordinate via a permission version checked at update time. Reading an old permission and ignoring changes while waiting on a lock still leaves a race window.

If using optimistic locking, the version column and conditional update must cover the protected state. If using Serializable isolation, handle retrying the entire transaction on serialization failure. For deadlocks or retryable errors, restart from the beginning with the same business identifier; never retry only the debit step while skipping other checks.

## 10. Limits are also shared resources

Suppose a daily limit has 100,000 VND remaining. Two requests of 80,000 VND each use two different wallets belonging to the same customer. Locking each wallet separately does not protect the shared limit.

A counter can be keyed by `(tenant_id, subject_id, currency, period_id, rule_id)` and store `used_minor`, `limit_minor`. `period_id` is determined by the server based on the chosen business schedule.

```sql
UPDATE debit_limit_usage
SET used_minor = used_minor + :total_debit_minor
WHERE tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND currency = :currency
  AND period_id = :period_id
  AND rule_id = :rule_id
  AND :total_debit_minor > 0
  AND used_minor <= limit_minor
  AND :total_debit_minor <= limit_minor - used_minor
RETURNING used_minor;
```

The corresponding schema must enforce `0 <= used_minor <= limit_minor`, a unique row per counter key, and appropriate integer bounds. Counter rows must exist or be created with a race-safe mechanism. Never treat "missing row" as unlimited.

The final predicate avoids adding before checking overflow. Update the counter, balance, and posting in the same transaction. If the balance check fails, the limit consumption just applied must roll back.

Clearly define whether fees count toward limits, whether holds consume limits, whether refunds restore limits, and whether limits apply per person, wallet, or tenant. This lesson uses total debited amount and per-subject limits. Never sum different currencies directly; if converted limits exist, exchange rates and rounding must be governed as part of policy.

## 11. Idempotency and replay prevention

**Idempotency** allows resending the same command without creating additional effects. **Authorization replay prevention** prevents the same grant from being consumed for multiple debits. Both are necessary.

- Idempotency alone: an attacker changing the key can attempt to re-execute the same business operation.
- Single-use grant alone: a retry after a timeout may report "already used" without telling the client the previous outcome.
- Combining both with business constraints: retries receive the committed result, while a new key still creates no extra posting.

### 11.1. Idempotency key contract

```text
scope = (tenant_id, authenticated_actor_id, operation, idempotency_key)
request_fingerprint
payment_intent_id
result_posting_id
response_code
response_body_or_result_reference
created_at
```

Enforce a unique constraint on the full scope. Actor and tenant must come from verified identity. The fingerprint includes meaningful parameters such as intent, authorization ID, and operation; do not include access tokens or random values that do not affect command contents.

| Scenario | Expected outcome |
| --- | --- |
| Same scope, key, and payload; committed | Return stored result, do not debit again |
| Same scope and key, different payload | Report conflict, do not execute new payload |
| Two requests with same scope and key in flight | Only one owns execution; the other waits or receives in-progress status per API contract |
| Different key, same intent | Do not create a second posting; resolve using existing business outcome |
| Someone else knows the key | Cannot read results or use the original principal's authority |

You must authenticate and verify object read permissions before returning a stored result. A response cache keyed globally by key alone can leak transaction data.

For retries of an already-committed transaction, do not require the grant to still be `AUTHORIZED` or unexpired in order to return the old result: transitioning to `CONSUMED` is the expected state. However, still check current read access to the result and match the command. The replay branch must never execute a new debit.

### 11.2. Business-level unique constraints

Example applied when each payment intent has only one direct debit:

```sql
CREATE UNIQUE INDEX uq_posting_debit_intent
ON payment_posting (tenant_id, payment_intent_id);

CREATE UNIQUE INDEX uq_posting_debit_grant
ON payment_posting (tenant_id, debit_authorization_id);
```

Columns in both indexes must be `NOT NULL`. Here `payment_posting` holds only direct payment postings under the single-execution model; do not copy it verbatim for a shared table containing partial captures or multiple entry types. If multiple captures are permitted, identify each capture separately and enforce the total authorized amount.

Idempotency retention expiry must never remove the guard against re-debiting the same intent. Business constraints and authorization consumption history must be preserved for the business lifecycle, even when archiving old data.

## 12. Combining barriers into one transaction

Pseudocode describing a direct debit when decision data resides in the same transactional database. Function names denote responsibilities to implement, not a ready-made library.

```text
executeDebit(authenticatedActor, intentId, authorizationId, key):
    requireAuthenticated(authenticatedActor)
    validateIdentifiersAndKey(intentId, authorizationId, key)

    begin transaction
        command = buildCanonicalCommandFromServerContext(
            authenticatedActor, intentId, authorizationId)
        idem = claimIdempotencyScopeOrLoadExisting(command, key)
        requireSameFingerprintIfExisting(idem, command)

        intent = lockIntentInVerifiedTenant(intentId)
        requireActorMayAccessIntent(authenticatedActor, intent)

        if idem already contains a committed result:
            requireActorMayReadResult(authenticatedActor, idem.result)
            commit and return stored result

        if intent already POSTED:
            result = loadItsCommittedPosting(intent)
            requireCommandConsistentWithExistingResult(command, result)
            requireActorMayReadResult(authenticatedActor, result)
            completeIdempotencyForThisKey(idem, result)
            commit and return result

        grant = lockGrant(authorizationId)
        lockAuthorizationRelationsIfRequired()
        lockAffectedAccountsInStableOrder()
        lockRequiredLimitCountersInStableOrder()

        now = authoritativeTimeAfterLockWaits()
        requireIntentCanBeExecuted(intent)
        requireCurrentObjectDebitPermission(authenticatedActor, intent)
        requireCurrentAccountStatusAndAuthorizationVersion(intent, grant)
        requireGrantMatchesActorAndExactIntentVersion(grant, intent)
        requireGrantAuthorizedAndNotExpired(grant, now)
        requireCurrentApprovalAndRiskPolicy(intent, grant)

        amount = calculateOrLoadApprovedServerAmount(intent)
        requireAmountAndCurrencyConsistent(amount, grant, sourceAccount)
        requireLimitUpdateAffectedExactlyOneRow(amount)
        requireConditionalBalanceDebitAffectedExactlyOneRow(amount)

        posting = appendBalancedLedgerTransaction(intent, amount)
        requireGrantTransitionAffectedExactlyOneRow(
            AUTHORIZED -> CONSUMED, posting.id)
        requireIntentTransitionAffectedExactlyOneRow(
            AUTHORIZED -> POSTED, posting.id)
        appendOutboxEvent(posting)
        completeIdempotencyWithResult(idem, posting)
    commit
    return committed result
```

`claimIdempotencyScopeOrLoadExisting` requires a unique constraint and race-safe insert/read handling. Never use "SELECT not found then INSERT" without a database-level guard. In this synchronous model, claim, result, and debit share the same transaction: crashing before commit rolls everything back. If committing `PROCESSING` in a separate transaction, a dedicated lease, recovery, and protocol are required.

`appendBalancedLedgerTransaction` creates balanced offsetting entries per currency. For example, item principal goes to merchant payable, fees go to fee revenue, while reducing the customer wallet balance liability under the chosen accounting model. A single row reducing balance is not a complete ledger.

The schema needs foreign keys or equivalent checks so a posting/grant cannot attach to an intent from another tenant. Direct write privileges on money tables must be restricted; an operational update path that bypasses domain rules can break invariants.

Failure in any check, update, ledger write, outbox write, or result save must roll back the entire transaction. Return success only after commit. Never commit the balance in a first transaction and save the grant or ledger in a second transaction.

Decisions from external services, such as risk scoring, need evidence bound to the intent version and an explicit expiration to verify at execution time. A cached "allowed" result does not automatically carry over to a new policy or a new transaction version.

## 13. Timeouts and effects outside the database

The server can commit successfully and lose connection before the client receives the response. A client resending the same key must receive the committed result and the same posting, rather than being debited again.

| Failure point | Required data | Handling |
| --- | --- | --- |
| Before commit | No monetary effect partially committed | Roll back and retry the whole command |
| After commit, before response | Posting and idempotency result | Retry returns stored result |
| After commit, before event published | Unprocessed outbox entry | Worker continues publishing event |
| Event published, crashed before marking sent | Event may be redelivered | Consumer deduplicates by event ID or posting ID |
| Timeout calling external payment gateway | External outcome may be unknown | Keep pending reconciliation state, query via stable identifier |

Never hold a database transaction open while waiting for user confirmation or slow payment network responses. An outbox written together with the posting suits post-commit tasks.

An outbox does not make network calls "exactly once" system-wide. If the external party already accepted the command but the response was lost, use provider idempotency or query/reconcile using the same identifier. Never create a new economic transaction simply because the previous request timed out.

Flows waiting on external parties may require a different state machine involving holds and pending-confirmation states. Never drop a payment gateway call into the middle of the pseudocode above and assume local rollback will undo external side effects.

## 14. Attack patterns and corresponding barriers

| Attacker action | Design flaw | Required barrier |
| --- | --- | --- |
| Switch source wallet to someone else's | Only checking login or role | Object-level and tenant authorization |
| Change price 175,000 to 1 | Trusting total amount from client | Server-authoritative price and fees |
| Approve then change recipient | Grant not bound to contents | Match intent version and recipient |
| Call execute directly before approval | Trusting screen navigation order | State machine and grant verification at execution |
| Send negative fee or huge amount | Validation missing value bounds | Positive amount, non-negative fee, overflow checks |
| Reuse grant with a new key | Deduplicating only by key | Single-use grant and unique constraint per intent |
| Send parallel independent commands | Checking balance outside protection boundary | Conditional update or properly scoped locks |
| Split spending across multiple wallets | Limits locked only per wallet | Shared counter per principal |
| Revoke permission while execute waits | Permission checked only early | Coordinate lock or version at final barrier |
| Concurrent cancel and execute | Unsafe concurrent state transitions | Only one state edge can commit |
| Abuse internal ops API | Trusting internal network is enough | Workload identity, business permissions, auditing |

Recurring debits also need explicit authorization. When no interactive user is present each time, model a mandate: account, recipient, transaction type, amount cap, period, expiration, and revocation rights. Never simulate a perpetual user session or use role `SYSTEM` to bypass rules.

## 15. Specifying logic attack tests

Below are test cases to build during implementation, not a report of executed runs. Beyond the HTTP response, inspect balance, ledger, grant, intent, limits, and idempotency records.

| Test case | Setup / action | Mandatory outcome |
| --- | --- | --- |
| Valid debit | B = 1,000,000, H = 0, D = 180,000 | B = 820,000; one posting; grant `CONSUMED`; intent `POSTED` |
| Wrong wallet owner | Use wallet outside permitted relation | No monetary movement, grant not consumed |
| Cross-tenant | Valid IDs from another tenant | No data leak or cross-tenant debit |
| Tamper contents | Change price, fee, recipient, or version after approval | Reject old grant |
| Skip approval | Intent still `DRAFT` or `AWAITING_APPROVAL` | No posting created |
| Boundary values | D = 0, negative, out of bounds, or wrong currency | Reject before monetary effect |
| Held funds | B = 200,000, H = 50,000, D = 180,000 | Reject because A is only 150,000 |
| Expired while waiting on lock | Grant expired at final check | No debit |
| Retry same command | Same key and contents after commit | Same posting ID; no extra debit |
| Reuse key with wrong contents | Same scope/key, different intent or grant | Conflict; no new transaction |
| New key, old intent | Pay an already `POSTED` intent | No second posting |
| Two commands racing on balance | B = 100,000, two intents D = 80,000 | One succeeds; one rejected; B = 20,000 |
| Two wallets racing on limit | Shared limit remaining 100,000; each wallet spends 80,000 | Total committed limit usage does not exceed 100,000 |
| Concurrent revocation | Control lock points and commit revocation | Obeys defined validity ordering |
| Concurrent cancel | Cancel racing execute | If cancel wins, no debit; if execute wins, posting is not silently cancelled |
| Ledger failure | Inject error after balance update, before commit | Balance, limit, and grant revert to prior state |
| Lost response | Disconnect after commit then retry | Receive committed result; no second debit |
| Duplicate event | Same event ID published twice | No additional monetary effect |

Balance-racing tests must use **two different intents, two grants, and two keys**. Using the same key only proves deduplication, not balance protection across independent transactions.

Use barriers or transaction coordination to create reproducible contention. Do not merely add `sleep` and hope bugs appear. Integration tests require a real database engine and target isolation level; mock repositories cannot prove locking behavior.

```text
For every committed command sequence in the prepaid wallet model:
    posted_minor >= held_minor >= 0
    each payment_intent has at most one debit posting
    each single-use grant is linked to at most one posting
    each ledger transaction balances per currency
    rejected commands leave no partial monetary effects
```

## 16. Logging and decision explainability

```text
request/correlation ID
  -> authenticated actor or workload
  -> tenant and source account
  -> payment intent + version
  -> authorization ID + policy version
  -> idempotency scope
  -> posting ID and ledger transaction ID
  -> outbox event ID
```

Record structured rejection reasons such as `OBJECT_NOT_ALLOWED`, `GRANT_MISMATCH`, `GRANT_EXPIRED`, `AVAILABLE_FUNDS_INSUFFICIENT`, `LIMIT_EXCEEDED`, `IDEMPOTENCY_CONFLICT`. External API messages may need to stay generic to avoid disclosing whether an account exists. Internal logs with access controls keep details for investigation.

Do not log access tokens, one-time verification codes, or secrets. Business records must be stored together with monetary effects; diagnostic logs do not replace the ledger. On transaction rollback, rejection logs require a separate observability mechanism if failed events must be retained.

Monitor repeated grant reuse attempts, spikes in `GRANT_MISMATCH`, a single principal probing many wallets, rising idempotency conflicts, and split transactions just below limits. Counting only HTTP errors misses accepted transactions that violate invariants.

## 17. Design self-review

Trace a command from start to commit and identify:

1. Where identity, tenant, and account permissions come from; how revocation takes effect.
2. The authoritative source of amount, fee, currency, recipient, and approved content version.
3. What the grant permits, when it expires, and where it is consumed.
4. How balance and every limit are protected against concurrent commands.
5. What constraints prevent an intent or grant from producing another posting even if the client changes keys.
6. The commit boundary of balance, ledger, state, idempotency, and outbox.
7. What happens on timeout, cancellation, revocation, or error at each critical point.

A debit decision needs a scope, evidence, and concrete enforcement barriers. Invariants must hold across every call path, even when the client intentionally sends requests out of order or concurrently.
