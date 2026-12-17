# Impersonation and Delegation

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **impersonation (acting under another's identity)** from **delegation (bounded authority transfer)**, **on-behalf-of (OBO)**, **service identity**, **support view-as**, **act-as**, and **break-glass**.
2. Design boundaries between the **real actor**, **represented subject**, **executing workload**, **delegator**, **approver**, and **target resource service**.
3. Explain why a valid access token, an mTLS connection, or an `impersonate=true` flag does not grant authority to act as someone else.
4. Design grants/capabilities with **audience, scope, tenant, resource, action, lifetime, activation conditions, approvals, revocation, and auditing** so a low-privilege service cannot turn into a high-privilege subject.
5. Apply **least privilege, separation of duties, complete mediation, non-bypassability, secure defaults, and fail secure** to customer support, automation, APIs, and async workers.
6. Build actor/subject verification flows backed by authoritative policies, Python examples, and negative tests against cross-tenant access, confused deputies, replay, stale grants, spoofed headers, and credential leaks.
7. Produce test matrices, case studies, ADRs, and pre-production checklists before shipping delegation/impersonation features.

## 1. Why Are Impersonation and Delegation Identity Design Problems?

A support agent receives a request: "Please look at my account to help troubleshoot an error." A system could take two approaches:

- The agent uses **their own account**, granted scoped permission to view **partially redacted customer data** inside a controlled support session.
- The system swaps the request principal to **the customer**, logs every action under the customer's name, and lets the agent do **everything the customer can do**, including transferring funds, changing recovery phone numbers, or disabling MFA.

The second option is easy to implement by overwriting `current_user`, yet breaks a vital boundary: **who actually performed the action**. A record saying "customer approved payment" is misleading if a support agent clicked the button.

Similarly, a service handling a user request may need to call downstream services **on the user's behalf**, yet should never forward raw refresh tokens or fall back to cloud admin credentials for everything.

> **Principle:** Only permit representation or authority transfer via **an authoritative decision with explicit subjects, exact scope, and auditability**. Never silently swap actor identities, and never blindly union user and delegate privileges.

This topic belongs to the **Identity design** chapter in the secure design module. The aim is not creating a convenient `@impersonate` decorator, but **preventing an auth bug, compromised support account, or exploited worker from turning into system-wide access**.

## 2. Concepts and Shared Vocabulary

| Term | Interpretation | Example | Risk If Misunderstood |
|---|---|---|---|
| **Actor / real actor** | Entity **actually** initiating or directly executing an action | Support agent `agent-7` | Audit records only represented user, erasing actor trail |
| **Subject / represented user** | Entity being acted **on behalf of**, if any | Customer `user-42` | Assuming subject is actor without verifying authority |
| **Workload identity** | Identity of the process/service making the call | `billing-worker` | Treating service account as proof of user consent |
| **Impersonation** | App lets an actor operate within a subject-like context | "Login as customer", "view as user" | Turning UX simulation into unlimited user authority |
| **Delegation** | Authoritative entity grants **bounded permissions or execution capability** to another actor with explicit limits | User lets assistant download a report | Granting broader rights than authorized |
| **On-behalf-of (OBO)** | Workload uses verified evidence/delegation to act for a user downstream | Report service obtains token for Data API | Forwarding raw bearer token to wrong audience |
| **Act-as** | Performing actions for a subject under specific scope and policy | Support updates display preference per approval | Sensitive operations logged as user-initiated |
| **View-as** | Viewing UI/resources from a perspective, typically field-restricted and read-only | Support views redacted ticket status | "Read-only UI" while backend still issues write tokens |
| **Delegation grant** | Authorization record with authority, scope, TTL, conditions, and status | `grant-18`, strictly `report:download` | Missing revocation, audience, actor, or owner |
| **Capability** | Credential or reference carrying specific permission within defined bounds | Token reading report A for 2 minutes | Bearer token copied/replayed |
| **Step-up** | Stronger/fresh authentication for high-risk actions | Re-authenticate before support act-as | Treating stale login as sufficient for sensitive actions |
| **Break-glass** | **Controlled** emergency access procedure | Service recovery during active incident | Always-on backdoor outside policy |
| **Confused deputy** | High-privilege component exploited by a low-privilege caller | Service with admin key accepts arbitrary `tenant_id` | Service identity masks original user's lack of rights |

### 2.1. Authentication Differs from Authorization and Delegation

- **Authentication:** verifies `agent-7` is genuinely `agent-7`.
- **Authorization:** is `agent-7` permitted to view any data?
- **Delegation:** does `agent-7` hold a **valid grant** to execute the specified action **on behalf of `user-42`**?
- **Object authorization:** even with a valid grant, does `inv-42` belong to the right tenant/resource scope, and does its current state allow the operation?
- **Audit:** records must preserve **original actor**, **subject**, **workload**, and **grant**; never log "user-42 did this" when false.

No single step replaces any of the others.

### 2.2. "Impersonation" Has Two Meanings

In security, an **impersonation attack** refers to unauthorized identity spoofing. In operations, an "impersonate user" feature can be an authorized support tool. The feature name alone never guarantees safety. This lesson distinguishes **unauthorized impersonation** from **grant/policy-controlled impersonation** and recommends explicit names like `support:view_as` or `delegated:read_report` instead of blanket `impersonate:anyone`.

## 3. Six-Role Model to Keep Separate

For a delegated `export report` operation, six entities are typically involved:

1. **Actor:** human or service initiating and directly accountable.
2. **Subject:** person on whose behalf the operation runs.
3. **Delegator / authority:** person or system **authorized to issue grants** under policy.
4. **Approver:** independent approval role for risky operations, especially support act-as.
5. **Executor / workload:** process running the command and touching real APIs/DBs.
6. **Resource owner / resource server:** authority making the final decision on the target object/tenant.

One person may fill multiple roles in routine flows, yet **sensitive roles must not collapse together**. For instance, a support agent must not create a high-privilege grant for themselves, self-approve it, and delete audit logs.

```mermaid
flowchart LR
    A["Real actor: support agent / assistant"] -->|"Request with actor identity"| APP["Application use case"]
    SUB["Subject: customer"] -->|"Delegation/consent if policy requires"| AUTH["Grant authority / approvals"]
    APR["Independent approver"] -->|"Scoped approval"| AUTH
    AUTH -->|"Grant record + policy version"| STORE[("Grant store")]
    APP -->|"Look up grant & verify state"| STORE
    APP -->|"Workload identity + delegated context"| API["Resource API"]
    API --> POL["Object/tenant authorization"]
    POL --> DB[("Scoped data")]
    APP --> LOG[("Immutable/auditable activity log")]
    API --> LOG
```

**Critical boundary:** the **executing** service may hold stronger technical credentials than the actor, yet exercising those credentials for a business action remains constrained by the specific grant, policy, and resource. Never use a service account's existence to imply subject delegation.

## 4. Comparing Impersonation, Delegation, and OBO

| Criterion | "Login as" Impersonation | Bounded Delegation | OBO / Token Exchange | Service-to-Service Without User |
|---|---|---|---|---|
| Actor identity | Easily lost if code swaps `current_user` | Preserves actor and subject | Preserves actor/workload/subject per token design | Primarily workload |
| Effective rights | Risk of equaling all subject rights | Strictly `grant.actions/resources/TTL` | Newly minted token scoped by audience/scope | Workload permissions |
| When suitable | Restricted support view-as, controlled debugging | User delegates task to assistant; ticket-bound support | Backend calls downstream on user's behalf | Userless batch jobs or service health |
| Primary risks | Actions misattributed to subject; bypassing MFA/SoD | Overbroad grant scope, stale/broken revocation | Wrong audience, token forwarding, forged actor context | Over-privileged service identity, confused deputy |
| Secure default | No global impersonate permission | Missing grant → deny | Missing valid exchange → deny | Never infer user from headers |
| Auditing | Actor, subject, and session type | Delegator, actor, subject, grant, action | Original actor, workload, exchanged token ID/claims as needed | Workload/action/resource |

**No single architecture fits all cases.** What matters is the **semantics of authority expressed and enforced**, rather than merely swapping `sub` or overwriting a browser cookie.

## 5. Trust Boundaries and Spoofing Vectors

Consider a SaaS architecture with a gateway, support console, identity service, and worker:

```mermaid
flowchart TB
    USER["Customer browser"] --> EDGE["Customer API"]
    SUP["Support browser"] --> CON["Support console"]
    EDGE --> IAM["Identity + session verifier"]
    CON --> IAM
    CON --> GR["Delegation/impersonation broker"]
    GR --> GS[("Grant + approval + revocation store")]
    EDGE --> UC["Application use case"]
    CON --> UC
    UC --> PA["Object policy enforcement"]
    UC --> JOB[("Queue/job record")]
    JOB --> WK["Distinct worker identity"]
    WK --> RS["Resource API"]
    PA --> RS
    RS --> DATA[("Tenant data")]
    UC --> AUD[("Protected audit")]
    WK --> AUD
```

### 5.1. Boundaries Mandatory to Review

| Boundary | Untrusted Input | Enforcement at Receiver |
|---|---|---|
| Browser → gateway | Cookies, `X-User` headers, `as_user` query params | Validate session, CSRF where needed, ignore self-declared roles |
| Support console → broker | Target user, ticket ID, reason, scope | Operator identity, support policy, genuine ticket/approval |
| Broker → application | Grant ID, version, actor/subject | Fetch grant from authority; check audience/tenant/action/TTL/revocation |
| Application → worker | Job ID and context | Authoritative job record/assignment, workload identity, execution-time policy |
| Worker → Data API | Delegated token or request context | Issuer/audience/scope, object-level permissions, expiry |
| Data API → DB | Resource/tenant, data projection | DB roles/RLS where suitable, state/transaction guards |
| All tiers → audit | Actor, subject, grant, resource, outcome | Tamper-resistant audit logs without leaking tokens/PII |

Never leave an **HTTP controller** as the sole impersonation check if **workers, CLIs, crons, and admin APIs** can invoke repositories or data services directly.

### 5.2. Spoofed Headers and Gateway Bypass

Anti-pattern:

```python
# ANTI-PATTERN: client freely chooses represented identity.
def current_identity(request):
    actor = request.headers.get("X-Actor-Id")
    subject = request.headers.get("X-Impersonate-User", actor)
    return subject


def update_email(request):
    user_id = current_identity(request)
    return db.update_email(user_id, request.json["email"])
```

Any caller able to set headers achieves impersonation. Even stripping headers at the gateway fails if backends accept direct requests or the gateway does not scrub spoofed headers before attaching trusted context.

**Improvement:** an adapter verifies the actor, the application loads the authoritative grant, policy checks action/resource, and the backend enforces tenant isolation; internal identity context must have **verifiable provenance and integrity**, never blindly deserialized JSON.

## 6. Support View-As: Observing Without Acting for the Customer

"View as user" helps troubleshoot UX and data issues. Never implement it by minting a **customer session**.

### 6.1. The `support:view_as` Contract

A constrained design may require:

- Support agent signed in with **their own account** and appropriate step-up authentication.
- An open ticket or incident tied to **the exact tenant and customer**.
- A grant exposing strictly **fields needed for support** over a short window.
- Enabling only permitted read operations, such as `profile:view_redacted` or `ticket:view_status`.
- Clear UI banner stating "You are in support view mode"—never mimicking an ordinary customer login.
- Actions to change email, password, MFA, withdraw funds, refund, add users, or export PII **remain disabled**.
- Backend returns redacted DTOs—never relying solely on JavaScript hiding buttons.
- Audit records actor, subject, ticket, reason, expiry, and viewed objects.

### 6.2. Do Not Hand Full User JWTs/Cookies to Support

If a service issues an access token with `sub=customer` and full customer claims to a support agent, the system risks:

- Losing the real actor in audit logs.
- Allowing the token to be used against other APIs unaware of the support session.
- Bypassing customer-specific re-auth/MFA rules.
- Executing sensitive mutations rather than merely viewing the UI.
- Struggling to revoke immediately when the ticket closes while the token/cookie remains unexpired.

A **support-view capability** needs a far **narrower audience, purpose, and permission set** than a real user session. Avoid mutating principals inside global session state.

### 6.3. Read-Only UI Is Insufficient

Even if the support console shows only a "View" button, the API must reject `POST /users/{id}/change-password` or `PATCH /bank-account` presented with a support-view token. Test directly via HTTP, not just by clicking through the UI.

## 7. Support Act-As: When Needed and Hard Limits

Some tasks require acting for a user: adjusting a non-sensitive UI setting, resending an invoice, or replying to a ticket under authorization. This differs completely from **sensitive, irreversible actions**.

### 7.1. Illustrative Scope Boundaries

| Operation Group | View-As Mode | Act-As Mode With Grant | Additional Policy |
|---|---|---|---|
| View ticket status | Yes, bounded data | Not needed | Audited |
| View redacted profile | Yes | Not needed | Field-level projection |
| Change UI preferences | No | Possible | Exact grant and expiry |
| Resend non-sensitive notification | No | Possible | Idempotency, anti-abuse |
| Bulk personal data export | No | Denied by default | Dedicated workflow with consent/approval |
| Change password/MFA/recovery factor | No | Never via routine support act-as | Dedicated recovery protocol |
| Issue refund / transfer funds | No | Never via routine support act-as | Dedicated financial/SoD workflow |
| Grant admin role or edit IAM | No | No | Proper subject-scoped admin authorization |
| View/purchase using payment method | No | Denied by default | Dedicated consent/step-up/payment policy |

**These examples are a conservative baseline**, not a universal list for every business. For ultra-sensitive actions, architectures must mandate specialized workflows with separation of duties and ensure no generic "act-as" path bypasses them.

### 7.2. Grant by Explicit Action, Not Broad Role

Never issue `role=customer` to support. Instead:

```json
{
  "grant_id": "grant-18",
  "mode": "ACT_AS",
  "actor": "support-agent-7",
  "subject": "customer-42",
  "tenant": "tenant-a",
  "audience": "customer-preferences-api",
  "actions": ["preferences:update_theme"],
  "resources": ["profile-42"],
  "ticket_id": "support-314",
  "approved_by": "support-lead-3",
  "expires_at": "2026-12-03T10:00:00Z"
}
```

**This payload only illustrates the contract.** An `approved_by` field in browser JSON **is not proof of approval**. Grants and approvals must come from an authoritative store, verify credential signatures/issuers when tokens are used, and check revocation at execution time.

### 7.3. Never Union Actor and Subject Permissions

A dangerous mistake:

```text
effective_permissions = actor.admin_permissions
                      UNION subject.user_permissions
```

A union lets a support agent combine administrative access with customer actions. Permitted rights must come from an **intersection of conditions** (only actions satisfying every control):

```text
Allowed = actor is permitted to use this delegation type
      AND valid grant exists for exact actor + subject
      AND exact tenant, audience, action, resource match
      AND subject policy permits the action where required
      AND approval/consent satisfies risk level
      AND no SoD, state/version, or revocation violation
```

`subject_permissions ∩ actor_permissions` is not literally the exact formula in every system—for instance, support view-as relies on **purpose-built support permissions**, not full user read rights. The invariant is **never unconditionally adding permissions together**.

## 8. User-Initiated Delegation

Unlike support impersonation, customers may explicitly delegate **specific tasks** to an assistant, partner app, or teammate.

For example, a customer wants an accounting app to download this month's invoices:

- **Delegator:** customer or tenant admin authorized by policy to delegate.
- **Delegate:** accounting app `accounting-service`.
- **Resource:** tenant A's November invoices, read-only.
- **Action:** `invoice:read`, possibly `invoice:export`.
- **Audience:** `invoice-api`.
- **Lifetime:** one hour or per approved need.
- **Limits:** no reading bank accounts, no editing invoices, no sub-delegation, no role grants.
- **Audit:** which customer granted it, which app used it, and which invoices were accessed.

### 8.1. Ability to Delegate Does Not Equal All Held Permissions

A user allowed to view invoices may **not be allowed to delegate** all invoices to third parties. Policies must check `delegation:create` separately, along with transferable scopes, consent/approval, and legal/business constraints.

### 8.2. Never Allow Unbounded Delegation

Fields to specify explicitly:

| Attribute | Requirement |
|---|---|
| `delegator_id` | Verified subject authorized to issue the grant |
| `delegate_actor_id` | Exact receiving actor or client application |
| `subject_id` | Represented subject, usually delegator or other authorized principal |
| `audience` | Receiving capability service |
| `actions` | Explicit actions—never `*` in sensitive environments |
| `resource_scope` | Bounded object IDs, tenant, classification, or policy query |
| `not_before` / `expires_at` | Validity window |
| `grant_version` / `revoked_at` | Freshness, revocation, and replay controls |
| `can_redelegate` | Default `false`; if enabled, strictly cap depth and scope |
| `approval/consent` | Authoritative evidence matching risk |
| `issuer` | Authority that checked permissions and issued the grant |
| `audit_chain` | Who requested, approved, used, and for what purpose |

**Transitive multi-hop delegation** easily expands permissions unexpectedly. If A delegates to B and B delegates to C, define exactly what C receives, its expiry, and **never exceed what B was granted**. Disabling `redelegate` by default is the safest choice unless a clear business need demands it.

## 9. On-Behalf-Of and Token Exchange Between Services

Suppose Order API must call Billing API to retrieve invoices for the logged-in user. **Never forward the raw access token** issued for Order API directly to Billing API.

Use an OBO/token-exchange flow supported by the identity provider or Security Token Service (STS) that validates permissions and mints a **fresh token** strictly for downstream.

```mermaid
sequenceDiagram
    participant U as User
    participant O as Order API
    participant STS as Identity / STS
    participant B as Billing API
    participant DB as Invoice data
    U->>O: Request with credential for Order API
    O->>O: AuthN + authz action/tenant
    O->>STS: Request delegated token for billing:read_invoice
    STS->>STS: Verify actor/client, subject, permission, scope
    STS-->>O: Fresh token audience=billing-api, short TTL
    O->>B: Workload identity + delegated token
    B->>B: Verify issuer/audience/expiry/actor/grant
    B->>DB: Check invoice object/tenant
    DB-->>B: Scoped data
    B-->>O: Minimal required response
```

### 9.1. Exchanged Tokens Never Escalate Privileges

A downstream token needs:

- Trusted **Issuer** matching target API's trust anchor/key policy.
- **Audience** strictly equal to Billing API; invalid at Admin API.
- **Subject** identifying the represented user or entity per provider model.
- **Actor/workload/client** represented and checked per supported design.
- **Scopes/actions** no broader than approved policy/delegation.
- **Tenant/resource** sufficient for object-level authorization at the API.
- **TTL/not-before**, grant ID/version, or revocation mechanism.
- **Proof-of-possession / sender constraint** where replay risk requires it.
- **Correlation/audit** separating original actor, workload, and delegated operation.

### 9.2. Different Token Models

**Client credentials** grant authority to a **workload**, typically representing no end user. Never convert a service token into a user token by tacking a `user_id` field onto the request.

**OBO/token exchange** expresses subject and actor/delegation context per protocol/provider—some profiles use claims like `act`, `sub`, and `aud` with provider-specific semantics. Never parse a JWT, edit `sub`, re-sign it with a shared key, and call that standard OBO.

**User delegated consent** can be governed by scoped OAuth authorization flows plus resource-specific checks. Never treat an OAuth scope alone as object-level permission.

**Service-to-service with job reference** avoids user tokens altogether: workers authenticate with their own identity and read authoritative grant/job state. This is often cleaner for async jobs.

### 9.3. Wrong-Audience Tokens Can Still Have Valid Signatures

Billing API must check `aud`, issuer, timestamps, and token constraints. A valid token for `profile-api` **must not be accepted at `billing-api`** merely because the same IdP signed both. If leaked, audience/scope/TTL limit where it can be replayed; sender-constrained tokens reduce that risk further.

## 10. Never Pass Original Credentials Across Tiers

A frequent convenience bug:

```python
# ANTI-PATTERN: blurs identities and blindly forwards user bearer tokens.
def downstream_call(request, http_client):
    headers = {"Authorization": request.headers["Authorization"]}
    return http_client.get("https://billing.internal/invoices", headers=headers)
```

There is no guarantee the user's token carries Billing's audience, right consent/scope, validity window, forwardability, or object rights.

**Proper design:**

1. Authentication adapter receives and verifies token/session at the right entry point.
2. Use case builds verified user context and decides action/resource.
3. Workload uses its own identity to call downstream.
4. When downstream needs delegated credentials, call STS/authority for a token **targeted strictly at downstream**.
5. Downstream validates token/issuer/audience/scope, object policies, and workload identity.
6. Keep refresh tokens, user passwords, session cookies, and signing keys out of queues and logs.
7. When STS/PDP fails, **never fall back to admin tokens** or forward raw bearer tokens "just to try."

**Balanced note:** An access token whose audience and scope **explicitly match downstream** may travel per protocol design; the rule is **never sharing blindly across privilege domains**, not banning a token from ever crossing a service boundary.

## 11. Lifecycle of a Delegation Grant

A grant should never be just an `impersonation_enabled` checkbox on a profile.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Actor/delegator requests scope
    REQUESTED --> DENIED: Policy disallows
    REQUESTED --> PENDING_APPROVAL: Requires approval or consent
    REQUESTED --> ACTIVE: Granting right verified, no separate approval needed
    PENDING_APPROVAL --> DENIED: Rejected / request expired
    PENDING_APPROVAL --> ACTIVE: Valid approval, SoD satisfied
    ACTIVE --> REVOKED: User/admin/authority revokes
    ACTIVE --> EXPIRED: TTL elapsed
    ACTIVE --> SUSPENDED: Incident / risk policy change
    SUSPENDED --> ACTIVE: Re-evaluated + approved per policy
    REVOKED --> [*]
    EXPIRED --> [*]
    DENIED --> [*]
```

### 11.1. Request Stage

Verify **the requester has authority to create this grant type**. Actor name, target user, ticket, tenant, action, resource, and TTL sent by the caller are strictly **request parameters**, never assumed truthful.

### 11.2. Approval Stage

For support act-as, requirements may include:

- Support team membership verified from IdP/IAM.
- Open ticket bound to the right tenant and genuine support request.
- Step-up authentication by the actor.
- Independent approval at the right authority level, never self-signed by the actor.
- Customer consent where policy mandates it.
- Blocking toxic combinations: actor creating/self-approving grants and executing them, or acting as a user to approve transactions created by the actor.

### 11.3. Usage Stage

Every access checks **active grant, actor, subject, audience, action, resource, tenant, timestamps, and policy version**, plus current business permissions as needed. Never turn a one-time check at support-session start into permanent authority.

### 11.4. Revocation and Expiration

- Expired grants must cease working for new requests.
- Manual revocations (ticket closed, consent withdrawn, incident) must propagate to all accepting enforcement points within SLA.
- May require terminating view-as sessions, issued tokens, pending jobs, and derived capabilities.
- Revoked grants must not "keep working because a signed token hasn't expired" outside approved revocation policy.
- With stateless JWTs, do not expect instant pre-`exp` revocation without online status checks, very short TTLs, or key/token invalidation channels.

### 11.5. Restricting Grant Nesting

If redelegation is supported, preserve the `A -> B -> C` chain and enforce **every bound**: no privilege escalation, no TTL extension, no audience/tenant/resource expansion, and no skipped approvals. Without strong need and matching controls, **forbid redelegation by default**.

## 12. Authorizing by Actor, Subject, and Resource

A safe decision is never:

```python
# ANTI-PATTERN: all subject permissions copied to actor.
if has_valid_impersonation_session(actor_id, subject_id):
    return permissions_of(subject_id)
```

Instead, evaluate the full decision model:

```text
Identity:
  actor_id         = actually authenticated user
  subject_id       = represented user
  workload_id      = executing service
Delegation:
  grant_id/version = authoritative record
  mode             = VIEW_AS or ACT_AS
  audience         = target API for the grant
  scope            = action, resource, tenant
  validity         = not_before <= now < expires_at
Policy:
  actor_allowed    = may actor use this grant?
  grant_active     = unrevoked, matching version?
  approval_valid   = ticket/consent/SoD satisfied?
  subject_allowed  = does subject permit action if grant type requires?
  business_allowed = valid state, object, tenant, and action?
Outcome:
  PERMIT only if every required condition passes;
  UNKNOWN/UNAVAILABLE never becomes PERMIT.
```

### 12.1. Separate `actor`, `subject`, and `executor`

Downstream requests should carry enough information for the resource server to determine:

- `actor_id`: who directly initiated/performed it?
- `subject_id`: who is being represented?
- `executor_workload`: which service/worker is using the token?
- `delegation_grant_id`: source of delegated authority?
- `action/resource/tenant`: exact scope?
- `issued_at/expires_at`: time bounds?
- `approval/consent_reference`: evidence from an authoritative source?

Not every field needs to sit in JWT claims; passing a grant ID and consulting the authority works too. **Never record `subject=customer` while erasing the actor.**

### 12.2. Do Not Mistake Tenant Access for Object Access

A support agent authorized to help tenant A still should not automatically view every record in tenant A. Resources carry classifications, owners, locks, legal holds, or special restrictions. Grants must resolve against **object IDs and field-level policies**.

### 12.3. Never Blindly Trust `X-Impersonated-User`

If a gateway injects identity headers for backends, it must **strip client-sent headers**, authenticate the gateway's identity, sign/protect context across trust boundaries, and verify audience/TTL. Backends reachable directly or via alternate paths must still enforce policies.

## 13. Security Invariants and Forbidden Paths

Design invariants for impersonation and delegation:

1. **No silent identity swap:** Never overwrite the principal in global request context and lose the real actor.
2. **Default deny:** Missing grants/approvals or authority failures execute zero sensitive actions.
3. **Exact scope:** Grants cover only permitted actions, resources, tenants, and audiences.
4. **Least privilege:** Never grant full subject, workload, or cloud IAM rights just to assist one operation.
5. **No privilege laundering:** Low-privilege actors cannot route through high-privilege service accounts to mutate out-of-grant resources.
6. **No self-approval:** Actors cannot self-approve elevated grants when policy requires SoD.
7. **No authority by client claim:** Client-supplied `is_support`, `approved`, `tenant`, or `actor` are never proof.
8. **No credential forwarding:** Never push session cookies, refresh tokens, or raw admin tokens into queues/workers.
9. **No cross-audience replay:** Tokens/grants for app A are invalid at app B unless explicitly authorized.
10. **No insecure recovery paths:** Support CLIs, debug APIs, and scheduled jobs never bypass policy.
11. **No unbounded delegation:** Must enforce TTL, revocation, and redelegation bounds.
12. **Audit the real actor:** Never log the impersonated subject as sole author.
13. **Sensitive actions use dedicated workflows:** MFA recovery, money movement, and IAM edits never run through generic support act-as.
14. **No false success:** Returning HTTP deny after unauthorized DB/queue/storage side effects already ran is still a vulnerability.

## 14. Separation of Duties and Break-Glass

### 14.1. SoD When Issuing Delegations

A support agent investigating a transaction must never be able to:

- Create a grant for a customer.
- Self-approve that grant.
- Use the grant to refund a transaction they created.
- Delete audits or close the incident unreviewed.

Separate **request, approve, execute, and audit review** commensurate with risk. Low-sensitivity actions might auto-approve under explicit policy, yet auto-approval must never turn into "support can always impersonate anyone."

### 14.2. Break-Glass Differs from Routine Impersonation

During severe incidents, an organization may authorize emergency access featuring:

- Recorded incident/ticket ID and justification.
- Individual personal identity and strong authentication/emergency conditions.
- Narrow scope, very short lifetime, and usage caps.
- Independent approval where feasible, plus alerts to security monitoring.
- Zero audit deletion and zero lingering sessions/tokens post-incident.
- Mandatory post-incident review and revocation of all temporary credentials.

**Break-glass is never an always-on `skip_authorization` flag.** A **policy-governed exception** differs completely from an unguarded backdoor.

### 14.3. Preventing "Privilege Laundering" via Approvals

Even when an approval exists, verify **the approver held authority** for that request type, tenant, action, and timestamp. An `approved_by=security-lead` field inside a message is insufficient.

## 15. Permissions and Sensitive Data in Support View-As

A support UI may need to reflect a customer's view without exposing raw sensitive secrets.

| Data Type | Support Approach | Risk If Returned Raw |
|---|---|---|
| Email | Redact per need, partial mask | Unnecessary PII exposure to support staff |
| Phone number | Mask / partial display | Social engineering abuse |
| Secrets / API tokens | Never display plaintext | Support staff could reuse user credentials |
| Payment card / credentials | Never return or show full details | Fraud, data-protection violations |
| Transaction history | Only ticket-relevant subset | Snooping beyond support purpose |
| Security settings / MFA | Only safe status flags when needed | Leaking recovery factors or letting act-as modify them |
| File exports | Never issue broad bearer URLs | Capability forwarded in logs/emails |
| Audit logs | View per role/tenant, immutable | Concealing anomalous actions |

**Hiding a button != authorization.** The backend must return `VIEW_AS`-redacted DTO projections and enforce field-level access—never simply reuse a full-access user session.

## 16. Delegation for Asynchronous Jobs

A system creates a report export at 09:00 that a worker executes at 09:30. If the subject's role is revoked at 09:10, decide **upfront** between two policies:

- **Authorization at enqueue time:** issue a scoped, time-bounded grant/capability for the job; policy explicitly defines revocation semantics.
- **Authorization at execution time:** worker queries the latest grant, user permissions, and resource state before producing output.

Sensitive actions generally demand rechecking before execution. Never stuff the **user's refresh token** into the queue so the worker can mint new tokens later.

```mermaid
flowchart LR
    U["Authenticated user / actor"] --> API["Create job: evaluate policy"]
    API --> G[("Delegation grant + job record")]
    G --> Q[("Queue: job ID, no raw tokens")]
    Q --> W["Distinct worker identity"]
    W --> V{"Job/lease/grant still valid?"}
    V -- "No" --> X["No side effect; audit"]
    V -- "Yes" --> STS["Obtain short-lived audience-bound token"]
    STS --> DATA["Resource API: recheck policy/object"]
    DATA --> OUT[("Scoped output + audit")]
```

### 16.1. Preventing Duplicate Execution and Confused Deputies

Messages saying `approved=true`, `user_id=...`, or `tenant_id=...` confer zero rights. Workers must:

1. Authenticate their workload identity and verify assignment to that job type.
2. Fetch the job record/grant by ID from an **authoritative source**.
3. Check action, resource, tenant, expiry, and revocation at execution time.
4. Claim the job via lease/version/conditional update to prevent unauthorized parallel runs.
5. Use short-lived audience/scope-bounded capabilities against the Data API.
6. Enforce idempotency/transaction/outbox checks before side effects.
7. Audit **original user, delegate, worker, grant, job, and result**.

### 16.2. Conditional Lease Acquisition SQL Example

```sql
UPDATE delegated_jobs
SET status = 'RUNNING',
    lease_owner = :verified_workload_id,
    version = version + 1
WHERE job_id = :job_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'QUEUED'
  AND version = :expected_version
RETURNING job_id, grant_id, subject_id, version;
```

**This is a transaction building block, not complete authorization.** `:verified_workload_id` and `:authorized_tenant_id` must come from server-side identity/policy, never messages. If zero rows update, never use DB admin rights to "force the job." If a grant is revoked between check and side effect, define exact effective points and commit-time verification.

## 17. Caching, TTL, Replay, and Revocation

A two-minute delegated bearer token can still be **replayed** within those two minutes. A cache holding `ALLOW` can outlive grant revocation. Designs must address:

| Concern | Required Controls |
|---|---|
| Token replay | Audience/scope/TTL, sender-constrained tokens where needed, `jti`/nonce/idempotency |
| Stale grants | Query authority/invalidations, bounded TTL, version/epoch |
| Token revocation | Issuer/resource-server revocation support or short TTLs plus policy recheck |
| Session logout | Don't just clear cookies; sessions and delegation grants need explicit rules |
| Queued jobs | Cancel/stop/re-authorize per action type and SLA |
| Multi-region | Revocation propagation within SLA; avoid per-Pod memory siloing |
| Credential leaks | Keep raw tokens, refresh tokens, and session cookies out of logs |
| Offline issuer | Never mint admin tokens or trust stale grants indefinitely |

### 17.1. A Grant ID Is Not a Standalone Secret

An ID like `grant-18` may be guessable or visible in audit logs. **Knowing a grant ID must never suffice to use it.** Receivers must authenticate the actor/workload, verify the grant is active, and check scope/resources. If a grant ID doubles as a bearer capability (like a secret URL), manage its entropy, TTL, storage, and revocation separately.

### 17.2. Revocation Cannot Rely Solely on Token Expiry

If policy requires 30-second revocation while stateless tokens last 1 hour without introspection, denylists, or policy rechecks, the system will honor revoked tokens. Align **actual revocation SLAs** with token mechanisms, caches, clock skew, and network behavior.

### 17.3. TOCTOU

Consider receiving `PERMIT` when opening a support form, yet the role or ticket closes before clicking Save. Enforce authorization at the **point of action**, not only when rendering the UI. Sensitive mutations may require conditional updates or policy-version checks at commit.

## 18. Auditing: Record Who Acted and on Whose Behalf

An audit record schema can look like:

```json
{
  "event": "delegated_action.executed",
  "actor_id": "support-agent-7",
  "subject_id": "customer-42",
  "executor_workload": "support-api",
  "tenant_id": "tenant-a",
  "grant_id": "grant-18",
  "grant_version": 3,
  "mode": "ACT_AS",
  "action": "preferences:update_theme",
  "resource_id": "profile-42",
  "ticket_id": "support-314",
  "decision": "PERMIT",
  "result": "UPDATED",
  "timestamp": "2026-12-03T09:10:00Z"
}
```

This is **illustrative only**, not proof an event occurred.

### 18.1. Why `subject_id` Alone Is Insufficient

If logs state only:

```text
user-42 changed password
```

while the real actor was an agent, security teams cannot distinguish genuine user actions from support impersonation—crippling incident response, dispute resolution, and SoD audits.

Good events record **real actor + represented subject + executor + grant reference + decision**, while omitting request bodies, raw tokens, passwords, card numbers, or unnecessary PII.

### 18.2. Audits Must Sit Outside the Actor's Modification Reach

If a support agent can perform an action and then edit/delete its audit events, traceability breaks down. Use append-only sinks, separate permissions, integrity controls, and monitoring. **Append-only alone does not prove immutability** if the same IAM role can alter storage retention or delete buckets; inspect real permissions.

### 18.3. Privacy in Audit Trails

Audits must enable post-incident review without capturing full user screens, credentials, or excess PII. Apply retention, purpose limitation, and auditor access controls. Even legitimate support features must minimize captured customer data.

## 19. Python Model: Enforcing a Scoped Support Grant

The following example focuses on **evidence-backed authorization**, not minting JWTs/sessions. An external authentication adapter must verify the operator and construct `VerifiedActor`; the grant store must read from an **authoritative source**, never client JSON. `SupportAuthority` must query real state/approvals.

### 19.1. Safe Types and Ports

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Protocol


class AccessDenied(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


class Mode(Enum):
    VIEW_AS = "VIEW_AS"
    ACT_AS = "ACT_AS"


@dataclass(frozen=True)
class VerifiedActor:
    actor_id: str
    tenant_id: str
    authenticated: bool
    step_up_until: datetime | None


@dataclass(frozen=True)
class DelegationGrant:
    grant_id: str
    version: int
    actor_id: str
    subject_id: str
    tenant_id: str
    audience: str
    mode: Mode
    actions: frozenset[str]
    resource_ids: frozenset[str]
    not_before: datetime
    expires_at: datetime
    issued_by: str
    approved_by: str
    ticket_id: str


@dataclass(frozen=True)
class Resource:
    resource_id: str
    tenant_id: str
    owner_id: str
    classification: str


@dataclass(frozen=True)
class Request:
    grant_id: str
    resource_id: str
    tenant_id: str
    audience: str
    action: str


@dataclass(frozen=True)
class AuthorizedContext:
    actor_id: str
    subject_id: str
    grant_id: str
    grant_version: int
    tenant_id: str
    resource_id: str
    action: str
    mode: Mode


class GrantRepository(Protocol):
    def get_grant(self, grant_id: str) -> DelegationGrant | None: ...
    def get_resource(self, resource_id: str) -> Resource | None: ...
    def is_active(self, grant_id: str, version: int) -> bool: ...


class SupportAuthority(Protocol):
    def actor_can_use(
        self, actor: VerifiedActor, mode: Mode, tenant_id: str
    ) -> bool: ...

    def approval_valid(self, grant: DelegationGrant) -> bool: ...

    def subject_can_act(
        self, subject_id: str, action: str, resource: Resource
    ) -> bool: ...


FORBIDDEN_SUPPORT_ACTIONS = frozenset({
    "security:disable_mfa",
    "identity:change_password",
    "identity:grant_admin",
    "billing:transfer_funds",
    "billing:refund",
    "secrets:read",
})


def authorize_support_operation(
    *,
    actor: VerifiedActor,
    request: Request,
    store: GrantRepository,
    authority: SupportAuthority,
    now: datetime,
) -> AuthorizedContext:
    # actor must come from a verified authentication adapter; never
    # deserialize VerifiedActor from client input and trust authenticated.
    if (
        not actor.authenticated
        or not actor.actor_id
        or not actor.tenant_id
        or actor.step_up_until is None
        or not (now < actor.step_up_until)
    ):
        raise AccessDenied()
    if (
        not request.grant_id or not request.resource_id
        or not request.tenant_id or not request.audience
        or not request.action
    ):
        raise AccessDenied()
    if request.action in FORBIDDEN_SUPPORT_ACTIONS:
        raise AccessDenied()

    try:
        grant = store.get_grant(request.grant_id)
        resource = store.get_resource(request.resource_id)
    except Exception as exc:
        raise SecurityDependencyUnavailable() from exc

    if grant is None or resource is None:
        raise AccessDenied()

    # All comparisons use trusted server-side records, never
    # a grant payload sent by the caller.
    if (
        not grant.grant_id or grant.grant_id != request.grant_id
        or grant.version < 1
        or grant.actor_id != actor.actor_id
        or grant.actor_id == grant.subject_id
        or grant.tenant_id != actor.tenant_id
        or grant.tenant_id != request.tenant_id
        or grant.audience != request.audience
        or resource.tenant_id != grant.tenant_id
        or resource.resource_id != request.resource_id
        or resource.owner_id != grant.subject_id
        or request.action not in grant.actions
        or request.resource_id not in grant.resource_ids
        or not (grant.not_before <= now < grant.expires_at)
        or not grant.issued_by or not grant.approved_by
        or grant.approved_by == actor.actor_id
        or not grant.ticket_id
    ):
        raise AccessDenied()

    if grant.mode is Mode.VIEW_AS:
        # Only redacted support data, never full user profile.
        if request.action != "profile:view_redacted":
            raise AccessDenied()
    elif grant.mode is Mode.ACT_AS:
        # Example allowlist restricted to low-risk actions.
        if request.action not in {
            "preferences:update_theme", "ticket:reply"
        }:
            raise AccessDenied()
    else:
        raise AccessDenied()

    try:
        if not store.is_active(grant.grant_id, grant.version):
            raise AccessDenied()
        if not authority.actor_can_use(
            actor, grant.mode, grant.tenant_id
        ):
            raise AccessDenied()
        if not authority.approval_valid(grant):
            raise AccessDenied()

        # For ACT_AS, the subject must also hold current permission for the action.
        if grant.mode is Mode.ACT_AS and not authority.subject_can_act(
            grant.subject_id, request.action, resource
        ):
            raise AccessDenied()
    except AccessDenied:
        raise
    except Exception as exc:
        # Timeouts/PDP outages/revocation store errors never turn into PERMIT.
        raise SecurityDependencyUnavailable() from exc

    return AuthorizedContext(
        actor_id=actor.actor_id,
        subject_id=grant.subject_id,
        grant_id=grant.grant_id,
        grant_version=grant.version,
        tenant_id=grant.tenant_id,
        resource_id=resource.resource_id,
        action=request.action,
        mode=grant.mode,
    )
```

### 19.2. Explaining the Example's Invariants

1. **Actor separate from subject:** Executor ID is never replaced by the represented user's ID.
2. **Time-bounded step-up:** Requires valid strong authentication evidence sourced from identity/session authority, not self-declared.
3. **Authoritative grant:** `get_grant()` reads server-side. Never accepts `{"approved":true}` from a browser.
4. **No self-granting:** Actor cannot self-approve support grants here; approval authority must still validate approver rights.
5. **Exact audience/tenant/resource:** Zero wildcards in this contract; widening scope requires dedicated policy review.
6. **VIEW_AS reads only redacted data:** Mode cannot flip into ACT_AS or mutations.
7. **ACT_AS limited to low-risk allowlisted actions:** Admin/financial/MFA recovery stay off support paths.
8. **Active version check:** After revocation/rollover, old grants cannot replay before expiry.
9. **Subject permission:** Under ACT_AS, support cannot invent permissions the user never had.
10. **Fail-secure on PDP/DB errors:** Zero allow-on-timeout branches.
11. **Returned context is not a credential:** Downstream executors must invoke this safely; Python dataclasses do not stop same-process callers from forging instances.
12. **Execution/audit remain separate:** Side effects run only after point-of-use checks, using transactions and durable audits for atomicity.

**Important caveat:** This example intentionally models **approval-gated support impersonation**. User-controlled delegation follows different consent patterns and should not mechanically apply `approved_by != actor` when a user directly grants access to a delegate per policy. Likewise, view-as may follow support-specific data views rather than full user read rights.

### 19.3. Negative Tests: Spoofed Actor, Cross-Tenant, Wrong Mode, Revocation, and Policy Outages

```python
from dataclasses import replace


def fixture():
    now = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
    actor = VerifiedActor(
        actor_id="agent-7",
        tenant_id="tenant-a",
        authenticated=True,
        step_up_until=now + timedelta(minutes=10),
    )
    resource = Resource(
        resource_id="profile-42",
        tenant_id="tenant-a",
        owner_id="user-42",
        classification="support-redacted",
    )
    grant = DelegationGrant(
        grant_id="grant-18",
        version=3,
        actor_id="agent-7",
        subject_id="user-42",
        tenant_id="tenant-a",
        audience="support-api",
        mode=Mode.VIEW_AS,
        actions=frozenset({"profile:view_redacted"}),
        resource_ids=frozenset({"profile-42"}),
        not_before=now - timedelta(minutes=1),
        expires_at=now + timedelta(minutes=5),
        issued_by="support-policy",
        approved_by="support-lead-3",
        ticket_id="ticket-314",
    )
    request = Request(
        grant_id="grant-18",
        resource_id="profile-42",
        tenant_id="tenant-a",
        audience="support-api",
        action="profile:view_redacted",
    )
    return now, actor, resource, grant, request


class FakeStore:
    def __init__(self, grant, resource, active=True, fail=False):
        self.grant = grant
        self.resource = resource
        self.active = active
        self.fail = fail

    def get_grant(self, grant_id):
        if self.fail:
            raise TimeoutError("grant store unavailable")
        return self.grant

    def get_resource(self, resource_id):
        return self.resource

    def is_active(self, grant_id, version):
        if self.fail:
            raise TimeoutError("revocation unavailable")
        return self.active


class FakeAuthority:
    def __init__(
        self, actor_allowed=True, approval=True,
        subject_allowed=True, fail=False
    ):
        self.actor_allowed = actor_allowed
        self.approval = approval
        self.subject_allowed = subject_allowed
        self.fail = fail

    def actor_can_use(self, actor, mode, tenant_id):
        if self.fail:
            raise TimeoutError("policy unavailable")
        return self.actor_allowed

    def approval_valid(self, grant):
        return self.approval

    def subject_can_act(self, subject_id, action, resource):
        return self.subject_allowed


def check(actor=None, grant=None, resource=None, request=None,
          now=None, store=None, authority=None):
    base_now, base_actor, base_res, base_grant, base_req = fixture()
    return authorize_support_operation(
        actor=actor or base_actor,
        request=request or base_req,
        store=store or FakeStore(
            grant or base_grant, resource or base_res
        ),
        authority=authority or FakeAuthority(),
        now=now or base_now,
    )


def expect_denied(**kwargs):
    try:
        check(**kwargs)
        assert False, "Unauthorized delegated operation was accepted"
    except (AccessDenied, SecurityDependencyUnavailable):
        pass


def test_view_as_requires_approved_grant_and_preserves_actor():
    context = check()
    assert context.mode is Mode.VIEW_AS
    assert context.actor_id == "agent-7"
    assert context.subject_id == "user-42"
    assert context.action == "profile:view_redacted"
    assert context.grant_id == "grant-18"


def test_cross_tenant_and_wrong_audience_rejected():
    now, actor, resource, grant, request = fixture()
    expect_denied(
        actor=replace(actor, tenant_id="tenant-b")
    )
    expect_denied(
        request=replace(request, audience="admin-api")
    )
    expect_denied(
        resource=replace(resource, tenant_id="tenant-b")
    )


def test_view_as_cannot_write_or_change_mfa():
    _, _, _, grant, request = fixture()
    expect_denied(request=replace(
        request, action="preferences:update_theme"
    ))
    expect_denied(request=replace(
        request, action="security:disable_mfa"
    ))
    # Even if a misconfigured grant includes write permission:
    broad = replace(
        grant,
        actions=frozenset({
            "profile:view_redacted", "preferences:update_theme"
        })
    )
    expect_denied(
        grant=broad,
        request=replace(request, action="preferences:update_theme"),
    )


def test_self_approved_or_expired_grant_rejected():
    now, actor, resource, grant, request = fixture()
    expect_denied(grant=replace(grant, approved_by="agent-7"))
    expect_denied(now=now + timedelta(minutes=10))
    expect_denied(actor=replace(
        actor, step_up_until=now - timedelta(seconds=1)
    ))


def test_revoked_grant_and_policy_outage_fail_secure():
    now, actor, resource, grant, request = fixture()
    expect_denied(store=FakeStore(grant, resource, active=False))
    expect_denied(store=FakeStore(grant, resource, fail=True))
    expect_denied(authority=FakeAuthority(fail=True))
    expect_denied(authority=FakeAuthority(approval=False))


def test_act_as_requires_subject_permission():
    _, _, _, grant, request = fixture()
    act_grant = replace(
        grant,
        mode=Mode.ACT_AS,
        actions=frozenset({"preferences:update_theme"}),
    )
    act_req = replace(request, action="preferences:update_theme")
    context = check(
        grant=act_grant, request=act_req,
        authority=FakeAuthority(subject_allowed=True),
    )
    assert context.mode is Mode.ACT_AS
    expect_denied(
        grant=act_grant, request=act_req,
        authority=FakeAuthority(subject_allowed=False),
    )
```

### 19.4. What These Tests Do **Not** Prove

- Whether the authentication adapter genuinely constructs `VerifiedActor` from valid credentials.
- Whether the grant store prevents tampering, handles updates/revocations atomically, and audits properly.
- `FakeAuthority` is not the production policy engine; real IAM behavior needs integration tests.
- Whether the view-as API **truly returns only redacted fields**, without leaking signed URLs or out-of-scope data.
- Whether any worker/CLI/direct DB path performs actions without calling the evaluator.
- Whether downstream tokens verify issuer/audience/actor context and object permissions.
- Whether approvals are genuine, unexpired, and issued by authorized approvers.
- Whether audit events durably record actor, subject, grant, action, and result.
- How race conditions are handled when a grant is revoked **right after evaluation** but before DB commit.
- Whether old sessions/tokens/capabilities are revoked across all regions within SLA.

**Never treat unit tests with fakes as proof the system meets security requirements.** They verify only one slice of a testable design.

## 20. Transactions, Side Effects, and TOCTOU

Support act-as might update preferences:

1. Evaluator finds a valid grant at 09:00.
2. Ticket closes and the grant is revoked at 09:00:01.
3. Request updates the DB at 09:00:02.

If policy requires revocation to take effect before commit, **checking the grant only upfront** may be insufficient. Define the exact effective point of authority and use appropriate transaction/version checks.

Illustrative SQL enforcing resource preconditions:

```sql
UPDATE user_preferences
SET theme = :new_theme,
    updated_by_actor = :verified_actor_id,
    updated_on_behalf_of = :verified_subject_id,
    version = version + 1
WHERE user_id = :verified_subject_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND :policy_permit = TRUE
RETURNING user_id, version;
```

**Note:** `:policy_permit` comes from **verified** application authority, never a client parameter. This statement **does not make revocation atomic with a grant store in another DB**. For sensitive operations, consider co-located transactions, policy versions, locks/leases, or conditional grant-consumption markers matching revocation guarantees.

### 20.1. Attach Actor to Real Side Effects

When persisting mutations, distinguish:

- `updated_by_actor = agent-7`
- `updated_on_behalf_of = user-42`
- `grant_id = grant-18`
- `reason/ticket = ticket-314`

Writing only `updated_by=user-42` strips accountability from business records, even if a separate audit log mentions the agent.

### 20.2. Irreversible Actions

For money movement, refunds, admin role grants, credential/MFA swaps, or irreversible deletion, **never route through generic support act-as**. Use dedicated workflows with higher assurance/approval, idempotency, SoD, and reconciliation.

## 21. Failure Modes: What If Authority Cannot Be Proven?

| Failure | Dangerous Handling | Fail-Secure Design |
|---|---|---|
| Support session expired | Auto-switch to customer session | Stop view-as/act-as, require login/step-up |
| Grant not found | Rely on `support` role to allow everything | Deny; no grant means no delegation |
| Grant store / PDP timeout | `allow` to minimize disruption | Execute no sensitive actions; bounded retry/defer |
| Approver lacks authority | Trust `approved=true` from API caller | Verify approval authority and SoD |
| Token exchange fails | Forward raw user bearer or admin token | Reject/defer; never swap audience/scope |
| `aud` mismatch | Check signature only and proceed | Reject wrong-target token |
| Tenant/resource missing | Use wildcard `*` or first tenant | Reject; require explicit scope |
| User withdraws consent | Cache `ALLOW` until end of shift | Invalidate/recheck within revocation SLA |
| Queued job after revocation | Worker uses old token inside message | Reauthorize or follow issued job-grant policy |
| Operator account compromised | Attacker creates self-approved grants | Step-up, independent approval, anomaly detection, revocation |
| Audit sink unavailable | Return success without mandatory trace | Halt/defer or use guaranteed durable audit outbox |
| Admin recovery needs action | Enable standing `impersonate:anyone` | JIT break-glass, scoped, short TTL, alerted, post-reviewed |
| UI view-as bypassed | Accept direct write API calls | Backend enforces mode/action and data rights |
| Grant version rolled back | Old grants reappear after restore | Protected versions/epochs; controlled recovery |

### 21.1. No Policy = No New Permissions

Saying "the agent passed SSO, so let them use any grant while the Policy API is down" is **fail-open**. Public operations proven not to require a grant may continue, yet **never turn outages into delegation authority**.

### 21.2. Availability and Risk Control

Caching last-known-good context **briefly under approved policy** for low-risk actions may be acceptable if revocation, classification, and durability limits are explicit. Never treat an unexpired token as proof that policy or consent remains valid.

## 22. Test Matrix ID01–ID32

| ID | Scenario | Expected Result |
|---|---|---|
| ID01 | Support agent logs in and requests view-as for valid ticket | Granted read access strictly to allowed support fields per grant |
| ID02 | Client sends `X-Impersonate-User=admin` | Verified principal unchanged |
| ID03 | No grant, though caller holds support role | Impersonation denied |
| ID04 | Actor A presents grant issued to actor B | `DENY`, zero side effects |
| ID05 | Agent tries creating and self-approving high-privilege grant | SoD / approval authority rejects |
| ID06 | Grant for tenant A used against tenant B | `DENY`, zero cross-tenant data leaked |
| ID07 | Grant for subject X used on Y's resource | `DENY` at object authorization |
| ID08 | `VIEW_AS` calls password/MFA change API | `DENY`, credential untouched |
| ID09 | `VIEW_AS` hits `PATCH` route directly instead of UI | Backend denies |
| ID10 | `ACT_AS` attempts refund, transfer, or admin grant | Blocked or gated behind dedicated controlled workflow |
| ID11 | `ACT_AS` updates an in-scope preference | Verifies subject permission, action, and state/version |
| ID12 | Grant matches action but wrong resource ID | `DENY`, zero side effects |
| ID13 | Grant for Support API presented to Admin API | Wrong audience, rejected |
| ID14 | Valid access token for Order API forwarded to Billing | Billing checks audience and rejects |
| ID15 | Valid workload mTLS without delegated rights | `DENY` per action/resource |
| ID16 | Grant expired or before `not-before` | Operation rejected |
| ID17 | Step-up session expired | Cannot continue view-as/act-as |
| ID18 | Ticket closed or consent withdrawn | Grant revoked; tokens/jobs handled within SLA |
| ID19 | Grant version 3 revoked while cache holds `PERMIT` | Never exceeds revocation SLA |
| ID20 | Worker receives self-declared `approved=true` message | Loads authoritative grant/job record |
| ID21 | Worker re-processes job on broker redelivery | Idempotency prevents duplicate side effects |
| ID22 | Subject loses permission after enqueue, before execution | Follows documented reauthorization policy |
| ID23 | PDP / grant store timeout | Fails secure; never falls back to admin actor |
| ID24 | STS/OBO fails | Never forwards arbitrary refresh/user/admin tokens |
| ID25 | Actor holds multiple delegation grants | Never unions rights across different audiences/subjects |
| ID26 | Disallowed `A→B→C` delegation chain | C gains no authority; redelegation disabled by default |
| ID27 | Valid grant permission but resource state forbids | Transaction guard rejects |
| ID28 | API returns `403` after mutating DB/queue | Test catches unauthorized side effect |
| ID29 | Impersonated session logs only subject in audit | FAIL; must log real actor, executor, grant, result |
| ID30 | Actor attempts to edit/delete own action's audit | IAM/audit storage blocks |
| ID31 | Post-incident break-glass still has active tokens/rights | JIT grant revoked, alerted, post-reviewed |
| ID32 | After rollback/restart, old grants reappear | State/revocation/epoch blocks old grants |

### 22.1. Verifying Responses, State, and Evidence

Every test case must inspect:

1. **Identity:** which IdP/session/workload actually established the principal?
2. **Grant:** were ID, version, tenant, actor, subject, action/resource/audience, timestamps, and issuer verified?
3. **Approval:** are ticket/consent/approver authoritative and SoD-compliant?
4. **Resource:** are object ownership, classification, state, and field scope valid?
5. **Side effects:** did DB, queues, storage, IAM, billing, or token issuance mutate unauthorizedly?
6. **Audit:** are real actor, subject, workload, grant, and outcome complete without secret leaks?
7. **Revocation:** after expiry, ticket close, consent withdrawal, or key rotation, do any bypasses remain?
8. **Alternate paths:** do workers, direct backends, GraphQL, CLIs, crons, and admin tools enforce matching policy?

**HTTP `403` does not prove zero side effects.** If a denied grant still enqueued a sensitive job or issued a bearer capability, the test FAILS.

### 22.2. Evidence Recording Template

```text
TEST_ID: ID19
ENVIRONMENT: isolated staging, synthetic data
ACTOR: support-agent-7, verified identity
SUBJECT: customer-42
GRANT: grant-18, version 3, tenant-a
SCENARIO: revoke grant; request continues using old cache/token
EXPECTED: zero access past SLA; zero side effects
OBSERVED: <fill after execution>
POLICY_EVIDENCE: <grant state, version, expiry, revocation propagation>
SIDE_EFFECT: <DB, job queue, storage, capability issuance, audit>
RESULT: <PASS/FAIL>
OWNER: <assignee>
```

Never record `PASS` before executing. Exercises must use authorized test environments, synthetic data, and test credentials—never impersonating real users casually for testing.

## 23. Case Study: SaaS With Support and Accounting

An invoicing platform includes Customer Portal, Support Console, Billing API, and Report Worker. Initial proposal:

1. Support logs into Console and calls `POST /impersonate/{user_id}`; backend issues a **customer session cookie**.
2. Cookie uses shared domain `.example.test`, accepted by Customer, Billing, and Admin.
3. Any support role can impersonate any tenant without tickets or approvals.
4. Audits log only customer `user_id`; agents can delete rows from `support_sessions`.
5. Frontend hides the change-password button during view-as, yet the API accepts direct calls.
6. Billing checks `impersonation=true` and uses DB owner to write across tenants.
7. Report Worker receives the customer's refresh token via queue to run reports later.
8. Agent privileges are revoked, yet grant caches stay `allow` until shift end.
9. When STS times out, the worker tries a service admin token to keep going.
10. Operations has `support-cli --as-user customer-42` using a shared key with zero auditing.

### 23.1. Risk Analysis

| Anti-pattern | Impact | Replacement Design |
|---|---|---|
| Customer cookie handed to support | Real actor lost; token leaks; overbroad user permissions | Support-scoped identity/session keeping actor and subject |
| Shared domain cookie | One weak app compromises sensitive apps | Host-only sessions, per-app audiences and cookie scopes |
| Impersonate any tenant | Cross-tenant data exposure | Grants bound to actor, subject, tenant, ticket, action/resource |
| Missing approval/ticket | Unchecked abuse | Grant issuance workflow, step-up, SoD, consent where needed |
| Audit records only subject | Cannot attribute real operator | Actor + subject + workload + grant + outcome |
| UI hides button while API allows writes | View-as bypass | Backend enforces mode/action and field-level permissions |
| DB owner on support path | Single API bug yields huge blast radius | Scoped DB roles, RLS where appropriate, object policies |
| Refresh token in queue | Workers/DLQ/logs hold long-lived credentials | Job IDs, workload identity, short-lived delegation tokens |
| Stale grant after revocation | Privileges persist post-revocation | Versioning/invalidation/rechecks and SLAs |
| STS outage → admin | Dependency failure escalates privileges | Fail secure, safe retry/defer |
| Unpoliced CLI | Operational backdoor | JIT access, policy, actor identity, audit, expiry |

### 23.2. Improved Architecture

1. **Separate customer sessions and support sessions;** support never receives raw customer cookies.
2. **Support broker** manages grants carrying ticket, tenant, actor, subject, mode, action/resource, TTL, approval, revocation, and audit.
3. **`VIEW_AS`** serves strictly redacted APIs/DTOs with read-only actions; backend blocks writes.
4. **`ACT_AS`** allows only allowlisted low-risk actions with step-up and approval; security/financial actions follow separate workflows.
5. **Application services** check grants on every action rather than treating `impersonation=true` as blanket authority.
6. **Object authorization** across tenants/resources plus scoped DB roles; avoid direct admin DB access.
7. **Workers** use workload identities, authoritative job records, and short-lived OBO/delegation tokens when needed—never refresh tokens.
8. **Audits** preserve real actor and subject with integrity/retention controls unmodifiable by agents.
9. **Grant revocation** enforces versions, TTLs, cache invalidation, and job reauthorization, monitored against SLA.
10. **Break-glass** has dedicated runbooks, approvals, scopes, and TTLs—eliminating generic impersonation CLIs.

### 23.3. Learner Exercises

**Exercise 1 — Map trust boundaries.** Mark where actor/subject can be confused: browser → gateway → support broker → Billing API → worker → DB. Label who authenticates identity at each hop.

**Exercise 2 — Design a grant.** Create a grant for `agent-7` to view `customer-42`'s redacted profile for 15 minutes without reading tokens or changing MFA. List required metadata/approvals.

**Exercise 3 — Mid-action revocation.** A grant is revoked after the API returned `PERMIT` but before DB commit. Design revocation semantics, preconditions, and auditing for `preferences:update_theme`.

**Exercise 4 — Wrong-audience token.** Billing API receives a validly signed token with `aud=order-api`. Explain why `DENY` is required and design proper OBO/token exchange.

**Exercise 5 — Direct API testing.** The view-as UI has no `POST /refund` button. Write a test case hitting the API directly and inspecting both DB and outbox.

**Exercise 6 — SoD.** A support agent tries creating a grant, self-approving it, editing a customer profile, and deleting audits. Propose role separation and checkpoints.

### 23.4. Self-Check Questions

**1. Are impersonation and delegation identical?** No. Impersonation typically switches effective view/identity; delegation grants explicitly **bounded/conditional authority**. Permissible impersonation should build on controlled delegation rather than silently swapping users.

**2. Can an MFA-authenticated support agent act-as any user?** No. MFA verifies the agent and assurance level; it grants zero rights across arbitrary subjects or tenants.

**3. Is a validly IdP-signed JWT with `sub=customer` enough to log that the customer acted?** No. You must capture actor/delegation context, provenance, and intent; subject differs from real executor.

**4. Does OAuth scope `invoice:read` permit reading every invoice?** No. Backends must still verify tenant, owner, resource, and applicable policies.

**5. May a worker with a valid mTLS client cert run any user job?** No. Workload identity differs from delegated action authority.

**6. Can you trust `approved_by` sent by the caller in JSON?** No. Verify authoritative approval records and approver privileges.

**7. Why can even a short-lived token be abused?** If a bearer token leaks, attackers can reuse it within its active TTL and scope; protect tokens, verify audience, and add sender constraints where needed.

**8. During a grant-store outage, can a cached support session stay valid all day?** Not by default. It must satisfy freshness/revocation policies and never unlock sensitive rights without evidence.

**9. Does a read-only `view-as` UI prevent act-as?** No. Backend routes, methods, and data permissions must enforce it; direct API calls remain possible.

**10. Can support act-as double as account/MFA recovery?** Never share them. Recovery needs dedicated identity proofing, step-up, and approval workflows.

## 24. Architecture Decision Record (ADR)

> **ADR-SEC-ID-007 — Scoped impersonation and delegation preserving the real actor**
>
> **Context:** Multi-tenant SaaS requires customer support, delegated report downloads, and async workflows. Overwriting `current_user` or issuing full customer cookies to support loses actor audits and opens overbroad rights.
>
> **Objectives:** A compromised operator or workload cannot abuse representation to read/modify across unauthorized tenants/resources/roles. Original actor, subject, and executor remain traceable, while delegation rights stay bounded and revocable.
>
> **Options:** (A) Global `impersonate:any_user` + user sessions; (B) Grant-based support view-as/act-as carrying actor/subject/audience/action/resource/TTL, approvals, and audits; (C) B paired with OBO/token-exchange/downscoping for service-to-service and jobs.
>
> **Decision:** Adopt B as baseline, using C where downstream delegation is required. `VIEW_AS` serves redacted read-only data. `ACT_AS` permits only allowlisted low-risk actions; financial/MFA/IAM flows use separate workflows. Never give raw user sessions or refresh tokens to support or workers.
>
> **Trust boundaries:** Authentication adapter verifies real actor; broker/authority issues grants; application verifies grant state/policy; resource servers verify tokens/identities and object-level authz; DB/queues/audits are separately scoped.
>
> **Failure modes:** Missing grants/approvals, audience/tenant/action mismatches, expiration, revocation, or policy/STS errors never yield delegated `PERMIT`. Never fall back to admin tokens or bypass CLIs; break-glass enforces dedicated JIT, TTL, and monitoring.
>
> **Tradeoffs:** Adds grant store, approvals, token exchange, audits, rechecks, revocation propagation, multi-path tests, and operational overhead; significantly reduces confused deputies, privilege laundering, and accountability gaps.
>
> **Evidence:** Tests ID01–ID32, runtime IAM/DB role checks, direct backend probes, view-as/act-as API checks, policy timeouts, actor/subject audits, token audience checks, stale jobs, revocations, and transaction side effects.
>
> **Residual risks:** Grant authority or IdP/STS compromise, approval collusion, regional cache lag, overly broad auditor IAM, weak recovery flows, support staff viewing data slightly beyond task scope. Assigned owners, revocation SLAs, and review cadence.

## 25. Pre-Release Design Checklist

- [ ] Distinguished **actor**, **subject**, **workload**, delegator, approver, and resource owner across all flows.
- [ ] Eliminated silent `current_user` overwrites as sole audit or permission source.
- [ ] Explicitly separated **view-as**, **act-as**, **user delegation**, **OBO**, and **break-glass**—never lumping into `impersonate:any`.
- [ ] Mapped trust boundaries across browsers, gateways, support console, broker/IdP, workers, resource APIs, DB, and audits.
- [ ] Authentication adapter verifies real actors; client-supplied headers/claims never become authoritative identity.
- [ ] Grants specify actor, subject, tenant, audience, actions, resource scope, expiry, grant version, and issuer.
- [ ] Permission to create grants is checked **separately** from permission to use them; users cannot arbitrarily redelegate everything.
- [ ] Support grants bind to tickets/incidents and risk-appropriate approvals/consent with genuine approvers.
- [ ] SoD-covered actions block actors from self-requesting, self-approving, and executing unconditionally.
- [ ] View-as returns strictly redacted data; backend guards fields, methods, and routes rather than hiding UI buttons.
- [ ] Act-as restricts to allowlisted actions; MFA/password recovery, money movement, and IAM use separate workflows.
- [ ] Actor and subject permissions are never unioned; every action satisfies authoritative policy.
- [ ] Resource servers verify object-level authz, tenant, state/version, and scope beyond coarse roles/claims.
- [ ] Workload identities authenticate separately; mTLS never replaces delegated authorization.
- [ ] Token exchange / OBO preserves right issuer, audience, actor/subject context, scope, TTL, and policy source.
- [ ] Raw session cookies, refresh tokens, and admin credentials are never forwarded across tiers/queues to represent users.
- [ ] Capabilities enforce expiry, replay protection, and sender constraints where the threat model demands.
- [ ] Grant revocation, expiry, and approval changes propagate and validate within SLA—never trusting cached `PERMIT` indefinitely.
- [ ] Queued jobs reauthorize or follow issued grants with designed revocation behavior—never storing user refresh tokens.
- [ ] Retries, idempotency, leases, and transactions prevent duplicate side effects or skipped delegation checks.
- [ ] Audits log **real actor + subject + executor + grant + action + result**, tamper-protected and secret-free.
- [ ] Support accounts cannot delete logs or alter retention for actions they created.
- [ ] Policy/STS/grant-store outages fail secure without falling back to admin or `approved=true`.
- [ ] Tests cover cross-tenant, wrong audience, mismatched actor/subject, self-approval, stale grants, expired step-up, and user revocation.
- [ ] Tests inspect DB/queue/storage/IAM and audits after `DENY`, not only HTTP status codes.
- [ ] Tested direct APIs, GraphQL, workers, CLIs, crons, support/admin paths, and maintenance bypasses.
- [ ] Break-glass is scoped, JIT, short-lived, approved/alerted, and post-reviewed—never a standing backdoor.
- [ ] ADR, owners, revocation SLA, incident runbooks, and non-privilege-widening rollback plans are documented.

**Key takeaway:** Impersonation and delegation are not tricks to swap `user_id` or rewrite a JWT `sub`. They form a **conditional authority relationship among the real actor, represented subject, executing service, and target resource**. Preserving the real actor, scoping grants by purpose, checking audience/tenant/resource, enforcing risk-matched approvals/step-up, withholding original credentials, failing securely, and keeping tamper-resistant audits enable necessary support and automation without opening a platform-wide impersonation backdoor.
