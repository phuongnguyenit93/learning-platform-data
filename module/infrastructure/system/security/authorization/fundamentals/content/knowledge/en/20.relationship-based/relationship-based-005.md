# Delegated relationship: Delegating access through relationships in ReBAC

A user has permission to view their own documents yet sometimes needs to **delegate access to someone else** to view a specific document for a limited time. For example, Mai owns report `R42` in tenant `alpha` and wants to let Bình read it for three days to assist with a review. Bình is neither the owner nor granted `report:read` across every report in the tenant. Bình's read permission arises from a **specific delegated relationship** among Mai, Bình, and `R42`.

In **Relationship-Based Access Control (ReBAC)**, authorization decisions depend on relationships among **subjects, objects, groups, or related resources**. A **delegated relationship** is a delegation edge formed when an authorized subject (the delegator) grants another subject (the delegatee) a defined capability on a resource or scope, subject to policy conditions. It is not "copying an admin role" or transferring all of the delegator's powers.

This lesson belongs to the **Relationship-based** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects the subject–action–resource–context model with RBAC, ABAC, object-level and tenant-level permissions; emphasizing server-side checks, delegation boundaries, policy management, auditing, and IDOR/BOLA privilege-bypass scenarios.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **direct** relationships (`owner`, `member`), **inherited** relationships (`folder → document`), and **delegated** relationships (`delegated_reader`).
2. Model a delegation with grantor, recipient, resource, permission, tenant, validity window, authority source, and revocation state.
3. Demonstrate the principle of **no privilege amplification**: grantors may delegate only the permissions and scopes that policy permits them to transfer.
4. Design creation, evaluation, and revocation of delegations across PEP/PDP/PIP, including when owners, memberships, or policies change.
5. Handle single-hop or multi-hop delegation, depth, cycles, group rights, and tenant bounds without opening unintended access paths.
6. Write illustrative TypeScript/SQL models and design tests ensuring no data leaks, no expired grants are accepted, and no actions continue after revocation.

## 2. Relationships in ReBAC and the meaning of "delegated"

Suppose there are entities `User`, `Report`, `Team`, `Folder`, and `Tenant`. ReBAC describes relationships as edges in a graph:

```text
report:R42#owner@user:mai
team:analyst#member@user:binh
report:R42#viewer@team:analyst#member
report:R42#delegated_reader@user:binh
```

This is an **illustrative relation-tuple notation**, not a mandatory schema for a specific tool. A tuple typically reads "object X has relation Y with subject Z".

| Relationship type | Example | Origin and meaning |
|---|---|---|
| **Direct relationship** | `report:R42#owner@user:mai` | Owner metadata on the report, confirmed by workflow/resource service |
| **Membership relationship** | `team:analyst#member@user:binh` | Membership managed by the authoritative group/tenant service |
| **Indirect relationship** | `report:R42#viewer@team:analyst#member` | Access via group members, per the report's policy |
| **Delegated relationship** | `report:R42#delegated_reader@user:binh` | A valid grant created by an authorized delegator, expirable and revocable |

The `delegated_reader` relation should contribute only to `report:read` if explicitly stated by policy. It **does not automatically grant** `report:update`, `report:delete`, `report:share`, or read access to every resource in a folder.

One model treats delegation as a new direct edge; another writes a **grant** record with metadata and derives the active edge. The second approach is useful when auditing who granted it, why, duration, revocation reason, and scope bounds.

### Delegation is not transferring ownership

Suppose Mai delegates read access to `R42` to Bình. The owner **remains Mai**; Bình has no permission to switch tenants, edit ACLs, re-delegate, or approve unless a separate policy exists. To transfer ownership, use a `report:transfer_ownership` action with its own verification flow; never reuse the read-grant API.

### Delegation is not role assignment

Assigning `viewer` at the tenant level could let Bình view many reports in the tenant. Conversely, the grant `R42#delegated_reader@Binh` applies solely to `R42`. Avoid turning a narrow object-level relationship into a broader role.

## 3. Mandatory components of a delegated relationship

A minimal grant contract should specify:

| Attribute | Example | Why it matters |
|---|---|---|
| `grantId` | `g-702` | Identifier for grant management and auditing |
| `grantorId` | `mai` | Who granted access; authority source to check |
| `granteeId` | `binh` | Who receives it; must be a valid subject/group |
| `tenantId` | `alpha` | Prevent arbitrary cross-tenant grant usage |
| `resourceType`, `resourceId` | `report`, `R42` | Permission applies to a specific object |
| `permission` | `report:read` | Do not infer other actions |
| `validFrom`, `expiresAt` | Within three days | Block not-yet-valid or expired grants |
| `revokedAt` | `null` or revocation timestamp | Enables early revocation |
| `parentGrantId` / `depth` | `null` or parent grant ID | Controls sub-delegation if supported by policy |
| `conditions` | Internal read only, MFA required | Additional ABAC/assurance constraints |
| `policyVersion` / `sourceVersion` | Policy version at grant time | Supports traceability and change control |

Time fields must be verified by the server; never let clients pick durations exceeding policy. Sensitive data such as business justification, MFA details, or shared document contents should not be written into uncontrolled logs.

### A clear policy statement

> Mai, currently the valid owner of report R42 in tenant alpha, may grant `report:read` to Bình (an active member in alpha) until timestamp T, without granting edit rights and without allowing Bình to re-delegate. When Mai no longer holds owner authority, this grant loses validity under system policy.

