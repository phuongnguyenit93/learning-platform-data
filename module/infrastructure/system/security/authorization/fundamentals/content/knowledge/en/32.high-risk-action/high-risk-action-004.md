# Transaction amount — Authorizing High-Risk Actions by Transaction Amount

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions must evaluate **principal, action, resource, and context**; authentication does not automatically grant permission. RBAC, ABAC, object-level permissions, and tenant-level permissions must be enforced on the server. In the **High-risk action** chapter, **Transaction amount** is a risk attribute: the same action—such as transferring funds, issuing a refund, or approving a payment—may be permitted or denied depending on **amount, currency, recipient, limits, transaction history, and approvals**.

After this lesson, learners can:

1. Distinguish **transaction amount authorization** from input syntax validation, authentication, and balance checks.
2. Design **per-transaction, rolling-window/daily, per-beneficiary, per-account, tenant, budget, cumulative exposure**, and risk-based tier limits.
3. Use canonical amounts with **integer minor units/decimal, currency, scale, FX quote, fee/tax, gross/net**, avoiding floats and unit confusion.
4. Apply **RBAC + ABAC + step-up MFA + Separation of Duties + two-person approval**, binding approvals to the exact approved transaction.
5. Defend against **split transactions, concurrent requests, TOCTOU, duplicate retries, stale limits, forged amounts/tenants, and confused deputy**.
6. Practice **TypeScript, PostgreSQL, PEP/PDP/PIP/PAP, audit/outbox**, negative tests, scenarios, and checklists.

## 1. Why is transaction amount an authorization attribute?

Suppose employee An holds the **payment_operator** role in tenant north:

~~~text
Principal: user:an
Action: payment.execute
Resource: payment:pay-81
Context:
  tenant = north
  amountMinor = 5000000
  currency = VND
  beneficiary = supplier-81
  deviceMfaFresh = true
  approvals = pending

Decision: DENY until mandatory approval exists.
~~~

**5,000,000 VND** here is purely an example, not a recommended threshold. Enterprises must establish their own thresholds based on authority, risk, domain, currency, and active policies.

The same user An may be permitted to **create a draft** yet forbidden to **execute or approve**. Therefore, an explicit action catalog is needed:

~~~text
payment.draft.create
payment.draft.update
payment.submit
payment.approve
payment.execute
payment.cancel
payment.refund
payment.limit.override
~~~

A single **canTransfer** permission usually fails to distinguish responsibilities and consequences sufficiently.

### 1.1. Authentication differs from amount-based authorization

A valid login token only indicates that the user has authenticated under the active mechanism. It does not grant permission for arbitrary amounts.

~~~text
Authenticated as finance operator
  != permission to transfer unlimited money
  != permission to approve own payment
  != permission to bypass tenant/account budgets
  != permission to edit amount after approval
~~~

**Transaction amount is a resource/action/context attribute in ABAC**, combined with roles, source account, beneficiary, tenant, risk tier, approvals, MFA, quotas, and current state.

### 1.2. Layers of defense

| Layer | Question |
| --- | --- |
| Authentication | Who is calling, and is the session/token valid? |
| Route/action | Is `payment.execute` granted or only `payment.draft.create`? |
| Object and tenant | Is access permitted to this specific payment, account, and tenant? |
| Amount | Is the amount within actor/tenant/account/risk policy thresholds? |
| Approval/step-up | Are fresh MFA and independent approvers present, bound to exact transaction facts? |
| Business rules | Are beneficiary, balance, budget, transaction type, and state valid? |
| Consistency | At commit time, are limits and version still valid? |
| Audit | Who created, edited, approved, executed, with what exact amount and outcome? |

**An API returning HTTP 200 or the UI showing Approved does not prove all these layers were checked properly.**

### 1.3. Applicable actions

- Transfers, payouts, refunds, withdrawals.
- Creating/approving payment orders or disbursements.
- Raising credit limits, altering spending caps, or transferring budgets.
- Authorizing large discounts, price/invoice adjustments, write-offs.
- Batch payments and multi-vendor disbursements.
- Executing payments via service accounts/async workers on a user's behalf.
- Partial refunds, chargebacks, and changing beneficiaries.

Depending on the business, each action has its own thresholds and approval requirements.

## 2. Canonical amount model before permission checks

A monetary amount is only meaningful alongside **currency, scale, direction, and value kind**.

~~~json
{
  "amountMinor": 125000,
  "currency": "USD",
  "kind": "supplier_payout",
  "direction": "outgoing",
  "tenantId": "north",
  "sourceAccountId": "acc-81",
  "beneficiaryId": "supplier-17",
  "pricingVersion": "quote-v9"
}
~~~

If USD uses exponent 2, **125000 minor units = 1,250.00 USD**. Some currencies use different exponents; never assume every currency has two decimal places.

### 2.1. Required accompanying attributes for an amount

| Attribute | Example | Why it is needed |
| --- | --- | --- |
| amountMinor | 125000 | Exact integer instead of float |
| currency | USD | Thresholds are meaningless without units |
| scale | 2 | Converts decimal input to minor units |
| amountKind | gross/net/totalDebit | Determines which value to compare against limits |
| direction | outgoing | Risk policies may depend on money flow direction |
| transactionType | refund/payout/transfer | Distinct action semantics |
| sourceAccount | acc-81 | Ownership of funding source |
| beneficiary | supplier-17 | Allowlist, payee-change controls |
| tenantId | north | Policy and budget scope |
| FX quote | quote-v9 | Exchange rate with version/expiry |
| valuation time | execution time | Daily/rolling limits require a time source |

**Never compare amount=1000 against limit=1000 if one side is USD minor units and the other is VND.**

### 2.2. Avoid binary floating point in monetary logic

~~~typescript
// WRONG when used as exact settlement arithmetic:
const value = 0.1 + 0.2;
if (value <= amountLimit) {
  // May be affected by floating-point representation error.
}
~~~

Prefer **integer minor units** once currency and scale are verified, or exact decimal arithmetic with explicit rounding/quantization rules. Validate against overflow, out-of-range inputs, negative numbers, zero, NaN, Infinity, scientific notation, locale quirks, and ambiguous strings.

Some digital assets or financial products have custom scales; use authoritative product metadata rather than assuming ISO exponents for everything.

### 2.3. Currency and FX: exchange rates must come from an authoritative source

Wrong:

~~~text
User limit = 1000 USD
Request = 1000 VND
Compare raw amount values -> invalid.
~~~

Correct in principle:

1. Identify the **currency used for limit evaluation**.
2. Obtain the **FX rate/quote** from a trusted source; include version, timestamp, and expiration.
3. Convert the amount using exact arithmetic and the defined rounding policy.
4. Bind **amount, currency, FX quote, fee/tax, and beneficiary** to the payment.
5. If the quote expires or facts change in a way that alters the tier/limit, **reauthorize**.
6. Never trust client-supplied fxRate, baseAmount, or riskTier.

For example, if the principal amount is **995 USD** and the fee is **20 USD**, and the policy checks **total debit**, then the risk evaluation must assess **1,015 USD**, not just 995 USD.

### 2.4. Negative amounts, zero, and refunds

A buggy check:

~~~typescript
// WRONG: large negative values can pass this check.
if (amountMinor <= limitMinor) approve();
~~~

Use **positive amounts** with separate transfer/refund actions; define signs, direction, and business transitions explicitly. Transfers typically require amount **> 0** and within range; refunds must not be represented by clients sending negative amounts to bypass transfer policies.

### 2.5. Never trust client-asserted amounts or risk tiers

~~~json
{
  "amount": "1000000",
  "currency": "VND",
  "amountMinor": 1,
  "riskTier": "low",
  "approved": true
}
~~~

The server must maintain a **canonical source of truth**. If the amount originates from an invoice/order, the backend retrieves it from the protected computed record; if entered as a decimal, the backend parses/normalizes it under an allowed currency. **approved, tier, fee, and base amount** must never be trusted from the client.

## 3. Multiple types of transaction limits

### 3.1. Limits to distinguish

| Limit | Question | Illustrative example |
| --- | --- | --- |
| Per-transaction | Maximum per disbursement order? | <= 2,000,000 VND |
| Calendar-day | Total spent within the policy day? | <= 10,000,000 VND |
| Rolling 24h | Total over the last 24 hours? | <= 15,000,000 VND |
| Per-beneficiary | Total to the same recipient? | <= 3,000,000 VND/day |
| Per-account | Maximum outgoing from source account? | <= 20,000,000 VND |
| Per-tenant | Total outgoing for the organization? | <= 100,000,000 VND/day |
| Project budget | Remaining budget for the project? | 8,000,000 VND |
| Velocity | Too many orders in a short period? | > 10 orders/5 minutes |
| Cumulative exposure | Total pending + reserved + executed? | Must not exceed quota |
| Risk tier | Amount + payee + device + context | High tier requires dual approval |
| Contract/provider limit | Bank/contractual constraints | Cannot be self-overridden |

**Numbers are for study purposes only**, not universal recommended caps.

### 3.2. Effective permission may require every condition

~~~text
authenticatedAndActive(actor)
AND roleAllows(actor, payment.execute)
AND actorCanAccessAccountAndTenant(actor, transaction)
AND transactionAmountWithinPersonalLimit
AND transactionAmountWithinTenantAndAccountLimit
AND cumulativeAmountWithReservationsWithinWindow
AND availableBudgetSufficient
AND requiredApprovalsSatisfied
AND stepUpMfaFresh
AND beneficiaryAllowed
AND noMandatoryDeny
~~~

A high personal limit does not override a tenant limit; a finance admin role does not override a fraud hold or independent approval requirement. A system may apply separate controlled risk-override logic.

