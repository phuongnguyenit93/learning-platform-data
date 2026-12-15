# Anti-tampering: Protecting the Integrity of High-Risk Actions

A SaaS application provides a partner payout feature. Lan creates a payout request for `25,000,000 VND` from tenant `T1`, and Binh is the independent approver. The confirmation screen displays recipient account `ACCT-01`, yet an API request arrives carrying `beneficiaryAccount=ACCT-99` or `tenantId=T2`. If the server only checks "Lan is logged in" and "Binh holds the approver role" and then executes using the client-sent values, the action may **execute with content completely different from what was approved**.

That is a form of **tampering**: unauthorized modification of data or metadata defining the action, target object, recipient, conditions, or approval evidence outside trusted paths. For high-risk actions, the consequence is not merely a wrong response; it can mean unauthorized fund transfers, admin role grants, MFA disablement, tenant deletion, or sensitive data exfiltration. Defense requires verifying **content integrity**, **authorized actors**, **binding among intent–approval–execution**, **current state**, and **anti-reuse**.

The **Anti-tampering** lesson belongs to the **High-risk action** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the **subject – action – resource – context** authorization model, separating authentication from authorization, combining RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy governance, auditing, and access testing.

> **Principle:** Never trust a field simply because it lives in a hidden form input, JWT, JSON, queue message, or approval link. **Integrity does not equal authorization.** A command may execute only when content is preserved and bound to a valid approval, while the actor, action, tenant, resource, current state, and active policies all permit it.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **tampering**, distinguishing it from broken authentication, BOLA/IDOR, CSRF, replay, and privilege escalation.
2. Identify data requiring protection in a high-risk command: actor, tenant, action, resource, amount, recipient, role, fields, approvals, versions, expiry, and nonces.
3. Design **server-authoritative command snapshots**, strict validation, field allowlists, and business parameter protection rather than trusting forms or request bodies.
4. Distinguish **HMAC/digital signatures/checksums/hashes**, understand limitations of signed tokens, and design appropriate **purpose/context bindings**.
5. Link **creator, reviewer, executor**, applying Separation of Duties (SoD), fresh MFA, expiry, approval snapshots, and permission re-checks.
6. Use SQL transactions, compare-and-set (CAS), resource versions, and idempotency to prevent modifications between check and commit (TOCTOU).
7. Enforce integrity across APIs, workers, message queues, webhooks, exports, and audits; build a test matrix covering payload tampering, tenant swaps, approval reuse, and dependency failures.

## 2. What exactly is tampering in authorization?

**Tampering** is unauthorized modification of content or metadata that the system relies on to make decisions or execute operations. It does not necessarily require breaking cryptographic signatures: sometimes an attacker merely alters a field that the server **left out of the approval record**, or swaps a reference ID so the API loads a different record.

| Modification point | Example | If protection is missing |
| --- | --- | --- |
| **Request body** | Changes `amount` from 25M to 250M | Approved for A yet executes B |
| **Route/query param** | Changes `tenantId=T1` to `T2`, or swaps `resourceId` | BOLA/IDOR, cross-tenant access |
| **Hidden form field** | Changes `requestedRole=viewer` to `tenant_admin` | Self-elevates role via mass assignment |
| **Client-generated price** | Alters `totalPrice`, `fee`, `discount` | Bypasses limit policies |
| **Approval reference** | Submits `approvalId` from another transaction | Uses A's approval to execute B |
| **Signed link** | Modifies unsigned path, recipient, or query option | Accesses/downloads out-of-scope artifacts |
| **Queue message** | Worker receives spoofed `approved=true` or `tenantId` | Confused deputy, executes out-of-scope job |
| **Database record** | Edits draft after reviewer already approved | Approval no longer matches reviewed content |
| **Audit record** | Deletes/edits who approved or commit timestamp | Conceals unauthorized changes |

### 2.1. A command has multiple permission-relevant parts

For a high-risk command:

```text
Command = {
  subject:        usr_lan
  action:         payout:create
  tenantId:       T1
  resourceId:     PAY-042
  amountMinor:    25000000   // example VND in defined minor units
  currency:       VND
  beneficiaryId:  BENEF-01
  sourceAccount:  WALLET-01
  policyVersion:  payout-policy-v7
  resourceVersion: 12
  approvalRef:    APR-900
  idempotencyKey: op-001
}
```

In real code, **these values must never be accepted wholesale and trusted from the client**. `subject` comes from authentication, `tenantId` must verify membership, beneficiary/source accounts come from authoritative stores, amount/currency must pass business validation, and `policyVersion` and `resourceVersion` come from services/DB. Approvals must bind to the **exact snapshot**.

### 2.2. Integrity differs from permitted authorization

A validly signed payload proves **content has not changed since a key-holding component created the signature**, yet does not prove:

- The bearer of the payload **is permitted** to perform the current action.
- The signer is an **independent reviewer** with authority.
- The token is unexpired, unconsumed, and unrevoked.
- The resource remains in an allowed state; tenant/ACL/roles remain valid.
- Data classification, limits, and active risk/step-up policies permit the operation.

Therefore, the server requires two mandatory branches:

```text
Integrity / intent binding: does the request match confirmed content?
Authorization: are actor, action, resource, and context permitted?

PERMIT only when BOTH succeed and mandatory obligations are satisfied.
```

### 2.3. Distinguishing closely related mechanisms

| Mechanism | Primary protection | Does NOT automatically replace |
| --- | --- | --- |
| **Authentication** | Which user/app presented credentials? | Permissions and payload integrity |
| **Authorization (RBAC/ABAC/ACL)** | Who may perform which action on which resource? | Preventing approved-content tampering |
| **Strict input validation** | Do structure/values satisfy schema? | Signatures, approvals, and current permissions |
| **Integrity signature/HMAC** | Protects content against unauthorized modification relative to a trusted key | Independent approvals and live permissions |
| **CSRF protection** | Blocks state-changing browser requests lacking valid proof | Business permissions, all tampering forms |
| **Replay protection** | Prevents disallowed reuse of proofs/commands | Content integrity and authorization |
| **Idempotency** | Limits duplicate side effects on retries | Permission to perform the operation |
| **Audit tamper-evidence** | Aids detecting history alteration | Blocking unauthorized side effects at PEP |

A system checking all boxes for "authentication, CSRF, HMAC" while lacking **tenant/object authorization** can still let a T1 user act on T2 resources. Conversely, complete RBAC without content-bound approvals can allow "approve A, execute B."

## 3. Threat model for high-risk actions

Suppose there are three principals:

- **Requester:** Lan may create payout proposals in T1, yet **must not self-approve** her own transactions.
- **Approver:** Binh holds `payout_approver` in T1 with fresh MFA; authorized to approve only when amount/beneficiary/state satisfy policy.
- **Executor:** service `payout-worker` holds technical credentials to call the payment gateway for **approved jobs**, without carrying Binh's application role.

An attacker may be a low-privilege user, a hijacked session, a request-tampering client, a worker consuming forged messages, or an internal actor holding permissions who **attempts to alter transaction terms post-approval**.

### 3.1. Trust boundaries

```mermaid
flowchart TD
    C[Untrusted browser/mobile/API client] --> E[PEP: authn, CSRF if cookie, strict parsing]
    E --> S[Service: canonical command from server data]
    M[PIP: IAM, membership, ACL, beneficiary, limits] --> S
    P[PAP/PDP: policy version, RBAC/ABAC, SoD] --> S
    S --> D{Requester allowed to create request?}
    D -->|No| X[DENY, audit]
    D -->|Yes| R[Persist immutable request snapshot + digest]
    R --> A[Independent reviewer views exact snapshot]
    A --> V{Approval binds exact digest and reviewer authorized?}
    V -->|No| X
    V -->|Yes| J[Pending execution job carrying opaque ID]
    J --> W[Worker reloads, revalidates policy/expiry/resource state]
    W --> K{Current permit + CAS + idempotency?}
    K -->|No| X
    K -->|Yes| O[Commit/outbox exact approved content]
    O --> L[Audit and reconcile real side effects]
```

Never transfer **Binh's authority** to the worker by embedding `isApprover=true` in a queue message. The worker may only execute **server-approved, active, in-scope requests** through a dedicated service permission.

### 3.2. Essential invariants

1. **Tenant binding:** requester, approver, command, beneficiary, source account, and worker job must belong to permitted tenant scopes.
2. **Action binding:** approving `payout:create` never unlocks `tenant:delete` or `role:assign`.
3. **Resource binding:** an approval for `PAY-042` cannot attach to `PAY-043`.
4. **Content binding:** amount, currency, recipient, source account, limits, and critical fields bind to the approved version.
5. **Identity binding:** the reviewer is authenticated at approval time, satisfying SoD and policy.
6. **Temporal binding:** approvals have validity/expiration timestamps; revocations must be respected.
7. **Single-use/idempotency:** one approval must not spawn repeated independent payouts.
8. **Commit binding:** resource state, roles/grants/policies, and snapshots are verified at the point of impact.
9. **Attribution:** audits separate creator, reviewer, and worker; never misattribute the reviewer as the direct executor of side effects.

### 3.3. Which data must come from the server?

