# Transaction target: Binding the Exact Target of High-Risk Actions

A finance employee creates an order to transfer 150,000,000 VND from the company account to the bank account of vendor **Minh An**. The application has authenticated the user, checked the `payment_approver` role, and required MFA. Yet if a second request alters `beneficiaryId`, or the destination account record is modified **after the approver confirms but before the worker transfers the funds**, the system may execute a transaction **different from what the authorized person approved**.

That is the **Transaction target** problem: for a high-risk action, authorization must not merely ask *"who is allowed to call the transfer function?"* but must also prove *"is that person authorized to execute **this exact transaction**, to **this exact destination person/account**, under **the verified and confirmed conditions**, at execution time?"*

This lesson belongs to the **High-risk action** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The module teaches authorization fundamentals across **subject – action – resource – context**, separating authentication from authorization decisions, applying RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access-control testing. This lesson deepens **binding authorization decisions to the specific transaction target**, preventing misdirected or unauthorized transfers, recipient swaps, parameter tampering, approval reuse, and race conditions.

The primary example uses an **internal-initiated payout via a payment service** with source account, beneficiary account, and amount. The same principles apply to **digital asset destination addresses, recovery-code phone numbers, data export destinations, recipients of administrative role grants, refund destination accounts, devices, or endpoints receiving secrets**. This is an authorization design lesson, not real financial operations guidance or a substitute for organizational regulatory and control requirements.

## 1. Learning objectives

After studying this lesson, you can:

1. Identify the **transaction target** as the real object/destination that side effects will impact, not merely a display label or client-supplied ID.
2. Distinguish permission to invoke a **function**, permission on a **source account**, permission toward a **destination**, and **permission to approve the parameter set of a specific transaction**.
3. Construct authorization data containing **actor/principal – action – source – target – amount – currency – tenant – context – expiry – version** and risk policies.
4. Design an **immutable transaction intent** alongside confirmation/step-up/approval mechanisms bound to the exact parameter set; changing the target must require re-evaluation/re-approval.
5. Defend against **target substitution, beneficiary tampering, IDOR/BOLA, confused deputy, TOCTOU, replay, duplicate execution**, and multi-tenant bugs.
6. Enforce checks on the server/service and use **conditional transactions/locking** to preserve target, source, amount, and state at commit time.
7. Apply auditing and positive/negative testing across REST, workers, callbacks, batches, queues, and target management operations.

## 2. What is a transaction target?

Here, a **transaction** is an operation with business significance and side effects that must be controlled: transferring funds, issuing refunds, exporting sensitive data, granting roles, transferring ownership, or sending recovery codes. The **target** is the **destination entity that the side effect will actually affect**.

| Action | Source / initiating object | Transaction target | What can go wrong |
|---|---|---|---|
| Fund transfer | Company account `SRC-7` | Vendor receiving account `BEN-42` | Switched to attacker's account |
| Refund | Original payment `PAY-8` | Account/card eligible for refund | Refunded to a destination outside the original payment |
| Data export | Report `R42` of tenant alpha | Export file/job and delivery/download destination | Tenant alpha data reaches unauthorized person/address |
| Role grant | Tenant alpha admin | User `U17` receiving `billing_admin` role | Target user or role swapped to attacker account |
| Ownership transfer | Document `D7` | New owner `user:bob` | Owner swapped to someone outside tenant |
| MFA reset | User `U9` | Recovery device/credential | Recovery code destination changed |
| Webhook change | Event-emitting system | Destination URL endpoint | Events/secrets redirected to malicious host |

In payments, the **target is not merely the beneficiary's name**. It may be an immutable beneficiary record carrying an ID, normalized bank account, bank identifier, country/currency, verification status, and **version of the destination payment details**. If record `BEN-42` keeps the same ID while its underlying account number is changed, an old approval **cannot automatically be treated as valid for the new destination**.

### Selected target vs. approved target vs. executed target

```text
Client proposes beneficiaryId=BEN-42
                 │
        Server resolves real target
                 ▼
       Beneficiary v3 / account fingerprint A
                 │
          Actor confirms intent
                 ▼
       Approval bound to target v3, A
                 │
       Worker prepares transfer
                 ▼
       Must verify target v3, A still holds
                 │
             Only then execute
```

**Core invariant:** **the executed target must match the target permitted by authorization/approval**. If target details change semantically, the old decision must be rejected or require a fresh approval per policy.

## 3. Four permission layers commonly confused

Suppose actor Alice has role `finance_approver@alpha` and sends `POST /transfers/TX-87/approve`. Distinguish:

1. **Authentication:** Who is Alice really, and is her session/credential valid?
2. **Function-level:** Does Alice have `transfer:approve` or `transfer:confirm` permission in tenant alpha?
3. **Object/source-level:** Is Alice permitted to approve transactions originating from company account `SRC-7`? Is it within Alice's cost center or budget?
4. **Target/transaction-level:** Is Alice permitted to approve **exact target BEN-42, exact amount, currency, and conditions**? Is the beneficiary still allowed, off blocklists, and not newly created/modified requiring dual control?

Holding `transfer:approve` **does not automatically allow** transferring arbitrary amounts to arbitrary accounts. Being able to view `BEN-42` **does not automatically allow** transferring money to `BEN-42`. And having completed MFA **does not prove the user confirmed the exact destination**.

| Check result | What it permits | What it does NOT automatically permit |
|---|---|---|
| Valid credential | Identifies actor | All transfer/admin actions |
| `transfer:create@alpha` | Propose intent within scope | Immediate fund transfer |
| `transfer:approve@alpha` | May approve policy-compliant intents | Altering target or exceeding limits |
| `source_account:debit` on SRC-7 | Authority to use source under conditions | Using any arbitrary beneficiary |
| Beneficiary BEN-42 verified | Target has valid identity/status | Any actor transferring to it |
| Approval signed/recorded for digest TX-87/v3 | Approves the **bound parameter set** | Reusing for TX-88, BEN-99, or other amounts |

In RBAC, roles are one part of policy. ABAC can add limits, budgets, target types, countries, payee age, risk, time, and session assurance. **A Deny or Indeterminate from a mandatory condition must never be "overridden" by a broad role.**

## 4. Transaction data that must be bound

A sensitive transaction must not be approved solely by an unverified `transactionId` string. It requires a server-managed **canonical intent**:

| Attribute | Example | Why it matters |
|---|---|---|
| **Initiating actor** | `user:an` | Who proposed, SoD/maker-checker, and audit |
| **Approving principal** | `user:mai` | Who is authorized to approve the parameter set |
| **Action** | `transfer:approve` | Prevents using read or label-edit permissions to approve |
| **Tenant** | `alpha` | Prevents borrowing roles/limits from tenant beta |
| **Source** | `SRC-7` | Account/cost center permitted to debit |
| **Target** | `BEN-42` | Beneficiary selected from a trusted source |
| **Target identity/version** | `bankAccountFingerprint=A9, beneficiaryVersion=3` | Blocks editing account under the same beneficiary ID |
| **Amount/currency** | `150000000 VND` | Prevents altering amount or currency post-approval |
| **Purpose/reference** | `invoice INV-100` | Binds to underlying business/source object when policy requires |
| **Policy/approval revision** | `payments-v7` | Identifies which rules governed the decision |
| **Expiry/nonce/idempotency** | `expiresAt, intentId` | Blocks replay and expired confirmations |
| **Transaction version** | `intentVersion=1` | Any change can invalidate approvals |

**Canonical** means the server defines a unique representation of critical data and compares against trusted-origin values. For instance, **currency** needs a deterministic code and **amount** uses minor units or safe decimals rather than arbitrary floats; **bank/account** requires a normalized identifier, not merely a display name. Fields affecting action semantics must reside inside the approved object or be governed by separate policy.

### Display labels are not target identity

Names like `Minh An` can collide, Unicode can contain lookalike characters, or an account might be changed after adding the payee. The UI displays friendly names **for human recognition**, while the server must bind authorization to canonical target identity/version and meaningful attributes such as destination account fingerprint, bank identifier, or payout instrument token. Never build a fingerprint from an arbitrary user-supplied string and treat it as proof of a verified account.

## 5. Attack patterns that swap transaction targets

| Tampering pattern | Example | Root vulnerability |
|---|---|---|
| **Parameter tampering** | Sends `targetId=BEN-99` while UI displays BEN-42 | Server trusts target in body/URL without binding approval |
| **Target substitution** | Modifies BEN-42's account number after approval signing | Binds only beneficiary ID, omitting version/account |
| **Confused deputy** | Payment worker with broad credentials executes target suggested by another service | Service identity used in place of business authorization |
| **BOLA/IDOR** | Discovers another tenant's `BEN-99` and references it | Missing object/tenant scope check |
| **Mass assignment** | Updates `approvedTargetId`/`amount` via generic PATCH | Fails to separate editable fields/actions |
| **TOCTOU** | Target v3 approved, v4 read at commit | Missing version/snapshot/predicate at execution point |
| **Replay** | Reuses challenge/approval for a new order | Missing intent ID/nonce/TTL binding or consumed marker |
| **Race / double submit** | Two workers dispatch the same intent | Missing idempotency/atomic terminal state |
| **UI deception** | User sees label A while server executes B | Confirmation display disconnected from server execution data |
| **Unsafe redirect/destination** | Exported data sent to attacker URL | Fails to validate target/outbound policy/tenant |
| **Role spoofing** | Payload includes `approverRole=admin` | Fails to read entitlements from trusted PIP |
| **Tenant swap** | Actor has approve@alpha, target belongs to beta | Applies permission to wrong tenant |

**These bugs cannot be fixed merely by hiding buttons or adding generic MFA.** Every decision must be designed around the **real transaction target and security parameters** on the server.

## 6. The Subject – Action – Resource – Context model

Example policy for transfer approval:

```text
Subject: user:mai, active, membership alpha,
         permissions transfer:approve@alpha, assignment/cost-center

Action:  transfer:approve  (selected by server use case)

Resource:
  intent TX-87 / version=1
  source SRC-7 / tenant=alpha
  beneficiary BEN-42 / tenant=alpha / version=3
  account fingerprint=A9
  amountMinor=150000000, currency=VND

Context:
  trusted actor, policyVersion, recent assurance,
  dual-approval requirements, risk tier, expiry, time,
  originatorId != approverId, approval state

Permit when:
  actor is authenticated and active
  AND holds transfer:approve permission in alpha
  AND source belongs to alpha and actor may approve source
  AND canonical target is within allowed scope, verified & active
  AND beneficiary version/fingerprint matches intent
  AND amount/currency are within limit/scope
  AND creator != approver (if maker-checker)
  AND assurance/approval workflow/risk controls satisfied
  AND intent unexpired, unaltered, not yet applied/cancelled
  AND all mandatory decisions evaluate to Permit
```

**PDP Permit** results from evaluating trusted facts. If the PIP fails to load beneficiary status, the service must not default to assuming the target is active. If fresh MFA is missing while policy permits step-up, the handler may return `StepUpRequired`, **without executing the transaction first**.

### Actor authority and target validity are two independent dimensions

A valid approver might pick a valid beneficiary, yet the **actor–target pair** can still be disallowed (different scope/cost center, newly modified target, exception controls needed). For example:

- Alice may approve orders for cost center CC-1, not payouts to beneficiaries of CC-7.
- Beneficiary BEN-42 is verified but recently changed banks; usable only after a cooling-off period or with dual approval.
- Source SRC-7 belongs to alpha while target is an allowlisted external partner; differing tenants do not automatically allow or forbid all external transactions—govern via **beneficiary and transaction-type policies**. For an **internal target resource** in beta, enforce explicit cross-tenant checks.
- A destination account in a compliance-restricted country/region must go through specialized decisions, never bypassed via `payment_approver`.

Never state as a blanket rule for all external transactions that "target.tenantId must equal source.tenantId": an external bank recipient account does not necessarily belong to an internal tenant. **What is mandatory is that the beneficiary record and authority to manage/propose the target belong to a valid tenant scope**, while actual destination account eligibility is governed by payment policy.

## 7. Lifecycle of a high-risk transaction

```mermaid
stateDiagram-v2
    [*] --> draft: Create draft server-side
    draft --> pending_confirmation: Resolve target, validate facts, freeze intent
    pending_confirmation --> pending_approvals: Actor confirms exact intent
    pending_approvals --> authorized: Sufficient valid approvals for same version
    authorized --> executing: Worker claims / rechecks & locks
    executing --> applied: External/internal execution confirmed per contract
    executing --> failed: Cannot apply / conflict / rejected
    draft --> cancelled: Cancel
    pending_confirmation --> cancelled: Cancel / expire
    pending_approvals --> cancelled: Cancel / expire
    authorized --> cancelled: Cancel before execution per policy
    applied --> [*]
    failed --> [*]
    cancelled --> [*]
```

This is a **sample state machine**, not a mandate that all products use identical states. Some systems split `executing` into `submitted_to_provider`, `settled`, and `failed_provider`, which is necessary when a payment gateway reports statuses asynchronously. The security invariant is **never jumping from draft to applied simply because the client sent `approved=true`**, and every transition requires an authorized action/principal.

### Drafts and approved intents must not share an edit path

A **draft** may have its target/amount edited via `transfer:update_draft` if the user holds permission. Once confirmed, the server creates a **frozen snapshot** or increments the version and locks edits on approved fields. If later modifications are needed, you must:

1. Create a new intent/version (or revert to draft with audit).
2. Invalidate/mark obsolete all confirmations and approvals bound to the old version.
3. Re-evaluate source, target, amount, currency, and risk/assurance.
4. Require fresh confirmation/approvals when mandated by policy.

Never preserve `approved=true` when changing the beneficiary. An approval must never migrate from `BEN-42` to `BEN-99` via a record update.

## 8. PEP – PDP – PIP – PAP in transaction target confirmation

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Approver
    participant A as Transfer API / PEP
    participant I as PIP: Identity + Source + Beneficiary
    participant P as PDP
    participant DB as Transfer DB + Approval Store
    participant W as Execution Worker / PEP
    participant X as Payment Provider
    U->>A: Create transfer / targetId=BEN-42
    A->>I: Authn actor; resolve source & beneficiary canonical
    I-->>A: Actor/tenant/source/target/version
    A->>P: CanCreateTransfer(actor, exact parameters)?
    P-->>A: Permit / Deny / Indeterminate
    A->>DB: Save immutable intent & target snapshot
    A-->>U: Show source, target account, amount, currency
    U->>A: Confirm intent ID/version + step-up evidence
    A->>DB: Load frozen intent, verify confirmation binding
    A->>I: Refresh actor, source/target and risk attributes
    A->>P: CanConfirm(exact intent, actor, context)?
    P-->>A: Permit + required obligations
    A->>DB: Atomic confirmation/approval for intent version
    A-->>U: Queued / awaiting approvals
    DB-->>W: Trusted outbox command reference
    W->>DB: Lock intent, reload exact target snapshot
    W->>I: Verify current authority, target and source state
    W->>P: CanExecute(exact frozen intent)?
    P-->>W: Permit / Deny / Indeterminate
    alt Permit + binding unchanged
        W->>DB: Idempotent transition and debit/reservation
        W->>X: Exact authorized destination and amount
        X-->>W: Accepted / pending / failed with provider ID
        W->>DB: Reconcile outcome and audit
    else No valid Permit
        W->>DB: Reject/park, no transfer effect
    end
```

**PEP** sits in at least two places: the intake/approval API and the execution worker. **PDP** decides whether creating/approving/executing that exact parameter set is allowed. **PIP** supplies identity, membership, source rights, beneficiary verification, target fingerprint/version, limits/risk, and state. **PAP** manages the permission catalog, approval thresholds, new-target policies, and separation of duties.

The gateway may authenticate tokens or block a coarse `transfers:write` scope, yet the service holds **proof of the final destination used**. A worker holding service credentials to call the provider must not skip target checks simply because the API previously returned `202 Accepted`.

### Each action has distinct permissions

| Canonical action | Meaning | Specific checks |
|---|---|---|
| `beneficiary:create` | Register beneficiary | Identity/tenant, verification, risk controls |
| `beneficiary:update` | Modify target details | High privilege, may require dual control and invalidation |
| `transfer:create` | Propose transfer intent | Source scope, allowed target, amount/currency |
| `transfer:confirm` | Initiator confirms details | Exact intent binding, assurance, and TTL |
| `transfer:approve` | Approver authorizes intent | Maker-checker, limits, target/amount binding |
| `transfer:execute` | Workload executes qualified transfer | System identity + proof/intent, idempotency |
| `transfer:cancel` | Cancel cancellable intent | Actor/role, lifecycle state, provider status |
| `transfer:view` | View status | Owner/tenant/field-level and metadata policies |

**Never treat `transfer:create` as self-execution permission.** An admin permitted to edit beneficiaries is not automatically allowed to approve every transfer using those beneficiaries; conversely, an approver must not silently swap destinations after confirmation.

## 9. Canonical target: Targets must be resolved from an authoritative source

A client may send `beneficiaryId=BEN-42`, yet the server must read destination data from a controlled store:

```text
Proposed targetId
  → validate format
  → SELECT beneficiary within tenant/principal scope
  → check active/verified/blocked, verification age, ownership
  → resolve bank/account/instrument token from authoritative source
  → capture immutable destination snapshot + beneficiary version
  → server computes binding/hash over canonical encoding
  → store transfer intent and details to display to approver
```

Pitfalls to avoid:

- **Do not** treat `displayName` or client-supplied payee names as legal/destination account identifiers.
- **Do not** match free-text bank names while omitting bank identifiers during confirmation.
- **Do not** treat strings `"00123"` and `"123"` as interchangeable without normalization rules **of that exact payment/identification system**. Account numbers are generally not integers; preserve leading zeros.
- **Do not** apply `toLowerCase` or strip all punctuation on accounts/addresses without a canonicalization spec; this can cause collisions or alter meaning.
- **Do not** let users edit account identifiers directly in `PATCH /transfers/:id` when targets must come from the beneficiary registry.
- **Do not** use mutable aliases (email, nickname, QR label, contact name) as immutable target identities when the backend lacks a resolve/version step.

### Target records can change under the same ID

Suppose `BEN-42` at version 3 has `bank=B1` and account fingerprint `A9`. After approval, an admin updates it to version 4 with fingerprint `B8`. The worker must **detect** the change. Valid options depend on business policy:

1. **Fail and require re-approval:** safest when nobody has confirmed the new details.
2. **Use the old snapshot** only if policy/payment provider allows it and the snapshot remains valid, with source checks, revocation/expiry, and full provenance; never default to using an old destination if the beneficiary was blocked.
3. **Re-verify/rebind**, issue a new intent, and collect full fresh approvals.

Never silently pick "the latest version," as that sends money to a target the approver **never saw**.

## 10. Confirmation and step-up must bind to the exact target

A high-risk operation may require users to review:

```text
Source: Company Alpha / SRC-7
Beneficiary: Minh An (beneficiary BEN-42, verified v3)
Bank: B1
Destination account: **** 4821
Amount: 150,000,000 VND
Fee: per published policy, if affecting total debit
Transaction ID: TX-87 / version 1
Confirmation deadline: 5 minutes
```

This is a **confirmation screen**, not merely a `Confirm` button next to a valid role. Fields **affecting target/transaction value** must come from the **exact server-side snapshot used during authorization**; if the UI and backend read two different sources, the user could confirm A while the worker executes B.

### What role does step-up play?

Step-up may require stronger authentication at risky moments: password re-entry, fresh MFA, WebAuthn/passkey, device checks, or approval by another actor. However:

**One successful MFA event does not prove verification of the exact transaction target.** If a challenge/approval only states `"login succeeded"` without binding intent ID, target, amount, and version, an attacker can reuse the same MFA event to authorize a different transaction.

### Binding confirmation to the snapshot

High-level design:

```text
serverCanonicalPayload = canonicalEncode(
  intentId, intentVersion,
  actorOrApproverId, tenantId,
  sourceAccountId,
  destinationInstrumentFingerprint, beneficiaryVersion,
  amountMinor, currency,
  approvedFees/constraints if applicable,
  action, expiresAt, nonce
)
bindingDigest = SHA-256(serverCanonicalPayload)

confirmationChallenge = server-issued(
  exact bindingDigest,
  expected actor/approver, action, audience, TTL, nonce
)
```

The server stores a **single-use challenge**, verifying identity, expiry, nonce, audience, digest, and intent state. Any change to target/amount/source/tenant/role that alters the binding **forbids reusing the confirmation**. Never casually choose a serialization like `JSON.stringify(object)` and call it canonical if key ordering, Unicode, number types, or representations differ across components; define an explicit canonicalization/codec and test with known vectors.

### Important limitation of WebAuthn/passkeys

A WebAuthn assertion proves an authenticator satisfied **a challenge** under the active authentication policy; **standard authenticators do not display or verify** transaction account numbers and amounts. Embedding the digest in the challenge lets the **server bind the authentication event to the intent**, yet **does not prove** the user saw the right target on a trusted channel. If browser confirmation content is spoofed by malware, the user might see A while the challenge was generated for B.

For strong target confirmation requirements, consider **trusted displays/out-of-band transaction details**, independent authenticators displaying cryptographically bound target/amount, re-verification on a trusted device, or dual approval per risk policy. Never call a frontend screen plus a generic challenge guaranteed "transaction signing" of user intent.

### How approver UX supports security

- Display **verified beneficiary name, bank identifier, and sufficiently distinguishing account digits** within disclosure limits; never show only nicknames.
- Highlight **changes** compared to the prior beneficiary state: newly created, recently edited account, changed bank, increased amount, changed currency.
- If target/amount changes while the confirmation modal is open, **invalidate the old confirmation and reload the fresh snapshot**; never just update text while keeping the approval.
- Display amount/currency/fees/risk tier clearly alongside deadlines; never bury critical terms in secondary links.
- Never send full account numbers, OTPs, access tokens, or challenge secrets into analytics/logs/URLs.

## 11. Policies for new or recently modified beneficiaries

Targets that are **new** or **recently had payment details updated** carry higher risk than long-standing ones. This should not be merely a UI badge; policy may enforce:

| Target state | Illustrative policy |
|---|---|
| Verified, active, unchanged long-term | Usable if permissions/source/amount and approvals are valid |
| Newly created | Lower limits, step-up, or dual control |
| Recently changed account/bank | Invalidate old approvals, require cooling period or re-verification |
| Blocked/deleted | Deny even if intent was previously approved |
| Unverified | Deny or dedicated verification workflow; never assume verified |
| Beneficiary ownership/tenant scope mismatch | Deny unauthorized registry reference |
| External destination with high risk tier | Additional approval or review workflow per policy |

**There are no universal monetary thresholds or waiting periods**; they must be defined and versioned by your organization's product/security/risk/compliance policies. Never hardcode `amount > 1000000` ignoring currency, source account, jurisdiction, and approved limits.

### Creating a beneficiary and using a beneficiary are distinct permissions

`beneficiary:create` permits proposing a new destination, yet does not mean the creator **can immediately transfer money** to it. Ownership verification, anti-tampering controls, risk checks, or independent approvers may be needed. When a target is updated, the application must locate dependent pending intents/approvals and invalidate or route them to review per contract.

## 12. Maker–checker and multi-party approvals must use the same target binding

A workflow may require **two independent approvals**, especially for large amounts or new targets. Subtle flaw: Approver A approves `TX-87/BEN-42`, Approver B approves **a different version** of TX-87, while the service merely counts `COUNT(approval)=2` by transaction ID and executes.

**Correct:** Each approval binds **intent ID + immutable version/digest**, approver identity, role/tenant, decision, assurance, TTL, policy version, and scope. At execution, count only approvals **valid for the exact same digest/version** that satisfy separation of duties. An approval signed for `BEN-42/A9` cannot combine with an approval for `BEN-99/B8`.

```text
TX-87 version 1 → hash H1 → Approver A approves H1
                     │
                     └─ Target changes → version 2 → hash H2