### 3.3. Calendar day and rolling windows are not the same

A **calendar day** may follow UTC or the tenant's timezone. A **rolling 24h** window always evaluates a sliding interval. Transferring 9 million at 23:59 and 9 million at 00:01 may not violate two separate calendar-day limits, yet it can violate a rolling 24h limit.

Policy must specify:

- Timezone and DST handling.
- Whether created, submitted, approved, executed, or settled time is used.
- How pending, reserved, failed, reversed, and refunded transactions count toward limits.
- Backdated events and clock source (server clock, never trust client time).
- When windows open/close and when reserved/cancelled amounts are released.

### 3.4. Scope keys must be explicit

~~~text
(scopeType, scopeId, currency, limitType, window)
= (USER, user-an, VND, DAILY_OUTGOING, 2026-11-28)
= (TENANT, north, VND, DAILY_OUTGOING, 2026-11-28)
= (ACCOUNT, acc-81, VND, DAILY_OUTGOING, 2026-11-28)
~~~

A service principal processing for multiple tenants must not bypass tenant/account/user limits. The backend must bind scopes from trusted actor and resource metadata.

### 3.5. Pending and reserved amounts prevent concurrent limit bypass

Counting only **settled** transactions allows 20 pending transactions to read the same stale usage and exceed the limit.

~~~text
remainingLimit =
  configuredLimit
  - settledAmountThatCounts
  - activeReservedAmountThatCounts
  + eligibleReleasedAmount
~~~

Policies for pending/failed/cancelled/refunded states must be explicit, idempotent, and audited. Never release quota twice when the same payment is cancelled/retried multiple times.

## 4. Amount tiering and approval requirements

A high-risk policy may use multiple tiers. **Purely illustrative** example for outgoing VND transactions:

| Canonical value | Illustrative conditions |
| --- | --- |
| 0 < amount <= 1,000,000 VND | Operator role, object/tenant permission, window limit |
| 1,000,000 < amount <= 10,000,000 VND | Step-up MFA and one independent reviewer |
| 10,000,000 < amount <= 100,000,000 VND | Two qualified reviewers, risk review, and budget |
| amount > 100,000,000 VND | Governance escalation, not automatically permitted |

These levels are for educational illustration only, not recommended thresholds. Production tiers must be versioned by **currency, amountKind, transaction type, environment, tenant, and policy**.

### 4.1. Risk tiers computed on the server

~~~text
tier = classify(
  action,
  canonicalAmount,
  currency,
  direction,
  beneficiaryRisk,
  tenantAndActorLimits,
  aggregateExposure,
  verifiedContext
)
~~~

Do not trust client-sent data such as:

~~~json
{"riskTier":"low","requiresApproval":false}
~~~

When the amount, account, or payee changes, the backend must recompute the tier and handle approvals/limit reservations per policy.

### 4.2. Do not use admin roles to bypass all limits

The **payment.approve** permission does not imply **payment.execute**; **tenant_admin** is not implicitly permitted to approve over-threshold transactions.

Separate actions:

~~~text
payment.draft.create
payment.submit
payment.approve.tier1
payment.approve.tier2
payment.execute
payment.limit.change.request
payment.limit.change.approve
payment.limit.change.apply
~~~

Even when a role permits the action, you must still evaluate **tenant/account/object, amount, risk/SoD, approvals, and mandatory DENY**. Avoid a single **isAdmin=true** flag bypassing all limits.

### 4.3. Step-up MFA and freshness

High-risk amounts may require:

- An MFA method/assurance level suitable for the business operation.
- An MFA challenge close to execution time per policy.
- Binding the challenge to **principal + transaction intent**, not merely an old boolean.
- Checking for revoked sessions/devices, expired step-up, or token replay.
- Not reusing one completed challenge across multiple transactions if the workflow requires per-transaction confirmation.
- Still checking role/tenant/object/approval after MFA.

**Completed MFA is an additional condition, not permission over someone else's resource.**

### 4.4. Transaction confirmation must bind content

For certain high-value flows, users/reviewers should explicitly confirm:

~~~text
paymentId and paymentVersion
sourceAccount
beneficiaryAccount/reference
amountMinor + currency
fee/totalDebit when risk depends on it
transactionType + purpose
nonce/challenge + expiry
~~~

If the system only displays "Do you agree?" while the amount or payee can change underneath, users can be tricked into confirming the wrong transaction.

A digest/signature helps bind **canonical transaction intent**, yet the application must still ensure canonical serialization, trusted issuance, verification, replay protection, and final authorization.

### 4.5. Reviewers also have amount limits

A **finance_checker** role may approve up to tier 1 but not tier 2. Wrong:

~~~typescript
// WRONG: generic permission fails to check amount/tenant.
if (reviewer.permissions.includes("payment.approve")) {
  markApproved();
}
~~~

You must check the reviewer's **eligible tier, tenant, object, approval authority, conflict of interest, and policy status**. Roles from another tenant do not apply automatically.

## 5. Separation of Duties and maker–checker

High-risk transactions commonly use a **maker–checker/four-eyes** workflow.

~~~mermaid
flowchart TD
    A["Maker creates draft"] --> B["Server computes canonical amount and risk"]
    B --> C["Submit and reserve applicable limit"]
    C --> D{"Independent approval required?"}
    D -->|"No"| E["Final execute authorization"]
    D -->|"Yes"| F["Eligible checker reviews exact intent"]
    F --> G{"Checker grant + SoD + version valid?"}
    G -->|"No"| H["DENY / request reapproval"]
    G -->|"Yes"| I["Store approval bound to intent"]
    I --> J{"All mandatory approvals present?"}
    J -->|"Not yet"| F
    J -->|"Yes"| E
    E --> K["Atomic execution + audit + outbox"]
~~~

### 5.1. SoD is not merely two logins

- Maker and reviewer must be **two independent principals** if policy requires it.
- Reviewer must have matching role, tenant, tier, and action permissions.
- Prohibit self-approval through **a second account, delegated account, service identity, or impersonation** if banned by policy.
- Two approval records from the same principal do not constitute two independent people.
- Approvals have expiry, scope, version, and revocation status.
- Final execution still requires permission, budget, and risk checks.
- Editing amount, currency, source account, or beneficiary requires re-approval per policy.

### 5.2. Explicit deny on self-approval

~~~text
if makerPrincipalId == approverPrincipalId
   and requiresIndependentReviewer:
    DENY
~~~

Do not compare only email/displayName or client-supplied `approvedBy`. When one individual holds multiple accounts, the organization may require identity linking and conflict-of-interest rules.

### 5.3. Impersonation and delegated approval

Support actors impersonating users solely for UI assistance may be restricted to read-only. Never treat the impersonated user ID as a real approver.

When a workflow supports legitimate delegated approval, preserve:

- Real actor and delegated subject.
- Approval/tenant/action/tier scope.
- Expiry, issuer, provenance, and audit.
- Active SoD constraints.

### 5.4. Revoking reviewer roles and stale approvals

A previously valid reviewer may have their role revoked before execution. Policy must define whether old approvals remain usable and for how long.

For high-risk actions, consider **revalidation at execute**, approval expiry, reviewer eligibility, user offboarding, risk state, and emergency revocation; audits must never erase history.

## 6. Binding approvals strictly to amount and transaction version

A severe flaw:

~~~text
t0: Payment pay-81 = 1,000,000 VND, beneficiary A.
t1: Checker approves.
t2: Maker changes to 100,000,000 VND, beneficiary B.
t3: Executor checks only approved=true.
=> Executes a transaction nobody approved.
~~~

### 6.1. Illustrative approval record

~~~json
{
  "approvalId": "appr-81",
  "paymentId": "pay-81",
  "paymentVersion": 7,
  "intentDigest": "sha256:canonical-v1-example",
  "approverPrincipalId": "user:checker-17",
  "tenantId": "north",
  "approvalTier": "TIER_2",
  "approvedAmountMinor": "10000000",
  "approvedCurrency": "VND",
  "approvedBeneficiaryId": "supplier-31",
  "status": "APPROVED",
  "approvedAt": "2026-11-28T10:45:00Z",
  "expiresAt": "2026-11-28T11:15:00Z"
}
~~~

IDs/timestamps/digest are purely examples. **Intent digest** must be computed by the server over a versioned canonical encoding with domain separation and complete fields; never accept a client-supplied hash as authorization evidence.

### 6.2. Facts an approval must bind

| Attribute | Reason |
| --- | --- |
| paymentId + version | Cannot be used for another transaction/version |
| amountMinor + currency | Prevents altering amount/unit |
| sourceAccount | Prevents changing funding source |
| beneficiary/account | Prevents swapping recipient |
| fee/gross/totalDebit | Prevents hidden exposure increases |
| transactionType | Prevents turning payout into refund/adjustment |
| tenant + project | Prevents cross-tenant approval reuse |
| riskTier + policyVersion | Clarifies conditions evaluated |
| approver real identity | SoD, auditing, and revocation |
| expiry + revoke state | Prevents indefinite reuse of old approvals |
| quote/rate version | Multi-currency requires accurate revaluation |

### 6.3. Do not check only new amount <= old amount

Lowering from 1 million to 900,000 while switching the payee to a high-risk account **still requires reauthorization**. Policy must evaluate the **entire transaction intent**.

If non-sensitive fields like internal memos are editable, allowlist fields that do not invalidate approvals and audit all edits clearly.

### 6.4. Final execution checks

