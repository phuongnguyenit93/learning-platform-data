# Shared ownership: co-ownership of resources in authorization systems

## Learning objectives

In many applications, a resource is not managed by a single person. A course may be co-managed by two instructors, a project document may be co-owned by multiple authors, or a workspace may require multiple authorized stewards to maintain continuity if someone leaves. **Shared ownership** describes the case where **multiple subjects hold recognized ownership relationships on the same resource** and can perform a set of actions together under policy.

However, **having multiple owners does not mean each owner holds absolute authority**. A co-owner may edit content, while deleting the resource, transferring ownership, adding another owner, or publishing sensitive data may still require special conditions—such as approval from a second co-owner, tenant constraints, or specific resource states.

This lesson belongs to the **Ownership** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It combines the **subject–action–resource–context** model, distinguishing authentication from authorization, applying RBAC, ABAC, ReBAC/object-level relationships, tenant isolation, server-side enforcement, policy governance, auditing, and access-control testing.

After this lesson, you can:

1. Distinguish **shared ownership**, single ownership, primary owner, group owners, and standard collaborator access.
2. Model a co-owner set using direct relations, ownership tables, group usersets, and per-action policies.
3. Explain why **owner relationships are security-critical data**, not fields users may update arbitrarily.
4. Design workflows to invite, accept, add, leave, revoke, and transfer owners without creating unowned resources.
5. Build multi-party approval rules, **quorum**, and **separation of duties (SoD)** for high-risk actions.
6. Enforce policies via PIP/PDP/PEP, scoped by tenant, object, field, and context, while preventing TOCTOU.
7. Test privilege escalation, self-granting owner, removing the last owner, cross-tenant access, revoked roles, stale caches, and concurrent execution.

## 1. Why is shared ownership needed?

Consider course `course-42` in tenant A:

```text
Course course-42 (tenant-A)
  co-owner: user:an  (content instructor)
  co-owner: user:binh (academic lead instructor)
  editor:   user:hoa
  viewer:   group:students-A
```

Common requirements:

- An and Binh can both edit draft content.
- If An leaves, Binh still retains authority to maintain the course.
- Hoa may edit assigned content, but **must not add herself as an owner**.
- Students may only view published content and have no administrative permissions.
- Removing Binh from the owner list must be controlled, because it alters **who can continue administering the course**.
- Both An and Binh must not be removed from ownership, leaving the resource **orphaned** outside policy.

A model storing only `ownerId=user:an` struggles to represent co-ownership. Yet switching straight to `ownerIds=["an","binh"]` without management workflows, tenant scoping, and concurrency checks can introduce vulnerabilities.

**Core idea:** shared ownership is a governance model over an **effective set of owner relationships**, not merely an array of IDs.

## 2. Shared ownership does not mean "shared access"

| Concept | Meaning | Example |
| --- | --- | --- |
| **Single ownership** | One subject is recognized as owner | Only An owns course 42 |
| **Shared/co-ownership** | Multiple subjects hold owner relations on the same resource | An and Binh co-own course 42 |
| **Primary owner / owner of record** | One designated point of accountability within the owner set | Binh is primary contact; An remains co-owner |
| **Editor access** | Allowed to modify certain content without governing ownership | Hoa has `course:update_content` |
| **Viewer/share access** | Allowed to read the resource within scope | Student group views published lectures |
| **Tenant admin** | Manages certain tenant-wide functions | May manage memberships without automatically owning every course |
| **Group ownership** | Owner set derived from membership in a group | Members of the governance group effectively hold owner status if policy declares it |
| **Legal/business ownership** | Legal or organizational accountability | The school owns the content; cannot be equated to a technical permission |

In particular, distinguish **software co-ownership** from **legal ownership**. A `course#owner` relation may permit managing data under product policy, without proving copyright or property rights outside the system.

### Does the primary owner have extra privileges?

Not by default. There are at least two approaches:

1. **Primary owner is metadata only:** who receives emails, handles billing, or serves as point of contact; all co-owners hold identical permissions.
2. **Primary owner is a privileged relation:** e.g., `course:transfer_primary_owner` requires a different permission than `course:update_content`.

Explicitly **define** which approach applies. Never let a client-submitted `isPrimary=true` field unlock sensitive administrative actions.

## 3. Distinguishing authentication from shared ownership decisions

A logged-in user may be identified as `user:an`. That is **authentication**. Deciding whether An may edit `course-42` also requires:

```text
subject.userId = user:an
action = course:update_content
resource.id = course-42
resource.tenantId = tenant-A
resource.status = draft
context:
  activeTenantMembership = true
  activeCoOwner(user:an, course-42) = true
  requestedFields = {title, description}
```

Only when the policy allows the exact action/resource/context does the PEP execute the operation.

Example:

```text
Permit course:update_content if:
  actor is authenticated
  AND actor is an active member of the course's tenant
  AND actor holds an active co_owner relation on the course
  AND course.status == draft
  AND payload contains only permitted content fields
Otherwise: Deny or safely refuse execution
```

This is an **illustrative** policy. Some products allow editors to update without being owners; in that case the policy includes an explicit `editor` condition. **Do not equate owner with every action**, and do not infer ownership from a global tenant role.

## 4. Modeling patterns for shared ownership

### 4.1. Direct owner list

A resource has a designated set of subjects:

```text
course:42#co_owner@user:an
course:42#co_owner@user:binh
```

Advantage: easy to explain and audit per grant. Drawback: at large scale, managing individuals is tedious; requires status, expiration, and change controls.

### 4.2. Primary owner and co-owners

```json
{
  "courseId": "course-42",
  "tenantId": "tenant-A",
  "primaryOwnerId": "user:binh",
  "coOwnerIds": ["user:an", "user:binh"]
}
```

If `primaryOwnerId` exists, define whether it is **a subset of the owner set** or an external role. In the example model, the primary owner **must** be an active co-owner. Changing only the primary owner **does not remove** other owners and never switches tenants.

### 4.3. Group-based ownership

```text
group:course-leads-A#member@user:an
group:course-leads-A#member@user:binh
course:42#co_owner@group:course-leads-A#member
```

Group usersets simplify collective ownership management. However, adding one person to the group can **simultaneously grant ownership across every course** bound to that group. That is a broad permission blast radius and requires review before enabling group ownership.

### 4.4. Organizational/stable owner

A school can be the **business owner** of a course while individuals act as operators/co-owners in the application. This avoids tying resources to a single employee. However, organizational ownership requires **explicit delegation rules to specific people** when performing actions; do not let every member of the organization implicitly edit or delete everything.

### Comparison table

| Model | Suitable when | Security considerations |
| --- | --- | --- |
| Direct co-owner | Small group, per-person auditability | Dedicated permissions for adding/removing individuals |
| Primary + co-owner | Single coordination contact needed | Clear primary semantics, prevent self-transfer |
| Group co-owner | Large groups, frequent staff turnover | Nested groups, tenant scope, revocation, and fan-out |
| Organization owner + delegated operators | Organization holds accountability | Forbid inferring all tenant members are owners |
| Joint approval/quorum | High-risk operations | Verify multiple independent principals at execution time |