The condition "loses validity when no longer owner" is **a policy decision to design**, not an automatic side effect of storing a grant. A system may choose grants that survive owner changes, provided valid issuance and governance rules are documented. This lesson uses **delegation dependent on the grantor's current authority** to avoid orphaned privileges.

## 4. Graph-based permission model

```mermaid
flowchart LR
    A["Mai (owner)"] -->|"owner"| R["Report R42 / tenant alpha"]
    A -->|"creates expiring read grant"| G["Grant g-702"]
    G -->|"grantee"| B["Bình"]
    G -->|"resource"| R
    B -. "report:read while grant valid" .-> R
    B -. "no report:share" .-> X["Report R99 / other permissions"]
```

An authorization decision can combine multiple allowable paths:

```text
can_read(user, report) =
  direct_owner(user, report)
  OR direct_acl_reader(user, report)
  OR effective_delegated_reader(user, report)

effective_delegated_reader(user, report) =
  EXISTS valid grant
    grant.resource == report
    AND grant.grantee == user
    AND grant.permission == report:read
    AND grant.tenant == report.tenant == activeTenant
    AND grant is not expired / not revoked
    AND grantor still holds authority per policy

final_permit =
  authenticated_subject
  AND active_membership
  AND resource/tenant boundary
  AND valid permission/path
  AND ABAC/classification/session requirements
  AND can_read(user, report)
  AND no mandatory Deny or failure
```

**An allowing relation is only one part of the decision**; it does not replace tenant boundaries, classification, MFA, or deny rules. If the report is `restricted` and Bình lacks matching clearance, `delegated_reader` is still **insufficient**.

### No privilege amplification rule

A safe grant typically satisfies:

```text
grant.permissions ⊆ grantor.delegable_permissions
grant.resources ⊆ grantor.delegable_resources
grant.validity ⊆ maximum duration allowed by policy
grant.context_requirements are no weaker than mandatory limits
grant.depth <= max_delegation_depth
```

The `⊆` symbols express **scope must not widen**. If a grantor holds only `report:read` via a grant received from someone else, they do not inherently hold `report:delegate` to pass it onward. **Usage** rights and **delegation** rights must be kept distinct.

## 5. Who can create a delegation? `can_delegate` is independent of `can_read`

An illustrative business rule:

- A **valid owner** of the report with `report:share` may grant `report:read` on that exact report to same-tenant members.
- An **assigned editor** holds only `report:update`, **not** `report:share`, unless granted separately by policy.
- A **delegated reader** can only read; cannot issue other grants.
- A **tenant admin** may manage grants under a dedicated policy, yet must not be assumed to have tenant-wide powers merely from the role name; check admin permissions and scope.

| Caller | Relation to R42 | `report:read` | `report:share` / create delegation | Conclusion |
|---|---|---|---|---|
| Mai | Owner, member of alpha | Yes if conditions met | Yes per policy | Authorized to delegate read |
| Bình | Holds `delegated_reader` | Yes while grant valid | No | Cannot re-delegate |
| Lan | Assigned editor | Possibly yes | No by default | Cannot issue grants |
| Hà | Admin of tenant beta | Yes in beta per policy | No for alpha | Blocked cross-tenant |
| Tuấn | Former owner, transferred report to Mai | No longer holds owner rights | No | Cannot create new grants |

**Server-side verification**: the route `POST /reports/R42/delegations` must derive `subjectId` from authenticated identity, `ownerId/tenantId` from the report database, and membership/permissions from authoritative sources. Never trust `grantorId`, `tenantId`, or `isOwner` in the body.

## 6. Lifecycle: grant – use – revoke

```mermaid
sequenceDiagram
    autonumber
    participant M as Mai / Client
    participant E as API / PEP
    participant I as PIP / Resource & Membership
    participant D as PDP
    participant G as Grant store
    participant B as Bình / Client
    M->>E: POST /reports/R42/delegations {granteeId: binh, permission: read}
    E->>I: Verify subject, tenant, owner, grantee membership
    I-->>E: Verified attributes
    E->>D: CanDelegate(Mai, R42, read, grantee=Bình)?
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
        E->>G: Conditionally write grant, expiry, audit
        G-->>E: Grant g-702
        E-->>M: Grant ID / status
    else No Permit
        E-->>M: Reject, do not create grant
    end
    B->>E: GET /reports/R42
    E->>I: Load report, tenant, current permissions
    E->>G: Load grants scoped to report/tenant/grantee
    G-->>E: Grant g-702 or none
    E->>D: CanRead(Bình, R42, verified graph, context)?
    D-->>E: Permit if all conditions pass
    E-->>B: Permitted content or deny
```

Three distinct phases require control:

1. **Grant creation:** verify the grantor's rights, the real target object, recipient, tenant, permission type, scope, and validity limits. Write using a consistent operation.
2. **Grant evaluation:** do not merely ask "does a grant row exist?", also verify it is unrevoked, unexpired, matches person/tenant/resource, source authority remains valid, and all applicable ABAC conditions pass.
3. **Grant revocation:** an authorized grant manager revokes it, and the change must take effect across decisions/caches/jobs within the freshness commitment. Never delete audit history just to remove an active edge.

### Semantics at grant creation

