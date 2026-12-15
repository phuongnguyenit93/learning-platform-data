# Reauthentication — Re-authenticating Before High-Risk Actions

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision must evaluate **subject, action, resource, and context**. The **High-risk action** chapter applies this principle to operations with major consequences: deleting a tenant, transferring ownership, granting admin privileges, changing a payout account, exporting sensitive data, creating privileged API keys, or changing authentication methods.

**Reauthentication** means requiring a principal with an active login session to provide **fresh authentication evidence**, at an appropriate assurance level, before executing a sensitive action. The login session may still remain valid for viewing ordinary pages, yet the system must not skip fresh verification for dangerous operations.

For example: Bob is an administrator of tenant `org_a` and signed in during the morning. At 15:30, Bob wants to transfer full tenant administration rights to someone else. If the browser's session cookie was stolen, an attacker could reuse the old session to attempt that command. Requiring reauthentication with a sufficiently strong method establishes an **additional security boundary**, but must be combined with **authorization** for the exact tenant/action/resource and with transaction intent confirmation; an OTP code or a "Confirm" button alone does not grant authority to transfer an administrator.

> **Core principle:** **Reauthentication proves fresh confidence in the subject; authorization decides whether that subject may perform this action.** Both must be verified by the server for the exact session, tenant, resource, intent, and timestamp. Reauthentication evidence must never act as a reusable, unbounded pass or transfer to another action.

This lesson uses a multi-tenant SaaS model and TypeScript/SQL pseudocode examples for illustration. Thresholds, timeouts, and policies in examples are **pedagogical assumptions**, not mandatory values for every product. Concrete mechanisms must be reviewed against your threat model, standards, and operational requirements.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **authentication**, **reauthentication**, **MFA**, **step-up authentication**, **transaction authorization**, and **business authorization**.
2. Identify high-risk actions requiring fresh authentication evidence by **action, resource, tenant, and context**.
3. Design challenge/verification flows, authentication sessions, and reauthentication proofs that are **short-lived, narrowly scoped, and replay-resistant**.
4. Bind evidence to the verified actor, session, action, tenant, resource, and **canonicalized transaction intent**.
5. Evaluate the suitability of passwords, TOTP, push notifications, WebAuthn/passkeys, and recovery methods by risk level.
6. Place PEP/PDP/PIP on the server, re-checking permissions and business state before execution rather than trusting UI or client claims.
7. Defend against races, account switching, session theft, MFA fatigue, CSRF, phishing, replay, and TOCTOU.
8. Design secure auditing, clear UX notifications, and tests confirming **zero side effects on denial**.

## 2. Distinguishing five easily confused concepts

| Concept | Core question | Example |
| --- | --- | --- |
| **Authentication** | Who is using this session? | Signing in with a passkey or password + MFA |
| **Reauthentication** | Is there **fresh** evidence that the right subject still controls the session? | Re-verifying with a passkey before changing a payout account |
| **MFA** | Have at least two appropriate **independent factor types** been used? | Password + authenticator OTP; suitable multi-factor passkey with user verification |
| **Step-up authentication** | Does this action require a **higher assurance level** than the current one? | Requiring WebAuthn user verification for high-risk actions |
| **Authorization** | Does the current subject have permission to perform the **action on the resource in this tenant/context**? | Only `billing_admin@org_a` may change `org_a`'s payout account |
| **Transaction authorization / intent binding** | Did the user confirm **this exact transaction with these sensitive details**? | Confirming transfer to account X for amount Y, not merely "continue" |

**Reauthentication does not equal MFA.** A system might ask the user to re-enter their password and call it reauthentication, yet under a threat model defending against password theft/phishing, that may be insufficient. Conversely, a strong authenticator already used at login may require a **fresh assertion** and user verification check before a sensitive action.

**MFA does not equal authorization.** Bob may complete MFA successfully yet still not be a billing admin of tenant B. **Transaction authorization does not equal a legally binding digital signature**; it is a technical pattern for binding confirmation to transaction content per product design.

## 3. Why can a valid session still lack sufficient assurance?

A session cookie or access token tells you that a request is tied to a session/identity valid under its verification rules. It does not always tell you:

- Whether the principal still directly controls the device.
- How long ago the session authenticated and whether fresh authentication evidence exists.
- Whether the device was stolen or the session was copied.
- Whether the browser is tampered with by malicious scripts/malware.
- Whether the subject genuinely confirmed the **specific transaction** or was tricked into clicking a button.
- Whether permissions and tenant membership changed since the session was created.
- Whether the initial authenticator meets the assurance level required for the current action.

Policy example:

```text
User session:
  principalId = user_bob
  authenticatedAt = 09:00
  sessionActive = true
  originalAssurance = standard

Action:
  tenant:transfer-primary-admin @ org_a
  requestedAt = 15:30

Requirement:
  action permission + recipient eligibility
  fresh user verification / strong authenticator
  bounded reauth age
  proof bound to this transaction
  repeat authorization and commit checks
```

A 6-hour active session **does not make the session invalid**, yet it may exceed the operation's **freshness requirement**. Separate **session lifetime** from the **reauth freshness window**.

## 4. Threat model for high-risk operations

| Scenario | Risk | Relevant defense layers |
| --- | --- | --- |
| Attacker holds a valid session cookie | Calls APIs using the active session | Fresh reauthentication, session binding, policy |
| User is phished for password/OTP | Bypasses weak reauth | Phishing-resistant methods (e.g., WebAuthn), origin/RP checks |
| MFA push fatigue attack | User accidentally approves push | Number matching/intent context, rate limiting, stronger methods |
| Malicious script in page | Alters form/action or steals browser data | XSS defense, intent binding, server-side validation, token minimization |
| CSRF on permission-changing endpoint | Browser forced to send request | CSRF defense + reauth + authorization |
| Actor switches tenant after reauth | Uses tenant A proof for B | Tenant binding |
| Proof copied across two tabs | Replays another action or same action twice | One-time consumption + action/intent binding |
| Account switch in same browser | Bob's proof attributed to Alice | Principal/session binding |
| Role revoked after passing MFA | Unauthorized write at commit | Current authorization + transaction/authority guard |
| Worker processes command late | Old proof token trusted indefinitely | Expiry, workload identity, execution-time policy |
| Forgot password/device switch | Recovery flow weaker than action policy | Recovery assurance, cooldown/risk/secondary approval |

**Never claim reauthentication completely eliminates session hijacking.** If an attacker controls the logged-in device itself or tricks the user into confirming a transaction, additional protections are needed: intent binding, transaction-specific confirmation, anomaly detection, independent approval, and auditing.

## 5. Determining which actions must reauthenticate

Do not rely solely on route names or "only admin pages need it." Assess risk based on **impact, privileges, data, irreversibility, financial value, tenant scope, and context**.

| Illustrative action | Why it is dangerous | Possible additional conditions |
| --- | --- | --- |
| `tenant:delete` | Deletes broad scope of data | Strong reauth, two-step confirmation, retention, approval |
| `tenant:transfer-primary-admin` | Loss of tenant control | Reauth, recipient verification, SoD |
| `member:grant-admin` | Privilege escalation | Reauth + tenant-scoped permission + audit |
| `billing:change-payout-account` | Redirects funds | Strong reauth, account detail binding, risk checks |
| `api-key:create-privileged` | Creates privileged credentials | Reauth, minimal scope/TTL, one-time secret display |
| `security:disable-mfa` | Lowers account protection | Appropriate reauth, assured recovery method |
| `document:export-sensitive` | Bulk data leakage | Reauth, scope/field permissions, download checks |
| `audit:delete-retention` | Destroys evidence | Dedicated permission, independent approval; possibly prohibited outright |
| `profile:change-display-name` | Usually low risk | Not necessarily requiring reauth |

**Reauthentication is a conditional policy obligation**, not something every action must perform. For example, `member:grant-admin` might require reauth when granting `owner` but not for lower-privilege roles in a given environment. Avoid designing "every POST must re-enter password," which causes fatigue and habituates users to clicking through prompts blindly.

## 6. Decisions by subject–action–resource–context

A request:

```text
subject:
  authenticatedPrincipal = Bob
  sessionId = s_bob_891
  identityStatus = active
  membership = billing_admin@org_a

action:
  billing:change-payout-account

resource:
  tenant = org_a
  payoutConfiguration = payout_org_a
  revision = 42

context:
  reauthentication method/assurance
  reauthenticatedAt
  risk signals and MFA enrollment state
  request intent: newBankFingerprint = B123...
  policyVersion = billing-policy-v8
```

A `Permit` decision may require **all of the following simultaneously**:

1. Bob's authenticated session is active.
2. Bob is a billing admin **in the real tenant** of the payout configuration.
3. No explicit deny/suspension/delegation restriction applies.
4. Reauthentication meets the policy's method, assurance level, and freshness for the action.
5. Proof is unused and belongs to the exact session/principal/tenant/action/resource.
6. Proof/confirmation matches the server-canonicalized **transaction intent**.
7. Current resource remains in an editable revision/state.
8. No violation of dual control, cooldown, risk policy, or other obligations.

If a mandatory condition lacks evidence, never treat it as "true by default."

## 7. Reauthentication is an obligation, not a permission substitute

A policy engine may return:

```text
Decision:
  effect = Challenge
  requiredAssurance = phishing_resistant_with_user_verification
  maxReauthAgeSeconds = 180
  bindToIntent = true

After successful verification:
  effect = Permit   (only if permissions and business constraints still hold)
```

`Challenge` here is an **application workflow state** requesting an extra authentication step, **not a universal PDP effect** across every engine. Another PDP might return `Permit` with a `fresh-reauth` obligation or `Deny` with reason `STEP_UP_REQUIRED`. The system needs a clear contract:

- **Deny / NotApplicable:** lacks appropriate permission; do not execute.
- **Indeterminate:** fact source/authenticator/policy unavailable; do not execute.
- **Eligible but needs step-up:** potentially executable if the obligation is completed; not yet authorized to commit.
- **Permit with satisfied obligations:** re-verify conditions and guards before side effects.

**Never run mutations when only `Challenge` was returned.** A frontend displaying a reauth modal does not automatically inform the backend that the action is protected.

## 8. End-to-end flow: from click to commit

```mermaid
flowchart TD
  A["Client submits high-risk action intent"] --> B["Server PEP: authenticate + parse intent"]
  B --> C["Load real resource/tenant + authorization precheck"]
  C --> D{"Eligible and policy facts complete?"}
  D -->|Deny| X["403/404; no side effects"]
  D -->|Indeterminate| Y["503; fail closed"]
  D -->|Yes| E{"Fresh proof matching action/intention exists?"}
  E -->|Not yet| F["Create pending action + short-lived challenge"]
  F --> G["User verification via appropriate authenticator"]
  G --> H["Verify origin/RP/challenge/identity/assurance"]
  H --> I["Issue narrowly scoped reauth proof"]
  I --> J["Client submits intent + proof"]
  E -->|Exists| J
  J --> K["Re-authenticate session + check proof integrity/binding/expiry"]
  K --> L["PDP reauthorize + current resource/version"]
  L --> M{"Permit and proof unused?"}
  M -->|No| Z["Reject; no side effects"]
  M -->|Yes| N["Atomic consume proof + transaction guard"]
  N --> O{"Commit succeeds?"}
  O -->|No| W["Conflict/rollback; handle proof per contract"]
  O -->|Yes| P["Audit/outbox + safe response"]
```

**Separate clearly:** reauth before presenting confirmation, yet **never replace the final request's authorize step**. If the user changes transaction details after re-authenticating, you must create a new intent/proof or an equivalent flow designed to protect that change.

## 9. Session freshness and authentication methods

Relevant timestamps:

| Timestamp | Meaning |
| --- | --- |
| `sessionAuthenticatedAt` | Initial login authentication of the session |
| `lastVerifiedAt` | Last server-verified reauthentication |
| `challengeIssuedAt` | When the challenge was issued |
| `proofIssuedAt` | When the reauth proof became valid |
| `proofExpiresAt` | Deadline by which the proof may be used |
| `actionRequestedAt` | Final action request arrival at the server |
| `actionCommittedAt` | When the business transaction succeeded |

An illustrative assumption:

```text
Session duration: 12 hours
High-risk action reauth freshness: at most 3 minutes
Challenge expiry: 2 minutes
Action proof TTL: 90 seconds
Proof usage: single use for one canonical intent
```

These values are **not universal recommendations**. They depend on threat model, authenticator, action, product, and risk. Crucially, the **server** verifies timestamps using a trusted clock within defined clock-skew tolerances, never accepting client-sent `reauthenticatedAt`.

### Freshness is more than just time

An assertion from 30 seconds ago may **fail** if it belongs to another user, another session, another action, another tenant, or used a weaker method than required. Conversely, low-risk actions may not need a fresh proof if the session already holds sufficient assurance and freshness per policy.

## 10. Reauthentication is more than simple "re-enter password"

Example UI prompting for password re-entry:

```text
Modal:
  "To continue, re-enter your password"
```

This may be a valid reauthentication step under certain policies, but it has limitations:

- The password may already be leaked or phished.
- An attacker possessing the credential can pass this step.
- It does not confirm the user is approving **specific transaction content**.
- If the server stores/logs password reauth poorly, it introduces new risks.
- If the verify-password endpoint does not bind session/intent, the proof can be misused.

**Do not recommend plain passwords for all high-risk actions.** For high risk, prioritize phishing-resistant methods and appropriate user verification where deployable, paired with dedicated policies for account recovery and fallback methods.

## 11. Comparing reauthentication methods

| Method | Pros | Limitations, required protections |
| --- | --- | --- |
| Password re-entry | Familiar implementation | Vulnerable to phishing/reuse; no independent factor; needs rate-limiting and secure channel |
| TOTP authenticator | Adds possession factor when properly configured | Vulnerable to phishing/real-time relay; verify codes against replay |
| SMS/email OTP | Accessible | SIM swap, email takeover, phishing, delivery delay; unsuitable as sole strong factor for highly sensitive actions |
| Push approval | Fast UX | MFA fatigue, accidental approval; requires number matching/transaction context and anti-abuse |
| WebAuthn/passkey with user verification | Cryptographic challenge, RP/origin binding, and phishing-origin resistance | Requires genuine server checks; verify UV, credential binding, enrollment policy; does not imply transaction details were displayed |
| Hardware security key with user verification | Phishing-resistant when properly configured/verified | Backup devices and recovery must be secure; still must bind action intent |
| Independent approval (dual control) | Reduces single-actor risk | Does not replace actor reauthentication or second approver's authorization |

**Regarding passkeys:** A device-synced credential and a hardware-bound credential can have different key-protection properties. Never assume every passkey is hardware-bound. Select policies according to required assurance and trusted authenticator signals.

### Does "completed MFA at login" count as reauthentication?

Only when policy permits using **evidence that is still fresh enough and high enough in assurance**. Never accept indefinitely an `mfa=true` flag placed in a JWT hours earlier; if fresh user verification is needed, require a new assertion or a trusted session assurance mechanism meeting freshness rules.

## 12. Threat model for WebAuthn and passkeys

A secure WebAuthn assertion workflow requires:

1. Server generates a **sufficiently strong random challenge**, stored or validated in dedicated challenge state.
2. Challenge binds to principal/session/flow/tenant and expiration.
3. Client presents assertion request to an appropriate authenticator.
4. Server verifies **challenge**, RP ID hash, allowed origin, signature, credential ID belonging to principal, credential status, and required flags.
5. If policy requires **user verification**, server checks actual `UV`; never trust client options like `userVerification:"required"` alone.
6. Handle challenges as **single-use**, rejecting replays of old assertions.
7. Apply appropriate policy for authenticator backup state, credential status, and sign counter; **never treat a sign counter of 0 on synced passkeys as automatic proof of compromise**.
8. Record the server-verified assurance level and issue a narrow proof for the intent.

**WebAuthn does not automatically confirm a specific financial transaction.** A standard WebAuthn assertion proves user presence/verification to the relying party and challenge, but does not guarantee the authenticator displayed the exact amount/account. To achieve **transaction intent binding**, the server must bind the challenge to the canonical intent and display those details clearly in a trusted UI; threat models involving compromised clients must be evaluated separately.

## 13. Canonical intent: confirming the right transaction, not just the right person

Example payout account change:

```json
{
  "tenantId": "org_a",
  "action": "billing:change-payout-account",
  "resourceId": "payout_org_a",
  "requestedChange": {
    "country": "VN",
    "bankCode": "BANK_A",
    "accountNumber": "00012345678",
    "beneficiaryName": "Công ty A"
  },
  "expectedResourceVersion": 42
}
```

The server must:

- Normalize/validate against a business schema; never hash arbitrary client bodies directly.
- Apply normalization rules for Unicode, account numbers, bank codes, whitespace, and field ordering.
- Define a versioned **canonical representation** for the exact sensitive fields.
- Compute the digest using a deterministic algorithm and serialization over **validated data**.
- Bind challenge/proof to the digest, action, tenant, resource, expected version, and principal/session.
- Verify the final request matches the digest and authoritative data sources before commit.

If Bob confirms changing payout to account X, another tab must not be allowed to use that proof to switch to account Y, even if Bob is an admin and the proof is unexpired.

### Canonicalization must be versioned

```text
intentVersion = 1
canonicalFields =
  action, verifiedTenantId, resourceId,
  expectedResourceVersion,
  normalizedBankCode, normalizedAccountNumber,
  normalizedBeneficiaryName, normalizedCountry

intentDigest = SHA-256(typed, versioned canonical representation)
```

Never rely on free-form `JSON.stringify(req.body)` as a trusted standard: key ordering, default values, Unicode, number formatting, and disallowed fields can produce different representations of the same business operation or enable field swapping. In practice, design a canonical encoder with clear test vectors and schema versions.

## 14. Pending intent and challenge are two separate entities

A clean separation:

| Entity | Function | Bindings |
| --- | --- | --- |
| **PendingAction** | Records validated transaction request, not yet executed | actor/session/tenant/action/resource/intentDigest/resourceVersion/expiry |
| **AuthChallenge** | Challenge sent to authenticator | pendingActionId/actor/session/method/challenge/expiry/used |
| **ReauthProof** | Server-verified proof of challenge for pending action | pendingActionId/principal/session/assurance/authTime/expiry/consumed |
| **Business mutation** | Actual action after final authorization | Role guard, resource version, proof consumption, audit/outbox |

Separating entities helps:

- Avoid leaking passwords/OTPs in business payloads.
- Limit challenge attempts and lock pending actions.
- Prevent reusing one proof across two actions.
- Re-authenticate without prematurely triggering side effects.
- Audit reauth success/failure separately from business commit/rollback.

A state machine:

```mermaid
stateDiagram-v2
  [*] --> Pending: Validated intent
  Pending --> Challenged: Challenge issued
  Challenged --> Verified: Authenticator proof valid
  Challenged --> Expired: TTL exceeded
  Challenged --> Cancelled: User cancel / attempt limit
  Verified --> Executing: Final PEP + atomic claim
  Verified --> Expired: Proof TTL exceeded
  Executing --> Committed: Guard + mutation commit
  Executing --> Rejected: Authority/resource changed
  Committed --> [*]
  Expired --> [*]
  Cancelled --> [*]
  Rejected --> [*]
```

**Never automatically transition `Rejected` back to `Verified` after the user edits the intent.** When action/resource/critical fields change, initialize an appropriate new pending intent and require fresh confirmation per policy.