## 5. ReBAC: ownership is a relation, permission is policy

In **Relationship-Based Access Control (ReBAC)**, relationships are represented as edges between principals and resources:

```mermaid
flowchart LR
    A[User An] -->|co_owner| C[Course 42]
    B[User Binh] -->|co_owner| C
    H[User Hoa] -->|editor| C
    C -->|belongs to| T[Tenant A]
    A -->|active member| T
    B -->|active member| T
    H -->|active member| T
```

We can define:

```text
course.read =
    viewer OR editor OR co_owner

course.update_content =
    editor OR co_owner
    WITH course.status == draft

course.propose_owner_change =
    co_owner

course.apply_owner_change =
    authorized proposal
    AND valid independent approval
    AND target/scope/version match
    AND tenant invariant holds

course.delete =
    distinct, authorized quorum
    AND approved workflow
```

**The `co_owner` relation is not automatically a `Permit` for every action.** Policy must explicitly define what owners may do; an owner might even lack permission to delete data or unilaterally remove other owners.

### Group owners are not always equivalent to direct owners

A user deriving `co_owner` **via a group** may be permitted to edit content, while the system restricts granting/modifying owners to **direct owners** or principals holding dedicated governance permissions.

Example policy:

```text
course.update_content:
  direct co_owner OR effective group co_owner

course.propose_owner_removal:
  direct active co_owner only

course.manage_owner_grants:
  direct co_owner + governance approval
```

This mitigates the risk of "a newly added group member immediately gaining permission to remove every owner". Another product may choose different semantics, provided they are documented and tested.

## 6. Which permissions do owners hold?

Good designs separate **data usage permissions** from **ownership governance permissions**.

| Canonical action | Meaning | Example policy |
| --- | --- | --- |
| `course:read` | View permitted information | Viewer/editor/co-owner per status |
| `course:update_content` | Edit draft content | Editor/co-owner, matching tenant, field allowlist |
| `course:publish` | Publish course | Assigned publisher, course approved |
| `course:share_viewer` | Grant read access | Authorized co-owner or sharing manager |
| `course:propose_co_owner` | Propose adding an owner | Direct co-owner with governance permission |
| `course:accept_co_ownership` | Invitee accepts | Authenticated invitee, valid invitation |
| `course:remove_co_owner` | Revoke co-ownership | Workflow enforcing quorum/SoD and non-orphan invariant |
| `course:leave_ownership` | Voluntarily leave owner set | Cannot remove last owner |
| `course:transfer_primary_owner` | Change primary contact | Current owner + recipient/approval per policy |
| `course:delete` | Delete course | Privileged policy, possibly multi-signature |
| `course:export_data` | Export data | Dedicated export permission, row/field bounds |
| `course:move_tenant` | Move data across organizations | Dedicated workflow in source and target tenants |

Do not lump everything into `course:manage` or `isOwner=true`, because a minor permission like renaming could inadvertently unlock deletion or owner assignment.

### Relationship-based matrix

| Relation on course | Read | Edit draft content | Propose new owner | Unilaterally approve/remove owner |
| --- | --- | --- | --- | --- |
| Viewer | Possible | No | No | No |
| Editor | Possible | Possible | No | No |
| Direct co-owner | Possible | Possible | Possible | Not automatically |
| Group-derived co-owner | Possible | Per policy | May be restricted | Not automatically |
| Tenant admin without relation | Per separate permission | Not by default | Not by default | Not by default |
| Platform operator | Per duty and scope | Not by default | Via special workflow if authorized | Not automatically |

This table is an illustrative policy; actual permissions must come from an auditable action catalog and rule set.

## 7. Tenant boundaries in shared ownership

Shared ownership normally occurs within a single tenant. A person can own course A without owning course B, even within the same tenant. And an owner in tenant A holds no automatic authority over resources in tenant B.

```text
user An:
  tenant A: active member, direct co-owner course-42
  tenant B: viewer, no ownership on course-99

course-42 -> tenant A
course-99 -> tenant B
```

| Component | Authoritative source | Must match |
| --- | --- | --- |
| Resource tenant | Course repository | `course.tenantId` |
| Actor membership | Membership service | Active user in resource's tenant |
| Owner grant | Owner/relation store | Grant bound to exact resource and tenant |
| Group owner | Group membership/store | Group and resource within policy-allowed scope |
| Request path/header | Client proposal | Never treated as proof of ownership |

### An owner tuple that looks valid yet has the wrong tenant

```text
course:course-99#co_owner@user:an
resource course-99 tenant=B
owner relation row tenant=A
```

This cannot be legitimized by reading `tenant=A` from the owner row or request. The **authoritative tenant of the resource** is foundational; owner grants must be stored/queried within matching scope. Database constraints, composite foreign keys, and API guards must prevent cross-tenant relation creation.

### Cross-tenant co-ownership

If a product supports co-ownership across organizations, it must be an **explicitly contracted exception**, such as `external_co_owner` or a scoped capability with TTL and approvals from both source and destination tenants. Never strip tenant checks across APIs and call it "collaboration support".

In this lesson's examples, **no cross-tenant co-ownership exists** unless explicitly stated by policy.

## 8. Direct vs. indirect ownership: the impact of groups

A group of 10 members is granted `co_owner` on 20 courses. When a group admin adds 1 new member, that person can immediately gain impact over all 20 courses.

**Takeaway:** `group:add_member` can act as an **indirect ownership-changing operation**. Even though the handler only inserts one membership row, the effect can equal granting dozens of owner bindings.

Check:

1. Is the actor authorized to manage the group **within the tenant**?
2. On which resources has the group been granted ownership?
3. Is the new member eligible to become a co-owner?
4. Are approval, group limits, or expiration required?
5. When a member is removed from the group, how are effective owner grants revoked?
6. Do nested groups, cycles, or wildcards amplify permissions?
7. Does policy distinguish direct owners from group-derived owners?

### Group nesting and cycles

```text
user:an member group:team-A
group:team-A member group:faculty-A
course:42#co_owner@group:faculty-A#member
```

Derive co-owner only if policy **permits transitive membership**. Graph traversal requires depth bounds, visited sets, tenant validation, and `Indeterminate` handling when unresolved. Never treat every graph path as a permission grant.

### Trusted relationship sources

A client can submit `{"ownerIds":["an","binh"]}`, but that is only input to **propose** a change. The PDP must never accept an owner list from the request body as a verified set of grants.

## 9. Shared ownership and object-/field-level permissions

Being a co-owner does not mean returning every column of data. For instance, course enrollments contain personal emails, unpublished grades, and internal grading notes.