- **Specify exact recipient:** canonical subject or group identifier with verified membership; never bind a grant to an unverified email string as if it were an identity.
- **Constrain permission type:** allow `report:read` when policy allows read-only delegation; reject `report:delete`, `report:approve`, and `report:share` if unauthorized.
- **Constrain resource:** a grant on `R42` must not apply to `R99`, nested records, or bulk exports unless defined by policy.
- **Constrain validity:** based on server time, short duration per policy; never let clients request "never expires" when policy forbids it.
- **Idempotency and concurrency:** prevent duplicate grants from retries; re-check permissions inside a transaction/conditional write.

## 7. Direct, transitive, and delegation chains

Not every system allows multi-hop delegation. There are two models:

| Model | Example | Rule |
|---|---|---|
| **Single-hop (non-transitive)** | Mai → Bình reads R42 | Bình **cannot** delegate to Lan |
| **Controlled multi-hop** | Mai → Bình → Lan reads R42 | Only when Bình's grant carries explicit `can_delegate`, allowed depth, and Lan's permissions/duration do not exceed source |

**Design non-transitive by default** unless the product genuinely requires delegation chains. When supporting multiple hops, enforce:

- **Depth limit:** e.g., policy allows at most two delegation edges; reject a third hop.
- **No escalation:** `read` cannot become `edit` or `share`; never widen resources, tenants, fields, or durations across hops.
- **Parent grant:** each re-delegated grant references its source grant, enabling verification and cascading revocation of descendants.
- **Revocation propagation:** revoking Mai → Bình removes any valid authority path for Bình → Lan (or physically revokes downstream grants per chosen mechanism).
- **Cycle detection:** prevent Bình → Lan → Bình, or cycles via groups/hierarchies that cause infinite traversal.
- **Multiple independent paths:** if Lan holds another valid grant directly from the owner, revoking one branch does not automatically erase access from the remaining branch. Decisions must evaluate **all valid paths** within traversal bounds.

### A permission graph does not mean every edge can be traversed

A ReBAC engine may support derivation from folders, teams, and projects:

```text
folder:F1#viewer@team:analyst#member
report:R42#parent@folder:F1
team:analyst#member@user:binh
```

If policy defines `report.viewer` as inheriting `folder.viewer`, Bình can view R42 via the team/folder. Yet **a "member" relation does not automatically create permission if policy does not connect it to that resource**. When combining delegation with group relations, check tenant and group-management permissions; if anyone can add themselves to a granted team, group grants become an escalation path.

## 8. Isolating tenant scopes and verifying real objects

A client-supplied ID is only a **candidate**. For example:

```http
POST /tenants/alpha/reports/R42/delegations
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "grantorId": "mai",
  "granteeId": "binh",
  "tenantId": "beta",
  "resourceId": "R99",
  "permission": "report:read"
}
```

The server must use the defined route/action, resolve report `R42` in the **verified** tenant, and take `grantorId` from the authenticated actor's identity. `resourceId=R99` and `tenantId=beta` in the body **must not switch the target object or tenant being granted**. The body may supply `granteeId` and requested permission, which must be validated.

A grant created in `alpha` must never be usable to access a report in tenant `beta` merely because both tenants share a user ID or resource ID. If cross-tenant sharing is truly a feature, design explicit **cross-tenant sharing** with consent, target tenant identity, checks on both grantor and recipient, and clear data boundaries; never treat it as default behavior of `delegated_reader`.

Relationship identifiers should include `resourceType`, `resourceId`, and `tenantId` (if IDs are only tenant-unique). A cache entry for `canRead(user,R42)` must never be shared with an R42 in another tenant. If the recipient is removed from the tenant, their session becomes invalid, or the resource changes classification, **the grant may still exist in the database yet no longer suffice for Permit**.

## 9. Storing grants in the database

A design using a direct `report:read` relation can store records in a dedicated table. Illustrative SQL using PostgreSQL syntax:

```sql
CREATE TABLE report_delegations (
  id             UUID PRIMARY KEY,
  tenant_id      TEXT NOT NULL,
  report_id      TEXT NOT NULL,
  grantor_id     TEXT NOT NULL,
  grantee_id     TEXT NOT NULL,
  permission     TEXT NOT NULL CHECK (permission = 'report:read'),
  valid_from     TIMESTAMPTZ NOT NULL,
  expires_at     TIMESTAMPTZ NOT NULL,
  revoked_at     TIMESTAMPTZ,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  policy_version TEXT NOT NULL,
  CHECK (grantor_id <> grantee_id),
  CHECK (expires_at > valid_from)
);

CREATE INDEX report_delegations_lookup_idx
ON report_delegations (tenant_id, report_id, grantee_id, permission);
```

This is a **simplified educational schema**, not a production migration. Real systems must consider composite foreign keys on `(tenant_id, report_id)`, user identity validation, uniqueness/idempotency, change history storage, audit retention, ID normalization, and cross-tenant constraints. To support multiple permissions/resource types/chains, model them properly rather than relaxing `CHECK` constraints to allow arbitrary values.

### Creating grants with conditional writes

At creation time, PEP/PDP must verify the grantor's **`report:share` permission**, the recipient's existence and membership, the permission, and expiration. Inside a transaction, conditions **within the same database** can be re-checked:

```sql
-- Assumes request passed authentication/validation; :grantId generated by server.
-- Transaction must keep same-DB conditions consistent until commit.
INSERT INTO report_delegations (
  id, tenant_id, report_id, grantor_id, grantee_id,
  permission, valid_from, expires_at, policy_version
)
SELECT
  :grantId, r.tenant_id, r.id, :verifiedGrantorId, :granteeId,
  'report:read', CURRENT_TIMESTAMP, :validatedExpiresAt, :policyVersion
FROM reports r
JOIN tenant_memberships gm
  ON gm.tenant_id = r.tenant_id
 AND gm.subject_id = :verifiedGrantorId
 AND gm.active = TRUE
JOIN tenant_memberships rm
  ON rm.tenant_id = r.tenant_id
 AND rm.subject_id = :granteeId
 AND rm.active = TRUE
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.owner_id = :verifiedGrantorId
  AND :validatedExpiresAt > CURRENT_TIMESTAMP;
```

Succeed only if the inserted row count matches expectations. This example statement **does not verify `report:share` by itself and does not resolve all race conditions**: proper concurrency control (locking report/membership, isolation/version, or a consistent entitlement model) and a valid policy check step are required. If roles/memberships come from an external service, never claim an SQL transaction spans that external service.

### Evaluating grants at read time

Under the model where **only the current owner may grant read** and **grants lapse when ownership changes**, the minimal query condition can be:

```sql
SELECT r.id
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND r.id = :requestedReportId
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_delegations g
      JOIN tenant_memberships recipient
        ON recipient.tenant_id = g.tenant_id
       AND recipient.subject_id = g.grantee_id
       AND recipient.active = TRUE
      JOIN tenant_memberships grantor
        ON grantor.tenant_id = g.tenant_id
       AND grantor.subject_id = g.grantor_id
       AND grantor.active = TRUE
      WHERE g.tenant_id = r.tenant_id
        AND g.report_id = r.id
        AND g.grantee_id = :verifiedSubjectId
        AND g.grantor_id = r.owner_id
        AND g.permission = 'report:read'
        AND g.revoked_at IS NULL
        AND g.valid_from <= CURRENT_TIMESTAMP
        AND g.expires_at > CURRENT_TIMESTAMP
    )
  );
```

This query does not replace PDP evaluation of roles/scopes, classification, session, field permissions, and other Denies; it **illustrates proving a relationship path** using DB-authoritative data. The owner branch also requires the owner's membership and active account/session checks at PEP/PDP. Never treat this SQL alone as the entire authorization policy.

## 10. TypeScript: single-hop, non-amplifying delegation policy

To make boundaries clear, the example below allows only an **owner holding the sharing role** to grant `report:read` to **one same-tenant user** for up to three days. The delegatee **cannot re-delegate**. The PEP constructs `Subject`, `Report`, and `ReadGrant` after server-side authentication/validation from trusted sources.

```ts
type Role = "viewer" | "editor" | "sharer";
type Permission = "report:read";

type Subject = {
  id: string;
  active: boolean;
  sessionValid: boolean;
  activeTenantId: string;
  memberTenantIds: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  ownerSharePermissionActive: boolean; // PIP verifies current membership + share permission
  classification: "normal" | "restricted";
  version: number;
};

type ReadGrant = {
  id: string;
  tenantId: string;
  reportId: string;
  grantorId: string;
  granteeId: string;
  permission: Permission;
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
};

type Decision = {
  effect: "Permit" | "Deny";
  reason: string;
};

const MAX_GRANT_MS = 3 * 24 * 60 * 60_000;
const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const permit = (reason: string): Decision => ({ effect: "Permit", reason });

function activeInTenant(user: Subject, tenantId: string): boolean {
  return user.active && user.sessionValid &&
    user.memberTenantIds.includes(tenantId);
}

function clearanceOk(user: Subject, report: Report): boolean {
  return report.classification === "normal" ||
    user.clearance === "restricted";
}

// Input: requestedExpiresAtMs from client already parsed/type-validated server-side;
// grantor, recipient, report from trusted sources.
function authorizeDirectReadGrant(
  grantor: Subject,
  recipient: Subject,
  report: Report,
  requestedExpiresAtMs: number,
  nowMs: number,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(requestedExpiresAtMs))
    return deny("invalid_time");

  const tenant = grantor.activeTenantId;
  if (report.tenantId !== tenant ||
      !activeInTenant(grantor, tenant) ||
      !recipient.active ||
      !recipient.memberTenantIds.includes(tenant))
    return deny("tenant_or_identity_boundary");

  // Do not allow granting to self; do not treat delegated_reader as owner.
  if (grantor.id === recipient.id ||
      report.ownerId !== grantor.id)
    return deny("not_authorized_grantor");

  // Share permission is independent of read/update.
  const roles = grantor.rolesByTenant[tenant];
  if (!Array.isArray(roles) || !roles.includes("sharer"))
    return deny("missing_share_permission");

  // Grant is invalid/useless if recipient lacks current clearance.
  if (!clearanceOk(recipient, report))
    return deny("recipient_classification_restriction");

  if (requestedExpiresAtMs <= nowMs ||
      requestedExpiresAtMs - nowMs > MAX_GRANT_MS)
    return deny("invalid_grant_duration");

  return permit("grant_read_allowed");
}

function authorizeReportRead(
  subject: Subject,
  report: Report,
  scopedGrants: readonly ReadGrant[],
  nowMs: number,
): Decision {
  const tenant = subject.activeTenantId;
  if (!Number.isFinite(nowMs)) return deny("invalid_server_time");
  if (!activeInTenant(subject, tenant) ||
      report.tenantId !== tenant)
    return deny("tenant_or_session_boundary");
  if (!clearanceOk(subject, report))
    return deny("classification_restriction");

  if (subject.id === report.ownerId) {
    return permit("direct_owner");
  }

  // This policy ONLY recognizes direct grants issued by the current owner.
  const validGrant = report.ownerSharePermissionActive &&
    scopedGrants.some(g =>
    g.tenantId === tenant &&
    g.reportId === report.id &&
    g.granteeId === subject.id &&
    g.grantorId === report.ownerId &&
    g.permission === "report:read" &&
    g.revokedAtMs === null &&
    Number.isFinite(g.validFromMs) &&
    Number.isFinite(g.expiresAtMs) &&
    g.validFromMs <= nowMs &&
    nowMs < g.expiresAtMs
  );
  return validGrant
    ? permit("delegated_read")
    : deny("no_effective_relationship");
}
```