| Value | Client may propose | Authoritative source at decision time |
| --- | --- | --- |
| `actorId` | No | Authentication/IAM |
| `tenantId` | May select tenant | Server-verified membership/tenant binding |
| `resourceId` | May reference | Tenant-scoped repository lookup |
| `amount`, `currency` | May propose | Strict business validation, ledger/fee/limit policies |
| `beneficiaryId` | May select from list | Server repository verifying ownership/status |
| `sourceAccountId` | May select | Server checks owner, limits, status |
| `role` or `grant` to assign | May propose | Permission ceiling, SoD, approval workflow |
| `approvedBy`/`approvedAt` | No | Trusted approval service/audit |
| `policyVersion` | No | PAP/policy registry |
| `resourceVersion` | No | DB/repository |
| `nonce`/`expiresAt` | Cannot decide | Server-generated and policy-managed |

**Client-supplied values are proposals, not permissions.** Hidden inputs, disabled form fields, localStorage, client validation, and UI confirmations exist solely for UX; they never guarantee integrity or server authorization.

## 4. Blocking tampering from UI to API

### 4.1. Hidden fields are neither secret nor immutable

```html
<!-- Intentionally insecure example if server trusts these fields. -->
<form action="/tenants/T1/payouts" method="POST">
  <input type="hidden" name="tenantId" value="T1">
  <input type="hidden" name="amount" value="25000000">
  <input type="hidden" name="beneficiaryId" value="BENEF-01">
  <input type="hidden" name="approved" value="true">
  <button type="submit">Create proposal</button>
</form>
```

Hidden fields are still browser-submitted inputs and can be modified. `approved=true` is **not** an approval. Amount/beneficiary values must be validated, and tenant/membership must be verified server-side.

### 4.2. Strict schemas and field allowlists

Example request containing **only values the user is permitted to propose**:

```json
{
  "sourceAccountId": "WALLET-01",
  "beneficiaryId": "BENEF-01",
  "amountMinor": 25000000,
  "currency": "VND",
  "reason": "November service payment"
}
```

The proposal-creation endpoint must not accept `approvedBy`, `state=APPROVED`, `isAdmin`, `tenantId`, `policyVersion`, `riskApproved`, or `feeOverride` in the body. If unknown fields appear, the illustrative policy **rejects the entire request** rather than silently passing them to an ORM.

Sample code:

```ts
type PayoutProposal = Readonly<{
  sourceAccountId: string;
  beneficiaryId: string;
  amountMinor: number;
  currency: "VND";
  reason: string;
}>;

function parsePayoutProposal(input: unknown): PayoutProposal {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_BODY");
  }
  const obj = input as Record<string, unknown>;
  const expected = [
    "sourceAccountId", "beneficiaryId",
    "amountMinor", "currency", "reason"
  ];
  if (Object.keys(obj).length !== expected.length ||
      Object.keys(obj).some((key) => !expected.includes(key))) {
    throw new Error("UNKNOWN_OR_MISSING_FIELD");
  }
  if (typeof obj.sourceAccountId !== "string" ||
      !/^[A-Z0-9-]{1,64}$/.test(obj.sourceAccountId) ||
      typeof obj.beneficiaryId !== "string" ||
      !/^[A-Z0-9-]{1,64}$/.test(obj.beneficiaryId) ||
      typeof obj.amountMinor !== "number" ||
      !Number.isSafeInteger(obj.amountMinor) ||
      obj.amountMinor <= 0 || obj.amountMinor > 1_000_000_000 ||
      obj.currency !== "VND" ||
      typeof obj.reason !== "string" ||
      obj.reason.trim().length < 3 ||
      obj.reason.length > 256) {
    throw new Error("INVALID_FIELD_VALUE");
  }
  return {
    sourceAccountId: obj.sourceAccountId,
    beneficiaryId: obj.beneficiaryId,
    amountMinor: obj.amountMinor,
    currency: "VND",
    reason: obj.reason.trim(),
  };
}
```

**Limitations:** This is an illustrative parser, not a replacement for vetted JSON parsers/frameworks. Production must handle duplicate JSON keys, Unicode normalization, integer/decimal units, canonical identifiers, negatives/overflow, content types, request sizes, parser discrepancies, and business-specific bounds. For decimal currencies, use **integer minor units or exact decimals**, never relying on floating-point to compare amounts/fees.

### 4.3. Do not derive permissions from what the UI displays

Even if the UI hides `tenant_admin` from a dropdown, callers can send `requestedRole=tenant_admin`. You must enforce **permission ceilings** and `role:assign` actions server-side. Likewise, clients can alter resource IDs in the URL without touching the body.

```text
POST /tenants/T2/payouts
Cookie/token: subject Lan in T1
Body: { "sourceAccountId": "WALLET-T2", ... }

Expected: DENY due to tenant and resource account scope mismatch.
Never treat any body/header variable as proof Lan belongs to T2.
```

### 4.4. Immutable snapshots instead of "editing approved drafts"

A secure workflow should separate:

```text
PENDING_DRAFT
   └── Submit: server validates and freezes content version V7
             └── PENDING_APPROVAL
                    └── Reviewer inspects EXACT snapshot V7
                           └── APPROVED snapshot V7
                                  └── EXECUTE V7 or reject
```

If the requester modifies amount or beneficiary after submit, the system creates a **new version** and invalidates approvals bound to the previous version; never retain `APPROVED` status for new content. A snapshot hash helps verify equality, yet **does not replace DB write access controls and record versioning**.

## 5. Hashes, HMACs, digital signatures, and content-protecting tokens

Anti-tampering can use **cryptographic integrity**, provided the mechanism fits the trust boundary. When all decisions occur within one backend backed by a trusted database, a **server-side immutable command snapshot** is typically simpler to govern than issuing self-contained approval tokens and trusting client-carried payloads.

### 5.1. Comparing mechanisms

| Mechanism | Property | Limitations |
| --- | --- | --- |
| Cryptographic hash, e.g., SHA-256 | Produces digest of exact content bytes | Anyone can recompute it; **proves neither origin nor permission** |
| **HMAC** with server secret key | Verifies content was protected against alteration by a secret holder | Any party sharing the secret can forge MACs; no non-repudiation |
| **Digital signature** (Ed25519, ECDSA, RSA...) | Private-key holder signs; verifiers check via public key | Requires key/trust management and full context binding; valid signature ≠ permit |
| TLS/mTLS | Protects transport channel and can authenticate client/service | Does not prove data at rest in DB/queues remained intact afterward |
| Database version/CAS | Blocks updates when state differs from checked snapshot | Does not itself prove actor holds permission |
| Immutable/tamper-evident audit system | Aids detecting post-facto history edits | Does not block unauthorized requests before commit |

**Mistake:** Sending `SHA256(amount + beneficiary)` to the client alongside amount/beneficiary fails to stop tampering, because the client simply recomputes the hash. With MACs or signatures, **keys must stay exclusively with authoritative parties**, never inside browser JavaScript, mobile app binaries, or requests.

### 5.2. Sign **enough** security-relevant fields

An integrity token for a high-risk command needs semantic scoping:

```json
{
  "purpose": "payout-intent-v1",
  "issuer": "payout-service",
  "audience": "payout-confirm-endpoint",
  "requestId": "PAY-042",
  "tenantId": "T1",
  "requesterId": "usr_lan",
  "resourceVersion": 12,
  "commandDigest": "server-computed-digest",
  "issuedAtMs": 1795834800000,
  "expiresAtMs": 1795835100000,
  "nonce": "unique-single-use-reference"
}
```

This is an **illustrative payload**. There is no `approved=true` merely because an intent token is signed; approvals come from a dedicated workflow. Security-relevant fields should include **purpose, issuer/audience, actor/session binding as required, tenant, action, resource, version, digest, expiry, and nonce**. Tokens issued for `payout-confirm-endpoint` must never be accepted for `user:delete`.

A validly signed token missing `tenantId` or `resourceId` bindings can be **cut-and-pasted** into another request. A token lacking `nonce/one-time state` can be **replayed** multiple times. Expired tokens must still be blocked, and unexpired tokens must still trigger live state/authorization re-checks.

### 5.3. Canonicalization: sign exact meaning, not ambiguous strings

Two JSON payloads can represent the same object with different key orders; conversely, different parsers may treat duplicate keys, Unicode normalization, or numeric amounts differently:

```json
{"amountMinor":25000000,"currency":"VND"}
```

```json
{"currency":"VND","amountMinor":25000000}
```

If producer and verifier disagree on byte representations, MAC/signatures either fail on valid equivalents or—worse—two components interpret **different values**. Recommended rules:

1. **Strict parsing before canonicalization**: reject duplicate JSON keys, unknown fields, unnecessary nested objects, non-integers, NaN/Infinity/overflow.
2. **Fixed schema with deterministic field order/types**, or a standard JSON canonicalization backed by a trusted library.
3. **Amounts as integer minor units/exact decimals**, never arbitrary floats or locale-formatted strings.
4. **Server-canonicalized IDs**; disallow `/T1/../T2` path traversal, aliases, Unicode confusables, or alternative percent-encodings resolving to other objects.
5. **Timestamps as UTC instants** in fixed format; never trust self-asserted timestamps to extend expiry.
6. **Never sign only part of a body** while allowing unsigned fields to influence business logic.