- A course **co-owner** may edit course metadata.
- Viewing student emails may require a distinct purpose and assignment.
- Viewing unpublished grades is a separate action/field.
- Changing `tenantId`, `ownerId`, or publication status requires distinct actions.
- Bulk export is not automatically granted by content-editing permission.

### Three checks needed when an API loads nested resources

```text
GET /courses/course-42/students/enrollment-55

Check 1: Does actor have a relation/role with course-42?
Check 2: Does enrollment-55 actually belong to course-42/tenant-A?
Check 3: Which fields of enrollment-55 are permitted to be read?
```

Checking only course ownership while accepting arbitrary enrollment IDs introduces **BOLA/IDOR** on student records. Shared ownership does not eliminate deeper object-level authorization.

### Mass assignment

A content-update endpoint must never accept:

```json
{
  "title": "New lecture",
  "tenantId": "tenant-B",
  "primaryOwnerId": "attacker",
  "coOwnerIds": ["attacker"],
  "status": "published"
}
```

Server-side input allowlists/DTOs must accept only permitted content fields. Adding or removing owners must go through **separate actions and workflows**.

## 10. Ownership lifecycle: invite, pending, active, and revoke

Ownership requires state management rather than a binary flag.

```mermaid
flowchart TD
    I[Invited / proposed] -->|Accept + policy checks| A[Active co-owner]
    I -->|Reject or expire| E[Expired / rejected]
    A -->|Leave / removal approved| R[Revoked]
    A -->|Suspend| S[Suspended]
    S -->|Review / reactivate| A
    S -->|Revoke| R
    R -->|New authorized proposal| I
```

Depending on the product, an owner may be appointed directly by an authorized governance body rather than via invitation, provided it follows an **authorized and audited flow**.

### Workflow to add a co-owner

1. Proposer holds `course:propose_co_owner` within the exact tenant/resource.
2. Server creates a proposal containing `courseId`, `tenantId`, `targetUserId`, scope, expiry, and owner-set version.
3. Verify the invitee holds valid membership or an allowed guest flow.
4. Require independent approval if mandated by policy and risk level.
5. Invitee accepts using an authenticated identity and properly scoped invitation/token.
6. PEP re-checks source-of-truth, proposal, and conditions at commit.
7. Only then write the active owner grant, increment owner-set revision, audit, and invalidate caches.

**A pending invitation does not grant co-owner permissions** in this model. If a product allows "preview before accepting", that requires a separate permission, not governance access.

### The invitee is not "anyone holding the link"

An invitation token proves possession of a secret, but if policy requires a specific recipient, bind the token to identity, tenant, resource, target relation, TTL, and consumption state. Never allow replayable tokens to mint multiple owner grants.

## 11. Revoking, leaving ownership, and transferring primary owner

Three distinct actions exist:

| Action | Who performs it | Risk |
| --- | --- | --- |
| `course:leave_ownership` | Co-owner voluntarily leaves | Could leave the course with zero owners |
| `course:remove_co_owner` | Authorized parties remove another owner | Could seize control or oust dissenting owners |
| `course:transfer_primary_owner` | Changes primary contact | Could shift contact/accountability and special permissions |
| `course:move_tenant` | Changes owning organization | Could break tenant/ACL boundaries and linked data |

### Never remove the last owner

Establish an invariant in the example model:

```text
For every active course:
  count(active eligible direct co-owners) >= 1
```

If the last owner wishes to leave, the system must require **adding a new recipient first**, or invoking a controlled **platform-governed recovery workflow**. Never silently drop the last owner or assign an arbitrary user just to avoid an error.

**Note:** in an organizational ownership model, the "last owner" may be a valid organizational entity; the invariant must reflect defined semantics rather than blindly counting user IDs.

### Separating "primary" from the ownership set

When transferring primary owner from An to Binh:

- Binh must be active and eligible within the owner set.
- Changing primary **does not remove** An from the owner set.
- If primary holds special administrative privileges, require corresponding actions/approvals.
- Update metadata, notifications, audits, and business records per policy.

If **removing the primary owner themselves**, never leave `primaryOwnerId` pointing to a revoked user. In the example model, **transfer primary owner validly first** with proper actions/approvals and transaction guards; only then evaluate removing ownership. Another system might combine primary transfer and removal inside one authorized atomic transaction, provided both actions are verified and post-commit invariants hold.

## 12. Quorum and Separation of Duties for sensitive changes

A co-ownership system can require **multiple independent parties** to agree before performing critical operations.

**Quorum** is the count or proportion of eligible subjects required to approve. For example, requiring **at least two distinct direct active co-owners** to agree before removing a third co-owner.

**SoD — Separation of Duties** requires the proposer and approver to be independent identities when mandated by policy. It is never satisfied by one person submitting two IDs in a request body.

### Three co-owners example

```text
Course 42:
  An    active direct co-owner
  Binh  active direct co-owner
  Chi   active direct co-owner

Proposal: An wants to remove Chi from the owner set.
Illustrative rules:
  - An is the proposing co-owner.
  - Binh is the second co-owner, approving independently.
  - Chi cannot use her vote to impersonate Binh.
  - Both An and Binh must remain active at execution time.
  - Approval binds to exact target Chi, course 42, tenant A, and revision.
  - After removing Chi, at least two active owners (An and Binh) remain.
```

In this example, policy requires **two current co-owners other than the target**. With only two owners and a request to remove one, there are not enough remaining owners to meet quorum. The system must **add a valid owner first** or use a dedicated recovery/delegation flow, never silently relaxing quorum.

### Quorum is not the number of approval rows

Two approvals from the same person, two sessions of the same user, or the same user wearing two roles **do not constitute two independent people**. Verify by **authenticated subject ID**, membership status, revocation state, and SoD rules.

| Condition | Valid evidence | Insufficient |
| --- | --- | --- |
| Approver has authority | Active membership/co-owner grant + approval action | `approverId` in request |
| Independent of proposer | Verified `approverId != requesterId` | Two tokens of the same user |
| Proposal binding | Matching target/resource/tenant/action/owner-set version | Any approval with `status=approved` |
| Expiration | Expiry stored in trusted workflow source | Client-sent timestamp |
| Replay protection | `consumed/applied` status and idempotency | Reusable approval ID |

### When should quorum not be used?

Minor content edits do not need two-person approval. Reserve quorum for high-impact actions such as revoking co-ownership, changing a privileged primary owner, deleting resources, changing tenants, or exporting highly sensitive data. Requiring quorum for every edit stalls operations and pushes users toward workarounds. Grant permissions by **action impact**, not by a generic "owner" label.

## 13. Proposals and approvals must bind to specific contents

An approval granted for **adding Hoa as a viewer-like co-owner in tenant A** must never be used to:

- Add Hoa as a full owner in tenant B.
- Add a different user.
- Remove An from the owner set.
- Apply to a different course.
- Apply after the owner set has changed, if policy requires re-approval.
- Apply after the approval has expired, been revoked, or been consumed.

Illustrative proposal:

```json
{
  "id": "owner-change-77",
  "action": "course:remove_co_owner",
  "tenantId": "tenant-A",
  "courseId": "course-42",
  "targetUserId": "user:chi",
  "proposedBy": "user:an",
  "expectedOwnerSetVersion": 21,
  "status": "approved",
  "approvers": ["user:binh"],
  "expiresAt": "2026-12-01T00:00:00Z"
}
```

The structure above is an illustrative contract; **do not trust** this object if supplied directly in a request body. The PEP must fetch proposals/approvals from an authoritative workflow store, verifying approvers via sessions at approval time and validity conditions at enforcement time.

### Binding both underlying data and approvals

If the owner-set revision increments from 21 to 22 because another owner was added or revoked, an approval from revision 21 may no longer be valid. That is not an "implementation inconvenience"; it is a control against applying governance decisions to a changed state.

An immutable content hash of the proposal can be used, though a hash **does not prove authorization** if anyone can alter the source proposal without auditing.

## 14. SQL: storing the owner set and protecting integrity

Simple data model for **direct user co-owners**:

```sql
-- PostgreSQL-style, simplified for illustration.
CREATE TABLE courses (
  tenant_id          TEXT NOT NULL,
  course_id          TEXT NOT NULL,
  status             TEXT NOT NULL,
  version            BIGINT NOT NULL,
  owner_set_version  BIGINT NOT NULL,
  primary_owner_id   TEXT NULL,
  PRIMARY KEY (tenant_id, course_id)
);

CREATE TABLE course_co_owners (
  tenant_id    TEXT NOT NULL,
  course_id    TEXT NOT NULL,
  user_id      TEXT NOT NULL,
  status       TEXT NOT NULL,
  expires_at   TIMESTAMPTZ NULL,
  revision     BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, course_id, user_id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses(tenant_id, course_id)
);
```

This is **not a complete production migration**. When implementing, you need to:

- Add a tenant membership table with composite FKs or authoritative membership checks.
- Constrain `status` to enum/allowed values.
- Ensure `primary_owner_id` is an active co-owner (may require transaction logic/triggers since active status depends on state and time).
- Add policies for valid-from/expiry, revoked records, versioning, and auditing.
- Keep the owner set non-empty via transactions, because single-row CHECK constraints usually **cannot enforce row counts in another table**.
- Prevent data leaks across indexing/partitioning, backups, caches, and logs.
- If resource IDs are only unique within a tenant, every FK and lookup must include `tenant_id`.

### Querying active co-owners

```sql
SELECT 1
FROM course_co_owners AS co
JOIN tenant_memberships AS m
  ON m.tenant_id = co.tenant_id
 AND m.user_id = co.user_id
WHERE co.tenant_id = :verified_tenant_id
  AND co.course_id = :course_id
  AND co.user_id = :authenticated_user_id
  AND co.status = 'active'
  AND (co.expires_at IS NULL OR co.expires_at > :server_now)
  AND m.status = 'active'
  AND (m.expires_at IS NULL OR m.expires_at > :server_now);
```

This query assumes the membership table contains the referenced columns. Filtering by `tenant_id` in the query **does not prove** the user is authorized if `verified_tenant_id` came from an unchecked client header. The resource tenant must be verified from the source of truth.

### Removing an owner requires a transaction, not just DELETE

```sql
-- This illustrates only the locking step to prepare checks.
BEGIN;

SELECT owner_set_version, status
FROM courses
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
FOR UPDATE;

-- Then verify within the same consistency mechanism:
-- 1. current memberships and active co-owner grants;
-- 2. independent proposal/approval matching target and revision;
-- 3. remaining active owners >= minimum after removal;
-- 4. idempotency/consumed state.
-- Only when all hold: UPDATE/DELETE owner grant,
-- increment owner_set_version, record audit/outbox, and COMMIT.
```

Never allow two concurrent requests to **each observe one remaining owner** and both delete the last two owners, leaving an empty owner set. Protect using locks, versioning, appropriate transaction isolation, or equivalent mechanisms.

## 15. TypeScript: decisions based on the owner set

This example defines the following policy:

- `course:update_content`: an active co-owner in the right tenant may edit a `draft` course, subject to a field allowlist.
- `course:remove_co_owner`: actor is a direct co-owner; holds trusted approval from **another direct active co-owner** who is not the target, all within the right tenant; **at least two direct active co-owners** remain after removal; approval matches target, action, owner-set version, and expiration.

This is an **illustrative policy with explicit conditions**. Real products may require unanimous owner consent, a 2/3 vote, resource-type-specific permissions, or recovery exceptions; never assume a single threshold is universal.

### 15.1. Data types