### Trusted-source requirements for the example code

- `Subject.activeTenantId` must be determined by the verified session; `memberTenantIds` and `rolesByTenant` must be loaded from an authoritative entitlement/membership service.
- `Report.ownerId`, `tenantId`, and classification come from the resource service/database, never from the grantor's or reader's body. `ownerSharePermissionActive` is **the current verification result from the PIP** regarding the owner's own membership and `report:share` permission; if the PIP cannot verify it, block rather than defaulting to `true`.
- `ReadGrant` may be used only after the repository verifies schema, resource, tenant, and revocation state. `authorizeReportRead` binds the grantor to the **current owner** and checks `ownerSharePermissionActive` from the PIP. The SQL in section 9 separately illustrates checking memberships at read time; the `report:share` permission must additionally be checked from the entitlement service or an equivalently guaranteed condition.
- `Role sharer` in the example represents `report:share` permission; the role alone is insufficient because the grantor must also be the **owner of that exact report**. Holders of a read grant never become sharers. The recipient needs an active identity and membership when granted, **not an open login session** at the moment the grantor creates the grant.
- `authorizeDirectReadGrant` produces only a **decision**; it does not create a grant. Persistence must repeat mutable checks using a transaction/conditional write to avoid races between check and save.
- `authorizeReportRead` illustrates **one permission path**: owner or direct grant. If the system has ACLs, folder inheritance, or groups, integrate the policy-permitted paths while still applying all mandatory rules such as tenant, classification, and Deny.

Never cast network data to a TypeScript type with `as Subject` and treat it as verified. To stay safe, the PIP needs runtime validators for roles, memberships, timestamps, tenants, IDs, and relationships; missing mandatory attributes must result in `Indeterminate`/fail closed at the integration layer.

### Illustrative grant-creation handler

```ts
// Pseudocode: interfaces depend on specific framework, PIP, and database.
async function delegateReportRead(req: HttpRequest) {
  const grantor = await loadVerifiedSubject(req);
  const report = await loadReportInTenant(
    req.params.reportId, grantor.activeTenantId,
  );
  if (!report) return notFoundResponse();

  // Identify recipient by validated ID from body,
  // but membership/active state comes from trusted source.
  const recipientId = validateSubjectId(req.body.granteeId);
  const recipient = await loadVerifiedRecipient(recipientId);
  const nowMs = Date.now();
  const expiresAtMs = validateExpiration(req.body.expiresAt);
  const decision = authorizeDirectReadGrant(
    grantor, recipient, report, expiresAtMs, nowMs,
  );
  await auditDelegationDecision({
    actorId: grantor.id,
    granteeId: recipient.id,
    tenantId: report.tenantId,
    reportId: report.id,
    action: "report:share",
    decision,
  });
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Repo must re-check owner/membership/needed version
  // in transaction; grantor ID = verified subject, resource = resolved ID.
  const grantId = await insertGrantConditionally({
    grantorId: grantor.id,
    granteeId: recipient.id,
    tenantId: report.tenantId,
    reportId: report.id,
    permission: "report:read",
    expiresAtMs,
    expectedReportVersion: report.version,
  });
  return grantId ? createdResponse(grantId) : conflictResponse();
}
```

No final `INSERT` statement may use `grantorId`, `tenantId`, or `reportId` self-declared in the body. **Swapping IDs at write time** after checking (check R42, insert grant R99) is a variant of IDOR/BOLA.

## 11. Grant revocation and loss of source authority

Revocation can occur for many reasons:

| Event | Consequence under sample policy |
|---|---|
| Owner revokes grant early | Grant immediately stops counting for new decisions per update commitment |
| `expiresAt` passes | No manual step required; grant is no longer valid |
| Recipient leaves tenant | No longer has active membership; grant cannot yield Permit |
| Report ownership changes from Mai to someone else | Grant issued by Mai no longer satisfies `grantorId = current ownerId` |
| Report changes to `restricted` | Recipient lacking required clearance is denied |
| Grantor loses share/membership authority | System must invalidate grants per source-authority rules |
| Parent grant is revoked | All dependent grants must be invalidated per chain policy |
| Role/policy is changed | Re-evaluate active grants per policy version and rollout rules |

### Revocation should not delete audit history

Set `revoked_at` instead of deleting rows:

```sql
UPDATE report_delegations
SET revoked_at = CURRENT_TIMESTAMP
WHERE id = :grantId
  AND tenant_id = :verifiedTenantId
  AND revoked_at IS NULL
  AND (
    grantor_id = :verifiedActorId
    -- Or separate policy confirming actor has grant management rights.
  );
```

This illustrative statement lets the grantor revoke grants they issued; real systems must check `report:revoke_share`, the resource, and admin-revocation cases per policy. Never use a client-claimed `actorId`. Revocation should audit who revoked, when, which grant, permissible business reason, and impact on jobs/caches.