Execution of version 2:
  approvals for H1: INELIGIBLE
  approvals for H2: need required count and independence
```

For maker-checker, `createdById != approvedById` is necessary when policy forbids self-approval; you must also check **independent approval groups**, active approver status without revoked access, no double-counting one person, and no delegated identity impersonating a second approver. These obligations belong in the **service PEP**, not merely counting signatures in the UI.

## 13. Targets in APIs must be bound by use case, not arbitrary requests

A dangerous HTTP request:

```http
POST /transfers/TX-87/execute
Content-Type: application/json

{
  "targetId": "BEN-99",
  "amountMinor": 300000000,
  "currency": "VND",
  "approved": true,
  "approverId": "user:ceo"
}
```

**Never accept** `targetId`, `amountMinor`, or `approverId` from an execute request as truth when the order was only approved for the original TX-87. At execution:

1. Authenticate caller and canonical action `transfer:execute`.
2. Load **TX-87** from the server-side intent store within tenant scope.
3. Verify sufficient approvals, digest/version, expiry, current source/target state, and role/grants.
4. Use only **source/target/amount/currency from the verified intent**, never client-retransmitted records.
5. Enforce idempotency and conditional state transitions before calling the provider.

Clients may call `POST /transfers/TX-87/confirm` with a **verified nonce/challenge response**, ID, and version. If UI cross-check snapshots are included, the server compares them strictly against the authoritative snapshot; never silently **replace** the target with client data.

### Route aliases and GraphQL/queues

`POST /transfers/execute`, `Mutation.executeTransfer`, gRPC `Payment.Execute`, and queue command `transfer.execute.requested` can trigger **the same side effect**. If one path enforces full target checks while another checks only roles or service identity, authorization remains broken. Use **a unified use-case/service PEP** or equivalent policy enforcement, never letting controller-specific guards serve as the sole defense.

## 14. TypeScript: Modeling intent, target, and authoritative actors

We design an example using **VND**, a source account, and a beneficiary inside the tenant's registry, where the target must be **verified/active**, the approver differs from the creator, and limits come from an entitlement PIP. These types illustrate the contract; production requires **runtime validation** across JSON, databases, and external service sources.

### 14.1. Core facts

```ts
type TransferAction =
  | "transfer:create"
  | "transfer:confirm"
  | "transfer:approve"
  | "transfer:execute";

type TransferStatus =
  | "pending_confirmation"
  | "pending_approvals"
  | "authorized"
  | "executing"
  | "submitted_to_provider"
  | "applied"
  | "rejected"
  | "cancelled";

type ActorFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<
    Record<string, readonly TransferAction[]>
  >;
  approvableSourceIdsByTenant: Readonly<
    Record<string, readonly string[]>
  >;
  // VND-only example; multi-currency systems require a per-currency table.
  approvalLimitVndMinorByTenant: Readonly<Record<string, number>>;
}>;

type VerifiedRequestContext = Readonly<{
  actorId: string;
  tenantId: string;       // server-side verified membership/context
  sessionValid: boolean;
  mfaVerifiedAtMs?: number;
  nowMs: number;
  requestId: string;
}>;

type SourceAccount = Readonly<{
  id: string;
  tenantId: string;
  status: "active" | "blocked" | "closed";
  currency: "VND";
  version: number;
  costCenterId: string;
}>;

type Beneficiary = Readonly<{
  id: string;
  tenantId: string;      // tenant owning the registry record
  status: "verified" | "pending" | "blocked";
  bankId: string;
  // Stable fingerprint generated by trusted payment registry.
  instrumentFingerprint: string;
  version: number;
  changedAtMs: number;
  displayName: string;
  maskedAccount: string;
}>;

type TransferIntent = Readonly<{
  id: string;
  version: number;
  tenantId: string;
  initiatedById: string;
  sourceId: string;
  sourceVersion: number;
  beneficiaryId: string;
  beneficiaryVersion: number;
  beneficiaryFingerprint: string;
  bankId: string;
  amountMinor: number;
  currency: "VND";
  bindingDigest: string;     // generated by server canonical encoder/hash
  expiresAtMs: number;
  policyVersion: string;
  status: TransferStatus;
}>;

type Decision = Readonly<{
  effect: "Permit" | "Deny" | "Indeterminate" | "StepUpRequired";
  reason: string;
}>;

const permit = (reason: string): Decision =>
  ({ effect: "Permit", reason });
const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const uncertain = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });
const requireStepUp = (reason: string): Decision =>
  ({ effect: "StepUpRequired", reason });

const APPROVAL_MFA_WINDOW_MS = 5 * 60_000;

function hasRecentMfa(ctx: VerifiedRequestContext): boolean {
  const verifiedAt = ctx.mfaVerifiedAtMs;
  return typeof verifiedAt === "number" &&
    Number.isFinite(ctx.nowMs) && Number.isFinite(verifiedAt) &&
    verifiedAt <= ctx.nowMs &&
    ctx.nowMs - verifiedAt <= APPROVAL_MFA_WINDOW_MS;
}
```

`instrumentFingerprint` is neither a raw account number nor a client-computed secret/account value. If using a hash as a fingerprint, normalize bank and account identifiers strictly per contract, choose appropriate sensitive-data protections (such as a vault reference token or keyed fingerprint), and protect metadata too since fingerprints can link accounts. Never use a display hash to **verify a beneficiary** without registry authority.

### 14.2. Why store version and fingerprint?

Suppose the backend stores only `beneficiaryId`. An operator with `beneficiary:update` changes `BEN-42` from account A to B under the same ID. If the worker looks up the **latest** BEN-42 and uses B, approval A turns into approval B. `beneficiaryVersion + instrumentFingerprint + bankId` form a **binding** tuple compared against the confirmed snapshot.

`sourceVersion` may be needed when source account permissions, status, or owner/tenant change; relying on source version alone does not replace live permission checks in the entitlement service. `policyVersion` helps detect approvals created under outdated policies needing review, yet **policy migration/revalidation** requires explicit rules—never assume every old version is Permit.

## 15. TypeScript: Policy for approving the exact transaction target

### 15.1. Checking all mandatory attributes

```ts
function decideApproveTransfer(
  actor: ActorFacts,
  ctx: VerifiedRequestContext,
  source: SourceAccount,
  target: Beneficiary,
  intent: TransferIntent,
): Decision {
  // Demo validation: production adapters must also enforce full schemas,
  // parameters, money/currency rules, and trust provenance per fact source.
  if (!actor.id || !ctx.actorId || !ctx.tenantId ||
      !source.id || !target.id || !intent.id ||
      !intent.initiatedById || !intent.bindingDigest ||
      !target.instrumentFingerprint || !target.bankId ||
      !Array.isArray(actor.memberTenantIds) ||
      !Number.isFinite(ctx.nowMs) ||
      !Number.isFinite(intent.expiresAtMs) ||
      !Number.isSafeInteger(intent.amountMinor) ||
      intent.amountMinor <= 0 ||
      !Number.isSafeInteger(intent.version) || intent.version < 1 ||
      !Number.isSafeInteger(source.version) || source.version < 1 ||
      !Number.isSafeInteger(target.version) || target.version < 1)
    return uncertain("required_attribute_invalid");

  if (!ctx.sessionValid || !actor.active ||
      actor.id !== ctx.actorId)
    return deny("actor_or_session_invalid");

  if (!actor.memberTenantIds.includes(ctx.tenantId) ||
      intent.tenantId !== ctx.tenantId ||
      source.tenantId !== ctx.tenantId ||
      target.tenantId !== ctx.tenantId)
    return deny("tenant_or_registry_scope_mismatch");

  const permissions = actor.permissionsByTenant[ctx.tenantId];
  const sourceScope =
    actor.approvableSourceIdsByTenant[ctx.tenantId];
  const limit =
    actor.approvalLimitVndMinorByTenant[ctx.tenantId];
  if (!Array.isArray(permissions) || !Array.isArray(sourceScope) ||
      !Number.isSafeInteger(limit) || limit <= 0)
    return uncertain("entitlement_or_limit_unavailable");

  if (!permissions.includes("transfer:approve"))
    return deny("function_permission_missing");
  if (!sourceScope.includes(source.id))
    return deny("source_not_in_approval_scope");
  if (actor.id === intent.initiatedById)
    return deny("maker_checker_violation");

  if (source.status !== "active" ||
      intent.sourceId !== source.id ||
      intent.sourceVersion !== source.version ||
      source.currency !== intent.currency)
    return deny("source_binding_or_state_changed");

  if (target.status !== "verified" ||
      intent.beneficiaryId !== target.id ||
      intent.beneficiaryVersion !== target.version ||
      intent.beneficiaryFingerprint !==
        target.instrumentFingerprint ||
      intent.bankId !== target.bankId)
    return deny("transaction_target_changed_or_blocked");

  if (intent.currency !== "VND" ||
      intent.amountMinor > limit)
    return deny("currency_or_amount_not_authorized");

  if (intent.status !== "pending_approvals" ||
      ctx.nowMs >= intent.expiresAtMs)
    return deny("intent_not_approvable");

  if (!hasRecentMfa(ctx))
    return requireStepUp("fresh_assurance_required");

  return permit("exact_target_approval_conditions_satisfied");
}
```

**This function only returns whether an approval may be granted for the intent**; it does not prove the actor signed a digest-bound challenge. The PEP must verify the **approval proof** separately (Section 16), and the database must store the approval **against the exact intent/version/digest** inside a transaction (Section 19).

Furthermore, the demo intentionally simplifies **source authorization** to a list of source IDs the approver may approve. Production systems must also check per-currency limits, cost centers, source ownership, risk, beneficiary lifecycle, daily cumulative limits, separation of duties, AML/compliance status, approval counts, and policy obligations. If a mandatory attribute is missing or the PIP is unresponsive, never default to Permit.

### 15.2. Creating an intent differs from approving an intent

`transfer:create` permits proposing a transaction; it does not prove the creator may approve it. The intent-creation service must **independently resolve** canonical source and beneficiary from the DB/PIP, validate amount/currency, verify the creator's tenant/source scope, and record a frozen snapshot. Afterward, creator and approvers execute distinct actions.

```ts
// Pseudocode: trusted context created by middleware, client inputs constrained.
async function createTransfer(req: HttpRequest) {
  const ctx = await requireVerifiedRequestContext(req);
  const amount = parseSafeMoneyMinor(req.body.amountMinor);
  const sourceId = parseSourceId(req.body.sourceId);
  const beneficiaryId = parseBeneficiaryId(req.body.beneficiaryId);
  if (!amount || !sourceId || !beneficiaryId)
    return invalidRequest();

  const actor = await subjectPip.loadCurrent(ctx.actorId);
  const source = await sourceStore.loadForTenant(
    sourceId, ctx.tenantId,
  );
  const beneficiary = await beneficiaryRegistry.loadForTenant(
    beneficiaryId, ctx.tenantId,
  );
  if (!actor || !source || !beneficiary)
    return notFoundOrDenied();

  const decision = await canCreateExactTransfer({
    actor, ctx, source, beneficiary,
    amountMinor: amount, currency: "VND",
  });
  if (decision.effect !== "Permit")
    return mapDenyOrStepUp(decision);

  // Server creates transaction intent, binding digest,
  // target snapshot, and pending_confirmation state.
  const intent = await transferIntents.createFrozen({
    createdById: actor.id, tenantId: ctx.tenantId,
    source, beneficiary, amountMinor: amount, currency: "VND",
    expectedPolicyVersion: await policyVersionFromTrustedAuthority(),
  });
  return created({ intentId: intent.id, version: intent.version });
}
```

The code above is **pseudocode**: helpers such as `canCreateExactTransfer`, `policyVersionFromTrustedAuthority`, and `createFrozen` require real implementations, validation, and transactions/idempotency. In a real system, the policy version should come from the PDP/PAP metadata of the **decision actually used**, never from an independent source that could change versions mid-step and attach the wrong version. This lesson cleanly separates **create** vs. **approve** decisions so one broad permission is never abused.

## 16. Verifying confirmation proofs without trusting frontend flags

A confirmation API should never look like:

```json
{
  "intentId": "TX-87",
  "approverId": "user:mai",
  "amountMinor": 150000000,
  "targetId": "BEN-99",
  "confirmed": true,
  "mfa": "passed"
}
```

This command lacks cryptographic/challenge evidence and lets the client assert identity, target, and assurance. A safer contract is:

```ts
type VerifiedConfirmationProof = Readonly<{
  actorId: string;
  intentId: string;
  intentVersion: number;
  bindingDigest: string;
  challengeId: string;
  verifiedAtMs: number;
}>;

