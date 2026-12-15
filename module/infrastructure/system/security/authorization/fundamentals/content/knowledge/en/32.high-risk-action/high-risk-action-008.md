# Approval token — Secure Approval Evidence for High-Risk Actions

> **Chapter:** High-risk action  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Designing, issuing, verifying, and consuming **approval tokens** for sensitive actions; always binding approval evidence to **subject – action – resource – context**, preventing replay, repurposing, tenant switching, self-approval, and execution with expired tokens.

A SaaS application allows an administrator to request granting the `billing_admin` role to user `u30` in tenant `t1`. This change may allow viewing payment details, issuing refunds, or managing limits. Because the risk is high, the organization requires a **second person's approval** before applying it.

A weak design:

~~~http
POST /api/tenants/t1/users/u30/roles
Authorization: Bearer <user-access-token>
Content-Type: application/json

{
  "role": "billing_admin",
  "approved": true,
  "approvedBy": "u18"
}
~~~

If the backend trusts `approved=true` or `approvedBy=u18` asserted by the client, the requester can **forge fake evidence** and grant roles against policy.

A sound design separates clearly: **create change request → verify reviewer → approve exact content → issue short-lived evidence → executor presents evidence → server re-checks permissions and conditions → commit change atomically alongside token consumption**.

**An approval token is not an access token, not a session cookie, and not a permission by itself.** It is one component of the decision permitting a high-risk action, proving that a specific approval was granted under a verified workflow.

### Learning objectives

After this lesson, learners can:

1. Distinguish approval tokens, approval records, access tokens, MFA/OTPs, and signed URLs.
2. Model requesters, reviewers, executors, affected targets, and SoD conditions.
3. Identify when approvals are required for deletes, refunds, role grants, data exports, key rotations, or break-glass access.
4. Bind tokens to tenant, resource, action, parameters, policy/version, actor, and expiration.
5. Choose appropriately between opaque tokens and signed tokens; avoid raw secrets in URLs, logs, or queues.
6. Verify authentication, RBAC/ABAC, object/tenant/field permissions, and approvals on the server.
7. Consume tokens **once, atomically** alongside data mutations, defending against TOCTOU and concurrent redemption.
8. Handle expiry, revocation, retries, idempotency, async execution, and off-database effects.
9. Audit **approval decisions**, **authorization decisions**, and **enforcement outcomes** separately.
10. Write policies, SQL transactions, API examples, and specialized security tests.

## 1. What is an approval token and what is it not?

In this lesson, an **approval token** is a value or artifact **issued by the server/authorization service after confirming a valid approval**, used to prove a specific request passed the approval step. It can take the form of:

- **Opaque random token:** A high-entropy random string; the server looks up a stored record to determine the approval, scope, expiry, and consumption state.
- **Signed approval assertion:** A signed artifact containing scoped claims whose signature, status/revocation, and one-time use are verified by the target service.
- **Internal approval reference:** An identifier pointing to a server-protected approval record; if it is merely a guessable ID, it **must not** be treated as a bearer credential.

Distinguish:

| Mechanism | Question answered | Grants high-risk action automatically? |
|---|---|---|
| Authentication/session | Who is signed in? | No |
| Access token | What scopes/capabilities does the subject hold? | Insufficient if action requires approval |
| MFA/OTP | Did the subject satisfy an extra authentication factor? | Does not prove another person approved the content |
| Approval record | Which approval decision exists in the workflow? | Only when status, scope, validity, and policy hold |
| Approval token | Evidence to match an issued approval | **No**, still requires runtime authorization and state checks |
| CSRF token | Does the request satisfy session/origin protection? | No |
| Idempotency key | Is this a retry of the same request? | No |
| Resource version/ETag | Did the record change since review/approval? | No |

**Bearer approval tokens** (anyone holding them can present them) carry theft risk. Prefer binding them to an authenticated executor/session/audience; the token is only one predicate in the check.

## 2. Why do high-risk actions require approvals beyond RBAC?

A user with role `tenant_admin` may be allowed to **request** a privilege grant yet forbidden to **immediately self-grant** high-risk roles. Policy requires multiple conditions:

~~~text
ALLOW_EXECUTE =
  authenticatedExecutor
  AND permissionToExecuteAction
  AND eligibleTenantAndResource
  AND validIndependentApproval
  AND approvalBindsExactMutation
  AND currentObjectAndWorkflowStateAllowed
  AND noExplicitDeny
  AND noApprovalReuse
~~~

Approvals establish an independent boundary before operations such as:

| Risk group | Examples | Checks needed alongside approval |
|---|---|---|
| Privilege grants | Grant `billing_admin`, owner transfer | Anti-self-grant, role eligibility, tenant scope |
| Sensitive data | Bulk export salaries, investigation records | Row/field scope, purpose, retention, download rights |
| Money/value | Refunds, payouts, limit increases | Amount/currency, payment state, limits, SoD |
| Dangerous operations | Delete tenant, disable logging | Blast radius, impact preview, recovery/rollback plan |
| Keys & credentials | Rotate signing key, disable MFA policy | Security authority, key scope, dual control |
| Emergency access | Break-glass, sensitive impersonation | Strong authentication, TTL, monitoring, post-review |

**Not every action requires approval.** Approvals add latency and cost; classify by impact, likelihood, compliance, and reversibility. However, for actions classified as requiring approval, missing a valid token must **fail closed**.

## 3. Running case: granting a user role in a tenant

Multi-tenant system:

~~~text
Tenant t1:
  u17: requester, permitted to propose role changes
  u18: security approver, permitted to approve t1 role grants
  u20: executor, permitted to apply t1 role grants
  u30: target user, member of t1; currently holds viewer role

Tenant t2:
  u40: admin of t2
  u30: holds no membership in t2

Request:
  requestId = ar42
  action = tenant.role.grant
  tenantId = t1
  targetUserId = u30
  targetRole = billing_admin
  expectedMembershipVersion = 7
  requestedBy = u17
  policyVersion = role-grant-v4
  expiresAt = server-defined
~~~

`u18` may approve only if independent of u17, authorized to approve this role in t1, active, satisfying step-up/SoD, and viewing **the exact role, target, tenant, and effective scope** to be applied.

`u20` may execute only if holding `tenant.role.grant.execute`, the approval token is unexpired, all bound fields match, u30 remains eligible, and membership version is still 7 or an approved re-approval policy applies.

### Requirement matrix

| Scenario | Outcome |
|---|---|
| u17 creates request `ar42` within t1 scope | Allowed to create `REQUESTED` |
| u17 self-approves ar42 | DENY per Separation of Duties |
| u18 approves exact content of ar42 | Allowed to reach `APPROVED` |
| u18 approves a t2 request while holding only t1 rights | DENY |
| u20 executes exact ar42 with valid token | Allowed to `PERMIT` if all guards pass |
| u20 changes target from u30 to u40 post-approval | DENY |
| u20 changes role from `billing_admin` to `owner` | DENY |
| u20 uses token ar42 to grant a role in t2 | DENY |
| Token ar42 already consumed, reused | DENY / idempotent replay per contract; never applied twice |
| Role grant policy revoked before execute | Recheck per current policy, never fail-open |
| u30 membership changes version 7 → 8 before execute | CONFLICT/re-approval if change renders approval stale |

**A token from t1 creates zero authority in t2**, even with the same user ID or the same token-signing issuer.

## 4. Who may request, approve, receive tokens, and execute?

Distinguish at least five roles:

| Role | Responsibility | Dedicated permissions required |
|---|---|---|
| Requester | Proposes change | `tenant.role.grant.request` |
| Approver | Reviews and confirms content | `tenant.role.grant.approve` |
| Executor | Calls API to apply change | `tenant.role.grant.execute` |
| Target | Affected user/resource | Eligibility, tenant membership, consent if policy requires |
| Issuer/Verifier service | Issues and verifies tokens | Strictly per approved workflow; limited trust keys/grants |

Sometimes the requester also acts as executor if policy permits, yet **must never implicitly act as approver**. Systems may require two approvers, an approver from an independent organizational unit, or approval occurring outside the modified system.

### SoD (Separation of Duties)

~~~text
requesterId != approverId
approverId != targetUserId   (when policy forbids self-grant)
approver not conflicted with requested action
approver possesses grant at approval time
approval may require two distinct human reviewers
~~~

Checks must not rely solely on client-entered `userId`. Derive identity from verified login sessions and trusted policy/identity sources; under support impersonation, record both **real actor and effective subject** to prevent users from impersonating reviewers.

## 5. Approval request vs. approval token

A workflow requires an independent **approval request record** before issuing any token:

~~~json
{
  "requestId": "ar42",
  "tenantId": "t1",
  "action": "tenant.role.grant",
  "target": {"type": "user", "id": "u30"},
  "parameters": {
    "role": "billing_admin",
    "membershipVersion": 7
  },
  "requestedBy": "u17",
  "status": "PENDING",
  "createdAt": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T10:00:00Z",
  "policyVersion": "role-grant-v4"
}
~~~

