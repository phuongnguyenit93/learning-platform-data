# No Over-Delegation — Bounding Authority During Delegation

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the **no over-delegation** principle: a delegator may transfer **only permissions they actually hold and are permitted to delegate**, within policy-allowed bounds.
2. Distinguish **delegator**, **delegate**, **real actor**, **effective subject**, **grant**, **permission**, and **resource scope**.
3. Design delegation using **subject – action – resource – context**, combining RBAC, ABAC, ownership, tenant, object relations, duration, purpose, and **Separation of Duties (SoD)**.
4. Verify permissions **at issuance**, **at use**, **at re-delegation**, and **at revocation**; prevent widening actions, resources, tenants, fields, duration, or delegation levels.
5. Enforce server-side via PEP/PDP/PIP, TypeScript, SQL, and tests; uncover **privilege escalation, BOLA/IDOR, cross-tenant flaws, confused deputy, forged grants, replay, and TOCTOU**.

## 1. Core Principle: You Cannot Give Away Authority You Do Not Have

**Delegation** allows an authorized principal to let another principal perform certain actions **within a defined scope**. For example, Minh is responsible for a document and wants Lan to be able to read it while Minh is away.

The **no over-delegation** principle has two layers:

1. **Holding permission to act does not imply permission to delegate.** Minh may be allowed to read a document yet policy forbids sharing restricted documents.
2. **Even when delegation is permitted, the resulting grant must not be broader than Minh's delegable authority** in action, resource, tenant, time, or other restrictive conditions.

~~~text
Minh is permitted:
  document.read(D-101, tenant T-A)
  document.comment(D-101, tenant T-A)

Policy allows Minh to delegate:
  document.read(D-101) for up to 48 hours.

Minh requests issuing to Lan:
  document.read(D-101) for 8 hours.          -> May Permit.
  document.comment(D-101) for 8 hours.       -> Deny per delegability policy.
  document.update(D-101) for 8 hours.        -> Deny: exceeds delegable authority.
  document.read(D-201 in T-B).               -> Deny: exceeds resource/tenant.
  document.read(D-101) for 30 days.          -> Deny: exceeds duration limit.
~~~

**"May Permit" is not an automatic Permit**: Lan must still be authenticated and satisfy eligibility, membership/grant scope, document state, explicit denies, and policy conditions.

### Mental Formula

Let:

- `A_g(t)`: the set of permissions *currently active* for the delegator at time `t`.
- `D_g(t)`: the subset of `A_g(t)` that policy permits the delegator to **delegate**.
- `G(t)`: the set of permissions proposed/held by a grant at time `t`.
- `C(t)`: the set of permissions remaining valid under tenant, resource, recipient, duration, context, denies, and obligations.

A valid delegation request must satisfy:

\[
G(t_{\mathrm{issue}})\subseteq D_g(t_{\mathrm{issue}})\subseteq A_g(t_{\mathrm{issue}})
\]

When **using** the grant, a design revoking alongside live authority further requires:

\[
\operatorname{Allowed}(t)
=G(t)\cap D_g(t)\cap C(t)
\]

This is a **conceptual model**, not the sole algorithm of every product. Some systems allow a *capability* to remain valid independently for its TTL after issuance; if choosing that, explicitly define revocation mechanics and risks. In this lesson, for sensitive data and write actions, we choose **checking the delegator's delegable authority at usage time** to prevent stale grants from surviving after the issuer loses authority.

## 2. Distinguishing Delegation from Similar Mechanisms

| Concept | Meaning | Key Point |
| --- | --- | --- |
| **Authentication** | Identifies who calls the request | Authenticating Lan does not prove Lan may use the grant |
| **Role assignment** | Assigns a role like `editor` in a tenant | Never create a broad role solely to delegate reading one document |
| **Delegation grant** | Grants specific authority from delegator to delegate | Bounds action, resource, tenant, TTL, and conditions |
| **Resource sharing** | Gives another access to a resource via ACL/grant | Can work without "acting on behalf of" the issuer |
| **Impersonation** | Actor executes under another effective subject | Must log real actor, scope, and impersonation permission; not just swapping user ID |
| **Ownership transfer** | Changes the real owner of a resource | Not temporary delegation; requires a dedicated action |
| **Service credential** | Technical identity of a service/worker | Does not replace the requester's business permissions |
| **Capability/token** | Proof carrying authority within a scope | Valid signature alone does not solve expiry, revoke, resource scope, or live authority |

In the example, Lan is the **real actor** calling the API. When a grant lets Lan read on Minh's behalf, audits must record that Lan read using Minh's grant, never pretending Minh logged in directly.

### When Is a Grant Needed Instead of a Role?

Lan only needs to view one document for 8 hours. Assigning Lan `tenant_admin` or tenant-wide `editor` to achieve this is **over-provisioning**. A targeted grant looks like:

~~~text
delegator: Minh
delegate:  Lan
tenant:    T-A
resource:  D-101
action:    document.read
start:     now
expiry:    in 8 hours
redelegate: false
~~~

Lan's baseline role may be `viewer`, or simply a membership/identity eligible to receive delegations; **Lan does not necessarily already hold the delegated permission**. If Lan already held `document.read(D-101)`, a grant might be unnecessary.

## 3. Proper Delegation Must Narrow Across Multiple Dimensions

Do not check only the permission name; grants can over-delegate via **scope**.

| Dimension | What Valid Grants Typically Guarantee | Over-Delegation Example |
| --- | --- | --- |
| **Action** | Only delegable actions | `read` becomes `update/delete` |
| **Resource** | Specific ID or verifiable resource set | `D-101` becomes `all documents` |
| **Tenant** | Only the authorized tenant | From `T-A` to `T-B` |
| **Field** | Never expose fields outside policy | Grant reading title exposes `bankAccount` |
| **Duration** | Does not exceed source authority TTL/expiry | Granting infinite duration |
| **Context** | Preserves step-up, purpose, status, limits | Skipping case requirement or draft status |
| **Recipient** | Exact designated principal only | Token usable by anyone |
| **Delegation depth** | Cannot pass authority to a third party | Lan re-delegates to Hoa despite prohibition |
| **Quota/amount** | Does not exceed business action caps | Delegating approval of amounts higher than Minh's limit |
| **Obligations** | Never drops masking, audit, approval | Delegate skips audit while delegator must audit |

**Attenuation** means each transfer of authority neither widens the permission set nor relaxes constraints. A grant can be **significantly smaller** than the delegator's authority; that is the goal of least privilege.

### "Read" Is Not an Unconditional Permission

Minh may read `D-101` while working on audit case `C-7`. Because that permission is case-dependent, the grant must not let Lan read the document for arbitrary purposes. Policy may forbid delegating case data altogether, or let Lan read only within a corresponding system-verified case scope.

Never treat a Boolean `canRead=true` as complete if access depends on **context**. A delegator may hold permission to read a normal document yet not open restricted data; nor can a grant strip away field-level constraints.

## 4. Avoid Unintended "Cartesian Product" Merging of Permissions

This is a subtle design flaw when grant-creation UIs support multiple resources and multiple actions.

Suppose Minh holds:

~~~text
(D-101, document.read)      — delegable
(D-102, document.update)    — delegable

Minh does NOT hold:
(D-101, document.update)
(D-102, document.read)
~~~

If the UI stores two independent arrays:

~~~json
{
  "resourceIds": ["D-101", "D-102"],
  "actions": ["document.read", "document.update"]
}
~~~

and the server treats the grant as **every combination**, the grant inadvertently adds both `(D-101, update)` and `(D-102, read)`.

**If an array-style grant represents the product resources × actions, verify EVERY PAIR**:

\[
\forall r\in R,\ \forall a\in A:\ (r,a)\in D_g(t)
\]

A better design stores an explicit list of **resource–action pairs**:

~~~json
{
  "grantedPairs": [
    { "resourceId": "D-101", "action": "document.read" },
    { "resourceId": "D-102", "action": "document.update" }
  ]
}
~~~

Either representation can work if the policy and serializer agree on exact semantics. Never infer permissions by taking the union of actions from one resource and applying them to all others.

## 5. Holding an Action Permission Is Not Enough to "Be Allowed to Delegate"

A system should distinguish:

~~~text
document.read(D-101)           -> allowed to read
document.read.delegate(D-101)  -> allowed to grant read on D-101 to others
document.share(D-101)          -> grants ACL per sharing policy
document.update(D-101)         -> allowed to edit
delegation.create              -> allowed to invoke grant-creation function per role/scope
delegation.revoke              -> allowed to revoke grants per conditions
~~~

These actions can be represented in a role–permission catalog or via a `delegable` attribute computed by the PDP. However, **never let everyone with `document.read` automatically delegate read**, unless that is an explicitly chosen policy.

### Non-Delegable Permissions

Certain permissions should be **non-delegable** by policy:

- `membership.grantRole`, `policy.publish`, IAM configuration changes.
- `document.transferOwnership` if transactions require personal confirmation from the real owner.
- `audit.events.delete` — likely denied to every application actor.
- Approvals in workflows requiring **personal SoD** that forbid acting on behalf.
- Emergency or break-glass credential usage.

These are business/security choices; a system may have special delegation workflows for some admin actions, yet they require **dedicated policies**, independent approvals, TTLs, audits, and preserved SoD.

### Permission to Create Grants Should Not Self-Delegate

If Minh holds `delegation.create` to grant document read access to Lan, that **does not automatically allow** Minh to grant `delegation.create` to Lan. If Lan is allowed to delegate onward, there must be a separate rule for **re-delegation** and depth bounds.

## 6. Four Mandatory Moments to Care About

| Moment | Authorization Question | If Skipped |
| --- | --- | --- |
| **Issue** — create grant | Does delegator **currently hold** delegable authority for exact recipient/action/resource? | Creates over-privileged grant from the start |
| **Use** — exercise grant | Is grant still active? Does actor match recipient? Does issuer still hold authority and resource remain in scope? | Uses stale or revoked grant |
| **Re-delegate** — forward | Does parent grant allow forwarding? Is child a subset within TTL/depth? | Permission amplification across chains |
| **Revoke/expire** | Who may revoke, when, and impact on child grants/jobs/caches? | Permissions persist after basis vanishes |

Without usage-time checks, a grant validly issued yesterday could keep working after the delegator is suspended or the resource moves tenants.

### At Issuance

~~~text
Client:  Minh requests granting document.read(D-101) to Lan for 8 hours.
Server:
  authenticate Minh;
  load D-101 and real tenant;
  verify Minh holds document.read(D-101);
  verify Minh may delegate document.read(D-101);
  verify Lan is eligible in tenant T-A;
  verify TTL, scope, purpose, SoD, and approval;
  persist grant/scope details via transaction + audit.
~~~

### At Usage

~~~text
Client: Lan calls GET /documents/D-101 with grant G-7.
Server:
  authenticate real actor = Lan;
  load G-7 from trusted source;
  verify recipient=Lan, tenant/action/resource match;
  check status, validity, TTL, revocation, and constraints;
  check Minh's delegable authority remains valid
    (per continuous authority policy of this lesson);
  check tenant/field/context/deny and obligations;
  return content only after final Permit.
~~~

**Issuing a grant and using a grant are both requests requiring authorization**, not "row saved so execute away."

## 7. Principal Model: Actor, Delegator, and Effective Subject

A delegation request should capture:

| Identity | Function | Audit Must Retain |
| --- | --- | --- |
| `actorId` | Who is actually sending the request | Yes |
| `delegateId` | Designated recipient of authority | Yes |
| `delegatorId` | Who issued the grant | Yes |
| `effectiveSubjectId` | Party the actor is allowed to represent if impersonation exists | Yes if model uses representation |
| `recipientTenantId` | Tenant scope receiving authority | Yes |
| `grantId` | Specific verified grant record | Yes |
| `parentGrantId` | Basis when re-delegation exists | Yes if supported |

When Lan uses G-7 issued by Minh, **Lan remains the real actor**. Never log as though Minh clicked the button. If a service account handles requests for Lan, log both the service principal and represented subject; never use service privileges to authorize operations outside the grant.

### Delegation Differs from Impersonation

Delegation can let Lan perform `document.read` under a specific grant **without impersonating Minh**. Impersonation is stronger: it changes the effective identity within a controlled session and therefore requires strict scope and auditing. **Header `X-Impersonate-User: minh` creates no authority.**

### Delegation Does Not Make Lan the Owner

A `read(D-101)` grant does not update `document.ownerId`; it does not let Lan `transferOwnership`, `share`, or read sibling documents. Permanent ownership transfer must go through a separate dedicated action.

## 8. Tenant Isolation and Cross-Tenant Delegation

Assume:

- Minh: active `editor` in `T-A`, owner of `D-101`.
- Lan: active `viewer` in `T-A`.
- Hoa: active only in `T-B`.

In **same-tenant delegation**, Minh can grant read to Lan in `T-A` if allowed to delegate. Minh **cannot** grant read on a `T-B` document, nor grant to Hoa in `T-B` by passing a fake `recipientTenantId=T-A`.

~~~text
Every created grant:
  grant.tenantId == resource.tenantId
  issuer membership active in grant.tenantId
  delegate membership/eligibility valid in grant.tenantId
  issuer's source role/owner/grant matches tenant

Otherwise: Deny.
~~~

### What If Business Needs Cross-Tenant Sharing?

Never "disable tenant guards" in general delegation. Build a dedicated **cross-tenant sharing policy** specifying:

- Source tenant and target tenant.
- Permitted resources and actions/fields.
- Specific recipient or verified partner identity.
- Source-side approval and recipient-side conditions if needed.
- TTL/revocation and dual-sided audits per data rules.

**Being allowed to delegate within one tenant does not confer authority to open data to another tenant.** Same-tenant grants and cross-tenant grants are two distinct security contracts.

## 9. SoD and Delegation: Never Delegate to Bypass Controls

In billing, Minh creates expense `E-9` and is barred by policy from self-approving. Minh cannot circumvent this by delegating `expense.approve(E-9)` to another account Minh controls, or using delegation to fill both roles in one transaction.

### Maker–Checker

~~~text
PERMIT expense.approve IF
  approver holds permission in tenant;
  approver is not the creator;
  approver is independent per SoD policy;
  expense is still pending;
  amount/field/context/approval scope valid.
~~~

With delegation, SoD must examine **real actor**, **issuer**, **effective subject**, delegation method, and beneficiary. If policy forbids the maker from influencing the checker's decision, forbid delegating approvals or require a direct independent approver.

### Admin / Auditor Cases

A tenant admin may read configuration yet cannot alter raw audit events. They cannot create a grant `"audit.events.delete"` for an auditor to bypass controls because **the delegator lacks that permission and the action is non-delegable**.

If an admin holds permission to assign roles from a restricted catalog, `membership.grantRole` **is not automatically delegable** to an assistant. Prevent self-escalation loops: **ability to create delegation grants does not imply ability to grant arbitrary permissions or grant-creation powers to others**.

## 10. PEP – PDP – PIP Flow When Issuing and Using Delegation