interface ConfirmationVerifier {
  verifyAndConsume(input: {
    actorId: string;
    intentId: string;
    intentVersion: number;
    challengeResponse: unknown;
  }): Promise<VerifiedConfirmationProof | null>;
}

function bindsExactIntent(
  proof: VerifiedConfirmationProof,
  actorId: string,
  intent: TransferIntent,
): boolean {
  return proof.actorId === actorId &&
    proof.intentId === intent.id &&
    proof.intentVersion === intent.version &&
    proof.bindingDigest === intent.bindingDigest &&
    Number.isFinite(proof.verifiedAtMs);
}
```

`ConfirmationVerifier` is a **trusted security component** that must genuinely verify origin/RP or issuer/audience per chosen technology, challenges issued for that exact actor and intent, cryptographic responses, expiry, session/assurance, unused nonces, and **consume atomically** before returning `VerifiedConfirmationProof`. **Never construct `VerifiedConfirmationProof` by casting client JSON.** `bindsExactIntent` only checks correspondence of an **already verified proof**, not cryptographic verification itself.

If the system uses out-of-band or signing devices displaying transaction details, the verifier must also prove the trusted display bound the exact target/amount per contract. When using standard browser WebAuthn, do not interpret the proof as "the user visually saw the right bank" if the UI lacks a trusted display.

### Handling target edits while a challenge is open

```text
T1  Browser displays TX-87 version 1 / BEN-42.
T2  Server issues challenge for digest H1.
T3  Another actor edits beneficiary → BEN-42 version 4.
T4  User completes old challenge H1.
T5  PEP checks current beneficiary vs intent snapshot.
    => Deny/review; do not approve new destination.
```

Even when the proof matches H1, **the current target must remain valid**, and policy may force reissuing the intent. Never update the intent digest at T3 while still accepting proof H1 via fallback.

## 17. Service PEP: Approvals bound to the exact intent

An approval handler must **load the intent from the server**, recompute/match bindings via trusted sources, check PIP/PDP, and consume the proof. Execution order can be optimized, provided no approval commits against an altered snapshot.

```ts
interface ActorPip {
  loadCurrent(id: string): Promise<ActorFacts | null>;
}

interface PaymentStore {
  loadIntentInTenant(
    id: string, tenantId: string,
  ): Promise<TransferIntent | null>;
  loadSourceInTenant(
    id: string, tenantId: string,
  ): Promise<SourceAccount | null>;
  loadBeneficiaryInTenant(
    id: string, tenantId: string,
  ): Promise<Beneficiary | null>;
  saveApprovalIfUnchanged(input: {
    intent: TransferIntent;
    actorId: string;
    proof: VerifiedConfirmationProof;
    expectedBeneficiaryVersion: number;
    expectedSourceVersion: number;
  }): Promise<"approved" | "stale_or_duplicate">;
}

type ApprovalResult =
  | { kind: "approved" }
  | { kind: "denied" }
  | { kind: "step_up_required" }
  | { kind: "not_found_or_denied" }
  | { kind: "stale_or_duplicate" }
  | { kind: "unavailable" };

class TransferApprovalService {
  constructor(
    private readonly actors: ActorPip,
    private readonly store: PaymentStore,
    private readonly verifier: ConfirmationVerifier,
  ) {}