~~~text
Load canonical payment from trusted database
Verify effective executor permission
Verify tenant/account/beneficiary and currency
Recompute amount/risk/limits
Verify approvals match current version/digest
Check independent eligible approvers and expiry
Check MFA/step-up and mandatory denies
Atomically reserve/consume applicable limits
Commit one authorized state transition
Emit audit + outbox after durable transaction
~~~

An approval that mismatches version/intent **must never be silently patched to match**; send it back to the re-approval workflow.

## 7. Preventing split transactions (structuring)

Suppose the single-transfer tier requires no checker below **1,000,000 VND** (illustrative). An attacker submits multiple transactions:

~~~text
900,000
900,000
900,000
900,000
... to the same beneficiary
~~~

Each order falls below the threshold, yet the total far exceeds it. **Per-transaction limits are necessary but insufficient.**

### 7.1. Aggregation dimensions to evaluate

- Totals by actor, tenant, source account.
- Totals by beneficiary/payee group.
- Rolling 5-minute, 1-hour, 24-hour, monthly windows.
- Transaction count/velocity even when each order is small.
- Same order, invoice, contract, or project purpose.
- Same service principal, session/device where policy/privacy permits.
- Related pending/approved/reserved payments.
- Batch totals, not just individual item checks.
- Across multiple currencies, valuation from a trusted FX source with proper rounding.

Do not treat every sequence of small transactions as fraud; detection requires false-positive review, yet must never auto-allow solely because each item is below the single-tier cap.

### 7.2. Batch APIs and aggregate amounts

~~~json
{
  "payments": [
    {"id":"a","amountMinor":900000,"currency":"VND"},
    {"id":"b","amountMinor":900000,"currency":"VND"}
  ]
}
~~~

Policy must evaluate:

~~~text
Each item action/object permission
AND batch total authorization and approvals
AND tenant/account/beneficiary aggregate limits
AND budget and pending exposure
AND atomic reservation or explicit partial-success semantics
~~~

Never check only the first item and infer that the entire batch is PERMITTED. Multi-currency batches require a base currency policy, quotes, and valuation time.

### 7.3. Race conditions in concurrent transactions

~~~text
remaining daily limit = 1,000,000 VND

Request A sees remaining=1,000,000; wants 700,000.
Request B sees remaining=1,000,000; wants 700,000.
Both execute based on stale snapshot.
Total=1,400,000 > limit.
~~~

This is **TOCTOU/concurrent authorization**. You need atomic reservations/counter locks or an equivalent consistency model—not just a SELECT before each UPDATE.

## 8. Preventing silent amount changes across states

A workflow might look like:

~~~text
DRAFT -> SUBMITTED -> PENDING_APPROVAL -> APPROVED
      -> SCHEDULED -> EXECUTING -> EXECUTED/SETTLED
~~~

Every transition must execute server-side and verify **version, canonical amount/currency, beneficiary, approvals, risk/limits, and actor permissions**.

### 8.1. Draft permission does not grant execute

A user with **payment.draft.create** can draft a high-value proposal for review. Saving a draft does not move money; execute requires distinct action permission and high-risk controls.

### 8.2. When amount changes while pending

- Increment `payment.version`.
- Recompute risk tier and limits.
- Invalidate approvals that no longer apply.
- Atomically adjust limit reservations, avoiding incorrect quota holds/releases.
- Audit before/after canonical amounts.
- Never allow clients to write **approvedAmount** or **status=APPROVED** directly.

### 8.3. Scheduled payments

When a transaction is created today and executed next week:

- The actor may have been disabled/revoked.
- The tenant budget may have changed.
- The beneficiary may have been blocked.
- The FX quote may have expired or fees changed.
- Daily limits may already be exhausted.
- Approvals may have been revoked/expired.
- New risk policies may mandate additional review.

Define **authorization at scheduling** and **authorization at execution**, or purpose-built delegated authorization with explicit scope/expiry. Sending **scheduled=true** in the body grants no system authority.

### 8.4. Refunds and reversals

A refund does not mean deleting the original transaction or automatically restoring all quotas. You need explicit limit-release policies, distinct statuses, ledger entries, and traceable adjustments.

~~~text
Payment executed
Refund requested
Refund approved
Refund executed
Ledger and limit effects recorded separately
~~~

Never overwrite the original amount to 0 to "refund" a limit. Guard against double refunds, duplicate releases, and payout/refund loops that distort cumulative exposure.

## 9. PEP/PDP/PIP/PAP in amount-based authorization

~~~mermaid
flowchart TD
    A["Verified client / scheduled job"] --> B["Load canonical payment and real tenant"]
    B --> C["PEP asks PDP: principal, action, amount, context"]
    C --> D{"Explicit PERMIT?"}
    D -->|"DENY / NOT_APPLICABLE / INDETERMINATE"| X["Fail closed: no money movement"]
    D -->|"PERMIT"| E["Validate approvals, MFA, risk, budget"]
    E --> F["Atomic reserve limits and execute transition"]
    F --> G{"Commit succeeds?"}
    G -->|"No"| X
    G -->|"Yes"| H["Ledger, audit, idempotency and outbox"]
    H --> I["External payment workflow / reconciliation"]
~~~

| Component | Responsibility |
| --- | --- |
| **PEP** | Blocks protected actions unless PERMIT and obligations are satisfied |
| **PDP** | Combines RBAC, ABAC, amount tiers, limits, SoD, tenant, and deny rules |
| **PIP** | Canonical payment amount, source account, roles, quota ledger, MFA, risk |
| **PAP** | Manages roles, thresholds, limit changes, approval workflows, policy versions |
| **Database/ledger** | Holds transaction state, atomic reservations, idempotency |
| **Provider** | Executes external payment per approved intent, returns outcome |
| **Audit/outbox** | Records decisions, execution, downstream delivery, and reconciliation |

### 9.1. Clients cannot self-declare evaluated permissions

~~~http
POST /payments/pay-81/execute
X-Authorization-Checked: true
X-Approved-Amount: 1000000
X-Role: finance_admin
~~~

The backend must ignore spoofable headers as evidence. **Authenticated principal, approved intent, tenant, beneficiary, amount, and version** must come from trusted sources.

### 9.2. Actions are defined by the server

Route **POST /payments/pay-81/execute** maps to **payment.execute**, never overridden by `action=read` from the body. The same business action across REST, GraphQL, gRPC, batch, internal admin tools, and async workers must enforce equivalent amount/SoD constraints.

### 9.3. Checking multiple affected resources

A payment may require permissions across:

~~~text
payment.execute on payment-81
AND account.debit on source-account
AND beneficiary.pay on destination
AND actor/tenant/account amount limits
AND required approval and step-up
AND no risk/mandatory DENY
~~~

This is an example of action decomposition, not a rigid template for every product.

### 9.4. Service principals do not replace user permissions

A worker with technical bank-connectivity credentials does not prove a user was authorized. Jobs must bind **verified actor, account, tenant, amount, currency, beneficiary, and approval version**. Workers reauthorize at runtime or rely on explicitly scoped/expiring delegated authorization. **Receiving a queue message is not proof of a valid payment.**

## 10. State machine: approval and execution are distinct

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: maker submits
    SUBMITTED --> PENDING_APPROVAL: review required
    SUBMITTED --> AUTHORIZED: all conditions met
    PENDING_APPROVAL --> AUTHORIZED: eligible independent approvals
    PENDING_APPROVAL --> DRAFT: sensitive edit invalidates approval
    AUTHORIZED --> EXECUTING: final check + atomic reserve
    EXECUTING --> EXECUTED: provider confirms
    EXECUTING --> FAILED: provider confirms failure
    EXECUTING --> UNKNOWN: timeout or ambiguous response
    UNKNOWN --> EXECUTED: reconciliation confirms success
    UNKNOWN --> FAILED: reconciliation confirms failure
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> CANCELLED: cancel
    PENDING_APPROVAL --> CANCELLED: cancel
    AUTHORIZED --> CANCELLED: cancel before dispatch
~~~

**An authorized payment does not mean funds have settled.** Distinguish:

~~~text
authorization = PERMIT or DENY
internal transaction = committed / conflict / rolled back
provider delivery = queued / sent / unknown / accepted
settlement = pending / settled / reversed / failed
~~~

### 10.1. Outbox and external side effects

To avoid sending money before reserving limits:

1. Verify actor/action/payment/amount/tenant/approvals.
2. Atomically reserve applicable limits and mark payment intent `EXECUTING` in the database.
3. Commit payment state alongside idempotency record/outbox.
4. Outbox relay dispatches provider command with a durable idempotency key if supported.
5. Reconcile provider outcomes; consume or release reservations per state policy.

**A database commit and an external bank transaction do not automatically form one atomic transaction.** Timeouts can yield `UNKNOWN`; never assume failure and fire a brand-new transfer order.

### 10.2. Permission at execute

A payment approved at t0 may lose authorization by t1: user revoked, beneficiary blocked, quote expired, daily limit exhausted, or approval expired. Final execution checks must observe **current trusted state** under the consistency contract.

## 11. TOCTOU and concurrent limit checks

### 11.1. Race condition when checking amount before writing

~~~text
Daily cap = 6,000,000 VND
Already reserved/settled = 5,000,000 VND

Request A wants 800,000; reads 5,000,000.
Request B wants 800,000; reads 5,000,000.

Both see space, both commit.
Actual total becomes 6,600,000 VND, over cap.
~~~

Anti-pattern:

~~~typescript
// WRONG: check and mutation are not serialized.
const used = await db.sumToday(userId);
if (used + requestAmount <= dailyCap) {
  await db.insertExecutablePayment(payment);
}
~~~

### 11.2. Atomic reservation by bucket