```ts
type OwnerAction =
  | "course:update_content"
  | "course:remove_co_owner";

type VerifiedActor = {
  userId: string;         // From authenticated session.
  tenantId: string;       // Verified active membership for this tenant.
  membershipRevision: number;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  version: number;
  ownerSetVersion: number;
  primaryOwnerId: string; // Must be in the direct active co-owners set.
};

type OwnerSnapshot = {
  // Contains only direct co-owners with active grant + active membership,
  // unexpired, loaded from source of truth.
  activeDirectCoOwnerIds: ReadonlySet<string>;
  ownerSetVersion: number;
};

type VerifiedRemovalApproval = {
  id: string;
  courseId: string;
  tenantId: string;
  action: "course:remove_co_owner";
  requesterId: string;
  targetUserId: string;
  approvedByIds: readonly string[]; // Verified by workflow at approval time.
  expectedOwnerSetVersion: number;
  status: "approved" | "revoked" | "applied";
  expiresAtMs: number;
  revision: number;
};

type OwnerCommand =
  | { action: "course:update_content" }
  | {
      action: "course:remove_co_owner";
      targetUserId: string;
      approval: VerifiedRemovalApproval;
    };

type OwnerDecision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

Names like `VerifiedActor` and `VerifiedRemovalApproval` are **trust contracts**; they do not automatically make data verified. Never construct them directly from `req.body` and pass them into the PDP.

### 15.2. PDP evaluating action, tenant, owner set, and approval

```ts
function decideOwnerCommand(
  actor: VerifiedActor,
  course: Course,
  owners: OwnerSnapshot,
  command: OwnerCommand,
  evaluatedAtMs: number,
): OwnerDecision {
  if (
    actor.tenantId !== course.tenantId ||
    owners.ownerSetVersion !== course.ownerSetVersion
  ) {
    return { effect: "Deny", reason: "SCOPE_OR_VERSION_MISMATCH" };
  }

  const ids = owners.activeDirectCoOwnerIds;
  if (!ids.has(course.primaryOwnerId)) {
    return { effect: "Deny", reason: "INVALID_PRIMARY_OWNER" };
  }
  if (!ids.has(actor.userId)) {
    return { effect: "Deny", reason: "NOT_ACTIVE_DIRECT_OWNER" };
  }

  if (command.action === "course:update_content") {
    return course.status === "draft"
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "NOT_DRAFT" };
  }

  if (command.action === "course:remove_co_owner") {
    const a = command.approval;

    if (
      a.status !== "approved" ||
      a.action !== command.action ||
      a.tenantId !== course.tenantId ||
      a.courseId !== course.id ||
      a.requesterId !== actor.userId ||
      a.targetUserId !== command.targetUserId ||
      a.expectedOwnerSetVersion !== course.ownerSetVersion ||
      evaluatedAtMs >= a.expiresAtMs ||
      !ids.has(command.targetUserId) ||
      command.targetUserId === course.primaryOwnerId ||
      command.targetUserId === actor.userId
    ) {
      return { effect: "Deny", reason: "APPROVAL_NOT_APPLICABLE" };
    }

    const independentApprovers = new Set(
      a.approvedByIds.filter(id =>
        id !== actor.userId &&
        id !== command.targetUserId &&
        ids.has(id),
      ),
    );

    if (independentApprovers.size < 1) {
      return { effect: "Deny", reason: "QUORUM_NOT_MET" };
    }

    // Policy sample: two retained owners is the minimum limit.
    if (ids.size - 1 < 2) {
      return { effect: "Deny", reason: "TOO_FEW_REMAINING_OWNERS" };
    }

    return { effect: "Permit" };
  }

  return { effect: "Deny", reason: "UNKNOWN_ACTION" };
}
```

**Key point:** Approvals must be issued by an authoritative workflow that protects approval permissions when each vote is cast and preserves record integrity. The PDP only inspects **verified approval evidence** and current validity; it does not replace the workflow's `course:approve_owner_change` action.

In the policy above, group-derived owners are **not** counted as direct owners toward quorum. If a product lets group-derived owners participate, it must resolve individual identities, prevent duplicate votes from the same user, and define counting and currency rules clearly.

### 15.3. Resolver must verify data sources

```ts
async function loadOwnerDecisionContext(
  session: VerifiedSession,
  requestedTenantId: string,
  courseId: string,
): Promise<{
  actor: VerifiedActor;
  course: Course;
  owners: OwnerSnapshot;
} | null> {
  const course = await courseRepo.findById(courseId);
  if (!course || course.tenantId !== requestedTenantId) return null;

  const membership = await membershipRepo.findCurrent(
    session.userId,
    course.tenantId,
  );

  if (
    !membership ||
    membership.status !== "active" ||
    membership.tenantId !== course.tenantId ||
    membership.userId !== session.userId ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= Date.now())
  ) {
    return null;
  }

  // Repository contract: filter active + expiry + membership
  // for EACH co-owner, scoped to tenant/course; return snapshot version.
  const owners = await ownerRepo.loadActiveDirectOwners({
    tenantId: course.tenantId,
    courseId: course.id,
  });

  if (owners.ownerSetVersion !== course.ownerSetVersion) {
    // Do not evaluate using data from two mismatched revisions.
    return null;
  }

  return {
    actor: {
      userId: session.userId,
      tenantId: course.tenantId,
      membershipRevision: membership.revision,
    },
    course,
    owners,
  };
}
```

This example assumes `VerifiedSession` is created exclusively by the authentication layer. If `ownerRepo` or the membership PIP fails, the handler must **distinguish timeouts from lack of permission** and never fabricate fake owners. In distributed systems, snapshots can change after being returned, requiring write-time guards.

### 15.4. PEP: handling the remove owner action

```ts
async function removeCoOwner(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  const command = parseRemoveOwnerCommand(req.body);
  // Accepts only targetUserId and approvalId (reference);
  // rejects client-asserted approvedByIds, status, tenantId.
  if (!command.ok) return res.sendStatus(400);

  let resolved;
  let approval: VerifiedRemovalApproval | null;
  try {
    resolved = await loadOwnerDecisionContext(
      session,
      req.params.tenantId,
      req.params.courseId,
    );

    if (!resolved) return res.sendStatus(404);

    // Fetch approval from authoritative workflow store.
    approval = await approvalRepo.loadVerified(command.value.approvalId);
  } catch {
    await auditUnavailable(req, "OWNER_ATTRIBUTE_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!approval) return res.sendStatus(403);

  const decision = decideOwnerCommand(
    resolved.actor,
    resolved.course,
    resolved.owners,
    {
      action: "course:remove_co_owner",
      targetUserId: command.value.targetUserId,
      approval,
    },
    Date.now(),
  );

  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:remove_co_owner", decision.reason);
    return res.sendStatus(403);
  }

  // Transaction must re-verify:
  // - actor, approver, and target are active co-owners in the exact tenant;
  // - approval/action/proposal/target/revision, not revoked/consumed;
  // - independent quorum, >=2 owners remaining;
  // - primary owner remains an active direct owner post-commit;
  // - no owner set or grant changes between check and commit;
  // - all DB changes and outbox commit consistently.
  const result = await ownerRepo.removeWithQuorumGuards({
    actorId: resolved.actor.userId,
    tenantId: resolved.course.tenantId,
    courseId: resolved.course.id,
    targetUserId: command.value.targetUserId,
    approvalId: approval.id,
    expectedApprovalRevision: approval.revision,
    expectedOwnerSetVersion: resolved.course.ownerSetVersion,
    requiredAction: "course:remove_co_owner",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "removed") return res.sendStatus(503);

  await auditApplied(req, "course:remove_co_owner");
  return res.sendStatus(204);
}
```

`parseRemoveOwnerCommand`, `ownerRepo`, `approvalRepo`, and `audit*` are **illustrative interfaces**. The name `removeWithQuorumGuards` **does not guarantee safety on its own**: repository code must actually verify those conditions inside the defined transaction/consistency mechanism.

Never invoke `removeCoOwner` with a client-constructed principal or approval. Checking only HTTP `POST` or the mere existence of `approvalId` does not prove the action is permitted.

## 16. Source data and transaction context can conflict

Suppose a client requests:

```http
POST /api/tenants/tenant-A/courses/course-42/remove-owner
Content-Type: application/json

{
  "targetUserId": "user:chi",
  "approvalId": "owner-change-77",
  "approved": true,
  "ownerSetVersion": 21
}
```

The server must read the authoritative proposal/approval and current course/owner set. If:

```text
Request:
  tenant A, target Chi, version 21

Course repository:
  course-42 tenant A, ownerSetVersion 22

Approval store:
  owner-change-77 expectedOwnerSetVersion 21
```

then the approval may be **stale**; do not ignore the version to preserve a "smooth UX". Changes to the owner set can alter quorum or accountability relationships and require re-verification.

### Trust of each attribute

| Attribute | Client may supply? | Trusted source for authorization |
| --- | --- | --- |
| Course ID | Yes, as target | Resource repository |
| Tenant ID | Yes, as proposed scope | Resource tenant + membership |
| Target user | Yes, as proposed subject | Identity/membership and proposal binding |
| Owner list | Not as proof of authority | Ownership/relation store |
| Approval ID | Yes, as reference | Approval service with valid signature/provenance |
| Approved state | No | Workflow store |
| Owner set version | May send for optimistic concurrency | Authoritative backend record |
| Approvers | Cannot self-assert | Session/proposal approval records |
| Recent MFA | Cannot self-assert | Session/authentication provider |
| Expiration | No | Server clock and server-controlled data |

**Attribute trust** means verifying provenance, authority, integrity, freshness, scope, and binding—not merely validating ID string syntax.

## 17. Concurrency: preventing removal of the last two owners

A classic TOCTOU bug occurs when two co-owners A and B both try to leave simultaneously:

```text
t0: owner set = {A, B}.
t1: Request A checks "B remains" -> allows A to leave.
t2: Request B checks "A remains" -> allows B to leave.
t3: Both commit -> owner set = {}.
```

**This is a bug if the application checks the owner count before the transaction without proper locking or versioning/constraints.**

Under a policy allowing `course:leave_ownership`, the transaction must guarantee **sufficient active eligible owners remain post-commit**. You can use:

- Row locks on resource/owner-set version and re-reading the owner set inside the transaction.
- Optimistic concurrency: each commit increments `ownerSetVersion`, causing stale requests to return `409 Conflict`.
- Business constraints enforced in the service or appropriate DB triggers/constraints, not merely client validation.
- Transactional outbox: `OwnershipChanged` events are written only if the ownership update commits.
- Re-verifying active memberships, approvals, and effective permissions per policy.

### Approval valid at check time but revoked before commit

```text
t0: An/Binh active co-owners; approval to remove Chi is valid.
t1: PDP Permit.
t2: Binh revokes approval or loses co-owner status.
t3: An attempts to remove Chi.
```

If policy requires the approver to remain authorized at enforcement time, the transaction must deny or report conflict at `t3`. A stale `Permit` decision is not an immutable license to write.

### Multi-service consistency

If owner grants reside in database A while approvals live in service B, a single SQL transaction cannot lock both sources. Design a consistency/lease/revision contract or state-transition approval flow to prevent applying revoked approvals. Do not merely add an `expectedRevision` field to requests and assume all races are eliminated.

## 18. Caches, graph revisions, and revocation effectiveness

A user is removed from the owner set yet the authorization cache still holds `Permit`. This risk is especially acute when group ownership grants access across many resources.

### Cache keys must be adequately scoped

```text
Dangerous:
  cache(userId, "isOwner")

Better:
  cache(subjectId,
        tenantId,
        action,
        resourceType,
        resourceId,
        ownerSetVersion,
        groupGraphRevision,
        resourceVersion,
        policyVersion,
        relevantContextFingerprint)
```

This list illustrates decision-affecting factors; specific designs must invalidate appropriately whenever owners, group memberships, roles, resource states, or policies change.

### Revocation is not automatically instantaneous

If owner rights are revoked at 10:00 while a request hits a cached Permit until 10:05, the system must uphold a **revocation latency commitment** matching action sensitivity. For `course:remove_co_owner` or `course:delete`, prefer live checks/transaction guards over cached metadata.

Never fall back to an expired `Permit` cache when the PIP is unavailable just to keep the system running: that is **fail open**.

### When a group owner changes

Removing someone from a group may revoke ownership across 20 courses. Cache invalidation must affect **all related decisions**, not just one course ID. You can use graph revisions, dependency tracking, or policy engines supporting consistency tokens; match the choice to actual system semantics.

## 19. Function-level protection: ownership operations are privileged actions

Execution paths requiring separate protection:

| Entry point | Action | Risk |
| --- | --- | --- |
| `POST /courses/:id/owners/propose` | `course:propose_co_owner` | Regular user adds themselves as owner |
| `POST /owner-invitations/:id/accept` | `course:accept_co_ownership` | Invite link replayed or used with wrong identity |
| `POST /courses/:id/owners/remove` | `course:remove_co_owner` | One owner ousts another against rules |
| `PATCH /courses/:id/content` | `course:update_content` | Payload alters owner/tenant/status |
| GraphQL `removeCoOwner` | `course:remove_co_owner` | Resolver bypasses PEP |
| Worker `OwnershipTransferJob` | Transfer owner action | Service account exceeds requester's permissions |
| Internal RPC `AssignOwner` | `course:grant_owner` | Skips policy because call is internal |
| Admin tool or CLI | Governance action | Support/admin roles treated as omnipotent |

Place guards in the **domain service** for ownership governance operations so REST, GraphQL, workers, and legacy APIs cannot bypass them. Route-level middleware helps, but is **insufficient** if another caller invokes the service directly without checks.

### Preventing BFLA and BOLA simultaneously

- **BFLA:** an editor invokes `course:remove_co_owner` despite lacking the action.
- **BOLA:** a co-owner of course 42 uses valid authority to remove an owner from course 99.
- **Field-level:** an editor updates `coOwnerIds` through the content endpoint.
- **Cross-tenant:** an owner of course A acts on course B in another tenant.

A complete policy and test suite must test **all four categories**.

## 20. Shared ownership does not grant export or sensitive data permissions

Co-owners of a course may manage content without being permitted to view every student's personal profile.

| Data/action | What co-owners might be allowed | Additional considerations |
| --- | --- | --- |
| Title, outline | Edit draft | Course status, field allowlist |
| Enrollment list | View assigned student list | Tenant and object-row scope |
| Student emails | Not by default | Purpose, field permission, data minimization |
| Unpublished grades | Not by default | Grader permissions, assignment, state |
| Internal reviewer notes | Not by default | Separate internal-read action |
| Full dataset export | Not by default | `report:export`, row/field scope, MFA/approval if needed |
| Delete course | Not by default | Governance action and quorum |
| Move course across tenants | Not by default | Source/target governance, privacy, data lifecycle |

For `GET /courses/:id/enrollments`, the PEP must verify the **co-owner relation on the course**, then restrict enrollments and fields per policy. Never return all rows merely because the subject owns one course in the tenant.

### Public access is not ownership

A public course may let anonymous users read metadata. That does not make anonymous users co-owners or allow edits. Never treat wildcard share/public relations as an owner edge.

## 21. Auditing and explainability of ownership changes

For multi-owner resources, audit logs must answer **who added, approved, or removed whom, in which tenant/resource, under which proposal and version**.

Example when removing an owner encounters a transaction conflict:

```json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "actorId": "user:an",
  "tenantId": "tenant-A",
  "action": "course:remove_co_owner",
  "resourceType": "course",
  "resourceId": "course-42",
  "targetUserId": "user:chi",
  "proposalId": "owner-change-77",
  "approvalId": "approval-77",
  "approvedBy": ["user:binh"],
  "ownerSetVersion": 21,
  "policyVersion": "ownership-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "OWNER_SET_CHANGED",
  "traceId": "req-7ca2"
}
```

This is an illustrative sample. **Never log tokens, secrets, private notes, or student payloads** in routine logs. Relationship/approval graphs can themselves be sensitive, requiring access controls on who can read audit logs.

### Distinguishing decision from outcome

- `Permit`: PDP allowed based on evaluated context.
- `Denied`: policy refused.
- `Indeterminate`: insufficient trustworthy data.
- `Applied`: transaction actually committed.
- `Conflict`: owner set, revision, approval, or resource changed before write.
- `NotExecuted`: request produced no business effect.

**Permit does not equal Applied.** Audit logs should preserve this distinction even when the UI displays only a brief message.

### Auditing group-granted ownership

When a group is granted co-ownership across multiple courses, logs should reflect **effective impact**, relation scope, and policy changes. Simply logging "added user to group" without noting they just gained administrative control over dozens of resources is insufficient.

## 22. Common design flaws and vulnerabilities

### 22.1. Treating owner as an account-wide boolean flag

`isOwner=true` on course 42 is reused on course 99. **Fix:** bind owner permissions to resource ID, tenant, and action.

### 22.2. Allowing co-owners to perform every action

A content co-owner can delete the resource or grant admin. **Fix:** separate `update_content`, `remove_co_owner`, `delete`, `export`, and ABAC/SoD conditions.

### 22.3. Relying solely on ownerIds in the request

Client sends `ownerIds=["attacker"]` and the backend feeds it to the PDP. **Fix:** authoritative owner set comes from the database/relationship service; payloads are only proposals.

### 22.4. Adding owners via profile/content edit endpoints

An editor changes `primaryOwnerId` or `coOwnerIds` via mass assignment. **Fix:** input allowlists and dedicated governance actions.

### 22.5. Removing the last owner

A request leaves the owner set empty; no one can administer the resource. **Fix:** invariants and transaction guards, plus controlled recovery workflows.

### 22.6. Two concurrent removal requests

Both pass the "another owner remains" check and commit together. **Fix:** serialization/locking/versioning and re-checking owner count at commit time.

### 22.7. One person self-approving via multiple sessions

Quorum counts tokens or approval rows. **Fix:** verify distinct subject IDs, active permissions, and current status.

### 22.8. Approval not bound to target/version

An approval to remove Chi is reused to remove Binh, or applied against an old owner-set revision. **Fix:** bind approvals to action, target, tenant, resource, and revision.

### 22.9. Tenant admin treated as owner by default

An admin in tenant A gains owner access to course B. **Fix:** separate governance actions and tenant/object relations; never infer ownership from an admin label.

### 22.10. Group granted ownership without impact analysis

Adding a user to a group makes them co-owner of many resources. **Fix:** treat group membership changes as permission-altering operations requiring review and fan-out auditing.

### 22.11. Cache not updated after revocation

A user removed from the owner set still holds a cached `Permit`. **Fix:** invalidation/revisions and write-time guards on sensitive actions.

### 22.12. Secondary APIs bypass controls

REST enforces a PEP while GraphQL or a worker invokes `assignOwner` directly. **Fix:** centralized domain authorization guards across all entry points.

### 22.13. Forgetting field/row permissions

A course co-owner sees all student emails/internal grades of other courses. **Fix:** continue enforcing object/tenant/field scoping.

### 22.14. Worker uses service account as owner

A job receives `isAuthorized=true` and transfers course ownership without verifying user delegation. **Fix:** verify delegation, scope, and currency inside the worker.

## 23. Shared ownership test matrix

Assume fixture:

```text
tenant-A:
  course-42: draft, ownerSetVersion=21
  direct active co-owners: An, Binh, Chi
  editor: Hoa
  viewer: Dung
  invited co-owner: Lan (pending)

tenant-B:
  course-99: draft, direct co-owner: Minh

Approval:
  owner-change-77: An proposes removing Chi
  Binh approves independently
  target=Chi, tenant=A, course=42, version=21
```

### 23.1. Permissions and scope

| Subject | Action | Resource/context | Expected |
| --- | --- | --- | --- |
| An | `course:update_content` | Course 42 draft, same tenant | Permit |
| Binh | `course:update_content` | Course 42 draft | Permit |
| Hoa | `course:update_content` | Assigned editor | Per separate editor policy, not owner |
| Hoa | `course:remove_co_owner` | Course 42 | Deny |
| Dung | `course:propose_co_owner` | Course 42 | Deny |
| Lan | `course:update_content` via ownership | Pending invite | Deny |
| An | `course:remove_co_owner` | Chi, valid Binh approval | May Permit |
| An | `course:remove_co_owner` | Binh, approval was for Chi | Deny |
| An | `course:remove_co_owner` | Chi, owner set version 22 | Deny/Conflict |
| An | `course:remove_co_owner` | Chi, expired approval | Deny |
| An | `course:remove_co_owner` | Chi, self-approved | Deny |
| An | `course:remove_co_owner` | Chi, Binh revoked before commit | Conflict/Deny |
| Binh | `course:remove_co_owner` | An is primary, valid Chi approval | Deny; must validly transfer primary first |
| An | `course:remove_co_owner` | Course 99 tenant B | Deny |
| Chi | `course:leave_ownership` | Course 42, other owners remain | Per self-leave policy |
| Last owner | `course:leave_ownership` | Would empty owner set | Deny |
| Tenant admin A | `course:remove_co_owner` | No dedicated grant | Deny |
| Worker without delegation | `course:remove_co_owner` | Message has `isAuthorized=true` | Do not execute |
| Any actor | Policy service timeout | Privileged action | Fail closed |

### 23.2. PDP unit tests

```ts
import { expect, it } from "vitest";

const activeOwners = new Set(["an", "binh", "chi"]);
const actor: VerifiedActor = {
  userId: "an",
  tenantId: "tenant-A",
  membershipRevision: 8,
};

const course: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  status: "draft",
  version: 17,
  ownerSetVersion: 21,
  primaryOwnerId: "an",
};