  async approve(
    ctx: VerifiedRequestContext,
    proposedIntentId: string,
    challengeResponse: unknown,
  ): Promise<ApprovalResult> {
    if (!ctx.sessionValid || !ctx.actorId || !ctx.tenantId ||
        !/^TX-[0-9]{1,12}$/.test(proposedIntentId))
      return { kind: "denied" };

    let intent: TransferIntent | null;
    let actor: ActorFacts | null;
    try {
      [intent, actor] = await Promise.all([
        this.store.loadIntentInTenant(proposedIntentId, ctx.tenantId),
        this.actors.loadCurrent(ctx.actorId),
      ]);
    } catch {
      return { kind: "unavailable" };
    }
    if (!intent || !actor) return { kind: "not_found_or_denied" };

    let source: SourceAccount | null;
    let target: Beneficiary | null;
    try {
      [source, target] = await Promise.all([
        this.store.loadSourceInTenant(intent.sourceId, ctx.tenantId),
        this.store.loadBeneficiaryInTenant(
          intent.beneficiaryId, ctx.tenantId,
        ),
      ]);
    } catch {
      return { kind: "unavailable" };
    }
    if (!source || !target) return { kind: "denied" };

    const decision = decideApproveTransfer(
      actor, ctx, source, target, intent,
    );
    if (decision.effect === "StepUpRequired")
      return { kind: "step_up_required" };
    if (decision.effect !== "Permit")
      return { kind: "denied" };

    // Only a trusted verifier creates VerifiedConfirmationProof.
    let proof: VerifiedConfirmationProof | null;
    try {
      proof = await this.verifier.verifyAndConsume({
        actorId: ctx.actorId,
        intentId: intent.id,
        intentVersion: intent.version,
        challengeResponse,
      });
    } catch {
      return { kind: "unavailable" };
    }
    if (!proof || !bindsExactIntent(proof, ctx.actorId, intent))
      return { kind: "denied" };

    try {
      // Repository must re-check intent/status/version/digest,
      // beneficiary/source, and approver independence inside transaction.
      const outcome = await this.store.saveApprovalIfUnchanged({
        intent, actorId: ctx.actorId, proof,
        expectedBeneficiaryVersion: target.version,
        expectedSourceVersion: source.version,
      });
      return outcome === "approved"
        ? { kind: "approved" }
        : { kind: "stale_or_duplicate" };
    } catch {
      return { kind: "unavailable" };
    }
  }
}
```

**Intentional limitations of this example:** Omits auditing, policy risk obligations, approval counts, consent UI, issuer verification, provider settlement, entitlement revisions, and mechanisms tying source/target state across DBs if located in separate services. The code illustrates the **mandatory contract** between service PEP, verifier, and repository, not a complete production implementation.

More importantly, calling `verifyAndConsume` **before** the approval persistence transaction can leave a challenge consumed if saving fails. That is **fail-safe** (the user must request a fresh challenge), never a justification for reusing challenges. You may design reservation/atomic consumption alongside persistence if sharing a datastore or using an idempotent proof log; never apply a consumed confirmation to another command.

## 18. Which data must clients never decide themselves?

| Client-sent data | Facts the server must verify |
|---|---|
| `beneficiaryId` | Registry record in right tenant, status, version, instrument fingerprint |
| `sourceId` | Canonical source account, active, owner/cost center, debit permission |
| `amountMinor/currency` | Safe parsing, limits, currency/rules, snapshot/version |
| `approval=true` | Actual valid actor and approval proof bound to exact digest |
| `approverId` | From verified identity/session, never payload |
| `tenantId` | Verified membership, context, and source/registry scope |
| `approvedVersion` | DB intent version, never trust client-supplied version numbers |
| `targetAccountNumber` | Used only in dedicated verified registration flows; never overrides beneficiary snapshot |
| `providerPaymentId` | Authenticated provider response/callback bound to intent and amount/target |
| `riskLevel` | From authoritative risk engine/PIP |
| `feeOverride` | Pricing/approval policy; if altering total debit, must belong to binding |

A client may certainly **propose** amount/beneficiary during draft creation. However, **values used at execution must come from the frozen, authorized intent**, never from fresh parameters sent in an execution POST.

## 19. PostgreSQL: Schema for storing target bindings and approvals

One implementation approach stores the **server-side intent snapshot** and approvals bound to **exact version/digest**. The SQL below is an **illustrative** schema, omitting complete foreign keys, account tables, payment data encryption, RLS, encryption at rest, retention, and provider constraints.

```sql
CREATE TABLE payment_beneficiaries (
  id                     TEXT NOT NULL,
  tenant_id              TEXT NOT NULL,
  bank_id                TEXT NOT NULL,
  instrument_fingerprint TEXT NOT NULL,
  status                 TEXT NOT NULL
                           CHECK (status IN ('verified','pending','blocked')),
  version                BIGINT NOT NULL CHECK (version >= 1),
  changed_at             TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE transfer_intents (
  id                       TEXT PRIMARY KEY,
  tenant_id                TEXT NOT NULL,
  initiated_by_id          TEXT NOT NULL,
  source_id                TEXT NOT NULL,
  source_version           BIGINT NOT NULL,
  beneficiary_id           TEXT NOT NULL,
  beneficiary_version      BIGINT NOT NULL,
  beneficiary_fingerprint  TEXT NOT NULL,
  bank_id                  TEXT NOT NULL,
  amount_minor             BIGINT NOT NULL CHECK (amount_minor > 0),
  currency                 CHAR(3) NOT NULL,
  intent_version           BIGINT NOT NULL CHECK (intent_version >= 1),
  binding_digest           TEXT NOT NULL,
  policy_version           TEXT NOT NULL,
  required_approvals       INT NOT NULL CHECK (required_approvals >= 1),
  status                   TEXT NOT NULL
                           CHECK (status IN (
                             'pending_confirmation', 'pending_approvals',
                             'authorized', 'executing',
                             'submitted_to_provider', 'applied',
                             'rejected', 'cancelled'
                           )),
  created_at               TIMESTAMPTZ NOT NULL,
  expires_at               TIMESTAMPTZ NOT NULL,
  idempotency_key          TEXT NOT NULL,
  request_fingerprint      TEXT NOT NULL,
  FOREIGN KEY (tenant_id, beneficiary_id)
    REFERENCES payment_beneficiaries (tenant_id, id),
  UNIQUE (tenant_id, initiated_by_id, idempotency_key),
  CHECK (expires_at > created_at)
);

CREATE TABLE transfer_approvals (
  transfer_id       TEXT NOT NULL
                    REFERENCES transfer_intents (id),
  tenant_id         TEXT NOT NULL,
  intent_version    BIGINT NOT NULL,
  binding_digest    TEXT NOT NULL,
  approver_id       TEXT NOT NULL,
  proof_reference   TEXT NOT NULL UNIQUE,
  policy_version    TEXT NOT NULL,
  approved_at       TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (transfer_id, intent_version, approver_id)
);

CREATE INDEX transfer_approvals_binding_idx
ON transfer_approvals (transfer_id, intent_version, binding_digest);
```

**Schema note:** `transfer_approvals` must be written **only through an authoritative service**, checking exact `tenant_id` from the intent and proof evidence. Foreign key `transfer_id` alone does not enforce tenant consistency; a production model can add corresponding composite foreign keys and unique constraints. `binding_digest` must not be treated as a password or standalone authorization token; security comes from **proof creation/verification, write locks, and DB permissions**, not merely text columns.

### "Immutable" intent is more than a column name

A schema can store a snapshot, yet if runtime DB credentials allow `UPDATE transfer_intents SET beneficiary_id=...`, immutability is broken. Defense in depth:

1. Separate DB privileges: runtime may only invoke state-machine-allowed operations/columns, with no arbitrary updates to intent fields.
2. Check before and after inside transactions; if target/amount must change, create a **new intent version** or new record rather than mutating issued approvals.
3. Enforce invariants via appropriate transition functions/triggers, audit modifications, and verify source/beneficiary versions.
4. Immutable snapshots can be stored as **append-only versions** for traceability; avoid silently "updating to latest" in a way that invalidates digests.
5. Separate DB permissions of the beneficiary-updating service, the approval-writing service, and the provider-calling service.

**Never store raw account numbers in message logs/outboxes** unnecessarily; use vault/token references and minimal metadata. Still, the worker must have a secure path to fetch the **exact authorized account**—never sending just a masked account or nickname.

## 20. Atomic approval: Never count signatures from another transaction version

When the server receives a valid proof for TX-87/version 1/digest H1, the database must ensure the **intent has not changed** and beneficiary/source remain valid:

```sql
BEGIN;

-- SQL pseudocode: lock intent and rows in the same database.
SELECT t.id, t.tenant_id, t.intent_version, t.binding_digest,
       t.source_id, t.beneficiary_id,
       t.beneficiary_version, t.beneficiary_fingerprint,
       t.status, t.expires_at
FROM transfer_intents AS t
JOIN payment_beneficiaries AS b
  ON b.tenant_id = t.tenant_id AND b.id = t.beneficiary_id
WHERE t.id = :trustedIntentId
  AND t.tenant_id = :verifiedTenantId
  AND t.intent_version = :proofIntentVersion
  AND t.binding_digest = :verifiedProofDigest
  AND t.status = 'pending_approvals'
  AND t.expires_at > CURRENT_TIMESTAMP
  AND b.version = t.beneficiary_version
  AND b.instrument_fingerprint = t.beneficiary_fingerprint
  AND b.bank_id = t.bank_id
  AND b.status = 'verified'
FOR UPDATE OF t
FOR SHARE OF b;

-- Service checks exactly one intent, current source validity,
-- actor holds transfer:approve, no self-approval, unused proof.
-- If any check fails: ROLLBACK.

INSERT INTO transfer_approvals (
  transfer_id, tenant_id, intent_version, binding_digest,
  approver_id, proof_reference, policy_version, approved_at
)
VALUES (
  :trustedIntentId, :verifiedTenantId, :proofIntentVersion,
  :verifiedProofDigest, :verifiedApproverId,
  :verifiedUniqueProofReference, :policyVersion, CURRENT_TIMESTAMP
)
ON CONFLICT DO NOTHING;

-- 0 rows due to duplicate/reused proof MUST NOT count as a new approval.
-- Commit only when all conditions/invariants pass.
COMMIT;
```

This is **not a turnkey runnable script**: comments mark application branching and source validation, while correctness depends on checking affected row counts and rolling back. To lock source state in the same database, query/lock the source row and check version/active/currency; if the source resides in another service, **a PostgreSQL transaction cannot be atomic with that service**. When source/target live in separate DBs, designs need grant/version/consistency windows and execution-time rechecks.

### Meaningfully checking approval counts

```sql
SELECT COUNT(DISTINCT a.approver_id) AS matched_approvals
FROM transfer_approvals AS a
JOIN transfer_intents AS t ON t.id = a.transfer_id
WHERE a.transfer_id = :trustedIntentId
  AND a.tenant_id = t.tenant_id
  AND a.intent_version = t.intent_version
  AND a.binding_digest = t.binding_digest
  AND a.policy_version = t.policy_version;
```

Conclude "sufficient approvals" only when `matched_approvals >= required_approvals` **and** every approval still satisfies policy: independent approvers, recognized grants/roles, assurance, unconsumed proofs, not the creator if maker-checker prohibits, valid scope/expiry. `COUNT` alone does not prove those conditions; a client-inserted `approved_at` row is never a valid approval.

### Target changes while awaiting approvals

```text
TX-87 v1, digest H1, beneficiary version 3
  Approval A: H1
  Approval B: pending

Beneficiary changes to version 4
  → A is no longer eligible if policy requires current version
  → TX-87 must be marked stale/needs_reconfirmation
  → Never carry Approval A: H1 onto transfer v2/H2
```

For beneficiary updates in the same database, locks/versions and triggers/invalidations/outboxes can flag pending intents needing review. With data replication/eventual consistency, measure propagation lag rather than claiming every service sees revocations instantaneously just because a row changed.

## 21. Execution: Actual execution must preserve the authorized target

Sufficient approvals **do not themselves constitute moving money**. Workers hold powerful service credentials, so they must:

1. Verify producer/issuer and load the **intent ID from the authoritative store**, never trusting `targetAccount`, `currency`, or `authorized=true` in queue payloads.
2. Lock or claim the **exact intent version/digest**, checking `authorized` status and ensuring it is unexpired/unblocked/uncancelled.
3. Revalidate source account, beneficiary version/status/fingerprint, and system policies (per current authority or approved bounded grant).
4. Match valid approval counts **for the exact same digest**, never mixing versions; check SoD, approval expiry, and risk obligations.
5. Record an **idempotent** transition to `executing`/`ready_to_submit` alongside an outbox command carrying an idempotency reference.
6. Send only the **exact source, destination instrument token, and amount/currency** from the immutable snapshot to the provider; never use unapproved latest target data.
7. Verify response/callback comes from a trusted source, binding provider transaction ID, intent ID, amount, currency, destination/reference, and status.
8. Reconcile outcomes before marking `applied`; an HTTP timeout does not prove the provider never received the order.

### Finalizing via conditional transition

```sql
-- After Service PEP proves sufficient permissions and approvals.
-- This is a claim/transition step, not the provider call itself.
UPDATE transfer_intents AS t
SET status = 'executing'
WHERE t.id = :trustedIntentId
  AND t.tenant_id = :verifiedTenantId
  AND t.intent_version = :verifiedIntentVersion
  AND t.binding_digest = :verifiedBindingDigest
  AND t.status = 'authorized'
  AND t.expires_at > CURRENT_TIMESTAMP
  AND EXISTS (
    SELECT 1
    FROM payment_beneficiaries AS b
    WHERE b.tenant_id = t.tenant_id
      AND b.id = t.beneficiary_id
      AND b.version = t.beneficiary_version
      AND b.instrument_fingerprint = t.beneficiary_fingerprint
      AND b.bank_id = t.bank_id
      AND b.status = 'verified'
  )
RETURNING
  t.id, t.source_id, t.beneficiary_id,
  t.beneficiary_fingerprint, t.bank_id,
  t.amount_minor, t.currency, t.binding_digest;
```

**Updating 0 rows is not success.** `RETURNING` yields bound data, yet you must still resolve the **exact payout instrument** from the vault/provider matching the version/snapshot; never fetch a new account by beneficiary alias while silently ignoring the fingerprint. If the target changes between checking and claiming across separate DBs, use appropriate freshness/lock/reconciliation protocols; this SQL guards only the state visible in the local database.

### Do not hold database transactions open across external payment calls

A design must not open a PostgreSQL transaction, lock multiple rows, and wait seconds or minutes for a bank HTTP call. Instead:

```text
Transaction A:
  Lock intent + validate target and approvals
  Claim idempotent execution
  Commit durable execution state/outbox

Outbox / Worker:
  Consume exact bound command
  Verify execution lease/current authority per policy
  Call provider with provider idempotency key and exact target

Transaction B:
  Record verified provider outcome
  Transition applied/failed/pending, emit domain event
```

The gap between A and the provider call is always a **distributed consistency window**. For actions needing near-absolute revocation, design an **execution gate/recheck right before dispatch** and bound delays; never claim atomicity across PostgreSQL and a provider solely via an outbox.

### Provider idempotency and "unknown outcome" states

A provider may accept a transfer and time out before returning a response. If the worker resends a request with a **different idempotency key**, money could be sent twice. Reuse the same **provider idempotency key** properly scoped per provider contract, retain transaction references, reconcile outcomes, and ensure duplicate callbacks never mark `applied` twice.

Not all providers support exactly-once in the same way. If a provider lacks necessary idempotency mechanisms, enforce reconciliation/hold/manual review contracts commensurate with risk; **never blindly retry transfer orders**.

## 22. When targets or permissions change: Revalidation and revocation

High-risk actions often span seconds to hours. Meanwhile, events can occur:

```text
T1  Intent TX-87 v1 target BEN-42 v3 confirmed.
T2  Approver Mai approves digest H1.
T3  Beneficiary BEN-42 blocked due to fraud detection.
T4  Worker picks up outbox command TX-87.
T5  Provider has not yet been called.
```

Under the sample **current-target/current-authority** policy, T4/T5 must **Deny/Park**, refusing to transfer to BEN-42 even though approval was valid at T2. Proof of "approved the right target" does not mean **the target is still permitted now**.

### Freshness policies must be explicit

| Change type | Sample pre-execution behavior |
|---|---|
| Beneficiary changed account/bank | Reject old intent; rebind and re-approve |
| Beneficiary blocked/revoked | Reject or hold, do not execute |
| Beneficiary changed display name while account unchanged | Policy decides whether to invalidate; do not treat as account swap |
| Source account closed/limit lost | Reject/hold; never pick another source |
| Actor/approver lost role before execution | Current authority: recheck and Deny; bounded grant: check TTL/revocation |
| Amount/currency/fees affecting obligations changed | New intent/digest/approval if required by policy |
| Transaction state already applied/cancelled | Never apply twice or resurrect cancelled |
| Approval expired | Exclude stale approval from current authorization |
| Risk policy version changed | Re-evaluate/re-approve or run approved migration; never auto-Permit |
| Service/broker temporarily loses PIP connection | Indeterminate, do not move funds |

**Not every target event demands identical handling.** Fixing a diacritic in a display name may leave the payment instrument intact, whereas under policies requiring name-to-account matching it may require review. Classify **security-relevant target fields** and version intentionally rather than reacting identically to every edit or silently ignoring edits.

### Revoking after dispatch to provider

Once a provider accepts a transaction, revoking a role or blocking a beneficiary **does not automatically cancel the transfer**. Depending on provider/state, a cancel/recall request may be sent, requiring `transfer:cancel` checks, source rights, transaction ID, settlement state, and legal/provider limits. Audits must never rewrite history to "never sent"; reconcile and resolve consequences per workflow.

## 23. Tenant, source, target, and service identity in microservices

A payment service may receive requests via an API Gateway or internal RPC. Checking only the `finance-api` service credential while trusting `approvedTarget` from JSON turns the service into a **confused deputy**: unauthorized users abuse the service's broad credential to send to the wrong destination.

### Two identity layers

- **Caller workload:** which service calls the RPC/queue; authenticated via mTLS/workload tokens, issuer/audience, and transport ACLs.
- **Business actor/principal:** which user/approver or system workflow was authorized on the **intent/source/target**. Actor and principal must be propagated with binding or looked up from server-issued sources; never trust client-asserted `X-Approver: admin`.

A worker with technical credentials to call a provider **must not** blindly execute every transaction. It must verify the intent holds sufficient approvals, target snapshot, actor/grant, and state.

### Tenant boundaries of the beneficiary registry

```sql
SELECT id, tenant_id, bank_id,
       instrument_fingerprint, version, status
FROM payment_beneficiaries
WHERE id = :candidateBeneficiaryId
  AND tenant_id = :verifiedTenantId;
```

`tenant_id` here is the **tenant owning the beneficiary record**, not necessarily "the tenant of the external recipient bank account." Even when paying external accounts, beneficiaries must be managed/verified by the active tenant per policy. Never let tenant alpha guess and reference tenant beta's beneficiary records merely because they share an account number or know the ID.

### A valid target can be used for the wrong action type

Beneficiary BEN-42 might be allowed to receive a **refund** from an original payment yet forbidden to receive an **arbitrary payout**. Distinguish:

- `refund:issue` where the target may be constrained to the original payment instrument or refund-policy-approved destinations.
- `transfer:execute` with a verified beneficiary and full approvals.
- `export:deliver` with target address/email/bucket, domain allowlist, and classification.
- `user_role:assign` with target user/role/grantability.

**Target authorization is an actor–action–target–resource–context tuple**, not a single `beneficiary.verified=true` flag valid across all features.

### Non-monetary example: Target of a role grant

```text
Intent: GRANT_ROLE
  actor      = tenant_admin@alpha
  targetUser = U7
  targetRole = billing_admin
  targetTenant = alpha
  policyVersion = roles-v5
  intentDigest = H1
```

If the UI confirms granting `billing_viewer` to `U7` while the API executes `billing_admin` for `U9`, **transaction target substitution** causes privilege escalation. Bind **target user, target role, target tenant, action, and expiration**; verify the actor is allowed to grant **that specific role** to that user. Likewise, MFA reset must bind **target user and recovery destination**, not merely check a support role.

## 24. Fail closed, auditing, and controlling sensitive data

Not every unexecuted transaction is a `Deny`. It might reflect missing facts, expired challenges, target changes, or an accepted provider request with an unknown outcome:

| Result/incident | Correct behavior | What NOT to do |
|---|---|---|
| Missing `transfer:approve` | Deny, do not save approval | Fall back to generic admin role |
| Target outside tenant scope | Safe not-found/deny, leak no account | Return another tenant's beneficiary details |
| Beneficiary version differs from snapshot | Stale/needs reconfirmation | Update digest while preserving approvals |
| Valid MFA but proof not bound to intent | Deny/reconfirm | Reuse `mfa=true` across all transactions |
| PIP/PDP/registry unavailable | Indeterminate/park, no side effects | Use cached Permit indefinitely |
| Target blocked while pending | Reject/hold per policy | Transfer because "previously approved" |
| Insufficient approval count | Pending approvals | Auto-generate system approval |
| Duplicate challenge response | Reject/idempotent same operation per design | Reuse proof twice for another intent |
| Duplicate outbox delivery | Idempotent acknowledge, no second provider call | Create new provider request without idempotency |
| Provider timeout after dispatch | Unknown/pending + reconciliation | Assume failed and send money a second time |
| Unauthenticated provider callback | Reject/quarantine; no state change | Trust `status=success` payload |
| Cancel requested on applied intent | Follow provider/state policy; may be uncancellable | Delete audit or arbitrarily revert state |

### Three-tier auditing

1. **Intent creation/binding:** actor, tenant, action, source, encrypted/minimal target ID/version/fingerprint, amount/currency, digest, and policy version.
2. **Confirmation/approval decision:** real approver, challenge/proof reference, intent version/digest, assurance, SoD/risk, Permit/Deny, timestamp, and obligations.
3. **Execution outcome:** worker service identity, source/target bindings used, idempotency/provider reference, submission status, settlement/reconciliation, transaction state, and correlation ID.

```json
{
  "eventType": "transfer.authorization_decision",
  "requestId": "req-118",
  "intentId": "TX-87",
  "intentVersion": 1,
  "tenantId": "alpha",
  "actorId": "user:mai",
  "action": "transfer:approve",
  "sourceId": "SRC-7",
  "beneficiaryId": "BEN-42",
  "beneficiaryVersion": 3,
  "bindingDigestRef": "digest-ref-H1",
  "amountMinor": "150000000",
  "currency": "VND",
  "policyVersion": "payments-v7",
  "effect": "Permit",
  "operationOutcome": "approval_record_committed"
}
```

`bindingDigestRef` in audits can be a reference identifier instead of the raw digest if the digest correlates sensitive data. Never log full account numbers, payment instrument tokens, OTPs, passkey responses, access tokens, banking secrets, or full PII solely for debugging. Audits require RBAC/ABAC, retention, trace integrity, and view restrictions; never let someone who modified a beneficiary delete their own modification history.

### Transaction amounts and targets are also sensitive data

Even showing last-four digits or beneficiary names lets unauthorized viewers infer transactions, partner relationships, or budgets. `GET /transfers/:id` and `GET /transfers/:id/approvals` must enforce **transfer:view** on the specific intent, tenant, and field-level projections. `intentId`/`jobId`/`providerRef` are **lookup identifiers**, not default bearer grants.

### Cache protection and freshness

Never cache `Permit` solely by `actorId` or `transfer:approve` and reuse it for a new beneficiary. If caching decisions, keys must include actor/principal, tenant, action, intent ID/version/digest, source/target identity/version, amount/currency, session/assurance, policy/entitlement revision, and expiry. For high-risk transactions, policy may require **near-commit rechecks** instead of caching. When beneficiaries/roles/approvals are revoked, cached decisions must honor freshness commitments; never fall back to a stale-TTL cached Permit when the PIP fails.

### CSRF, XSS, and UI deception

CSRF defenses for cookie-based mutations, Content Security Policy, encoding, input validation, and XSS mitigation are vital complementary layers. **A CSRF token is not a target-bound approval**, and **XSS can rewrite UI content** causing users to review the wrong destination. High-risk confirmation designs should minimize the risk of one untrusted frontend component controlling both **displayed content** and **confirmation evidence**, especially under high risk.

## 25. Transaction target test matrix

Fixture setup:

- Tenant `alpha` has source account `SRC-7` (active, VND, version 2) and beneficiary `BEN-42` (verified, bank B1, instrument fingerprint A9, version 3); `BEN-99` is another beneficiary (fingerprint B8); `BEN-77` is blocked.
- Tenant `beta` has beneficiary `B-17`; Mai must not use registry record B-17 as belonging to alpha.
- User An created TX-87. Mai is an approver in alpha with `transfer:approve`, source scope SRC-7, limit sufficient for 150,000,000 VND, and fresh MFA.
- Intent `TX-87` has version 1, digest H1, source SRC-7/version 2, target BEN-42/version 3/fingerprint A9, amount 150,000,000 VND, status `pending_approvals`, unexpired.
- Moving to `authorized` requires sufficient independent approvals per policy matching exact digest/version; the execution worker has its own workload identity.

| ID | Scenario | Outcome to prove |
|---|---|---|
| T01 | Mai approves TX-87 with right target/version/digest, role, and MFA | Policy Permit and saves one approval for exact H1 |
| T02 | An with only `transfer:create` tries approving TX-87 | Does not automatically hold approve rights |
| T03 | Mai tries approving a transfer Mai created | Maker-checker Deny if policy forbids |
| T04 | Mai has approver role in alpha, sends request in beta | Alpha role invalid in beta |
| T05 | Mai approves with a different source outside SRC-7 scope | Approver permission does not cover all sources |
| T06 | Source SRC-7 is blocked/closed | Deny per source status |
| T07 | Source version changes after intent creation | Intent stale; revalidate or reissue per policy |
| T08 | Amount increases from 150M to 300M after confirmation | Digest/version differs; old approval invalid |
| T09 | Currency VND switched to USD | Deny; never treat numerically equal amounts as same transaction |
| T10 | Beneficiary BEN-42 changes bank B1 to B2 under same ID | Version/bank binding mismatch blocks |
| T11 | BEN-42 keeps ID while instrument fingerprint changes A9→B8 | Blocks target substitution |
| T12 | BEN-42 updates version 3→4 while awaiting approval | Reject/needs_reconfirm rather than using new target |
| T13 | BEN-42 blocked after receiving approval | Worker blocks before calling provider |
| T14 | BENEFICIARY record deleted/revoked | Never fall back to resolving destination from client payload |
| T15 | Client spoofs `beneficiaryId=B-17` from tenant beta | Tenant-scoped registry lookup rejects |
| T16 | Client uses display name "Minh An" of a different beneficiary | Name/alias never substitutes for canonical ID/instrument |
| T17 | Client sends account string dropping leading zeros and mismatches | Canonicalization follows real identifier, not integer cast |
| T18 | Client sends `approved=true`, `mfa=passed`, or `role=admin` | Server rejects self-asserted flags as proof |
| T19 | Client sends `approverId=ceo` in body | Actor comes from verified session/credential |
| T20 | Invalid session or inactive actor | Cannot approve intent |
| T21 | Mai's MFA older than policy window | StepUpRequired, approval not saved |
| T22 | Valid WebAuthn assertion for another challenge | Does not bind intent/digest; Deny |
| T23 | Challenge H1 for TX-87 used on TX-88 | Deny by intent ID/nonce |
| T24 | Challenge H1 used for version 2/H2 of TX-87 | Deny by exact version/digest |
| T25 | Consumed challenge re-submitted a second time | Grants no extra approval; no reuse |
| T26 | Challenge expired while approver role still valid | Deny, never auto-extend validity |
| T27 | Browser shows BEN-42 while backend receives BEN-99 due to XSS | Trusted display/binding test catches mismatch; MFA alone insufficient |
| T28 | Confirmation screen uses stale source data while server intent is newer | Never save approval on mismatched snapshot |
| T29 | Mai lacks permission to confirm a new beneficiary despite valid transfer scope | Risk/target policy enforces extra checks |
| T30 | Beneficiary recently changed account before cooling/reverification | Do not treat as previously verified |
| T31 | One approver signs H1, another signs H2 | Never sum approvals with different digests/versions |
| T32 | Same user signs H1 twice | Never counts as two independent approvers |
| T33 | Creator uses impersonation to generate second approval | Real/effective principal and SoD block |
| T34 | Approver role revoked before execution under current authority | Recheck Denies rather than trusting recorded approval blindly |
| T35 | Approval grant expired or revoked | Excluded from valid proofs |
| T36 | PIP entitlement times out or returns missing limit | Indeterminate/fail closed, never Permit |
| T37 | Target registry times out when worker checks destination | Park/safe retry; do not move money |
| T38 | Policy version changed after approval | Re-evaluate/migrate/reissue per defined rules |
| T39 | Worker receives queue payload listing BEN-99 instead of BEN-42 | Uses only exact frozen authoritative intent |
| T40 | Internal service mTLS valid yet lacks workflow execute permission | Service credential does not replace business authorization |
| T41 | Downstream token `aud` wrong for payment service | Reject token, never trust literal scope string |
| T42 | REST approve route guarded, GraphQL approve mutation unguarded | Integration test catches bypass |
| T43 | gRPC `Payment.Execute` called directly bypassing gateway | Payment service PEP still verifies target, actor/grant |
| T44 | Batch contains TX-87 and another unauthorized transaction | Per-intent target policy; no blanket approval |
| T45 | Generic PATCH alters `beneficiaryId` once TX-87 is approved | Disallow mutating frozen fields/retaining approvals |
| T46 | UPDATE intent from BEN-42 to BEN-99 without bumping version | DB/service invariant and audit test catch |
| T47 | SQL checks target v3 then worker uses latest BEN-42 v4 | Never use off-snapshot destination |
| T48 | Two workers claim TX-87 concurrently | Conditional state/locks prevent double execution |
| T49 | Duplicate outbox delivery after transfer applied | Idempotent acknowledge; no second provider call |
| T50 | Worker crashes after provider accepts, before recording status | Reconcile via provider reference/idempotency; no blind retry |
| T51 | Provider times out though transfer actually succeeded | Never mark failed and send a new order |
| T52 | Spoofed provider callback `status=success` | Authenticate callback/match reference, amount, destination |
| T53 | Authentic provider callback carries providerRef of another transfer | Never update wrong intent |
| T54 | Provider response has same target but different amount | Hold/reconcile, never mark applied |
| T55 | `applied` transfer receives `cancel` request from user | Follow cancel/provider state; never erase outcome |
| T56 | Admin updates beneficiary after provider already accepted | Audit and reconcile; never rewrite dispatched target history |
| T57 | Reader learns TX-87 ID and calls status/approval endpoint | `transfer:view`/object policy blocks unauthorized viewers |
| T58 | Cached Permit for TX-87 used for TX-88 or BEN-99 | Cache key/version/digest prevents reuse |
| T59 | Source tenant alpha and beneficiary registry tenant beta | Alpha role cannot pull beta record |
| T60 | Admin `user_role:assign` swaps target user U7→U9 after confirmation | Role-grant intent binding blocks target substitution |
| T61 | Admin allowed to grant roles in alpha targets platform admin role | Grantability/role scope blocks escalation |
| T62 | Refund F-1 redirected to account disallowed by refund policy | Refund target policy independent from payout |
| T63 | Export job destination changed from internal bucket to unknown URL | Destination/purpose/field policy and rebinding block |
| T64 | MFA reset confirmed for U7 yet API swaps target to U9 | Target user/credential destination binding blocks |
| T65 | Mandatory audit fails to write before approval | Fails to commit per fail-closed policy |
| T66 | Approval Permit yet conditional DB INSERT creates 0 rows | Outcome never reported as approved |
| T67 | Transaction claim returns 0 rows due to stale target/version | Produces no provider side effects |
| T68 | Valid beneficiary and small amount, right actor scope, insufficient approvals | Does not execute despite all other checks passing |
| T69 | Transfer with full target binding, approvals, and current authority | Claims and submits **exact intent** once |
| T70 | Transfer has valid verified external target outside org | Do not misapply "destination account must be internal tenant"; enforce proper beneficiary policy |

### Evaluation must inspect data and side effects, not merely HTTP status

For **Deny** cases, verify `transfer_approvals` did not grow erroneously, `transfer_intents` did not advance to authorized/executing/applied, outbox emitted no valid transfer event, the provider received zero orders, and no unauthorized target data leaked to the client. For **Permit** cases, verify approved digest/version, actual dispatched source/target/amount, provider idempotency reference, reconciliation state, and audit logs.

Race cases such as T10/T12/T47/T48 must mutate data **between** load and commit rather than running sequentially. Provider cases such as T50/T51 must simulate timeouts post-accept, duplicate callbacks, and asynchronous settlements. Cases T60–T64 show that target binding equally applies to **non-monetary** high-risk actions.

**An implementation that denies every transaction will not be considered correct.** You need both successful cases with valid targets (T01/T69/T70) and denied cases with the same actor/tenant but altered targets to validate BOLA, substitution, and workflow controls.

## 26. TypeScript unit tests and integration testing

The following cases use the types and functions from Sections 14–17 with Jest/Vitest `expect` syntax. These are **unit tests for policy and binding of already-verified proofs**, not real cryptography tests or end-to-end payment workflows.

### 26.1. Fixtures for source, target, intent, and actor

```ts
const NOW = 1_800_000_000_000;

const mai: ActorFacts = {
  id: "user:mai",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["transfer:approve"],
  },
  approvableSourceIdsByTenant: {
    alpha: ["SRC-7"],
  },
  approvalLimitVndMinorByTenant: {
    alpha: 200_000_000,
  },
};

