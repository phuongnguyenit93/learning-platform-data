# Delegate Identity: Identifying the Delegated Party in an Authorization System

## Learning Objectives

In an educational platform, instructor An teaches `course-42` and may need teaching assistant Binh to **review submissions** on her behalf for one week. Binh does not need and should not log in using An's account. Instead, the system records **Binh as the actual actor** (*delegatee/acting principal*), **An as the party transferring partial authority** (*delegator*), and **the delegated authority as applying strictly to a defined action, resource, tenant, and time window**.

**Delegate identity** is how the system identifies and verifies **who is acting in the capacity of the delegated recipient**, **on whose behalf** that action occurs, and which authority source proves the delegation. It is not a flag `isDelegate=true`, not borrowing a password, and not turning user Binh into An across every part of the application.

This lesson belongs to the **Delegation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It combines the **subject–action–resource–context** model, distinguishing authentication from authorization decisions, RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy administration, auditing, and access vulnerability testing.

After this lesson, you will be able to:

1. Distinguish **delegator**, **delegatee**, **actual actor**, **on-behalf-of subject**, **issuer**, and **workload identity**.
2. Explain why **authenticating the delegatee** and **verifying the delegation relationship** are two distinct requirements.
3. Model the delegated recipient's identity via a **grant** carrying action/resource/tenant/time scope, status, and trusted provenance.
4. Distinguish **delegation**, **impersonation**, **role assignment**, **service account**, and **capability**.
5. Design policies checking **grantor, grantee, and delegable authority**, combining RBAC/ABAC/ReBAC.
6. Preserve the true actor across REST, GraphQL, workers, and audits, preventing header/token spoofing and **confused deputy**.
7. Write TypeScript/SQL examples and a test matrix for identity spoofing, cross-tenant access, privilege escalation, revocation, and TOCTOU.

## 1. Who Is Who in a Delegated Transaction?

Consider the scenario:

```text
Instructor An:    in charge of course-42, holds course:review_submission
TA Binh:          active member of tenant-A, lacks direct review permission
Delegation G-77:  An lets Binh review submissions of course-42
                  from 01/12 to 08/12, cannot finalize grades
Actual request:   Binh logs in and requests reviewing submission-19
```

Identities to distinguish:

| Concept | In Example | Security Role |
| --- | --- | --- |
| **Delegator** | An | Principal holding source authority and permitted to delegate appropriately |
| **Delegatee** | Binh | Principal granted **a bounded set of actions** |
| **Actual actor / authenticated caller** | Binh | Party actually sending the request; must be verified by authentication |
| **Authority source / on-behalf-of** | An via G-77 | Authority source Binh is using for the specific action |
| **Grant issuer** | An or controlled delegation service | Who creates/attests the valid grant |
| **Target resource** | Submission-19 of course-42, tenant-A | Mandatory scope to verify |
| **Workload identity** | Potentially a worker for async processing | Technical execution service, never implicitly An or Binh |

A delegated request may need to record **two or three identities**:

```text
actualActor = user:Binh
delegatedAuthorityFrom = user:An
grantId = G-77
workload = none  // If Binh calls the API directly

effective permission:
  the portion of An's authority still valid,
  granted via G-77 to Binh,
  within platform policy limits.
```

Never log `actorId=An` and obscure Binh. When policy distinguishes **acting on behalf** from **acting directly**, both must be known to evaluate decisions, detect abuse, and audit accurately.

### Delegate Identity Is Not a New Username for the Delegator

When Binh operates, the authenticated identity **remains Binh**. Authority may originate from An, yet it does not turn Binh into the owner of An's account. The system must never:

- Log Binh's actions as though An acted personally.
- Allow Binh to read An's personal profile, tokens, mailbox, or other out-of-scope resources.
- Use all of An's roles to unlock features absent from the grant.
- Let Binh submit `actingAs=An` in the request body as a substitute for delegation evidence.

## 2. Distinguishing Authentication from Delegation Authorization

Two questions must be answered independently:

1. **Authentication:** Is the caller truly Binh?
2. **Authorization:** Is Binh permitted to execute `course:review_submission` on submission-19 via G-77 right now?

Successful authentication confirms only the caller; it **does not** automatically validate the grant, action, resource, or duration. Conversely, a G-77 record existing in the database does not prove the request sender is Binh.

```mermaid
flowchart TD
    R[Binh's Request] --> A[Authentication: verify caller Binh]
    A --> B[PIP: find grant G-77 and course]
    B --> C[PIP: An/Binh memberships and current authority]
    C --> D[PDP: action, scope, duration, authority source]
    D -->|Permit| E[PEP: domain action with guards]
    D -->|Deny / error| F[Do not execute]
    E --> G[DB commit, audit both Binh and An]
```

Never confuse **"valid token"** with **"allowed to perform every action in the request."** A token may have a valid signature yet carry the wrong `aud`, insufficient scope, another tenant, a revoked grant, or a different intended actor.

## 3. Delegation, Impersonation, Role Assignment, Service Accounts, and Capabilities

| Mechanism | What Changes | Must Real Actor Remain Visible? | Example |
| --- | --- | --- | --- |
| **Delegation** | Lets B exercise **part of A's authority** within scope | Yes | An delegates course 42 review to Binh |
| **Impersonation** | One principal operates in a session representing another user under a privileged workflow | Yes, usually both operator and effective user | Support staff mimics session to troubleshoot |
| **Role assignment** | Assigns role/permission directly or per tenant to B | Yes | Binh granted reviewer role in tenant A |
| **Service account/workload** | Identity of an automated process | Yes, separate user and workload | Worker processing exports |
| **Capability/delegated token** | Possession/delegation proof for action/scope | Log principal or issuer per design | Token scoped to downloading a single file |
| **Account sharing** | Multiple people sharing one credential | Hard to preserve real identity | Binh using An's password — avoid |

**Delegation is not credential sharing.** An does not send her password, API key, or refresh token to Binh. If the system issues a delegated token, the token must carry/map to **delegation provenance, actor, and bounds**, never becoming a full-privilege clone of An.

**Role assignment differs from delegation:** a role can confer independent, long-lived permissions, whereas a delegation grant typically remains tied to the delegator, narrow scope, duration, revocation, and the condition that the delegator still holds authority.

### "On Behalf Of" Differs from "Login As"

The *on-behalf-of* (OBO) pattern allows a service to act using a user's authority within a delegated scope, and should never be treated as permission to log in as that user. Different systems represent claims differently; check the provider's and policy's exact semantics rather than guessing from field names.

## 4. What Must a Grant Identifying the Delegatee Contain?

A delegation record may contain:

```json
{
  "grantId": "G-77",
  "tenantId": "tenant-A",
  "delegatorId": "user:An",
  "delegateeId": "user:Binh",
  "resourceType": "course",
  "resourceId": "course-42",
  "actions": ["course:review_submission"],
  "status": "active",
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-08T00:00:00Z",
  "allowRedelegation": false,
  "revision": 4,
  "issuedBy": "user:An",
  "policyVersion": "delegation-v3"
}
```

