# Member relationship: membership relationships in Relationship-Based Access Control

## Learning objectives

In **Relationship-Based Access Control (ReBAC)**, access permissions depend on **relationships between a subject and a resource** or relationships connected through intermediate objects. For example, an instructor has permission to edit a course because they are a **member of the editorial group linked to that course**, rather than simply because their account carries an `isEditor=true` flag.

**Member relationship** is the relationship **"which organization, group, workspace, course, or collection of objects is the subject a member of?"**. That relationship can form the basis for direct permissions or permissions derived along a graph path. However, **being a member does not mean having all permissions by default**: the policy must still define what the `member` relation means, where it propagates, whether it is currently active, and which actions are allowed.

This lesson belongs to the **Relationship-based** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The content integrates the **subject–action–resource–context** model, distinguishing authentication from authorization, RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and testing access control vulnerabilities.

After studying this lesson, you will be able to:

1. Explain membership relationships in ReBAC and distinguish them from **role assignment, ownership, ACL**, and enrollment.
2. Model direct and indirect membership using **relationship tuples** or join tables, including **group membership** and usersets.
3. Build `viewer`, `editor`, and `owner` rules from clearly defined relations without assuming every relation can propagate permissions.
4. Enforce **tenant boundaries**, invitation states, expirations, and membership revocation lifecycles.
5. Enforce membership-based policies through **PIP–PDP–PEP** and protect consistency at write time.
6. Write SQL queries, illustrative TypeScript code, and test matrices against BOLA/IDOR, data leakage, privilege escalation, and stale caches.
7. Analyze the impact of adding/removing relationships, nested groups, and API/worker paths invoking sensitive functions.

## 1. From roles to relationships: why do we need "member"?

Consider a multi-tenant training platform with:

- Tenant A managing many courses.
- Group `editorial-team-A` consisting of content editors.
- Course `course-42` granting editing permissions to **active members** of group `editorial-team-A`.
- Students allowed to view a course when they have an `enrolled` relationship and the course is open for study.
- Academic managers able to approve certain assigned courses, not every course in the tenant.

If a tenant-wide `editor` role were simply assigned to everyone in the group, a person could accidentally edit all courses in tenant A. ReBAC represents precisely **which resource is linked to which group**.

```text
user:an
    │ member
    ▼
group:editorial-team-A
    │ granted editor relation
    ▼
course:course-42
    │ belongs to
    ▼
tenant:tenant-A
```

This path does not automatically create permissions unless the policy states that **members of the editor group are allowed to update content on the course**. Edges must have explicit semantics; not every path in a graph means `Permit`.

### Distinguishing three questions

| Question | Relationship or attribute | Meaning |
| --- | --- | --- |
| Does the user belong to tenant A? | `tenant:A#member@user:an` | Organizational membership condition |
| Does the user belong to the editorial group? | `group:edit-A#member@user:an` | Group membership |
| What permissions does the group have on the course? | `course:42#editor@group:edit-A#member` | Group members can derive the `editor` relation on the course |

All three may be needed to decide `course:update_content`. Having only the first edge **does not** prove the user can edit every course in the tenant.

## 2. A member relationship is an edge with semantics

A relationship can be written as:

```text
subject --relation--> object

user:an       --member--> tenant:A
user:an       --member--> group:edit-A
group:edit-A  --editor--> course:42  (interprets userset-based grant)
user:binh     --owner-->  course:42
```

In many ReBAC systems, tuple representation typically follows:

```text
object#relation@subject
```

For example:

```text
tenant:tenant-A#member@user:an
group:editorial-team-A#member@user:an
course:course-42#editor@group:editorial-team-A#member
course:course-42#owner@user:binh
```

The meaning of the tuple `course:course-42#editor@group:editorial-team-A#member` is: **the userset consisting of members of the group is included in the course's `editor` relation**. This is a ReBAC/Zanzibar-like modeling syntax example and does not assert that all libraries use identical syntax.

### A relation does not automatically equal a permission

A `member` relation must be **defined** in policy:

```text
course.viewer =
  direct course.viewer
  OR course.editor
  OR course.owner

course.editor =
  direct course.editor
  OR member of a group assigned editor on course

course.update_content =
  course.editor
  AND course.status == draft
  AND actor has valid tenant membership
```

The `OR` and `AND` operators in the example are **explicitly defined policy rules**, not inherent properties of every graph.

## 3. Member relationships, RBAC, ABAC, ACL, and ownership

| Mechanism | Focus | Example |
| --- | --- | --- |
| **RBAC** | User is assigned a role; role has permissions | `teacher` has `course:grade` capability |
| **ABAC** | Conditions on subject/resource/context attributes | Grade only when the grading window is open |
| **ReBAC** | Relationship path connecting subject to resource | Teacher is assigned to a specific course |
| **ACL** | List of principals/groups granted permissions on a resource | Course 42 shared with user A and group B |
| **Ownership** | Specific owner relation, often a relation within ReBAC | Bình is owner of course 42 |

These mechanisms are often **combined**:

```text
Permit course:update_content if:
  user has active membership in the course's tenant
  AND user has effective editor/owner relation on course
  AND user has appropriate action permission per policy
  AND course.status == draft
  AND input modifies only content fields
Otherwise: Deny
```

A tenant-wide `editor` role may be used as an RBAC condition, yet it **does not prove** a relationship to a specific course. Conversely, having a `course#editor@user` edge must not bypass tenant, state, and approval conditions.