~~~mermaid
sequenceDiagram
    participant M as Minh / Delegator
    participant E as API / PEP
    participant P as Resource + Membership PIP
    participant D as PDP
    participant G as Grant Store
    participant L as Lan / Delegate
    M->>E: POST /delegations (D-101, read, Lan, TTL)
    E->>E: Authenticate issuer + action delegation.create
    E->>P: Load resource, current delegable authority, recipient
    P-->>E: Verified tenant + action/resource bindings
    E->>D: Evaluate issuance scope
    D-->>E: Permit / Deny / Indeterminate
    alt Issue Permit
        E->>G: Transaction: create scoped grant + audit/outbox
        G-->>E: G-7
    else No Permit
        E-->>M: Do not create grant
    end
    L->>E: GET /documents/D-101 with G-7
    E->>G: Load grant by ID
    G-->>E: Issuer, recipient, scopes, TTL, status
    E->>P: Revalidate issuer authority + recipient + resource
    P-->>E: Current verified facts
    E->>D: Decide action under grant and policy
    D-->>E: Permit / Deny / Indeterminate
    alt Use Permit
        E-->>L: Only permitted fields/resource
    else No Permit
        E-->>L: Do not disclose
    end
~~~

In the diagram, the PIP returns **delegable** permissions per action **and per resource**, not a simple `isOwner` Boolean. The PDP evaluates static/dynamic constraints; the server-side PEP ensures **the action does not run** without a trusted final Permit.

### Division of Responsibilities

| Component | Responsibility |
| --- | --- |
| **PAP** | Governs which actions are delegable, TTLs, scope dimensions, SoD, versions |
| **PIP** | Loads real resources, current authority, memberships, grant chains, and denies |
| **PDP** | Decides issue/use/revoke, combining RBAC/ABAC/ReBAC/context |
| **PEP** | Intercepts requests, enforces fields/actions, obligations, and side effects |
| **Grant store** | Stores immutable provenance/issuer, scope, status, expiry, version |
| **Audit service** | Records requests/decisions/executions and who exercised delegated authority |

**A grant-issuance Permit from the PDP is not a Permit for every future use.** Grants can be revoked, expire, or stop meeting resource policies.

## 11. What Data Must a Grant Record Store?

A reference record:

~~~json
{
  "grantId": "G-7",
  "tenantId": "T-A",
  "issuerId": "user-minh",
  "recipientId": "user-lan",
  "grantedPairs": [
    { "resourceId": "D-101", "action": "document.read" }
  ],
  "validFrom": "2026-11-28T08:00:00Z",
  "expiresAt": "2026-11-28T16:00:00Z",
  "status": "active",
  "allowRedelegation": false,
  "parentGrantId": null,
  "purpose": "temporary-project-review",
  "policyVersion": "delegation.v3",
  "createdByActorId": "user-minh"
}
~~~

Times and IDs are illustrative. Grants should capture:

- **Authority source:** issuer, parent grant (if any), resource/action, and how authority was verified at issuance.
- **Bounds:** tenant, resource–action pairs, validity window, recipient, purpose, field/data level, quotas, depth.
- **Lifecycle:** status, revocation time, revoker, reason, version.
- **Policy:** policy version/digest so decisions remain auditable.

`purpose` or `allowRedelegation` sent by the requester are merely **proposals**; the server must evaluate policy and persist **approved values**. Never trust a client-constructed JSON grant as proof of authority.

### Subject Binding

A grant with `recipientId=user-lan` must be used by **authenticated Lan**. Knowing `grantId` alone is insufficient. If intentionally using a bearer capability allowing whoever holds the token to use it, that is a **different threat model**, requiring audience, token protection, anti-replay/expiry, revocation, and explicit acceptance policies; never accidentally turn a subject-bound grant into a bearer token.

## 12. TypeScript: Defining Delegable Authority by **Pair**

The following example builds a testable policy. All `Authority` and `Membership` data are assumed verified by server/PIP from trusted sources.

~~~ts
type Action =
  | "document.read"
  | "document.comment"
  | "document.update"
  | "document.delete"
  | "document.transferOwnership"
  | "membership.grantRole"
  | "policy.publish";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
};

type AuthorityBinding = {
  resourceId: string;
  action: Action;
  canDelegate: boolean;
  expiresAtMs: number | null;
};

type IssuerAuthority = {
  userId: string;
  tenantId: string;
  active: boolean;
  canIssueDelegation: boolean;
  bindings: readonly AuthorityBinding[];
};

type ScopedPair = {
  resourceId: string;
  action: Action;
};

type GrantDraft = {
  tenantId: string;
  issuerId: string;
  recipientId: string;
  pairs: readonly ScopedPair[];
  expiresAtMs: number;
  allowRedelegation: boolean;
};

type Grant = GrantDraft & {
  id: string;
  status: "active" | "revoked";
  validFromMs: number;
  parentGrantId: string | null;
  version: number;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const NON_DELEGABLE: ReadonlySet<Action> = new Set([
  "document.delete",
  "document.transferOwnership",
  "membership.grantRole",
  "policy.publish"
]);

// PIP must include only bindings computed from
// role + object-level + tenant + context per current policy.
function hasDelegableBinding(
  authority: IssuerAuthority,
  pair: ScopedPair,
  expiresAtMs: number
): boolean {
  return authority.bindings.some(binding =>
    binding.resourceId === pair.resourceId &&
    binding.action === pair.action &&
    binding.canDelegate &&
    (binding.expiresAtMs === null ||
      expiresAtMs <= binding.expiresAtMs)
  );
}

function decideIssueGrant(input: {
  actor: Actor;
  draft: GrantDraft;
  issuerAuthority: IssuerAuthority | null;
  recipientMembership: Membership | null;
  nowMs: number;
}): Decision {
  const { actor, draft, issuerAuthority, recipientMembership, nowMs } =
    input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated || draft.issuerId !== actor.id) {
    return deny("ISSUER_IDENTITY_MISMATCH");
  }
  if (!issuerAuthority ||
      !issuerAuthority.active ||
      !issuerAuthority.canIssueDelegation ||
      issuerAuthority.userId !== actor.id ||
      issuerAuthority.tenantId !== draft.tenantId) {
    return deny("ISSUER_LACKS_DELEGATION_AUTHORITY");
  }
  if (!recipientMembership ||
      recipientMembership.userId !== draft.recipientId ||
      recipientMembership.tenantId !== draft.tenantId ||
      recipientMembership.status !== "active" ||
      draft.recipientId === actor.id) {
    return deny("INVALID_RECIPIENT_OR_TENANT");
  }

  // Sample policy: no redelegation and max 48 hours.
  const MAX_TTL_MS = 48 * 60 * 60 * 1000;
  if (!Number.isSafeInteger(nowMs) ||
      !Number.isSafeInteger(draft.expiresAtMs) ||
      draft.expiresAtMs <= nowMs ||
      draft.expiresAtMs - nowMs > MAX_TTL_MS ||
      draft.allowRedelegation) {
    return deny("INVALID_EXPIRY_OR_REDELEGATION");
  }
  if (draft.pairs.length === 0 || draft.pairs.length > 20) {
    return deny("INVALID_SCOPE_SIZE");
  }

  const seen = new Set<string>();
  for (const pair of draft.pairs) {
    const key = pair.resourceId + "|" + pair.action;
    if (!pair.resourceId || seen.has(key)) {
      return deny("DUPLICATE_OR_EMPTY_RESOURCE");
    }
    seen.add(key);

    if (NON_DELEGABLE.has(pair.action)) {
      return deny("ACTION_NON_DELEGABLE");
    }
    if (!hasDelegableBinding(issuerAuthority, pair, draft.expiresAtMs)) {
      return deny("SCOPE_EXCEEDS_ISSUER_AUTHORITY");
    }
  }
  return { effect: "Permit", ruleId: "issue-attenuated-grant.v1" };
}
~~~

### Why Is `AuthorityBinding` a Pair?

If the issuer holds `read(D-101)` and `update(D-102)`, `hasDelegableBinding` **never synthesizes** `update(D-101)` or `read(D-102)`. Every granted pair must match an individual binding computed and verified by the PIP/PDP.

### Code Limitations