This is an **illustrative schema**, not the universal format of every delegated token or policy engine.

| Attribute | Why Needed? |
| --- | --- |
| `delegatorId` | Identifies authority source and checks delegation permission |
| `delegateeId` | Binds the grant to the principal **verified by authentication** |
| `tenantId` | Prevents using tenant A permissions on tenant B resources |
| `resourceId/resourceType` | Restricts access to the exact object/object set |
| `actions` | Avoids granting publish/delete/admin when only review is needed |
| `validFrom/expiresAt` | Bounds validity per trusted server clock |
| `status/revision` | Revocation, suspension, updates, and stale-cache protection |
| `allowRedelegation` | Defines whether delegation chains are permitted |
| `issuedBy/policyVersion` | Traces issuer and policy semantics at issuance |
| `purpose/conditions` (if any) | Enforces purpose, data sensitivity, MFA, working hours, state |

A grant sent in a request body remains merely **client-declared data**. To decide access, the PIP must read the grant from an authoritative source or verify cryptographic proof issued by a trusted issuer, including audience/scope/time/revocation.

### Grant Status and Invitations

A `pending` invitation to Binh does not confer permission by itself. If policy requires **delegatee acceptance**, the states should be:

```text
proposed -> pending_acceptance -> active
                       \-> rejected/expired
active -> suspended / revoked / expired
```

Only `active`, within the validity window, and satisfying all conditions should be evaluated for Permit. The `expired` state can be inferred from time even before the DB row is updated.

## 5. Canonical Identity: Never Use Names or Emails as Security Principal IDs

Delegate identity has several pitfalls:

- Users can change display names; the name `Binh` is not a stable identifier.
- Emails can change, be recycled, differ in casing, or be aliases.
- Two tenants can have users with identical usernames yet distinct identities.
- Identity federation can assign different subjects for the same email across issuers.
- One person can hold multiple accounts; two account IDs do not automatically prove two **independent human beings**.

### Recommended Identity Model

```text
Canonical principal:
  principalType = user | workload
  issuerId / identityProviderId
  immutableSubjectId
  tenantMembershipContext (not a global primary key)
```

In federated identity systems, combine `issuer` and subject ID per provider rules; never merge two accounts solely because they share an email. If an external identity mapping table exists, mappings must have verified proof and explicit policies for merging/splitting.

**Grants must point to canonical principal IDs**, with names and emails kept solely as display metadata. When an identity is disabled, transferred across organizations, or merged, dependent grants must be reviewed/revoked rather than silently carried over to a new account.

## 6. Two-Principal Model and Sourced Authority

Delegation can be expressed as:

```text
Request:
  actualActor = Binh
  authoritySource = An
  action = course:review_submission
  resource = submission-19
  grant = G-77

Permit if:
  Authenticated(Binh)
  AND ActiveMember(Binh, tenant-A)
  AND grant G-77 issued validly for An -> Binh
  AND An still has delegable authority on course-42
  AND action ∈ grant.actions
  AND submission-19 belongs to course-42 and tenant-A
  AND grant.status == active and within [validFrom, expiresAt)
  AND policy/context obligations satisfied
```

**Effective authority is constrained by intersecting conditions**:

```text
effectiveDelegatedPermission =
    currentlyDelegableAuthority(delegator)
  ∩ grantedActionsAndResources(grant)
  ∩ platformTenantAndResourceConstraints
  ∩ delegateeEligibilityAndSessionConstraints
```

This is a logical model, not a set intersection in any specific engine syntax. The delegator holding `course:delete` does not mean a `course:review_submission` grant drags `course:delete` over to the delegatee.

### Delegatee Does Not Need the Direct Source Action

If Binh **already holds** `course:review_submission` directly via a personal role, An's grant is unnecessary. If Binh lacks that permission yet qualifies to receive delegations, the grant can confer ability to act **within a restricted scope**. Avoid writing policies requiring Binh to already possess the exact source permission for the delegation to be valid—that would defeat the purpose of delegation. Instead, verify **eligibility to receive authority** and bound the action/resource.

## 7. Who Is Permitted to Create a Delegation Grant?

Being allowed to view a course does not mean being allowed to grant course access to others.

Example actions:

```text
course:review_submission
course:delegate_review
course:revoke_review_delegation
delegation:read_own_grants
delegation:accept
```

In policy:

- **An holds direct permission** to review submissions in course 42.
- An also holds **permission to delegate** review actions to teaching assistants of course 42.
- Binh is authenticated, an active member of tenant A, and eligible to receive grants.
- The grant contains no `grade:finalize`, `membership:assign_role`, or `course:publish` actions.
- An cannot delegate permissions she lacks or is not permitted to delegate.

### Permission to Perform Action Differs from Permission to Delegate It

An owner with `course:read` does not by default have `course:share_all`. A teacher with `grade:finalize` is likewise not implicitly allowed to delegate finalization to a TA. A separate **delegability policy** is needed:

| Action | Delegable in Example? | Limits |
| --- | --- | --- |
| `course:review_submission` | Yes | Within assigned course, max 7 days |
| `course:read_draft` | Possible | Only documents matching classification |
| `course:update_content` | Possible if policy permits | Drafts, field allowlist |
| `grade:finalize` | No in this policy | Requires directly accountable party |
| `course:delete` | No | Destructive operation requires dedicated permission |
| `membership:assign_role` | No | Prevents indirect privilege escalation |
| `policy:publish` | No | Policy administration follows separate SoD |

Never assume all permissions are delegable by default. An organization may choose different rules, provided they are recorded in the PAP and tested for impact.

## 8. Tenant Boundaries and Resource Relationships

Suppose An teaches course 42 in tenant A, and Binh is a member of tenant A. Course 99 belongs to tenant B. Grant G-77 must never be used in B even if both tenants share identical course IDs or role names.

| Component | Authoritative Value |
| --- | --- |
| `course-42.tenantId` | tenant-A, from course repository |
| `submission-19.courseId` | course-42, from submission repository |
| `delegator An membership` | active in tenant-A |
| `delegatee Binh membership` | active in tenant-A |
| `G-77.tenantId` | tenant-A, from grant store |
| `G-77.resourceId` | course-42 |
| `requestedTenantId` | selected by client, **does not prove authority** |

All must link cleanly:

```text
request.tenantId == course.tenantId (if API uses tenant path)
submission.courseId == course.id
submission.tenantId == course.tenantId
grant.tenantId == course.tenantId
grant.resourceId == course.id
delegator.membershipTenantId == course.tenantId
delegatee.membershipTenantId == course.tenantId
```

### Cross-Tenant Delegate Identity

A system may support collaborators from tenant B entering a course in tenant A. Yet that is an **explicit exception**: verified guest identity, resource tenant ownership, invitation/acceptance, action scope, expiry, data controls, and revocation. Never remove tenant checks globally so any delegatee can receive authority from any tenant.

In the main example, a grant is valid only when **both An and Binh hold active memberships in the course's tenant**.

## 9. A Delegation Grant Does Not Equal a New RBAC Role

A grant:

```text
An -> Binh: course:review_submission on course-42 for 7 days
```