~~~sql
-- $1 scope type; $2 scope id; $3 period key;
-- $4 positive amount in correct currency minor units.
UPDATE limit_buckets
SET reserved_minor = reserved_minor + $4,
    revision = revision + 1
WHERE scope_type = $1
  AND scope_id = $2
  AND period_key = $3
  AND currency = 'VND'
  AND active = TRUE
  AND $4 > 0
  AND settled_minor >= 0
  AND reserved_minor >= 0
  AND configured_limit_minor >= settled_minor
  AND $4 <= configured_limit_minor - settled_minor - reserved_minor
RETURNING revision, reserved_minor, settled_minor;
~~~

A conditional UPDATE on the same row creates a locked contention point per DB semantics, yet still requires:

- Buckets created safely via unique key/upsert if missing.
- Atomically reserving **all required scopes**: actor, account, tenant, beneficiary, budget.
- Locking buckets in a deterministic order to avoid deadlocks; rolling back all if one bucket fails.
- Tracking active reserved/settled/released amounts idempotently.
- Separate rolling-window models if simple day buckets cannot represent sliding windows accurately.
- Checking currency, time source, and policy version.
- Never dispatching external payment commands before the reservation transaction commits.

### 11.3. SERIALIZABLE does not fix broken boundaries

Serializable isolation can catch many anomalies, yet the application must use proper transactions and bounded retries on serialization failures. If SELECT occurs outside the transaction or bank APIs are called before DB commit, serializable isolation cannot recall money already sent.

Redis/in-memory counters can help for velocity metrics, but **do not guarantee atomic reservation across Redis, the payment DB, and the provider**. High-risk actions require sound consistency and reconciliation architecture.

### 11.4. TOCTOU when payment intent changes

~~~text
t0 pay-81 version 7 amount 5m, checker approves.
t1 executor sees approval version 7, PDP PERMIT.
t2 another request changes amount to 50m/version 8.
t3 executor updates payment by ID only.
~~~

The final mutation must bind **payment ID + state + version + amount/currency/beneficiary/digest** or lock the row and perform equivalent checks. On mismatch, **conflict/reapprove**, never execute under the stale approval.

### 11.5. Policy freshness outside the database

Even a conditional UPDATE on `payment.version` does not automatically detect:

- Actor role just revoked in an external IAM.
- Beneficiary blocked by a fraud system.
- Updated risk score or limit policy.
- Revoked MFA/delegation.
- Quota changes in a ledger outside the transaction.

Define freshness SLAs, policy revisions/authz epochs, near-commit checks, or shared transactional state. **One PDP check does not guarantee permissions remain immutable afterward.**

## 12. Idempotency: retries do not transfer money twice

An HTTP timeout can arrive **after the database or provider has accepted the order**. If a client/worker retries without idempotency, the same payment may transfer funds twice.

### 12.1. Idempotency key bound to immutable intent

~~~http
POST /payments/pay-81/execute
Authorization: Bearer <verified-token>
Idempotency-Key: req-key-81
~~~

The server must validate the key alongside **tenant, actor/action, payment ID, version, canonical amount/currency/beneficiary**, storing a server-computed request fingerprint:

- Same key + same authorized intent: return recorded outcome or current state per disclosure policy.
- Same key + different amount/payee/currency: conflict; do not dispatch a new transfer.
- Key from another actor/tenant: never read the prior user's payment outcome.
- Request in-flight: do not run a second time; return in-progress/wait per contract.
- UNKNOWN outcome: use reconciliation or provider idempotency key; never assume money was not sent.
- Never use the key as authorization evidence.

### 12.2. Unique constraints and external providers

~~~sql
CREATE UNIQUE INDEX uq_payment_execution_intent
ON payment_executions(payment_id, payment_version);
~~~

A payment/version that already has an execution intent must not create another just due to timeouts. If the provider supports idempotency, persist and **reuse the same provider key across all retries**. API idempotency and provider idempotency are two distinct layers; both must be addressed.

**Exactly-once side effects across the payment DB and bank are not automatically guaranteed** by database transactions alone.

## 13. Modifying limits is also a high-risk action

An attacker does not need to bypass a limit if they can raise the limit from 1 million to 100 million themselves. Separate:

~~~text
limit.read
limit.change.request
limit.change.review
limit.change.apply
limit.change.revoke
limit.override.emergency
~~~

Policies must evaluate:

- Who requests, who reviews, who applies; are conflicts of interest and SoD enforced?
- Does the new limit exceed contractual/legal/provider ceilings?
- Are tenant/account/user scope and currency correct?
- Are step-up MFA and approvals required based on the increase magnitude?
- Do overrides have expiry, justification, audit, alerts, and post-use review?
- How are pending/approved/scheduled payments reauthorized?
- Are policy changes and limit caches rolled out and reconciled properly?

Never let a `finance_operator` role set **maxTransferAmount** or elevate privileges via request body/headers.

### 13.1. Break-glass is not arbitrary bypass

An emergency exception should capture:

~~~text
realActorPrincipalId
approved incident/business reason
tenant + account + payment action
maximum amount + currency
required independent reviewer
short validity period
alert/audit + post-use review
~~~

A client-sent **force:true** or **X-Bypass-Limit:true** flag never grants override authority.

### 13.2. Versioning threshold policies

When changing thresholds:

1. Review risk/SoD/impact and approve the new policy.
2. Record policy version whenever PDP/approvals evaluate.
3. Specify whether pending approvals and scheduled payments require re-approval.
4. Roll out/canary, verifying effective limits across services/workers.
5. Verify freshness, cache invalidation, and eventual propagation.
6. Audit who proposed/approved/applied the limit change.
7. Never let new thresholds retroactively validate old approvals for mismatched intents.

## 14. TypeScript: PEP checking amount, approvals, and actor before execute

This is contract-illustrative code, framework-agnostic. In production, adapters must verify tokens, fetch payments, and maintain true database atomicity.

### 14.1. Data types and trusted sources

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedActor = {
  principalId: string;
  activeTenantId: string;
  active: boolean;
  sessionId: string;
};

type CanonicalPayment = {
  id: string;
  tenantId: string;
  version: number;
  state: "DRAFT" | "PENDING_APPROVAL" | "AUTHORIZED" | "EXECUTING";
  sourceAccountId: string;
  beneficiaryId: string;
  amountMinor: bigint;
  totalDebitMinor: bigint;
  currency: "VND" | "USD";
  kind: "PAYOUT" | "TRANSFER";
  intentDigest: string;
};