The **approval record** is server-managed workflow data. The **token** is scoped evidence to retrieve/apply an approval within its frozen bounds. Request ID `ar42` and the token are two different things; IDs may appear in the UI but must never serve as sufficient secret credentials.

### Two types of "tokens" often confused

**Type A — Approval invitation/challenge:** A link or challenge sent to reviewers to open the right request. It is merely an **entry path into the review step**; the reviewer must still authenticate, pass role/step-up checks, review, and decide. An email link alone **must never** turn into unauthenticated approval for high-sensitivity operations.

**Type B — Approval evidence/redemption token:** An artifact issued **after the request is APPROVED**, used during execute to verify the approved request cleared the workflow. This lesson focuses on Type B while emphasizing that Type A must never serve as a bypass.

### Approval is not a Boolean in the body

~~~json
{"approved": true, "approvedBy": "u18"}
~~~

Such fields arriving from a client confer zero authority. The server must look up the decision record, signatures/provenance, status, version, and identity of the person who actually approved.

## 6. State machine of an approval

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: requester creates
    PENDING --> REJECTED: authorized approver rejects
    PENDING --> CANCELLED: requester cancels
    PENDING --> EXPIRED: review deadline
    PENDING --> APPROVED: independent review passes
    APPROVED --> TOKEN_ISSUED: issuer creates proof
    APPROVED --> REVOKED: policy/admin revokes
    TOKEN_ISSUED --> EXECUTED: atomic validation and apply
    TOKEN_ISSUED --> REVOKED: revocation
    TOKEN_ISSUED --> EXPIRED: token deadline
    TOKEN_ISSUED --> CONFLICT: resource/policy changed
    CONFLICT --> PENDING: new reviewed request required
    REJECTED --> [*]
    CANCELLED --> [*]
    EXECUTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

This diagram illustrates lifecycle states without forcing every product to use identical state names. Key invariants:

- Never issue tokens from `PENDING`, `REJECTED`, or `CANCELLED`.
- `APPROVED` forbids altering request content; if action/params change, create a new request or return to review.
- Tokens in `EXECUTED` cannot execute a second time.
- `REVOKED` and `EXPIRED` cannot be revived by clients tampering with timestamps.
- `CONFLICT` must produce no off-policy side effects and requires revalidation/re-approval on meaningful data changes.
- Only a **successful commit** transitions the request/token to a state indicating the action applied.
- If a transaction rolls back, never record a false `EXECUTED`.

## 7. Invariant model for approval tokens

A sound approval token binds precisely:

~~~text
issuer/trust domain
token ID (jti) or opaque digest
audience/target service
approval request ID
tenant ID
business action
resource type + resource ID
canonical parameters / request fingerprint
requester and approver provenance
allowed executor or executor policy
issuedAt / notBefore / expiresAt
policy version / resource version or revision
single-use/revocation state
optional approval quorum/step-up assurance
~~~

The tighter the binding, the harder it is to repurpose the token.

### Fields that must match literally/semantically

A token approved for:

~~~text
tenant=t1
action=tenant.role.grant
targetUserId=u30
role=billing_admin
expectedMembershipVersion=7
~~~

**must not** permit:

~~~text
tenant=t2
action=tenant.role.grant
targetUserId=u30
role=billing_admin
~~~

or:

~~~text
tenant=t1
action=tenant.role.grant
targetUserId=u30
role=owner
~~~

Comparisons must operate on **canonical domain values**, not raw JSON text where clients can vary key ordering, Unicode forms, numeric formatting, or optional field defaults to break bindings.

## 8. Binding tokens to canonical action payloads

Tokens must bind to the **exact mutation reviewed and approved**, not a generic label like `approved=true`.

~~~json
{
  "tenantId": "t1",
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "role": "billing_admin",
  "expectedMembershipVersion": 7
}
~~~

Steps to produce the fingerprint:

1. Validate schema strictly; strip/deny unknown fields.
2. Canonicalize tenant/resource IDs and roles against domain registries.
3. Apply server defaults; never let clients override defaults arbitrarily.
4. Define deterministic canonical JSON/binary encoding, numeric types, and Unicode/time precision.
5. Hash the canonical structure with SHA-256 or an approved algorithm.
6. Attach the fingerprint to both the approval record and the token.
7. At execute, recompute the fingerprint from the **validated command** and compare against the artifact.
8. If action, tenant, target, role, or version changed, the old token is **invalid**.

~~~ts
type RoleGrantCommand = {
  tenantId: string;
  targetUserId: string;
  role: "billing_admin";
  expectedMembershipVersion: number;
};

function canonicalRoleGrant(c: RoleGrantCommand): string {
  // Input IDs/roles are already parsed into canonical domain values.
  return JSON.stringify({
    action: "tenant.role.grant",
    tenantId: c.tenantId,
    targetUserId: c.targetUserId,
    role: c.role,
    expectedMembershipVersion: c.expectedMembershipVersion
  });
}

const fingerprint = hashSha256(canonicalRoleGrant(command));
~~~

`hashSha256` is a server-side cryptographic library interface, not a hand-rolled hash function. **The fingerprint proves only that the content matches the approved request, not that the actor holds permissions or the target remains eligible.**

For refunds, `currency`, `amountMinor`, `paymentId`, `recipientAccount`, `refundMethod`, and `tenant` can all affect outcomes. A token binding only invoice ID without binding amount is insufficient.

## 9. Opaque random tokens vs. signed approval assertions

| Criterion | Opaque token + server state | Signed token (JWT/CWT or equivalent) |
|---|---|---|
| Token value | Random secret string | Signed claims |
| Scope resolution | Server lookup | Verify claims and policy |
| One-time use | Atomic DB consumption | **Still needs registry/state** to stop replay |
| Early revocation | Directly in DB | Needs state/introspection/denylist |
| Confidentiality | Opaque reveals no claims | Signed-only **does not encrypt payload** |
| Primary risks | Token theft, DB state consistency | Key/alg confusion, scope/replay/claim leakage |
| Best fit | High-risk transactions with DB state | Distributed architectures with clear trust/consume contracts |

An opaque token should have high entropy, such as **256 bits from a CSPRNG**, generated once, without storing raw values on the backend when only a digest check is needed. With signed assertions, a valid signature **does not** prove the token is unconsumed, unrevoked, or that the actor still holds permissions.

**There is no justification for treating a signed JWT as single-use merely because it has a `jti`.** `jti` identifies the token, while one-time usage must be enforced by shared state and appropriate transactions.

## 10. Example claims in a signed approval token

Below is an **unsigned illustrative payload**, not a real credential:

~~~json
{
  "iss": "https://approval.example.invalid",
  "aud": "tenant-iam-api",
  "sub": "approval:ar42",
  "jti": "approval-proof-42",
  "token_use": "approval_proof",
  "tenant_id": "t1",
  "action": "tenant.role.grant",
  "resource_type": "tenant_member",
  "resource_id": "u30",
  "request_fingerprint": "sha256:example-only",
  "request_id": "ar42",
  "policy_version": "role-grant-v4",
  "bound_executor": "u20",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300
}
~~~

Custom fields such as `token_use` and `bound_executor` must be validated by the target service per the **issuer contract**; not every JWT library handles them automatically.

Minimum checks:

- Verify signature/algorithm/key and trusted issuer; never merely decode.
- Exact target `aud`, token purpose/type, allowed claims/schema.
- `exp`, `nbf`, `iat`, maximum TTL, and server clock.
- Tenant, action, resource, fingerprint, executor bindings.
- Quorum/SoD/reviewer evidence in the authoritative approval record.
- `jti`/record still active, unrevoked, unconsumed.
- Role/resource/user/policy remain valid at execution.
- Reject access tokens or invitation links presented as approval tokens.
- Never follow untrusted key URLs, arbitrary `kid` values, or disallowed signing algorithms.

A signed token is only an **evidence packaging format**, never replacing the PDP, PEP, and DB guards.

## 11. Generating secure opaque approval tokens

Node.js pseudocode:

~~~ts
import { randomBytes, createHmac } from "node:crypto";

function newApprovalToken(): string {
  return randomBytes(32).toString("base64url");
}

function digestApprovalToken(token: string, key: Buffer): string {
  return createHmac("sha256", key)
    .update(token, "utf8")
    .digest("hex");
}
~~~

When issuing:

1. Lock/resolve the server-managed approval record.
2. Ensure the request remains `APPROVED`, unexpired, unrevoked, unconsumed.
3. Verify reviewer identities, SoD, quorum, and exact request fingerprint.
4. Set target audience, permitted executor, policy/resource revision, and short expiry.
5. Store the digest (and key version if rotating) in the token registry alongside scope/record ID.
6. Commit issuance state before delivering the raw token over TLS to the executor.
7. Return the raw token **once**; never show it in API history/status or logs.
8. Do not issue multiple concurrent independent tokens for the same approval unless the workflow explicitly permits it.

Secret HMAC keys must live in a secret manager with access controls and rotation. High-entropy random tokens do not need password-style slow hashing like user-chosen passwords, though threat models and DB exposure must still be assessed.

### Never place long-lived tokens in URLs

~~~text
GET /execute?approval_token=secret
~~~