### Caching and freshness on revocation

A cached `Permit` decision can outlive grant revocation. Cache keys must account for subject, tenant, action, resource, relationship source, policy version, and time bounds. For a grant expiring at T, **a cached Permit must never remain valid past T**; the effective TTL may need to be the minimum of the default TTL and remaining time until expiry.

For early revocation, use invalidation, revisions/epochs, or direct reads from the authoritative graph matching freshness commitments. A graph cache can store edges, yet the PEP must still enforce current session/ABAC rules; never replay an old `Permit` when role/tenant conditions changed.

### Background tasks and generated files

If Bình starts an export job while holding `delegated_reader`, that **does not automatically** grant Bình `report:export` — a separate permission must be granted and policy must permit exporting via `delegated_reader`. If a job was legitimately created before revocation, the worker must check permissions per the defined point-in-time model. Already-downloaded files cannot be physically recalled from all copies; for files still in storage, enforce download permissions/TTLs and cancellation mechanisms.

## 12. Common mistakes and prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Granting access merely if a grant ID exists | Uses expired, revoked, or wrong-user grants | Re-evaluate grant source, status, time, and tenant |
| Read grantees given share permission | Delegated reader becomes an unintended delegator | Separate `report:share` from `report:read`; disallow re-delegation |
| Issuing grant to body-supplied `resourceId` | Check R42, grant on R99 | Use canonical resource resolved from path/server |
| Grant unbound to tenant | Bình in alpha accesses beta objects | Compare active tenant, resource tenant, grant tenant, and membership |
| Not checking current owner | Former owner's grant survives transfer | Depend on active owner/source entitlement or clear governance policy |
| Allowing unbounded delegation chains | Privilege amplification, graph cycles, costly queries | Limit depth, parent chains, visited sets, quotas, and deadlines |
| Caching `Permit` without grant version/expiry | Continues reading after revocation/expiration | Cap TTL at expiry, invalidation/revisions, check time |
| Granting to unverified email addresses | Wrong recipient or account takeover on email reuse | Resolve canonical identity and verified invitation workflow |
| Admin role bypasses tenant boundaries | Beta admin shares alpha data | Scoped admin policies, tenant/resource PEPs |
| Revoking by deleting logs | Cannot trace who granted access | Separate grant state from immutable audit history |
| Using read grant to run export/update | Privilege escalation to other functions | Check dedicated action/permission on every path |
| PIP fails and stale cache is used unconditionally | Grants access when validity is unknown | Fail closed per freshness requirements and policy |

### "Confused deputy" vulnerabilities in multi-service systems

For example, service A receives `shareReport(R42, grantee=Binh)` from Mai and uses service A's admin token to call service B to create the grant. If B merely trusts "A is a trusted service" without verifying **on whose behalf it acts** and **Mai's delegation scope**, A inadvertently becomes a *confused deputy*: callers exploit the service's broad privilege to bypass object-level authorization.

Service-to-service flows should pass a trusted authorization context or scoped delegation token, ensuring the grant write point verifies **actor, action, resource, tenant, recipient, and duration**. Service identity identifies the **calling service**, never proving the end user is authorized.

### Group-derived rights are not transferable by default

If Bình reads R42 via `team:analyst#member`, Bình does not automatically have permission to create `delegated_reader` for outsiders. Membership rights are governed by group administration, while sharing is governed by the resource owner/policy. If any group member can add members arbitrarily, membership management becomes indirect sharing across every resource inherited by the group — evaluate risk and audit on group admin APIs.

## 13. Combining policies, errors, and consistency

**A ReBAC relationship is only one source of authorization evidence.** Final decisions may combine:

```text
PEP.allow =
  authenticated AND sessionValid
  AND actionPermitted
  AND resourceResolved
  AND tenantBoundarySatisfied
  AND (
    directOwner
    OR directACL
    OR effectiveDelegatedRelation
    OR inheritedRelationAllowedByPolicy
  )
  AND ABACConstraintsSatisfied
  AND noOverridingDeny
  AND evaluationSucceeded
```

If the PDP returns `Indeterminate` because membership or revocation state could not be loaded, the PEP **must not turn it into Permit**. If no valid relationship path exists, deny by default. In engines with combining algorithms such as deny-overrides, applicable Deny rules must have clear ordering/semantics; never short-circuit on the first Allow grant while skipping classification or session policies.

### Time-of-check to time-of-use (TOCTOU)

A classic scenario:

```text
T1: Mai is owner of R42 with share rights; PDP permits creating grant.
T2: Admin transfers R42 owner to Tuấn and increments report version.
T3: API writes grant based on T1's stale owner.
T4: Bình uses new grant or cached Permit to read R42.
```

Avoid **checking one relationship then writing another or relying on a stale version**. When creating a grant, re-check owner/version conditions inside the same transaction or conditional insert if data resides in one consistently manageable source. When using a grant, verify current owner and source authority validity per policy. In distributed systems, define synchronization/revisions and revocation windows rather than claiming a single-DB transaction protects state across external systems.

### Bounding graph evaluation cardinality and runtime

Large graphs, many memberships, and inheritance can produce expensive queries. Enforce depth limits, visited node/edge caps, PIP/PDP deadlines, controlled caching, and quotas on share operations. If traversal aborts due to exceeding limits, the result must be **indeterminate/safe deny**, never treating "found no Deny yet" as proof of Permit. Avoid leaking sensitive relationship details in client error messages.