differs from assigning:

```text
Binh -> role:teacher across all of tenant-A for 7 days
```

The second approach can bring along many extra privileges: editing grades, exporting reports, viewing sensitive data, or administration. **Role-based delegation** must compute the **effective permissions** of the role under the exact hierarchy/permission mapping version and delegation ceiling, rather than storing only a role name.

### Coordinating RBAC, ABAC, and ReBAC

| Mechanism | Role in Delegation |
| --- | --- |
| RBAC | An holds source permission and delegate permission; Binh meets recipient eligibility |
| ABAC | Time bounds, course status, working hours, assurance level, data classification |
| ReBAC | An is assigned to course 42; grant links An–Binh–course 42 |
| Object-level | Submission-19 actually belongs to course 42 |
| Field-level | Binh may read review content, not automatically finalized grades or private info |
| Tenant-aware | Roles/relations are verified within the course's tenant |
| Function-level | Binh may invoke only `course:review_submission`, not `grade:finalize` |

Never write `if (isDelegated) return Permit`. That shortcut bypasses every resource and action check.

## 10. Direct, Group, and Workload Delegation

### 10.1. Direct Between Two Users

```text
delegator = user:An
delegatee = user:Binh
scope = course-42 / review_submission
```

Easy to audit and revoke, suited for short-term assistance.

### 10.2. Delegated Group

```text
delegatee = group:teaching-assistants-A#member
```

This is a grant to a **userset**. The system must resolve the actual actor in the group, verify current membership, tenant, and relation paths. Adding a member to the group can grant them access to **every resource delegated to the group**; group management thus becomes a broad permission-altering operation.

Never log `actorId=group:teaching-assistants-A` in place of the real user.

### 10.3. Service Delegated to Act for a User

```text
human actor = Binh
authority source = An
workload actor = review-worker-1
scope = review submission-19
```

A worker uses its own identity for service-to-service authentication. Yet business logic must still know **Binh was the requester** and **An was the delegating authority source**. A service role with broad DB permissions must never be used to bypass user policy.

### 10.4. Robot Authorized as Principal

Sometimes the workload itself is the delegatee, for example a reporting service authorized by An to export a dataset. In that case `delegateePrincipalType=workload`, identity is verified by trusted service credentials, and audience and scope follow the service; never fabricate a human ID for a robot. Audits record both the workload and the business approver/delegator per policy.

## 11. OBO Tokens and Reliable Identity Evidence

A system may use session + grant store, delegated access tokens, or token exchange issued by an identity service. The goal is never handing the delegator's original credentials to the delegatee.

### Conceptual Claim Example

```json
{
  "iss": "https://identity.example.invalid",
  "aud": "learning-course-api",
  "sub": "user:Binh",
  "act_as_authority_from": "user:An",
  "grant_id": "G-77",
  "tenant_id": "tenant-A",
  "scope": "course:review_submission",
  "resource_id": "course-42",
  "exp": 1796688000
}
```

This is an **internal conceptual claim example**, not a claim that OAuth/OIDC standards define `act_as_authority_from`, `grant_id`, or `resource_id` this way. In protocols with actor claims such as token exchange, **the semantics of `sub` and `act` depend on flow/provider design**; never assume every token puts Binh in `sub`.

### Mandatory Token Checks

- Signature/MAC or appropriate verification mechanism, trusted issuer keys, preventing weak/wrong algorithm acceptance.
- `iss`, `aud`, `exp`, `nbf`, token type, and sender/PoP constraints if required.
- Token issued for the **exact authenticated delegatee or workload**, not merely containing a recipient name.
- Grant/capability remains valid, matching action/resource/tenant, and unrevoked.
- Never accept an access token meant for API A at API B if audience differs.
- Bound lifetime and scope; never mint delegated tokens carrying An's full account authority.
- Never trust client self-signed tokens or JSON payloads mimicking token claims.

### Never Trust Client-Forwarded Identity Headers

```http
POST /courses/course-42/submissions/submission-19/review
Authorization: Bearer <Binh-token>
X-Act-As: user:An
X-Delegation-Grant: G-77
```

The `X-Act-As` header and grant ID **are only selectors requesting an authority source**, never proof. The server must load/verify the grant from a trusted source. If a gateway forwards identity via headers, the backend trusts them only when the gateway strips all spoofed client headers, internal channels are authenticated, and no route bypasses the gateway.

## 12. Preventing Unauthorized Impersonation and Identity Spoofing

Dangerous patterns:

```ts
// WRONG: takes delegator from request and swaps the actor.
const actor = await users.findById(req.headers["x-act-as"]);
await reviewSubmissionAs(actor, submissionId);

// WRONG: recipient self-declares permission.
if (req.body.delegated === true) {
  await finalizeGrade(submissionId);
}

// WRONG: logs only the delegator, erasing the real actor.
audit({ actorId: grant.delegatorId, action: "review" });
```

Proper design:

```text
authenticatedActor = authn(req) -> user:Binh
requestedGrant = req.grantId -> reference ID only
verifiedGrant = delegationStore.loadAndVerify(requestedGrant)
PDP = decide(authenticatedActor, verifiedGrant, resource, context)
audit = {
  actualActor: Binh,
  authorityFrom: An,
  grantId: G-77,
  action: review,
  resource: submission-19
}
```

Support **impersonation** for troubleshooting users is a separate business workflow, usually requiring justification, ticket, duration, ensuring the operator is never hidden, and reliable logging. Never mix impersonation into regular grant logic.

## 13. Lifecycle and Revocation of Delegate Identity

A grant may transition through:

```mermaid
flowchart TD
    P[Proposed] -->|Delegator authorized + policy| I[Issued]
    I -->|Delegatee accepts if required| A[Active]
    I -->|Reject / expire| X[Rejected or Expired]
    A -->|Suspend| S[Suspended]
    S -->|Approved reactivation| A
    A -->|Revoke| R[Revoked]
    A -->|Time expires| E[Expired]
    R -->|New authorized grant only| P
```

Revocation triggers:

- Grant is revoked or expires.
- Delegator's source authority is revoked or ceases to be delegable.
- Delegatee's or delegator's membership/eligibility expires.
- Resource changes owner/tenant/status; action is no longer permitted.
- Group membership serving as authority source is removed.
- Delegation policy changes, rendering old grants incompatible.
- Account is disabled, token keys rotate, or trust is revoked.

If a grant record still reads `status="active"` while An **no longer holds source permission**, delegated requests should be Denied under the **no privilege amplification** policy. A grant should not quietly become a permanent standalone permission unless the product explicitly defines a different permission model and strictly governs that handoff.

### Two Concepts of Revocation

**Revoking a grant** (Binh can no longer act for An) differs from **revoking Binh's account** (Binh can no longer log in) and **revoking An's source permission** (An can no longer review the course). These events act differently yet can all invalidate delegated authority.

If tokens were issued, the system must choose **introspection/grant recheck, short TTL, revision, or revocation list**. Never promise instant revocation if offline tokens remain valid until expiry without a blocking mechanism.

## 14. Delegation Chains and Preventing Scope Expansion