## 15. Proofs must be short-lived, single-use, and fully bound

Illustrative proof record:

```json
{
  "proofId": "reauth_7e93",
  "pendingActionId": "pa_4c12",
  "principalId": "user_bob",
  "sessionIdHash": "hash-of-verified-session-identifier",
  "tenantId": "org_a",
  "action": "billing:change-payout-account",
  "resourceId": "payout_org_a",
  "intentDigest": "sha256:canonical-intent-digest",
  "expectedResourceVersion": 42,
  "assurance": "phishing-resistant-uv",
  "verifiedAt": "2026-11-28T08:30:00Z",
  "expiresAt": "2026-11-28T08:31:30Z",
  "consumedAt": null
}
```

This is an **illustrative schema**, not a self-contained integrity token. If proofs pass through the client as bearer tokens, use opaque random references or properly signed/encrypted tokens, verify issuer/audience/scope, and enforce server-side anti-replay. **Signing a JWT with `used:false` in the payload does not prevent it from being sent multiple times**; single-use requires reliable consumption state or equivalent anti-replay enforcement.

### Verification boundary

```text
Current request:
  verifiedPrincipalId = Bob
  verifiedSessionHash = s_hash_891
  requestedAction = billing:change-payout-account
  actualResourceTenant = org_a
  actualResourceId = payout_org_a
  canonicalIntentDigest = D1

ReauthProof:
  principalId = Bob
  sessionHash = s_hash_891
  action = billing:change-payout-account
  tenantId = org_a
  resourceId = payout_org_a
  intentDigest = D1
  expired = false
  consumed = false

Only then proceed to final authorization + atomic guard.
```

**Never carry a proof across tenants, sessions, actions, resources, or altered transaction intents.** Receiving a valid proof does not guarantee current roles/ACLs remain intact; the PDP must re-check.

## 16. Server-side reauthentication gate: PEP and PDP

```mermaid
flowchart TD
  A["Final POST high-risk action"] --> B["Authenticate current session"]
  B --> C["Parse canonical intent; load real resource tenant"]
  C --> D["PDP: current RBAC/ABAC/ACL/SoD permission"]
  D -->|Deny| X["403/404 no mutation"]
  D -->|Indeterminate| Y["503 no mutation"]
  D -->|Eligible| E["Read reauth proof from trusted store"]
  E --> F{"Actor/session/action/tenant/resource/digest match?"}
  F -->|No| Z["Reject/no mutation"]
  F -->|Yes| G{"Assurance/freshness/nonce/single-use valid?"}
  G -->|No| Z
  G -->|Yes| H["Transaction: claim proof + guard authority/state"]
  H --> I{"Business commit?"}
  I -->|No| J["Conflict/abort; terminal or retry policy"]
  I -->|Yes| K["Audit/outbox + safe response"]
```

In this model:

- **PEP:** controller + command service blocks the action unless both Permit and proof exist.
- **PDP:** evaluates `billing:change-payout-account` on the tenant's real payout configuration.
- **PIP:** identity/session assurance, membership, resource owner/ACL, tenant status, recipient, and risk.
- **PAP:** manages policies on who has permissions, when strong reauth is needed, and other obligations.

**Treat reauthentication as an additional condition, not a shortcut to bypass authorization.**

## 17. Do not delegate reauthentication authority to the frontend

Anti-pattern example:

```tsx
// WRONG if the server blindly trusts this value from the client.
const [reauthenticated, setReauthenticated] = useState(false);

async function changePayout(data: unknown) {
  if (reauthenticated) {
    await fetch("/api/billing/payout", {
      method: "POST",
      body: JSON.stringify({
        ...data as object,
        reauthenticated: true
      })
    });
  }
}
```

Users can edit JavaScript, send requests from another client, or set `reauthenticated=true`. The frontend may use flags to **drive modal navigation**, but the server must verify the challenge/proof and authorization.

Similarly, a disabled button or a page displaying "You just re-authenticated" is not security evidence; session/token/challenge state must be checked on the server.

## 18. Challenge security: entropy, expiry, attempts, and single-use

A challenge is effective when:

1. Generated using an appropriate cryptographic random source, **never predictable timestamps or counters**.
2. Has a unique ID or nonce within the issuer's domain.
3. Bound to principal, session, and pending intent; not a generic challenge shared across all actions.
4. Has a short lifetime checked against the server's clock.
5. Enforces reasonable attempt limits and rate limiting per principal/session/IP/device/risk.
6. After terminal success/failure, invalidates/blocks replay.
7. Error details do not enable guessing users, credential IDs, or account recovery state.
8. Never logs OTPs, passwords, or raw cryptographic assertions.

### Can an expired challenge be "extended"?

Never simply bump `expiresAt` on an already exposed or expired challenge. When a retry is needed, create a new challenge bound to the same pending action if policy still allows; if the pending action/intent changed, recreate the request.

## 19. MFA, step-up, and downgrade risks

A user may have multiple authenticators:

```text
Enrolled:
  - Passkey WebAuthn with user verification
  - TOTP fallback
  - Recovery codes

High-risk policy:
  requiredAssurance = phishing-resistant with UV
```

If the user clicks "Try another way" and the system automatically accepts **email OTP** without re-checking the assurance requirement, attackers can bypass the strong step via a weaker method. This is an **assurance downgrade**.

Design:

- List **only methods meeting policy**, or route users into a dedicated recovery flow with strengthened controls.
- A reauth method failing requirements must **prevent committing the action**, not merely warn.
- Never treat `remember this device`, `trusted browser`, or MFA bypass flags as permanent certification for high-risk actions.
- If emergency break-glass is needed, require a separate principal/workflow, scope, approval, audit, and time bound; never silently add a "skip reauth" button.
- Managing authenticator enrollment/removal can itself be a **high-risk action** requiring anti-lockout/anti-takeover policies.

## 20. Tenant, object, and least-privilege authorization

Suppose Lan holds `billing_admin@org_b` and knows ID `payout_org_a`. Lan might complete very strong WebAuthn; she must still be denied when modifying A's payout.

| Evidence | Enough to change org_a's payout? | Why |
| --- | --- | --- |
| Lan's session is valid | No | Authentication ≠ resource permission |
| Lan's WebAuthn reauth just succeeded | No | Proves actor, does not grant role@A |
| Lan is admin of org_b | No | Role in wrong tenant |
| Bob is `billing_admin@org_a` | Not yet enough | Needs appropriate reauth + state/intent/policy |
| Bob's proof for payout X | Cannot use for payout Y | Intent binding |
| Bob's proof for tenant A | Cannot use for tenant B | Tenant scope |
| Permission `billing:read` | No | `billing:change-payout-account` is a distinct action |

**Never use global `isAdmin=true` or `hasPassedMfa=true`** to allow every high-risk operation. For an object belonging to a real tenant, the PEP must check scoped roles/grants and relevant SoD/ABAC rules.

## 21. TypeScript: contract for pending actions and reauth proofs

The example below illustrates **changing a payout account**. Types and helpers only demonstrate architecture; they are not a standalone authentication library.

```ts
type Action = "billing:change-payout-account";
type ReauthAssurance =
  | "password-only"
  | "mfa-otp"
  | "phishing-resistant-uv";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  sessionIdHash: string;       // Server-issued opaque/keyed reference, not from body
};

type PayoutResource = {
  id: string;
  tenantId: string;
  version: number;
  status: "active" | "frozen";
};

type PayoutChange = {
  country: string;
  bankCode: string;
  accountNumber: string;
  beneficiaryName: string;
};

type CanonicalIntent = {
  version: 1;
  action: Action;
  tenantId: string;
  resourceId: string;
  expectedResourceVersion: number;
  normalizedChange: PayoutChange;
};

type PendingAction = {
  id: string;
  actorId: string;
  sessionIdHash: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  expectedResourceVersion: number;
  intentDigest: string;
  status: "PENDING" | "VERIFIED" | "EXECUTING" |
          "COMMITTED" | "REJECTED" | "EXPIRED";
  expiresAtMs: number;
};

type ReauthProof = {
  id: string;
  pendingActionId: string;
  actorId: string;
  sessionIdHash: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  intentDigest: string;
  verifiedAtMs: number;
  expiresAtMs: number;
  assurance: ReauthAssurance;
  consumedAtMs: number | null;
};

type AuthzDecision =
  | { effect: "Permit"; revision: string; policyVersion: string }
  | { effect: "Deny"; reason: string }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate"; reason: string };

const REAUTH_MAX_AGE_MS = 3 * 60 * 1000; // Illustrative.
```

### Important assumptions

- `VerifiedPrincipal` is constructed after server-side session authentication; **never take `principalId`/`sessionHash` from JSON requests**.
- `sessionIdHash` should be a server-generated reference or keyed digest, not a raw session cookie or an easily guessable hash of a weak token; match against the verified session and protect the value in audits/storage.
- `PayoutResource` contains the real tenant from DB; accept resource ID only as a lookup parameter, then verify relationships and scope.
- `CanonicalIntent` is the value **after runtime validation and normalization**, not the raw request.
- `AuthzDecision.revision` is only useful if the service genuinely checks authority changes at commit.
- `ReauthProof.assurance` comes from the verifier that validated the authenticator; never accept it from client input.

## 22. TypeScript: normalizing intent and creating a reauthentication request

Pseudocode starts with the request:

```http
POST /api/tenants/org_a/payout/reauth-intents
Content-Type: application/json
Cookie: session=...
X-CSRF-Token: <server-issued-value>

{
  "resourceId": "payout_org_a",
  "expectedVersion": 42,
  "change": {
    "country": "VN",
    "bankCode": "BANK_A",
    "accountNumber": "00012345678",
    "beneficiaryName": "Công ty A"
  }
}
```

The server does not execute the change when creating the intent:

```ts
async function createPayoutReauthIntent(req: Request, reply: Reply) {
  const actor: VerifiedPrincipal | null =
    await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED" });
  }

  const input = parsePayoutChangeRequest(req.body);
  if (!input) {
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  let resource: PayoutResource | null;
  let decision: AuthzDecision;
  try {
    resource = await payoutRepository.loadTrustedById(input.resourceId);
    if (!resource || resource.tenantId !== req.params.tenantId) {
      return reply.status(404).send({ error: "NOT_FOUND" });
    }
    decision = await policy.evaluate({
      actorId: actor.id,
      action: "billing:change-payout-account",
      resource,
      context: { phase: "preflight" }
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE"
    });
  }

  if (decision.effect !== "Permit") {
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN"
      });
  }

  // Parse + normalize on server and hash only allowlisted fields.
  const canonical: CanonicalIntent =
    canonicalPayoutIntent({
      action: "billing:change-payout-account",
      tenantId: resource.tenantId,
      resourceId: resource.id,
      expectedResourceVersion: input.expectedVersion,
      normalizedChange: normalizeVerifiedPayoutChange(input.change)
    });
  if (input.expectedVersion !== resource.version) {
    return reply.status(409).send({ error: "RESOURCE_CHANGED" });
  }

  const intentDigest = await intentCodec.sha256Canonical(canonical);
  const pending = await pendingActions.create({
    actorId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    tenantId: resource.tenantId,
    action: canonical.action,
    resourceId: resource.id,
    expectedResourceVersion: resource.version,
    intentDigest,
    // Server stores canonical intent with restricted DB privileges;
    // never rely on client body at the final step.
    canonicalIntent: canonical,
    expiresInSeconds: 300
  });

  return reply.status(201).send({
    pendingActionId: pending.id,
    requiredAssurance: "phishing-resistant-uv",
    displayConfirmation: formatMaskedIntentForUser(canonical)
  });
}
```

**Note:** `policy.evaluate` in this example may check membership/SoD/tenant at preflight; a preflight `Permit` only permits **initiating the workflow**, not final permission to change payout funds. `parsePayoutChangeRequest` must reject unknown fields such as `isAdmin`, `approvedBy`, `role`; `normalizeVerifiedPayoutChange` must validate actual formats without stripping significant characters like leading zeros from account numbers.

### Issuing a WebAuthn challenge after preflight

After the server creates a pending action, a separate endpoint issues a challenge and returns only the **PublicKeyCredentialRequestOptions** needed by the browser. It must re-verify session/principal and pending action, never blindly accepting an arbitrary `pendingActionId` to issue a challenge:

```ts
async function startPayoutReauth(req: Request, reply: Reply) {
  const actor = await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED" });
  }

  const pending = await pendingActions.loadForPrincipal({
    id: req.params.pendingId,
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash
  });
  if (!pending || pending.status !== "PENDING" ||
      pending.expiresAtMs <= trustedClock.nowMs()) {
    return reply.status(404).send({ error: "REAUTH_NOT_AVAILABLE" });
  }

  const options = await webAuthnService.issueChallenge({
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    pendingActionId: pending.id,
    intentDigest: pending.intentDigest,
    requireUserVerification: true,
    expiresInSeconds: 120
  });
  return reply.status(200).send({ publicKey: options });
}
```

`webAuthnService.issueChallenge` must use a cryptographic random source, store the challenge bound to **principal/session/pendingActionId/intentDigest/expiry** in a trusted store, limit concurrent challenges, and ignore caller-claimed credential IDs/assurances. Depending on design, a pending action may start multiple challenge attempts, but each older challenge must be invalidated or uniquely managed so an old assertion cannot win after a new challenge is issued.

### Do not disclose out-of-scope resources

If the principal is not permitted to know a payout configuration exists, the preflight endpoint must use an appropriate `403/404` response and **never return bank names, beneficiaries, or owners**. Rate limiting, anti-enumeration, and auditing still apply to intent creation requests.

## 23. TypeScript: verifying WebAuthn assertion and issuing proof

The pseudocode below assumes a standards-compliant WebAuthn verifier with access to the registered credential store. **Do not implement signature/credential verification in a few lines of pseudocode and treat it as production.**

```ts
type ServerVerifiedAssertion = {
  principalId: string;
  credentialId: string;
  userVerified: boolean;
  rpId: string;
  origin: string;
  verifiedChallengeId: string;
  verifiedAtMs: number;
};

async function finishPayoutReauth(req: Request, reply: Reply) {
  const actor = await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED" });
  }

  const submitted = parseReauthFinishBody(req.body);
  if (!submitted) {
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  const pending = await pendingActions.loadForPrincipal({
    id: submitted.pendingActionId,
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash
  });
  if (!pending || pending.status !== "PENDING" ||
      pending.expiresAtMs <= trustedClock.nowMs()) {
    return reply.status(400).send({ error: "REAUTH_NOT_AVAILABLE" });
  }

  let assertion: ServerVerifiedAssertion;
  try {
    assertion = await webAuthnService.verifyAndConsumeChallenge({
      principalId: actor.id,
      sessionIdHash: actor.sessionIdHash,
      pendingActionId: pending.id,
      challengeId: submitted.challengeId,
      credentialResponse: submitted.credentialResponse,
      expectedRpId: "example.com",
      allowedOrigins: ["https://app.example.com"],
      requireUserVerification: true
    });
  } catch {
    await reauthAudit.recordFailure({
      principalId: actor.id,
      pendingActionId: pending.id,
      category: "AUTHENTICATOR_VERIFICATION_FAILED"
    });
    return reply.status(403).send({ error: "REAUTH_FAILED" });
  }

  if (assertion.principalId !== actor.id ||
      !assertion.userVerified ||
      assertion.verifiedChallengeId !== submitted.challengeId) {
    return reply.status(403).send({ error: "REAUTH_FAILED" });
  }

  // Only the trusted verifier issues the proof; do not copy
  // credential responses, private keys, or raw assertions into proof.
  // issueForPendingAction: atomic insert proof + PENDING -> VERIFIED;
  // reject if pending changed, expired, or already has a valid proof.
  const proof = await reauthProofStore.issueForPendingAction({
    pendingActionId: pending.id,
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    tenantId: pending.tenantId,
    action: pending.action,
    resourceId: pending.resourceId,
    intentDigest: pending.intentDigest,
    assurance: "phishing-resistant-uv",
    verifiedAtMs: assertion.verifiedAtMs,
    expiresInSeconds: 90
  });
  return reply.status(200).send({ reauthProofId: proof.id });
}
```

### Requirements for `verifyAndConsumeChallenge` to be genuinely trustworthy

The function must fully verify the cryptographic assertion, registered credential, RP ID hash, origin, challenge, operation type, credential status, user verification flag, and policy-required attributes. **Never trust a browser-assigned `assertion.userVerified`**: the `ServerVerifiedAssertion` object may only be created **after the server-side verifier has proven** those conditions.

`verifyAndConsumeChallenge` must consume the challenge **atomically or via an equivalent anti-replay mechanism**—never querying `used=false` in one query and updating asynchronously. `reauthProofStore.issueForPendingAction` must **write the proof and transition the pending action to `VERIFIED` atomically** (or use an equivalent trusted protocol), only while pending is still `PENDING`, unexpired, and matches the verified challenge. It must also refuse issuing a second proof for an already verified/committed pending action. A valid assertion must not allow selecting a different pending action afterward.

### Note on authentication sources

`expectedRpId` and `allowedOrigins` in the example are configuration placeholders for a hypothetical app. In a real system, the list must match deployed domains, never taken from request-asserted `Host` or `Origin` headers without verified trust boundaries.

## 24. TypeScript: final PEP reauthorize, consume proof, and commit

At the final step, the client sends only the **pending action ID and proof reference**; transaction values come from the canonical record stored/matched on the server.

```http
POST /api/tenants/org_a/payout/reauth-intents/pa_4c12/commit
Content-Type: application/json
Cookie: session=...
X-CSRF-Token: <server-issued-value>

{
  "reauthProofId": "reauth_7e93",
  "idempotencyKey": "req_91d"
}
```

Controller:

```ts
async function commitPayoutChange(req: Request, reply: Reply) {
  const requestId = makeTrustedRequestId();
  const actor = await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED", requestId });
  }

  const body = parseCommitBody(req.body);
  const pendingId = parsePendingId(req.params.pendingId);
  if (!pendingId || !body) {
    return reply.status(400).send({ error: "INVALID_REQUEST", requestId });
  }

  let pending: PendingAction | null;
  let resource: PayoutResource | null;
  let decision: AuthzDecision;
  try {
    pending = await pendingActions.loadForPrincipal({
      id: pendingId,
      principalId: actor.id,
      sessionIdHash: actor.sessionIdHash
    });
    if (!pending || pending.tenantId !== req.params.tenantId ||
        pending.status !== "VERIFIED") {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    resource = await payoutRepository.loadTrustedById(pending.resourceId);
    if (!resource || resource.tenantId !== pending.tenantId) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    decision = await policy.evaluate({
      actorId: actor.id,
      action: "billing:change-payout-account",
      resource,
      context: { phase: "commit", proofRequired: true }
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  if (decision.effect !== "Permit") {
    await auditAuthorizationAttempt({
      requestId, actorId: actor.id,
      action: "billing:change-payout-account",
      tenantId: resource.tenantId,
      resourceId: resource.id,
      effect: decision.effect,
      outcome: "NOT_EXECUTED"
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN",
        requestId
      });
  }

  // Same authority/transaction domain: check proof + resource version
  // + permissions at commit; never accept proof just because ID exists.
  const outcome = await payoutCommands.commitWithReauthGuards({
    actorId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    verifiedTenantId: resource.tenantId,
    pendingActionId: pending.id,
    reauthProofId: body.reauthProofId,
    expectedResourceId: resource.id,
    expectedResourceVersion: pending.expectedResourceVersion,
    expectedIntentDigest: pending.intentDigest,
    requiredAssurance: "phishing-resistant-uv",
    maxProofAgeMs: REAUTH_MAX_AGE_MS,
    expectedPolicyRevision: decision.revision,
    idempotencyKey: body.idempotencyKey,
    requestId
  });

  if (outcome.kind === "CONFLICT") {
    return reply.status(409).send({ error: "REAUTH_OR_STATE_CHANGED", requestId });
  }
  if (outcome.kind === "DENIED") {
    return reply.status(403).send({ error: "FORBIDDEN", requestId });
  }
  return reply.status(200).send({
    data: { status: "payout-change-pending-review" },
    requestId
  });
}
```