## 14. Auditing and managing delegation policies

Delegation requires distinguishing two kinds of events:

1. **Relationship granted/modified/revoked:** who is grantor, who is grantee, on which resource/tenant, which permission and limits, under which policy version, who approved, and whether consent was required.
2. **Relationship exercised:** which subject used which relationship path to perform which action, on the real object, when, PDP decision, and business outcome.

An illustrative audit event:

```json
{
  "eventType": "delegation.granted",
  "requestId": "req-802",
  "actorId": "mai",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "granteeId": "binh",
  "grantId": "g-702",
  "permission": "report:read",
  "expiresAt": "2026-12-01T10:00:00Z",
  "policyVersion": "delegation-policy-v3",
  "outcome": "created"
}
```

Audits need not contain the full contents of R42, secrets, access tokens, or sensitive data irrelevant to investigations. Correlation IDs can link `grant_created`, `grant_revoked`, `authz_permit`, `authz_deny`, and data read outcomes. An event permitting grant creation **does not mean** the grant committed; log the actual commit outcome.

### Policy changes

When updating policies, specify: are existing grants **evaluated under the new policy** or grandfathered under prior rules? Who can trigger automatic revocation, transfer ownership, manage groups, and switch tenants? Changes such as "delegatees may re-delegate" can suddenly widen permissions on old grants; ship new permissions, verified migrations, and regression tests instead of silently broadening `delegated_reader`.

Useful metrics include active grants by tenant, soon-to-expire grants, grants denied due to role/tenant/source changes, accesses via delegated paths, out-of-policy grants, graph/PIP errors, and revocation lag. Never disclose recipient lists or related grants to subjects lacking grant-management rights.

## 15. Delegated relationship test matrix

Data setup: tenants `alpha` and `beta`; Mai owns `R42` in alpha and holds `report:share`; Bình is an alpha member with required clearance; Lan is another person in alpha; `R99` is in alpha with a different owner; `B17` is in beta. Model applies **direct read delegation**, max three-day duration, and grants lapse when the grantor loses current share/owner rights.

| ID | Scenario | Expected outcome to verify |
|---|---|---|
| D01 | Mai creates read grant on R42 for Bình, matching tenant, valid expiry | Grant created; audit records actor/resource/grantee |
| D02 | Bình reads R42 while grant valid and clearance sufficient | `Permit` for `report:read` |
| D03 | Bình attempts `PATCH /reports/R42` using `delegated_reader` | `Deny`; no write |
| D04 | Bình attempts to grant Lan from delegated read access | `Deny` due to missing `report:share` |
| D05 | Mai tries granting `report:delete` via share-read API | Reject/validation failure; no grant created |
| D06 | Mai creates grant for user outside tenant alpha | Reject, do not bypass membership |
| D07 | Beta admin creates grant on alpha's R42 | Reject due to tenant/resource scope |
| D08 | Client puts `resourceId=R99`, `grantorId=mai` in body | Cannot trick server into granting on R99 |
| D09 | Grant for R42 used to read R99 | `Deny`, even with identical ID format |
| D10 | Grant expired or before `validFrom` | No `Permit` |
| D11 | Grant revoked early | Subsequent decisions deny per revocation SLA |
| D12 | Ownership of R42 changes from Mai to Tuấn | Old grant invalid under sample policy |
| D13 | Mai loses `report:share` while still owner | Delegated path blocked under sample policy; direct owner evaluated separately |
| D14 | Bình removed from alpha or session expired | Read denied despite grant row remaining in DB |
| D15 | R42 changes `normal` → `restricted`, Bình has low clearance | Denied per ABAC; grant does not bypass classification |
| D16 | Role/membership/PIP unreadable, malformed grant schema | Fail closed, never assume valid permission |
| D17 | Two independent grants for Bình; one revoked | Does not invalidate remaining valid grant if policy permits multiple paths |
| D18 | Parent grant revoked in multi-hop delegation model | No valid path remains for dependent child grants |
| D19 | Graph contains user/group/delegation cycle | No infinite loop, no Permit from cycle |
| D20 | Creating grant concurrently with report owner change | Does not commit grant violating current authority |
| D21 | Cache still holds `Permit` after revocation | Respects validity bounds/invalidation; no data leak |
| D22 | Unexpired grant used on export/download API | Allowed only with **dedicated export/download permission** |
| D23 | Local resource IDs collide in alpha and beta | No cross-tenant grant/cache mixing |
| D24 | User probes grant IDs to view/revoke others' grants | No unauthorized metadata/grant leakage |
| D25 | Callback/retry creates duplicate grants | Idempotency and auditing prevent unintended extra permissions |

### Unit tests against the section 10 TypeScript policy