If An delegates to Binh, can Binh delegate onward to Chi?

**Default in this example: no.** G-77 has `allowRedelegation=false`. Binh receiving review authority from An **does not** grant `course:delegate_review` to Binh.

If policy allows redelegation:

```text
An --G1--> Binh --G2--> Chi
scope(G2) ⊆ scope(G1)
expiresAt(G2) <= expiresAt(G1)
resources(G2) ⊆ resources(G1)
tenant(G2) = tenant(G1)
```

In addition to scope, every link must remain valid, comply with action/policy, and be issued by someone explicitly holding re-delegate authority.

### Chain Provenance

A log may record:

```json
{
  "actualActor": "user:Chi",
  "authorityChain": [
    { "delegator": "user:An", "delegatee": "user:Binh", "grantId": "G1" },
    { "delegator": "user:Binh", "delegatee": "user:Chi", "grantId": "G2" }
  ],
  "action": "course:review_submission",
  "resourceId": "course-42"
}
```

**Never inspect only the leaf grant:** if G1 was revoked or G2's action is broader than G1, the entire chain must Deny. Enforce depth limits, cycle detection, and fail-safe handling when any link cannot be verified.

### Not Every Role Delegation Is Transitive

Role hierarchies, group memberships, and delegation chains are **distinct mechanisms**. Never infer from "Binh belongs to An's group" that Binh can re-delegate to Chi.

## 15. SQL: Tenant-Bounded Delegation Grant Table

Reference schema for direct user-to-user delegation:

```sql
-- PostgreSQL-style example, illustrative only.
CREATE TABLE tenant_memberships (
  tenant_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  status TEXT NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE course_delegations (
  tenant_id TEXT NOT NULL,
  grant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  delegator_id TEXT NOT NULL,
  delegatee_id TEXT NOT NULL,
  action TEXT NOT NULL,
  status TEXT NOT NULL,
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  revision BIGINT NOT NULL,
  allow_redelegation BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (tenant_id, grant_id),
  FOREIGN KEY (tenant_id, delegator_id)
    REFERENCES tenant_memberships(tenant_id, user_id),
  FOREIGN KEY (tenant_id, delegatee_id)
    REFERENCES tenant_memberships(tenant_id, user_id),
  CHECK (valid_from < expires_at),
  CHECK (delegator_id <> delegatee_id)
);
```

This schema does not yet include the `courses` table, composite course–tenant FKs, status enums, action restrictions, actor types/workloads, policy versions, acceptance workflows, audits, or duration constraints. **FKs only guarantee membership records exist**, not that memberships are active or that the delegator holds delegate permission; PIP/PDP and transaction guards are required.

### Querying a Grant Issued to the Exact Delegatee

```sql
SELECT d.tenant_id, d.grant_id, d.delegator_id,
       d.delegatee_id, d.course_id, d.action, d.revision
FROM course_delegations AS d
JOIN tenant_memberships AS delegatee_membership
  ON delegatee_membership.tenant_id = d.tenant_id
 AND delegatee_membership.user_id = d.delegatee_id
WHERE d.tenant_id = :verified_resource_tenant_id
  AND d.course_id = :verified_course_id
  AND d.grant_id = :requested_grant_id
  AND d.delegatee_id = :authenticated_user_id
  AND d.action = :server_canonical_action
  AND d.status = 'active'
  AND d.valid_from <= :trusted_now
  AND d.expires_at > :trusted_now
  AND delegatee_membership.status = 'active';
```

The query **is insufficient to Permit**: you must still check live delegator membership/authority, the real course and nested submission, policy allowing delegation of the action, ABAC conditions, and request binding. Parameters must be safely bound, never via SQL string concatenation.

## 16. TypeScript: Modeling Delegate Identity and Trust Boundaries

The example selects action `course:review_submission` for delegatee Binh in tenant A; disallows redelegation or finalizing grades.

### 16.1. Principal, Membership, Grant, and Resource

```ts
type DelegatedAction = "course:review_submission";

type AuthenticatedSession = {
  principalId: string; // From verified authentication.
  principalType: "user"; // This example considers only human delegatees.
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  revision: number;
  expiresAtMs: number | null;
};

type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  membershipRevision: number;
};

type Course = {
  id: string;
  tenantId: string;
  status: "review_open" | "review_closed";
  version: number;
};

type Submission = {
  id: string;
  tenantId: string;
  courseId: string;
  state: "submitted" | "reviewed" | "finalized";
  version: number;
};

type DelegationGrant = {
  id: string;
  tenantId: string;
  delegatorId: string;
  delegateeId: string;
  courseId: string;
  actions: readonly DelegatedAction[];
  status: "pending" | "active" | "suspended" | "revoked";
  validFromMs: number;
  expiresAtMs: number;
  revision: number;
  allowRedelegation: false;
};

type DelegationContext = {
  actualActor: VerifiedPrincipal;
  delegator: VerifiedPrincipal;
  grant: DelegationGrant;
  course: Course;
  submission: Submission;
  delegatorHasCurrentDirectRight: boolean;
  delegatorMayDelegateReview: boolean;
};

type Decision =
  | { effect: "Permit"; grantId: string; grantRevision: number }
  | { effect: "Deny"; reason: string };
```

**Important:** TypeScript describes only **shape**; it does not automatically certify that `DelegationContext` comes from trusted sources. The resolver must load actor, delegator, grant, course, and submission from authentication/PIP/backend, validating identifiers and revisions. Never let the client send `delegatorHasCurrentDirectRight=true`.

### 16.2. PDP: Verifying Exact Principal, Scope, Action, and Validity

```ts
function decideDelegatedReview(
  ctx: DelegationContext,
  nowMs: number,
): Decision {
  const { actualActor: actor, delegator, grant, course, submission } = ctx;

  if (
    actor.userId !== grant.delegateeId ||
    delegator.userId !== grant.delegatorId ||
    actor.userId === delegator.userId
  ) {
    return { effect: "Deny", reason: "IDENTITY_BINDING_FAILED" };
  }

  if (
    actor.tenantId !== course.tenantId ||
    delegator.tenantId !== course.tenantId ||
    grant.tenantId !== course.tenantId ||
    submission.tenantId !== course.tenantId ||
    grant.courseId !== course.id ||
    submission.courseId !== course.id
  ) {
    return { effect: "Deny", reason: "TENANT_OR_RESOURCE_SCOPE" };
  }

  if (
    grant.status !== "active" ||
    nowMs < grant.validFromMs ||
    nowMs >= grant.expiresAtMs ||
    grant.allowRedelegation !== false
  ) {
    return { effect: "Deny", reason: "GRANT_NOT_ACTIVE" };
  }

  if (!grant.actions.includes("course:review_submission")) {
    return { effect: "Deny", reason: "ACTION_NOT_GRANTED" };
  }

  if (
    !ctx.delegatorHasCurrentDirectRight ||
    !ctx.delegatorMayDelegateReview
  ) {
    return { effect: "Deny", reason: "DELEGATOR_AUTHORITY_REVOKED" };
  }

  if (
    course.status !== "review_open" ||
    submission.state !== "submitted"
  ) {
    return { effect: "Deny", reason: "INVALID_RESOURCE_STATE" };
  }

  return {
    effect: "Permit",
    grantId: grant.id,
    grantRevision: grant.revision,
  };
}
```

