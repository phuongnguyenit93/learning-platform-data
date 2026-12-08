# Credit authorization

## 1. Which decision does credit authorization protect?

In the **Monetary Rules** chapter of the **Business Logic Security** module, credit authorization is the server-side decision permitting a specific payment obligation to consume a portion of a credit limit, subject to conditions on principal, amount, currency, expiration, and business state.

For example: a supplier grants company A a post-paid trade credit limit of 100 million VND. When A places a 30 million VND order, the system must determine:

- Whether the actor is authorized to purchase on credit for that exact company and that exact order.
- Whether the final price was computed from trusted data and passed mandatory approvals.
- After accounting for outstanding debt and existing holds, whether the company still has sufficient available credit.
- Whether this decision can be reused for another order, a different amount, or after expiration.
- Whether retrying the request or running concurrent requests causes multiple holds or debits.

An API that only checks whether the user is authenticated and the amount is greater than 0 can still allow business abuse. This lesson focuses on invariants, object-level authorization, state machines, transactions, and idempotency to protect this financial decision.

### 1.1. Distinguishing related concepts

| Concept | Question answered | Typical outcome |
| --- | --- | --- |
| Authentication | Who is sending the request? | Identifies the user or service |
| Object authorization | Which accounts or orders may this principal operate on? | Allows or denies access to the object |
| Credit approval | Who may grant or change a credit limit, and by what workflow? | Credit limit is approved |
| Credit authorization | How much credit may this obligation use right now? | A bound reservation/hold |
| Capture in the internal model | When eligible, how much of the held amount becomes outstanding debt? | Increases outstanding debt, decreases holds |
| Release | Which reserved portion is released? | Decreases holds, does not reverse already posted debt |
| Repayment | Which valid debt repayment is recorded? | Reduces outstanding debt per product accounting rules |

In card payments, an authorization typically places a hold on a payment method for later capture; expiration and capture rules depend on the provider, card network, and transaction type. Placing a hold does not mean money has been received into the account. See [Stripe documentation on placing a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method).

This lesson uses an **internal post-paid credit limit** model to explain the invariants. The word "capture" in the example means converting a hold into outstanding debt; it does not automatically mean a card was charged or funds were settled.

Adding loyalty points, issuing store credit, or processing refunds also require authorization, but never mix those balance types into a trade credit limit unless the product explicitly defines conversion rules.

## 2. Defining invariants before designing APIs

### 2.1. Available credit must include holds

For one account and one currency:

- **L**: approved, currently active credit limit.
- **D**: outstanding debt consuming the limit.
- **R**: total amount still reserved by non-terminal authorizations.
- **A**: available credit for issuing new authorizations.

Model formulas:

~~~text
A = L - D - R

L >= 0
D >= 0
R >= 0
D + R <= L
~~~

Example:

~~~text
L = 100,000,000 VND
D =  50,000,000 VND
R =  20,000,000 VND
A =  30,000,000 VND
~~~

A request for 40 million must be rejected, even though looking solely at outstanding debt shows 50 million remaining.

In this lesson's model, reducing a limit below D + R is rejected. If a product allows an account to go over-limit after a policy adjustment, model that state explicitly, block new credit issuance, and define how existing obligations are handled; never silently drop the invariant.

### 2.2. An authorization must bind to a specific scope

An authorization is not an `approved = true` flag attachable to any transaction. It must bind at least to:

~~~text
tenant
credit account
payment obligation
order and order version
amount and currency
pricing version
approval or policy version
authorization attempt
expiry
current state
~~~

A **payment obligation** is a server-identified payable obligation, such as the amount owed for one version of an order. Two different HTTP requests may still be attempting to fulfill the same obligation.

Additional invariants:

1. Account, order, and obligation must belong to the same tenant and have valid business relationships.
2. The held amount must equal the server-calculated amount for the approved scope.
3. An unpaid obligation has at most one active holding authorization under this lesson's policy.
4. Total captured must not exceed the validly held amount.
5. One obligation is posted to debt only once under the single-capture model.
6. Release must never re-release an already captured or already released portion.
7. Every change must leave a trail linking back to the decision and original obligation.
8. A success response is returned only after relevant changes have committed.