```ts
// Assumes types and functions from section 10 are imported in Jest/Vitest.
const NOW = 1_800_000_000_000;
const report: Report = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "mai",
  ownerSharePermissionActive: true,
  classification: "normal",
  version: 7,
};
const mai: Subject = {
  id: "mai", active: true, sessionValid: true,
  activeTenantId: "alpha", memberTenantIds: ["alpha"],
  rolesByTenant: { alpha: ["sharer"] },
  clearance: "restricted",
};
const binh: Subject = {
  ...mai, id: "binh", rolesByTenant: { alpha: ["viewer"] },
  clearance: "standard",
};
const grant: ReadGrant = {
  id: "g-702", tenantId: "alpha", reportId: "R42",
  grantorId: "mai", granteeId: "binh",
  permission: "report:read",
  validFromMs: NOW - 1_000,
  expiresAtMs: NOW + 60_000,
  revokedAtMs: null,
};

expect(authorizeDirectReadGrant(
  mai, binh, report, NOW + 60_000, NOW,
).effect).toBe("Permit");
expect(authorizeDirectReadGrant(
  binh, mai, report, NOW + 60_000, NOW,
).effect).toBe("Deny"); // Bình is not the owner
expect(authorizeDirectReadGrant(
  { ...mai, rolesByTenant: { alpha: ["viewer"] } },
  binh, report, NOW + 60_000, NOW,
).effect).toBe("Deny"); // missing share permission
expect(authorizeDirectReadGrant(
  mai, { ...binh, sessionValid: false }, report, NOW + 60_000, NOW,
).effect).toBe("Permit"); // recipient need not have an active session at grant time

expect(authorizeReportRead(binh, report, [grant], NOW).effect)
  .toBe("Permit");
expect(authorizeReportRead(binh, report, [
  { ...grant, revokedAtMs: NOW - 10_000 },
], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, report, [
  { ...grant, expiresAtMs: NOW - 1 },
], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, {
  ...report, ownerId: "tuan",
}, [grant], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, {
  ...report, ownerSharePermissionActive: false,
}, [grant], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, {
  ...report, classification: "restricted",
}, [grant], NOW).effect).toBe("Deny");
expect(authorizeReportRead({
  ...binh, activeTenantId: "beta", memberTenantIds: ["beta"],
}, report, [grant], NOW).effect).toBe("Deny");
```

**Unit tests evaluate decisions only on data assumed to be trusted.** Integration tests must confirm the share route reads actor from session, loads object/owner from DB, checks PIP entitlements, conditionally writes grants, enforces indexes/tenant isolation, executes real revocation logic, invalidates caches, checks download/export paths, and inspects DB state after failures. Include valid `Permit` cases so tests do not "pass" merely because the system always returns `Deny`.

## 16. Case study

An internal records management app has tenants `north` and `south`. An owns record `DOC-10` in `north` and holds `document:share_read`. An grants 48-hour read access to Bình in the same tenant. Twelve hours later, Bình wants to:

1. Send `POST /documents/DOC-10/delegations` to grant read access to Chi.
2. Download the entire record and attachments via `POST /documents/DOC-10/export`.
3. View record `DOC-11` in the same folder even though the grant names only `DOC-10`.
4. Continue reading `DOC-10` after An moves to another tenant and document ownership transfers to Minh.
5. Use an old download URL after an admin has revoked the grant.

**Questions:**

- In a non-transitive model, is action (1) permitted? What conditions would be needed to support multi-hop delegation?
- Which independent permissions does action (2) require? Under what policy are child objects/attachments authorized?
- Why does a grant on `DOC-10` not automatically unlock `DOC-11`? If folder inheritance exists, how must policy specify it?
- When the owner changes, how must grant paths and caches be handled? What is the difference between "revoking a grant" and "revoking already-downloaded content"?
- Design seven HTTP/DB tests proving no BOLA/IDOR exists when a client swaps resource ID, grantee ID, tenant ID, duration, depth, permission, or uses an old grant.

**Hints:** Reading does not include re-sharing, exporting, or reading child files unless explicitly defined by policy. Non-transitive allows Bình only to use read access on `DOC-10`, not create new grants. When owner/tenant/ACL changes, re-verify the source of authority combined with revocation and cache invalidation. Signed links remain valid until expiration without additional revocation controls; already-downloaded file copies cannot be reclaimed.

## 17. Design checklist and key takeaways

Before deploying delegated relationships, confirm:

1. **Canonical resource, action, tenant, and subject:** all identities/relationships come from trusted sources; never take grantor or tenant from the body.
2. **Can delegate differs from can use:** only actors explicitly granted share/delegate permissions may create grants, on exact objects over which they still hold authority.
3. **No privilege amplification:** bound actions, resources, fields, tenants, durations, recipients, and depth; disallow re-delegation by default.
4. **Current authority source:** policy clearly states how grants remain valid when owner, role, membership, classification, or policy changes.
5. **Complete grant lifecycle:** creation, usage, extension, revocation, expiration, auditing, and caching all have explicit states/conditions.
6. **Bounded graph evaluation:** prevent cycles, unbounded delegation chains, expensive queries, or fail-open on timeouts.
7. **Multi-tenant data:** grants/resources/memberships and cache keys always check tenant; cross-tenant sharing goes only through a dedicated policy.
8. **Protect every API:** read, update, export, nested resolvers, batch, jobs, and file downloads do not infer extra rights from `delegated_reader`.
9. **Fail closed:** when PIP sources are missing, mandatory attributes are absent, or results are `Indeterminate`, PEP blocks execution.
10. **Test real failure paths:** inspect responses, DB/job changes, audits, post-revocation caches, and concurrent behavior; do not test only pure decision functions.

**Key takeaway:** A **delegated relationship** is a **conditional relationship path** from an authorized grantor to a recipient on a defined resource/scope. It is neither ownership transfer, nor a global role, nor an automatic right to re-delegate. To make safe decisions, the PDP must verify the active relationship path alongside subject, action, resource, tenant, context, and ABAC constraints; the PEP executes only when all conditions pass. Narrow delegation rights, explicit expirations, consistent revocation, bounded graph evaluation, and BOLA/IDOR testing are the foundation for operating ReBAC safely.