Binh may have no **direct** review permission; the grant opens access within scope if all conditions hold. However, An's source authority must remain valid and **delegable**. Exclude `grade:finalize` from `DelegatedAction` to avoid accidentally permitting a non-delegable action under the sample policy.

### 16.3. PIP/Resolver: Verifying Authenticated Actor and Delegator

```ts
async function resolveDelegatedReview(
  session: AuthenticatedSession,
  grantId: string,
  courseId: string,
  submissionId: string,
): Promise<DelegationContext | null> {
  const [course, submission, grant] = await Promise.all([
    courseRepo.findById(courseId),
    submissionRepo.findById(submissionId),
    delegationRepo.findById(grantId),
  ]);

  if (!course || !submission || !grant) return null;

  // Authoritative resources and grant scope must align.
  if (
    submission.courseId !== course.id ||
    submission.tenantId !== course.tenantId ||
    grant.tenantId !== course.tenantId ||
    grant.courseId !== course.id ||
    grant.delegateeId !== session.principalId
  ) {
    return null;
  }

  const [actorMember, sourceMember] = await Promise.all([
    membershipRepo.current(session.principalId, course.tenantId),
    membershipRepo.current(grant.delegatorId, course.tenantId),
  ]);

  const now = Date.now();
  function isCurrent(m: TenantMembership | null, userId: string) {
    return m !== null &&
      m.userId === userId &&
      m.tenantId === course!.tenantId &&
      m.status === "active" &&
      (m.expiresAtMs === null || now < m.expiresAtMs);
  }

  if (
    !isCurrent(actorMember, session.principalId) ||
    !isCurrent(sourceMember, grant.delegatorId)
  ) {
    return null;
  }

  // An's source permission and delegate right come from trusted source;
  // policy may require current assignment and attributes.
  const sourceRights = await coursePolicyPip.loadDirectRights(
    grant.delegatorId,
    course.id,
    course.tenantId,
  );

  return {
    actualActor: {
      userId: session.principalId,
      tenantId: course.tenantId,
      membershipRevision: actorMember!.revision,
    },
    delegator: {
      userId: grant.delegatorId,
      tenantId: course.tenantId,
      membershipRevision: sourceMember!.revision,
    },
    grant,
    course,
    submission,
    delegatorHasCurrentDirectRight:
      sourceRights.canReviewSubmission === true,
    delegatorMayDelegateReview:
      sourceRights.canDelegateReview === true,
  };
}
```

In this code, `course!` and the `!` on membership serve TypeScript type narrowing inside checked branches only; **never interpret them as bypassing runtime validation**. If the PIP throws an error, the handler must fail closed with a service error rather than treating the actor as a member or the delegator as authorized.

**Consistency note:** loading multiple sources in parallel can yield snapshots with mismatched revisions. Real systems need appropriate version/revision checks and transaction guards, especially when role/grant revocations happen concurrently.

### 16.4. API PEP: Accepts Only Reference IDs

```ts
async function reviewSubmissionAsDelegate(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedUser(req);
  if (!session) return res.sendStatus(401);

  // Request selects grant ID only; cannot set arbitrary delegatorId/role.
  const grantId = parseIdentifier(req.params.grantId);
  const submissionId = parseIdentifier(req.params.submissionId);
  const courseId = parseIdentifier(req.params.courseId);
  if (!grantId || !submissionId || !courseId) {
    return res.sendStatus(400);
  }

  let ctx: DelegationContext | null;
  try {
    ctx = await resolveDelegatedReview(
      session, grantId, courseId, submissionId,
    );
  } catch {
    await auditAuthzUnavailable(req, "DELEGATION_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideDelegatedReview(ctx, Date.now());
  if (decision.effect !== "Permit") {
    await auditDelegationDenied(req, decision.reason);
    return res.sendStatus(403);
  }

  // Domain service must recheck grant, actor/delegator
  // memberships, delegator authority, tenant, action, course,
  // submission, and revisions at commit time.
  const result = await reviewService.applyWithDelegationGuards({
    actualActorId: ctx.actualActor.userId,
    delegatorId: ctx.delegator.userId,
    grantId: decision.grantId,
    expectedGrantRevision: decision.grantRevision,
    expectedActorMembershipRevision:
      ctx.actualActor.membershipRevision,
    expectedDelegatorMembershipRevision:
      ctx.delegator.membershipRevision,
    courseId: ctx.course.id,
    submissionId: ctx.submission.id,
    expectedCourseVersion: ctx.course.version,
    expectedSubmissionVersion: ctx.submission.version,
    requiredAction: "course:review_submission",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "reviewed") return res.sendStatus(503);

  await auditDelegatedActionApplied({
    actualActorId: ctx.actualActor.userId,
    authorityFromId: ctx.delegator.userId,
    grantId: ctx.grant.id,
    action: "course:review_submission",
    resourceId: ctx.submission.id,
    tenantId: ctx.course.tenantId,
  });

  return res.sendStatus(204);
}
```

The service method is an **illustrative contract**: naming it `applyWithDelegationGuards` or passing `expectedRevision` **does not make the operation secure by itself**. The implementation must genuinely re-verify live conditions at write time or via an equivalent consistency model.

## 17. Difference Between Identity Proof and Authority Proof

A system typically has two kinds of proof:

| Proof | Question It Answers | What It **Does Not** Prove by Itself |
| --- | --- | --- |
| Binh's credential/session | Is the caller Binh? | That Binh may review course 42 |
| Binh's membership in tenant A | Is Binh an active member of A? | That Binh holds An's source authority |
| Grant G-77 | Does an An → Binh delegation exist? | That An still holds source authority today |
| An's direct permission | May An review course 42? | That Binh is a valid delegatee |
| Delegability policy | May An delegate that action type? | That the grant is unexpired/unrevoked |
| Authoritative resource | Which course/tenant does submission belong to? | That the caller may read/edit the resource |
| Signed delegated token | With what claims/scope did issuer mint proof? | That authority is unrevoked if policy needs introspection |

**Actor authentication** and **grant authority lineage** are complementary verification paths, never substitutes for each other. Whenever either path fails, deny.

### "Delegator Holds Authority" Is Still Insufficient

If An holds `grade:finalize` yet policy marks this action **non-delegable**, An cannot pass that permission to Binh. Check **both the right and `canDelegate`**, not just one of them.

## 18. Data Types and Field Scope of the Delegatee

A grant to review submissions must not automatically unlock reading all student details.

| Data / Action | Does `course:review_submission` Grant Allow It? |
| --- | --- |
| Reading submission content needing review | Possibly, within the granted submission/course |
| Recording review comments | Possibly, if action and field policy allow |
| Reading student's private email/phone | Not by default |
| Reading internal notes from another course | No |
| Finalizing student grades | No; `grade:finalize` is a separate action |
| Exporting all submissions in the tenant | No; `report:export` is separate |
| Assigning roles to others | No |
| Creating a new grant for Chi | No, because `allowRedelegation=false` |
| Moving the course to another tenant | No |