A product supporting split shipments may divide an order into multiple obligations or support multiple captures. Choose the model explicitly; never let the client split one payment into multiple obligations to bypass controls.

## 3. Abuse example: two orders spending the same credit limit

Suppose:

~~~text
L = 100 million
D = 70 million
R = 0
A = 30 million
~~~

Two requests, each for 20 million, arrive nearly concurrently:

| Time | Request X | Request Y |
| --- | --- | --- |
| T1 | Reads A = 30 million | |
| T2 | | Reads A = 30 million |
| T3 | Sees sufficient credit | |
| T4 | | Sees sufficient credit |
| T5 | Creates 20 million hold | |
| T6 | | Creates 20 million hold |

If both succeed, D + R = 110 million. Each request individually passed validation, yet together they violated the credit limit.

Vulnerable code pattern:

~~~java
// Intentionally unsafe example.
if (account.availableMinor() >= requestedMinor) {
    authorizations.insert(account.id(), requestedMinor);
    account.increaseReserved(requestedMinor);
}
~~~

The flaw lies in the gap between read, decision, and write. Merely adding `@Transactional` is insufficient if transactions still decide based on unprotected reads.

Idempotency does not solve this case either: X and Y can be two different orders with two valid keys. Allocation of the shared credit limit must be protected.

## 4. Choosing trusted data and checking object-level authorization

### 4.1. The client requests the action; the server decides conditions

A request may look like:

~~~http
POST /orders/ord-842/credit-authorizations
Idempotency-Key: 7b4ccaf1-60a9-4c4c-beca-caf27a240d85
Content-Type: application/json

{
  "orderVersion": 12,
  "paymentMethod": "TRADE_CREDIT"
}
~~~

The server extracts tenant and principal from the verified authentication context, loads the order within allowed scope, resolves the linked credit account, and recalculates the amount. If the product lets users choose an account, the chosen account must still pass authorization and buyer-relationship checks.

Never accept the following fields as proof:

~~~json
{
  "approved": true,
  "approvedBy": "finance-director",
  "creditLimit": 999999999,
  "remainingCredit": 999999999,
  "riskPassed": true
}
~~~

If the API accepts `amount` so the client confirms the displayed total, the server uses it only to detect price or version drift. That value never replaces server-side pricing calculation.

The total must account accurately for quantity, unit price, promotions, taxes, shipping fees, and product rounding rules. When prices or related terms change, an older authorization must not automatically expand to match.

### 4.2. Authorization must cover the full object chain

Checking only the `"BUYER"` role is insufficient. Verify the full chain:

~~~text
principal
  -> permitted to purchase for company A
  -> belongs to tenant T
  -> permitted to operate on order O of company A
  -> order O uses permitted credit account C
  -> permitted to request credit authorization
~~~

For capture, the principal might be an internal fulfillment service. Even then, service permissions, tenant scope, obligation linkage, and evidence that the order reached a debitable state are still required. A self-declared `X-Internal: true` header does not grant permission.

An unguessable authorization ID only reduces enumeration risk. It does not replace authorization checks on reads, captures, cancellations, or idempotency replay.

### 4.3. Approval must match executed data

For example, policy requires orders above 20 million to be approved by a manager. The approval record must bind to the order version, amount, currency, and key terms.

If a user gets a 19 million order approved and then changes quantity to 29 million, the system must re-evaluate approval requirements. When maker-checker independence is required, the server must verify that the two principals are genuinely distinct and the approver holds appropriate authority.

Recommendations to bind authorization decisions to transaction data and verify prior to execution also appear in [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). How accounts, obligations, and limits are linked here is an illustrative design for this lesson.

## 5. State machine: what is allowed after placing a hold?

This lesson chooses **single capture, optionally less than the held amount, with any remainder released immediately**.