### "Member" differs from "Owner"

- **Member:** subject belongs to a set/organization/group, typically a many-to-many relationship.
- **Owner:** subject has a specific ownership/stewardship relationship to a resource per business rules.
- **Viewer/editor:** access-capability relationships on a resource, received directly or through a userset.
- **Manager/admin:** should not be inferred from "member" unless policy explicitly grants management permissions.

An ordinary member should not inherently have `membership:invite`, `membership:assign_role`, or `group:manage_members`.

## 4. Direct relationships, indirect relationships, and usersets

### 4.1. Direct membership

A user has a direct edge:

```text
group:edit-A#member@user:an
```

This is evidence the user is in the group (provided the relationship is active and the data source is trusted).

### 4.2. Indirect membership

A course grants editor permission to **members of a group**:

```text
course:42#editor@group:edit-A#member
```

User An has an effective `editor` relation on course 42 **through** the group member relationship, even without a direct edge `course:42#editor@user:an`.

### 4.3. Multiple paths

A user can receive the `viewer` relation from:

- Being shared directly on the course.
- Being a member of a group with the `viewer` relation.
- Having the `editor` relation where policy states editors include viewers.
- Being the owner where policy states owners have view rights.

**Do not double-count permissions**: effective relations can be represented as a set.

### ReBAC diagram

```mermaid
flowchart LR
    A[User An] -->|member| G[Group Editorial A]
    G -->|members granted editor| C[Course 42]
    B[User Bình] -->|owner| C
    H[User Hòa] -->|direct viewer| C
    C -->|belongs to| T[Tenant A]
    A -->|active member| T
    B -->|active member| T
    H -->|active member| T
```

The diagram shows that one group relationship can grant permissions across many courses, yet **without a group–course edge, group membership does not automatically grant course permissions**.

## 5. Do not automatically infer permissions from every graph path

ReBAC does not mean "if connected, then allowed". You must explicitly declare **which paths are accepted**.

For example:

```text
user:an --member--> tenant:A
course:42 --belongs_to--> tenant:A
```

Two paths meeting at tenant A are **not** enough to conclude An can edit course 42. If a policy allows tenant members to read public courses, that is a separate rule with a visibility condition. You cannot infer that every tenant member is an editor.

A similar error occurs when a graph contains:

```text
user:an member group:edit-A
group:edit-A member parent-group:staff-A
parent-group:staff-A editor course:42
```

If the policy supports **transitive** membership safely, An can receive the editor relation through the two groups. If the policy does not support nested groups, this path is **not effective**. The engine must never arbitrarily join every kind of edge or interpret `member` inconsistently.

### Define semantics before implementing

Questions to answer:

1. Which relations are declared on which object types?
2. Which relations are allowed to **rewrite** to other relations?
3. Are **group usersets** allowed as subjects of a grant?
4. Are nested groups allowed, and what is the maximum depth?
5. Is separate tenant membership required for everyone shared with?
6. What expirations or ABAC conditions can a relation carry?
7. When a data source is missing or the graph fails, how must Deny/fail closed work?

## 6. Multi-tenant: membership does not cross organizational boundaries

A user can belong to multiple tenants:

```text
user:an:
  tenant-A -> active member
  tenant-B -> invited, not accepted
  tenant-C -> no membership
```

When the user accesses `course-42` in tenant A, the PEP/PDP must check **tenant A membership** and relations relevant to course 42. Do not use roles or groups from tenant A to open tenant B courses.

### Consistency constraints

| Data | Condition |
| --- | --- |
| `course.tenantId` | Loaded from resource repository, do not trust body |
| `group.tenantId` | Loaded from group service/store |
| `group_membership.tenantId` | Must match the group's tenant |
| `course_grant.tenantId` | Must match the course's tenant |
| User membership | Must be currently valid in the tenant under policy evaluation |
| Delegated relationship | Must be explicitly defined when cross-tenant links are allowed |

**Never use a client-sent tenant ID as proof that the user has permissions in that tenant.** A path or header may only indicate where the user requests access; the authoritative source for a resource's tenant is the backend.

### Cross-tenant sharing cases

Some real products offer inter-organizational collaboration features. They may have `external_collaborator`, invitations, or guest capabilities. Do not resort to tricks that skip tenant checks; declare an **explicit exception model** with appropriate actions, relations, scopes, expirations, and audits.

In this lesson, examples **do not support cross-tenant sharing** by default, so learners can recognize fundamental security boundaries.

## 7. Membership lifecycle: invited, active, suspended, revoked

Membership relationships have **states** and validity windows, not just a row existing in the database.

```mermaid
flowchart TD
    A[Invited] -->|Accept + verify| B[Active]
    A -->|Expire / reject| E[Expired or rejected]
    B -->|Suspend| C[Suspended]
    C -->|Reactivate after review| B
    B -->|Revoke/leave| D[Revoked]
    C -->|Revoke| D
    D -->|New invitation with authorization| A
```

A policy reading membership may require:

```text
membership.status == active
AND now >= membership.validFrom
AND (membership.expiresAt is null OR now < membership.expiresAt)
AND membership.tenantId == resource.tenantId
```

The `invited` status must not be treated as an active member. An invitation sent to an email address does not prove the person holding the link is actually the intended account owner.

### Invitations must be protected

When a user is invited to a group/tenant:

- The inviter must have the `membership:invite` or `group:manage_members` action in the exact scope.
- Invitations bind to the tenant/group, identity or recipient-verification mechanism, proposed role/relation, TTL, and usage status.
- Invitation acceptance tokens must be protected for confidentiality/integrity; never use them as unlimited admin passes.
- Upon acceptance, the backend verifies the recipient, status, tenant, and inviter's permission limits per policy.
- Prevent revoked/expired or already-used invitations from being replayed to create new memberships.
- Audit who invited, who accepted, which relation was created, and when.

**Do not grant permissions immediately upon a pending invitation** if the product requires acceptance. If invitees are allowed a preview permission, that must be an explicit low-privilege policy.

## 8. Member relationships and role assignments are two distinct layers

A user can be a member of tenant A while holding multiple roles/relationships:

```text
User An:
  tenant A member=active
  group edit-A member=active
  course 42 editor via group
  course 43 viewer direct
  course 44 no relation
```

| Operation | Illustrative outcome |
| --- | --- |
| Read course 42 | Can Permit because editor is granted read by policy |
| Edit content of course 42 | Can Permit if draft and tenant matches |
| Edit content of course 43 | Deny because only viewer |
| Read/edit course 44 | Deny unless another policy applies, such as public content |
| Assign roles of other users in tenant A | Deny without a separate admin action |

**Tenant membership** is a scope condition; **editor relation on course** is a resource-level candidate permission. A **publisher role** can be an additional condition for `course:publish`. Layers can combine via ABAC rather than collapsing everything into a single `isMember` boolean.

### Group membership also differs from role hierarchy

Role hierarchy indicates that a senior role inherits permissions of a junior role. Group hierarchy indicates that members of a child group can be derived as members of a parent group **if defined by policy**. The two types of inheritance are not identical.

For example, group `curriculum-team` has editor permission on course 42. That does not mean the `tenant_admin` role automatically inherits editor permission without a separate policy.

## 9. Designing relationship tuples and sources of truth

A conceptual model can be used:

```text
RelationshipTuple:
  tenantId
  objectType, objectId
  relation
  subjectType, subjectId, subjectRelation?
  status, validFrom, expiresAt
  version, createdBy, policyVersion
```

For a direct grant:

```json
{
  "tenantId": "tenant-A",
  "objectType": "course",
  "objectId": "course-42",
  "relation": "viewer",
  "subjectType": "user",
  "subjectId": "user-17",
  "status": "active",
  "version": 3
}
```

For a group userset grant:

```json
{
  "tenantId": "tenant-A",
  "objectType": "course",
  "objectId": "course-42",
  "relation": "editor",
  "subjectType": "group",
  "subjectId": "editorial-team-A",
  "subjectRelation": "member",
  "status": "active",
  "version": 7
}
```

The JSON structure only illustrates a storage format; it is not a ReBAC API standard. Some engines use tuples without status/TTL, modeling these conditions as caveats or checking them in the PDP/PEP.

### Relationship data must be authoritative

- Users must not send `isMember=true` or new tuples in the body to prove permissions.
- Group membership must be read from a trusted group/membership store.
- Resource ownership and tenant must come from the resource repository.
- Permission to create/modify/delete edges must be controlled via administrative actions.
- When policies change, determine which policy version's relation semantics take effect.

**The database can contain bad data** if a mass-assignment endpoint allows editing `tenantId`/`role`. Therefore, protect **the relationship write path** rather than blindly trusting everything already stored.

## 10. Illustrative SQL schema for memberships and course grants

A relatively simple relational design:

```sql
CREATE TABLE tenant_memberships (
    tenant_id       TEXT NOT NULL,
    user_id         TEXT NOT NULL,
    status          TEXT NOT NULL,
    version         BIGINT NOT NULL,
    expires_at      TIMESTAMP NULL,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE group_memberships (
    tenant_id       TEXT NOT NULL,
    group_id        TEXT NOT NULL,
    user_id         TEXT NOT NULL,
    status          TEXT NOT NULL,
    version         BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, group_id, user_id)
);

CREATE TABLE course_relations (
    tenant_id       TEXT NOT NULL,
    course_id       TEXT NOT NULL,
    relation        TEXT NOT NULL,
    subject_kind    TEXT NOT NULL, -- user or group
    subject_id      TEXT NOT NULL,
    status          TEXT NOT NULL,
    version         BIGINT NOT NULL,
    PRIMARY KEY (
      tenant_id, course_id, relation, subject_kind, subject_id
    )
);
```

This is an **illustrative diagram**, not a production migration. You must add foreign keys/composite FKs protecting course/group tenant consistency, check constraints for status/relation/kind, query indexes, lifecycle metadata, and system consistency mechanisms. Do not let identical user/group names across tenants cause mistaken links.

### Querying effective relations through groups — single level

```sql
SELECT DISTINCT cr.relation
FROM course_relations AS cr
WHERE cr.tenant_id = :trusted_tenant_id
  AND cr.course_id = :course_id
  AND cr.status = 'active'
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS tm
      WHERE tm.tenant_id = cr.tenant_id
        AND tm.user_id = :authenticated_user_id
        AND tm.status = 'active'
        AND (
          tm.expires_at IS NULL
          OR tm.expires_at > :trusted_now
        )
  )
  AND (
      (
          cr.subject_kind = 'user'
          AND cr.subject_id = :authenticated_user_id
      )
      OR
      (
          cr.subject_kind = 'group'
          AND EXISTS (
              SELECT 1
              FROM group_memberships AS gm
              WHERE gm.tenant_id = cr.tenant_id
                AND gm.group_id = cr.subject_id
                AND gm.user_id = :authenticated_user_id
                AND gm.status = 'active'
          )
      )
  );
```