If an endpoint lets Binh submit arbitrary JSON:

```json
{
  "comment": "Submission needs supporting citations",
  "finalGrade": 10,
  "ownerId": "user:Binh",
  "tenantId": "tenant-B"
}
```

the backend must apply an **input allowlist** suited to review. A `Permit` for reviewing does not make every field writable.

## 19. Workers and Confused Deputy: Separating Human Actor, Delegator, and Workload

When review is processed asynchronously:

```text
Binh (actual human actor)
  └─ requests review via G-77
     └─ API enqueues job
        └─ review-worker-1 (workload actor)
           └─ applies review within scope of G-77
```

The worker may use a service credential to write to the DB, yet must never replace Binh or An in audits.

### Illustrative Job Payload

```json
{
  "jobId": "job-217",
  "requestedBy": "user:Binh",
  "authorityFrom": "user:An",
  "delegationGrantId": "G-77",
  "tenantId": "tenant-A",
  "courseId": "course-42",
  "submissionId": "submission-19",
  "action": "course:review_submission",
  "idempotencyKey": "review-217"
}
```

This is only a **work request**. Never trust `authorityFrom` or `action` as final proof if messages can be tampered with or sent from unauthorized sources. The worker must authenticate the message source and workload, load/verify the grant or reliably issued capability, and check scope.

### Three Identities in Asynchronous Audits

```text
workloadId = review-worker-1
actualBusinessActor = user:Binh
delegatedAuthorityFrom = user:An
grantId = G-77
```

If the API denied the request yet still enqueued a job that the worker applied, that is an **enforcement bypass**. Negative tests must inspect the queue, DB, and outbox, not only HTTP `403`.

### Permission Expiring While Queued

If G-77 expires or is revoked before the worker runs, explicitly choose the mechanism: re-evaluate at run time, bounded TTL/revocable capability, or cancel the job. Never use `isAuthorized=true` from enqueue time as an eternal execution ticket.

## 20. TOCTOU: Grant Valid at Check Time Yet Invalid Before Write

Example:

```text
t0: An can review and delegate; Binh has active grant G-77.
t1: PDP returns Permit for Binh.
t2: Admin revokes G-77 or removes An's assignment.
t3: In-flight request attempts to commit the review.
```

This is **time-of-check/time-of-use (TOCTOU)** if the system requires revocation to be effective at t3 yet the transaction still acts on the stale Permit.

### What Must the Transaction Guard Protect?

- Authenticated actor is still the grant's delegatee.
- Grant is active, matches action/resource/tenant, and is unexpired at the required time per policy.
- Delegatee membership remains valid.
- Delegator retains membership, **the delegated source permission**, and delegate permission.
- Submission still belongs to the right course/tenant and valid review state.
- Grant, course, submission, and policy versions match the contract.
- Side effects/events occur only after a valid commit.

```text
BEGIN TRANSACTION / guarded operation
  Resolve current grant, actor/delegator memberships, course, submission.
  Check appropriate versions and revocation semantics.
  Re-evaluate delegated authority for requiredAction.
  If invalid: no write.
  Else: update review + version, append audit/outbox, commit.
END
```

If memberships/grants reside in another service, a single database transaction **cannot** lock external sources. You need an appropriate consistency/revision/lease architecture or token/capability TTL matching the revocation commitment. Never pass `expectedGrantRevision` and assume the service actually checked it.

### Beware of Caches

A cache key missing `delegateeId` or `grantId` can reuse a Permit between two users. A sound cache binds **subject/actor, authority source, grant/version, tenant, action, resource, policy version, and decision-affecting context**, while supporting invalidation when the grant or source authority changes.

## 21. Revocation, Identity Lifecycle, and Cache Invalidation

A grant can be invalidated by many events:

| Event | What Must Be Checked |
| --- | --- |
| An revokes G-77 | Grant no longer yields Permit |
| Binh leaves tenant A | Delegatee no longer eligible |
| An leaves tenant A | Source authority invalidated |
| Course changes owner/assignment | Does An still hold direct and delegable authority? |
| Binh's account is disabled | Authentication or membership denies |
| G-77 expires | Disallow new requests from using grant per policy |
| Course resource moves tenant | Old grant does not follow to the new tenant |
| Policy forbids delegating review | Grant blocked/revoked per migration rule |
| Delegated group member removed | Userset-derived permission invalidated |
| Offline-stored tokens | TTL/introspection/revocation meets commitment |

You cannot simply delete a row and assume **every service, worker, API instance, cache, and token** sees the change immediately. Define:

1. Which events invalidate the grant.
2. Which decisions are affected.
3. Maximum revocation latency per action category.
4. How in-flight requests at revocation time are handled.
5. Logs/alerts when a source uses a stale grant past the commitment.

**Specifically:** retain historical audit records of revoked grants for investigation, without retaining permission to use those grants.

## 22. Delegation Administration and Separation of Duties

Delegation changes **who can do what**, so creating/modifying/deleting grants are privileged functions.

### Action Catalog for Delegation

```text
delegation:propose
delegation:approve
delegation:accept
delegation:revoke
delegation:list_own
delegation:inspect_audit
delegation:redelegate   // if supported by product
```

An instructor may self-issue low-risk grants, while sensitive permissions may require an **independent checker**, quotas, or tenant-admin review. Permission to issue a grant and permission to use the delegated action are **two separate checks**.

For high-risk grants the platform still allows delegating, workflows may require **approval quorum**, such as two approvers with verified identities and sufficient authority, independent of both delegator and delegatee per policy. Quorum must count **distinct principals**, bind each approval to the exact grant/action/resource/tenant/version, and never allow two sessions of one person to count as two votes. Actions marked **non-delegable** by policy must still be denied even with enough approvers.

### Dynamic SoD When Using Delegated Identity

Suppose Binh is the checker who must approve a grade-change proposal created by An. If Binh uses delegated authority from An to approve **An's own proposal**, the system must check SoD rules across **actual, source, and beneficiary** identities rather than merely seeing a manager role in a token.

Questions:

- Who is the actual actor?
- Who is the delegator/authority source?
- Who created the proposal and who benefits?
- Does policy forbid the approver from being the maker/beneficiary/delegator?
- Is that action of a **delegable** type?

**Delegation must never be used to bypass SoD.** For non-delegable actions like approving one's own proposal, forbid issuing grants or enforce conflict checks at usage time.

## 23. Auditing: Who Acted, on Whose Behalf, Based on Which Grant?

Auditing a delegated action must preserve provenance:

```json
{
  "timestamp": "2026-12-02T09:30:00Z",
  "actualActorId": "user:Binh",
  "actorType": "user",
  "delegatedAuthorityFrom": "user:An",
  "grantId": "G-77",
  "grantRevision": 4,
  "tenantId": "tenant-A",
  "action": "course:review_submission",
  "resourceType": "submission",
  "resourceId": "submission-19",
  "courseId": "course-42",
  "workloadId": null,
  "policyVersion": "delegation-v3",
  "authorizationDecision": "Permit",
  "executionOutcome": "Reviewed",
  "traceId": "req-review-217"
}
```