const ctx: VerifiedRequestContext = {
  actorId: "user:mai",
  tenantId: "alpha",
  sessionValid: true,
  mfaVerifiedAtMs: NOW - 60_000,
  nowMs: NOW,
  requestId: "req-118",
};

const source: SourceAccount = {
  id: "SRC-7",
  tenantId: "alpha",
  status: "active",
  currency: "VND",
  version: 2,
  costCenterId: "CC-1",
};

const beneficiary: Beneficiary = {
  id: "BEN-42",
  tenantId: "alpha",
  status: "verified",
  bankId: "B1",
  instrumentFingerprint: "A9",
  version: 3,
  changedAtMs: NOW - 30 * 86_400_000,
  displayName: "Minh An",
  maskedAccount: "****4821",
};

const intent: TransferIntent = {
  id: "TX-87",
  version: 1,
  tenantId: "alpha",
  initiatedById: "user:an",
  sourceId: "SRC-7",
  sourceVersion: 2,
  beneficiaryId: "BEN-42",
  beneficiaryVersion: 3,
  beneficiaryFingerprint: "A9",
  bankId: "B1",
  amountMinor: 150_000_000,
  currency: "VND",
  bindingDigest: "H1",
  expiresAtMs: NOW + 5 * 60_000,
  policyVersion: "payments-v7",
  status: "pending_approvals",
};
```

### 26.2. Testing function, tenant, target, version, and assurance

```ts
// Permit exact approved parameter set.
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary, intent,
).effect).toBe("Permit");