easily leaks via access logs, browser history, analytics, Referer headers, and screenshots. Send proofs via **HTTPS POST body/headers** from authenticated sessions; enforce CSRF protection with cookies and redact tokens in observability. Never store raw tokens long-term in browser storage or return them after consumption.

## 12. Review deadline differs from redemption deadline

Separate multiple deadlines:

~~~text
T0: Request submitted.
T1: Approver authorized and APPROVED.
T1 + 5min: Redemption token expires.
T2: Executor session expires/revoked.
T3: Resource version/state changes.
~~~

A request may exceed its review deadline before being approved. An approval granted at T1 does not remain valid forever. Even if a token has not expired, retroactive reviewer revocation, policy changes, or mismatched resource versions can still yield DENY/CONFLICT.

- Use the **server clock**; never trust client-provided expirations.
- Validate `iat/nbf/exp` with a small, fixed clock-skew tolerance.
- Balance TTL with risk and UX; no single TTL fits every action type.
- Provide immediate revocation when tokens leak or approvals are cancelled.
- Never automatically extend TTL on client retries or transient service errors.
- If a token expires before execute, create a new request/re-approval or reissue per policy; **never adjust timestamps client-side**.

## 13. Identity, MFA, and Separation of Duties

A reviewer is allowed to approve when:

~~~text
reviewer is an authenticated active human
AND role/tenant scope allows approve
AND reviewer != requester
AND reviewer != target when self-grant disallowed
AND reviewer has reviewed exact canonical action
AND required step-up/MFA satisfied
AND no conflict of interest / explicit deny
~~~

MFA confirms only the actor's assurance; **it does not prove the exact content was approved accurately**. The UI must display target, role, tenant, impact, duration, and resulting privileges; the decision must bind the **fingerprint of that exact information**.

When support impersonation exists, record both the **real actor** and the **effective user**. Never allow support admins to spoof reviewer identity via headers or self-filling `approvedBy`.

## 14. Email invitation links differ from execution proofs

An email may carry a link opening a review page, yet links can be:

- Forwarded, leaked, or opened by email security scanners.
- Delivered after the reviewer changed roles, logged out, or lost tenant membership.
- Prefetched/scanned by mail protection gateways.
- Re-opened after the approval deadline.

For high-risk actions:

1. Links serve only as **invitations/challenges** to locate the right approval request.
2. `GET` opens the review page, **never transitioning to APPROVED**.
3. Reviewer authenticates, passing role/tenant/SoD/assurance checks.
4. Server displays canonical action/parameters for review.
5. `POST /approve` enforces CSRF protection (if cookie-based).
6. Server records the approval decision with actor/fingerprint and valid state.
7. Issuer mints the execution proof only after approval genuinely succeeds.
8. A forwarded email link **never** transfers reviewer permissions.

A "Click Yes" email granting approval without reauthentication is a high-risk choice and must not be the default for sensitive role grants/deletions/exports.

## 15. Multiple reviewers and quorum

Some operations require two independent approvals:

~~~text
request ar42:
  security_approver >= 1
  tenant_owner >= 1
  reviewer identities distinct
  requester excluded
  all decisions bind same fingerprint/version
~~~

Never simply count `approval_count=2`: one person might hold both roles, one approval might be expired, two records might share the same actor, or one decision might belong to a stale payload.

Quorum must verify:

- Distinct human actors across policy-specified role categories.
- Approval status, actor membership, timestamps/expiry, and provenance.
- Exact tenant, action, resource, and fingerprint/policy version.
- Rules on whether reviewers must still hold permissions at token issuance/execution.
- Issuing tokens only after the full quorum is met, never prematurely after one vote.

## 16. PEP/PDP/PIP/PAP in the Approval token workflow

~~~mermaid
flowchart TD
    A[Requester creates approval request] --> B[PEP authenticate + authorize request]
    B --> C[PIP resource tenant role and workflow]
    C --> D[PDP request policy]
    E[PAP: roles SoD quorum token policy] --> D
    D --> F{Request allowed?}
    F -- No --> G[DENY and audit]
    F -- Yes --> H[Persist immutable pending request]
    H --> I[Reviewer authenticates, reads exact change]
    I --> J[PDP approve policy, SoD, MFA]
    J --> K{Approval quorum met?}
    K -- No --> L[Wait or reject]
    K -- Yes --> M[Issuer mints scoped short-lived token]
    M --> N[Executor presents token + same command]
    N --> O[PEP verifies actor token scope and current policy]
    O --> P{PERMIT?}
    P -- No --> Q[Reject without side effect]
    P -- Yes --> R[DB transaction locks token, request, resource]
    R --> S[Recheck and apply exact mutation]
    S --> T[Consume token + audit/outbox atomic]
~~~

- **PEP:** Enforces at request-creation, approve, issue-token, and execute APIs; the target backend must verify before writing data.
- **PDP:** Evaluates `request`, `approve`, and `execute` **separately**, never using one permission for all three.
- **PIP:** Session actor, reviewer grants, target membership, resource status/version, approval decision records, revocation/expiry, and purpose.
- **PAP:** Role permissions, approval quorum, SoD, TTLs, trusted issuers/audiences, exception rules, and policy revisions.
- **Repository/DB:** Locking, guarded mutations, consume-once, and audit/outbox ensuring transactional integrity.

A gateway or frontend guarding an Approve button is insufficient. If direct APIs or workers invoke the backend, the PEP where the **role actually changes** must still enforce policy.

## 17. Schema design for requests, decisions, and tokens

Minimal PostgreSQL example using `text` IDs solely for lesson readability. Production should use domain-appropriate ID types, constraints, and indexes tuned for workload.

~~~sql
CREATE TABLE approval_requests (
  id text PRIMARY KEY,
  tenant_id text NOT NULL,
  action text NOT NULL,
  target_user_id text NOT NULL,
  target_role text NOT NULL,
  request_fingerprint text NOT NULL,
  expected_membership_version bigint NOT NULL,
  requested_by text NOT NULL,
  policy_version text NOT NULL,
  status text NOT NULL CHECK (status IN (
    'PENDING','APPROVED','REJECTED','CANCELLED',
    'REVOKED','EXPIRED','EXECUTED','CONFLICT'
  )),
  created_at timestamptz NOT NULL DEFAULT now(),
  approved_at timestamptz,
  expires_at timestamptz NOT NULL,
  executed_at timestamptz
);

CREATE TABLE approval_decisions (
  id text PRIMARY KEY,
  request_id text NOT NULL REFERENCES approval_requests(id),
  approver_id text NOT NULL,
  decision text NOT NULL CHECK (decision IN ('APPROVE','REJECT')),
  request_fingerprint text NOT NULL,
  policy_version text NOT NULL,
  assurance_level text NOT NULL,
  decided_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (request_id, approver_id)
);

CREATE TABLE approval_tokens (
  id text PRIMARY KEY,
  request_id text NOT NULL REFERENCES approval_requests(id),
  token_digest text NOT NULL UNIQUE,
  token_key_version integer NOT NULL,
  audience text NOT NULL,
  bound_executor_id text,
  request_fingerprint text NOT NULL,
  status text NOT NULL CHECK (status IN (
    'ISSUED','CONSUMED','REVOKED','EXPIRED'
  )),
  not_before timestamptz NOT NULL,
  expires_at timestamptz NOT NULL,
  consumed_at timestamptz,
  issued_at timestamptz NOT NULL DEFAULT now(),
  CHECK (expires_at > not_before)
);

CREATE TABLE tenant_memberships (
  tenant_id text NOT NULL,
  user_id text NOT NULL,
  status text NOT NULL CHECK (
    status IN ('ACTIVE','SUSPENDED','REMOVED')
  ),
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE tenant_role_grants (
  tenant_id text NOT NULL,
  user_id text NOT NULL,
  role text NOT NULL,
  granted_by text NOT NULL,
  request_id text NOT NULL REFERENCES approval_requests(id),
  granted_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, user_id, role)
);
~~~

Production additions needed:

- Tenant-scoped constraints/foreign keys and appropriate row/role policies.
- Trusted decision/quorum metadata and policy revisions.
- Unique issuance rules (e.g., at most **one active token** per request per policy), preventing issuing multiple tokens from one approval.
- Status/expiry indexes for cleanup, retention mechanisms, and digest non-reuse.
- DB privileges: runtime apps only invoke required transitions/procedures, never mutating `approval_decisions` arbitrarily.
- Auditable workflow transitions; disallow users directly updating `status='APPROVED'`.
- Signed token `jti` registry or opaque token digests with equivalent semantics.
- For multi-resource scoped operations, design appropriately rather than using one token across multiple mutations when policy requires one-time per mutation.

### Do not treat `approval_request.id` as a secret

`ar42` is an identifier for display/lookup; every `GET /approval-requests/ar42` must still check actor/tenant/view permissions. `approval_tokens.token_digest` is the secret verifier lookup and must be protected across DB, queries, and logs.

## 18. Dedicated APIs and permissions for each step

Suggested HTTP contract:

~~~http
POST /api/tenants/t1/approval-requests
Authorization: Bearer <user-token>
Content-Type: application/json