1. `IssuerAuthority` is an **evaluated authority result from a trusted source**, not client JSON. TypeScript types do not verify data provenance.
2. `hasDelegableBinding` represents only the evaluated `canDelegate` decision; adapters must enforce object owner/grant, role, classification, tenant, and restrictions when building bindings.
3. The code forbids delegating `document.delete`, `transferOwnership`, role management, and policy publish; this list is a **choice of the example**.
4. If grant issuance requires step-up, review, case, or currency caps, add them to policy prior to Permit.
5. Issuance must use transactions/locks to prevent issuer authority or resources from changing between evaluation and persistence.
6. A delegate lacking an `editor` role does not invalidate a read grant; the recipient needs **identity/membership and eligibility per policy**, not necessarily the delegated permission beforehand.

## 13. TypeScript: **Usage** Decisions Never Blindly Trust Old Grants

When Lan uses a grant, the server loads the grant from the database and checks Minh's live authority and all remaining conditions.

~~~ts
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
  classification: "normal" | "restricted";
  version: number;
};

type UseContext = {
  nowMs: number;
  verifiedTenantId: string;
  explicitDeny: boolean | null;
  obligationsSatisfied: boolean;
  trustedGrantVersionCurrent: boolean;
};

function decideDelegatedAction(input: {
  actor: Actor;
  action: string;
  document: Document;
  grant: Grant | null;
  recipientMembership: Membership | null;
  issuerCurrentAuthority: IssuerAuthority | null;
  context: UseContext;
}): Decision {
  const {
    actor, action, document, grant, recipientMembership,
    issuerCurrentAuthority, context
  } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!grant || !context.trustedGrantVersionCurrent ||
      grant.status !== "active" ||
      grant.parentGrantId !== null ||
      grant.allowRedelegation ||
      grant.recipientId !== actor.id ||
      grant.tenantId !== document.tenantId ||
      context.verifiedTenantId !== document.tenantId) {
    return deny("GRANT_OR_SCOPE_INVALID");
  }
  if (!recipientMembership ||
      recipientMembership.userId !== actor.id ||
      recipientMembership.tenantId !== document.tenantId ||
      recipientMembership.status !== "active") {
    return deny("RECIPIENT_NOT_ELIGIBLE");
  }
  if (!Number.isSafeInteger(context.nowMs) ||
      context.nowMs < grant.validFromMs ||
      context.nowMs >= grant.expiresAtMs) {
    return deny("GRANT_EXPIRED_OR_NOT_YET_VALID");
  }
  if (context.explicitDeny !== false ||
      !context.obligationsSatisfied) {
    return deny("DENY_OR_OBLIGATION_UNVERIFIED");
  }

  // Only actions permitted for delegation by policy can be used.
  if (action !== "document.read" &&
      action !== "document.comment" &&
      action !== "document.update") {
    return deny("ACTION_NOT_DELEGABLE");
  }
  const pair: ScopedPair = { resourceId: document.id, action };
  if (!grant.pairs.some(p =>
        p.resourceId === pair.resourceId && p.action === pair.action)) {
    return deny("ACTION_OR_RESOURCE_OUTSIDE_GRANT");
  }
  if (!issuerCurrentAuthority ||
      !issuerCurrentAuthority.active ||
      !issuerCurrentAuthority.canIssueDelegation ||
      issuerCurrentAuthority.userId !== grant.issuerId ||
      issuerCurrentAuthority.tenantId !== document.tenantId ||
      !hasDelegableBinding(
        issuerCurrentAuthority, pair, context.nowMs + 1
      )) {
    return deny("ISSUER_NO_LONGER_HAS_DELEGABLE_AUTHORITY");
  }

  // This example forbids delegating restricted documents.
  if (document.classification !== "normal") {
    return deny("RESTRICTED_DOCUMENT_NOT_DELEGABLE");
  }
  if (action === "document.update" &&
      document.status !== "draft") {
    return deny("UPDATE_REQUIRES_DRAFT");
  }

  return { effect: "Permit", ruleId: "use-current-delegation.v1" };
}
~~~

**Note:** `hasDelegableBinding(..., nowMs + 1)` checks that the binding has not expired at usage time; real implementations should use a dedicated `isAuthorityCurrentAt(t)` helper to avoid large-number boundary overflow and clearly express interval semantics. For write actions, adapters must re-verify authority, grant, versions, and state at **commit time** per defined consistency.

### Recipient Permissions and Delegator Permissions Differ

This function **does not require** Lan's role to contain `document.update`. If policy permits delegating updates, Lan can receive specific update access via grant **when Minh holds update and is permitted to delegate it**, even though Lan's normal role is viewer. Still, Lan must be authenticated, match tenant and grant, and the action must not violate SoD or resource constraints. If a product forbids delegating updates to viewers, add an independent **recipient eligibility rule**.

### An Important Exception: Special Non-Delegable Privileges

Minh may hold permission to read restricted documents solely for an **audit case assigned strictly to Minh**. If the case forbids delegation, the PIP must not emit `canDelegate=true` for that binding. Never rely on Minh currently holding read permission to override the **non-delegable** nature of that source authority.

## 14. API PEP: Grants Must Be Resolved Server-Side