~~~mermaid
stateDiagram-v2
    [*] --> HELD: Authorized, sufficient credit, hold created
    HELD --> CAPTURED: Single debit and release remainder
    HELD --> CANCELLED: Valid cancel, release full hold
    HELD --> EXPIRED: Expired, release full hold
    CAPTURED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

A declined request creates no hold. The declined outcome can be stored in an operation record to handle retries consistently.

### 5.1. Monetary impact of each state transition

Let **h** be the initial held amount and **c** be the captured amount:

| Action | Key condition | Account change | Authorization outcome |
| --- | --- | --- | --- |
| Authorize h | h > 0, sufficient A, valid permissions & approval | R increases by h | HELD |
| Capture c | HELD, unexpired, 0 < c <= h, obligation fulfilled | R decreases by h; D increases by c | CAPTURED; releases h - c |
| Cancel | HELD, caller has cancel permission | R decreases by h | CANCELLED |
| Expire | HELD, deadline reached | R decreases by h | EXPIRED |
| Retry completed action | Matches operation and current read permission | No repeated change | Returns recorded result |

After holding 20 million and capturing 15 million:

~~~text
Before capture: D = 70, R = 20, A = 10 million
After capture:  D = 85, R =  0, A = 15 million
~~~

Never increase D by 15 million while leaving R = 20 million. Nor should you release 20 million and add 15 million back to available credit, because the outstanding debt still consumes the limit.

### 5.2. Conservation invariant of an authorization

Track separately:

~~~text
authorized = captured + released + remaining
~~~

- When HELD: captured = 0, released = 0, remaining = authorized.
- When CAPTURED: captured > 0, released = authorized - captured, remaining = 0.
- When CANCELLED or EXPIRED: captured = 0, released = authorized, remaining = 0.

At the same time:

~~~text
account.reserved = sum of remaining across authorizations of the account
~~~

This is a cross-record invariant; a single-row `CHECK` on the account table cannot prove it alone.

In a multi-capture model, you must add states and calculations for remaining balance, per-capture identifiers, total captured enforcement, and final close rules. Do not apply this lesson's full-h-release logic verbatim.

### 5.3. Expiration must be checked at execution time

Capture conditions include:

~~~text
state == HELD
authoritativeNow < expiresAt
~~~

An expiration job is merely a cleanup mechanism to release holds. A job that has not run yet does not make an expired authorization valid.

Choose an authoritative server-side time source and take the decision timestamp after acquiring necessary locks. If a transaction waited long on a lock, a timestamp taken at request start may be stale. Never use client time; when using database time, understand whether the function reflects transaction start time or real wall-clock time.

Concurrent capture and expiration must contend on the same protected record so only one terminal transition takes effect.

## 6. Money representation and domain validation

In the VND example, amounts are stored as integers in whole dong. For other currencies, use configured and validated minor unit conventions; never assume every currency has two decimal places.

Principles:

- Never use `float` or `double` as authoritative monetary values.
- Every Money value pairs amount and currency; never add or compare two different currencies directly.
- If using `BigDecimal`, construct from strings or exact decimals, and specify scale and rounding points.
- If using `long`, enforce business bounds and check for overflow on addition, subtraction, and multiplication.
- Authorize/capture amounts must be positive; debt refunds are a separate operation, never a negative capture.
- Store the pricing rule version to trace why the amount was determined as it was.

A small value type for the VND example:

~~~java
record VndAmount(long minor) {
    VndAmount {
        if (minor <= 0 || minor > 1_000_000_000_000L) {
            throw new IllegalArgumentException("Invalid VND amount");
        }
    }
}
~~~

The one-trillion cap here is an engineering assumption for the example, not a universal rule. This type is insufficient for subtracting balances or representing zero; other domain values need matching validation.

In multi-currency systems, exchange rates and rate versions must be server-determined decisions. Never sum numbers across different currencies to evaluate a shared credit limit.

## 7. Protection at the database and transaction layers

### 7.1. Sketch of credit limit and authorization tables

The PostgreSQL snippet below illustrates key constraints, not a complete production schema:

~~~sql
CREATE TABLE credit_account (
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    currency VARCHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')),
    limit_minor NUMERIC(20, 0) NOT NULL CHECK (limit_minor >= 0),
    outstanding_minor NUMERIC(20, 0) NOT NULL CHECK (outstanding_minor >= 0),
    reserved_minor NUMERIC(20, 0) NOT NULL CHECK (reserved_minor >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, account_id),
    UNIQUE (tenant_id, account_id, currency),
    CHECK (outstanding_minor + reserved_minor <= limit_minor)
);

CREATE TABLE credit_authorization (
    tenant_id UUID NOT NULL,
    authorization_id UUID NOT NULL,
    account_id UUID NOT NULL,
    currency VARCHAR(3) NOT NULL,
    obligation_id UUID NOT NULL,
    attempt_no INTEGER NOT NULL CHECK (attempt_no > 0),
    order_id UUID NOT NULL,
    order_version BIGINT NOT NULL,
    pricing_version VARCHAR(80) NOT NULL,
    policy_version VARCHAR(80) NOT NULL,
    amount_minor NUMERIC(20, 0) NOT NULL CHECK (amount_minor > 0),
    captured_minor NUMERIC(20, 0) NOT NULL CHECK (captured_minor >= 0),
    released_minor NUMERIC(20, 0) NOT NULL CHECK (released_minor >= 0),
    remaining_minor NUMERIC(20, 0) NOT NULL CHECK (remaining_minor >= 0),
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('HELD', 'CAPTURED', 'CANCELLED', 'EXPIRED')),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, authorization_id),
    UNIQUE (tenant_id, obligation_id, attempt_no),
    FOREIGN KEY (tenant_id, account_id, currency)
        REFERENCES credit_account (tenant_id, account_id, currency),
    CHECK (expires_at > created_at),
    CHECK (amount_minor = captured_minor + released_minor + remaining_minor),
    CHECK (
        (state = 'HELD' AND remaining_minor = amount_minor
                       AND captured_minor = 0 AND released_minor = 0)
        OR
        (state = 'CAPTURED' AND remaining_minor = 0 AND captured_minor > 0)
        OR
        (state IN ('CANCELLED', 'EXPIRED') AND remaining_minor = 0
                                         AND captured_minor = 0)
    )
);

CREATE UNIQUE INDEX one_held_authorization_per_obligation
    ON credit_authorization (tenant_id, obligation_id)
    WHERE state = 'HELD';
~~~

Add foreign keys to orders and obligations, and ensure the obligation binds to the right account, currency, and order version. A UUID merely existing in another table does not prove a valid business relationship.

The index above only prevents two HELD rows for the same obligation. It does not prevent creating a new authorization after the obligation is already CAPTURED. Therefore, the transaction must also lock the obligation, verify it is not yet completed, and protect the capture record with a unique key per obligation.

When an authorization has expired but is still HELD, transition its state and release the hold inside the transaction before creating a new hold. `attempt_no` is assigned by the server; clients must never increment it to open multiple holds.

### 7.2. Choosing a serialization point for the credit limit

One easy-to-reason-about approach is locking the account row before reading decision figures:

~~~sql
BEGIN;

SELECT limit_minor, outstanding_minor, reserved_minor, status, currency
FROM credit_account
WHERE tenant_id = :tenant_id
  AND account_id = :account_id
FOR UPDATE;

-- Lock the related obligation, verify permissions, version, and approval.
-- Verify amount > 0 and amount <= limit - outstanding - reserved.
-- Increase reserved, insert authorization, record operation result and outbox.

COMMIT;
~~~