{
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "role": "billing_admin",
  "expectedMembershipVersion": 7
}
~~~

After a valid request:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"requestId":"ar42","status":"PENDING"}
~~~

Approver calls:

~~~http
POST /api/tenants/t1/approval-requests/ar42/approve
Authorization: Bearer <approver-token>
Content-Type: application/json

{"decision":"APPROVE","expectedFingerprint":"sha256:..."}
~~~

The server **never trusts `approvedBy` from the body**; authenticated approver identity comes from the verified session/token. `expectedFingerprint` only helps detect stale UIs; the server still compares against the stored request fingerprint and the real user's decision.

Executor calls:

~~~http
POST /api/tenants/t1/role-grants
Authorization: Bearer <executor-token>
Content-Type: application/json
Idempotency-Key: exec-role-grant-ar42

{
  "targetUserId": "u30",
  "role": "billing_admin",
  "expectedMembershipVersion": 7,
  "approvalToken": "<opaque-proof>"
}
~~~

The server derives the action from route `tenant.role.grant`, tenant scope from the authenticated executor/DB, and the validated command. The **executor's** credential/token differs from the approval token; **both must be verified**.

### Distinct permissions

~~~text
tenant.role.grant.request
tenant.role.grant.approve
tenant.role.grant.execute
tenant.role.grant.viewApprovalStatus
tenant.role.grant.cancelApproval
tenant.role.grant.revokeApproval
~~~

Permission to approve a request does not grant permission to execute, and permission to execute does not allow **issuing approval tokens**. This prevents overly broad admin APIs from letting users bypass workflows.

## 19. TypeScript: trust types and approval records

Pedagogical modeling types, not a substitute for runtime validation:

~~~ts
type RoleGrantAction = "tenant.role.grant";
type RoleName = "billing_admin";

type Actor = {
  id: string;
  active: boolean;
  tenantId: string;
  sessionId: string;
  roles: readonly string[];
};

type VerifiedExecutionContext = {
  actor: Actor;                       // From authentication.
  canExecuteRoleGrant: boolean;       // From PDP/PIP.
  strongSession: boolean;             // Verified step-up.
  tenantMember: boolean;              // Current tenant membership.
  targetEligible: boolean;            // Trusted target record.
  currentPolicyVersion: string;       // PAP revision.
  nowMs: number;                      // Server clock.
};

type ApprovalRequest = {
  id: string;
  tenantId: string;
  action: RoleGrantAction;
  targetUserId: string;
  targetRole: RoleName;
  requestedBy: string;
  expectedMembershipVersion: number;
  fingerprint: string;
  policyVersion: string;
  status: "APPROVED" | "EXECUTED" | "REVOKED" |
          "CONFLICT" | "PENDING" | "EXPIRED";
  expiresAtMs: number;
};

type TokenRecord = {
  id: string;
  requestId: string;
  fingerprint: string;
  audience: "tenant-iam-api";
  boundExecutorId: string | null;
  status: "ISSUED" | "CONSUMED" | "REVOKED" | "EXPIRED";
  notBeforeMs: number;
  expiresAtMs: number;
};

type RoleGrantCommand = {
  tenantId: string;
  targetUserId: string;
  role: RoleName;
  expectedMembershipVersion: number;
};

type AuthorizationDecision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

function permitted(reason: string): AuthorizationDecision {
  return { effect: "PERMIT", reason };
}
function denied(reason: string): AuthorizationDecision {
  return { effect: "DENY", reason };
}
~~~

**Trusted inputs:** `TokenRecord`/`ApprovalRequest` are loaded from the authoritative DB under an appropriate role, never from client-submitted JSON. `canExecuteRoleGrant`, `tenantMember`, `targetEligible`, and `strongSession` must be computed for the exact **actor, tenant, target, action, and timestamp**. These Booleans only model the PDP and must never come from the request body.

## 20. TypeScript: decision logic for redeeming approval tokens

~~~ts
const POLICY_VERSION = "role-grant-v4";

function decideRoleGrantExecution(
  command: RoleGrantCommand,
  request: ApprovalRequest | null,
  token: TokenRecord | null,
  ctx: VerifiedExecutionContext,
  commandFingerprint: string
): AuthorizationDecision {
  if (!ctx.actor.active ||
      !ctx.tenantMember ||
      !ctx.canExecuteRoleGrant ||
      !ctx.strongSession) {
    return denied("EXECUTOR_NOT_AUTHORIZED");
  }

  if (!request || !token ||
      request.status !== "APPROVED" ||
      token.status !== "ISSUED" ||
      token.requestId !== request.id) {
    return denied("APPROVAL_NOT_ACTIVE");
  }

  if (request.action !== "tenant.role.grant" ||
      request.tenantId !== command.tenantId ||
      request.targetUserId !== command.targetUserId ||
      request.targetRole !== command.role ||
      request.expectedMembershipVersion !==
        command.expectedMembershipVersion) {
    return denied("COMMAND_MISMATCH");
  }

  if (ctx.actor.tenantId !== command.tenantId ||
      !ctx.targetEligible ||
      !Number.isFinite(ctx.nowMs) ||
      ctx.nowMs < token.notBeforeMs ||
      ctx.nowMs >= token.expiresAtMs ||
      ctx.nowMs >= request.expiresAtMs) {
    return denied("SCOPE_OR_TIME_DENIED");
  }

  if (request.fingerprint !== commandFingerprint ||
      token.fingerprint !== commandFingerprint ||
      token.audience !== "tenant-iam-api" ||
      (token.boundExecutorId !== null &&
       token.boundExecutorId !== ctx.actor.id)) {
    return denied("PROOF_BINDING_MISMATCH");
  }

  if (request.policyVersion !== POLICY_VERSION ||
      ctx.currentPolicyVersion !== POLICY_VERSION) {
    return denied("POLICY_REVALIDATION_REQUIRED");
  }

  return permitted("APPROVED_ACTION_MAY_EXECUTE");
}
~~~

This is a **pure PDP**; it neither locks the DB nor consumes tokens. Conditions in the request record must be loaded consistently, with reviewer/quorum/SoD protected at the approve step and **re-checked at execute if required by policy**.

An attacker might submit a valid token with the wrong role, target, tenant, resource version, executor identity, or action: all must evaluate to DENY.

### Never turn approvals into automatic permission

~~~ts
// WRONG: checks only whether the token exists in the database.
if (await db.approvalToken.exists(approvalToken)) {
  await grantRole(body.targetUserId, body.role);
}
~~~

`exists=true` checks neither expiry, consumed, revoked, actor, target, tenant, current state, fingerprint, nor exact action. **Token validation is a conjunction of multiple conditions**, not a Boolean lookup.

## 21. Unit tests for policy redemption

~~~ts
const now = 1_800_000_000_000;

const command: RoleGrantCommand = {
  tenantId: "t1",
  targetUserId: "u30",
  role: "billing_admin",
  expectedMembershipVersion: 7
};
const hash = "sha256:approved-command";

const request: ApprovalRequest = {
  id: "ar42",
  tenantId: "t1",
  action: "tenant.role.grant",
  targetUserId: "u30",
  targetRole: "billing_admin",
  requestedBy: "u17",
  expectedMembershipVersion: 7,
  fingerprint: hash,
  policyVersion: POLICY_VERSION,
  status: "APPROVED",
  expiresAtMs: now + 900_000
};

const token: TokenRecord = {
  id: "at42", requestId: "ar42",
  fingerprint: hash,
  audience: "tenant-iam-api",
  boundExecutorId: "u20",
  status: "ISSUED",
  notBeforeMs: now - 5000,
  expiresAtMs: now + 300_000
};

const ctx: VerifiedExecutionContext = {
  actor: {
    id: "u20", active: true, tenantId: "t1",
    sessionId: "sess20", roles: ["role_executor"]
  },
  canExecuteRoleGrant: true,
  strongSession: true,
  tenantMember: true,
  targetEligible: true,
  currentPolicyVersion: POLICY_VERSION,
  nowMs: now
};

expect(decideRoleGrantExecution(
  command, request, token, ctx, hash
).effect).toBe("PERMIT");

expect(decideRoleGrantExecution(
  { ...command, tenantId: "t2" },
  request, token, ctx, hash
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request,
  { ...token, status: "CONSUMED" }, ctx, hash
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request, token,
  { ...ctx, actor: { ...ctx.actor, id: "u17" } },
  hash
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request, token, ctx, "sha256:tampered"
).effect).toBe("DENY");

expect(decideRoleGrantExecution(
  command, request, token,
  { ...ctx, nowMs: token.expiresAtMs }, hash
).effect).toBe("DENY");
~~~

These tests exercise the decision logic, **not yet proving** one-time consumption, concurrency safety, or transactions. Integration tests over DB/HTTP with concurrent redemption and rollbacks are required.

## 22. Why doesn't check-then-write guarantee single-use?

An incorrect implementation:

~~~ts
// WRONG: Two parallel requests can both observe ISSUED.
const token = await db.getApprovalToken(rawToken);
if (token.status !== "ISSUED") throw new Error("Denied");