The query **does not yet** verify the course truly belongs to that tenant if `course_relations` lacks strong composite FKs; check the course source-of-truth. The query also does not support nested groups, group/course relation TTLs, course status, or separate roles for editing/publishing. Those conditions must be added at the data source/policy before using the result as a basis for Permit.

### Do not infer roles from COUNT

A query showing only `COUNT(group_memberships)>0` proves the user has some group membership, **not that that group was granted a specific relation on the requested course**. Bind group, grant, course, and tenant within the same check.

## 11. Usersets, nested groups, and depth control

Many systems allow groups to contain groups:

```text
user:an member group:team-1
group:team-1 member group:department-A
group:department-A userset granted viewer on course:42
```

Whether a member of a child group is considered a member of a parent group is a **declared rule**, not a natural property of the name `member`.

### Three risks

1. **Cycles:** group A contains group B and B contains A, causing infinite traversal or incorrect permission expansion.
2. **Depth/volume:** deeply nested groups make queries expensive; timeouts must never turn into Allow.
3. **Cross-tenant leakage:** group A of tenant A is embedded into group B of tenant B contrary to policy.

### Safe illustrative algorithm

```text
resolveGroupMembership(user, tenant, targetGroup):
  visited = set()
  queue = verified direct group memberships of user in tenant

  while queue not empty:
    g = dequeue()
    if g in visited: continue
    visited.add(g)

    if g == targetGroup: return true

    // Only if policy permits nested groups:
    for parent in verifiedActiveParentGroups(g, tenant):
        enqueue(parent)

    if traversal exceeds configured safety bound:
        return Indeterminate (do not Permit)

  return false
```

The visited set prevents repeated traversal. Graph configuration should also forbid cycles when adding edges and monitor overly deep queries. Maximum depth is a **safety/performance bound**, not an excuse to silently ignore unverified relations.

When the graph lacks data or the PIP times out, **never treat the unchecked portion of the graph as valid membership**. If the outcome could be affected, the PEP must fail closed.

## 12. Determining permissions from member relationships: sample policy

Suppose the product policy is:

- `course:read`: user has `viewer`, `editor`, or `owner` relation on the course, and is a current tenant member.
- `course:update_content`: `editor` or `owner` relation, course in `draft` state, matching tenant.
- `course:manage_shares`: direct `owner` relation only, not granted by default to every editor or admin.
- `course:publish`: requires publisher role in tenant **and** `publisher` relation/assignment on the course, plus valid approval. Not inferred from editor.
- `course:read_public`: separate policy if the course is genuinely public, including anonymous access; do not infer membership.

| Subject/relation | Action | Course/context | Expected |
| --- | --- | --- | --- |
| User with direct viewer | `course:read` | Same tenant | Can Permit |
| User via group member with editor grant | `course:update_content` | Draft, same tenant | Can Permit |
| User via editor group | `course:update_content` | Published | Deny per sample |
| Tenant member with no grant | `course:update_content` | Any course | Deny |
| Group member whose group has no course link | `course:read` | Course 42 | Deny unless another policy applies |
| User with direct owner | `course:manage_shares` | Course in same tenant | Can Permit |
| Tenant A user with viewer relation on tenant B course | `course:read` | No valid membership in B | Deny |
| User with pending invite to editor group | `course:update_content` | Draft | Deny |

This is an **illustrative policy**. Rules for owner/editor/publisher may vary across products; document them before implementing and testing.

## 13. TypeScript: computing effective relations from trusted data

### 13.1. Types and data source contracts

```ts
type Relation = "viewer" | "editor" | "owner";
type Action =
  | "course:read"
  | "course:update_content"
  | "course:manage_shares";

type VerifiedUser = {
  userId: string;   // Obtained from authenticated session.
};

type TenantMember = {
  tenantId: string;
  userId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  expiresAtMs: number | null;
  revision: number;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

type CourseGrant = {
  tenantId: string;
  courseId: string;
  relation: Relation;
  subjectKind: "user" | "group";
  subjectId: string;
  status: "active" | "revoked";
  expiresAtMs: number | null;
};

type RelationshipSnapshot = {
  tenantMember: TenantMember | null;
  groupIds: ReadonlySet<string>;  // Active groups in same tenant.
  grants: readonly CourseGrant[];
  graphRevision: number;
};

type RelationshipContext = {
  userId: string;
  tenantId: string;
  course: Course;
  effectiveRelations: ReadonlySet<Relation>;
  graphRevision: number;
};
```

`RelationshipSnapshot` is data **loaded by a trusted backend PIP/repository**, not supplied by the client. For systems with nested groups, `groupIds` must be the membership set resolved per graph semantics, bounds, and exact tenant; the current example assumes direct group membership only.

### 13.2. Resolving memberships and grants