In PostgreSQL, a `FOR UPDATE` row lock blocks conflicting writes/locks on that row until the transaction finishes. It does not automatically lock all business relationships; every credit-allocation flow must use the same protection mechanism. See [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

In the two 20-million requests example, the second request must decide after the first commits: A is then only 10 million.

Another option is a conditional update:

~~~sql
UPDATE credit_account
SET reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND account_id = :account_id
  AND status = 'ACTIVE'
  AND currency = :currency
  AND :amount_minor > 0
  AND limit_minor - outstanding_minor - reserved_minor >= :amount_minor
RETURNING account_id;
~~~

Zero rows returned means credit was not granted. Never proceed to create the authorization as if it succeeded. This update and creating the authorization must be in the same transaction; if inserting or recording the obligation fails, all changes must roll back.

### 7.3. Transaction scope must cover the entire decision

A successful authorize transaction must atomically record:

1. Verification that decision data is protected against conflicting changes.
2. Incrementing the account's total reserved amount.
3. Creating the authorization bound to the exact obligation and version.
4. Recording a movement or event to trace the hold.
5. Storing the idempotency result.
6. Creating an outbox event if external notifications must be emitted.

If all operations share an idempotency scope, a protection ordering convention can be:

~~~text
idempotency operation -> credit account -> payment obligation -> authorization
~~~

Cancel, capture, expire, and credit-limit change flows must follow a compatible order. When multiple accounts are involved, lock in a stable ID order to reduce deadlocks.

Never call slow network services inside a transaction holding monetary locks. Deadlock or serialization failures require rolling back and bounded retrying of the whole operation while preserving the business identifier.

## 8. Java service sketch: controlled authorize

This is service-style Java pseudocode; repositories and policies represent contracts to implement, not a directly compilable application.

~~~java
@Transactional
public AuthorizationResult authorize(Principal principal, AuthorizeCommand cmd) {
    // This lookup must be tenant-scoped and never derive rights from client-supplied IDs.
    OrderRef ref = orders.findAccessibleRef(principal, cmd.orderId());
    permissions.requireCreditAuthorization(principal, ref);

    String fingerprint = fingerprints.forAuthorize(
        principal.tenantId(),
        principal.clientId(),
        cmd.orderId(),
        cmd.orderVersion(),
        cmd.paymentMethod()
    );

    // Claim has a unique constraint; concurrent duplicate requests must wait or retry.
    OperationClaim claim = operations.claimOrLoad(
        principal.tenantId(),
        principal.clientId(),
        "AUTHORIZE_CREDIT",
        cmd.idempotencyKey(),
        fingerprint
    );

    if (claim.completed()) {
        return claim.savedResult(); // Read permission for the result has already been checked.
    }

    CreditAccount account = accounts.lock(
        principal.tenantId(), ref.creditAccountId()
    );
    PaymentObligation obligation = obligations.lock(
        principal.tenantId(), ref.obligationId()
    );

    // The obligation's account binding must be immutable or re-verified here.
    policies.requireConsistentBinding(principal, account, obligation);
    orders.requireVersionAndState(obligation, cmd.orderVersion());
    obligations.requireUnpaidAndNoActiveHold(obligation);
    account.requireActive();

    // Compute from locked internal data or immutable snapshot, with no network calls.
    PricingSnapshot price = pricing.forLockedObligation(obligation);
    approvals.requireValidFor(principal, obligation, price);
    price.requirePositiveAndCurrency(account.currency());

    if (!account.canReserve(price.totalMinor())) {
        return operations.completeDeclined(claim, "CREDIT_UNAVAILABLE");
    }

    Instant decisionTime = time.authoritativeNowAfterLocks();
    CreditAuthorization hold = CreditAuthorization.create(
        obligation,
        price,
        policies.currentVersionFor(account),
        decisionTime,
        expiryPolicy.expiresAt(account, decisionTime)
    );

    account.reserveExactly(hold.amountMinor());
    authorizations.insert(hold);
    movements.appendReservation(hold);
    outbox.appendCreditHeld(hold);

    return operations.completeApproved(claim, hold);
}
~~~

Points to clarify when implementing:

- `claimOrLoad` must detect same key with a different fingerprint and return a conflict error. It must never return the result of a different payload.
- Every `complete...` must be saved in the same transaction as the corresponding mutation.
- Any failure after reserving credit must roll back every write in the transaction. Rollback configuration must match actual exception types.
- Declining due to insufficient credit is a business outcome; storing it for the current key ensures retries receive the same result.
- `requireUnpaidAndNoActiveHold` does not merely inspect a client flag. It needs authoritative obligation and authorization records.
- Approvals, pricing, and policies need snapshots or appropriate versioning/locking. Checking on stale reads and executing after data changes still leaves a vulnerability.

Permissions are checked before replaying so a key never becomes a way to read data after object access has been revoked.

## 9. Capture, cancel, and expire must share the same invariants

### 9.1. Single capture

Within the same transaction, after claiming the operation and locking account, obligation, and authorization in a consistent order:

~~~text
1. Verify capture permission and tenant/account/obligation relationships.
2. Verify obligation has not yet been captured.
3. Verify authorization is HELD and not expired.
4. Verify order version, fulfillment conditions, and capture policy.
5. Compute c from server data; require 0 < c <= h.
6. account.reserved    -= h
   account.outstanding += c
7. authorization.captured  = c
   authorization.released  = h - c
   authorization.remaining = 0
   authorization.state     = CAPTURED
8. Record unique capture receipt for obligation, movement, and outbox.
9. Save idempotency result and commit.
~~~

In the HELD state of this lesson, h equals remaining. A unique constraint on capture receipt by `(tenant_id, obligation_id)` protects against double-debiting via another key or another authorization attempt.

If the order price increases beyond h, it must go through an approved change workflow and allocate additional credit or re-authorize per policy. Never silently capture beyond the held amount.

A `SUSPENDED` account always blocks new authorizations in this example. Capturing existing holds needs an explicit policy: either allow fulfilling already committed obligations or block for risk reasons. Whichever you choose, never let each endpoint decide differently.

### 9.2. Cancel and expire

Both actions release only the remaining held portion when the state is HELD:

~~~text
account.reserved -= authorization.remaining
authorization.released += authorization.remaining
authorization.remaining = 0
authorization.state = CANCELLED or EXPIRED
~~~

Changes must commit together. Never reduce R using a client-supplied amount.

After CAPTURED, cancel does not reverse debt. Reducing outstanding debt requires a credit note, adjustment, or refund with its own permissions and evidence, linked to the original capture and bounded in adjusted amount.

Expiration jobs must be safe to rerun. If capture already won and committed, the job must not release the old hold again. If expiration already won, capture must be rejected or go through a fresh authorization workflow.

## 10. Idempotency and business deduplication are two complementary layers

### 10.1. One key must represent the same intent

A unique key can be placed on the operations table over:

~~~text
(tenant_id, client_id, operation_type, idempotency_key)
~~~

The record should include a fingerprint of the canonicalized request, processing state, result reference, and finalized response. The fingerprint covers intent-affecting fields such as order ID, order version, and payment method; never hash only the amount.

| Scenario | Desired behavior |
| --- | --- |
| Same key, same payload, committed | Return result if permitted to view; do not hold funds twice |
| Same key, different payload | Reject conflict |
| Same key, two concurrent requests | Only one executes; the other waits or gets retryable status |
| Different key, same obligation currently held | Do not create a second hold |
| Different key, obligation already captured | Do not post debt again |
| Same key after timeout with unknown commit | Query or retry with same key; do not assume failure |
| Old key past retention period | Obligation constraints still prevent invalid re-execution |

Key retention must match the system's retry and reconciliation cycles. Never use key TTL expiration as justification to permit re-debiting.

Stripe likewise describes using keys for retries and detecting differing parameters; exact response behavior and retention depend on API version. See [Stripe: Idempotent requests](https://docs.stripe.com/api/idempotent_requests). The behavior table above is a proposed contract for the illustrative system, implemented in the database rather than a single-process cache.

### 10.2. Timeouts create an unknown state

Example:

~~~text
Client -> Server: authorize(key=K)
Server: committed hold H
Server -> Client: response lost
Client: timeout
~~~

A timeout does not prove the transaction rolled back. The client should retry with K or call an authorized operation-lookup endpoint. If it switches to K2, obligation constraints must still block creating H2.

Never split saving the key and placing the hold into two independent transactions. If the hold commits first before the key is saved, a retry will look like a brand-new operation.

## 11. When credit authorization involves external systems

An internal database transaction cannot roll back an effect that already occurred at a payment provider. The unknown-outcome window must be modeled explicitly.

A reference flow:

1. An internal transaction creates a payment attempt, reserves necessary internal credit per policy, and writes an outbox record.
2. A worker sends the provider request with a key stable per attempt and operation.
3. A timeout transitions the attempt to a verification-needed state, without assuming decline and without automatically releasing the hold.
4. The worker queries or retries according to the provider's contract.
5. Once a reliable outcome arrives, an internal transaction consistently updates status, hold, and outbox.
6. Reconciliation jobs detect discrepancies or attempts stuck too long.

States such as `PENDING_PROVIDER` and `UNKNOWN` belong to an extended integration model, outside the minimal internal state machine above. The corresponding hold must count toward exposure until there is a sound basis to release it safely.

When receiving webhooks:

- Verify signature and provider account context.
- Deduplicate events, while still guarding against duplicate business postings since multiple events can describe the same change.
- Match the provider object to the exact payment attempt, tenant, amount, and currency.
- Never let a late event revert a terminal state back to HELD.
- Never treat a browser "payment succeeded" redirect page as proof of capture.
- For conflicting or incomplete results, query the authoritative source and route to reconciliation.

Card hold validity windows must come from the provider's data/contract, not copied from assumed internal credit-limit expirations. Stripe provides capture expiration details for eligible transactions in its [manual capture guide](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method).

## 12. Abuse paths and where to block them

| Abuse path | Consequence of input-only checks | Required control |
| --- | --- | --- |
| Swap account ID to another company | Consuming someone else's limit | Object authorization and tenant/account/order bindings |
| Send price lower than actual price | Small hold placed, high-value goods received | Server-side pricing calculation, version binding |
| Approve low price then edit order | Bypassing approval threshold | Approval bound to snapshot; changes trigger re-evaluation |
| Split orders to evade threshold | Evading approval or periodic limits | If policy checks totals, aggregate by server-defined scope and period |
| Send multiple keys for same order | Multiple holds or debits | Obligation constraints and unique capture receipt |
| Two different orders run in parallel | Exceeding shared credit limit | Locking or conditional update on account |
| Capture another order's authorization | Reusing approval for wrong purpose | Bind authorization to obligation and version |
| Capture after expiration | Debiting on an expired decision | Check expiration at decision time |
| Repeated cancel or cancel after capture | Wrongly restoring available credit | State machine and atomic mutations |
| Send negative amount, wrong currency, or huge number | Artificial limit inflation, unit mismatch, overflow | Money type, bounds, and exact currency enforcement |
| Open many orders to exhaust holds | Denial of service for buyer | Permissions, max open holds, expiration, anomaly monitoring |
| Forge success status from client/webhook | Wrongful fulfillment or debt posting | Authoritative sources and verified integrations |

Rate limiting helps curb frequency abuse, but cannot replace monetary invariants. Even a pair of requests within rate limits can break a credit limit if transactions are flawed.

## 13. Testing by action sequences and failure points

Business logic tests must verify **final database state**, not just HTTP status codes. The following scenarios are intended for controlled test environments.

### 13.1. Minimal test matrix

| Category | Scenario | Required outcome to verify |
| --- | --- | --- |
| Limit boundary | Amount equals A | Exactly one hold created, A drops to 0 |
| Limit boundary | Amount exceeds A by one unit | No authorization created, R unchanged |
| Input | 0, negative, over-bounds, wrong currency | Rejected, no movements generated |
| Authorization | Tenant A user uses tenant B order or account | Cannot read or modify out-of-scope objects |
| Price/approval | Edit order after approval | Old decision cannot apply to new version |
| Retry | Same key and payload sent multiple times | Only one hold, same operation result |
| Key conflict | Same key, changed order or version | Conflict, does not leak other payload's result |
| Business duplicate | Two keys for the same obligation | At most one active hold |
| Concurrency | Two 20M orders when A = 30M | At most one succeeds, total exposure never exceeds L |
| Capture | Hold 20M, capture 15M | D increases 15, R decreases 20, released = 5 |
| Duplicate capture | Capture same obligation with a different key | Does not increase D a second time |
| Expiration | Expiration job has not run, past expiresAt | Capture still rejected |
| Race | Concurrent capture and expire | One terminal state wins; money changes only once |
| Race | Lower credit limit concurrently with authorize | Never produces D + R > L in the model |
| Fault | Error between increasing R and inserting authorization | Full rollback, no orphaned hold |
| Fault | Committed, then response lost | Retry retrieves same result, creates no new hold |
| Fault | Worker republishes outbox after crash | Can redeliver, but receiver applies no duplicate |
| Integration | Timeout followed by late success webhook | Verify outcome; neither re-authorize nor wrongly release |

For race conditions, use multiple real database transactions/connections and a barrier so two requests start together. Tests using only mock repositories cannot prove locking or unique constraint behavior.

### 13.2. Assertions after every scenario

~~~text
outstanding >= 0
reserved >= 0
outstanding + reserved <= limit
reserved == sum(authorization.remaining)
authorization.amount == captured + released + remaining
no two HELD rows for the same obligation
no two capture receipts for the same obligation
no movements across tenants
~~~

When comparing aggregates and details, read on a consistent snapshot or in a quiescent state to avoid false discrepancies from reading at two different points in time.

You can generate sequences of authorize, retry, capture, cancel, and expire to uncover unexpected operation orderings. Every step must check invariants, especially around commits and expirations.

## 14. Auditing, reconciliation, and operations

Each decision should record enough data to answer "who permitted which obligation to use how much credit under what conditions":

- Tenant, account, order, obligation, authorization, and operation IDs.
- Principal or service identity; maker/approver relationship if applicable.
- Amount, currency, pricing version, policy version, and approval reference.
- Before/after state, movement type, decision time, and expiration time.
- Result code, internal rejection reason, correlation ID, and provider reference if any.

Never log OTPs, credentials, full card data, or secret tokens. Client messages should suffice for handling such as re-approval or retry; risk and credit limit details should go only to principals authorized to view them.

Monitor for signals:

- Holds that are expired yet still unreleased.
- R diverging from sum of remaining, or captured obligations still showing HELD.
- Rising key conflict rates, multiple keys per obligation, repeated blocked captures.
- Lock wait times, transaction retry counts, and unresolved external attempts.
- Unusual hold-then-cancel patterns or excessive incomplete orders by the same buyer.

Reconciliation detects issues; it does not replace proper transactions. When discrepancies appear, never blindly restore limits from a single read. Identify the authoritative source, link movements, and execute an audited adjustment.

If the account table stores aggregates while a movement ledger is the source of truth, explicitly define how balances are rebuilt and how discrepancies are resolved. Never treat scattered application logs as a monetary ledger capable of accurate reconstruction.

## 15. Design completion criteria

A credit authorization flow can be considered thoroughly reviewed when it clearly answers:

1. Which obligation identifier prevents a transaction from being re-executed under a different key?
2. Which authoritative sources provide amount, currency, account, and order version?
3. On what basis is the caller allowed to act on each involved object?
4. Is approval bound to executed data and re-evaluated when data changes?
5. Where is D + R <= L enforced across concurrent requests and multiple instances?
6. How do capture, cancel, and expire contend so money changes only once?
7. How does a retry after timeout retrieve the already-committed decision?
8. Does an unknown provider state retain exposure until verified?
9. How are limit-change permission, authorize permission, and capture permission separated?
10. Can balances, authorizations, and movements be reconciled to explain every amount?

The core of credit authorization is a scoped, time-bounded decision executed atomically on authoritative data. That decision only protects business rules when it cannot be stretched to other objects, reused for other obligations, or applied multiple times through races and retries.