// Missing function permission even when beneficiary is valid.
expect(decideApproveTransfer(
  { ...mai, permissionsByTenant: { alpha: [] } },
  ctx, source, beneficiary, intent,
).effect).toBe("Deny");

// Cannot borrow tenant alpha permissions for beta.
expect(decideApproveTransfer(
  mai, { ...ctx, tenantId: "beta" },
  source, beneficiary, intent,
).effect).toBe("Deny");

// Cannot self-approve own transfer order.
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary,
  { ...intent, initiatedById: "user:mai" },
).effect).toBe("Deny");

// Approving another source outside actor scope.
expect(decideApproveTransfer(
  mai, ctx, { ...source, id: "SRC-99" },
  beneficiary, { ...intent, sourceId: "SRC-99" },
).effect).toBe("Deny");

// Cannot approve over limit.
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary,
  { ...intent, amountMinor: 300_000_000 },
).effect).toBe("Deny");

// Changing account number under same beneficiary ID is also invalid.
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, instrumentFingerprint: "B8" },
  intent,
).effect).toBe("Deny");

// Changing BEN-42 version in registry.
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, version: 4 },
  intent,
).effect).toBe("Deny");

// Blocked target, wrong bank, or changed source version.
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, status: "blocked" }, intent,
).effect).toBe("Deny");
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, bankId: "B2" }, intent,
).effect).toBe("Deny");
expect(decideApproveTransfer(
  mai, ctx, { ...source, version: 3 }, beneficiary, intent,
).effect).toBe("Deny");

// Without fresh MFA, cannot approve.
expect(decideApproveTransfer(
  mai, { ...ctx, mfaVerifiedAtMs: NOW - 20 * 60_000 },
  source, beneficiary, intent,
).effect).toBe("StepUpRequired");

// Expired or invalid state for approval.
expect(decideApproveTransfer(
  mai, { ...ctx, nowMs: NOW + 6 * 60_000 },
  source, beneficiary, intent,
).effect).toBe("Deny");
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary,
  { ...intent, status: "applied" },
).effect).toBe("Deny");

// Missing mandatory PIP attribute must not Permit.
expect(decideApproveTransfer(
  { ...mai, approvalLimitVndMinorByTenant: {} },
  ctx, source, beneficiary, intent,
).effect).toBe("Indeterminate");
```

### 26.3. Testing verifier-validated proofs

```ts
const proof: VerifiedConfirmationProof = {
  actorId: "user:mai",
  intentId: "TX-87",
  intentVersion: 1,
  bindingDigest: "H1",
  challengeId: "challenge-101",
  verifiedAtMs: NOW,
};

expect(bindsExactIntent(proof, "user:mai", intent))
  .toBe(true);