~~~ts
async function readDocumentByDelegation(
  request: Request,
  documentId: string,
  grantId: string
) {
  // auth, db, pip, audit, and response are illustrative APIs.
  const actor = await requireAuthenticatedActor(request);

  let document: Document | null;
  let grant: Grant | null;
  let recipientMembership: Membership | null;
  let issuerCurrentAuthority: IssuerAuthority | null;

  try {
    // Resolve resource and grant from trusted sources.
    document = await db.findDocument(documentId);
    if (!document) return notFound();
    grant = await db.findGrantById(grantId);
    if (!grant) return notFound();

    recipientMembership = await pip.loadMembership({
      userId: actor.id,
      tenantId: document.tenantId
    });
    issuerCurrentAuthority = await pip.loadCurrentIssuerAuthority({
      issuerId: grant.issuerId,
      tenantId: document.tenantId,
      documentId: document.id,
      actions: ["document.read"]
    });
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDelegatedAction({
    actor: { id: actor.id, authenticated: true },
    action: "document.read",
    document,
    grant,
    recipientMembership,
    issuerCurrentAuthority,
    context: {
      nowMs: Date.now(),
      verifiedTenantId: document.tenantId,
      explicitDeny: await pip.loadApplicableDeny({
        actorId: actor.id,
        issuerId: grant.issuerId,
        grantId,
        documentId
      }),
      obligationsSatisfied: await audit.prepareMandatoryReadAudit({
        actorId: actor.id,
        issuerId: grant.issuerId,
        tenantId: document.tenantId,
        documentId,
        grantId
      }),
      trustedGrantVersionCurrent: await db.isGrantVersionCurrent(grant)
    }
  });

  if (decision.effect !== "Permit") {
    return notFoundOrForbidden();
  }

  // Never serialize full database entities or secret fields.
  return ok(await buildAuthorizedDocumentView({
    actorId: actor.id,
    document,
    grant,
    action: "document.read"
  }));
}
~~~

This is **pseudocode**. In a real implementation:

- PIP/PDP/audit errors during context loading must also be caught and handled **without returning data**; `isGrantVersionCurrent` must not trust stale caches.
- `prepareMandatoryReadAudit` must genuinely satisfy policy-required obligations; returning `true` merely because "a sink is up" is insufficient if durable auditing is required.
- Check **field-level** access post-Permit; a document-read grant does not automatically expose salary, secrets, or `bankAccount`.
- When resources/roles/grants change between check and data return, enforce snapshot/freshness levels suited to risk.
- To avoid leaking existence of resources in other tenants, use scoped lookups and uniform `404` responses.

Never use a grant token as the source of `actorId`, `tenantId`, or `issuerAuthority`. The grant ID is only a lookup key; policy decides permission.

## 15. SQL: Storing Grants and Per-Pair Scopes

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active','suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft','approved','archived')),
    classification TEXT NOT NULL CHECK (
      classification IN ('normal','restricted')
    ),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE delegation_grants (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    issuer_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active','revoked')),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    allow_redelegation BOOLEAN NOT NULL DEFAULT FALSE,
    parent_grant_id TEXT,
    version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revoked_at TIMESTAMPTZ,
    revoked_by TEXT,
    PRIMARY KEY (tenant_id, id),
    CHECK (issuer_id <> recipient_id),
    CHECK (valid_from < expires_at),
    CHECK (allow_redelegation = FALSE),
    CHECK (parent_grant_id IS NULL),
    FOREIGN KEY (tenant_id, issuer_id)
      REFERENCES tenant_memberships(tenant_id, user_id),
    FOREIGN KEY (tenant_id, recipient_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE delegation_scope_pairs (
    tenant_id TEXT NOT NULL,
    grant_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    action_name TEXT NOT NULL CHECK (
      action_name IN ('document.read','document.comment','document.update')
    ),
    PRIMARY KEY (tenant_id, grant_id, resource_id, action_name),
    FOREIGN KEY (tenant_id, grant_id)
      REFERENCES delegation_grants(tenant_id, id),
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES documents(tenant_id, id)
);
~~~

**This schema supports only single-hop grants**, disallowing re-delegation (via `CHECK parent_grant_id IS NULL`). If a system needs delegation chains, add parent foreign keys and loop/depth/scope validations; never drop constraints and assume safety.

### What the Database Protects on Its Own

- Grant and scope share the same tenant via **composite foreign keys**.
- Grant issuer/recipient have membership rows in that tenant.
- No self-issuance in this model.
- Action scope is restricted to an allowlist.
- TTL has a valid time range.

### What the Schema Does Not Guarantee

- Memberships are truly **active** at issuance and usage time.
- Issuer holds **permission and `canDelegate`** for each `(resource, action)` pair.
- Recipient satisfies eligibility, purpose, case, or SoD.
- Grant duration does not exceed policy limits or source authority.
- Resource remains normal/draft and within valid scope.
- Grant is not created concurrently with revoking issuer authority.
- Complete auditing, field projection, obligations, and consistency policies.

Those must be enforced by PEP/PDP/PIP, transactions, and entitlement governance.

## 16. SQL: Querying Active Grants

Example query checking only **scope, tenant, actor, TTL, and membership**, not yet the final decision:

~~~sql
SELECT 1
FROM delegation_grants AS g
JOIN delegation_scope_pairs AS s
  ON s.tenant_id = g.tenant_id
 AND s.grant_id = g.id
JOIN documents AS d
  ON d.tenant_id = s.tenant_id
 AND d.id = s.resource_id
JOIN tenant_memberships AS recipient_m
  ON recipient_m.tenant_id = g.tenant_id
 AND recipient_m.user_id = g.recipient_id
JOIN tenant_memberships AS issuer_m
  ON issuer_m.tenant_id = g.tenant_id
 AND issuer_m.user_id = g.issuer_id
WHERE g.tenant_id = :verified_tenant_id
  AND g.id = :grant_id
  AND g.recipient_id = :authenticated_actor_id
  AND d.id = :verified_document_id
  AND s.action_name = :canonical_action
  AND g.status = 'active'
  AND g.allow_redelegation = FALSE
  AND g.parent_grant_id IS NULL
  AND g.valid_from <= CURRENT_TIMESTAMP
  AND g.expires_at > CURRENT_TIMESTAMP
  AND recipient_m.status = 'active'
  AND issuer_m.status = 'active'
LIMIT 1;
~~~

A returned row **does not prove the issuer still holds `canDelegate`** on the document. Live authority evaluation and context/deny checks are still needed; never rely on this query alone to permit updates.

### Never Look Up Grants by Recipient While Omitting Resource

~~~sql
-- WRONG: proves only that the actor holds some grant.
SELECT 1
FROM delegation_grants
WHERE recipient_id = :actor_id
  AND status = 'active';
~~~

A matching row fails to state **which action** or **which resource** was granted. An attacker can swap document IDs in the path. This is a form of BOLA/IDOR when enforcement skips the grant–resource pair.

## 17. Transactions, Revocation, and TOCTOU

A Permit decision at T1 may no longer hold at T2:

~~~text
T1: Minh still holds permission to delegate update D-101; Lan holds G-7.
T2: Admin revokes Minh's editor role or Minh revokes G-7.
T3: Lan's update request already passed PDP at T1 and proceeds to write.

Without commit-time verification, Lan could edit without authority.
~~~

### Conditional Update: Binding Grant and Resource

Example `document.update` executed by a delegate:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :verified_document_id
  AND d.classification = 'normal'
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM delegation_grants AS g
    JOIN delegation_scope_pairs AS s
      ON s.tenant_id = g.tenant_id
     AND s.grant_id = g.id
    JOIN tenant_memberships AS recipient_m
      ON recipient_m.tenant_id = g.tenant_id
     AND recipient_m.user_id = g.recipient_id
    JOIN tenant_memberships AS issuer_m
      ON issuer_m.tenant_id = g.tenant_id
     AND issuer_m.user_id = g.issuer_id
    WHERE g.tenant_id = d.tenant_id
      AND g.id = :verified_grant_id
      AND g.recipient_id = :authenticated_actor_id
      AND s.resource_id = d.id
      AND s.action_name = 'document.update'
      AND g.status = 'active'
      AND g.version = :expected_grant_version
      AND g.valid_from <= CURRENT_TIMESTAMP
      AND g.expires_at > CURRENT_TIMESTAMP
      AND recipient_m.status = 'active'
      AND issuer_m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

**Warning:** This example intentionally shows only a **write-point guard**, insufficient for production:

- `:validated_title` must pass schema validation and a field allowlist. Never use `document.update` to alter `ownerId`, `tenantId`, approval state, or unauthorized sensitive fields. Approval must use a dedicated `document.approve` action with SoD if business requires.
- The query does not check **issuer current delegable authority**, denies, step-up, case, field-level, or obligations. Those must be evaluated and bound via transactions/snapshots or a defined consistency mechanism.
- `EXISTS` and version alone do not prevent all races with another transaction revoking roles or grants; isolation/locks/versions must match revocation targets.
- If UPDATE returns **0 rows**, never return success or emit an "approved" event.

### Revoking a Grant via a Dedicated Action

~~~sql
UPDATE delegation_grants
SET status = 'revoked',
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by = :authenticated_revoker_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :grant_id
  AND status = 'active'
RETURNING id, version;
~~~

**This SQL does not check who is allowed to revoke.** Execute only after the PEP/PDP verifies the actor is the issuer or a principal holding `delegation.revoke` per policy, in the right tenant/scope, with transactions preventing bypasses. Revoke behavior should be **idempotent per contract**, separately audited, and invalidate caches/derived credentials.

### Single-Use or Quota-Limited Grants

If a grant allows one approval, checking `uses < maxUses` followed by a separate UPDATE races under concurrent requests. Use an **atomic conditional update** to increment the counter and consume the grant in the same transaction prior to execution (or equivalent), paired with idempotency for retries. Sensitive SoD actions should be **non-delegable**, even with counters.

## 18. Onward Delegation Chains: Never Escalate Across Steps

A chain:

~~~text
Minh (owner, holds read + delegate-read)
   |
   | Grant G-1: Lan read D-101, TTL 8h
   v
Lan
   |
   | Grant G-2: Hoa read D-101, TTL 2h
   v
Hoa
~~~

If `G-1.allowRedelegation=false`, **G-2 must Deny**. If policy permits controlled re-delegation, enforce:

1. Parent grant allows forwarding that action.
2. Lan holds `delegation.redelegate` or equivalent permission.
3. Scope of `G-2` is a **subset** of `G-1` across resources, actions, fields, tenant, purpose, and context.
4. `G-2.expiresAt` is **no later than** `G-1.expiresAt`.
5. Depth does not exceed max; grant graph has no cycles.
6. Revoking `G-1` invalidates all descendants `G-2...` per policy.
7. Audits preserve **the entire issuer chain** and real actor, not only the leaf grant.

### Subset Properties of a Chain

~~~text
Source:    { read D-101, read D-102 }, TTL 48h
Grant G-1: { read D-101 }, TTL 8h
Grant G-2: { read D-101 }, TTL 2h         -> May be valid.
Grant G-3: { update D-101 }, TTL 2h       -> Exceeds action.
Grant G-4: { read D-101 }, TTL 24h        -> Exceeds G-1 duration.
Grant G-5: { read D-201 }, TTL 1h         -> Exceeds resource.
~~~

**There is no exception allowing onward delegation merely because a delegate holds an admin role in another tenant.** Each step must preserve tenant, action, resource, and all parent constraints; if the source policy forbids re-delegation, stop.

### Cannot Escalate by Arbitrarily Combining Multiple Grants

Lan holds two grants:

~~~text
G-1: read D-101
G-2: comment D-102
~~~

They must never combine into **read + comment on both D-101 and D-102**. Every execution must rely on at least one valid grant chain proving **the exact action–resource pair** (or a clearly defined grant-combining policy). Never authorize via `hasReadGrant || hasCommentGrant` and extrapolate update permission from it.

## 19. Revocation of Source Authority, Expiration, and Consistency

A grant can lose validity when:

- Issuer directly revokes.
- Recipient loses membership or is suspended.
- Issuer has role, owner, project membership, or `canDelegate` revoked.
- Resource changes owner, tenant, parent, or classification.
- A parent grant is revoked/expired.
- A new policy version prohibits delegating that action type.
- Purpose/case/approval closes or step-up expires.
- A mandatory deny is added to the resource.

### Continuous Authorization vs. Snapshot Authorization

Two common models:

| Model | Meaning | What Must Be Handled |
| --- | --- | --- |
| **Continuous/current authority** | Grant remains usable while issuer still holds corresponding permission and `canDelegate` | Requires PIP/freshness lookup or version at use/commit |
| **Snapshot/capability with TTL** | Permission may survive until expiry per policy, even if issuer authority later changes | Slow-revocation risk, short TTL, revocation lists, and clear bounds |

The main example in this lesson uses **continuous authority** for risky data/actions. If choosing snapshots, never claim "issuer role was revoked so every grant loses effect immediately" without a mechanism genuinely enforcing it.

### Caches and Tokens

Decision caching must account for:

~~~text
delegate actor
issuer + current authority version
grant ID/version/status/parent chain
resource + tenant + action/field
context + policy version
TTL/revocation state
~~~

If a signed token carries a grant without server verification on every request, revocation may not take effect immediately. Use **short-lived tokens**, online introspection, key rotation/revocation, or other threat-model-aligned mechanisms. **A valid signature is not proof that authority remains active.**

## 20. Delegation in Services, Background Jobs, and Exports

### Confused Deputy

~~~text
1. Lan holds only a grant to read D-101.
2. Lan calls export service, passing tenant=T-A and filter=all.
3. Worker runs using a service account with SELECT on all documents.
4. Worker exports D-101, D-102, D-103, and even T-B documents.
=> Worker's technical privileges were substituted for Lan's grant scope.
~~~

A job must preserve:

- Verified real actor, issuer/grant provenance, action, and tenant.
- **Exact permitted resource and field sets**, not merely a `hasDelegation` Boolean.
- Policy freshness/re-evaluation when the worker executes and when files are downloaded.
- Grant scope and expiry; never let jobs live indefinitely post-revocation.
- Separate audits for job creation, execution, download, and failures.

**Holding `document.read` does not grant `report.export`.** To delegate exports, place the export action in the delegable catalog/policy with data caps, fields, TTL, and obligations; never use a read grant to dump an entire tenant.

### Service-to-Service

Service A authenticating via mTLS to Service B does not mean every request from A is authorized for arbitrary grants. B must receive an **integrity-verified request context** binding actor/tenant/action/resource and delegation, then enforce within its trusted service boundary. Never trust an unauthenticated `X-Delegated-User` header.

### Async Approvals

An approval delegation was accepted while the grant was active, yet the worker executes after the grant expires. Explicitly decide **when authority is locked in, when re-evaluation is required**, and handle idempotency/transactions. For sensitive financial actions, never treat enqueue-time grant validity as permanent Permit at commit time.

## 21. Auditing and Privacy in Delegation

Audits should answer three questions:

1. **Who granted what authority to whom, based on which source?**
2. **Who actually used the grant to perform what action, on which object?**
3. **Is the grant/authority still active or revoked; did side effects commit?**

### Grant Issuance Event

~~~json
{
  "event": "delegation.grant_issued",
  "grantId": "G-7",
  "actorId": "user-minh",
  "issuerId": "user-minh",
  "recipientId": "user-lan",
  "tenantId": "T-A",
  "scope": [
    { "resourceId": "D-101", "action": "document.read" }
  ],
  "policyId": "issue-attenuated-grant.v1",
  "effect": "Permit",
  "executionOutcome": "Succeeded",
  "expiresAt": "2026-11-28T16:00:00Z"
}
~~~

### Grant Usage Event

~~~json
{
  "event": "delegation.grant_used",
  "requestId": "req-701",
  "actorId": "user-lan",
  "issuerId": "user-minh",
  "recipientId": "user-lan",
  "grantId": "G-7",
  "tenantId": "T-A",
  "action": "document.read",
  "resourceId": "D-101",
  "policyId": "use-current-delegation.v1",
  "effect": "Deny",
  "reasonCode": "ISSUER_NO_LONGER_HAS_DELEGABLE_AUTHORITY",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

**Never log tokens, plaintext secrets, or full document contents into audits.** If a grant carries sensitive purpose/case details, keep only minimal metadata and restrict log read permissions. Separate **Permit decision** from **Succeeded/Conflict execution**; pre-commit Permit never proves side effects occurred.

### Monitoring Signals

- Attempts to create grants exceeding action/resource/tenant/TTL.
- Grants denied because issuer lost authority or recipient became ineligible.
- Grants lacking issuer/provenance or showing anomalous status.
- Re-delegation attempts when chains are forbidden or exceed depth.
- PIP/PDP/Grant Store errors and stale decision counts.
- Volume of resources read/exported via delegation compared to scope.
- **Count of side effects executed without a valid final Permit must equal 0.**

## 22. Common Security Mistakes

| Mistake | Risk | Protection |
| --- | --- | --- |
| Read permission implies permission to delegate read | Unintended sharing | Separate `canDelegate` permission |
| Holding `delegation.create` lets user grant any action | Privilege escalation | Verify every action–resource pair |
| Taking union of actions across multiple resources | Creates rights outside source set | Verify each pair individually |
| Reading issuer role from request body | Privilege spoofing | Verified PIP/DB sources |
| Matching recipient ID solely inside unverified token | Stolen or forged grant usage | Actor authentication + binding |
| Allowing `delete/transfer/roleGrant` via read grant | Function-level bypass | Non-delegable allowlists |
| Skipping resource tenant check | Cross-customer access | Tenant from resource truth |
| Ignoring source TTL/expiry | Authority outlives issuer | Bound expiry |
| Skipping issuer recheck at use | Using authority post-revocation | Live authority per policy |
| Using revoked grant from cache | Stale Permit | Versioning/introspection/invalidation |
| Allowing Lan to re-delegate by default | Unintended chain growth | Default non-redelegation |
| Checking only first grant in a batch | Updating out-of-scope resources | Per-item policy |
| Using read grant to export | Bulk data leak | Separate export permission |
| Testing HTTP response alone | DB/events/files still mutated | Assert side effects |
| Grant substitutes for real owner | Breaks ownership and SoD | Separate grants from ownership transfer |
| Service credential acts as user permission | Confused deputy | Propagate authenticated scope |

## 23. Test Decision Matrix

**Sample fixtures:**

- Minh: active editor in `T-A`, holds `read(D-101)` and `comment(D-101)`; policy allows delegating only `read(D-101)`.
- Lan: active member in `T-A`, lacks direct update permission on `D-101`.
- Hoa: active member in `T-B`, lacks membership in `T-A`.
- `D-101`: tenant `T-A`, classification normal.
- `D-102`: tenant `T-A`, yet Minh has no read permission.
- `D-201`: tenant `T-B`.
- Grant `G-7`: Minh → Lan, strictly `read(D-101)`, active, within TTL, no re-delegation.

| Request | Expected | Reason |
| --- | --- | --- |
| Minh creates G-7 read D-101, 8h TTL | **May Permit** | Valid delegable pair, tenant, TTL |
| Minh creates grant to update D-101 | **Deny** | Lacks delegable update permission |
| Minh delegates comment D-101 | **Deny** in sample policy | Holds comment yet policy forbids delegating it |
| Minh delegates read D-102 | **Deny** | Lacks source permission |
| Minh delegates read D-201 | **Deny** | Wrong tenant/resource |
| Minh delegates read D-101 for 30 days | **Deny** | TTL exceeds limit |
| Minh delegates to user lacking membership | **Deny** | Recipient ineligible |
| Lan uses G-7 to read D-101 | **Permit** if issuer/context remain valid | Action/resource within grant |
| Lan uses G-7 to update D-101 | **Deny** | Action outside grant |
| Lan uses G-7 to read D-102 | **Deny** | Resource out of scope |
| Hoa uses G-7 ID | **Deny** | Grant not bound to Hoa |
| Minh revokes G-7, Lan uses it | **Deny** | Status/version revoked |
| Minh is suspended, Lan uses G-7 | **Deny** per continuous authority | Issuer lost authority |
| D-101 changes classification to restricted | **Deny** per sample policy | Grant cannot bypass classification |
| Lan creates G-8 from G-7 for Hoa | **Deny** | Re-delegation forbidden |
| Read grant D-101 returns `bankAccount` | **Deny field** | Field-level still enforced |
| PDP or PIP timeout | **Do not execute** | Fail closed |
| Minh has update(D-102) and read(D-101), requests both actions for both resources | **Deny** | Resource×action product yields invalid pairs |
| Issuer role revoked between PDP and UPDATE | **No unauthorized commit** | Anti-TOCTOU |

### TypeScript Unit Tests with `node:test`

Assumes importing types, `decideIssueGrant`, and `decideDelegatedAction` from sections 12–13:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const issuer: Actor = { id: "minh", authenticated: true };
const lan: Actor = { id: "lan", authenticated: true };
const recipient: Membership = {
  userId: "lan", tenantId: "T-A", status: "active"
};
const authority: IssuerAuthority = {
  userId: "minh",
  tenantId: "T-A",
  active: true,
  canIssueDelegation: true,
  bindings: [
    { resourceId: "D-101", action: "document.read",
      canDelegate: true, expiresAtMs: now + 100_000 },
    { resourceId: "D-101", action: "document.comment",
      canDelegate: false, expiresAtMs: now + 100_000 }
  ]
};
const draft: GrantDraft = {
  tenantId: "T-A", issuerId: "minh", recipientId: "lan",
  pairs: [{ resourceId: "D-101", action: "document.read" }],
  expiresAtMs: now + 50_000, allowRedelegation: false
};
const grant: Grant = {
  ...draft, id: "G-7", status: "active",
  validFromMs: now - 1000, parentGrantId: null, version: 1
};
const document: Document = {
  id: "D-101", tenantId: "T-A", ownerId: "minh",
  status: "draft", classification: "normal", version: 1
};
const context: UseContext = {
  nowMs: now,
  verifiedTenantId: "T-A",
  explicitDeny: false,
  obligationsSatisfied: true,
  trustedGrantVersionCurrent: true
};

function issue(overrides: Partial<{
  draft: GrantDraft;
  issuerAuthority: IssuerAuthority | null;
  recipientMembership: Membership | null;
}>= {}) {
  return decideIssueGrant({
    actor: issuer,
    draft: overrides.draft ?? draft,
    issuerAuthority: overrides.issuerAuthority === undefined
      ? authority : overrides.issuerAuthority,
    recipientMembership: overrides.recipientMembership === undefined
      ? recipient : overrides.recipientMembership,
    nowMs: now
  }).effect;
}

function use(overrides: Partial<{
  actor: Actor;
  action: string;
  grant: Grant;
  document: Document;
  issuerCurrentAuthority: IssuerAuthority | null;
  recipientMembership: Membership | null;
  context: UseContext;
}> = {}) {
  return decideDelegatedAction({
    actor: overrides.actor ?? lan,
    action: overrides.action ?? "document.read",
    grant: overrides.grant ?? grant,
    document: overrides.document ?? document,
    issuerCurrentAuthority:
      overrides.issuerCurrentAuthority === undefined
        ? authority : overrides.issuerCurrentAuthority,
    recipientMembership: overrides.recipientMembership === undefined
      ? recipient : overrides.recipientMembership,
    context: overrides.context ?? context
  }).effect;
}

test("issuing read for valid pair and TTL returns Permit", () => {
  assert.equal(issue(), "Permit");
});

test("never issues action issuer lacks or cannot delegate", () => {
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "document.update" }
    ] }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "document.comment" }
    ] }
  }), "Deny");
});