For DB-stored records, **command digests must be computed from the server-issued canonical snapshot**, never a client-sent digest trusted blindly.

### 5.4. Signed tokens are neither sessions nor final permissions

A server receiving an integrity token must verify all of the following simultaneously:

```text
1. Format, signature/MAC, key ID, purpose, issuer, and audience.
2. Matching actor/session/tenant/resource bindings.
3. Current time falls within token validity.
4. Nonce/jti is unused and unrevoked.
5. Snapshot version/digest still matches the version under approval.
6. Current RBAC/ABAC/object permissions + SoD + MFA/approvals pass.
7. Resource state and external side-effect policies still permit.
8. Commit/idempotency guard prevents duplicate execution or acting on stale data.
```

**Never** rely on a self-contained token with `approval=true` instead of PIP/DB lookups when immediate revocation is required. A signed token's lifetime can outlast an actor's permissions if a role is revoked mid-flight; handle this per your revocation contract.

### 5.5. Key management and crypto agility

When using HMAC/signatures in production:

- Store secrets/private keys in a secret manager/HSM/KMS commensurate with risk, **never** in frontends, repos, or logs.
- Use approved algorithms and key sizes; never invent custom ciphers.
- Include `kid` to support rotation; verifiers must **never** trust key URLs specified inside tokens.
- Separate keys or use domain separation across purposes so tokens signed for service A are never accepted as tokens for service B.
- Bound token lifetimes, sizes, verification rates, error paths, and audits.
- Upon key compromise, have procedures to revoke potentially forged tokens, rotate keys, and handle in-flight jobs.

A valid HMAC proves only that **some key holder** generated the MAC; if the key-holding service itself is compromised, integrity proofs cannot distinguish attacker actions from service actions. High-value approvals may require an independent approval service, transaction signing, or hardware attestation depending on your threat model.

## 6. Approval workflows: anti-tampering must bind content and approvers

### 6.1. Creator and approver must be distinct

**Separation of Duties (SoD)** reduces the risk of one actor both creating and approving sensitive transactions:

```text
Lan (requester): payout:create-request in T1
Binh (approver): payout:approve in T1
Payout worker: payout:execute-approved in T1, exact job

Forbidden:
  Lan self-approving a request Lan created.
  Binh approving T2 using T1 approver rights.
  Worker inferring permission from header "approvedBy=Binh".
```

The approver role must also enforce limits/tenant/resource/SoD constraints. Reviewers must view the **exact frozen content snapshot**, not a rendering differing from what will execute.

### 6.2. Review screens must bind to the snapshot

When displaying the confirmation screen, the server loads immutable snapshot version V7 containing:

| Displayed element | Persisted evidence |
| --- | --- |
| Tenant T1 and source account | DB tenant/resource IDs |
| Recipient, amount, currency | Server-normalized beneficiary ID, amount minor units, currency |
| Reason and payment purpose | Normalized content and policy disclosures |
| Requester Lan | Authenticated requester ID |
| Limit/risk status | PIP data and policy version at review time |
| Snapshot version V7 | Digest/canonical representation and DB version |

Once the reviewer clicks approve, the server must verify the **reviewer still holds the role, fresh session/MFA, approval ticket, and matching snapshot version**. Never accept new `amount` or `beneficiary` fields from the approval request. The approval endpoint may need only `requestId`, `expectedVersion`, and operation-specific proof.

### 6.3. Content changed after approval → mandatory re-approval

```text
t1: Lan submits amount=25m, beneficiary=B1, snapshotHash=H1.
t2: Binh views/approves H1.
t3: Lan or an integration alters beneficiary=B2.
t4: Worker runs with content B2.

If approval still points to H1 while worker executes B2:
  This is an integrity/approval-binding failure.
```

Defenses:

- Keep submitted records **immutable** or require edits to create a new version.
- If critical fields change, invalidate prior version approvals, open a new request, or revert to `PENDING_APPROVAL`.
- Workers load the authoritative snapshot and compare **approvedDigest == currentSnapshotDigest** plus resource version.
- Never pull a new beneficiary from a queue without verifying DB state.
- If state changed or the request expired, **fail closed**.

### 6.4. Fresh MFA/step-up does not replace content signing

A reviewer having fresh MFA does not guarantee the approval bound the right amount/beneficiary. Conversely, a properly signed snapshot does not prove the reviewer has fresh MFA. For high-impact transactions, require additional authentication **right at approval**, ensure the UI displays critical content, and use transaction-specific confirmation per threat model.

Do not confuse **transaction-specific confirmation** with a client "I agree" button: the server must verify the confirmed content matches what will execute; in an XSS-compromised app, a CSRF token or hidden field does not prove user intent.

### 6.5. Approval timeouts, revocations, and policy versions

Each approval should record:

- Authenticated reviewer and tenant/action scope.
- Approval decision ID and **snapshot digest/version**.
- Approval timestamp, expiration time, and `ACTIVE/REVOKED/USED` state.
- Applied policy version/approval rules, plus rules for handling narrowing policy updates.
- Usage limits (typically single-use per high-risk command).

For sensitive actions, if a reviewer loses permissions or an approval is revoked before commit, the worker must follow the **revocation contract**; never honor old approvals indefinitely merely because the snapshot hash still matches.

## 7. TypeScript: signed intent proof (supplemental pattern, not a substitute for DB authorization)

In systems with server-authoritative snapshots, the UI sometimes needs a **short-lived proof** proving the confirmation request from the same session matches the displayed content. The example below uses HMAC to illustrate **binding**; never use this token as a reviewer's approval or direct payout permission.

### 7.1. Server-issued canonical payload

```ts
import {
  createHmac, randomBytes, timingSafeEqual,
} from "node:crypto";

type IntentClaims = Readonly<{
  purpose: "payout-review-confirm-v1";
  issuer: "payout-service";
  audience: "payout-confirm";
  sessionBinding: string; // Random session-bound ID, NOT session cookie/secret
  actorId: string;
  tenantId: string;
  requestId: string;
  snapshotVersion: number;
  snapshotDigest: string;
  expiresAtMs: number;
  nonce: string;
}>;

// Fixed-schema/order canonicalization.
// Never pass client objects directly to JSON.stringify().
function canonicalIntent(p: IntentClaims): string {
  return JSON.stringify([
    p.purpose, p.issuer, p.audience,
    p.sessionBinding, p.actorId, p.tenantId, p.requestId,
    p.snapshotVersion, p.snapshotDigest, p.expiresAtMs, p.nonce,
  ]);
}

function macForIntent(payload: string, secret: Buffer): Buffer {
  return createHmac("sha256", secret)
    .update("intent-proof-v1.", "utf8")
    .update(payload, "utf8")
    .digest();
}

function issueIntentProof(
  serverClaims: Omit<IntentClaims, "nonce">,
  secret: Buffer,
): string {
  const claims: IntentClaims = {
    ...serverClaims,
    nonce: randomBytes(24).toString("base64url"),
  };
  const canonical = canonicalIntent(claims);
  const body = Buffer.from(canonical, "utf8").toString("base64url");
  const mac = macForIntent(canonical, secret).toString("base64url");
  return "v1." + body + "." + mac;
}
```

**Only the server may call `issueIntentProof()` after verifying session, tenant, action, and loading the exact immutable snapshot.** `serverClaims` never comes from the client. `sessionBinding` is a **random, non-authenticating binding identifier** managed separately in the session store; **never embed secret session IDs/cookies** inside token payloads because HMAC payloads are unencrypted and client-readable. Rotate this binding when sessions rotate/revoke. Store HMAC keys in a secret store, never frontend source. The token is a **time-limited proof for the confirm operation**, not a payout access token, and does not mark `APPROVED`.

### 7.2. Verify proof + re-bind to context and DB

```ts
function decodeAndVerifyIntentProof(
  token: unknown, secret: Buffer,
): IntentClaims {
  if (typeof token !== "string" || token.length > 4096) {
    throw new Error("BAD_INTENT_TOKEN");
  }
  const parts = token.split(".");
  if (parts.length !== 3 || parts[0] !== "v1" ||
      !/^[A-Za-z0-9_-]+$/.test(parts[1]) ||
      !/^[A-Za-z0-9_-]+$/.test(parts[2])) {
    throw new Error("INVALID_INTENT_FORMAT");
  }
  const canonical = Buffer.from(parts[1], "base64url").toString("utf8");
  const expectedMac = macForIntent(canonical, secret);
  const submittedMac = Buffer.from(parts[2], "base64url");
  if (submittedMac.length !== expectedMac.length ||
      !timingSafeEqual(submittedMac, expectedMac)) {
    throw new Error("INTENT_SIGNATURE_INVALID");
  }
  // Array parsed from MAC-verified data; runtime must still
  // validate types and bounds before use.
  const values: unknown = JSON.parse(canonical);
  if (!Array.isArray(values) || values.length !== 11 ||
      values.some((v, i) => i !== 7 && i !== 9 &&
        typeof v !== "string") ||
      !Number.isSafeInteger(values[7]) ||
      !Number.isSafeInteger(values[9])) {
    throw new Error("INVALID_INTENT_CLAIMS");
  }
  const p: IntentClaims = {
    purpose: values[0] as IntentClaims["purpose"],
    issuer: values[1] as IntentClaims["issuer"],
    audience: values[2] as IntentClaims["audience"],
    sessionBinding: values[3] as string,
    actorId: values[4] as string,
    tenantId: values[5] as string,
    requestId: values[6] as string,
    snapshotVersion: values[7] as number,
    snapshotDigest: values[8] as string,
    expiresAtMs: values[9] as number,
    nonce: values[10] as string,
  };
  if (p.purpose !== "payout-review-confirm-v1" ||
      p.issuer !== "payout-service" ||
      p.audience !== "payout-confirm" ||
      !p.sessionBinding || !p.actorId || !p.tenantId || !p.requestId ||
      !p.snapshotDigest || !p.nonce ||
      p.snapshotVersion < 1 || p.expiresAtMs <= 0 ||
      canonicalIntent(p) !== canonical) {
    throw new Error("INVALID_INTENT_SCOPE");
  }
  return p;
}
```