const snapshot: OwnerSnapshot = {
  activeDirectCoOwnerIds: activeOwners,
  ownerSetVersion: 21,
};

const approval: VerifiedRemovalApproval = {
  id: "approval-77",
  courseId: "course-42",
  tenantId: "tenant-A",
  action: "course:remove_co_owner",
  requesterId: "an",
  targetUserId: "chi",
  approvedByIds: ["binh"],
  expectedOwnerSetVersion: 21,
  status: "approved",
  expiresAtMs: Date.now() + 60_000,
  revision: 4,
};

it("allows co-owner to update a draft", () => {
  expect(decideOwnerCommand(
    actor, course, snapshot,
    { action: "course:update_content" },
    Date.now(),
  ).effect).toBe("Permit");
});

it("requires independent active approval for owner removal", () => {
  expect(decideOwnerCommand(
    actor, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "chi",
      approval,
    },
    Date.now(),
  ).effect).toBe("Permit");

  const forged = { ...approval, approvedByIds: ["an"] };
  expect(decideOwnerCommand(
    actor, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "chi",
      approval: forged,
    },
    Date.now(),
  ).effect).toBe("Deny");
});

it("does not remove owner using approval for another target", () => {
  expect(decideOwnerCommand(
    actor, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "binh",
      approval,
    },
    Date.now(),
  ).effect).toBe("Deny");
});