```ts
async function loadCourseRelationshipContext(
  user: VerifiedUser,
  requestedTenantId: string,
  courseId: string,
): Promise<RelationshipContext | null> {
  const course = await courseRepo.findById(courseId);
  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  // API must return a consistent snapshot or provide a version
  // that can be re-checked at the enforcement point.
  const snapshot: RelationshipSnapshot =
    await relationshipRepo.loadForUserAndCourse({
      userId: user.userId,
      tenantId: course.tenantId,
      courseId: course.id,
    });

  const member = snapshot.tenantMember;
  const evaluatedAtMs = Date.now();
  if (
    !member ||
    member.status !== "active" ||
    member.userId !== user.userId ||
    member.tenantId !== course.tenantId ||
    (member.expiresAtMs !== null &&
      member.expiresAtMs <= evaluatedAtMs)
  ) {
    return null;
  }

  const effective = new Set<Relation>();
  for (const grant of snapshot.grants) {
    if (
      grant.status !== "active" ||
      grant.tenantId !== course.tenantId ||
      grant.courseId !== course.id ||
      (grant.expiresAtMs !== null &&
        grant.expiresAtMs <= evaluatedAtMs)
    ) {
      continue;
    }

    if (grant.subjectKind === "user" &&
        grant.subjectId === user.userId) {
      effective.add(grant.relation);
    }

    if (grant.subjectKind === "group" &&
        snapshot.groupIds.has(grant.subjectId)) {
      // In the example policy, owner must be attached directly to a user.
      if (grant.relation !== "owner") {
        effective.add(grant.relation);
      }
    }
  }

  return {
    userId: user.userId,
    tenantId: member.tenantId,
    course,
    effectiveRelations: effective,
    graphRevision: snapshot.graphRevision,
  };
}
```

The resolver anchors the tenant to the **authoritative resource**, verifies user/tenant in the membership, and uses only grants matching the course/tenant. An `owner` relation via a group is **excluded from the example policy**, because managing sharing permissions is sensitive and permitted only for direct user owners.

**Important:** skipping wrong-tenant grants inside the loop must not replace data validation and error alerting at the source. The repository must protect integrity when creating relationships; if the graph/PIP returns unverifiable data, the system must return an error or Deny rather than treating contradictory data as valid permissions.

### 13.3. PDP: from relations to actions

```ts
type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };

function decideCourseAction(
  ctx: RelationshipContext,
  action: Action,
): Decision {
  // Context is used only for backend-verified resources.
  if (ctx.tenantId !== ctx.course.tenantId) {
    return { effect: "Deny", reason: "WRONG_TENANT" };
  }

  const relations = ctx.effectiveRelations;
  const isOwner = relations.has("owner");
  const isEditor = relations.has("editor");
  const isViewer = relations.has("viewer");

  switch (action) {
    case "course:read":
      return (isOwner || isEditor || isViewer)
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_RELATED" };

    case "course:update_content":
      return (ctx.course.status === "draft" &&
          (isOwner || isEditor))
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_EDITOR_OR_DRAFT" };

    case "course:manage_shares":
      return isOwner
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_OWNER" };

    default:
      return { effect: "Deny", reason: "UNKNOWN_ACTION" };
  }
}
```

A pure function cannot verify whether membership is real on its own: it relies on the **contract** that `RelationshipContext` was built by a trusted resolver. If a controller lets a client construct `ctx.effectiveRelations`, the PDP is spoofed. Protecting the context-building path is just as critical as the policy logic.

### 13.4. PEP at the endpoint

```ts
async function updateCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const user = await authn.requireVerifiedUser(req);
  if (!user) return res.sendStatus(401);

  const patch = parseContentOnlyPatch(req.body);
  // Title/description only; forbid ownerId, status, tenantId.
  if (!patch.ok) return res.sendStatus(400);

  let ctx: RelationshipContext | null;
  try {
    ctx = await loadCourseRelationshipContext(
      user,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    await auditAuthzUnavailable(req, "RELATION_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseAction(ctx, "course:update_content");
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:update_content");
    return res.sendStatus(403);
  }

  // Repository MUST enforce membership, group relation,
  // course tenant, status, version, and graph revision at write time.
  const result = await courseRepo.updateContentWithRelationGuards({
    actorId: ctx.userId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    requiredAction: "course:update_content",
    expectedCourseVersion: ctx.course.version,
    expectedGraphRevision: ctx.graphRevision,
    patch: patch.value,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditApplied(req, "course:update_content", ctx.course.id);
  return res.sendStatus(204);
}
```

The repository functions, parser, authn, audit, and HTTP types in the example are **illustrative interfaces**. Naming `updateContentWithRelationGuards` or passing `expectedGraphRevision` **does not guarantee permissions were checked**: the real implementation must re-verify the necessary attributes inside a transaction or appropriate consistency model.

## 14. Reading relations at PIP, deciding at PDP, blocking at PEP

A ReBAC architecture may use a dedicated graph service or relational database queries. The core logic remains the same:

```mermaid
sequenceDiagram
    participant U as User
    participant P as API / PEP
    participant R as PIP / Relationship store
    participant D as PDP / ReBAC check
    participant S as Course service
    U->>P: PATCH course content
    P->>P: Authn + action + validation
    P->>R: Load course, tenant membership, relations
    R-->>P: Trusted snapshot + revision
    P->>D: subject/action/resource/context
    alt Valid Permit
        D-->>P: Permit
        P->>S: Guarded update
        S-->>P: Updated or Conflict/Denied
    else Deny or unable to evaluate
        D-->>P: Deny / Indeterminate
        P-->>U: Reject or appropriate error
    end
```