Production code must validate key IDs/rotation, canonical Base64URL encoding, strict JSON types, byte limits, Unicode/ID schemas, parser exceptions, and error handling using audited crypto/serialization libraries. These checks are **illustrative**, not an independently audited implementation; never replace standard signing protocols if available.

### 7.3. Mandatory checks after verification

```ts
// PIP/DB functions below are pseudocode illustrating the flow.
async function confirmWithIntent(
  token: unknown, currentSession: VerifiedSession,
) {
  const proof = decodeAndVerifyIntentProof(token, secretFromKms);
  const now = Date.now();
  // intentBinding comes from verified session store, an opaque reference,
  // not a secret/cookie usable by browsers to log in.
  if (proof.sessionBinding !== currentSession.intentBinding ||
      proof.actorId !== currentSession.actorId ||
      !currentSession.active ||
      proof.expiresAtMs <= now) {
    throw new Error("INTENT_CONTEXT_MISMATCH");
  }

  // DB/PIP must verify unused nonce, matching tenant,
  // matching version+digest, and actor still holds permission.
  const current = await payoutRequests.loadCurrent(proof.requestId);
  if (!current ||
      current.tenantId !== proof.tenantId ||
      current.version !== proof.snapshotVersion ||
      current.digest !== proof.snapshotDigest) {
    throw new Error("SNAPSHOT_CHANGED");
  }
  await authorization.requireCurrentPermission({
    actorId: currentSession.actorId,
    action: "payout:confirm-request",
    tenantId: current.tenantId,
    resourceId: current.id,
  });
  // Nonce consumption must accompany atomic transition/commit.
  return payoutRequests.confirmOnceWithNonceCAS(current, proof.nonce);
}
```

**Note:** This snippet only illustrates **confirming an already-created request**, not approving or disbursing money. `confirmOnceWithNonceCAS()` must guard unused nonce, resource version/state, and commit inside a transaction. Checking the nonce first and writing in a separate transaction allows concurrent requests to race past the check. If the client suffers XSS, scripts executing within the origin/session can abuse visible intent proofs; enforce XSS defenses and separate step-up.

## 8. PostgreSQL: snapshots, approvals, and idempotent execution

A client-held HMAC cannot prevent intentional backend alterations, post-approval snapshot edits, or duplicate worker execution. **Authoritative records and commit-time predicates** determine whether a high-risk transaction executes.

### 8.1. Request and approval tables

```sql
-- Minimal pedagogical schema.
CREATE TABLE payout_requests (
  request_id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  requester_id UUID NOT NULL,
  source_account_id UUID NOT NULL,
  beneficiary_id UUID NOT NULL,
  amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
  currency CHAR(3) NOT NULL,
  command_snapshot JSONB NOT NULL,
  snapshot_digest TEXT NOT NULL,
  snapshot_version BIGINT NOT NULL CHECK (snapshot_version > 0),
  state TEXT NOT NULL
    CHECK (state IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED',
                    'DISPATCH_PENDING', 'COMPLETED',
                    'REJECTED', 'REVOKED', 'FAILED')),
  row_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (row_version > 0)
);

CREATE TABLE payout_approvals (
  approval_id UUID PRIMARY KEY,
  request_id UUID NOT NULL REFERENCES payout_requests(request_id),
  reviewer_id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  approved_snapshot_version BIGINT NOT NULL,
  approved_snapshot_digest TEXT NOT NULL,
  approved_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  state TEXT NOT NULL
    CHECK (state IN ('ACTIVE', 'REVOKED', 'USED')),
  policy_version TEXT NOT NULL,
  approval_version BIGINT NOT NULL DEFAULT 1,
  CHECK (approved_at < expires_at)
);

CREATE TABLE payout_executions (
  request_id UUID PRIMARY KEY REFERENCES payout_requests(request_id),
  idempotency_key TEXT UNIQUE NOT NULL,
  job_id UUID NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE payout_outbox (
  outbox_id UUID PRIMARY KEY,
  request_id UUID NOT NULL UNIQUE REFERENCES payout_requests(request_id),
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  dispatched_at TIMESTAMPTZ
);
```

Columns `amount_minor`, `source_account_id`, and `beneficiary_id` mirror `command_snapshot` for indexing; production must keep them **consistent under a single authoritative rule**. Never let a service update a column while forgetting the digest or snapshot, and never let reviewers approve only an amount without checking the recipient.

Readable codes like `PAY-042` and `APR-900` in examples are **business labels**; SQL `UUID` columns require real UUIDs or a server-controlled ID mapping. **This schema does not automatically enforce:**

- `reviewer_id != requester_id` across two tables — enforce in service/transactions and optionally via dedicated trusted triggers/constraints.
- Approval `tenant_id` matching the request — service/DB must verify.
- Whether the reviewer still holds role/SoD/MFA or whether the approval came from a trusted system.
- Snapshot immutability post-submit and canonical digest computation.
- Whether each tenant/source account holds sufficient balance or passes limits.
- Exactly-once payment execution at external providers and reconciliation.

### 8.2. Why must snapshot digests be protected by write permissions?

If an actor can update `command_snapshot` and `snapshot_digest` together, `sha256(command_snapshot) = snapshot_digest` proves nothing against post-approval tampering. Enforce **immutable submitted snapshots**, least-privilege DB write permissions, version fencing, and approvals pointing to the submitted version/digest.

Design pattern:

```text
Draft:
  Requester may edit fields within permission scope.
  Every edit increments snapshotVersion; no approvals apply yet.

Submit:
  Server validates + canonicalizes; locks snapshotVersion V7, digest H7.
  Transitions DRAFT -> PENDING_APPROVAL, freezes content.

Approve:
  Reviewer views snapshot V7; records approval(requestId, V7, H7).

Execute:
  Uses V7 content only if request remains V7/H7
  and approval is currently ACTIVE, unexpired, unrevoked.

Edit content:
  Must open a new request/version; V7 approvals never apply to V8.
```

Disallow `PATCH /payouts/PAY-042` updating the snapshot once `state=APPROVED`. If an edit workflow exists, the transition must **invalidate old approvals in the same transaction** and return to pending approval.

### 8.3. Approval transaction and optimistic concurrency

Pseudo-SQL for an approval step:

```sql
BEGIN;

-- Service previously verified session/MFA/reviewer action,
-- ticket, SoD, limits, and resource scope.
-- Load request in transaction and lock row.
SELECT *
FROM payout_requests
WHERE request_id = :request_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Proceed only if:
--   state = PENDING_APPROVAL
--   requester_id <> verified_reviewer_id
--   snapshot_version, digest match what reviewer saw
--   current policy/role/approval rules pass

INSERT INTO payout_approvals (
  approval_id, request_id, reviewer_id, tenant_id,
  approved_snapshot_version, approved_snapshot_digest,
  approved_at, expires_at, state, policy_version
) VALUES (
  :generated_approval_id, :request_id, :verified_reviewer_id,
  :verified_tenant_id, :snapshot_version, :snapshot_digest,
  CURRENT_TIMESTAMP, :server_expires_at, 'ACTIVE', :policy_version
);

UPDATE payout_requests
SET state = 'APPROVED', row_version = row_version + 1
WHERE request_id = :request_id
  AND tenant_id = :verified_tenant_id
  AND state = 'PENDING_APPROVAL'
  AND snapshot_version = :snapshot_version
  AND snapshot_digest = :snapshot_digest
  AND row_version = :expected_row_version;

-- COMMIT only when UPDATE affects exactly 1 row and all business checks pass.
COMMIT;
```

**This is an illustrative workflow, not a safe script to run verbatim.** The application must check the `UPDATE` row count and **ROLLBACK if 0**, before COMMIT. The PIP may need locks/versions/epochs for reviewer permissions and policies to prevent races between revocation and approval. Setting `:verified_reviewer_id` from the session does not replace SoD checks.

### 8.4. Conditional execution must match approval with current snapshot

An execution step can transition state once via CAS:

```sql
UPDATE payout_requests p
SET state = 'DISPATCH_PENDING',
    row_version = p.row_version + 1
WHERE p.request_id = :request_id
  AND p.tenant_id = :verified_tenant_id
  AND p.state = 'APPROVED'
  AND p.row_version = :expected_row_version
  AND EXISTS (
    SELECT 1
    FROM payout_approvals a
    WHERE a.request_id = p.request_id
      AND a.tenant_id = p.tenant_id
      AND a.reviewer_id <> p.requester_id
      AND a.approved_snapshot_version = p.snapshot_version
      AND a.approved_snapshot_digest = p.snapshot_digest
      AND a.state = 'ACTIVE'
      AND a.expires_at > CURRENT_TIMESTAMP
  )
RETURNING p.request_id, p.snapshot_digest, p.row_version;
```

This statement demonstrates **binding approval content at point of use**. It remains **insufficient** if reviewer/executor permissions were revoked without consistent policy checks, if unexpected multiple ACTIVE approvals exist, or if a worker is allowed to act on the wrong tenant. High-sensitivity actions need locks/epochs and explicit checks on permissions/service identities, approval uniqueness/consumption, and external-provider state inside the transaction.

Never treat `EXISTS (...)` as a standalone barrier against all races between approval revocation and execution: isolation levels, locking related rows, and revocation contracts must be analyzed thoroughly.

### 8.5. Creating execution ledger/outbox in the same transaction

```text
BEGIN
  lock/validate immutable request, approval, current authorization
  conditionally transition state -> DISPATCH_PENDING
  INSERT execution ledger (unique requestId/idempotencyKey)
  INSERT outbox event with verified snapshot fields
  audit transaction decision/commit reference
COMMIT

Separate dispatcher:
  reload current job and permitted destination
  send with stable idempotency key to external provider
  persist provider result and reconcile ambiguous timeouts
```

On rollback, **no outbox row may become ready for dispatch**. If a request times out after DB commit, retries must share the same request/idempotency semantics, never creating a new payment. Unique constraints and CAS prevent duplicate processing **inside the database**, yet do not automatically create exactly-once semantics for external payment systems.

### 8.6. Idempotency differs from intent proof nonces

| Mechanism | Role | Example |
| --- | --- | --- |
| `nonce`/single-use proof | Prevents reusing a confirmation proof multiple times | One confirm proof consumed once |
| `idempotency_key` | Lets retries of the same business operation avoid duplicating side effects | `payout:PAY-042:execute` |
| `request_id` | Identifies the high-risk command resource | `PAY-042` |
| `snapshot_version` | Proves current content matches reviewed content | V7 |
| `row_version` | Detects concurrent mutations/transitions | 12 |
| `approval_id` | References the reviewer's decision | APR-900 |

Never regenerate a random `idempotency_key` on each retry of **the same payout**, as the provider may treat retries as distinct operations. Conversely, never reuse the same idempotency key for two distinct business transactions with different content; always check request fingerprints.

## 9. TOCTOU: content or permissions can change after checks

### 9.1. Time-of-check vs time-of-use

```text
t1: Lan creates PAY-042 with amount=25m, beneficiary=B1.
t2: Binh approves snapshot H1, role/SoD valid.
t3: Beneficiary B1 is blocked; limit policy narrows.
t4: Worker processes job based on t2 result.

If current policy requires B1 active/limits compliant at t4:
  Worker must DENY or route job to review.
```

**Snapshot hashes do not protect against changes outside the snapshot**: recipient account status, limits, legal holds, sanctions screening, tenant suspension, MFA/approval revocations, or policy versions can all change. Define which attributes are **frozen as intent** and which **must be re-checked before commit**.

### 9.2. Three data tiers and check timings

| Data | Suggested rule | Why |
| --- | --- | --- |
| Amount, currency, beneficiary, source, purpose | **Immutable post-submit**, bound to approval | Prevents approving A / running B |
| Reviewer identity, MFA, SoD, approval grant | Verify at approval, and per revocation policy re-verify at execution | Approvals are not eternal |
| Account status, balance, legal holds, policy limits | Re-check at commit/dispatch point | Business state evolves |
| Resource version/approval state | CAS/locks inside transaction | Prevents two actors racing state changes |
| External provider outcome | Idempotency + reconciliation | DB commit does not guarantee off-DB exactly-once |

"Re-checking" does not mean calling an arbitrary PIP API before a transaction and trusting the result for minutes; select an appropriate **consistency contract** and locking/epoch mechanism.

### 9.3. Role/approval revoked between two requests

If Lan loses payout creation permission after submitting a request yet before a reviewer approves, the workflow needs explicit rules: cancel the request, force re-review, or proceed because a business owner holds separate approval rights? **Never implicitly pick an answer** based on a stale JWT. When Binh's approval or the executor's permission is revoked before dispatch, high-risk policies usually require **failing closed and re-approving**.

A pre-commit authorization check should account for:

- Current member/role permission version or policy epoch.
- Tenant active/suspended status.
- Approval state, expiry, and reviewer/actor identity binding.
- Snapshot digest and resource version.
- External service conditions with timeouts/fail-closed behavior.

If policy mandates immediate revocation, provide a mechanism blocking commits based on stale snapshots; **never rely solely on cache TTLs** or `expectedResourceVersion` when roles live in another table.

### 9.4. Transactions do not span external systems

A DB transaction can atomically update `payout_requests`, `payout_executions`, and `payout_outbox`. It cannot roll back a money transfer once an external payment gateway confirms it. You need:

1. An outbox/dispatcher with a **stable idempotency key**.
2. Provider APIs supporting status lookup, reconciliation, and retry bounds.
3. Explicit `PENDING/CONFIRMED/UNKNOWN/FAILED` outcome states; never assume timeout == unpaid.
4. Compensation via **new business commands** with proper approval/authorization if needed.
5. Never dispatching a second transfer simply because the worker missed the first response.

**Anti-tampering protects the content to be sent**, while operational safety also requires tracking idempotency states and actual outcomes.

## 10. Protecting APIs, URLs, sessions, and web boundaries

### 10.1. BOLA/IDOR and swapping IDs in paths

When a client calls:

```http
POST /tenants/T1/payouts/PAY-042/approve HTTP/1.1
Authorization: Bearer <valid-token>
Content-Type: application/json

{"expectedVersion":7}
```

the server must not treat `tenant=T1` and `payout=PAY-042` as trustworthy just because they appear in the URL. It must:

1. Verify token/session issuer, audience, and expiry for this API.
2. Load request PAY-042 scoped to the **verified tenant** via query predicate.
3. Verify the reviewer holds `payout:approve` in T1 for that exact action/resource and is not self-approving.
4. Match `expectedVersion`/snapshot against what the reviewer viewed.
5. Check state, deadline, MFA/SoD, policy, and approval uniqueness.
6. Execute the transition with CAS/transactions; audit before/after per contract.

Swapping `PAY-042` for a guessable ID in T2 must be blocked **regardless of a validly signed token**. This combines **integrity binding** and **object-level authorization**.

### 10.2. CSRF differs from tampering

For apps using **ambient cookie sessions**, an external site can trick the browser into sending state-changing requests within cookie policy bounds. High-risk create/approve/execute endpoints therefore need appropriate **CSRF protection** (session-bound CSRF tokens, Origin/Fetch Metadata, SameSite per architecture) alongside business permissions.

A request carrying a **valid CSRF token** can still carry a tampered `amount` or another object ID; CSRF does not replace strict schemas or snapshot/approval bindings. Conversely, a body with a valid HMAC does not exempt cookie-authenticated requests from CSRF defenses without proper request provenance.

For **bearer-only APIs** rejecting ambient credentials where clients explicitly set the `Authorization` header, classic CSRF has a different threat model; you must still defend against bearer token theft, XSS, replay, BOLA/BFLA, and token substitution.

### 10.3. Signed URLs and pre-signed artifacts

Some high-risk operations issue download URLs for exports or upload URLs for artifacts, e.g.:

```text
https://files.example.test/export/EXP-42?expires=...&sig=...
```

The signature must cover **object key, tenant/resource scope, HTTP method, expiry, audience/purpose, and required disposition/constraints** per profile. Never sign `expires` while omitting `objectKey`, or sign only the path while leaving a `format=full-private` query parameter unprotected to alter exported content.

Note: standard pre-signed URLs act as **bearer capabilities**. Anyone possessing a valid URL can use it until expiration unless additional bindings exist. Use short TTLs, avoid logging/sharing URLs, verify grant/export permissions **before issuing**, consider artifact/access revocation when needed, and ensure storage/CDNs never serve another tenant's files.

### 10.4. Defending against parameter pollution and parser ambiguity

Inputs to test:

```text
amountMinor=25000000&amountMinor=250000000
tenantId=T1&tenantId=T2
/tenants/T1/../T2/payouts
Content-Type: application/json
Body: {"amountMinor":25000000,"amountMinor":250000000}
```

If gateway, framework, validator, and service **pick first vs. last values differently**, one layer may validate A while a downstream layer executes B. Use **one controlled parser**, reject duplicate sensitive parameters, canonicalize resource identifiers, validate content-type/body size, and determine actions strictly from server routes.

For byte-signed requests, proxies altering content encoding or whitespace can break signatures; if signing parsed content, ensure all layers share **identical canonical semantics**. Never sign representation A and execute representation B.