await grantRole("t1", "u30", "billing_admin");
await db.updateTokenStatus(token.id, "CONSUMED");
~~~

Race:

~~~text
Request A                  Request B
---------                  ---------
READ status=ISSUED         READ status=ISSUED
PERMIT                     PERMIT
GRANT role                 GRANT role
SET status=CONSUMED        SET status=CONSUMED
~~~

Without locks/atomic compare-and-swap, both requests can execute side effects. For refunds, the result can be refunding twice.

**Single-use must be enforced within the same transactional boundary as the side effect**, not merely via `jti`, short TTL, JWT signatures, or idempotency keys.

A proper transaction must:

1. Authenticate executor and authorize action before side effects.
2. Compute token digest from raw token and look up the registry.
3. **Lock token record**, approval record, and target resource in a consistent order.
4. Verify ISSUED, APPROVED, expiry, audience, action, tenant, target, fingerprint, executor, and quorum.
5. Check target state/version, reviewer/SoD/revocation/policy context.
6. Apply **only the exact approved mutation**.
7. Consume the token and transition the approval to EXECUTED.
8. Write audit/outbox transactionally if in the same DB.
9. COMMIT when all steps pass; otherwise ROLLBACK everything.

Part of the policy may be evaluated before the transaction to shorten lock duration, yet appropriate **guards/rechecks** are required before commit, especially for resource state and permission revisions.

## 23. PostgreSQL: looking up and locking token/approval/resource

Assuming the request is authenticated and the endpoint safely computes `tokenDigest` from the raw token:

~~~sql
BEGIN;

-- $1 = HMAC digest of the raw approval token.
SELECT id, request_id, token_digest, audience,
       bound_executor_id, request_fingerprint,
       status, not_before, expires_at
FROM approval_tokens
WHERE token_digest = $1
FOR UPDATE;
-- If no row: DENY + ROLLBACK.

-- $2 = request ID from verified token row.
SELECT id, tenant_id, action, target_user_id,
       target_role, request_fingerprint, requested_by,
       expected_membership_version, policy_version,
       status, expires_at
FROM approval_requests
WHERE id = $2
FOR UPDATE;
-- If missing or status is not APPROVED: ROLLBACK.

-- $3 = trusted tenant, $4 = target ID from request record.
SELECT tenant_id, user_id, status, version
FROM tenant_memberships
WHERE tenant_id = $3 AND user_id = $4
FOR UPDATE;

-- After checking policy, run guarded role grant,
-- consume token, and update request status in transaction.
~~~

**Lock ordering must be consistent across execute, revoke, cancel, reissue, and admin change flows.** The example above locks token → approval → membership. If a revoke endpoint locks in reverse order, deadlocks can occur; enforce identical ordering or safe/idempotent retries.

**No SQL transaction locks authorization facts residing in another service.** If reviewer grants, tenant memberships, or PAP live in separate systems, you need consistency/revision contracts, attested snapshots, remote decisions with validity windows, and appropriate coordination. Never claim TOCTOU is solved solely via `FOR UPDATE`.

## 24. PostgreSQL: guarded role grant + consume in one transaction

After locking and re-checking all conditions, the application uses **only server-approved values**:

~~~sql
-- $3 = tenantId, $4 = targetUserId,
-- $5 = expectedMembershipVersion.
UPDATE tenant_memberships
SET version = version + 1
WHERE tenant_id = $3
  AND user_id = $4
  AND status = 'ACTIVE'
  AND version = $5
RETURNING tenant_id, user_id, version;
-- If 0 rows => ROLLBACK (stale/change conflict).

-- $6 = authenticated executorId
-- $7 = approvalRequestId
-- $8 = "billing_admin" taken from approved request record.
INSERT INTO tenant_role_grants (
  tenant_id, user_id, role, granted_by, request_id
)
VALUES ($3, $4, $8, $6, $7)
ON CONFLICT DO NOTHING
RETURNING tenant_id, user_id, role;
-- If 0 rows => handle conflict/idempotent outcome
-- per contract; never commit a fake role grant.

-- $9 = locked token ID.
UPDATE approval_tokens
SET status = 'CONSUMED',
    consumed_at = clock_timestamp()
WHERE id = $9
  AND status = 'ISSUED'
  AND not_before <= clock_timestamp()
  AND expires_at > clock_timestamp()
RETURNING id;
-- If 0 rows => ROLLBACK entire transaction.

UPDATE approval_requests
SET status = 'EXECUTED',
    executed_at = clock_timestamp()
WHERE id = $7
  AND status = 'APPROVED'
  AND expires_at > clock_timestamp()
RETURNING id;
-- If 0 rows => ROLLBACK.

-- Write audit/outbox reflecting actual outcome inside transaction.
COMMIT;
~~~

These SQL statements **illustrate business operations combined in a transaction**, not a standalone runnable script with `$1...$9` placeholders. The application must verify row counts/`RETURNING` at each step and ROLLBACK if any fails before reporting APPLIED.

**Must verify before or inside the transaction:** scope/actor/SoD/quorum, exact action/tenant/resource/role/fingerprint, audience, current policy, and consent/approval eligibility. Running the SQL above without a PDP remains insecure.

### Preventing untimely consumption

- If token consumption **commits before** the mutation, the token can be lost while the role remains ungranted.
- If the mutation **commits before** consumption, retries can grant the role or trigger side effects twice.
- If the token is consumed yet the transaction rolls back, token status must roll back too.
- If DB commit succeeds yet the response times out, use the idempotency record to return the outcome rather than redeeming again.

For stateful DB role grants, one database transaction can cover mutation/consumption/outbox. For external payment gateways or secret managers, design dedicated distributed workflows.

## 25. TypeScript: a transactional redemption endpoint

Pseudocode illustrating PEP, PDP, and repository integration:

~~~ts
async function redeemRoleGrant(
  authenticatedExecutor: Actor,
  rawApprovalToken: string,
  command: RoleGrantCommand,
  idempotencyKey: string
): Promise<{ outcome: "APPLIED" }> {
  // Pre-transaction: validate DTO, executor session,
  // CSRF if cookie-based, rate limits, action, and tenant.
  const fingerprint = hashSha256(canonicalRoleGrant(command));

  return db.transaction(async (tx) => {
    // Token registry may store multiple HMAC key versions.
    const token = await tx.tokens.findByOpaqueTokenForUpdate(
      rawApprovalToken, approvalKeyRing
    );
    if (!token) throw new AuthorizationDenied();

    const request = await tx.requests.findByIdForUpdate(
      token.requestId
    );
    if (!request) throw new AuthorizationDenied();

    const target = await tx.memberships.findForUpdate(
      request.tenantId, request.targetUserId
    );
    if (!target) throw new ResourceConflict();

    // All facts must carry trusted provenance, bound to exact
    // actor/tenant/request/target and revision.
    const ctx = await loadVerifiedExecutionContext({
      tx,
      actor: authenticatedExecutor,
      request,
      target
    });

    const decision = decideRoleGrantExecution(
      command, request, token, ctx, fingerprint
    );
    if (decision.effect !== "PERMIT") {
      throw new AuthorizationDenied();
    }

    if (target.version !== request.expectedMembershipVersion ||
        target.status !== "ACTIVE") {
      throw new ResourceConflict();
    }

    const added = await tx.roleGrants.insertExactApprovedRole({
      tenantId: request.tenantId,
      userId: request.targetUserId,
      role: request.targetRole,
      approvedRequestId: request.id,
      executorId: authenticatedExecutor.id
    });
    if (added !== 1) throw new ResourceConflict();

    const bumped = await tx.memberships.bumpVersionIfExpected(
      target.tenantId, target.userId, target.version
    );
    if (bumped !== 1) throw new ResourceConflict();

    const consumed = await tx.tokens.consumeIfIssuedAndFresh(
      token.id, ctx.nowMs
    );
    const executed = await tx.requests.markExecutedIfApproved(
      request.id, ctx.nowMs
    );
    if (consumed !== 1 || executed !== 1) {
      throw new AuthorizationDenied();
    }

    await tx.outbox.record({
      eventType: "role_grant.applied",
      requestId: request.id,
      tokenId: token.id,
      executorId: authenticatedExecutor.id,
      tenantId: request.tenantId,
      idempotencyKey
    });

    return { outcome: "APPLIED" };
  });
}
~~~

**Contract pseudocode:** `findByOpaqueTokenForUpdate` must perform keyed digest lookup for the matching key version; the repository shares a unified transaction connection. Errors/aborts must roll back. `ctx.nowMs` from a trusted clock may need re-checking close to commit; `PERMIT` from a remote PDP requires suitable consistency and must never be used past expiry.

`APPLIED` is returned only after transaction commit. If the HTTP request times out post-commit, query the idempotent outcome by executor/tenant/fingerprint—**never retry the mutation with a `CONSUMED` token**.

## 26. Single-use vs. idempotency

A client clicks Apply twice or retries during network errors. Separate:

| Mechanism | Goal | What it does NOT guarantee |
|---|---|---|
| One-time approval token | One proof cannot authorize two executions | Does not verify the executor |
| Idempotency key | Retries of the same command avoid duplicate side effects | Is not an authorization grant |
| Resource version | Prevents writing stale objects | Does not prove an approver approved |
| Transactions + locks | Synchronizes token consumption and mutation | Does not lock permissions in other services |
| Outbox | Reliably emits events post-commit | Does not replace consumer permissions |

An idempotency key should bind:

~~~text
authenticated executor / service principal
tenant ID
business action
canonical command fingerprint
approval request ID and token ID
idempotency key
previously committed outcome
~~~

If the same key arrives with a different actor, tenant, target, or payload, disallow reading prior outcomes or treating it as valid.

### Two concurrent requests

~~~text
Transaction A locks token at42.
Transaction B waits on same token.
A validates, grants role, consumes token, COMMITs.
B resumes, sees CONSUMED -> DENY
  or returns recorded idempotent result if same actor/command.
~~~

Never "resurrect" a token merely to spare request B a UI error. A stolen raw token must not become valid permission simply by submitting the same idempotency key.

## 27. Revocation, expiration, and policy changes

An approval can become invalid when:

- The requester cancels the request before execution.
- A reviewer withdraws a decision or quorum becomes invalid under policy.
- The token is suspected leaked, or the issuer/key is compromised.
- The target user is removed/suspended or switches tenants.
- Resource version/state differs from approval time.
- The executor loses the role/tenant membership or session assurance expires.
- PAP updates policy from `role-grant-v4` to a version rejecting old proofs.
- The token has already been consumed or expired.

At the execute API, verify current state/permissions and **revocation status in the registry**. A signed token with a valid signature does not mean it remains permitted.

### Revocation and caching

A cache entry `approval:ar42=APPROVED` with a 30-minute TTL can allow a revoked token to execute. Use state/revisions with invalidation or near-commit lookups, especially for privileged grants. Never promise "instant" revocation if caches, queues, replicas, or workers can observe stale copies; set a testable SLA and prefer failing closed.

### Reissuing tokens

If a token expires before the action executes, reissuing a new token must follow rules:

1. The approval record remains valid, unrevoked, unexpired.
2. Command fingerprint, tenant, target, role, and version still match.
3. Reviewer/quorum/assurance remain sufficient per semantics.
4. Old tokens are revoked/expired under the single-active-proof rule.
5. Mint the new token with a narrow TTL and audit reason; never let clients extend TTL themselves.
6. If the resource changed materially, **mandate a new request/re-approval**.

## 28. Async workers and service-to-service execution

A workflow might not apply immediately:

~~~text
Human requester -> approval-service: request
Human reviewer  -> approval-service: approve
approval-service -> queue: apply approved role grant
iam-worker      -> tenant-iam-api: execute
~~~

**Never let queue messages turn into fake approval tokens**:

~~~json
{
  "jobId": "job42",
  "approvalRequestId": "ar42",
  "tenantId": "t1",
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "role": "billing_admin",
  "producerService": "approval-service"
}
~~~

This is an illustrative message only; the worker must verify producer/job provenance and either receive a properly scoped authorization artifact or query the trusted approval record. A client-populated `producerService` field creates no identity.

### Worker permissions differ from user permissions

- Workers hold distinct workload identities.
- Target APIs verify worker mTLS/token audience and exact `tenant.role.grant.execute`.
- Human approvals must reside in authoritative server/quorum records, not solely message payloads.
- Tenant, target, role, and version come from the trusted request record; ignore message overrides.
- Tokens/approvals must still be valid when the worker actually applies per execution policy.
- Queue retries handle duplicates idempotently rather than mutating repeatedly from one approval.
- After revocation, dead-letter/retry queues must never "resurrect" permissions.

### Tokens can expire before a worker runs

If queue latency exceeds a 5-minute TTL, never stash copies of long-lived raw bearer tokens inside messages "just in case." Use approval records + short-lived execution grants issued when the worker starts per policy, or committed authorization artifacts with explicit semantics/TTL. Never extend token lifetimes arbitrarily to match queue backlogs.

## 29. Side effects in external systems outside PostgreSQL

Role grants in the same DB can commit alongside token consumption. However, operations such as:

- Refunds via a payment gateway.
- Deleting resources in a cloud provider.
- Rotating keys in an external KMS.
- Exporting data to object storage.
- Sending emails/notifications or updating remote ReBAC graphs.

**do not automatically participate in PostgreSQL transactions.**

### Operation state model

~~~text
APPROVED
  -> EXECUTION_RESERVED (proof consumed/claimed atomically)
  -> EXTERNAL_REQUEST_SENT
  -> VERIFIED_SUCCESS / VERIFIED_FAILURE / UNKNOWN
  -> COMPLETED or COMPENSATION_REQUIRED
~~~

For external actions, pick a **commit/claim point** with durable state, an idempotency key bound to approval/action/fingerprint, authenticated request provenance, reconciliation on network timeouts, and outcome checks before retrying. Never issue a refund twice simply because the first attempt sits in `UNKNOWN`.

**Never promise end-to-end exactly-once if external providers do not support it or the system lacks a guaranteeing protocol.** An approval token must be consumed to **grant no further re-execution authority**, while workflows/sagas/outboxes manage safe continuation or recovery for in-flight operations.

## 30. Least privilege, policy failures, and blast radius

Even with a valid approval token, the action still requires:

- Action/function permission of the executor or service.
- Tenant membership, object-level grants/ACLs, eligible target.
- Field-level authorization for modified fields.
- Resource state and role/version constraints.
- SoD/step-up/approval quorum per risk policy.
- Rate limits, quotas, and alerts on failed approve/redeem attempts.
- Scoping tokens to a single resource/mutation with a short TTL.
- Auditing and anomaly detection across issuers, reviewers, and executors.

If the PDP/PIP/token registry lacks facts or times out, return **DENY/ERROR/RETRYABLE** per contract; never fall back to cached PERMITs or `isAdmin=true` bypasses.

A leaked token bound to `executor=u20` and `aud=tenant-iam-api` has a smaller blast radius than a wildcard token. Still, a compromised `u20` account could abuse it; maintain session assurance, revocation, monitoring, and single-use state.

## 31. Auditing: decisions, token lifecycle, and enforcement outcomes

An approval workflow has at least three decision types:

1. **Requester authorization:** Permitted to create this request?
2. **Reviewer authorization/approval:** Who approved this content, and with what assurance?
3. **Executor authorization/enforcement:** Who executed, which token was verified, and did data commit?

Never log only "Approved" without knowing what the approval authorized.

### Audit event for approval decision

~~~json
{
  "eventType": "approval.decision",
  "requestId": "ar42",
  "tenantId": "t1",
  "requestedBy": "u17",
  "reviewedBy": "u18",
  "action": "tenant.role.grant",
  "resourceType": "tenant_member",
  "resourceId": "u30",
  "requestFingerprint": "sha256:example-only",
  "decision": "APPROVE",
  "policyVersion": "role-grant-v4",
  "assurance": "phishing_resistant_mfa",
  "outcome": "APPROVAL_RECORDED"
}
~~~

### Audit event at redemption

~~~json
{
  "eventType": "approval.redeemed",
  "requestId": "ar42",
  "tokenId": "at42",
  "tenantId": "t1",
  "actorId": "u20",
  "action": "tenant.role.grant",
  "targetUserId": "u30",
  "targetRole": "billing_admin",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "APPLIED",
  "affectedRoleGrants": 1,
  "policyVersion": "role-grant-v4",
  "requestIdempotencyKeyHash": "example-only",
  "traceId": "trace42"
}
~~~

If PDP returns PERMIT yet target version changed or transaction rolled back:

~~~json
{
  "eventType": "approval.redemption_failed",
  "requestId": "ar42",
  "tokenId": "at42",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "CONFLICT",
  "affectedRoleGrants": 0,
  "reasonCode": "TARGET_VERSION_CHANGED"
}
~~~

**Never record `APPLIED` simply because token verification succeeded.** `PERMIT` does not mean side effects committed; external payments also have `PENDING/UNKNOWN` and reconciliation states.

### What should not be logged

- Raw approval tokens, bearer access tokens, session cookies, secrets/OTPs.
- Full request bodies containing sensitive payment details/PII unnecessarily.
- Private signing keys/HMAC keys or raw token digests if abusable.
- Reviewer device/session secrets or unnecessary external data.
- Resources belonging to other tenants in unprotected error messages or query traces.

Logs containing actor IDs, roles, request fingerprints, and token IDs are also tenant-sensitive data requiring dedicated audit read permissions, retention, integrity, and monitoring.

### Monitoring and investigation

Signals worth alerting on:

- An executor repeatedly trying wrong/consumed/cross-tenant tokens.
- Multiple tokens minted for the same approval when policy allows only one active token.
- A requester self-approving or two approvals from the same actor under two roles.
- Tokens with wrong `aud` or mismatched request fingerprints.
- Unusual issuer certificates/service identities.
- Quorum edits or reviewer roles revoked right before execution.
- Spikes in role grants, refunds, or exports.
- Successful redemptions with prolonged `UNKNOWN` downstream outcomes.
- Policy engine outages leading to suspicious fallbacks.
- Unusual issue-to-redeem timing or requests from risky IPs/devices.