test("never combines action/resource pairs outside source authority", () => {
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "document.read" },
      { resourceId: "D-102", action: "document.read" }
    ] }
  }), "Deny");
});

test("role grant and policy publish are non-delegable", () => {
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "membership.grantRole" }
    ] }
  }), "Deny");
});

test("wrong tenant recipient, excessive TTL, and redelegation Deny", () => {
  assert.equal(issue({
    recipientMembership: { ...recipient, tenantId: "T-B" }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, expiresAtMs: now + 60 * 60 * 1000 * 72 }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, allowRedelegation: true }
  }), "Deny");
});

test("Lan can only use read on D-101 within scope", () => {
  assert.equal(use(), "Permit");
  assert.equal(use({ action: "document.update" }), "Deny");
  assert.equal(use({
    document: { ...document, id: "D-102" }
  }), "Deny");
});

test("others cannot use Lan's grant", () => {
  assert.equal(use({
    actor: { id: "hoa", authenticated: true }
  }), "Deny");
});

test("revoked/expired grant or issuer losing authority", () => {
  assert.equal(use({
    grant: { ...grant, status: "revoked" }
  }), "Deny");
  assert.equal(use({
    context: { ...context, nowMs: grant.expiresAtMs }
  }), "Deny");
  assert.equal(use({
    issuerCurrentAuthority: { ...authority, active: false }
  }), "Deny");
});