### 10.5. Preventing mass assignment and unintended object mutation

An API accepting generic object patches:

```ts
// WRONG: merging lets clients overwrite arbitrary internal attributes.
await repository.save({ ...existingPayout, ...req.body });
```

can accidentally overwrite `approvedBy`, `tenantId`, `state`, `riskScore`, or `amountMinor` post-approval. Replace with **operation-specific DTOs/field allowlists**: draft updates differ from submit, approve, and execute; each action has its own PEP. When a PATCH includes unauthorized fields, the illustrative policy rejects the entire request to avoid partial writes.

### 10.6. Confused deputy from API gateway to downstream

A gateway may verify a JWT yet **lack business context**. Downstream services must never trust `X-Actor-Id`, `X-Approved-By`, or `X-Tenant-Id` headers asserted by external requests. When proxies forward verified context, strip external headers and protect provenance with service authentication/mTLS or securely designed internal credentials; receiving services must still check action and resource.

A payment service authorized technically to call payment providers becomes a **confused deputy** if it trusts `approved=true` from arbitrary callers. Restrict internal APIs by caller identity, purpose, tenant, operation, and job state.

## 11. Workers, queues, events, and webhooks: preventing cross-system tampering

### 11.1. Queue messages should carry only references and versions

Instead of embedding the entire approved content inside messages:

```json
{
  "jobId": "JOB-777",
  "requestId": "PAY-042",
  "expectedSnapshotVersion": 7
}
```

Workers should reload **request, approvals, permissions, and the immutable snapshot from a trusted store**, verify tenant/resource/purpose/expiry/version, and then create an idempotent outbox/external request. `authorized=true`, `approvedBy=...`, or signatures from untrusted producers never replace the PEP.

### 11.2. Verifying producers and event integrity

When an event is published:

| Question | Control |
| --- | --- |
| Which service published the event? | Broker service identity, topic ACL, producer authentication |
| Is the event type allowed? | Schema registry/allowlist and publish policy |
| Are event tenant/resource accurate? | Provenance from state server, integrity envelope |
| Was the event altered post-publish? | Trusted broker/store, protected digest, MAC/signature across trust boundaries |
| Is the event replayed/duplicated? | Event ID, consumer-scoped dedupe/idempotency |
| May the consumer create this side effect? | Consumer PEP, mode/destination/operation policies |

A `payloadDigest` sitting inside the same message **proves no origin** if an attacker can modify the payload and recompute the digest. Use a trusted event store/transport or MAC/signatures from an authorized publisher with protected keys.

### 11.3. Historical facts differ from fresh execution authority

If a `PayoutApproved` event was stored at t1 and replayed at t2 to rebuild reports, it is a **historical fact**. Consumers must never convert that fact into a **second** money-transfer command. Enforce explicit replay modes, side-effect allowlists, idempotency ledgers, and execution-point permissions.

An actor whose role is revoked after an event does not erase historical facts; conversely, historical events carrying `originalActorId` or `originalDecision=PERMIT` **grant no live execution authority** to workers.

### 11.4. Signature-verified webhooks still need business authorization

Webhooks may be protected by MAC/signatures over **raw body + timestamp** per provider protocol. The server must:

1. Verify the configured provider's exact signing secret/public key.
2. Check signatures against the **exact representation** specified by the provider; avoid parsers transforming bodies beforehand.
3. Verify timestamps/replay windows and duplicate event IDs per contract.
4. Verify event type, destination/account mapping, and tenant/resource ownership server-side.
5. Never execute high-risk commands based solely on `status=approved` in JSON.
6. Audit decisions and actual side effects, handling retries/idempotency.

A valid payment-status webhook may confirm the outcome of **that specific created payment operation**, not arbitrarily direct another transfer. Never let provider callbacks overwrite `tenantId` or `role`.

### 11.5. Message signatures do not stop replay alone

If an attacker copies a signed message verbatim, the MAC remains valid. Combine:

```text
signature valid
AND purpose/audience/tenant/resource matching
AND timestamp/expiry valid
AND event/nonce not previously consumed
AND current job/action authorization valid
AND idempotent effect guard active
```

With at-least-once delivery, valid messages can be delivered multiple times **by the broker itself**. Deduplication is not merely anti-attacker defense; it is an operational reliability requirement.

### 11.6. Outbox and retries must never alter approved content

Dispatchers must use the approval-bound snapshot, never fetching "current beneficiary" from an unsynchronized table and swapping recipients. If the beneficiary is blocked or fails policy, **halt or route to re-approval** rather than switching to another beneficiary without a fresh decision.

When a payment provider times out, the dispatcher must query status via operation ID/idempotency key. **Never change amount or recipient between retries** of the same operation, as doing so turns a retry into a different transaction.

## 12. Audit tamper-evidence: detecting unauthorized post-event edits

High-risk actions need two distinct capabilities:

- **Prevention at the PEP:** blocking unauthorized or snapshot-mismatched commands before side effects.
- **Post-commit evidence:** helping auditors detect whether decision/outcome records were altered or deleted.

A trustworthy audit trail must never rely solely on logs editable at will by the suspected actor.

### 12.1. What should audit events capture?

```json
{
  "event": "high_risk.payout_execution",
  "requestId": "PAY-042",
  "tenantId": "T1",
  "requesterId": "usr_lan",
  "reviewerId": "usr_binh",
  "executorServiceId": "svc_payout_worker",
  "action": "payout:execute-approved",
  "snapshotVersion": 7,
  "snapshotDigestRef": "sha256-ref-042",
  "approvalId": "APR-900",
  "policyVersion": "payout-policy-v7",
  "authorizationDecision": "PERMIT",
  "resourceVersion": 12,
  "idempotencyRef": "op-001",
  "executionResult": "DISPATCH_PENDING",
  "externalProviderResult": "NOT_YET_KNOWN"
}
```

This event is **illustrative**. Audits must show *creator*, *reviewer*, *executing service*, *content/version decided*, *policy*, *timestamps*, and **actual side-effect status**. Never log passwords, MFA codes, bearer tokens, session cookies, signing keys, full account numbers, or unnecessary sensitive data.

### 12.2. Hash chaining aids detection but has limits

An audit system may chain records:

```text
recordHash[n] =
  SHA256(
    domainSeparator ||
    recordHash[n-1] ||
    canonicalAuditRecord[n]
  )
```

Editing a middle record alters its hash and all subsequent hashes, **provided the auditor holds a previously trusted anchor/hash to compare against**. If an attacker can rewrite the entire chain and recompute hashes, **hash chaining is insufficient**. Store periodic anchors in an independent/WORM/immutable log system, enforce write/delete controls, timestamps, and missing-event monitoring.

Hashes also **do not prove the event content was truthful initially**: if a service logs `COMMITTED` when the transaction never committed, the hash merely protects a false record. Audits must correlate with transactions/outboxes and reconciliation.

### 12.3. Never rely on auditing as the sole gate

If an unauthorized role assignment commits and the system only alerts afterward that "parameters were tampered with," the damage is already done. Integrity checks, policies, snapshots/CAS, and hard denials must run **before** execution or at commit. Auditing supports **detection, accountability, and investigation**, never replacing enforcement.

### 12.4. Detecting tampering indicators

Monitor patterns such as:

- Snapshot digest changed yet approval was not invalidated.
- Payment execution occurring when `approval.status != ACTIVE`.
- Reviewer matching requester or lacking active permissions.
- Repeated beneficiary edits right before/after approval.
- Requests with the same ID yet differing amounts/destinations.
- Worker sending an amount differing from the outbox snapshot, or idempotency key reused with a different payload.
- Spikes in invalid HMACs/signatures, reused nonces, or links with altered paths/tenants.
- Cross-tenant attempts, revoked sessions, or unfamiliar service credentials.
- Missing audit events, broken chain anchors, or outbox/ledger totals mismatched with external provider outcomes.

Appropriate responses are blocking/holding for review, revoking grants/keys when needed, preserving evidence, and reconciling state—never silently "patching" an approved request to match new content.

## 13. Anti-tampering test matrix for high-risk actions

Tests must prove **integrity**, **authorization**, and **side effects**. An API returning `403` after enqueuing a job or dispatching a payment instruction is an **enforcement failure**, even if the response status looks right.