## 32. Attack scenarios and defenses

### A. Client self-declares approved=true

~~~json
{"targetUserId":"u30","role":"billing_admin","approved":true}
~~~

**Flaw:** Backend trusts client fields without checking approval records.  
**Defense:** Ignore/reject unsupported fields, look up approved request + proof, run server-side PDP.

### B. Token for low role used for high role

Token approved `role=billing_admin` yet client changes to `role=owner`. **Defense:** Fingerprint over canonical action, role validation, exact parameter matching, and guarded DB writes.

### C. Using t1 token to grant role in t2

Attacker swaps URL to `/tenants/t2` while token carries `tenant=t1`. **Defense:** Verify actor tenant, token/request tenant, resource tenant, and data-layer scope all match.

### D. Self-approval via impersonation

Requester `u17` uses support impersonation as reviewer `u18`. **Defense:** Track both real authenticated actor and effective user; SoD/quorum evaluate true human identity and support-mode restrictions.

### E. Approving from a stale screen

Reviewer approves request v1. Requester changes target/amount/role to v2, then executor presents proof v1. **Defense:** Immutable requests/fingerprints, `expectedVersion`, stale UI detection, and re-approval on content edits.

### F. Token replay via two parallel requests

Two requests both read `ISSUED` and execute twice. **Defense:** Row locks/conditional consumption and mutation in the same transaction, unique constraints, and idempotency.

### G. Email link scanned into approval

A mail scanner opens a GET link and the server marks `APPROVED`. **Defense:** GET is read-only; reviewer must authenticate + POST explicit decision + CSRF + MFA/SoD.

### H. Signed token without storing consumed state

Server verifies only JWT signature and expiry, allowing replay for 5 minutes. **Defense:** `jti`/digest registry, atomic consumption, and server-side revocation.

### I. Token stolen from URL/logs

Raw approval token lands in access logs; someone else uses it before the executor. **Defense:** Never pass tokens in query URLs, redact logs, bind executor/audience/session, short TTLs, and single-use registries.

### J. Quorum double-counts one person

Reviewer `u18` holds both security and tenant-owner roles; backend counts two approvals. **Defense:** Distinct human identities, role independence, and policy review.

### K. Valid token yet target changed

`u30`'s membership version increments from 7 to 8; approval relied on stale state. **Defense:** Verify `expectedVersion`, conditional updates, CONFLICT/re-approval.

### L. Using old approval after revocation

Reviewer permissions or token revoked while an `APPROVED` cache entry stays warm. **Defense:** Registry/current policy/revision checks, invalidation, and fail-closed checks near commit.

### M. Forged worker job carrying approvalId

A queue message carrying `approvalRequestId=ar42` comes from an untrusted producer; the worker uses root credentials to grant the role. **Defense:** Trusted producers, workload identities, job provenance, action/resource bindings, and target PEPs.

### N. Swapping an access token for an approval token

Execute API accepts any JWT signed by the issuer without checking `aud`/`token_use`; attacker submits a user access token. **Defense:** Strict token type/audience validation; never accept "valid signature ⇒ allow."

### O. Payment provider failure after token consumed

Service sends a refund and times out; client retries with old proof; creating a new refund would double-refund. **Defense:** Durable execution state, provider idempotency, reconcile `UNKNOWN`, never mint replacement tokens for blind retries.

### P. Brute-force or existence oracle

API returns "token valid for tenant t2 but already used" or "user u30 lacks role" to unauthenticated callers. **Defense:** Authenticate first, rate limit, generic public errors, appropriate constant-time crypto comparisons, and never leak out-of-scope token/resource metadata.

## 33. Approval token test matrix

| Test case | Expected outcome |
|---|---|
| Authenticated requester has exact request permission | Can create `PENDING` |
| Requester lacks permission | DENY, creates no approval |
| Unauthenticated user creates request | DENY |
| Client sends `approved=true` | Creates no approval |
| Requester self-approves | DENY |
| Inactive approver or missing role | DENY |
| Approver has t1 role yet approves t2 request | DENY |
| Reviewer lacks mandatory MFA/step-up | Cannot approve |
| Same human appears twice in quorum | Never counts as two votes |
| One decision belongs to old fingerprint | Excluded from quorum for new fingerprint |
| Invitation GET auto-marks APPROVED | Disallowed |
| Invitation link forwarded to non-reviewer | Cannot approve |
| Token issued from PENDING request | DENY |
| Token issued from REJECTED/CANCELLED | DENY |
| Token issued with insufficient quorum | DENY |
| Low-entropy or predictable raw token | Security test fails |
| Approval token appears in URL/access logs | Security test fails |
| Signed proof has wrong signature/issuer | DENY |
| Signed proof valid signature yet wrong audience | DENY |
| Signed proof wrong token class | DENY |
| Token past `exp` or before `nbf` | DENY |
| Revoked token not yet expired | DENY |
| Already CONSUMED token | DENY/recorded-idempotent replay |
| Token wrong tenant t2 | DENY |
| Token wrong target user | DENY |
| Token role differs from approved role | DENY |
| Token action differs from approved action | DENY |
| Token fingerprint mismatches command | DENY |
| Token bound to executor u20 yet actor u17 redeems | DENY |
| Executor lacks `tenant.role.grant.execute` | DENY |
| Executor right role yet inactive tenant membership | DENY |
| Target member no longer eligible | DENY |
| Target membership version changed | CONFLICT, no role grant |
| Valid token yet role grant policy v5 changed | Revalidate/re-approve per policy |
| Valid token yet reviewer/quorum revoked | Follows temporal policy, never fail-open |
| Token approves prohibited self-grant | DENY |
| Token used to modify two resources | Disallowed if one-mutation |
| Two concurrent redemptions of one token | At most one commit |
| Role insert hits conflict | Never falsely consume if transaction rolls back |
| DB UPDATE member returns 0 rows | CONFLICT/NOT_APPLIED |
| Token consumption fails after insert | Roll back role grant |
| Audit PERMIT yet transaction rolls back | Never log `APPLIED` |
| HTTP timeout after successful COMMIT | Idempotent query, never re-grant |
| Retry same key yet different actor/body | Never reuse outcome/permissions |
| Queue worker lacks provenance | Fail closed |
| Worker job runs past expiry/revocation | No unauthorized apply |
| Payment provider timeout/unknown outcome | Never refund repeatedly unchecked |
| PDP/PIP/token registry timeout | Never fail-open |
| Stale token status cache | Never breaches revocation consistency contract |
| Debug/admin/legacy API omits redemption PEP | Caught by test |
| Mass assignment `role=owner` on grant endpoint | DENY |
| Error response leaks out-of-scope token metadata | No leaks |
| Logging raw approval proof | Unacceptable |

### Integration-level concurrency test

Pseudocode:

~~~ts
it("the same approval token commits at most one role grant", async () => {
  const requestA = redeemAs("u20", "t1", token42, command42);
  const requestB = redeemAs("u20", "t1", token42, command42);

  const results = await Promise.allSettled([
    requestA, requestB
  ]);

  const grants = await db.tenantRoleGrants.findMany({
    where: {
      tenantId: "t1",
      userId: "u30",
      role: "billing_admin",
      requestId: "ar42"
    }
  });

  expect(grants).toHaveLength(1);
  expect(await countCommittedRoleGrantEffects("ar42")).toBe(1);
  expect(await loadTokenStatus("at42")).toBe("CONSUMED");

  // With idempotency, both HTTP responses might succeed
  // with "same committed outcome"; still only 1 DB effect.
  expect(results).toHaveLength(2);
});
~~~

In real tests, **seed state without the grant**, use real DB isolation/runtime roles, verify rows/outbox/audits, test a cancelled/rolled-back request, run an executor from another tenant, and compare behavior against different tokens/keys. Unit-testing the PDP alone does not verify single-use semantics.

## 34. Approval token practice exercise

Use case `ar42`:

~~~text
tenant=t1
requester=u17
approver=u18
executor=u20
target=u30
action=tenant.role.grant
role=billing_admin
expectedMembershipVersion=7
policyVersion=role-grant-v4

request ar42 = APPROVED
token at42 = ISSUED, bound to u20,
  audience=tenant-iam-api, expires in 5 minutes
~~~

Assume roles, memberships, and approvals are valid unless stated otherwise in a question.

**Questions:**