In this example, the business operation may simply set `pending review` status to complete **dual control** before activating the new payout. `commitWithReauthGuards` must itself enforce the checks described by the controller; passing `expectedPolicyRevision` accomplishes nothing if the service ignores it.

The command service must load the **immutable canonical intent** from the server-side pending record, verify the digest and compare against the proof, and only then use the stored bank values to create the review request. Never pull beneficiary details from a different commit body, and never allow editing a pending record once it is `VERIFIED`. Any change to action, resource, account, or version must initiate a new intent.

**Critical security boundary:** The controller precheck and command guard must remain consistent on actor/action/tenant/resource. If the permission source resides in an identity DB separate from the payout DB, a transaction in the payout DB **cannot lock role revocation in the identity DB**. When immediate revocation at commit is required, use genuine authority fencing/coordination or define an explicit acceptable consistency window.

## 25. SQL: consuming single-use proof alongside business mutation

An illustrative schema for a system hosting pending actions, proofs, and payout configurations in the same transactional database:

```sql
-- Conceptual PostgreSQL; identifiers/types depend on application schema.
CREATE TABLE pending_high_risk_actions (
  id UUID PRIMARY KEY,
  actor_id UUID NOT NULL,
  session_hash BYTEA NOT NULL,
  tenant_id UUID NOT NULL,
  resource_id UUID NOT NULL,
  action TEXT NOT NULL,
  intent_digest BYTEA NOT NULL,
  expected_resource_version BIGINT NOT NULL,
  canonical_intent_encrypted BYTEA NOT NULL,
  status TEXT NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  committed_at TIMESTAMPTZ
);

CREATE TABLE reauth_proofs (
  id UUID PRIMARY KEY,
  pending_action_id UUID NOT NULL
    REFERENCES pending_high_risk_actions(id),
  actor_id UUID NOT NULL,
  session_hash BYTEA NOT NULL,
  assurance TEXT NOT NULL,
  verified_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  consumed_at TIMESTAMPTZ,
  UNIQUE (pending_action_id)  -- Example: at most one proof per pending action
);
```

`canonical_intent_encrypted` is **one option** for storing validated payloads, not the sole requirement; if storing canonical intents in plaintext, apply sensitive data checks, encryption at rest, access controls, and proper retention. Never store raw secrets/OTPs/passwords in these tables.

### Transaction pattern

```sql
BEGIN;

-- Step 1: Lock pending action for the exact actor/session/tenant.
SELECT id, resource_id, intent_digest, expected_resource_version
FROM pending_high_risk_actions
WHERE id = :pending_id
  AND actor_id = :verified_actor_id
  AND session_hash = :verified_session_hash
  AND tenant_id = :verified_tenant_id
  AND action = 'billing:change-payout-account'
  AND status = 'VERIFIED'
  AND expires_at > CURRENT_TIMESTAMP
FOR UPDATE;

-- Application MUST verify SELECT returned exactly 1 row.
-- Step 2: Claim proof for same pending action, matching assurance/time.
UPDATE reauth_proofs
SET consumed_at = CURRENT_TIMESTAMP
WHERE id = :proof_id
  AND pending_action_id = :pending_id
  AND actor_id = :verified_actor_id
  AND session_hash = :verified_session_hash
  AND assurance = 'phishing-resistant-uv'
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND verified_at <= CURRENT_TIMESTAMP
  AND verified_at >= CURRENT_TIMESTAMP - INTERVAL '3 minutes'
RETURNING id;

-- Application MUST verify UPDATE claimed exactly 1 row;
-- must not commit without a valid proof.

-- Step 3: Lock/guard payout config, tenant, version, state;
-- query below only illustrates state guard, does NOT automatically
-- check membership, deny, policy revision, or dual control.
UPDATE payout_configurations
SET status = 'pending_review',
    version = version + 1
WHERE id = :verified_resource_id
  AND tenant_id = :verified_tenant_id
  AND status = 'active'
  AND version = :expected_resource_version
RETURNING id, tenant_id, version;

-- Application MUST verify UPDATE touched exactly 1 row.
-- Step 4: Mark pending committed, write audit/outbox
-- in the same transaction; if any step fails,
-- ROLLBACK all, never return success.
COMMIT;
```

**This SQL skeleton is incomplete for production:** it omits `intent_digest`/canonical intent checks in the UPDATE, updating the new payout payload, and locking external authority sources outside the DB. Command logic must cross-verify the pending row, proof, canonical payload, resource version, policy, and state with explicit checks. Never copy `BEGIN...COMMIT` while omitting checks after each SQL statement.

### Single-use must be atomic

Two concurrent requests using the same `proof_id`:

```text
Request A: claim proof -> 1 row -> business transaction
Request B: claim proof -> 0 rows -> reject
```

Only one request may **claim/consume** the proof if storage and transactions enforce proper locking/unique constraints. If proofs reside in an auth service separate from the payout DB, achieving **end-to-end** single-use requires coordination, lease/claim lifecycles, or sagas/compensation; a local transaction cannot create atomicity across two independent databases.

### Rollback and proof reuse

If claiming and mutation share **the same transaction**, rollback reverts `consumed_at`. Your workflow must decide whether to permit retrying the same intent after a transient conflict. For highly sensitive actions, you may choose to **permanently consume a proof after one attempt** and require fresh reauth; that choice must be supported by a dedicated state machine and commit mechanism. **Never silently allow an old proof to be reused with a modified intent.**

## 26. Idempotency differs from single-use proofs

A payout-change API may be retried due to a network timeout after commit. The client resends the same `idempotencyKey` and `proofId`.

**Idempotency** returns the outcome of the **exact previously committed request** rather than executing a second time. **Single-use proof** prevents new requests from reusing authentication authority. To combine both:

- Store idempotency records scoped by actor/session/tenant/action/intent digest.
- Verify the key matches the same scope and payload; if intent differs, reject.
- For a previously committed request, return the **stored outcome** (without running a new business mutation) after authenticating the caller and checking disclosure rules.
- For a new key with an already-consumed proof, reject even if the business resource would still allow the operation.
- Once a pending action is `COMMITTED`, never reset it to `VERIFIED` merely because the client retried.

**Never use a client-chosen `idempotencyKey` as reauthentication evidence**; it is a business deduplication mechanism, not an authenticator.

## 27. Reauthentication in microservices and async jobs

Example:

```text
Browser -> Account API (reauth challenge)
        -> Auth Service (verify WebAuthn)
        -> High-Risk Command Service (proof/intent record)
        -> Queue (ChangePayoutCommand)
        -> Billing Worker
        -> Payout DB / downstream payment provider
```

Distinguish:

1. **Reauth verification:** Auth Service verifies the assertion; issues intent-bound proof with issuer/assurance/expiry.
2. **Command authorization:** Command Service checks actor, tenant/action/resource, and proof; creates a scoped verified command.
3. **Execution authorization:** Worker verifies workload identity, command provenance, status, and policy at execution time.
4. **Business transaction:** Guards version, role/revocation, approval flow; commit/outbox.
5. **Downstream action:** Payment provider, export, or notification enforced under separate service capabilities/permissions.

If a job runs after the proof expires, **state the semantics explicitly**: either the proof served to confirm and seal the command at enqueue while the worker executes an authorized command with bounded expiry/authority, or the worker must require fresh reauth at execution. Never treat an expired proof as an unbounded license by default.

### Choosing semantics for high-risk actions

A conservative policy for changing payouts:

- Reauth proof must be valid and single-use when **accepting and sealing the command**.
- Command is source-authenticated, binds actor/tenant/resource/intent/nonce, and has an execution deadline.
- Worker verifies **current business authorization**, resource state, revocations, and policy obligations at commit time.
- If fresh human presence is required right at execution and the job was delayed, require the user to restart the workflow; never stash cookies/passwords in the queue.
- Never place raw WebAuthn assertions, OTPs, access tokens, or session cookies in a message broker.

**Never treat a worker's broad workload credential as business authority on an actor's behalf.** That creates a confused deputy risk.

## 28. Role, tenant, or session changes between challenge and commit

Timeline:

```text
t0: Bob holds billing_admin@org_a
t1: Bob creates pending action and verifies passkey
t2: Admin revokes Bob's billing_admin role
t3: Bob sends final commit with a valid reauth proof
```

At `t3`, the proof may be completely valid regarding authentication, yet **authorization is no longer Permit**. The server must Deny and create no payout mutation. Similarly:

- Payout config moves to another tenant or changes version.
- Tenant is suspended.
- User is disabled, session revoked, or account switched.
- Pending action expired/cancelled.
- Policy raises the required assurance level.
- A second reviewer revokes approval or recipient becomes invalid.
- An explicit deny appears before commit.

**These are two distinct clocks:** authenticator freshness and permission-fact freshness. You cannot substitute a recent `verifiedAt` timestamp for current authorization.

## 29. Defending against CSRF, XSS, and clickjacking

Reauthentication does not replace other web protections:

- **CSRF:** Endpoints creating intents, verifying, committing, and modifying authenticators must enforce CSRF protections if using cookies/sessions. Reauth proofs do not automatically prevent all CSRF vectors.
- **XSS:** Same-origin scripts can read/manipulate page data, forge forms, or abuse proofs in JavaScript. Use output encoding, strong CSP, minimal tokens in JS, strict intent binding, and threat-model analysis.
- **Clickjacking/UI redress:** Users may be tricked into clicking unintended confirmations. Consider `frame-ancestors`/`X-Frame-Options`, clear transaction confirmation, and independent verification where needed.
- **Session fixation:** Manage session rotation/renewal appropriately after authentication events, bind proofs to the active session identity, and never accept client-chosen session IDs.
- **Cross-origin/Host confusion:** WebAuthn verifiers must validate RP/origin against trusted config; never construct expected origin from arbitrary headers.
- **Replay:** Both challenges and proofs require single-use enforcement at their respective boundaries.

**Never claim "passkeys prevent all XSS."** Passkeys mitigate origin-based credential phishing, yet a malicious script running inside a legitimate origin can still manipulate the UI and trick users into confirming unintended actions.

## 30. User experience: security without approval fatigue

A sound flow:

1. Display the **exact action and impact** before reauth, e.g., "Change payout bank account for org_a."
2. Display key intent details (appropriately masked): bank, last four digits, beneficiary name, tenant.
3. Explain why reauthentication is needed: "This operation affects where payouts are sent."
4. Present only authenticators satisfying the assurance policy; never make weak fallbacks the default.
5. Allow cancellation; cancelling must invalidate the pending action/challenge.
6. On failure, provide safe next steps without leaking account enumeration or credential details.
7. On success, return the real state: `pending_review` differs from `applied`.
8. Provide action history, independent notification channels, and ways to report suspicious changes where appropriate.

### Accessibility or lost authenticators

Do not design a system that permanently locks out legitimate users, nor silently downgrade assurance without evaluation. Recovery may require dedicated identity proofing, waiting periods, notifications, secondary approvals, action restrictions, and fraud monitoring. Users must never self-select "skip reauthentication" to change payouts or disable MFA.

## 31. Rate limiting and defending against brute force / MFA fatigue

A reauthentication endpoint needs abuse controls:

| Risk | Mitigation |
| --- | --- |
| Repeated password/OTP guesses | Rate limits per account/session/device, adaptive delays, monitoring |
| MFA push spam | Challenge limits, number matching/transaction context, fatigue detection |
| Creating thousands of pending actions | Per-user/per-tenant quotas, TTLs, and pending cleanup |
| Guessing proof/challenge IDs | Opaque random IDs, verification, rate limits, non-verbose errors |
| Account enumeration | Generic errors, internal telemetry, limits |
| Replaying old assertions | Unique challenges + atomic consumption |
| Credential stuffing | Password controls, detection, strong MFA, risk checks |
| Intentional DoS lockouts | Balanced lockout policies; controlled recovery, never permanent lockout from attacker spam |

**Never log passwords, OTPs, raw WebAuthn authenticator data, session cookies, or proof secrets.** Logs should retain request/correlation ID, principal ID (when permitted), minimal action/tenant/resource references, method class, decision, and outcome.

## 32. Policy for changing and revoking authentication methods

Operations like `authenticator:enroll`, `authenticator:remove`, `recovery-code:regenerate`, or `mfa:disable` are especially sensitive because they directly impact protections over other high-risk actions.

Suggested policies:

- Do not let a low-assurance session delete the last strong authenticator without a secure workflow.
- When adding a new authenticator, verify the current actor holds sufficient assurance, check for takeover signals, and notify via secure channels.
- When all authenticators are lost, process recovery under a separate workflow with restricted privileges/time rather than "email OTP is enough."
- Never allow support operators to set `reauthenticated=true` in the DB to bypass checks unless through a strictly governed break-glass workflow.
- Lock/revoke pending actions and proofs upon account disablement, session invalidation, credential revocation, or severe risk signals per policy.
- Notify on security-critical changes with minimal data; audit both actor and executing workload.

### A logic loop to avoid

If "disabling MFA" requires strong MFA yet the user lost their device, provide a **separate recovery path**. However, recovery must not automatically inherit the same assurance level; apply post-recovery action restrictions or require secondary approval for high-value operations.

## 33. Auditing reauthentication, authorization, and transaction outcomes separately

Three distinct events:

```json
{
  "eventType": "REAUTH_VERIFIED",
  "requestId": "req_1",
  "actorId": "user_bob",
  "sessionReference": "hashed-session-reference",
  "pendingActionId": "pa_4c12",
  "methodClass": "webauthn-uv",
  "assurance": "phishing-resistant-uv",
  "verifiedAt": "2026-11-28T08:30:00Z",
  "outcome": "SUCCESS"
}
```

```json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req_2",
  "actorId": "user_bob",
  "action": "billing:change-payout-account",
  "tenantId": "org_a",
  "resourceId": "payout_org_a",
  "policyVersion": "billing-policy-v8",
  "decisionEffect": "Permit",
  "proofReference": "reauth_7e93"
}
```

```json
{
  "eventType": "HIGH_RISK_ACTION_OUTCOME",
  "requestId": "req_2",
  "pendingActionId": "pa_4c12",
  "actorId": "user_bob",
  "action": "billing:change-payout-account",
  "tenantId": "org_a",
  "resourceId": "payout_org_a",
  "intentDigestReference": "fingerprint-ref",
  "outcome": "PENDING_SECOND_APPROVAL"
}
```

**Reauth verified ≠ authorization Permit ≠ business COMMITTED.** A user may pass reauthentication yet lack the role; the PDP may Permit yet the DB rolls back; the command may only create a review request rather than switching the live payout.

Never log full account numbers, OTPs, passwords, raw assertions, proof tokens, or secrets into general audit logs. Restrict log access by tenant/role, protect integrity and retention; high-risk action audits must not be arbitrarily deletable by the actor who performed the operation.

## 34. Error semantics and preventing information disclosure

| Case | Illustrative response/flow | Mandatory rule |
| --- | --- | --- |
| Not logged in/session expired | `401` or safe login redirect | Do not create/commit action |
| Lacks permission on tenant/resource | `403` or `404` hiding existence | Do not disclose private data |
| Has role but needs reauth | `409 REAUTH_REQUIRED` or dedicated challenge flow | No mutation yet |
| Challenge wrong/expired/used | `400/403 REAUTH_FAILED` | Do not issue proof |
| Assurance lower than required | `403 STEP_UP_INSUFFICIENT` | Do not downgrade |
| Valid proof but different intent | `409/403 REAUTH_INTENT_MISMATCH` | No mutation |
| Proof already consumed | `409 REAUTH_ALREADY_USED` (or generic) | Do not execute twice |
| Role revoked after proof | `403/404` | No mutation |
| Resource/version changed | `409/412` | Do not use stale confirmation |
| Auth/PDP/PIP/verification source unavailable | `503` | Fail closed |
| Transaction succeeded but needs dual approval | `202`/pending review response | Do not report payout applied |

Status codes are **contract examples**, not mandatory standards for every API. For resources whose existence should stay hidden, avoid errors leaking tenant, owner, registered authenticators, proof references, or recipients. Internal audits may keep specific error codes while public responses remain terse.

## 35. Test all three boundaries, not just the reauth modal

A test verifying "user sees modal and enters valid OTP" is **insufficient**. Verify:

1. **Initiation/preflight:** Only principals eligible to perform the action in the real scope may create pending actions. Never leak private resources or cross tenants.
2. **Authenticator verification:** Challenge matches principal/session/pending intent/origin/RP, proper assurance, expiry, single-use, and attempt limits.
3. **Final commit:** Proof binds actor/session/action/tenant/resource/intent, permissions/SoD/state still hold, and commit guards plus single-use proof consumption are atomic.
4. **Side effects:** On Deny/expired/replay, DB, outbox, queue, payout configuration, and notifications must remain unchanged apart from legitimate audit/attempt tracking.
5. **Cross-surface:** Web forms, mobile APIs, CLIs, internal RPCs, workers, and legacy endpoints must protect the same action.

### Independent seed fixture

```text
Tenant org_a:
  Bob = billing_admin, session s_bob, valid WebAuthn credential
  Alice = viewer, session s_alice
  payout_org_a = active, version 42, bank account X

Tenant org_b:
  Lan = billing_admin@org_b
  payout_org_b = active, version 7, bank account Z

Policy:
  billing:change-payout-account => billing_admin in real tenant
  assurance => phishing-resistant-uv
  proof => single use, bound to intent, short TTL
  final state => pending review (dual approval workflow)
```

**Positive control:** Bob completes valid reauth for payout A, and the final request creates exactly **one** pending-review request. **Negative controls:** Alice viewer, Lan admin of tenant B, proof for wrong intent, revoked role, expired proof, and replay create zero valid requests.

## 36. Integration tests: right proof, right person, right transaction

This is **test pseudocode**. Helpers `api`, `fixture`, `testDb`, `testOutbox`, and `simulatedAuthenticator` are assumed project test utilities, not built-in libraries.