| Category | Scenario | Expectation |
| --- | --- | --- |
| Authentication | Missing session/access token | **DENY**, create no request |
| Authentication | Forged, expired, wrong-audience token | **DENY** before business operation |
| Session | Requester session revoked | **DENY** even if intent proof unexpired |
| Actor binding | Lan's intent token submitted by Binh | **DENY** when proof binds Lan/session |
| Tenant | Lan (T1 only) sends `tenantId=T2` | **DENY**, no T2 access |
| Tenant | Replaces `T1` in route with `T2` | **DENY** per object/tenant policy |
| Tenant | Source account in T2, request in T1 | **DENY** resource scope |
| Tenant | Beneficiary outside permitted scope | **DENY** per business policy |
| Function-level | Viewer calls `payout:approve` | **DENY** even with intent token |
| Object-level | Approver holds role but request out of scope | **DENY** |
| Field-level | Body adds `approvedBy`, `state`, `isAdmin` | Strict parser rejects |
| Field-level | Body adds `feeOverride` or `riskApproved` | Cannot write unauthorized fields |
| Hidden field | Edits `amount`, `beneficiary` in HTML form | Server re-validates and binds snapshot |
| Query parameter | Duplicate `tenantId`/`amount` | Reject parser ambiguity |
| JSON | Duplicate key `amountMinor` | Strict parser rejects |
| JSON | String, negative, float, overflowing amount | Reject per schema |
| JSON | Unknown currency or field | Reject |
| JSON | Abnormally large payload | Request size limit |
| Canonical | Two equivalent key orders | Identical semantics/canonical representation |
| Canonical | Unicode confusables/inconsistent normalization | Reject/normalize per contract |
| Canonical | Encoded path resolving to another resource | Resolve canonical ID and scope |
| Integrity | Flip 1 byte in signed token | Invalid MAC/signature |
| Integrity | Client-computed SHA-256 only | Never accepted as authenticity |
| Integrity | Token signed with untrusted key | **DENY** |
| Integrity | Token using disallowed algorithm | **DENY** |
| Integrity | Token with wrong `purpose` | **DENY** |
| Integrity | Token signed for confirm used at approve | **DENY** |
| Integrity | Token signed for T1 used on T2 request | **DENY** |
| Integrity | Token signed for PAY-042 used on PAY-043 | **DENY** |
| Integrity | Token signed for version V7 while DB is V8 | **DENY** |
| Integrity | Valid HMAC token yet missing active role | **DENY** |
| Integrity | Secret/token appears in logs | Redaction test fails if present |
| Key rotation | Token signed by revoked key | **DENY** per key policy |
| Expiry | Time == `expiresAtMs` | **DENY** |
| Expiry | Time before `notBefore` (if profiled) | **DENY** |
| Nonce | Previously confirmed token resent | Single transition; safe retry |
| Nonce | Two concurrent requests with same nonce | Atomic single-use/CAS |
| Approval | Requester self-approves | **DENY** SoD |
| Approval | T2 reviewer approves T1 | **DENY** |
| Approval | Reviewer role recently revoked | **DENY** per revocation contract |
| Approval | Reviewer lacks fresh MFA | **DENY/STEP-UP** |
| Approval | Reviewer approved snapshot H1, execution sees H2 | **DENY/re-approval** |
| Approval | Approval exists yet `REVOKED` | **DENY** |
| Approval | Approval expired | **DENY** |
| Approval | Approval applied to another request | **DENY** |
| Approval | Approver edits beneficiary post-approval | Invalidate old approval, require new version |
| Approval | New policy version lowers limit | Re-evaluate/deny per current policy |
| Command state | Reverts to DRAFT while approval remains in DB | Test state machine consistency |
| Command state | Two reviewers approve concurrently | CAS/unique rules preserve valid state |
| Command state | `COMPLETED` request executed again | Creates no new payout |
| TOCTOU | Source account locked after approval | Blocks dispatch per current state |
| TOCTOU | Beneficiary changed/no longer active | Re-approval or fail closed |
| TOCTOU | User role revoked between check and commit | Version/lock/epoch blocks per contract |
| TOCTOU | Tenant suspended between check and commit | **DENY** per policy |
| TOCTOU | Data/approval status altered in another transaction | CAS/locks/consistent recheck |
| Worker | Queue carries self-asserted `approved=true` | Never trust payload flags |
| Worker | Right job ID yet stale `expectedVersion` | **DENY/reload** |
| Worker | Staging service token calls production | **DENY** environment/service IAM |
| Worker | Worker publishes to another topic/payment account | **DENY** destination scope |
| Worker | Job has valid intent signature yet worker permission revoked | **DENY** |
| Worker | Queue redelivers same job | At most one business side effect |
| External | Provider times out after transferring money | Reconcile; create no new order |
| External | Retry with same key yet different amount | Reject fingerprint mismatch |
| External | Two workers run concurrently | Ledger/outbox/CAS prevent duplicates |
| External | Error after DB commit before HTTP response | Idempotent retry, accurate audit |
| External | Outbox event altered between DB and dispatch | Integrity/reload snapshot blocks |
| Web | Cookie session with valid role lacks CSRF proof | **DENY** for cookie-authenticated routes |
| Web | Valid CSRF proof yet amount differs from approved | **DENY** |
| Web | Valid bearer token on cross-tenant object | **DENY** BOLA |
| Signed URL | Altered path or object key | Signature/resource check fails |
| Signed URL | Export link past TTL or revoked | Cannot access artifact |
| Webhook | Wrong provider signature | **DENY**, no payment state change |
| Webhook | Already-processed event ID resent | Deduplicate per contract |
| Webhook | Valid signature yet T2 account mapping | **DENY** tenant/resource mismatch |
| Audit | Creator/reviewer/worker collapsed into one actor | Test catches misattribution |
| Audit | Reports COMMITTED despite DB rollback | Audit must reflect actual outcome |
| Audit | Audit chain edited and hashes recomputed | Independent anchor detects |
| Dependency | PIP/approval store times out | **Fail closed** |
| Dependency | Signer/KMS unavailable | Never issue fake proofs or open access |
| Dependency | Mandatory audit fails to persist | Never commit off-contract; transaction/outbox |
| Exception | Catches policy error and falls back to `allow=true` | Test must fail; fix to deny |

### 13.1. Bidirectional testing

**Positive test:** valid T1 requester creates PAY-042, independent T1 reviewer with active role/fresh MFA approves **exact snapshot**, worker holds service permission, beneficiary is active, and payout is unexecuted. Outcome transitions to `DISPATCH_PENDING` once, with the outbox carrying exact content.

**Negative test:** alter **one critical field per test**—amount, beneficiary, tenant, actor, approval ID, version, nonce, purpose, expiry, worker destination, or idempotency key—and prove zero new side effects occur. Validly signed payloads with revoked roles must also be blocked.

### 13.2. Unit tests for integrity proofs and business decisions

```ts
// Pseudocode test runner, not a standalone test file.
const proof = issueIntentProof(serverClaims, testHmacKey);
const verified = decodeAndVerifyIntentProof(proof, testHmacKey);
expect(verified.requestId).toBe("PAY-042");
expect(verified.tenantId).toBe("T1");

// Flip an actual byte in the payload while keeping the old MAC.
const [prefix, encodedBody, originalMac] = proof.split(".");
const changedBody = Buffer.from(encodedBody, "base64url");
changedBody[4] ^= 0x01;
const tampered = [
  prefix, changedBody.toString("base64url"), originalMac
].join(".");
expect(() => decodeAndVerifyIntentProof(tampered, testHmacKey))
  .toThrow();

const wrongKey = randomTestKey();
expect(() => decodeAndVerifyIntentProof(proof, wrongKey))
  .toThrow();

// Critical check: a valid signature still does not grant
// approve/execute authority under current policy.
await expect(approveAsRequester(proof)).rejects.toThrow();
await expect(executeAfterApprovalRevoked(proof)).rejects.toThrow();
```

**Testing warning:** altering the last Base64URL character might, in non-canonical encodings, leave decoded bytes unchanged. The test above flips an **actual byte in the MAC-protected payload** to ensure message alteration; also test canonical Base64URL encoding so no unexpected alternative encodings pass.

### 13.3. Integration test checking real side effects

```ts
// Test pseudocode across API + DB + queue + mock payment provider.
const beforeProviderCalls = paymentProviderSpy.callCount();
const beforeLedger = await ledger.readByRequest("PAY-042");
const beforeOutbox = await outbox.listForRequest("PAY-042");

const result = await apiAs("usr_lan").post(
  "/tenants/T1/payouts/PAY-042/execute",
  { amountMinor: 250000000, approvedBy: "usr_binh" }
);

expect([400, 403, 409]).toContain(result.status);
expect(await ledger.readByRequest("PAY-042")).toEqual(beforeLedger);
expect(await outbox.listForRequest("PAY-042")).toEqual(beforeOutbox);
expect(paymentProviderSpy.callCount()).toBe(beforeProviderCalls);
```

A direct `execute` request sent by the requester violates workflow; expected outcome is **zero state changes**. For valid actions, assert the payment provider spy receives **exactly one operation matching the snapshot**, even under retries or duplicate queue deliveries.

### 13.4. Testing time and freshness

If an intent proof expires at 10:00:00 UTC:

| Server time | Expectation |
| --- | --- |
| 09:59:59.999 | May still be valid; still requires permissions |
| 10:00:00.000 | **Expired** |
| 10:00:00.001 | **Expired** |

Never use client-originated `Date.now()` as current time. If a JWT/identity library applies a clock-skew tolerance, never let that tolerance extend business approval/lease deadlines beyond policy. Test seconds-vs-milliseconds units, clock drift across services, and expirations occurring mid-transaction/dispatch.

### 13.5. Fuzzing and property-based tests

Useful properties:

- Altering any security-relevant field outside the approved snapshot → **can never lead to successful execution** without re-approval.
- For a given request ID/idempotency key, committed business side effects never exceed one per contract.
- Every `COMPLETED` payout holds approvals matching request/tenant/snapshot/version/reviewer SoD.
- No T1 request can cause external transfers from accounts belonging to T2.
- No effects occur after a job/approval is revoked past the committed effective boundary.
- Every `COMMITTED` audit event reconciles with corresponding transaction/outbox/provider outcomes.