1. Does an approval token replace the executor's access token?
2. Why is `approved=true` in a JSON body insufficient?
3. Does permission to request a role grant automatically grant permission to approve it?
4. May `u17` self-approve request ar42?
5. If `u18` can approve in t1, may `u18` approve a request in t2?
6. Why must tokens bind `action`?
7. Does a token approved for `billing_admin` allow granting `owner`?
8. Does a token approved for `u30` allow granting a role to `u40`?
9. Why must tokens bind tenants even when role names match?
10. What does `request_fingerprint` prove and what does it not prove?
11. What happens if the client changes `expectedMembershipVersion` from 7 to 8?
12. What if the token is unexpired yet the request is `REVOKED`?
13. What if the token is unexpired yet u20 loses execute permission?
14. Does a validly signed JWT prove it has not yet been used?
15. Does `jti` inside a JWT prevent replay by itself?
16. Why is a token registry or consumed state needed?
17. Should raw opaque tokens be stored in the database?
18. What role does 256-bit randomness play in protecting tokens?
19. Should an email approval invitation link auto-approve on GET?
20. If the link is forwarded to another user, what must be checked?
21. Does reviewer MFA replace displaying the exact action/amount/target?
22. If two reviewers are required, can two roles held by one person count as two votes?
23. If the requester edits the amount after approval, may the old proof be reused?
24. Calling an alternate role-grant API to dodge the PEP is what kind of bug?
25. Why is `SELECT token.status` followed by `UPDATE token.status` in separate transactions a race?
26. When two requests redeem the same token concurrently, at most how many commits may occur?
27. If the role grant commits yet the HTTP call times out, what must the client do?
28. May an idempotency key be used as a capability token?
29. Is it acceptable if the token becomes `CONSUMED` while the role-grant transaction rolled back?
30. If DB `UPDATE ... RETURNING` returns 0 rows, what should the audit outcome be?
31. If the operation is a refund via an external gateway, does a database transaction guarantee system-wide exactly-once?
32. May raw approval tokens be placed in queue message URLs for easier debugging?
33. When the policy engine is unavailable, may approvals be skipped for admins?
34. If the reviewer is revoked after approving, does the old approval remain valid?
35. If a token expires due to slow queues, may the worker bump the TTL itself?
36. Why must the API to view approval status be protected?
37. Must SoD check the real actor or only the effective user under impersonation?
38. Does `EXECUTED` mean PDP PERMIT or mutation committed?
39. Is a worker with root service credentials and an approval ID automatically authorized?
40. Which fields must appear in audits when a token is redeemed?

### Suggested answers

1. **No**, the executor still needs authenticated identity and business permissions.
2. Client-asserted fields lack provenance from an approver or authorization service.
3. No, request/approve/execute are independent permissions.
4. No, when maker–checker SoD is mandated.
5. No, reviewer tenant scope is mandatory.
6. So the token cannot be repurposed to another operation.
7. No, the role must match exact approved parameters.
8. No, resource/target must match.
9. Tenant isolation blocks using t1 evidence to affect t2.
10. Proves the command matches canonical content, not that the actor holds current permissions.
11. Fingerprint/version mismatch → DENY or CONFLICT/re-approval.
12. DENY because approval state is no longer active.
13. DENY; tokens do not grant executor permissions.
14. No, signatures prove only issuer/signature integrity.
15. No, registry/consumed state is required.
16. To check `REVOKED`/`CONSUMED` states and enforce atomic single-use.
17. Store digests/keyed hashes, return raw token once, never log it.
18. Prevents guessing/brute-forcing tokens under reasonable threat models.
19. No; GET displays review only, never mutates state.
20. Authentication, reviewer role, SoD, tenant, assurance, and TTL.
21. No; must also review/bind the exact canonical action.
22. No, when policy requires distinct humans.
23. No; modified payloads/fingerprints require re-approval.
24. Authorization bypass via alternate entry point, potentially BFLA/BOLA.
25. Two requests can both read `ISSUED` before either consumes it.
26. **At most one committed mutation** under single-use contracts.
27. Retrieve outcome via authenticated idempotency lookup, never blindly re-redeem.
28. No, idempotency only prevents duplicate effects.
29. No; token consumption and mutation in the same transaction must roll back together.
30. `NOT_APPLIED`/`CONFLICT`, `affectedRows=0`, never fake `APPLIED`.
31. No; requires durable state, external provider idempotency, and reconciliation.
32. No; raw secrets in URLs/logs/queues create leakage risks.
33. No, fail closed.
34. Depends on defined temporal policy; revalidate per exact semantics rather than guessing.
35. No; reissue/re-approval must go through policy and auditing.
36. It can reveal target, reviewer, role, tenant, and security metadata.
37. Real actor and delegation/impersonation mode; never only effective user.
38. `EXECUTED` only when the action applied per transaction/commit contract.
39. No, must check worker identity, action, proof scope, state, and current policy.
40. Non-secret token ID, request ID, actor, tenant, action, resource, policy, decision, outcome, correlation, and `affectedRows`—**never raw token**.

## 35. Approval token implementation checklist

- [ ] Classify high-risk actions by impact/irreversibility; designate actions requiring approval.
- [ ] Separate `request`, `approve`, `execute`, `revoke`, and `status.view` permissions.
- [ ] Authenticate requester/reviewer/executor separately; never trust `approvedBy`/`approved` in body.
- [ ] Define SoD: requester–reviewer independence, target self-grant bans, and conflicts.
- [ ] Quorum enforces distinct human reviewers, valid roles, and matching request fingerprints.
- [ ] Step-up/MFA assurance for reviewers/executors matched to risk and action.
- [ ] Review UI displays exact tenant, target, action, role, amount/params, and impact.
- [ ] Approval requests store immutable canonical domain parameters, fingerprints, and versions.
- [ ] Changing any security-relevant field requires re-approval or rejection.
- [ ] Token scope includes issuer, audience, action, tenant, resource, parameters/fingerprint, TTL, token ID.
- [ ] Tokens bind to permitted executor/workload when required by workflow.
- [ ] Mint tokens only after APPROVED/quorum/SoD pass; never from PENDING/REJECTED.
- [ ] High-entropy opaque tokens from CSPRNG; never use predictable IDs as bearer proofs.
- [ ] Persist only digests/HMACs and key versions for opaque tokens.
- [ ] Signed tokens verify issuer, signature, algorithm/key, audience, purpose, `exp`/`nbf`, and schema.
- [ ] Signed-only JWTs are not treated as single-use; maintain registry/revocation/consumed state.
- [ ] Transmit tokens over TLS in POST bodies/headers, never query URLs/logs.
- [ ] Never put raw approval tokens in queues, analytics, traces, or notifications.
- [ ] Email invitation `GET` never auto-approves; reviewers must log in + explicit POST.
- [ ] Apply CSRF protection on cookie-authenticated mutation endpoints.
- [ ] Clear token lifecycle `ISSUED/CONSUMED/REVOKED/EXPIRED`, never revived on retry.
- [ ] Clear approval lifecycle `PENDING/APPROVED/REJECTED/REVOKED/EXECUTED/CONFLICT`.
- [ ] Active executor holds exact action/tenant/object permissions; tokens do not replace authz.
- [ ] Re-check business state, target eligibility, role-grant policy, and actor/SoD at execution.
- [ ] Bind approvals to resource `expectedVersion`/revision and defend against TOCTOU.
- [ ] DB locks/guarded writes use consistent lock ordering and transactions.
- [ ] Single-use consumption and mutation commit in one transaction when sharing a DB.
- [ ] Check `affectedRows`/`RETURNING`; never report APPLIED when UPDATE/INSERT affects 0 rows.
- [ ] Rollbacks never leave tokens consumed or approvals executed when mutations fail to commit.
- [ ] Unique constraints/idempotency block double-submits, concurrent redemptions, and retries.
- [ ] Idempotency results bind actor/tenant/action/fingerprint/token/request; never become permissions.
- [ ] Async workers enforce workload identities, trusted job provenance, and target permissions.
- [ ] Worker execution re-checks approvals or uses committed artifacts with clear semantics.
- [ ] External payment/KMS/storage operations use durable state, idempotency, outbox/reconciliation.
- [ ] Clear SLAs for approval/token revocation, policy changes, role removals, and key compromises.
- [ ] Permission/token caches enforce invalidation/revisions; never allow cached ALLOW indefinitely.
- [ ] PDP/PIP/registry failures fail closed; never skip approvals for internal/admin calls.
- [ ] Audits store requester, reviewer, executor, tenant, action, resource, policy, decision, and actual outcome.
- [ ] Never log raw tokens, secrets, auth headers, or sensitive data into audits/logs.
- [ ] Monitoring detects token theft/replay, quorum anomalies, role grant spikes, and wrong audiences.
- [ ] Test self-approval, cross-tenant BOLA, wrong action/resource/role/fingerprint/expiry/revocation.
- [ ] Test two concurrent redemptions and failures/rollbacks at each transaction step.
- [ ] Test HTTP timeouts post-commit, idempotency reuse, and external UNKNOWN outcomes.
- [ ] Test direct admin/legacy/GraphQL/gRPC/worker paths cannot bypass approval PEPs.
- [ ] Test with real runtime DB identities and real token verifiers, not merely mocked PDPs.
- [ ] Review privilege drift, temporal approval semantics, and disaster-recovery/break-glass workflows.

**Key takeaway:** **An approval token is scoped evidence of an approval decision, not an all-powerful pass.** A token is valid only for the **exact executor, action, tenant, resource, parameters, version, and time window** approved; approvals require **authorized reviewers and SoD**. At execution time, the server must still evaluate **subject – action – resource – context** and use **transactions/consumed state so tokens cannot be replayed**, while separating **PDP PERMIT** from **committed side effects**. For async tasks or external providers, enforce idempotency/reconciliation and end-to-end auditing.