it("denies a removal when only two active owners remain", () => {
  const twoOwners = {
    ...snapshot,
    activeDirectCoOwnerIds: new Set(["an", "chi"]),
  };

  expect(decideOwnerCommand(
    actor, course, twoOwners,
    {
      action: "course:remove_co_owner",
      targetUserId: "chi",
      approval,
    },
    Date.now(),
  ).effect).toBe("Deny");
});

it("does not remove current primary owner without transfer", () => {
  const actorB: VerifiedActor = { ...actor, userId: "binh" };
  const approvedForPrimary: VerifiedRemovalApproval = {
    ...approval,
    requesterId: "binh",
    targetUserId: "an",
    approvedByIds: ["chi"],
  };

  expect(decideOwnerCommand(
    actorB, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "an",
      approval: approvedForPrimary,
    },
    Date.now(),
  ).effect).toBe("Deny");
});
```

**Test note:** `forged` is test data for exercising the pure PDP. In production, `VerifiedRemovalApproval` must originate from an authoritative workflow, never client JSON. Fixtures should also use deterministic mocked clocks to avoid flaky tests.

### 23.3. PEP integration tests and database state

```text
Given: Hoa only has an editor relation on course-42
When:  Hoa calls the API to remove co-owner Chi
Then:  PEP denies
And:   owner set and ownerSetVersion remain unchanged
And:   no OwnershipChanged event is emitted