```ts
test("authorized Bob reauthenticates and submits exactly one intent",
  async () => {
    await fixture.resetPayout("org_a", "payout_org_a", 42);
    await fixture.makeBillingAdmin("user_bob", "org_a");
    const initial = await testDb.payout("org_a", "payout_org_a");

    const intent = await api.createPayoutIntent({
      as: "user_bob",
      tenantId: "org_a",
      resourceId: "payout_org_a",
      expectedVersion: 42,
      newBankAccount: "00012345678"
    });
    expect(intent.status).toBe(201);

    // Controlled test authenticator registered to user_bob
    // signing challenge bound to exact origin/RP/pending action.
    const proof = await simulatedAuthenticator.completeWebAuthn({
      actor: "user_bob",
      session: "s_bob",
      pendingActionId: intent.body.pendingActionId
    });
    expect(proof.status).toBe(200);

    const result = await api.commitPayoutIntent({
      as: "user_bob",
      tenantId: "org_a",
      pendingActionId: intent.body.pendingActionId,
      proofId: proof.body.reauthProofId,
      idempotencyKey: "one-valid-attempt"
    });
    expect(result.status).toBe(200);
    expect(result.body.data.status).toBe("payout-change-pending-review");

    const after = await testDb.payout("org_a", "payout_org_a");
    expect(after.version).toBeGreaterThan(initial.version);
    expect(await testDb.countPendingPayoutReviews(
      "org_a", "payout_org_a"
    )).toBe(1);
  }
);
```

Never use a `fixture.forceReauthenticated=true` shortcut to mock assertions in **every** test: it can mask challenge/verifier bugs. For negative WebAuthn cases, tests must intentionally produce assertions with wrong RP/challenge/UV using an appropriate test authenticator.

### Test changing intent while keeping proof

```ts
test("proof for bank X cannot authorize bank Y", async () => {
  const x = await fixture.createVerifiedPayoutIntent({
    as: "user_bob",
    tenantId: "org_a",
    bankAccount: "00012345678"
  });
  const before = await testDb.payout("org_a", "payout_org_a");
  const outboxBefore = await testOutbox.count(
    "org_a", "payout_org_a", "PayoutChangeRequested"
  );

  const response = await api.commitPayoutIntent({
    as: "user_bob",
    tenantId: "org_a",
    pendingActionId: x.pendingActionId,
    proofId: x.proofId,
    // Test harness attempts to alter data in final request.
    overrideChange: { accountNumber: "99999999999" }
  });
  expect([400, 403, 409]).toContain(response.status);
  expect(await testDb.payout("org_a", "payout_org_a")).toEqual(before);
  expect(await testOutbox.count(
    "org_a", "payout_org_a", "PayoutChangeRequested"
  )).toBe(outboxBefore);
});
```

In this lesson's standard API contract, the final request **does not accept `overrideChange`**, because the canonical intent is already stored on the server. This test intentionally sends a **disallowed field**; the parser must reject it. Also write an internal test proving the command service checks the digest against the persisted data rather than merely ignoring HTTP body fields.

### Test switching sessions

```ts
test("proof cannot be used from another session of same user", async () => {
  const p = await fixture.createVerifiedPayoutIntent({
    as: "user_bob",
    session: "s_bob_1",
    tenantId: "org_a"
  });
  const response = await api.commitPayoutIntent({
    as: "user_bob",
    session: "s_bob_2",
    tenantId: "org_a",
    pendingActionId: p.pendingActionId,
    proofId: p.proofId
  });
  expect([403, 404, 409]).toContain(response.status);
  expect(await testDb.countPendingPayoutReviews(
    "org_a", "payout_org_a"
  )).toBe(0);
});
```

**Two sessions of the same principal still differ in trust binding.** If a product deliberately designs cross-session proofs, it needs dedicated capability scopes, audiences, and threat modeling; that is not the default for high-risk actions.

## 37. Integration tests: replay, race, and revocation

```ts
test("a proof is consumed once even with two concurrent commits",
  async () => {
    const p = await fixture.createVerifiedPayoutIntent({
      as: "user_bob",
      tenantId: "org_a"
    });

    const [a, b] = await Promise.all([
      api.commitPayoutIntent({
        as: "user_bob",
        tenantId: "org_a",
        pendingActionId: p.pendingActionId,
        proofId: p.proofId,
        idempotencyKey: "attempt-a"
      }),
      api.commitPayoutIntent({
        as: "user_bob",
        tenantId: "org_a",
        pendingActionId: p.pendingActionId,
        proofId: p.proofId,
        idempotencyKey: "attempt-b"
      })
    ]);

    const successful = [a, b].filter(r => r.status === 200);
    expect(successful).toHaveLength(1);
    expect(await testDb.countPendingPayoutReviews(
      "org_a", "payout_org_a"
    )).toBe(1);
  }
);

test("revoke billing_admin after reauth blocks final commit", async () => {
  const p = await fixture.createVerifiedPayoutIntent({
    as: "user_bob", tenantId: "org_a"
  });
  const before = await testDb.payout("org_a", "payout_org_a");

  await fixture.revokeRoleAuthoritatively(
    "user_bob", "billing_admin", "org_a"
  );
  const response = await api.commitPayoutIntent({
    as: "user_bob", tenantId: "org_a",
    pendingActionId: p.pendingActionId,
    proofId: p.proofId
  });
  expect([403, 404]).toContain(response.status);
  expect(await testDb.payout("org_a", "payout_org_a"))
    .toEqual(before);
});
```

For these two tests to be meaningful, the fixture must:

- Ensure the proof exists and is unexpired before testing concurrency.
- Dispatch two **genuinely concurrent** requests rather than serializing them in the test harness.
- Inspect the database and outbox/side effects, not just count HTTP 200s.
- Verify the revocation **committed at the authority** and the consistency contract mandates blocking actions post-revocation.
- Use clean fixtures/transaction isolation per test; an earlier test must not bump payout versions and cause a later test to pass trivially due to a wrong-state `409`.

### Verify the exact Deny reason

Public APIs may return generic errors, while privileged audit/test channels can assert:

```ts
const decision = await fixture.auditDecisionFor(response.requestId);
expect(decision.action).toBe("billing:change-payout-account");
expect(decision.reason).toBe("ROLE_REVOKED");
expect(decision.enforcementOutcome).toBe("NOT_EXECUTED");
```

Never expose user roles, tenant owners, or credential enrollment details via public errors for test convenience.

## 38. Reauthentication test matrix

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Bob right role, right tenant, WebAuthn UV, and intent X | Positive: creates one pending-review request |
| 2 | Alice viewer reauthenticates successfully | Deny business action; no mutation |
| 3 | Lan `billing_admin@org_b` changes `org_a` payout | Cross-tenant Deny |
| 4 | Anonymous calls intent API | 401, no pending action |
| 5 | Bob's session revoked before intent creation | No intent created |
| 6 | Bob's session revoked after verify before commit | No commit |
| 7 | Bob uses session s1's proof on s2 | Reject |
| 8 | Bob uses proof on Alice's account | Reject |
| 9 | Proof for `org_a` used with `org_b` | Reject |
| 10 | Proof for payout action used for grant-admin | Reject |
| 11 | Proof for payout resource A used for payout resource B | Reject |
| 12 | Proof for bank account X used with Y | Reject |
| 13 | Proof for version 42 after resource reaches 43 | Conflict/new reauth flow |
| 14 | Proof expired | Reject, no mutation |
| 15 | Challenge expired before verify | No proof issued |
| 16 | Verified challenge assertion re-submitted | Replay blocked |
| 17 | Two concurrent commits with same proof | Only one business attempt succeeds |
| 18 | Proof already consumed, new key | Reject, no new mutation |
| 19 | Same idempotency key after commit, same intent | Return prior outcome, do not re-execute |
| 20 | Old idempotency key used for different intent | Reject conflict |
| 21 | Client sends `reauthenticated:true` | Grants no permission |
| 22 | Client sends `isAdmin:true` or `role:billing_admin` | Grants no privileges |
| 23 | Client alters `tenantId`/`actorId` in JSON | Server uses trusted source |
| 24 | Client uses email OTP when policy requires WebAuthn UV | No downgrade |
| 25 | WebAuthn assertion lacks UV | Reject |
| 26 | WebAuthn challenge differs from pending action | Reject |
| 27 | WebAuthn RP ID hash wrong | Reject |
| 28 | WebAuthn origin not in allowlist | Reject |
| 29 | Credential ID does not belong to principal | Reject |
| 30 | Invalid assertion signature | Reject |
| 31 | Authenticator revoked/disabled | Reject |
| 32 | WebAuthn response already used | Single-use anti-replay |
| 33 | Passkey sign counter 0 | Not auto-treated as cloned; per credential policy |
| 34 | Valid password but proof not bound to intent | Test catches replay/scope flaw |
| 35 | TOTP wrong/expired/used | Reject per verifier policy |
| 36 | OTP spam across sessions | Rate-limit + telemetry/abuse defense |
| 37 | Push fatigue/approval lacking transaction context | Not treated as strong intent confirmation |
| 38 | Missing CSRF token on cookie-based flow | Reject per CSRF contract |
| 39 | Frontend modal hidden yet commit API called directly | Server blocks missing proof |
| 40 | Client uses legacy HTTP API lacking reauth PEP | Regression test FAILS |
| 41 | GraphQL/RPC calls same action omitting proof | No bypass |
| 42 | Worker credential has broad privileges, no actor binding | Confused deputy blocked |
| 43 | Queued command executes after role revocation | Reauthorize under current-time policy |
| 44 | Queued command survives past proof expiry | Follows sealed-command/expiry contract, never trusted indefinitely |
| 45 | Bob's role revoked between verify and commit | No unauthorized commit |
| 46 | Tenant suspended between verify and commit | No commit |
| 47 | Explicit deny added after verify | No commit |
| 48 | Payout config changes owner/tenant/version | Guard fails |
| 49 | PDP/PIP unavailable | Indeterminate/fail closed |
| 50 | WebAuthn verifier outage | No fake proofs issued |
| 51 | Proof storage unavailable | No commit via client flag |
| 52 | Proof audit logs success yet transaction rolls back | Do not log business `COMMITTED` |
| 53 | DB rolls back after proof claim in same transaction | No side effects; clear retry semantics |
| 54 | Notification sent before payout transaction | Test FAILS if reporting wrong outcome |
| 55 | Account recovery uses weak method to disable MFA | Enforce recovery policy, no auto-bypass |
| 56 | User enrolls new authenticator | Appropriate authz/reauth/security notification |
| 57 | User removes last authenticator | Anti-lockout + sufficient assurance |
| 58 | Support operator sets reauth flag to bypass | Deny or controlled break-glass |
| 59 | UI shows X, server intent digest is Y | Reject mismatched transaction |
| 60 | Canonical Unicode/whitespace for beneficiary | Consistent digest per schema |
| 61 | Unknown field in change payload | Reject/allowlist, no mass assignment |
| 62 | Pending action cancelled while proof still valid | No commit |
| 63 | Rate limit creating excessive pending actions | No DoS/unbounded creation |
| 64 | User switches tenant after reauthentication | Proof does not transfer permissions |
| 65 | User switches session after step-up | Rebind/restart per policy, reject old proof |
| 66 | Client tries reading another principal's proof | Do not disclose proof/credential |
| 67 | High-risk payout contains private account in audit | Do not log full bank account/secrets |
| 68 | Dual approval incomplete yet API returns "applied" | Test FAILS, must return pending-review only |
| 69 | Second approver is the first actor | SoD/dual-control Deny |
| 70 | Negative request returns 403 yet DB/outbox changes | Test FAILS: side effect |
| 71 | Expired proof while cached Permit still active | Never substitute cache for proof |
| 72 | 2-minute-old evidence for 1-minute requirement | Reject per freshness policy |