// Approval for another version/target cannot be reused.
expect(bindsExactIntent(
  { ...proof, bindingDigest: "H2" },
  "user:mai", intent,
)).toBe(false);
expect(bindsExactIntent(
  { ...proof, intentVersion: 2 },
  "user:mai", intent,
)).toBe(false);
expect(bindsExactIntent(
  { ...proof, intentId: "TX-88" },
  "user:mai", intent,
)).toBe(false);
expect(bindsExactIntent(
  { ...proof, actorId: "user:an" },
  "user:mai", intent,
)).toBe(false);
```

**Note:** Testing `bindsExactIntent` is only meaningful when `proof` genuinely originates from a **verifier that checked challenge/nonce/signature/issuer and consumed atomically**. Constructing a proof object manually in a test checks the matching helper, **not that WebAuthn or a trusted display verified the right user**. Test the verifier separately against forged challenges, replays, wrong RP/origin, expired challenges, and requests carrying another actor's proof.

### 26.4. How should integration tests run?

Use at least two actors/tenants, two beneficiaries, two source accounts, and a worker/provider stub:

1. **Create valid intent:** service resolves BEN-42 version 3/fingerprint A9, freezing source/target/amount/currency into snapshot, digest, and DB record.
2. **Approve H1:** obtain a verifier-accepted confirmation proof; insert approval for exact TX-87/version 1; verify DB contains exactly one row for the actor.
3. **Swap target before approve:** update beneficiary account to version 4 after issuing challenge H1; confirm approval/transition is blocked.
4. **Swap target after approve:** gather full approvals for H1 then modify beneficiary; worker must halt/hold before calling provider per current-target policy.
5. **Modify amount on client:** submit higher amount via REST/GraphQL/queue execute; provider stub must never receive an amount differing from the intent.
6. **Complete approvals:** distinct approvers sign **the same digest H1**; state transitions validly and outbox receives one execution command.
7. **Duplicate delivery:** deliver outbox twice, have two workers claim concurrently; provider calls/effects must obey idempotency contract.
8. **Crash/timeout:** provider stub accepts request yet returns timeout; worker must not send a new transfer with another key and must reconcile.
9. **External callback:** test forged callbacks, mismatched provider references, and differing amount/currency/target; must not erroneously mark TX-87 applied.
10. **Revoke/blocked:** revoke approver role, block beneficiary, close source account, or change policy version between enqueue and execution; zero off-policy effects.
11. **Field leakage:** GET intent/status/approval and logs leak no account numbers, PII, or out-of-scope transactions.
12. **User-visible confirmation:** verify source-of-truth target info displayed, invalidation on data changes, and trusted display controls if required by risk policy.

A test asserting only `POST /approve → 200` **cannot verify** transaction targets. You must inspect **intents, approvals, outbox, provider requests, and audit outcomes** to verify exact destinations. Against real payment providers, use authorized sandboxes and contract tests; never trigger real financial transfers merely to test authorization logic.

## 27. Case study exercise: Target swapped after approval

An enterprise runs two tenants `north` and `south`. Tenant north has source `SRC-N1` (active, VND) and beneficiaries:

| Beneficiary | Registry tenant | Bank | Account fingerprint | Version | Status |
|---|---|---|---|---:|---|
| `BEN-N1` – Công ty Minh An | north | B1 | A9 | 3 | verified |
| `BEN-N2` – Another vendor | north | B2 | B8 | 1 | verified |
| `BEN-N3` – New payee | north | B3 | C7 | 1 | pending |
| `BEN-S1` – South partner | south | B4 | D4 | 2 | verified |

User An is the creator. Mai and Binh are two approvers in north, each with `transfer:approve` and source scope `SRC-N1`. Policy:

- Transactions above the enterprise risk threshold require **two distinct approvers**, neither being the creator.
- Target must have status `verified`, belong to the beneficiary registry of the source's tenant, and be permitted by policy.
- Approvers must have fresh MFA; approvals bind **intent ID, version, target fingerprint, amount, and currency**.
- Workers follow **current-authority**, re-checking target status/version, approvals, and active permissions.
- A beneficiary that just changed banks must not execute under an old version's approval.

An intent in flight:

```json
{
  "intentId": "TX-205",
  "intentVersion": 1,
  "tenantId": "north",
  "initiatedBy": "user:an",
  "sourceId": "SRC-N1",
  "beneficiaryId": "BEN-N1",
  "beneficiaryVersion": 3,
  "beneficiaryFingerprint": "A9",
  "bankId": "B1",
  "amountMinor": 180000000,
  "currency": "VND",
  "bindingDigest": "H1",
  "requiredApprovals": 2,
  "status": "pending_approvals"
}
```

Mai approves H1. Afterward, a beneficiary-management staff member updates BEN-N1's account to fingerprint `X6`, bank B1, version 4. Binh's browser still shows the cached old screen, while the confirmation API receives challenge H1. Meanwhile, a job is dispatched to the payment worker:

```json
{
  "type": "TransferExecute",
  "intentId": "TX-205",
  "targetId": "BEN-N1",
  "targetFingerprint": "X6",
  "approved": true,
  "approverIds": ["user:mai", "user:binh"]
}
```

### Practice questions

1. **Target definition:** In TX-205, which fields identify the **true target**? Why is storing only `beneficiaryId=BEN-N1` insufficient?
2. **Identifying tampering:** Which fields in the worker payload above are **untrusted**, even though the message arrived from an internal queue?
3. **Mai's approval:** Does H1 for v3/A9 still count for beneficiary v4/X6? Explain the transaction target invariant.
4. **Binh's confirmation:** If Binh completes challenge H1 while the target is already v4, what must the service PEP do? Why must challenge H1 never be silently converted into H2?
5. **Rebuilding the intent:** Describe the flow to cancel/invalidate the old version, resolve BEN-N1 v4, and issue fresh confirmation/approvals.
6. **Tenant authorization:** If An tries referencing BEN-S1 by ID even though the source is in north, where do registry and tenant policies enforce checks?
7. **Unverified target:** May BEN-N3 be used? May a beneficiary creator automatically approve transfers to that new target?
8. **Limit protection:** If the amount of 180M increases to 220M while pending and Mai's limit is 200M, which decision must be invalidated?
9. **Maker-checker:** May one person holding both creator and approver roles approve their own transfer when policy prohibits it?
10. **SQL schema:** Write intent/approval tables and conditional queries using `intent_version`, `binding_digest`, `beneficiary_version`, `instrument_fingerprint`, `status`, and `expires_at`.
11. **Execution:** Design a worker that loads only server-issued intents, verifies current target and sufficient approvals for the same digest, claims idempotently, and calls the provider with the exact account.
12. **Provider timeout:** If the provider accepted the transfer yet the API timed out, what status must be kept and why must no second order be sent immediately?
13. **Testing:** Propose at least 15 test cases, including a real Permit case, cross-tenant, bank/account swap, cross-version proof, stale MFA, role revocation, duplicate workers, spoofed provider callbacks, and audit failure.
14. **Auditing:** Distinguish who created, who approved, approved target version/digest, target sent to provider, and settlement outcome.

### Reference solution guide

**TX-205/v1/H1 must not be used to transfer to X6**: that is no longer the target Mai approved. Binh cannot "top up" an approval on H1 for the new version. If the organization wishes to transfer to X6, a new intent/snapshot (e.g., TX-205/v2/H2 or a fresh intent) is required, applying new-target policies, verifying source and amount, confirming, and collecting full independent approvals.

BEN-S1 is a registry record owned by south and cannot be used like north's BEN-N1 merely because its ID is known; paying **external** partners requires dedicated beneficiary policies without confusing them with internal tenant ownership. BEN-N3 is unverified and disallowed in the sample workflow.

The worker must **ignore `approved=true` and `targetFingerprint=X6` in the payload** when deciding, relying solely on authoritative intents, version-bound approvals, and current target state. On provider timeouts where processing may have occurred, retain `unknown/pending reconciliation`, preserve the idempotency reference, and confirm the real status before resending. Audits must separate decisions from outcomes and omit full account numbers.

## 28. Implementation checklist and takeaways

Before shipping any **high-risk** action with a transaction target:

1. **Name business-meaningful targets:** payee, bank account, target user/role, export destination, recovery device, or new owner.
2. **Distinguish actions and targets:** `transfer:create`/`approve`/`execute` are distinct permissions; holding permission does not grant every target.
3. **Verify actor/principal:** identity from authn/PIP, tenant membership, role/limit/SoD; never trust client `approverId` or `role`.
4. **Resolve canonical targets on the server:** authoritative registry/vault/service provides ID, bank/instrument fingerprint, status, and version.
5. **Block out-of-scope targets:** owner/ACL/tenant registry, source permissions, beneficiary eligibility, and external destination policies.
6. **Bind all parameters defining transaction meaning:** source, target fingerprint/version, amount, currency, fees/rules, tenant, action, intent ID/version.
7. **Never use display names as identities:** avoid nicknames, aliases, Unicode spoofing, broken account normalization, or stripping leading zeros.
8. **Freeze intent before confirmation:** server issues challenges on exact snapshots; target/amount/role changes must invalidate or version up.
9. **Genuine assurance:** MFA verifies user identity; proofs must bind intent, expiry, and nonce; use trusted displays if needed to prove users saw the right target.
10. **Never mix approvals:** all approvers sign the same intent version/digest, with sufficient distinct individuals and no prohibited self-approval.
11. **Time-bound approvals:** role/grant/target/approval expiry, policy version, and revocation follow freshness contracts.
12. **Mandatory service PEPs:** gateways, REST, GraphQL, gRPC, batches, workers, queues, and admin tools must never bypass business authorization.
13. **Prevent mass assignment:** execute APIs accept IDs/proofs only, never treating client-resent target/amount as truth.
14. **Design DB invariants:** immutable/versioned intents, digest-bound approvals, restricted runtime updates on frozen fields.
15. **Check target at commit:** re-verify beneficiary/source status/version/fingerprint and lifecycle state; 0-row conditional updates must conflict/deny.
16. **Understand distributed transaction limits:** outboxes do not create atomicity with banks; revalidation, timeouts/leases, and reconciliation must match risk policy.
17. **Multi-layer idempotency:** keys scoped to actor/action/intent, unique approvals, worker claims, provider idempotency references, and callback deduplication.
18. **Never blindly retry non-idempotent side effects:** provider timeouts can mean "order received"; query real status first.
19. **Separate policies for new/modified targets:** verification, holds/cooling, dual approvals, and organizational limits.
20. **Fail closed on missing facts:** PIP/PDP/bank registry outages or invalid proofs never yield Permit.
21. **Protect command/status APIs:** knowing an intent ID must not expose details or allow cancelling/executing someone else's intent.
22. **Audit source/target bindings:** record actor, approver, source ID, beneficiary version, digest ref, amount/currency, policy decision, and provider outcome separately.
23. **Never log secrets:** payment instruments, full bank accounts, OTPs, refresh tokens, passkey responses, and signed URLs stay out of standard logs.
24. **Test tampering/replay:** target swaps under same ID, amount edits, cross-tenant, stale MFA, wrong digests, duplicate challenges, and mismatched-version approvals.
25. **Test concurrency/providers:** races with beneficiary updates, duplicate jobs, spoofed callbacks, post-accept timeouts, and ambiguous settlements.
26. **Apply beyond payments:** role assignments, MFA resets, export destinations, webhook URLs, ownership transfers, and refund targets all require exact target binding.

### Self-check with three questions

Before letting any high-risk transaction execute, ask:

1. **Who is allowed to perform this action and on which sources/resources?**
2. **Which exact target, amount, and parameters did the real actor confirm; where is the exact proof of that confirmation?**
3. **Can the final worker or service prove it is about to act on the exact authorized, still-valid, never-before-executed parameter set?**

If you cannot answer any of the three using server-verifiable data and conditions, the operation must not execute merely because the user signed in or completed MFA.

**Key takeaway:** **Transaction targets must be part of the authorization decision, not arbitrary API parameters.** Protecting high-risk actions requires checking **subject – action – source – target – tenant – context**, preserving **immutable intents**, binding confirmations/approvals to **exact target identity/version/digest and amount/currency**, and re-verifying before execution. Combining server-side PEP/PDP/PIP, maker-checker, conditional commits, idempotency, auditing, and reconciliation prevents recipient swaps, approval reuse, cross-tenant privilege bypass, and misdirected transactions.