type PolicyResult =
  | {
      decision: "PERMIT";
      policyVersion: string;
      requiredApprovalCount: number;
      requireStepUp: boolean;
    }
  | { decision: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE" };

type PolicyPermit = Extract<PolicyResult, { decision: "PERMIT" }>;

type ApprovalState = {
  valid: boolean;
  distinctEligibleApproverCount: number;
  boundPaymentVersion: number;
  boundIntentDigest: string;
  expiresAtMs: number;
  includesProhibitedSelfApproval: boolean;
};

interface VerifiedIdentitySource {
  authenticate(): Promise<VerifiedActor | null>;
}

interface TrustedPaymentStore {
  loadCanonical(paymentId: string): Promise<CanonicalPayment | null>;
}

interface TrustedAmountPDP {
  authorizeExecute(input: {
    actor: VerifiedActor;
    action: "payment.execute";
    payment: CanonicalPayment;
  }): Promise<PolicyResult>;
}

interface TrustedApprovalVerifier {
  // Policy=0 approvals => returns valid=true when all other
  // approval obligations are satisfied by the workflow.
  verify(
    payment: CanonicalPayment,
    policy: PolicyPermit
  ): Promise<ApprovalState>;
}

interface TrustedStepUpVerifier {
  isFreshForExactIntent(
    actor: VerifiedActor,
    payment: CanonicalPayment
  ): Promise<boolean>;
}

interface TrustedExecutionStore {
  // Must atomically compare payment ID/tenant/version/intent,
  // check freshness obligations, reserve all limit scopes,
  // and persist execution idempotency + outbox.
  executeIfStillAuthorized(input: {
    actor: VerifiedActor;
    payment: CanonicalPayment;
    policyVersion: string;
    idempotencyKey: string;
  }): Promise<
    | { kind: "accepted"; executionId: string }
    | { kind: "duplicate"; executionId: string }
    | { kind: "conflict" }
    | { kind: "limit_exceeded" }
  >;
}

type ExecuteOutcome =
  | { status: "accepted" | "duplicate"; executionId: string }
  | { status: "unauthenticated" }
  | { status: "forbidden" }
  | { status: "conflict" }
  | { status: "unavailable" };
~~~

Using **bigint** for integer minor units in the example prevents arithmetic errors from JS Numbers exceeding safe integers. When exposing JSON over APIs, convert values to validated decimal strings. Never serialize raw BigInt via `JSON.stringify` without defining a custom representation.

### 14.2. Fail-closed handler

~~~typescript
async function executePaymentWithAmountAuthorization(
  paymentId: string,
  idempotencyKey: string,
  identity: VerifiedIdentitySource,
  payments: TrustedPaymentStore,
  pdp: TrustedAmountPDP,
  approvals: TrustedApprovalVerifier,
  stepUp: TrustedStepUpVerifier,
  execution: TrustedExecutionStore,
  nowMs: () => number
): Promise<ExecuteOutcome> {
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(paymentId) ||
      !/^[A-Za-z0-9_-]{8,128}$/.test(idempotencyKey)) {
    return { status: "forbidden" };
  }

  const actor = await identity.authenticate();
  if (!actor?.active) {
    return { status: "unauthenticated" };
  }

  // Server loads all monetary and beneficiary fields.
  // Client never supplies the amount to execute here.
  const payment = await payments.loadCanonical(paymentId);
  if (!payment || payment.tenantId !== actor.activeTenantId) {
    return { status: "forbidden" };
  }

  if (payment.state !== "AUTHORIZED") {
    return { status: "conflict" };
  }
  if (payment.amountMinor <= 0n ||
      payment.totalDebitMinor < payment.amountMinor) {
    return { status: "forbidden" };
  }

  const policy = await pdp.authorizeExecute({
    actor,
    action: "payment.execute",
    payment
  });
  if (policy.decision === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (policy.decision !== "PERMIT") {
    return { status: "forbidden" };
  }

  const approval = await approvals.verify(payment, policy);
  if (!approval.valid ||
      approval.includesProhibitedSelfApproval ||
      approval.distinctEligibleApproverCount <
        policy.requiredApprovalCount ||
      approval.boundPaymentVersion !== payment.version ||
      approval.boundIntentDigest !== payment.intentDigest ||
      approval.expiresAtMs <= nowMs()) {
    return { status: "forbidden" };
  }

  if (policy.requireStepUp &&
      !(await stepUp.isFreshForExactIntent(actor, payment))) {
    return { status: "forbidden" };
  }

  const result = await execution.executeIfStillAuthorized({
    actor,
    payment,
    policyVersion: policy.policyVersion,
    idempotencyKey
  });

  if (result.kind === "conflict") {
    return { status: "conflict" };
  }
  if (result.kind === "limit_exceeded") {
    return { status: "forbidden" };
  }

  return {
    status: result.kind,
    executionId: result.executionId
  };
}
~~~

### 14.3. Key invariants

- **Identity** verifies the actor without using client-provided `userId`.
- **Payment amount/currency/beneficiary/tenant** come from canonical database state.
- **Execute action** is checked separately; draft permission is insufficient.
- **PDP** evaluates per-payment, per-window, tenant, role, tier, purpose, and mandatory denies.
- **Approvals** match current intent digest and version, eligible reviewers, and no prohibited self-approval.
- **MFA** must be fresh and bind to the exact transaction when required.
- **Execution store** must atomically check/consume limits and idempotency.
- Without a valid PERMIT, **no money is sent and no execution intent is committed**.
- Status `accepted` only means **execution intent accepted per contract**, not settlement guaranteed.

### 14.4. Production additions required

1. **Exception handling:** PDP, approval store, and DB can throw. Global handlers must fail closed; never catch and PERMIT.
2. **Role hierarchy/SoD:** Approval verifiers must check real reviewer identity, eligibility, multi-identity conflicts, and policy version.
3. **Currency/FX:** `CanonicalPayment` only supports two currencies for the lesson; real systems use a currency exponent registry, rounding, and FX quotes/versions.
4. **Risk/amount:** `TrustedAmountPDP` must compute risk tiers from trusted attributes, never client `riskTier`.
5. **Freshness:** The service must decide how to check role revocations, MFA/sessions, beneficiary risk, and policy changes near commit time.
6. **Limits:** `ExecutionStore` must reserve **all relevant scopes**, not just the actor bucket.
7. **Conflicts:** `Payment.version`, amount, currency, source account, and beneficiary must remain invariant inside the execution transaction.
8. **Duplicates:** Duplicate results may only be read if the actor has permission under the disclosure contract.
9. **Payment provider:** Never call the provider directly before committing execution intent/limit reservations.
10. **Audit:** Needs `requestId`, actor, action, tenant/payment reference, canonical monetary values, policy version, approvals, and outcome; illustrative code omits the audit adapter.
11. **Privacy:** Never put raw banking credentials, private data, or access tokens in errors/audit logs.
12. **Scheduled service:** Flows without a user actor must authorize under a distinct **system purpose/delegation**, never fabricating a principal.
13. **Conflicts/errors:** Bad input typically returns 400, missing/hidden 404, forbidden 403, dependency unavailable 503 per disclosure contract; code uses abstract outcomes to focus on security.
14. **Unknown outcome:** Never automatically retry a payment as a new transaction when the provider times out.
15. **Distributed consistency:** If policies/limit ledgers reside outside the same database, protocols must address stale allows and partial reservations; types/interfaces alone do not guarantee that.

## 15. PostgreSQL: amount, approvals, and limits must stay consistent

A logical schema:

~~~text
payments(
  id, tenant_id, maker_id, source_account_id, beneficiary_id,
  amount_minor, total_debit_minor, currency, kind,
  state, version, intent_digest, policy_version
)
payment_approvals(
  id, payment_id, bound_version, bound_intent_digest,
  approved_amount_minor, approved_currency,
  approver_principal_id, approver_tenant_id,
  approval_tier, status, expires_at
)
limit_buckets(
  scope_type, scope_id, currency, limit_kind, period_key,
  limit_minor, reserved_minor, settled_minor, revision
)
limit_reservations(
  execution_id, scope_type, scope_id, currency,
  amount_minor, state
)
payment_executions(
  id, payment_id, payment_version, tenant_id,
  idempotency_scope, idempotency_key, intent_digest, state
)
outbox_events(event_id, aggregate_id, kind, delivery_state)
~~~

This is a **teaching model**, not a complete schema for all payment systems. You will need appropriate money column types (`BIGINT` when range suffices, or `NUMERIC(precision,0)`), foreign keys, row policies, auditing, encryption, and data retention.

### 15.1. Database constraints as defense in depth

~~~sql
ALTER TABLE payments
ADD CONSTRAINT ck_payment_positive
CHECK (amount_minor > 0 AND total_debit_minor >= amount_minor);

ALTER TABLE limit_buckets
ADD CONSTRAINT ck_limit_nonnegative
CHECK (
  limit_minor >= 0
  AND reserved_minor >= 0
  AND settled_minor >= 0
);

CREATE UNIQUE INDEX uq_limit_bucket_scope
ON limit_buckets(
  scope_type, scope_id, currency, limit_kind, period_key
);

CREATE UNIQUE INDEX uq_limit_reservation_scope
ON limit_reservations(
  execution_id, scope_type, scope_id, currency
);

CREATE UNIQUE INDEX uq_payment_execution_version
ON payment_executions(payment_id, payment_version);

CREATE UNIQUE INDEX uq_idempotency_scope_key
ON payment_executions(idempotency_scope, idempotency_key);
~~~

Constraints do not replace authorization. They help detect bad data or write paths bypassing the normal PEP.

### 15.2. Transaction outline: never commit partially

~~~sql
BEGIN;

-- Lock canonical payment in trusted tenant.
SELECT
  id, tenant_id, version, state,
  amount_minor, total_debit_minor, currency,
  source_account_id, beneficiary_id, intent_digest
FROM payments
WHERE id = $1 AND tenant_id = $2
FOR UPDATE;

-- Verify approval version/digest, role/SoD, MFA and policy.
-- Read approval and limit state at suitable consistency level.
-- Never call bank provider while DB transaction is open.

-- Lock ALL required scopes in a deterministic order:
-- USER, TENANT, ACCOUNT, BENEFICIARY, BUDGET...
SELECT scope_type, scope_id, currency,
       limit_kind, period_key, limit_minor,
       reserved_minor, settled_minor
FROM limit_buckets
WHERE (scope_type, scope_id, currency, limit_kind, period_key)
  IN (
    ('USER', $3, $4, 'DAY', $5),
    ('TENANT', $2, $4, 'DAY', $5),
    ('ACCOUNT', $6, $4, 'DAY', $5)
  )
ORDER BY scope_type, scope_id, currency, limit_kind, period_key
FOR UPDATE;

-- Application MUST verify all required buckets exist
-- and every bucket has enough headroom before commit.

UPDATE limit_buckets
SET reserved_minor = reserved_minor + $7,
    revision = revision + 1
WHERE scope_type = 'USER'
  AND scope_id = $3
  AND currency = $4
  AND limit_kind = 'DAY'
  AND period_key = $5
  AND $7 > 0
  AND $7 <= limit_minor - settled_minor - reserved_minor
RETURNING revision;

-- Repeat with bound values for all mandatory scopes.
-- If ANY reservation fails: ROLLBACK entire transaction.

UPDATE payments
SET state = 'EXECUTING', version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND state = 'AUTHORIZED'
  AND version = $8
  AND amount_minor = $7
  AND intent_digest = $9
RETURNING id, version;

-- Insert idempotency execution, reservation records and
-- outbox event; validate every result, then commit once.
COMMIT;
~~~

This is a **pseudo-SQL outline**: it cannot simply be copied and run verbatim because the application must verify row counts, insert execution/reservation/outbox rows, apply all scopes, and roll back on failure. **The amount used for quota ($7)** must match the policy `amountKind` (principal vs totalDebit/exposure); never assume they are identical.

### 15.3. Verifying approvals match the current payment

~~~sql
SELECT a.id, a.approver_principal_id, a.approval_tier
FROM payment_approvals AS a
JOIN payments AS p ON p.id = a.payment_id
WHERE p.id = $1
  AND p.tenant_id = $2
  AND a.status = 'APPROVED'
  AND a.bound_version = p.version
  AND a.bound_intent_digest = p.intent_digest
  AND a.approved_amount_minor = p.amount_minor
  AND a.approved_currency = p.currency
  AND a.expires_at > CURRENT_TIMESTAMP
  AND a.approver_principal_id <> p.maker_id;
~~~

**SQL does not automatically verify** approver role eligibility, conflicts of interest, reviewer revocation, distinct principal count, MFA, or approval policy version. PEP/PDP/approval verifiers must perform full checks.

### 15.4. Races to handle

- Payment/version/beneficiary changed during execution: row lock/conditional update.
- Approval revoked: consistency between approval check and commit.
- Multi-scope limits: atomically reserve all; deterministic lock ordering prevents deadlocks.
- Missing limit bucket: reliable unique key/upsert, never skip a scope.
- Rolling 24h: never substitute a day bucket when a sliding window is required.
- Refund/cancel: release reservation only once via state transition.
- FX quote expired: reject or requote/reapprove.
- Role/MFA/beneficiary blocklist in another datastore: freshness/epoch protocol.
- External bank timeout: reconcile UNKNOWN, never create a new execution.

### 15.5. Limit reservation lifecycle

~~~text
ACTIVE -> RELEASED
ACTIVE -> CONSUMED
RELEASED -> RELEASED is idempotent
CONSUMED -> adjusted only by explicit reversal policy
~~~

A cancel message may be delivered twice; only the first ACTIVE→RELEASED transition may decrement the reserved counter. Never allow **reserved_minor to become negative** on retry.

### 15.6. Database privileges must not be global superuser

Technical privilege separation: Payment API creates/submits, approval service writes approvals after reviewer authz, executor transitions states, policy admin manages limit definitions, and auditor reads metadata. **Never grant a shared root DB role to all services**, as a vulnerability in a low-privilege service would bypass all row/tenant and limit checks in the DB.

## 16. Batches, FX, refunds, and workers all require amount authorization

### 16.1. Batch payments must not inspect only the first item

~~~json
{
  "batchId": "batch-81",
  "items": [
    {"paymentId": "pay-a"},
    {"paymentId": "pay-b"},
    {"paymentId": "pay-c"}
  ]
}
~~~

The backend must resolve **each item** from the trusted store, verify principal/action/resource/tenant, compute the **batch total** under policy valuation, apply per-account/tenant/beneficiary limits, and bind batch approvals to the **exact item set, amounts, currencies, beneficiaries, and versions**. Never use a PERMIT for the first item to export or execute the remaining items.

With **all-or-nothing**, reserve quotas and commit the whole batch or roll back. With **partial success**, each item must have explicit outcome/idempotency/limit release and must never leak metadata of hidden payments.

### 16.2. Multi-currency requires defining amountKind

A VND→USD transfer might involve:

~~~text
sourceDebitMinorVND
beneficiaryCreditMinorUSD
fxQuoteId + rateVersion + quoteExpiry
feesMinorVND
totalDebitMinorVND
riskValuationBaseCurrency
~~~

Thresholds must specify **principal amount, total debit, or equivalent exposure**, fetch rates/quotes from a trusted source, round consistently, and reauthorize if quote/fee changes alter the intent/risk tier.

### 16.3. Scheduled/recurring mandates

A recurring mandate requires **maximum amount, currency, beneficiary, source account, frequency, expiry, tenant, and approval scope**. On each cycle, the worker must check job provenance, current risk/limits, mandate/revocation, amount, and period idempotency.

**Having permission to create a schedule does not mean permission to transfer arbitrary future amounts.** If fixed delegated authorization is used, it must have explicit scope/expiry and rules for when policy changes.

### 16.4. Partial refunds and cumulative amounts

Original payment 1,000,000 VND already refunded 600,000 VND; an additional 500,000 VND refund is invalid.

~~~text
refundableRemaining =
  eligibleOriginalAmount
  - completedRefundAmount
  - activeRefundReservations
~~~

Compute atomically; do not merely check each refund <= original. Verify the **payment.refund** action, matching tenant/original payment, and approved recipient. Quota releases or payment reversals follow separate policies and never delete history.

### 16.5. New recipients can raise risk even if amount decreases

A 900,000 VND payout to an established beneficiary might be low tier, whereas the same amount to a new/flagged payee may require MFA or independent approval. Changing the beneficiary after approval must invalidate/re-evaluate the exact **transaction intent**.

### 16.6. Splitting across accounts/methods

If risk policies require cumulative exposure by actor/tenant/beneficiary, aggregate across applicable source accounts and payment methods. IP/device can serve as risk signals but should not be treated as sole identity/authorization sources.

### 16.7. Worker events are not permissions

~~~json
{
  "paymentId": "pay-81",
  "tenantId": "north",
  "amountMinor": "1000",
  "approved": true,
  "actorRole": "finance_admin"
}
~~~

Never trust message body fields as PDP decisions. Workers must verify job/producer provenance, load the canonical payment, compare amount/tenant/version/beneficiary, evaluate execution authority, and enforce idempotency. Broker ACLs only protect topic publish/consume; they do not prove business approval.

### 16.8. Error responses must not leak out-of-scope financial details

| Situation | Suggested response | Notes |
| --- | --- | --- |
| Missing/invalid authentication | 401 | Do not disclose payment/account existence |
| Missing execute grant | 403 | May return 404 if existence must be hidden |
| Cross-tenant payment | Generic 404 when hidden | Never return amount/payee |
| Limit exceeded | 403/409/422 per contract | Do not leak another user's quota |
| Approval mismatch/expired | 403 or business conflict | Never auto-extend |
| Version conflict | 409/412 per precondition | Do not commit |
| PDP/PIP unavailable | Sanitized 500/503 | Fail closed |
| Rate limited | 429 | Does not replace amount authorization |
| Provider timeout | Pending/UNKNOWN per contract | Never default to resending a new order |

Public errors carry stable machine codes, requestId, and safe messages; internal audit retains specific reasons in an access-restricted system.

## 17. Auditing amount, approvals, and execution outcomes

### 17.1. Sample audit event

~~~json
{
  "eventId": "audit-payment-771",
  "requestId": "req-81",
  "timestamp": "2026-11-28T10:45:00Z",
  "actorPrincipalId": "user:an",
  "servicePrincipalId": "svc:payments:prod",
  "action": "payment.execute",
  "paymentId": "pay-81",
  "tenantId": "north",
  "currency": "VND",
  "amountMinor": "5000000",
  "totalDebitMinor": "5010000",
  "beneficiaryReference": "supplier-31",
  "policyVersion": "payment-risk-v12",
  "riskTier": "TIER_2",
  "approvalIds": ["appr-81", "appr-82"],
  "approvalVersion": 7,
  "decision": "PERMIT",
  "enforcementOutcome": "execution_intent_committed",
  "limitReservationOutcome": "reserved",
  "providerOutcome": "pending"
}
~~~

Never log OTPs, raw bank credentials, tokens, private keys, or full beneficiary details unnecessarily. Audit logs require tenant-scoped access control, privacy, retention, and compliance protections.

### 17.2. Decision differs from commit and settlement

~~~text
PDP DENY -> PEP blocked -> no execution intent
PDP PERMIT -> final limit conflict -> no commit
PDP PERMIT -> DB commit -> provider pending
PDP PERMIT -> provider timeout -> UNKNOWN + reconciliation
PDP DENY -> provider transfer succeeds -> critical mismatch
~~~

Audits of approvals/limit overrides must capture real actor, approver, policy/intent version, exact canonical amount/currency, tenant/scope, MFA outcome (without secrets), execution, and refund/reversal references.

### 17.3. Metrics to monitor

| Metric | Purpose |
| --- | --- |
| payment_per_transaction_limit_denied_total | Single-transaction threshold exceeded |
| payment_window_limit_denied_total | Daily/rolling-window limit exceeded |
| payment_split_pattern_alert_total | Signs of payment structuring |
| payment_approval_mismatch_total | Approval mismatches intent |
| payment_self_approval_denied_total | SoD blocked maker self-approval |
| payment_step_up_required_total | Additional MFA required |
| payment_cross_tenant_denied_total | Cross-tenant access attempts |
| payment_limit_reservation_conflict_total | Contention/race on limits |
| payment_duplicate_execute_attempt_total | Retries/idempotency hits |
| payment_provider_unknown_total | Uncertain provider outcomes |
| payment_fx_quote_expired_total | Requote/reapprove events |
| payment_limit_override_total | Overrides requiring post-audit |
| payment_policy_indeterminate_total | PDP/PIP unavailability |
| payment_enforcement_mismatch_total | DENY yet funds moved |
| payment_stale_authz_cache_total | Expired decision cache hits |

Do not use individual user/payment IDs or raw tokens as high-cardinality metric labels; use structured audits for details.

### 17.4. Fraud monitoring differs from authorization

Many small transactions can be legitimate, so a fraud alert is not automatically a fraud determination. However, **limits and permission rules must always be enforced regardless of whether the fraud system alerts**. Detection supports investigation; it does not replace the PEP.

## 18. Transaction amount authorization test matrix

**Fixture:** Tenants north and south; user An in north has payment creation permission and tiered limits; Binh is a tier-1 checker in north; Chi belongs to south. Payment **pay-N81** is in north and **pay-S91** is in south. Includes payment API, approval service, PDP, risk/FX PIP, limit ledger, outbox, worker, and provider sandbox. All test thresholds are fixture data, not financial recommendations.

### 18.1. Authentication, principal, action, and tenant

| Scenario | Expected outcome |
| --- | --- |
| Missing token executes payment | 401, no side effects |
| Expired/wrong issuer/audience token | Does not execute |
| An has only draft.create, attempts execute | DENY |
| An has execute grant but source account out of scope | DENY |
| An uses exact ID pay-S91 from south | DENY/404 if hidden |
| An injects tenantId=north in body for pay-S91 | Does not change real tenant |
| Client alters ownerId, isApproved, actorRole | Grants no permission |
| Client sends action=read on execute route | Still enforces execute |
| User disabled while JWT not yet expired | Does not exceed revocation SLA |
| Service worker has global IAM role but invalid job | Does not execute |
| Service has payment.read but calls payment.refund | DENY |
| Unknown action or policy has no allow rule | Default DENY |

### 18.2. Currency, scale, and amount boundaries

| Scenario | Expected outcome |
| --- | --- |
| Transfer amount=0 or negative | Reject |
| Amount NaN/Infinity | Reject |
| Decimal exceeds currency exponent | Reject/validate per contract |
| Integer minor units exceed range | Reject before overflow |
| Scientific notation/ambiguous locale | Parse under strict schema or reject |
| Request amountMinor=1 and raw amount=1000000 | Use canonical server amount |
| Client sends riskTier=low | PDP recomputes tier |
| Client sends FX rate below market | Never use client quote |
| Fee pushes total debit past threshold | Evaluate correct amountKind |
| USD compared against VND limit by raw number | Unit test catches bug |
| Quote expires before commit | Requote/reapproval |
| Boundary exact threshold and 1 minor unit above | Tier follows policy operators |
| Multi-currency batch uses stale quote | Disallowed outside policy |
| Payment switches from payout to refund | Re-evaluate action/amount semantics |

### 18.3. Per-transaction and cumulative limits

| Scenario | Expected outcome |
| --- | --- |
| Amount under user cap but exceeds tenant cap | DENY |
| Amount under tenant cap but exceeds account cap | DENY |
| Insufficient project budget | DENY |
| Daily used + requested exceeds limit | DENY |
| Rolling 24h includes late transactions from yesterday | Cannot bypass across midnight |
| 2 small payments to same beneficiary exceed rolling cap | Cumulative check detects |
| Batch of 10 small items totals above tier | Requires batch-level approval |
| Split across source accounts in same tenant | Enforces scope-accurate limits |
| Same actor across multiple payment methods | Aggregated per policy |
| Pending unsettled payments | Counted in active reserved exposure |
| Cancelled twice | Never releases limit twice |
| Repeated refunds/charges to game quota | Ledger stays consistent |
| Client alters createdAt to another day | Server time source governs |
| Tenant bucket missing | Never skip tenant limit |
| Two scopes insufficient simultaneously | Roll back all reservations |

### 18.4. SoD, approvals, and step-up

| Scenario | Expected outcome |
| --- | --- |
| Maker self-approves when independent reviewer required | DENY |
| Two approval rows from same checker | Never counts as two people |
| Tier-1 checker approves tier-2 payment | DENY |
| Checker from south approves north payment | DENY |
| Checker role revoked | Cannot approve; execute re-checks if policy requires |
| Approval expired | DENY/reapprove |
| Approval bound to version 7, payment at version 8 | DENY |
| Amount 1m changed to 50m after approve | Approval invalid |
| Amount decreased but beneficiary changed | Reauthorize |
| Source account/fee/currency/quote changed | Intent re-evaluation |
| MFA session too old | DENY when required |
| MFA for payment A used for B | Not reusable when intent binding required |
| Valid MFA but missing object grant | DENY |
| Read-only support impersonation calls approve | DENY |
| Client sends approved=true | Creates no approval |
| Limit change request self-applied | SoD/control-plane DENY |
| Emergency override with only force=true | DENY |
| Reviewer revoked before execute | Follows approval revocation policy, no bypass |

### 18.5. Concurrent transactions, retries, and workers

| Scenario | Expected outcome |
| --- | --- |
| 1m daily remaining, two concurrent 700k requests | Only one reserves/commits |
| Two users contend for same tenant bucket | Never exceeds tenant cap |
| Payment execute called twice concurrently | Only one execution intent |
| Provider accepted yet client timed out | UNKNOWN/reconcile, never create new transaction |
| Retry with same idempotency key and intent | Same execution status |
| Retry with same key but different amount | Conflict |
| Cross-tenant key reuse | Never leaks/alters payment |
| Outbox retried multiple times | Provider idempotency, no double debit |
| One bucket reserves then another fails | Roll back all |
| Cancel/release event delivered twice | Releases exactly once |
| Payment version changes between check and commit | Conditional mutation fails |
| Beneficiary/tenant changes before commit | Never executes on stale state |
| Policy just revoked while cached PERMIT exists | Enforced within revocation SLA |
| PDP/PIP timeout | Fail closed |
| Worker receives event claiming role=finance_admin | Ignore claim, load canonical state |
| Worker receives event from unauthenticated producer | Does not execute |
| Scheduled mandate expired | DENY |
| Pending payment amount changed | Reapprove |
| Provider returns failure | Limit released/adjusted per state policy |
| Spoofed provider callback | Never reconciles falsely without provenance verification |
| Double refund exceeds remaining | Atomic refund check blocks |

### 18.6. API, audit, and multi-path enforcement

| Scenario | Expected outcome |
| --- | --- |
| GraphQL mutation bypasses REST middleware | Negative test catches |
| gRPC/payment worker lacks amount checks | Does not execute |
| Batch checks only first item | Test catches |
| Admin tool runs direct UPDATE status=EXECUTED | DB role/workflow PEP blocks |
| Payment ID of another tenant known | Never leaks amount/payee |
| Error body leaks another user's quota | Sanitized |
| Audit records only PERMIT, omitting currency/amount | Traceability failure |
| Audit approved amount 1m yet executed 50m | Critical alert |
| Audit reports settled while provider pending | Test detects mismatch |
| Logs contain tokens/OTPs/bank secrets | Privacy/security test catches |
| Raw UI hides Execute while curl calls directly | Backend still DENIES |
| Rate limiting blocks brute force on valid unauthorized ID | Test proves rate limit does not replace authz |
| Cached low-risk decision reused after amount increase | Reauthorize |
| Policy change unapproved by reviewer | PAP/control plane DENY |

### 18.7. Invariants to test

~~~text
For every protected monetary execution:
  verified actor/service and canonical action
  trusted amount + currency + beneficiary + resource tenant
  per-txn + actor/tenant/account/budget/window limits
  valid distinct approvals bound to exact current intent
  fresh step-up when policy requires
  atomic reservation for all mandatory scopes
  one execution intent with idempotency
  no protected side effect on DENY/unknown
  separate audit of decision, commit, provider, settlement
~~~

Negative tests must use **real payment IDs**, amounts **right at/above thresholds**, and inspect **ledger + provider sandbox state**, not merely HTTP status codes.

## 19. Case study exercise: transaction splitting and post-approval amount tampering

**Context:** An enterprise payment platform has tenants **atlas** and **nova**. The amounts/thresholds below are solely for the exercise.

- User **An** belongs to atlas with role `payment_operator`. An can create drafts and submit atlas payments, and can execute certain small payments if limit and risk conditions are met.
- User **Binh** belongs to atlas as a tier-1 checker, allowed to approve transactions from 1 to 10 million VND provided Binh is not the maker.
- User **Chi** is a tier-2 checker, allowed to approve some larger transactions but cannot single-handedly substitute for all two-person approval requirements.
- User **Dung** belongs to nova and holds no grants on atlas accounts.
- Illustrative limits: **per-transaction without reviewer max 1,000,000 VND**, **daily actor 5,000,000 VND**, **daily tenant 20,000,000 VND**.
- Atlas **payment pay-81** is initially **900,000 VND** to supplier-A, source account `acc-atlas-1`.
- An creates **6 more 900,000 VND** payments in quick succession to the same supplier-A.
- The backend currently checks **each amount <= 1,000,000 VND**, without computing daily/beneficiary cumulative limits; requests run concurrently.
- **Payment pay-82** is approved by Binh when amount is **5,000,000 VND**, beneficiary supplier-A, version 7.
- After approval, An modifies pay-82 to **50,000,000 VND**, beneficiary supplier-B, version 8; the **approved=true** flag is not cleared.
- The execution API only checks whether the user has the operator role and `approved=true`, without verifying digest/version.
- **Payment pay-83** sends USD with principal amount **995 USD**, fee **20 USD**, while policy tiers evaluate **total debit** with a **1,000 USD** threshold.
- A batch endpoint accepts multiple payment IDs, checking permissions and amounts only for the first item.
- Worker **svc:payment-executor** consumes `amountMinor` and `isApproved` events from a queue, using bank credentials capable of executing across all tenants.
- The external provider occasionally times out after receiving an order; the worker retries with a **new execution ID**.
- A refund has already returned 600,000 VND on an original 1,000,000 VND payment; another 500,000 VND refund is pending.
- A limit-change API lets `finance_operator` update personal daily limits from the browser without approval.
- The PDP cache key contains only **userId + action**, omitting amount, resource, or policy version.
- Audit logs only record "approved=true, HTTP 200," omitting amount/currency/version, limit reservations, and provider outcomes.

### 19.1. Questions

1. Why is the `payment_operator` role insufficient for An to execute arbitrary amounts?
2. Is a 900,000 VND transaction necessarily safe simply because it is under the 1 million threshold?
3. Which limits could six 900,000 VND payments to the same beneficiary exceed?
4. Why is computing daily utilization only from settled payments insufficient?
5. When concurrent requests read the same daily remaining amount, what vulnerability occurs?
6. May An approve pay-82 which An created if policy requires maker–checker?
7. Is Binh's approval for pay-82 version 7 valid for version 8?
8. What does changing the beneficiary from supplier-A to supplier-B affect even if the amount stays the same?
9. Why is checking only `approved=true` insufficient?
10. How should the 995 USD + 20 USD fee payment be compared against the 1,000 USD tier?
11. If the FX quote expires before execution, how must the system handle it?
12. What bypasses can a batch API that only checks the first item enable?
13. Can a worker with broad bank credentials trust `isApproved` and `amountMinor` inside an event?
14. The provider timed out after accepting a payment; why is retrying with a new execution ID dangerous?
15. Can two refunds of 600,000 and 500,000 be allowed concurrently against an original 1,000,000?
16. How should An raising personal daily limits be governed as an action?
17. Which attributes are missing from a PDP cache keyed by `userId + action`?
18. Can An act on a nova payment ID learned from a shared link?
19. What must audit logs capture to detect pay-82 approved at 5 million yet executed at 50 million?
20. What are the first negative tests to run?

### 19.2. Suggested answers

1. Role is only one RBAC input; `payment.execute` requires object/tenant grants, per-transaction and cumulative limits, approvals/MFA/SoD, and actual state.
2. **No.** Cumulative/daily/budget/beneficiary limits and risk policies can still block it. Small amounts to a new payee may also require step-up.
3. Six payments total **5,400,000 VND**, exceeding the 5,000,000 VND actor daily cap if counted in the same period, and may trigger beneficiary velocity/window limits.
4. Pending/reserved payments represent active exposure; waiting until settlement to subtract lets attackers queue many payments past the limit.
5. **Race/TOCTOU**: reading the same snapshot returns PERMIT and commits past the cap; atomic reservations/locks/transaction consistency are required.
6. **No**, if SoD mandates an independent checker; check real principals, not just roles.
7. **No.** Version and canonical intent digest changed, so the approval is no longer bound to the transaction.
8. Payee risk and transaction meaning change; you must invalidate/re-evaluate approvals, account rights, allowlists, and risk tiers.
9. A boolean flag does not prove who approved, what amount, currency/beneficiary/tenant, version/expiry, or SoD.
10. If the risk tier evaluates **total debit**, the value is **1,015 USD**, exceeding 1,000 USD and requiring the higher tier.
11. Re-fetch a trusted quote/valuation with proper rounding; if amount/risk/fee changes, reauthorize or re-approve per policy.
12. Subsequent items might belong to another tenant, exceed tiers/limits, or lack approval; every item and the batch total must be checked.
13. **No.** The worker must verify producer/job provenance, canonical DB state, actor/delegation, and current execution authorization; bank credentials do not replace user permissions.
14. If the provider already processed the order, a new execution ID can transfer the money **twice**; retain a stable provider idempotency key and reconcile `UNKNOWN`.
15. **No**, 600,000 + 500,000 = 1,100,000 VND exceeds the eligible original 1,000,000; atomic refund reservations are required.
16. Govern as **limit.change.request/review/apply** with SoD, policy ceilings, MFA, and dedicated auditing; never let clients raise their own limits.
17. Missing **paymentId/resource, tenant, amount/currency, beneficiary, policy version, risk, approvals, grant revision, session/step-up, and time context**; stale PERMITs must not apply to larger amounts.
18. **No**, an ID is merely a locator; the backend still checks tenant/object permissions and may return a generic 404 to hide existence.
19. Actor/maker/reviewer/executor, approved/executed canonical amount/currency, payment version/digest, beneficiary, approval records, policy version, limit reservations, commit/provider outcomes, and request ID.
20. Test 6×900,000 split; concurrent 2×700,000 with 1M remaining; pay-82 version/amount/payee tampering; fee pushing past tier; wrong tenant, expired/self-approved approvals, over-remaining refunds, forged worker messages, provider timeout replay, limit-change bypass, and stale cached PERMITs.

### 19.3. Design remediation plan

A sound architecture:

~~~mermaid
flowchart TD
    A["Maker submits payment intent"] --> B["Server normalizes amount + currency + total exposure"]
    B --> C["Determine actor/action/resource/tenant/risk policies"]
    C --> D{"Policy allows submission?"}
    D -->|"No"| X["DENY + safe audit"]
    D -->|"Yes"| E["Bound approvals and step-up as needed"]
    E --> F["Final execute authorization"]
    F --> G{"Exact intent and approvals valid?"}
    G -->|"No"| X
    G -->|"Yes"| H["Atomic all-scope limit reservation and payment transition"]
    H --> I["Idempotent outbox -> provider"]
    I --> J["Reconciliation and settlement audit"]
~~~

Fixes must span from **canonical data sources**, **action/object/tenant policies**, **exact-intent approvals**, **atomic limit reservations**, and **worker/proxy permissions** to **provider idempotency**—not merely changing the UI or adding a frontend amount check.

## 20. Implementation checklist for transaction amount authorization

### 20.1. Define money and risk policies

- [ ] Maintain canonical amount, currency, scale/exponent, and exact numeric types.
- [ ] Avoid uncontrolled floats for limit/settlement decisions.
- [ ] Input amounts must be positive/valid per action, rejecting overflow/NaN/Infinity/negatives.
- [ ] Policy clarifies whether principal amount, gross/net, total debit, fee/tax, or exposure is checked.
- [ ] FX quotes/rates/versions/expirations come from trusted sources with deterministic rounding.
- [ ] Risk tiers computed server-side; never trust client `riskTier`/`approved`/`baseAmount`.
- [ ] Every threshold specifies currency, action, version, effective date, and policy owner.
- [ ] Distinguish per-transaction, daily/rolling, beneficiary, account, tenant, and budget limits.
- [ ] Pending/active reservations count against available headroom per policy.
- [ ] Split transactions and batch totals are evaluated under appropriate scopes.
- [ ] Scheduled/recurring mandates specify ceiling/frequency/expiry and are checked at execution.

### 20.2. RBAC, ABAC, approvals, and SoD

- [ ] Authentication and authorization are separated for every action.
- [ ] Separate `draft.create`, `submit`, `approve`, `execute`, `refund`, `cancel`, `limit.override`.
- [ ] Actor holds proper tenant/account/payment grants and no mandatory DENY applies.
- [ ] Technical service principals do not substitute for delegated user permissions.
- [ ] Approvals require a checker with sufficient tier, tenant, and no prohibited self-approval.
- [ ] Two approvals require distinct eligible principals when mandated by policy.
- [ ] Approvals bind amount/currency, payee, source, intent digest, and version.
- [ ] Changes to amount/currency/beneficiary/fee/quote trigger reauthorization per policy.
- [ ] Approval expiry/revocation and reviewer eligibility are verified at required checkpoints.
- [ ] Step-up MFA freshness and transaction intent binding are enforced when required.
- [ ] Limit changes/overrides use distinct actions, approvals, expirations, and audits.
- [ ] Break-glass is never a client `force=true` flag or an untracked bypass.

### 20.3. Transaction consistency and API enforcement

- [ ] PEP enforces on the server, not via hidden UI buttons.
- [ ] REST, GraphQL, gRPC, batch, workers, and admin tools share equivalent business rules.
- [ ] Unknown/PDP outage/INDETERMINATE fails closed, never falling back to PERMIT.
- [ ] Amount/tenant come from canonical DB, never trusting self-declared body/headers.
- [ ] Final execute check runs against current payment version/intent.
- [ ] Atomically reserve all limit scopes, rolling back if any scope fails.
- [ ] Limit buckets use unique keys and deterministic lock ordering to prevent races.
- [ ] Conditional mutations bind payment ID, tenant, state, version/digest.
- [ ] Resource/role/policy revocation honors freshness/consistency contracts.
- [ ] Idempotency keys bind transaction/tenant/actor/action/intent to prevent double transfers.
- [ ] Outbox/provider execution uses stable references and reconciles UNKNOWN states.
- [ ] Never call the bank before committing mandatory authorization/limit reservations.
- [ ] Cancel/refund/limit releases are idempotent, never double-crediting quota.
- [ ] DB permissions/RLS protect write paths bypassing application guards.
- [ ] Never expose another tenant's amount/payee in errors or API responses.

### 20.4. Auditing, testing, and operations

- [ ] Audit records maker/checker/executor and service identity when present.
- [ ] Audit records `amountMinor`, currency, `amountKind`, transaction version/digest, `policyVersion`.
- [ ] Audit separates PDP decision, PEP enforcement, DB commit, provider outcome, and settlement.
- [ ] Approvals/limit changes/break-glass preserve provenance and review/auditing.
- [ ] Logs exclude OTPs, tokens, private keys, and unnecessary full bank account secrets.
- [ ] Metrics alert on structuring, stale approvals, cross-tenant attempts, over-limit hits, and duplicates.
- [ ] Negative tests use real payment IDs, boundary amounts right at thresholds, and multiple currencies.
- [ ] Test concurrent users/requests contending for user/tenant/account limit buckets.
- [ ] Test provider timeout/retry and concurrent refunds against double execution.
- [ ] Test tampering with amount/payee/quote after approval.
- [ ] Test role/approval revocation, expired MFA, and PDP/PIP outages.
- [ ] Test batches and async workers so they cannot bypass per-item checks.
- [ ] Threshold policy changes are reviewed/canaried/reconciled against effective limits.

## Key Takeaway

**Transaction amount is a high-risk authorization attribute, not merely a number to display or validate.** Decisions must evaluate **principal, action, resource, canonical amount, currency, tenant, context, single and cumulative limits, approvals, MFA/SoD, and risk state**. A role permitted to create payments cannot implicitly execute arbitrary amounts, and an **approval becomes invalid whenever amount, currency, beneficiary, or version changes outside the approved intent**.

To defend against transaction splitting, races, and retries, the backend must **compute exposure across exact scopes**, **reserve all mandatory limits within a consistent transaction**, bind approvals to an **immutable payment intent**, and use **idempotency, outbox, and reconciliation** for external providers. When PERMIT evidence is missing or policy/PIP fails, **fail closed**. Only when all mandatory conditions remain valid and the transaction commits may the system dispatch monetary execution, while maintaining sufficient audit trails to explain **who was permitted to do what, for what amount, and with what final outcome**.