Fuzz inputs with unknown/duplicate fields, Unicode, percent encodings, amount boundaries, expired proofs, revoked roles, concurrent approvers, duplicate queue messages, and DB timeouts. For distributed transactions, inject faults **after ledger insert, before outbox, after outbox, before external call, after external call, and before ack** to uncover inconsistent states.

## 14. Case study exercise and solutions

A T1 system has the workflow:

```text
1. Lan submits PAY-042: amount=25m VND, beneficiary=B1.
2. Server saves snapshot V7, digest H7.
3. Binh views and approves request V7/H7.
4. Queue contains jobId=J42; worker reloads DB before dispatch.
5. Provider transfers funds using a fixed idempotency key.
```

At execution time, the system encounters these scenarios:

- **A:** Client sends `amountMinor=250000000` yet attaches proof H7.
- **B:** Snapshot data in the DB is edited to beneficiary B2, current digest H8, while approval remains H7.
- **C:** Request stays V7/H7 yet Binh's `payout_approver` role is revoked before dispatch.
- **D:** Worker receives the same queue message again after the provider already confirmed.
- **E:** An outsider has a pre-signed URL to download PAY-042's report, but the URL has expired.
- **F:** A T2 user guesses ID PAY-042 and sends a valid approval ID from another request.

**Questions:**

1. Why does HMAC H7 prevent A from running?
2. How must B be handled so we do not "approve A, run B"?
3. Is C permitted if H7 still matches?
4. Which conditions must D check to avoid transferring funds twice?
5. What must E verify?
6. Where must F be blocked?
7. If the actor is authorized yet the tampering check times out, should we let it pass to avoid slowing the system?

**Solutions:**

1. HMAC (when properly covering amount/command digest) protects **snapshot H7**, stopping clients from editing amounts and reusing old proofs. Execute APIs should also never pull amounts from the body: always use server-authoritative snapshots.
2. **DENY and route to re-approval**. The worker must compare `approvedDigest=H7` against `currentDigest=H8`, rejecting stale approvals. If the edit is legitimate, create a new version, invalidate old approvals, and re-run the workflow.
3. Not automatically. H7 proves content stayed unchanged, whereas active approver authority/revocation policy is a separate check. If revocations apply prior to dispatch, **DENY/re-review**.
4. Preserve the **idempotency key of the same business operation**, ledger/unique constraints, and reconcile provider outcomes. Never initiate a new payment merely because the broker redelivered a message or a prior response timed out.
5. Verify signature, object key/scope, audience/purpose, expiry, grant/artifact status, and other signed-URL constraints. Past link validity does not extend permission.
6. Authenticate the T2 user; PEP enforces tenant/resource/action/approval binding and worker DB scope. Well-formed IDs or approval IDs are not permissions.
7. **No.** Fail closed: if mandatory integrity or permission checks cannot be verified, produce zero side effects. Return an appropriate error and audit the incident rather than falling back to `allow=true`.

### Practice exercise: designing an administrative role-grant command

Switch the problem from payouts to `role:assign`:

```text
Requester: tenant admin requests granting role "editor" to user U in T1.
Approver: independent security reviewer authorized to grant roles in T1.
Command: tenantId, targetUserId, requestedRole, scope, expiry,
         requesterId, policyVersion, resourceVersion.
Execution: IAM service applies role change only when approved snapshot
           is unchanged and current permissions/SoD remain valid.
```

Answer for yourself: which fields belong in the snapshot, which fields must re-evaluate at execution, what purpose binding should the signer/MAC enforce, how do you stop the requester from swapping `editor` to `tenant_admin`, and how is idempotency defined for role assignments?

**Hint:** permission ceilings matter as much as signatures. If a reviewer is allowed to approve `editor` yet forbidden from granting `tenant_admin`, a validly signed token for `tenant_admin` still **creates zero authority**.

## 15. Anti-tampering implementation checklist and takeaways

Before shipping any high-risk action to production, check every group below.

### 15.1. Before creating a request

1. **Explicit actions:** APIs map `payout:create-request`, `payout:approve`, and `payout:execute-approved` to distinct operations; new endpoints default to no access.
2. **Trusted actor and tenant:** subject from authentication/IAM; membership, resource, and tenant bindings from server, never treating bodies/headers as grants.
3. **Strict schemas:** reject unknown/duplicate fields, wrong types, amount overflows, and ambiguous aliases/encodings.
4. **Field-level permissions:** requesters may propose only action-appropriate fields; disallow modifying status, approval metadata, or policy version.
5. **Business validation:** verify funding source, recipient, status, limits, and object/tenant scope.
6. **CSRF when applicable:** browsers using ambient cookies require matching request proofs; bearer-only APIs have a different threat model yet still require authz.

### 15.2. At submit and approval

7. **Immutable snapshot:** freeze all obligation/risk-relevant fields using server-assigned versions and canonical digests.
8. **Approval binding:** reviewers view the exact snapshot; decisions bind request ID, tenant, action, digest, version, and expiry.
9. **Separation of Duties:** requesters never self-approve; reviewers satisfy roles, scopes, limits, and independence.
10. **Step-up assurance:** fresh MFA or transaction-specific confirmation when policy requires; never substitute MFA for content binding.
11. **Content edits require re-approval:** old approvals are invalid for new versions/digests.
12. **MAC/signatures if used:** server-only keys, purpose/audience/actor/tenant/resource bindings, TTL, nonces, key rotation, and strict canonicalization.

### 15.3. At execution

13. **Worker identity:** executors hold scoped service permissions for tenant/job/destination, never trusting `approved=true` flags in queues.
14. **Current policies:** re-check resource state, tenant suspension, reviewer grants/revocations, and limits/risk per consistency contract.
15. **CAS and transactions:** verify state/version/approval digest right at commit rather than relying on stale results.
16. **Anti-replay:** nonces/single-use states cannot be consumed twice under races.
17. **Idempotency:** one business operation carries a stable key, outbox/ledger, and provider outcome reconciliation.
18. **Fail closed:** missing PIP data, KMS outages, invalid approvals, or unverifiable policies prevent execution.

### 15.4. After commit

19. **Authoritative auditing:** separate requester, approver, executor; log digest/version, decision, idempotency, and real commit/provider results.
20. **Never log secrets:** bearer tokens, cookies, signing keys, MFA codes, full account numbers, and unnecessary sensitive data must be redacted.
21. **Tamper-evident evidence:** enforce integrity protections on audit/outboxes, control delete/edit rights, and use independent anchors if hash-chaining.
22. **Negative testing:** test altering every field, scope, and timestamp; assert **zero unauthorized DB writes/jobs/payments/emails/webhooks**.
23. **Concurrency testing:** concurrent reviewers/workers, pre-dispatch approval revocations, provider timeouts, duplicate queue deliveries, and retries.
24. **Policy reviews:** periodically verify policy versions, key rotations, service privileges, SoD, cached data, and all entry points.

### 15.5. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "User has a login token, so the payload is trustworthy." | Authentication does not guarantee body, route, or fields weren't altered |
| "Having an HMAC means the user is authorized." | HMAC checks origin/integrity per key; RBAC/ABAC and SoD are still needed |
| "Reviewer clicking Approve approves all future values." | Approvals must bind **exact content and version** |
| "Fresh MFA means no beneficiary check is needed." | MFA does not prove account/amount weren't swapped |
| "Same digest means permissions still hold." | Roles, grants, risk, and resource state can change after the digest |
| "System has idempotency so tampering can't happen." | Idempotency handles duplicates, not verifying actor, tenant, or content |
| "Queue signatures prevent replay." | Signed messages can still be replayed; nonces/idempotency/current policy are required |
| "Audit was written so we can allow and handle later." | Auditing never replaces blocking before side effects |
| "Client hides dangerous buttons so nobody can call the API." | Only server PEP enforcement stops direct calls |

**Core takeaways:**

- **Anti-tampering protects consistency across intent, reviewed content, approvals, and actual operations.** It complements authentication and authorization, never replacing them.
- **A high-risk command is a bound bundle**: subject, action, tenant, object, amount/fields, version, policy, approval, expiry, and trusted data sources.
- **Server-side immutable snapshots and binding approvals to digests/versions** prevent "approve A, run B"; editing content requires re-approval.
- **Hashes do not prove authenticity; HMACs/signatures do not grant permissions; CSRF, MFA, and idempotency do not replace RBAC/ABAC/SoD.**
- **Every boundary must enforce:** browser/API, reviewer, database transaction, queue/worker, downstream provider, and audit.
- **TOCTOU, revocation, replay, and external side effects** require version fences, transactions/outboxes, idempotency keys, and reconciliation.
- **When integrity proofs or live authorization are missing, deny by default/fail closed**; never open permissions to reduce operational errors.

**Conclusion:** A system protecting high-risk actions must answer simultaneously: **Who is acting? Do they hold permissions on the exact tenant/resource? What exact content was approved? Was content altered before use? Are approvals and execution conditions still valid? Can side effects repeat?** Only when all of these questions are backed by trusted evidence should the system execute.