test("different tenant, restricted, deny, or failed obligations", () => {
  assert.equal(use({
    document: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(use({
    document: { ...document, classification: "restricted" }
  }), "Deny");
  assert.equal(use({
    context: { ...context, explicitDeny: true }
  }), "Deny");
  assert.equal(use({
    context: { ...context, obligationsSatisfied: false }
  }), "Deny");
});

test("disallowed delegation chain", () => {
  assert.equal(use({
    grant: { ...grant, parentGrantId: "G-parent" }
  }), "Deny");
});
~~~

**Limitations of unit tests:** functions assume inputs are already trusted. These tests do not prove real repositories load grants, issuer authority, revocation states, or race-proof transactions properly. Integration tests calling real APIs and asserting DB/side effects are required.

## 24. Integration Testing and Fault Injection

| Scenario | What to Verify |
| --- | --- |
| Attacker tampers with `issuerId`/`recipientId` in body | Server ignores client-declared actor, creates no grant |
| IDOR: using grant on another document ID | Returns no data and performs no updates |
| Cross-tenant resource and recipient | Zero out-of-tenant grant/resource rows touched |
| Actions × resources product | Every out-of-scope pair is rejected |
| Unexpired grant yet issuer suspended | No Permit under continuous authority |
| Issuer loses owner/project access | Delegate cannot reuse stale grant beyond authority |
| Recipient suspended | Cannot use grant |
| Grant revoked concurrently with update request | No unauthorized commit per chosen consistency |
| Grant expires after job is enqueued | Worker never uses stale grant |
| Policy changes from delegable to non-delegable | Invalidation/re-evaluation rules apply |
| Unexpired token yet DB grant revoked | Introspection/version or defined mechanism blocks |
| Delegate tries re-delegating without permission | No valid child grant created |
| Classification changes to restricted | Sensitive resource not disclosed |
| Read request turned into export/bulk | Read grant cannot serve other actions |
| PDP/PIP timeout, response missing scope | Never execute without Permit |
| Signed URL requested post-revoke | No new URL issued; old URLs obey designed TTL/revoke policy |
| Service account runs over-scoped job | Returns no files/rows/fields beyond permitted set |
| Mandatory audit obligation fails | Never execute while obligation unmet |

### Testing Races with Barriers

~~~text
1. Minh issues G-7 to Lan to read D-101.
2. Lan's R1 checks grant and live authority -> Permit.
3. Pause R1 prior to consistency-guarded commit/read.
4. R2 revokes G-7 or Minh's role, commits.
5. Resume R1.
6. Verify behavior per freshness/transaction policy:
   - If live authority is required at commit, R1 does not commit.
   - If snapshot read is validly designed, logs record exact snapshot.
7. Check database, queue, audit, and response.
~~~

**Never check only HTTP 403.** If a handler writes to the database, emits events, or creates files before returning an error, authorization has already failed. Tests must verify **zero unauthorized side effects**.

## 25. Case Study: Team Lead Delegating While Traveling

A document management app in tenant `T-A` has:

~~~text
Minh:
  active editor in T-A
  owner of D-101 and D-102
  holds read(D-101), update(D-101), read(D-102)
  policy permits delegating only read(D-101), read(D-102)

Lan:
  active member in T-A
  needs to view D-101 to write a report for 2 days

Hoa:
  has membership only in T-B

D-101:
  normal, draft, tenant T-A

D-102:
  restricted, tenant T-A
~~~

Minh proposes a grant for Lan containing `read(D-101)`, `update(D-101)`, and `read(D-102)` for 72 hours, while also setting `allowRedelegation=true`.

### Questions

1. Is the proposed grant valid as a whole? Analyze each action–resource pair.
2. Why does Minh hold `update(D-101)` yet remain unable to delegate update if policy allows only read?
3. Can `read(D-102)` be granted if restricted actions are marked non-delegable by policy?
4. Can a 72-hour TTL be issued if policy caps at 48 hours?
5. If issuing solely `read(D-101)` to Lan for 8 hours, which fields must the grant store?
6. Can Hoa in `T-B` use Lan's grant ID to read `D-101`?
7. Minh loses ownership of `D-101` after 3 hours. Does Lan's grant remain valid under continuous authority?
8. Can Lan delegate read onward to Phuc if `allowRedelegation=false`?
9. If Lan uses the read grant to call `POST /reports/export`, does it receive Permit?
10. When the grant is revoked right as an update request awaits a transaction, what must be checked?

### Reference Answers

1. **No**: `read(D-101)` may be issued; `update(D-101)` exceeds delegable policy; `read(D-102)` must obey restricted policy; TTL and redelegation also violate policy.
2. **Permission to execute** and **permission to grant to others** are two distinct permissions.
3. **No** under a policy forbidding delegation of restricted documents, even though Minh is the owner.
4. **No**: grants must have TTLs within policy limits; the server never trusts arbitrary expirations.
5. Requires issuer, recipient, tenant, action–resource pair, validFrom/expiry, status, non-redelegation, policy version, provenance, and audit.
6. **No**: recipient binding and tenant mismatch.
7. **No** under the lesson's continuous authority model, once Minh loses the current delegable binding.
8. **No**: chains are valid only when the parent grant permits them, and child grants are no broader than parents.
9. **No**: export is a separate action with quotas and field-level policies.
10. Must guard grant status/version, recipient/issuer live authority, resource/tenant/action, role/permission, state, and policy at commit; if Permit no longer holds, emit zero side effects.

### Extended Practice

Design an `expense.approve.delegate` policy requiring:

- The issuer holds approve permission and explicit **delegate approval** permission.
- The delegate cannot self-approve expenses they created or that pose an SoD conflict.
- Grants apply only to expenses within one team, capped by amount, currency, TTL, and single use.
- No re-delegation; cannot use grants across tenants.
- If the issuer's source approve authority is revoked, the grant becomes unusable.
- Audit actor, issuer, expense, limits, grant, decision, and execution.

Design **negative tests** as well: different tenant, self-approval, exceeding cap, wrong currency, expired grant, reuse, revoked issuer, client-forged role, late-running job, and two concurrent requests using the grant. If the business forbids delegating approvals inherently, the right answer is **do not issue this grant type** and design an independent replacement approver flow instead.

## 26. Checklist: No Over-Delegation

- [ ] Distinguish **executable** permissions from **delegable** permissions.
- [ ] Grant issuance has its own action, created only upon explicit allow.
- [ ] Issuer authority is verified across **tenant, resource, action, context** from trusted PIP/PDP.
- [ ] With multiple resources/actions, verify every **pair**, avoiding accidental Cartesian product grants.
- [ ] Non-delegable actions (role grant, policy publish, ownership transfer, break-glass...) have clear rules.
- [ ] Recipient identity/membership/eligibility and tenant are verified; grants do not become accidental bearer tokens.
- [ ] Disallow self-granting beyond roles, grantable scope, or self-escalation.
- [ ] Object's real tenant comes from the resource repository, never from body/headers.
- [ ] Grant TTL never exceeds policy caps or source authority limits; never grant infinite expiry.
- [ ] Field-level, classification, purpose/case, step-up, SoD, and obligations are never stripped by delegation.
- [ ] Every usage checks exact actor, action, resource, tenant, grant ID/version/status/TTL.
- [ ] Choose and document **continuous authority** or snapshot capabilities with revocation/freshness rules.
- [ ] Re-delegation is blocked by default unless permitted by policy; child grants must be subsets of parents.
- [ ] When chains are supported, check depth, provenance, expiry, cascade revocation, and cycle prevention.
- [ ] Never accept a read grant for update, export, delete, share, or grantRole.
- [ ] Server-side PEP enforces across REST/GraphQL/gRPC/jobs/workers with zero bypasses.
- [ ] Conditional writes/transactions concurrently guard grant, source authority, resource, and versions.
- [ ] Revocation, role/owner changes, and policy updates invalidate caches/signed URLs per contract.
- [ ] Audit **issue, use, redelegate, revoke, expire**, real actor, and execution outcome.
- [ ] Test BOLA/IDOR, cross-tenant, forged grants, replay/stale tokens, and PDP/PIP failures.
- [ ] Test concurrency/TOCTOU and assert **zero side effects** on Deny or Indeterminate.
- [ ] Never log tokens/secrets; Deny responses never leak unauthorized resource details.

## 27. Key Takeaways

**No over-delegation** is the principle that *no one can grant others authority broader than what they are genuinely permitted to delegate*. A delegator having permission to do something **does not automatically mean** they can delegate it; grants must be bounded per **action–resource pair**, tenant, recipient, duration, fields, context, SoD, and mandatory obligations. Server-side PEPs must verify **at issuance and at usage**, while handling re-delegation and revocation under a clear consistency model. Roles, owners, grants, or resources can change; token signatures and stale Permits do not prove ongoing validity. Whenever trusted grounds are missing, policy fails, or a grant exceeds scope, the system must **deny by default / fail closed** and verify through tests that **no data, new permissions, or side effects are produced beyond delegable source authority**.