**PIP** returns attributes/relations from trusted sources. **PDP** computes permission validity. **PEP** must inspect the decision and enforce exact boundaries. **PAP** manages relation definitions, rewrite rules, edge grant/delete permissions, and policy versions.

Do not run ReBAC only in the UI to hide buttons: REST, GraphQL, RPC, workers, and download gateways must all enforce appropriate function- and object-level permissions.

## 15. Protecting the relationship write path: who may add or remove members?

A dangerous vulnerability is when a user lacking `course:update_content` can **add themselves to an editor group** or create a `course#editor@user` grant through an unprotected API.

Relationship administration actions should be distinct:

```text
tenant:invite_member
tenant:activate_member
tenant:revoke_member

group:add_member
group:remove_member
group:manage_nested_groups

course:share_viewer
course:grant_editor
course:revoke_access
course:transfer_owner
```

For `group:add_member`, the server must verify:

1. Does the actor have permission to manage **this exact group in this tenant**?
2. Do the group and target user belong to the appropriate tenant/namespace?
3. Does the target `member` relation unlock access to many courses currently shared with the group?
4. Are approval, MFA, invitation acceptance, or duration limits required?
5. Is self-adding, adding service principals, or nested grouping allowed?
6. When adding/removing edges, how are caches and graph revisions updated?

### Relationship grants are propagatable privileges

For example, group `edit-A` holds editor grants on 20 courses. Adding a user to the group can grant editing rights on **all 20 courses**, not just "joining a group chat". Analyze **before/after effective permissions** during member management operations.

Similarly, adding a `course#editor@group#member` edge can grant permissions to all group members, including those who join later. This is a **permission-granting policy change** requiring review and auditing.

### Preventing self-escalation

A user with `group:read` must not use the same endpoint with payload `{"membershipRole":"admin"}` to gain `group:manage_members`. Use an input allowlist, explicit actions, target-grant authorization, and transaction guards.

## 16. Consistency, caching, and membership revocation timing

Relationships change very frequently:

```text
t0: An is a member of group edit-A.
t1: PDP sees editor relation, returns Permit.
t2: Admin removes An from edit-A.
t3: Stale request still writes content to course-42.
```

If the system requires revocation to take effect before `t3`, this operation must be blocked. This is **TOCTOU — time-of-check/time-of-use** between evaluation and execution.

### Graph revisions and consistency policies

One approach uses revisions/versions:

```text
relationship graph revision = 314
course version             = 18
authorization decision      = Permit @ graph 314, course 18

commit check:
  membership/relations still valid per consistency rule
  graph revision has not changed out of validity
  course version/status has not changed outside allowed scope
```

If a role/relation has been revoked yet an instance uses a stale cache, the system must have a clear commitment for **maximum revocation lag** or strong consistency mechanisms for sensitive actions. Never claim immediate revocation if read replicas/caches do not guarantee it.

### Cache keys require sufficient binding

A permission cache should never use only:

```text
key = userId + action
```

because the same user may be allowed `course:update_content` on course 42 yet denied on course 99. Cache keys/contexts must include **subject, action, resource, tenant, graph version, role/membership, resource state, and any conditions affecting the decision**.

For group-dependent ReBAC results, removing one group membership can affect permissions across **multiple courses**. Invalidation must rely on dependency tracking or sufficiently broad versions.

### Do not use stale cache indefinitely

If the relationship service/PIP is unavailable, the system must not fall back to an expired cached `Permit` as a default open-access workaround. For sensitive actions, without a trusted Permit, **fail closed** and return an appropriate error.

## 17. Recursive graphs, wildcards, and public permissions

A complex permission graph may contain:

- Role inheritance via RBAC.
- Group nesting via ReBAC.
- Derived owner/editor/viewer relationships.
- Parented resources: workspace → folder → document.
- Sharing by group, guest, link, or public visibility.

Never collapse all of these into **"if any path exists, Permit"**.

### Parent relationships and inherited permissions

For example, folder A is granted viewer to group G. Do documents inside folder A **inherit** viewer? Only if the policy defines:

```text
document.viewer =
  direct document.viewer
  OR document.parent.viewer
```

If a document is marked restricted and must block inheritance, the policy must have matching semantics. **Do not automatically apply parent permissions to every action type** such as delete, transfer owner, or publish.

### Public access is not "member of every group"

Public content can allow anonymous reads under action `course:read_public` and `visibility=public`. Do not create a fake `member` relationship for all anonymous users that might accidentally inherit editor/admin permissions from the graph.

### Wildcards require review

A wildcard tuple or "all members" policy can be very convenient, yet easily over-exposes permissions as new objects/groups are added. Review **scope, actions, validity, and sensitivity** before using them.

## 18. Bypass paths in REST, GraphQL, workers, and batch

ReBAC must be correct not only in the primary resolver.

| Entry point | Potential vulnerability | Required test |
| --- | --- | --- |
| REST course update | Checks only tenant-wide editor role | Unrelated user must be rejected |
| REST share member | Fails to check owner/group manager | Ordinary user cannot self-grant editor |
| GraphQL resolver | Nested field queries directly without checking relations | Viewer cannot see private data of another course |
| Batch update | Checks only the first course | Every course is checked for relation/tenant |
| Queue worker | Trusts `isAuthorized=true` from message | Worker verifies delegation and current graph |
| WebSocket message | Authenticates only at handshake | Sensitive messages check relations when processed |
| Internal RPC | Service account has overly broad rights | Does not act on behalf of an unauthorized user |
| File download | Guessable URL/file ID | Checks owner/group/tenant or scoped capability |