For workers, include the workload identity while preserving the actual business actor. **Never replace the actor with the delegator**, as that erases real user accountability.

### Auditing Grant Lifecycle Steps

Record:

- Who created/proposed the grant, recipient, authority source, action/resource/tenant.
- Who approved/accepted if workflow required it.
- Validity window, policy version, revision, and special conditions.
- When the grant became active, revoked, suspended, expired.
- Which grant was used for which request/action and its outcome.
- Re-delegation chain if permitted.
- Source permission/role/membership changes invalidating the grant.

Avoid logging raw tokens, signed URLs, student data, and secrets. Audits can contain sensitive person-to-person relationships; restrict log access and set appropriate retention.

### Permit Does Not Equal Applied

The PDP may Permit at `t1`, yet the transaction hits Conflict because the grant lost validity. Logs should record `authorizationDecision=Permit`, `executionOutcome=Conflict`, never logging "An reviewed" or "Binh reviewed" when no commit occurred.

## 24. Threat Matrix: Delegate Identity Design Flaws

| Flaw | Scenario | Remediation |
| --- | --- | --- |
| **Identity spoofing** | Client sends `actingAs=An`, server trusts blindly | Authenticate real actor, verify grant binding |
| **Account sharing** | Binh uses An's password | Never share credentials; use delegated session/grant |
| **Privilege amplification** | Review grant also unlocks finalize/publish | Action allowlist and delegation ceiling |
| **Cross-tenant** | Tenant A grant used on tenant B course | Authoritative resource + tenant membership |
| **BOLA/IDOR** | Course 42 grant used on course 99 | Object scope and nested resource binding |
| **BFLA** | Delegatee invokes admin action due to delegated flag | Canonical action and PEP at every entry point |
| **Self-delegation** | An self-issues grant lacking business basis or bypassing policy | Dedicated rules for self-grant, default deny |
| **Forged approval** | Client sets `issuedBy=An`, `status=active` | Trusted grant store/issuer |
| **Stale delegator rights** | An loses permission yet grant still lets Binh review | Re-evaluate/consistency per policy |
| **Stale delegatee membership** | Binh is disabled yet API still Permits | Authn/membership/revocation |
| **Replay** | Reusing a revoked or expired grant | Status/TTL/revision, capability protection |
| **Redelegation abuse** | Binh grants onward to Chi despite G-77 forbidding it | Chain policy and check every hop |
| **Confused deputy** | Worker with broad DB rights reads another tenant | Actor delegation + workload scope |
| **Lost attribution** | Audit logs An as the doer | Log actor Binh, authority An, workload |
| **Cache collision** | Binh/G-77 Permit served to another user | Cache binding actor/grant/resource/tenant |
| **Mass assignment** | Body modifies `delegateeId` or `actions` | DTO allowlist, separate grant edit action |

To pinpoint where things fail, test both the **PDP decision** and **PEP/side effects**. An API returning `403` yet still enqueueing a job or writing to DB before rejecting remains a security flaw.

## 25. Delegate Identity Test Matrix

Fixture:

```text
tenant-A:
  An: teacher, active, assigned course-42, may delegate review
  Binh: teaching assistant, active
  Chi: viewer, active
  course-42: review_open
  submission-19: submitted, belongs to course-42
  course-43: review_open, NOT delegated to Binh

tenant-B:
  course-99: review_open
  Binh: no active membership B

grant G-77:
  An -> Binh
  action=course:review_submission
  course=course-42, tenant=A
  status=active, within validity window
  allowRedelegation=false
```

### 25.1. Authorization Decisions

| Actor / Operation | Grant / Context | Expected |
| --- | --- | --- |
| Binh reviews submission-19 | Valid G-77, An still holds authority | Permit |
| Chi reviews submission-19 | Attempts to use Binh's G-77 | Deny due to delegatee identity |
| Anonymous review | G-77 exists | Unauthenticated, do not execute |
| Binh reviews course-43 | G-77 covers only course-42 | Deny |
| Binh reviews course-99 tenant B | G-77 belongs to A | Deny |
| Binh invokes `grade:finalize` | G-77 allows only review | Deny |
| Binh sends `X-Act-As: An` without G-77 | Self-declared header | Deny |
| Binh reviews while G-77 is pending | Not yet active | Deny |
| Binh reviews past expiresAt | Expired | Deny |
| Binh reviews after revocation | Revoked | Deny |
| Binh reviews after An loses source authority | Stale authority | Deny per policy |
| Binh removed from tenant A | Membership invalid | Deny |
| Binh attempts to delegate onward to Chi | `allowRedelegation=false` | Deny |
| Worker lacks valid actor delegation | Only `isAuthorized=true` present | Do not execute |
| API PIP timeout | Cannot verify grant/actor | Do not execute |
| Resource status review_closed | Action invalid per ABAC | Deny |
| Binh validly reviews and then retries | Idempotent action per contract | No repeated unauthorized side effects |
| Binh holds direct reviewer role | No need for G-77 | Evaluate via direct access policy, never fake delegation |

### 25.2. Illustrative PDP Unit Tests

```ts
import { expect, it } from "vitest";

const baseContext: DelegationContext = {
  actualActor: {
    userId: "Binh", tenantId: "tenant-A", membershipRevision: 8,
  },
  delegator: {
    userId: "An", tenantId: "tenant-A", membershipRevision: 5,
  },
  grant: {
    id: "G-77",
    tenantId: "tenant-A",
    delegatorId: "An",
    delegateeId: "Binh",
    courseId: "course-42",
    actions: ["course:review_submission"],
    status: "active",
    validFromMs: 1_000,
    expiresAtMs: 9_000,
    revision: 4,
    allowRedelegation: false,
  },
  course: {
    id: "course-42", tenantId: "tenant-A",
    status: "review_open", version: 12,
  },
  submission: {
    id: "submission-19", tenantId: "tenant-A",
    courseId: "course-42", state: "submitted", version: 3,
  },
  delegatorHasCurrentDirectRight: true,
  delegatorMayDelegateReview: true,
};

it("permits legitimate delegatee for the scoped action", () => {
  expect(decideDelegatedReview(baseContext, 5_000).effect)
    .toBe("Permit");
});

it("blocks another user attempting to use the grant", () => {
  const spoofed = {
    ...baseContext,
    actualActor: { ...baseContext.actualActor, userId: "Chi" },
  };
  expect(decideDelegatedReview(spoofed, 5_000).effect)
    .toBe("Deny");
});

it("blocks a grant for a different course", () => {
  const otherCourse = {
    ...baseContext,
    course: { ...baseContext.course, id: "course-43" },
  };
  expect(decideDelegatedReview(otherCourse, 5_000).effect)
    .toBe("Deny");
});

it("blocks revoked or expired grants", () => {
  const revoked: DelegationContext = {
    ...baseContext,
    grant: { ...baseContext.grant, status: "revoked" },
  };
  expect(decideDelegatedReview(revoked, 5_000).effect)
    .toBe("Deny");

  expect(decideDelegatedReview(baseContext, 9_000).effect)
    .toBe("Deny");
});

it("blocks delegation when delegator loses direct authority", () => {
  const expiredSource: DelegationContext = {
    ...baseContext,
    delegatorHasCurrentDirectRight: false,
  };
  expect(decideDelegatedReview(expiredSource, 5_000).effect)
    .toBe("Deny");
});

it("blocks unexpected re-delegation capability", () => {
  // Cast in test simulates runtime input violating policy/type.
  const invalidGrant = {
    ...baseContext.grant,
    allowRedelegation: true,
  } as unknown as DelegationGrant;

  expect(decideDelegatedReview({
    ...baseContext, grant: invalidGrant,
  }, 5_000).effect).toBe("Deny");
});
```