Given: An and Binh agree to remove Chi matching proposal/version
When:  An executes remove co-owner
Then:  Chi is revoked per policy
And:   owner set retains An and Binh
And:   approval is consumed, ownerSetVersion increments
And:   audit and outbox reflect Applied only after commit

Given: An uses the approval for removing Chi to remove Binh
When:  An changes targetUserId in the request
Then:  approval binding mismatches
And:   Binh remains owner, no event emitted

Given: An has a Permit and valid approval
When:  Binh's ownership is revoked before commit
Then:  quorum guard is no longer satisfied
And:   removing Chi does not commit

Given: a user in tenant B guesses course-42 owner APIs
When:  Sending an approval ID or owner ID belonging to tenant A
Then:  PEP denies/hides the resource
And:   does not disclose the owner list outside permission
```

### 23.4. Concurrency, caching, and lifecycle

Additional tests:

1. Two owners leave concurrently when only two remain; no unowned state occurs.
2. Concurrent add-owner and remove-owner; owner-set revision conflicts properly.
3. Expired/replayed invitation does not create an active owner.
4. Co-owner suspended/removed from tenant; owner permissions become ineffective.
5. Owner grant revoked while PDP cache still holds Permit.
6. Group member removed; group-derived ownership expires per policy.
7. Nested group cycles do not hang the evaluator or grant Permit.
8. Proposal reused twice after approval is already applied/consumed.
9. Reviewer and proposer are the same user across two sessions/roles.
10. Owner set contains a identically named user in tenant B; no namespace collision.
11. PIP/approval store timeout; do not execute.
12. GraphQL/REST/worker for the same action block equivalently.
13. Mass assignment via content PATCH does not alter owner list/`primaryOwner`.
14. `course:export_data` permission is not derived solely from co-owner unless policy grants it.
15. Logs/audits do not record access tokens or excessive personal data.

**Negative tests must assert side effects**, not just HTTP status codes. Conversely, Permit tests must prove valid operations succeed, avoiding a broken system that denies everything while negative tests falsely pass.

## 24. Hands-on exercise: a course with multiple co-owners

A training platform has:

```text
tenant-A:
  course-42:
    status=draft
    primaryOwner=An
    active direct co-owners={An,Binh,Chi}
    editor={Hoa}
    ownerSetVersion=21

tenant-B:
  course-99:
    active direct co-owners={Minh}
```

Required actions are `course:update_content`, `course:propose_co_owner`, `course:accept_co_ownership`, `course:remove_co_owner`, `course:transfer_primary_owner`, `course:delete`.

Tasks:

1. **Draw the ReBAC graph** for subjects, tenants, courses, owners/editors and describe direct vs. indirect permissions.
2. **Build a permission matrix** for viewer, editor, co-owner, tenant admin, and platform operator per action.
3. **Model the ownership store** with status, expiry, `ownerSetVersion`, primary owner, and composite tenant binding.
4. **Design the invitation:** An proposes Hoa as owner; what must the recipient prove and when does the grant become active?
5. **Write the quorum policy:** An wants to remove Chi, Binh approves; specify distinct identities, target binding, expiry, `ownerSetVersion`, and minimum owners.
6. **Prevent orphans:** An and Binh concurrently leave a course with only two owners; describe the transaction guard needed to preserve the invariant.
7. **Write PEP/PDP:** resolve owner grants from source of truth, tenant/resource binding, and Permit only granted actions.
8. **Prevent bypasses:** forged `ownerIds`, swapped `tenantId`, approval from another course, and unguarded GraphQL or workers.
9. **Audit/tests:** write at least 12 cases covering approved/expired/revoked, wrong tenant, self-approval, last owner, races, PIP timeout, and stale caches.
10. **Recovery:** design a controlled workflow when all real owners become ineligible (e.g., resignation or deactivated accounts) without arbitrarily granting permanent ownership to admins.

### Self-assessment question

**Scenario:** An and Binh co-own course 42. The API lets An send `PATCH /courses/42` with `{"coOwnerIds":["an"]}` because An is an owner. After the request, Binh loses permissions without any approval or dedicated governance action.

**Answer:** The system confused **content editing permission** with **ownership governance permission**, likely compounded by mass assignment. Shared ownership does not allow one owner to unilaterally remove another. It must use `course:remove_co_owner`, verify tenant, target, proposal/approval, quorum, and owner-set revision, and guard the result inside a transaction.

## Key takeaways

**Shared ownership is a model where multiple principals hold valid owner relations on the same resource**, sharing responsibility and avoiding single-person dependency. Yet **the owner relation is not omnipotent permission**: reading, editing, publishing, exporting, adding/removing co-owners, transferring primary owner, and deleting the resource each require dedicated actions and conditions.

To stay secure, bind ownership to the **authoritative resource and tenant**, manage invitations/states/revocations, distinguish direct from group-derived owners, protect owner-grant write paths, and prevent orphans. For sensitive changes, **quorum, SoD, approval binding, owner-set versioning, and transaction guards** prevent self-privilege escalation, arbitrary ousting, and race conditions. The PIP provides trusted relations, the PDP evaluates policies, and the PEP enforces server-side; auditing and **no-side-effect** testing prove co-ownership rules are faithfully enforced in practice.