### Worker after membership revocation

A user may request an export while still a member of the analyst group, then leave the group before the worker runs. The system must choose a rule: **re-evaluate at execution**, or **time-bounded revocable capabilities**, or cancel the job. Never treat status at enqueue time as permanent evidence.

### Atomic or per-item batch?

If a request modifies 10 courses and 1 belongs to another tenant, define an **all-or-nothing** or **per-item outcomes** contract. Either way, no unauthorized course may be modified and out-of-scope objects must not be disclosed in error details.

## 19. Failing closed when membership cannot be determined

Depending on the engine, the PDP may return:

| Result | Meaning | What must the PEP do? |
| --- | --- | --- |
| `Permit` | Allowing rule matched with trusted data | Execute with obligations and guards |
| `Deny` | Lacks required relationship/permission | Do not execute |
| `NotApplicable` | No applicable policy | Do not default to Allow |
| `Indeterminate` | Unable to decide due to error/missing data | Do not execute |
| PIP timeout/error | No trusted membership/graph | Do not execute, return appropriate error |

Wrong examples:

```ts
// Wrong: when membership service fails, treat everyone as a member.
const isMember = await relationships.check(userId, groupId)
  .catch(() => true);

// Wrong: only blocks Deny; Indeterminate turns into Allow.
if (decision?.effect !== "Deny") {
  await updateCourse();
}
```

Without a valid `Permit`, no side effects may occur. Status codes `401`, `403`, `404`, `503` depend on the cause (unauthenticated, unauthorized, resource hiding, infrastructure failure); **fail closed does not require returning 403 for everything**.

## 20. Auditing member relationships and final decisions

An audit record should help explain **through which relationship permission was derived** and **whether it executed or was denied**.

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "course:update_content",
  "resourceType": "course",
  "resourceId": "course-42",
  "directMembership": "group:editorial-team-A#member",
  "matchedRelation": "course:course-42#editor",
  "relationshipPath": [
    "group:editorial-team-A#member@user:user-17",
    "course:course-42#editor@group:editorial-team-A#member"
  ],
  "graphRevision": 314,
  "policyVersion": "rebac-v5",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "MEMBERSHIP_REVOKED_BEFORE_WRITE",
  "traceId": "req-abc123"
}
```

This is illustrative data. In multi-tenant applications, relationship path logs may contain information about organizations and members; restrict viewers, enforce retention, and avoid logging tokens/secrets or excessive personal data.

**Decision ≠ outcome**: the PDP may return Permit and then the transaction discovers the permission was revoked and aborts the commit. Audits must distinguish those cases; never record Applied when the DB did not update.

### Auditing graph changes

When adding or removing membership, record:

- Acting actor and action (e.g., `group:add_member`).
- Tenant, group/course, target subject, and relation.
- Before/after state, expiration, revision, and policy version.
- Authorization decision, approval, and execution result.
- Number of affected principals/resources if impact analysis was performed.

## 21. Membership-based authorization test matrix

Fixture setup:

```text
Tenant A:
  user An: active tenant member, active group edit-A member
  user Bình: active tenant member, direct owner course-42
  user Hòa: active tenant member, direct viewer course-42
  user Dũng: active tenant member, no relation course-42
  user Lan: invited to group edit-A, not accepted

  group edit-A: editor grant on course-42
  course-42: draft, tenant A
  course-43: published, tenant A, no editor grant for edit-A

Tenant B:
  course-99: draft, tenant B
  user An: no active membership in tenant B
```

### 21.1. Decision table

| Subject | Relation and context | Action | Expected |
| --- | --- | --- | --- |
| An | Active group edit-A, draft course 42 | `course:read` | Permit |
| An | Active group edit-A, draft course 42 | `course:update_content` | Permit |
| An | Active group edit-A, draft course 42 | `course:manage_shares` | Deny |
| Bình | Direct owner course 42 | `course:manage_shares` | Can Permit |
| Hòa | Direct viewer course 42 | `course:update_content` | Deny |
| Dũng | Tenant member but no relation | `course:update_content` | Deny |
| Lan | Invited to group, not accepted | `course:update_content` | Deny |
| An | Course 43 without group grant | `course:update_content` | Deny |
| An | Course 42 moved to published | `course:update_content` | Deny per sample policy |
| An | Course 99 belongs to tenant B | `course:update_content` | Deny |
| An | Group edit-A membership revoked | `course:update_content` | Deny per revocation SLA |
| Viewer A | Calls `group:add_member` without permission | Group edit-A | Deny, graph unchanged |
| Viewer A | Sends `ownerId=me` while editing content | Course 42 | Reject, does not become owner |
| An | Relationship PIP timeout | Course 42 | Do not execute, return appropriate error |

### 21.2. Unit tests on relationship results

```ts
const viewerRelations = new Set<Relation>(["viewer"]);
const editorRelations = new Set<Relation>(["editor"]);
const ownerRelations = new Set<Relation>(["owner"]);

function fixture(relations: ReadonlySet<Relation>): RelationshipContext {
  return {
    userId: "user-17",
    tenantId: "tenant-A",
    course: {
      id: "course-42",
      tenantId: "tenant-A",
      status: "draft",
      version: 18,
    },
    effectiveRelations: relations,
    graphRevision: 314,
  };
}