Note: unit tests evaluate only pure policy over fixtures. **They do not prove** that the backend authenticated Binh's token or that the PIP loaded grant G-77 from a trusted source. Integration tests and trust-boundary tests are required.

### 25.3. API Integration and No-Side-Effect Tests

```text
Given: Chi logs in with Chi's real token.
When:  Chi uses URL with Binh's grant G-77 to review submission-19.
Then:  API denies.
And:   submission state/version remain unchanged.
And:   no SubmissionReviewed event/job is emitted.

Given: Binh logs in, G-77 active, An still holds permission on course-42.
When:  Binh reviews submission-19.
Then:  API verifies grant binding and resource.
And:   only permitted fields are updated.
And:   audit records actualActor=Binh, authorityFrom=An.

Given: Binh receives Permit in controller.
When:  Admin revokes G-77 before DB commit.
Then:  transaction guard denies/conflicts per policy.
And:   no submission update or success event occurs.

Given: Grant G-77 expired while an old job remains in queue.
When:  Worker starts running.
Then:  Worker does not use service account to bypass grant.
And:   no out-of-scope data is exported/written.

Given: Binh is in tenant-A, client changes submissionId to tenant-B.
When:  API loads authoritative resource.
Then:  Deny/404 per contract; tenant B resource untouched.
```

## 26. Concurrency, Policy Rollout, and Coverage

### Testing TOCTOU with Barriers

Use a test hook or barrier to pause a request right after PDP Permit:

```text
Request A: Resolve -> PDP Permit -> [barrier] -> Guarded write
Request B:                         revoke grant / remove An role
Expected:                                             no commit
```

Do not rely on `sleep(100)`; require the transaction guard to genuinely check source authority at commit time per the consistency contract. If immediate revocation cannot be guaranteed, document the effective latency and affected actions.

### When Policy Changes

A new policy version may prohibit delegating `course:review_submission` to groups lacking training. How are existing grants handled? Migration rules or policy re-evaluation are needed—never silently leave all old grants active when the platform just revoked delegation due to risk.

### Coverage Beyond URLs Alone

Verify:

- REST v1/v2, GraphQL, RPC, WebSocket, workers, batches, and admin CLI share identical action semantics.
- Direct actors and delegated actors are distinguished in policy and audits.
- Positive control (valid Binh can review).
- Negative identity spoofing (Chi uses Binh's grant).
- Wrong tenant/resource/action.
- Delegator/delegatee revocation, policy/role changes.
- Token audience/issuer/expiry/scope and gateway header trust.
- Multiple grants for the same user: select exact grant and never blindly merge permissions.
- Chain redelegation blocked or controlled.
- Zero DB/outbox/job/file/email side effects after Deny.
- Cache never reuses Permit across wrong actor/tenant/resource/grant.
- Grant creation/editing paths have dedicated authorization, no mass assignment.

## 27. Practice Exercise

A multi-tenant educational platform has:

```text
Tenant A:
  Instructor An: teacher, assigned course-42, allowed to delegate review
  TA Binh: active member, lacks direct review permission
  TA Chi: active member, not granted delegation
  course-42: review_open
  submission-19: submitted

Tenant B:
  course-99: review_open
  Binh: no active membership

Grant G-77:
  delegator=An
  delegatee=Binh
  tenant=A
  resource=course-42
  action=course:review_submission
  validFrom=01/12
  expiresAt=08/12
  allowRedelegation=false
```

Exercises:

1. **Draw an identity diagram:** identify authenticated actor, delegator, delegatee, authority source, resource, and workload when a worker is involved.
2. **Model the grant:** design a schema with canonical principal IDs, tenant, action/resource, validity, status/revision, issuer, and policy version.
3. **Design the PIP:** which sources verify the actor, Binh's membership, An's source permission, delegate permission, resource, and grant?
4. **Write the PDP:** Permit only when identity binding, action, tenant, course/submission, validity, and ABAC all hold.
5. **Design the PEP:** what must the REST handler and domain service verify? Can the client send `X-Act-As` or `isDelegated=true` as proof?
6. **Design tokens:** explain how to verify issuer, audience, expiry, subject/actor semantics, scope, and prevent copying An's authority outside the grant.
7. **Design the worker:** separately record workload identity, actual acting human, and authority source. How to decide if the grant was revoked before the job ran?
8. **Write at least 12 test cases:** valid Binh, spoofed Chi, missing authn, wrong course, wrong tenant, finalize grade, expired/revoked, An losing authority, Binh leaving tenant, spoofed gateway header, PIP failure, and TOCTOU.
9. **Design auditing:** actor Binh, authority An, grant G-77, policy version, action, resource, PDP decision, execution outcome.
10. **Extension:** if Binh were allowed to delegate onward to Chi, how would you cap depth, action scope, expiry, and verify every hop in the chain?

### Self-Assessment Question

**Scenario:** Binh logs in with his own account and sends `X-Act-As: user:An` to the `grade:finalize` endpoint. The API checks that An holds permission to finalize grades and records the operation with `actorId=An`, without checking whether any grant was issued to Binh.

**Answer:** This is a **delegated identity spoofing and privilege escalation** flaw. The header does not prove An delegated to Binh; the endpoint also uses An's source authority for an ungranted action. The system must preserve `actualActor=Binh`, authenticate Binh, verify a grant binding Binh–An–action–resource–tenant–time, and verify whether the action is delegable. Since no valid `grade:finalize` grant exists, it must Deny, make no grade update, and audit the denied request under the true actor.

## Key Takeaways

**Delegate identity is the identity of the party actually receiving and exercising delegated authority**, not an alias impersonating the delegator. In every request, we must know **who actually acted, on whose behalf, and based on which grant**. Authentication proves the actor; delegation authorization proves the authority source, action, resource, tenant, and current conditions.

A secure design must uphold **canonical actor identity, delegator authority, delegatee binding, grant scope/expiry/revocation, delegable permissions, tenant/object/field constraints, PIP–PDP–PEP, transaction guards, auditing of both humans and workloads**, along with testing against spoofing, re-delegation, TOCTOU, and confused deputy. **Without a valid grant and Permit, the action must never execute even if the actor is logged in or the service holds strong credentials.**