### What to assert when a request is rejected?

Do not assert only `response.status !== 200`. Before and after a negative attempt, verify:

- Payout config, version, and beneficiary/bank info are unchanged.
- No unintended valid pending-review record is created.
- No false `PayoutChanged`/`PayoutChangeApproved` domain events are emitted.
- No transfer/payment/export job is enqueued.
- No email/webhook is sent with new payout info as if applied.
- Proof/challenge state accurately reflects failure, retry, or consumed semantics.
- Audit contains only appropriate request/reauth/denial events; business outcome does not record `COMMITTED`.
- No secrets, OTPs, raw authenticator data, or full bank account numbers leak in responses/logs.

## 39. Case study exercises and solutions

### Scenario A — MFA from morning login

Bob signed in with password + TOTP at 08:00. At 16:00, Bob wants to change the payout account. The server checks only `session.mfa=true` and allows it.

**Answer:** Insufficient if the action requires **fresh reauthentication**. You must verify fresh timestamp and assurance level, action/intent binding, and current authorization. `mfa=true` from the morning is not an indefinitely valid fresh proof.

### Scenario B — OTP from another tenant

Lan completes WebAuthn reauthentication for her session in `org_b`. Lan uses that same proof to transfer document administration rights in `org_a`.

**Answer:** Proofs must bind principal/session/tenant/action/resource and intent. Even with valid WebAuthn, Lan lacks tenant A authorization; the PEP must Deny.

### Scenario C — Changing account after reauthentication

Bob confirms bank account X; another tab sends the final commit changing it to Y with the same proof.

**Answer:** The pending action and proof must bind the digest of **canonical intent X**. The server rejects new fields in the final body or checks the hash/version before commit; changing to Y must initiate a new workflow. Identity-only reauth is insufficient.

### Scenario D — WebAuthn assertion with user presence but no UV

An authenticator returns an assertion with a valid signature and user presence, but lacks the `UV` flag. Payout policy requires a phishing-resistant method with user verification.

**Answer:** A valid signature is not enough. The server verifier must check the actual user verification flag and assurance policy; never accept a client-asserted `userVerification:"required"` as proof of UV.

### Scenario E — Proof used twice

Two concurrent requests use the same `reauthProofId`; both read `consumed=false` and execute the payout change.

**Answer:** Non-atomic check-then-act causes replay. Use an atomic claim/row lock/unique guard coupled with the business transaction or an appropriate distributed single-use mechanism; one proof may authorize at most one valid attempt per contract.

### Scenario F — Role revoked

Bob successfully reauthenticates at 10:00. At 10:01 the billing admin role is revoked. At 10:02 Bob submits the final request.

**Answer:** The proof may still be valid for identity, yet **business authorization has changed**. PEP/PDP checks roles on tenant/resource and guards before commit, Denying if permission is gone. Never substitute `proof.verifiedAt` for membership checks.

### Scenario G — Lost security key

An admin no longer has a security key. The app allows entering an email OTP to disable MFA and immediately change payout without further checks.

**Answer:** This is a downgrade/recovery bypass. You need a dedicated recovery workflow with assurance, alerts, rate limits, cooling periods, or independent approval matching your threat model. Never treat email OTP as equivalent to a security key for high-risk actions.

### Scenario H — Slow worker processing

Bob completes reauth and enqueues a change-payout command. A worker processes it 45 minutes later with an expired proof.

**Answer:** State the semantics explicitly: whether the proof served as **single-use to seal the intent and command** at enqueue or whether fresh reauth is required until execution. Under this lesson's policy, the worker must still check provenance, current authorization, and state; never treat an old proof as unbounded execution authority.

### Scenario I — Valid CSRF yet missing role

Alice is a viewer with a valid session, CSRF token, and reauthentication. Alice calls the `grant-admin` endpoint.

**Answer:** CSRF, authentication, and reauthentication do not create permissions. `member:grant-admin` requires dedicated RBAC/ABAC/tenant scope, possibly with approval/SoD. PEP Denies with zero role-grant side effects.

### Scenario J — Right status code yet wrong side effect

The server returns `403 REAUTH_REQUIRED`, yet had already enqueued `ChangePayoutCommand` beforehand.

**Answer:** This is an enforcement failure. Block before side effects; commit/outbox must occur only after valid proof and authorization. Integration tests must assert queue/outbox/DB remain unchanged.

### Scenario K — Sufficient assurance yet wrong session

Bob reauthenticates in tab/session S1, then another browser with session S2 submits S1's proof. Both sessions belong to Bob.

**Answer:** Proofs in this lesson's model are bound to session S1, so S2 is rejected. Never compare `principalId` alone. If designing cross-session proofs deliberately, define dedicated capability scopes, audiences, and threat models.

### Scenario L — Protected by dual control

Bob proposes the payout change and successfully reauthenticates. Bob is also the final approver because he holds a tenant-wide admin role.

**Answer:** If policy requires maker–checker, Bob **must not self-approve** his own request. Strong reauthentication does not replace separation of duties; the second approver needs independent authority and may require separate reauth.

## 40. Reauthentication implementation checklist

- [ ] Clearly identified which **high-risk actions** require reauthentication and by which risk tier?
- [ ] Authentication, reauthentication, step-up, and authorization checked independently?
- [ ] PEP/PDP/PIP evaluate subject/action/resource/tenant/context and explicit denies?
- [ ] Freshness window and assurance requirements defined server-side, never trusting client timestamps/flags?
- [ ] Authenticators meet policy (phishing resistance, user verification, factor classes as needed)?
- [ ] WebAuthn verifier checks signature/challenge/RP ID/origin/registered credential/UV/challenge single-use?
- [ ] No silent downgrade from strong methods to email/SMS OTP for sensitive actions?
- [ ] Pending intents normalized/validated by schema with canonical digest and version?
- [ ] User sees exact transaction details to confirm; no ambiguous confirmations?
- [ ] Challenges bound to principal/session/pending intent with appropriate entropy/expiry/attempt limits?
- [ ] Proofs bound to principal/session/tenant/action/resource/intentDigest/assurance/expiry?
- [ ] Proofs are trusted opaque/signed references, not merely `reauthenticated=true`?
- [ ] Each proof consumed once via atomic claim/anti-replay?
- [ ] Changing any sensitive intent field invalidates the old proof?
- [ ] Final request re-authenticates session and re-checks **current authorization** before acting?
- [ ] Business guard verifies tenant/resource/version/SoD/role/approval rather than trusting prechecks alone?
- [ ] Revocation/authority state in other services or DBs synchronized per real consistency contract?
- [ ] CSRF, XSS, clickjacking, session fixation, and origin confusion defended separately?
- [ ] Rate limiting, anti-MFA-fatigue, and anti-brute-force applied at challenge/verification/commit?
- [ ] Recovery, adding/removing authenticators, and break-glass have separate policies, audits, and scoped bounds?
- [ ] Idempotency prevents re-executing business actions using an already-consumed proof?
- [ ] Async workers keep session cookies/OTPs out of queues, enforcing provenance and execution-time checks?
- [ ] Audit separates `REAUTH_VERIFIED`, `AUTHORIZATION_DECISION`, and business outcomes?
- [ ] Never log passwords, OTPs, raw assertions, proof secrets, or unnecessary banking details?
- [ ] Tests cover positive paths, wrong tenant/session/actor/intent, expiry, replay, revocation, and races?
- [ ] On Deny/Indeterminate, tests verify **no unauthorized mutations, grants, queues, outbox events, emails, exports, or payments**?

## 41. Conclusion

**Reauthentication** is an essential defense layer for high-risk actions, yet **it does not grant permission by itself**. A secure design requires fresh authentication evidence at an appropriate assurance level, **bound to principal, session, tenant, action, resource, and exact transaction intent**, short-lived and replay-resistant.

At the final step, the server must **re-check RBAC/ABAC/ACL, tenant isolation, SoD, resource state, and current business conditions**, then consume the proof once and perform the mutation with consistent guards/transactions/audits. Strong authentication methods such as WebAuthn/passkeys reduce certain phishing risks, but do not replace intent binding, CSRF/XSS defenses, recovery policies, revocation semantics, or independent approvals.

When enforced consistently across web, APIs, microservices, and workers, combining **fresh authentication + current authorization + transaction-specific confirmation + atomic execution** reduces session hijacking, unintended transaction modification, privilege escalation, and unauthorized sensitive changes—aligned with the module's principles of **least privilege**, **deny by default**, and **fail closed**.