expect(
  decideCourseAction(fixture(editorRelations), "course:update_content")
    .effect,
).toBe("Permit");

expect(
  decideCourseAction(fixture(viewerRelations), "course:update_content")
    .effect,
).toBe("Deny");

expect(
  decideCourseAction(fixture(ownerRelations), "course:manage_shares")
    .effect,
).toBe("Permit");
```

PDP unit tests **do not prove** that the repository resolves group relations accurately. You must test `loadCourseRelationshipContext` against real data or trusted fixtures, covering both tenant and membership states.

### 21.3. PEP integration tests — no unauthorized side effects

```text
Given: An is active member of group edit-A; group has editor grant on course-42
When:  An PATCHes content of draft course-42
Then:  PEP verifies relations and policy
And:   only content fields are updated

Given: Lan is newly invited, not active in group
When:  Lan PATCHes content of course-42
Then:  API rejects
And:   course unchanged, no CourseUpdated event

Given: Dũng is tenant member without course grant
When:  Dũng sends PATCH course-42
Then:  API rejects, no DB write

Given: An is group member in tenant A
When:  An tries changing courseId to course-99 in tenant B
Then:  API rejects/hides resource, course-99 unchanged

Given: Graph PIP returned Permit at revision 314
When:  admin removes An from group before write transaction
Then:  guard rejects or returns conflict per consistency commitment
And:   no CourseUpdated event emitted
```

### 21.4. Additional graph cases to test

1. Groups A and B both grant viewer: merging permissions does not duplicate side effects.
2. Nested groups with a cycle: PAP rejects or evaluator stops safely.
3. Graph traversal exceeds bound: does not automatically Permit.
4. Grant is revoked while cache still holds old relation: no access beyond revocation commitment.
5. A group in another tenant has a similar ID: cannot link mistakenly.
6. Tenant membership deleted while group membership remains: no access remaining per example policy.
7. Adding a member to a group holding many grants: impact analysis across affected courses.
8. Ownership transferred to another user: former owner no longer holds `manage_shares` per policy.
9. Worker accesses on behalf of a user via service account: does not bypass user relations.
10. GraphQL nested fields or report export: only rows/columns and courses matching relations are returned.
11. Member-assignment API attempts to pass privileged role/target: blocked before saving relation.
12. PIP/PDP error or `NotApplicable`: fail closed.

## 22. Practical exercise

An enterprise deploys a multi-tenant training platform:

- Tenant A has two groups `edit-A` and `review-A`.
- Course 42 is a draft; group `edit-A` holds the editor relation.
- Course 43 is published; group `review-A` holds the viewer relation.
- User An is a member of `edit-A`; user Bình is a member of `review-A`.
- User Lan is invited to `edit-A` but the invitation is not yet accepted.
- Tenant admin has permission to manage invitations, yet **does not automatically** have permission to edit every course.

Tasks:

1. **Draw the graph** containing users, tenant, groups, and courses. Use `object#relation@subject` notation for direct grants and group usersets.
2. **Write a ReBAC policy** for `course:read`, `course:update_content`, and `course:manage_shares`, stating clearly which group membership derives which relation.
3. **Compare RBAC/ABAC/ReBAC:** which tenant roles need additional checks; how does `draft/published` state enter the decision?
4. **Describe membership states:** invited/active/suspended/revoked; when does user Lan gain editor permission?
5. **Design the group management API:** who may invite/add/remove users, tenant and target-role conditions, how to prevent self-escalation.
6. **Write SQL or TypeScript** resolving direct membership and group grants within the same tenant; verify the course from the source-of-truth.
7. **Design caching:** keys containing subject/action/resource/tenant/revision; how to avoid using a stale Permit when An leaves the group?
8. **Write at least eight test cases:** direct permission, via group, pending invite, revoked, wrong tenant, published course, group cycle, PIP timeout.
9. **Design auditing:** actor, relationship path, resource, tenant, policy/graph revision, decision, and outcome.

### Self-check question

**Scenario:** An belongs to tenant A and group `edit-A`. This group has an editor grant on course 42. An attempts to edit course 43 in the same tenant A, yet group `edit-A` **has no grant** on course 43. The API only checks whether An is "a member of a group in tenant A" and allows editing course 43.

**Answer:** This is an **object-level relationship** authorization bug. Tenant/group membership does not automatically unlock every course. The PEP/PDP must verify **the specific relationship path from An through a group granted the editor relation on course 43**, along with tenant and state. Because that path does not exist under the illustrative policy, it must `Deny`.

## Key takeaways

**Member relationship** describes that a user/workload belongs to a tenant, group, or collection of objects and can be used to derive permissions along **relationship paths defined by policy**. It is the foundation of **ReBAC**, yet a `member` relation **does not automatically imply owner, editor, admin, or Permit**.

Systems must control **trusted sources, tenant scope, active status, group usersets, direct/indirect relations, edge grant/delete permissions, graph versions, and revocations**. RBAC and ABAC continue to supply roles, actions, states, and context; **the PIP provides relationships, the PDP decides, and the PEP protects read/write paths**, with transaction guards against TOCTOU, fail-closed handling, auditing, and object/tenant testing. Only when the exact **subject–action–resource–context and active membership path** are proven is a relationship-based permission worthy of execution.
