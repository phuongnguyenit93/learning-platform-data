# Relationship-based access: relationship-based access control (ReBAC)

In a document management system, Lan is the owner of document `doc-42`, Minh is a member of the `reviewers` group that has been shared the document, and Hoa is permitted to view the document because she belongs to the project containing its parent folder. All three have read access, yet **the source of their permission is not the same**. Using only a tenant-level `viewer` role makes it very difficult to express the difference between "was shared this exact document", "is a member of a granted group", and "inherits permission through a folder".

**Relationship-Based Access Control (ReBAC)** evaluates permissions based on **relationships between a subject and a resource**, or through intermediate entities such as groups, projects, folders, and organizations. Instead of asking only "Does Lan have the `editor` role?", the system also asks "Is Lan the `owner` of this document?", "Does Minh belong to a group with a `viewer` relationship to the document?", or "Does Hoa have `view` permission on the document's parent folder?".

This lesson belongs to the **Relationship-based** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners will combine ReBAC with the **subject – action – resource – context** model, RBAC, ABAC, object-level permissions, tenant boundaries, server-side enforcement, policy management, auditing, and testing access control vulnerabilities.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish ReBAC, RBAC, ABAC, and ACL; identify when the subject–object relationship is the central component of an authorization decision.
- Represent relationships as a **graph** or **`object#relation@subject` tuples**, including group membership and parent–child relationships.
- Distinguish **direct relationships**, **derived/inherited relationships**, **subject sets (usersets)**, and **permissions derived from relationships**.
- Design relationship union, intersection, and exclusion rules without inadvertently opening cross-tenant access or bypassing ABAC conditions.
- Authorize actions such as `document:read`, `document:update`, `document:share`, and `role:assign` by combining graph relations with business policies.
- Model relationship storage and queries in SQL; understand how to use an authorization service/graph engine and the limits of each approach.
- Handle grants/revokes, group sharing, inheritance, result consistency, caching, graph cycles, and collection queries.
- Build a server-side PEP to prevent BOLA/IDOR, confused deputy, TOCTOU, cross-tenant access, and unauthorized privilege grants.
- Design auditing, regression testing, and an operational checklist for ReBAC.

## 2. What question does ReBAC answer?

RBAC typically asks: **"Which roles are assigned to this principal?"** ABAC asks: **"Do the subject, resource, action, and context attributes satisfy the policy?"** ReBAC focuses on: **"What relationship exists between the principal and the resource, either directly or derived through other relationships?"**

For example:

| Subject | Resource | Actual relationship | Outcome under an illustrative policy |
| --- | --- | --- | --- |
| Lan | `doc-42` | `owner` | Can read and edit if state/tenant are appropriate |
| Minh | `doc-42` | Member of `team-reviewers`; team is granted `viewer` | Permitted to read via the group |
| Hoa | `folder-F7` | Has `viewer` relationship to parent folder | Can read child documents if the policy allows inheritance |
| An | `tenant-A` | `tenant_admin` | Can administer membership, **does not read every private document by default** |
| Bình | `doc-42` | No qualifying relationship | No basis to Permit |

**A relationship does not automatically generate a permission.** The existence of `document:D42#parent@folder:F7` only states that D42 belongs to folder F7. It **does not prove** that a folder viewer automatically sees every document inside, unless **the policy defines how permissions are derived across the parent edge**.

### ReBAC does not replace authentication

Authentication verifies the actor's identity, such as a session/token corresponding to `account-17`. The server then resolves the tenant principal `tp-A-17`. ReBAC uses the **established trusted principal** to query relationships in the graph. Never accept `principalId` from a request body and trust that it represents the logged-in actor.

### ReBAC does not replace action authorization

A principal with a `viewer` relationship to an object may be allowed `document:read` but not `document:share` or `document:delete`. The system still needs an explicit mapping of **action → permission/relation rule**.

## 3. Core components of the relationship model

| Concept | Meaning | Example |
| --- | --- | --- |
| **Subject/principal** | Identity making the request | `principal:tp-A-17` |
| **Object/resource** | Protected resource | `document:doc-A-42` |
| **Relation** | Named type of relationship | `owner`, `viewer`, `member`, `parent` |
| **Relationship tuple** | A fact about a direct relationship | `document:doc-A-42#owner@principal:tp-A-17` |
| **Userset / subject set** | Set of principals determined through a relation | Every `member` of `team:reviewers-A` |
| **Derived permission** | Set of subjects derived through relationships | `can_view = owner ∪ viewer` |
| **Relation rewrite** | Rule for combining/traversing relationships | Direct viewer or viewer of the parent folder |
| **Caveat/condition** | Additional condition evaluated against context if supported by the system | Grant valid only until timestamp X |
| **Authorization decision** | Result of applying policy to subject/action/object/context | Permit or Deny per contract |

In this lesson, the `object#relation@subject` syntax is a **Zanzibar-like descriptive notation**. It helps illustrate concepts, which does not mean every system or library uses the exact same format, object types, or interpretation.

### Direct tuple examples

```text
document:doc-A-42#owner@principal:tp-A-17
document:doc-A-42#viewer@principal:tp-A-24
team:reviewers-A#member@principal:tp-A-31
```

Interpretation:

- Principal `tp-A-17` is the owner of `doc-A-42`.
- Principal `tp-A-24` is granted a direct viewer relationship.
- Principal `tp-A-31` is a member of the `reviewers-A` team.

If we also add:

```text
document:doc-A-42#viewer@team:reviewers-A#member
```

then anyone who has `team:reviewers-A#member` can become a viewer of `doc-A-42` **according to the schema/policy that allows subject sets**. This is not assigning a new user directly to the doc; it is **referencing a group's member set**, so changing group membership can change permissions across many documents at once.

## 4. Visualizing the relationship graph

```mermaid
flowchart LR
    LAN["Principal Lan"] -->|"owner"| DOC["Document D42"]
    MINH["Principal Minh"] -->|"member"| TEAM["Team reviewers-A"]
    TEAM -->|"viewer userset"| DOC
    HOA["Principal Hoa"] -->|"viewer"| FOLDER["Folder F7"]
    DOC -->|"parent"| FOLDER
    FOLDER -->|"parent"| PROJECT["Project A1"]
    PROJECT -->|"belongs to"| TENANT["Tenant A"]
```

Different permission derivation paths:

1. Lan → `owner` → Document: direct relationship.
2. Minh → `member` → Team → `viewer` → Document: relationship through a group.
3. Hoa → `viewer` → Folder ← `parent` ← Document: **derives view permission on the Document only if the policy allows inheritance through `parent`**.

These edges are **directed and named**. Never treat every edge as "close social proximity" and Permit arbitrarily. For example, "Lan is the creator" does not automatically mean "Lan is the current owner", nor does "An is a member of the tenant" automatically mean "An can view all confidential data".

### Relationships can involve resources other than principals

An object can be related to:

- A **principal** directly.
- A **team/group** and its set of members.
- A **project** assigned to a folder.
- A **parent folder** serving as an inheritance source.
- A **tenant** defining the organizational boundary.
- A **resource owner** or **reviewer**.

This is why ReBAC is often implemented using a graph or relationship tuples rather than storing only a string list of roles in a JWT.

## 5. Deriving permissions from relationships

A minimal policy for a document:

```text
document.can_view =
    document.owner
    UNION document.viewer

document.can_edit =
    document.owner
    UNION document.editor

document.can_share =
    document.owner
    (only if the policy allows the owner to share)
```

The **UNION** operation returns the set of principals belonging to at least one relationship. Inheritance can be added:

```text
document.can_view =
    document.owner
    UNION document.viewer
    UNION document.parent_folder.can_view
```

This is an **illustrative policy**, not suitable by default for `RESTRICTED` documents or private folders that disallow inheritance. During implementation, it must be explicitly specified whether a parent's viewer can actually view children.

### Intersection

A user can view a document when they **hold a viewer relationship** and **are an active member of the tenant**:

```text
document.can_view =
    (document.owner UNION document.viewer UNION inherited_viewers)
    INTERSECT active_members_of_document_tenant
```

This is critical for multi-tenant SaaS: a misconfigured viewer tuple must not make tenant membership optional. If the product permits external/cross-tenant sharing, it requires **separate explicit relationships, scopes, and policies** instead of dropping the tenant condition altogether.

### Exclusion

For example, `can_view` excludes principals whose access is temporarily blocked:

```text
document.can_view =
    allowed_readers
    EXCEPT blocked_readers
```

Not every ReBAC engine supports **negative relations/deny** in the same way. Deny rules, combining rules, and precedence must be defined in the schema/authorization service. Do not simply insert a `#blocked` tuple into the graph and assume the engine will automatically subtract it from `viewer`.

### Action permissions do not necessarily map one-to-one to relations

```text
document:read       -> check document.can_view
document:update     -> check document.can_edit
document:share      -> check document.can_share
document:approve    -> check document.can_approve
document:export     -> check document.can_export
```

Names like `can_view`, `can_edit`, etc. are **logical permissions** computed from relations. An action is the business operation that the PEP requests to evaluate. A user with `can_view` does not automatically have `can_export`, because exporting can affect multiple objects and sensitive data.

## 6. Comparing ReBAC with RBAC, ABAC, and ACL

| Model | Primary focus | Example | What needs supplementation |
| --- | --- | --- | --- |
| **RBAC** | Principal is assigned a role containing permissions | Lan is `editor` | A role alone does not identify which objects Lan can edit |
| **ABAC** | Conditions on subject/action/resource/context attributes | `state=DRAFT` and `clearance>=classification` | Group/parent–child relationships may require complex queries |
| **ACL** | List of grants attached to an object | D42 has viewer Minh | Direct ACLs struggle to represent groups/nesting without extensions |
| **ReBAC** | Direct and derived relationships between entities | Minh is a member of a team shared on D42 | Requires relationship schema, graph evaluation, consistency, and tenant boundary |

These four models are not mutually exclusive. Many real-world systems:

```text
RBAC: does the actor have the document:read permission?
ReBAC: does the actor have an owner/viewer/member relation to the doc?
ABAC: which tenant does the doc belong to, and what is its classification/state?
Context: is the session valid, is MFA or a risk policy required?

Final Permit = all mandatory conditions satisfied.
```

### How are ACL and ReBAC related?

An object ACL is a **near-ReBAC case** if an ACL entry is viewed as a relationship between a principal and an object. ReBAC becomes distinct when permissions can be **derived across multiple relationships**: group membership, folder parent, organization membership, or project hierarchy. There is no mandatory reason to migrate a simple ACL application to a graph engine if there is no need for inheritance or complex dynamic relationships.

### When should ReBAC be used?

It is suitable when a system has:

- Document sharing to **users/teams** and revocation based on membership.
- Organization/project/folder hierarchies with inherited permissions.
- Collaboration models with **owner, editor, viewer, commenter, reviewer** per object.
- Multiple relationship paths leading to permissions on the same resource.
- A need to answer "**why does this user have access?**" or "**which objects can this user view?**".
- Permissions that change frequently by group, project, and relationships.

If the policy is simply "every viewer in a tenant reads every public post", RBAC + ABAC can be simpler. Choose the model based on business complexity, not technology novelty.

## 7. Designing relation and permission names with stable semantics

In a graph, overly generic relations like `related` or `member` without scope easily cause confusion:

| Object type | Direct relation | Meaning |
| --- | --- | --- |
| `tenant` | `member` | Principal is a member of this tenant |
| `team` | `member` | Principal participates in this team |
| `project` | `viewer`, `editor` | Can view/edit the project per policy |
| `folder` | `parent`, `viewer` | Folder has a parent and direct viewers |
| `document` | `parent`, `owner`, `viewer`, `editor` | Ownership/shared/editing relationships |
| `invoice` | `creator`, `approver` | Roles for a specific transaction |

**Relations and permissions should be separated semantically:** `owner` is a fact about a resource; `can_delete` is a decision that may require owner, retention, state, and tenant. Not every owner is allowed to delete a document under legal hold.

### Distinguishing `creator` and `owner`

`created_by` is usually the origin of the record; `owner` is the currently responsible party. Ownership transfer can change `owner` but must not rewrite `created_by`. If the policy derives `can_edit` from `creator`, the former user could continue editing after ownership transfer unintentionally.

### Clearly scoped relation names

A tuple `team:T9#member@principal:tp-A-17` must ensure T9 belongs to A and `tp-A-17` is a principal in A. **Identical object names across tenants** must not collide in namespace; global IDs or canonical tenant-qualified identifiers can be used. The system cannot simply trust a client-sent string prefixed with `tenant-A` and skip verifying the DB source.

## 8. Tenant authorization as a boundary before traversing the graph

A user can be a document owner in tenant A and a member of a group in tenant B. These relationships cannot be used to combine permissions across tenants unless there is an explicit external-sharing policy.

```text
Request:
  actor = account-17
  tenant = tenant-B
  action = document:read
  resource = doc-B-9

Server resolve:
  tenantPrincipal = tp-B-17 (viewer at B)

Do not replace tp-B-17 with tp-A-17
just because account-17 is an owner in tenant A.
```

### Three critical boundaries

1. **Identity:** authenticate the actor from token/session/mTLS; map issuer–subject to a trusted principal.
2. **Tenant membership:** use only valid principals and group memberships within the target tenant, except for separately approved external-sharing models.
3. **Object graph:** every traversed edge must fall within the allowed scope, never jumping to another tenant's graph via a client-controlled ID.

### Is cross-tenant sharing possible?

Yes, but it must be **designed as an explicit feature**. For example, an external guest invite creates a guest principal/relationship with a specific document scope, expiry, approval, and audit. Do not assume that having a `viewer` relation pointing to a tenant B principal should drop all tenant barriers by default. The policy must distinguish a **same-tenant member** from an **external guest with dedicated permissions** and restrict allowed actions.

## 9. Group sharing: one grant, many principals

Suppose `team:reviewers-A` has 10 members and is shared 100 documents. Granting viewer directly per user–document could require 1,000 tuples. Using a userset:

```text
team:reviewers-A#member@principal:tp-A-24
team:reviewers-A#member@principal:tp-A-31
...

document:D1#viewer@team:reviewers-A#member
document:D2#viewer@team:reviewers-A#member
...
```

When adding a member to the team, that person can gain permission to view many documents **across all currently valid userset relationships**. When membership is revoked, permissions through the team must disappear according to the authorization service's **consistency and revocation commitments**.

### The grantor must have sharing permission

An attacker must not be able to add themselves:

```text
document:secret#viewer@team:my-team#member
```

Before writing a tuple, the server must authenticate the actor, check `document:share` or `permission:grant` on **that exact document**, and verify the target team, tenant, grantable relation, and policy. **The graph writer is a high-privilege attack surface.** If anyone can write tuples, even a correct policy can be bypassed.

### Group membership is also a privileged action

If a group's permissions propagate to thousands of documents, `team:add_member` can be equivalent to granting a large set of permissions. Team administration authorization, SoD, auditing, and impact assessment are required before adding/modifying high-privilege groups.

## 10. Parent–child relationships and permission inheritance

A model:

```text
tenant:A
  project:P1
    folder:F7
      document:D42
```

Tuples describing the hierarchy:

```text
project:P1#tenant@tenant:A
folder:F7#parent@project:P1
document:D42#parent@folder:F7
```

**Having only a parent relationship is not yet a permission.** It must be decided which relations propagate downward:

| Permission at parent | Inherited to child? | Business question |
| --- | --- | --- |
| `can_view` | Possibly yes | Can a folder viewer view all child documents? |
| `can_edit` | Possibly restricted | Can a project editor edit another user's private document? |
| `can_share` | Usually should be separated | Can a folder viewer grant permissions to others? |
| `can_delete` | Usually needs state/retention checks | Can a folder owner delete a document under legal hold? |
| `can_manage_acl` | Separate sensitive permission | Does a project admin have permission to change sharing on each child? |

### Illustrative derivation rules

```text
document.can_view =
    document.owner
    UNION document.direct_viewer
    UNION parent_folder.can_view

document.can_edit =
    document.owner
    UNION document.direct_editor

document.can_share =
    document.owner
    INTERSECT principals_with_share_permission
```

This design allows inheriting **view** without automatically inheriting **edit/share**. If a document has `confidential=true`, ABAC can also enforce classification and clearance before issuing Permit.

### Moving a parent and changing effective permissions

Moving D42 from F7 (project P1) to F9 (project P2) can **immediately change the viewer set**. Therefore, `document:move` or `folder:reparent` is a security action that requires checking:

1. Who has permission to move the object?
2. Do the new and old parents belong to valid tenants?
3. Does the move expose data to viewers of the new parent?
4. Is approval, classification labeling, or changing inherited ACLs required?
5. How must caches be invalidated and impacts audited?

Do not allow clients to modify `parent_id` in a regular `document:update_content` call and unintentionally alter permissions.

## 11. Relation rewrites: union, intersection, exclusion, and edge traversal

A relationship schema can express:

```text
owner        = direct owner of document
viewer       = direct viewer of document
team_viewer  = member of a team explicitly granted document viewer
inherited    = can_view of parent folder

candidate_viewers =
    owner UNION viewer UNION team_viewer UNION inherited

can_view =
    candidate_viewers
    INTERSECT allowed_tenant_members
    EXCEPT explicitly_blocked_principals
```

This is a **conceptual explanatory DSL, not the syntax of a specific engine**.

### Tuple-to-userset traversal

If D42 has parent F7, the policy can "follow" the `parent` relation to F7 and retrieve F7's `can_view` userset. In Zanzibar-style systems, deriving across relationships is sometimes called **tuple-to-userset** or a rewrite from relation to permission; exact syntax and support depend on the engine.

### Preventing unintended permission derivation

A project's `viewer` relation should not automatically become a document's `can_share`. If a policy defines:

```text
can_share = parent->can_view
```

then every project viewer can share every child document. That is a privilege-escalating change requiring security review. **Every logical permission must be reviewed for the impact of each relation rewrite.**

### Condition/caveat cases

A grant can carry a condition:

```text
document:D42#viewer@principal:tp-A-24
  expires_at = 2026-12-31T00:00:00Z
```

If the engine supports time-based caveats, the timestamp must come from a trusted source and be re-evaluated when the grant expires. Otherwise, the server/tuple store must manage validity itself. Do not assume a graph system automatically understands an `expires_at` column if the schema/engine does not declare it.

## 12. SQL data model for relationships

A small system can store relationships in PostgreSQL instead of using a dedicated graph authorization engine. Illustrative design:

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK
      (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
    PRIMARY KEY (tenant_id, principal_id)
);

CREATE TABLE resources (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('PROJECT', 'FOLDER', 'DOCUMENT')),
    parent_id UUID,
    owner_principal_id UUID,
    state TEXT NOT NULL,
    classification_rank SMALLINT NOT NULL CHECK
      (classification_rank BETWEEN 0 AND 3),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, parent_id)
      REFERENCES resources (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id)
);

CREATE TABLE teams (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE team_memberships (
    tenant_id UUID NOT NULL,
    team_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    PRIMARY KEY (tenant_id, team_id, principal_id),
    FOREIGN KEY (tenant_id, team_id)
      REFERENCES teams (tenant_id, id),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id)
);

CREATE TABLE relationship_grants (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    resource_id UUID NOT NULL,
    relation TEXT NOT NULL CHECK
      (relation IN ('viewer', 'editor', 'reviewer')),
    subject_kind TEXT NOT NULL CHECK
      (subject_kind IN ('PRINCIPAL', 'TEAM_MEMBERS')),
    subject_id UUID NOT NULL,
    status TEXT NOT NULL CHECK
      (status IN ('ACTIVE', 'REVOKED')),
    valid_until TIMESTAMPTZ,
    granted_by_principal_id UUID NOT NULL,
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES resources (tenant_id, id),
    FOREIGN KEY (tenant_id, granted_by_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    UNIQUE (tenant_id, resource_id, relation, subject_kind, subject_id)
);
```

**Educational schema warnings:**

- `relationship_grants.subject_id` is polymorphic: when `subject_kind='PRINCIPAL'` it references a principal; when `TEAM_MEMBERS` it references a team. The current SQL **lacks a typed foreign key for `subject_id`**, requiring service validation, triggers, or separate grant tables to ensure it cannot point to a forged/cross-tenant subject.
- Tenant table, role assignments, ownership history, grant approvals, indexes, soft deletes, source-of-truth, and full audit/outbox are not modeled yet.
- The `parent_id` composite foreign key prevents cross-tenant references, but **does not automatically prevent parent cycles**, wrong parent types, or unauthorized moves.
- The `owner` relation is stored here in `resources.owner_principal_id`; it can be moved to a unified tuple store if appropriate semantics and transactions exist.
- `UNIQUE` enforces one current record per relationship, while grant/revoke history requires an immutable event table.

The goal is to clarify how to normalize relationships and tenant binding, **not to recommend copying this schema verbatim into production**.

## 13. Querying direct grants and team grants

Inputs `:tenant_id`, `:principal_id`, and `:resource_id` must be obtained after authentication/tenant-principal resolution. A query checking a `viewer` or `editor` grant directly or via a team:

```sql
SELECT EXISTS (
  SELECT 1
  FROM relationship_grants AS g
  JOIN resources AS r
    ON r.tenant_id = g.tenant_id
   AND r.id = g.resource_id
  JOIN tenant_principals AS tp
    ON tp.tenant_id = g.tenant_id
   AND tp.principal_id = :principal_id
   AND tp.status = 'ACTIVE'
  WHERE g.tenant_id = :tenant_id
    AND g.resource_id = :resource_id
    AND g.status = 'ACTIVE'
    AND g.relation IN ('viewer', 'editor')
    AND (g.valid_until IS NULL OR g.valid_until > CURRENT_TIMESTAMP)
    AND (
      (g.subject_kind = 'PRINCIPAL' AND g.subject_id = tp.principal_id)
      OR (
        g.subject_kind = 'TEAM_MEMBERS'
        AND EXISTS (
          SELECT 1
          FROM team_memberships AS tm
          WHERE tm.tenant_id = g.tenant_id
            AND tm.team_id = g.subject_id
            AND tm.principal_id = tp.principal_id
            AND tm.status = 'ACTIVE'
        )
      )
    )
) AS has_direct_or_team_read_grant;
```

This query **checks only one component** of the decision. It does not consider owner, inheritance, RBAC `document:read` permission, classification, project scope, legal hold, or deny rules. Do not use this Boolean result as the final Permit when the policy requires other conditions.

### When are indexes needed?

Relationships are commonly looked up by:

- `(tenant_id, resource_id, relation, status)` to find grants on an object.
- `(tenant_id, subject_kind, subject_id)` to find objects shared with a principal/team.
- `(tenant_id, team_id, principal_id, status)` to check membership.
- `(tenant_id, parent_id)` to traverse child folders/projects.

Indexes must match data distribution and actual query plans, avoiding too many indexes that increase grant and revoke write costs.

## 14. Traversing inherited relationships with a recursive CTE

If folder/viewer is inherited down to documents, the system must walk from the document to valid parents **within the exact tenant**. PostgreSQL supports recursive CTEs:

```sql
WITH RECURSIVE ancestors AS (
  SELECT
      r.tenant_id, r.id, r.parent_id,
      0 AS depth,
      ARRAY[r.id] AS path
  FROM resources AS r
  WHERE r.tenant_id = :tenant_id
    AND r.id = :document_id

  UNION ALL

  SELECT
      p.tenant_id, p.id, p.parent_id,
      a.depth + 1,
      a.path || p.id
  FROM ancestors AS a
  JOIN resources AS p
    ON p.tenant_id = a.tenant_id
   AND p.id = a.parent_id
  WHERE a.depth < :max_depth
    AND NOT (p.id = ANY(a.path))
)
SELECT tenant_id, id, depth
FROM ancestors
ORDER BY depth;
```

**The example query only lists ancestors**; it does not decide permissions. To let folder viewers inherit down to documents, the policy must be applied across **the ancestors allowed for inheritance**, then intersected with membership/clearance/deny and action permissions. Not every `parent` allows inheritance, and not every ancestor can serve as "permission proof" when the policy permits only certain relationship types.

### Step limits and cycles

`path` and `NOT (p.id = ANY(a.path))` prevent traversing a repeated ID in the current path; `:max_depth` bounds resources. However, **query-level cycle blocking must not be treated as having prevented a corrupted graph**. Cycles and parent types should be checked at write/reparent time; if a graph exceeds the depth budget such that permissions cannot be determined reliably, return an indeterminate/fail-closed state rather than assuming Permit.

A general relationship graph system may have multiple edges, not just a single `parent_id`. When using a dedicated graph engine, depth/complexity limits, cycle detection, query budgets, and relation rewrites must all be managed.

## 15. Zanzibar-like ReBAC schema

To see how permissions are defined, we can use a **pseudo schema** (not real syntax of a specific product):

```text
type tenant
  relation active_member: principal

type team
  relation tenant: tenant
  relation member: principal

type project
  relation tenant: tenant
  relation viewer: principal | team#member
  permission eligible_view = viewer

type folder
  relation parent: project | folder
  relation viewer: principal | team#member
  permission eligible_view = viewer OR parent.eligible_view

type document
  relation parent: folder
  relation owner: principal
  relation viewer: principal | team#member
  relation editor: principal | team#member
  permission eligible_view = owner OR viewer OR editor OR parent.eligible_view
  permission eligible_edit = owner OR editor
```

**Limitation:** this is a way of writing to understand userset thinking and traversal, not valid OpenFGA DSL, SpiceDB schema, or Google Zanzibar config. Production must declare type restrictions, permission operators, parent typing, membership semantics, tenant composition, conditional relationships, and API characteristics accurately for the chosen engine.

**Never use `eligible_view` alone as the final Permit**: it must be intersected with active tenant membership and additional ABAC/ACL conditions. In particular, `parent.eligible_view` might not yet check the child document's scope and classification.

### Mapping to actions at the PEP

```text
document:read   -> check document.eligible_view + tenant/ABAC
document:update -> check document.eligible_edit + state/tenant/ABAC
document:share  -> check document.can_share + grantable relation
document:export -> check document.can_export + object collection/field policy
```

Having a graph permission named `can_view` does not necessarily mean every kind of data returned by `document:read` is allowed. Field-level policies and redaction obligations still need to be enforced.

## 16. Using a relationship authorization service

When a graph has many object types, complex relations, and a large number of tuples, an application can use a dedicated relationship authorization service, such as a Zanzibar-modeled system. This separation centralizes relation rewrite logic and provides APIs like **Check**, **Expand**, and **LookupResources/LookupSubjects** depending on product and version.

| Capability | Question the application needs answered | Notes |
| --- | --- | --- |
| **Check** | Does `tp-A-17` have `can_view` on `D42`? | Does not automatically replace state/classification checks if policy lives elsewhere |
| **Expand / explain** | Which relations/principal sets lead to permission? | Do not return sensitive graph data to callers lacking permission |
| **Lookup resources** | Which documents does a principal have `can_view` on? | Needs tenant filter, business filter, pagination/consistency |
| **Lookup subjects** | Who has `can_view` on a document? | Sensitive administrative operation; requires separate authorization |
| **Write/delete relationships** | Create or revoke a viewer/team member grant | Must verify the caller is authorized to change the relationship |
| **Consistency token / revision** | Which graph version is the check based on? | Contract and naming vary by engine; do not assume strong consistency always |

**Not every API or engine provides all of the above features.** When selecting a solution, verify limits on depth, caveats, usersets, lookup pagination, consistency, capacity, tenant isolation, data residency, and auditing.

### Checking relations alone is insufficient for business data

A graph service might return:

```json
{
  "resource": "document:doc-A-42",
  "permission": "can_view",
  "subject": "principal:tp-A-17",
  "allowed": true
}
```

This is an **illustrative response**, not a standard schema. If the object has `legal_hold`, `classification=RESTRICTED`, or the tenant membership is suspended, the PEP/PDP must check additional conditions not covered by the graph. One model might put tenant membership into the graph; another checks it at the PIP. The key is **a clear and consistent final rule**.

### Graph revision is not permanent authorization

If an API returns a consistency token to read a graph snapshot, that token controls freshness/causality per contract. It does not prove the object has not moved tenants, the user is still logged in, ABAC remains valid, or permissions have not been restricted by a new policy. Do not pass that token to the client as an authorization-bypass ticket.

## 17. Granting a relationship is a privileged action

The `document:share` operation is not just inserting a row into a grants table. It creates **a new path in the graph**, potentially granting many people access to the resource.

Example request:

```http
POST /api/tenants/tenant-A/documents/doc-A-42/shares
Authorization: Bearer <access-token-of-actor>
Content-Type: application/json

{
  "subjectType": "team",
  "subjectId": "reviewers-A",
  "relation": "viewer",
  "expiresAt": "2026-12-31T00:00:00Z"
}
```

To execute it, the server must:

1. Authenticate the actor, resolve the tenant principal, and verify active account/membership.
2. Load document `doc-A-42` from a trusted **tenant-scoped** source, along with state/classification/owner/version.
3. Verify the actor has **`document:share` or `permission:grant` on that exact document**.
4. Verify the actor is permitted to grant the `viewer` relation to subject type `team`, within the requested scope and duration.
5. Verify the team actually exists in tenant A and is not disabled.
6. Apply sensitive data constraints, external sharing rules, deny policies, and separation of duties if required.
7. Write the relationship change conditionally, audit, and update version/invalidation; ensure no privilege-bypass race.
8. Report the result according to the actual commit state; never return `success` if the graph write did not succeed.

### The "viewer makes self admin" vulnerability

Unsafe:

```ts
// WRONG: client requests any relation and the server writes it directly.
await graph.writeTuple({
  object: req.params.documentId,
  relation: req.body.relation,
  subject: req.body.subjectId
});
```

A caller can send `relation="owner"` or `relation="can_manage_acl"` to escalate themselves, or add a group they control to every document. **Grantable relations and subject types are part of the policy, not trusted-by-default input.**

### Team membership changes also require impact assessment

A team manager can add a member to `team:reviewers-A`, indirectly opening access to hundreds of documents shared with the team. Therefore, `team:add_member` needs scope-based policy, SoD, approval, and proper auditing; **group management cannot be treated as a security-unrelated profile operation**.

## 18. TypeScript: checking relationships and ABAC at the PEP

An example API to read a document:

```ts
type RelationDecision =
  | { kind: "ALLOWED"; revision?: string }
  | { kind: "DENIED" }
  | { kind: "INDETERMINATE"; reason: string };

async function readDocument(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  const principal = await principals.findActiveTenantPrincipal({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Load the real object; do not trust owner/state/tenant sent in body.
  const resource = await documents.findOne({
    tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  // Check function-level action before querying object relationships.
  const hasAction = await permissions.hasCurrentAction({
    tenantId,
    principalId: principal.id,
    action: "document:read"
  });
  if (!hasAction) throw new ForbiddenError();

  let relationDecision: RelationDecision;
  try {
    const raw: unknown = await relationshipAuthz.check({
      subject: {
        type: "principal",
        id: principal.id,
        tenantId
      },
      resource: {
        type: "document",
        id: resource.id,
        tenantId: resource.tenantId
      },
      permission: "can_view"
    });
    relationDecision = parseVerifiedRelationDecision(raw);
  } catch (error) {
    await audit.recordDependencyError({
      actorId: actor.id,
      tenantId,
      action: "document:read",
      resourceId: documentId
    });
    throw new ServiceUnavailableError();
  }
  if (relationDecision.kind === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (relationDecision.kind !== "ALLOWED") {
    throw new ForbiddenError();
  }

  // ABAC/resource restrictions must not be bypassed even if graph returns Allow.
  const abacDecision = await policy.evaluate({
    subject: {
      principalId: principal.id,
      tenantId,
      clearance: principal.clearance
    },
    action: "document:read",
    resource: {
      id: resource.id,
      tenantId: resource.tenantId,
      classification: resource.classification,
      state: resource.state,
      version: resource.version
    },
    context: { requestId: req.id }
  });
  if (!isVerifiedPermit(abacDecision)) throw new ForbiddenError();

  const result = await documents.readAuthorizedProjection({
    tenantId,
    documentId,
    principalId: principal.id,
    expectedVersion: resource.version,
    // Repository must protect freshness/scope per contract.
  });
  if (!result) throw new ConflictError();
  return res.status(200).json(result);
}
```

**This is typed TypeScript pseudocode to illustrate trust boundaries**, not a ready-made library. `parseVerifiedRelationDecision` must validate the runtime response from the trusted service; a client-supplied Boolean or spoofed JSON is not a decision. `readAuthorizedProjection` must enforce field-level policy and the system's promised consistency, not just check `version` on the object.

### Limitations to keep in mind

- Two separate checks `hasCurrentAction` and `relationshipAuthz.check` do not guarantee they observe the exact same permission snapshot; consistency/revocation must be handled per SLA.
- Graph authorization and ABAC can be unified in a single PDP if the engine supports it; calling two separate services is not mandatory.
- If owner/ACL, tenant membership, or state changes between evaluation and returning data, the application needs a read snapshot/version fencing or re-evaluation mechanism depending on sensitivity.
- If `readAuthorizedProjection` returns an object with unauthorized secret fields, a correct graph check will not prevent **field-level leakage**.
- Tokens/sessions must still be authenticated; **ALLOWED** from the graph does not prove the current actor is the principal in the query.

## 19. TypeScript: safe grant writes and concurrency control

For systems where **relationships and resources live in the same database transaction**, a workflow can be:

```ts
type ShareInput = {
  subjectKind: "PRINCIPAL" | "TEAM_MEMBERS";
  subjectId: string;
  relation: "viewer" | "editor";
  expiresAt: Date | null;
};

async function shareDocument(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input: ShareInput = validateShareInput(req.body);

  const granted = await db.transaction(async tx => {
    const actorPrincipal = await tx.principals.findActiveForUpdate({
      tenantId, actorId: actor.id
    });
    if (!actorPrincipal) throw new ForbiddenError();

    const document = await tx.documents.findForUpdate({
      tenantId, documentId
    });
    if (!document) throw new NotFoundError();

    // Verify real target and correct tenant; do not trust subjectKind alone.
    const recipient = await tx.subjects.resolveValid({
      tenantId,
      kind: input.subjectKind,
      id: input.subjectId
    });
    if (!recipient) throw new NotFoundError();

    const allowed = await tx.authorization.canGrantRelation({
      actorPrincipal,
      resource: document,
      relation: input.relation,
      recipient,
      expiresAt: input.expiresAt,
      action: "document:share"
    });
    if (!allowed) throw new ForbiddenError();

    // Check version/entitlement and SoD in the same consistency domain.
    await tx.authorization.assertGrantConstraints({
      actorPrincipal, document, recipient, input
    });

    const result = await tx.relationshipGrants.upsertActive({
      tenantId,
      resourceId: document.id,
      subjectKind: input.subjectKind,
      subjectId: recipient.id,
      relation: input.relation,
      validUntil: input.expiresAt,
      grantedByPrincipalId: actorPrincipal.id
    });

    await tx.entitlements.bumpVersion({
      tenantId, resourceId: document.id
    });
    await tx.audit.insert({
      type: "relationship_granted",
      tenantId, actorPrincipalId: actorPrincipal.id,
      resourceId: document.id,
      targetSubjectId: recipient.id,
      relation: input.relation
    });
    await tx.outbox.insert({
      type: "relationship_changed",
      tenantId, resourceId: document.id
    });
    return result;
  });

  return res.status(200).json({
    relation: granted.relation,
    state: granted.status
  });
}
```

Condition of the example: **`tx.authorization.canGrantRelation` must use appropriate transactional data and protect concurrent invariants**, not just call an authorization service on a stale snapshot and write after the grant permission was revoked. If using an **out-of-database** ReBAC service, a DB transaction does not cover the graph write: a protocol with consistency tokens, events/outbox, pending/active states, retries, and reconciliation is needed to ensure "granted" is not reported before the graph is actually synchronized.

### Do not abuse idempotency

If the relation already exists, calling grant again may be a no-op. However:

- Do not extend `valid_until` beyond what the actor is permitted to grant.
- Do not upgrade `viewer` to `editor` merely because a `viewer` tuple already exists.
- Every change in scope, expiry, or relation requires checking current permissions.
- Race conditions between grant and revoke require version ordering or transactional protection.

**Idempotent writes do not mean authorization can be bypassed.**

## 20. Revoking relationships and effective permissions

A `document:unshare` operation can delete/revoke a viewer tuple. Yet a user's access may come from **multiple paths in the graph**:

```text
Minh:
  document:D42#viewer@principal:Minh
  team:reviewers#member@principal:Minh
  document:D42#viewer@team:reviewers#member
```

Revoking Minh's direct viewer still does not remove read access **through the team**. This is normal behavior of unioning relationships, not a calculation bug. If the business goal is "Minh must absolutely not view D42", it may require:

- Revoking the grants/paths leading to permission per policy.
- Changing membership or policy scope where appropriate.
- Applying an **explicit deny** rule with designed/tested precedence.
- Explaining changes beforehand using effective-access provenance.

Do not simply insert a deny tuple if the graph engine does not support it or if it alters semantics unpredictably.

### Revocation effectiveness

```text
t1: Minh has can_view on D42 via team.
t2: Admin revokes team membership.
t3: Authorization service replica still has an old snapshot.
t4: Minh calls GET /documents/D42.
```

If the SLA requires immediate revocation, **eventual consistency** must not be silently treated as sufficient. Use appropriate revision/consistency-mode reads, cache invalidation, or reject stale results; if only bounded time is committed, document and test it clearly. Still-valid tokens, open sessions, and background jobs can also retain old permissions if not re-evaluated.

### Do not delete relations in only one layer

If the application maintains both a graph store and a local ACL table, the source of truth must be defined. Revoking in one place while another service reads a stale copy leaks access. Events/outbox and reconcilers should monitor drift and not transition state to "fully revoked" before essential enforcement points meet the contract.

## 21. Collection filtering with ReBAC

Checking one document:

```text
Check(principal, "can_view", document:D42)
```

But a `GET /documents` endpoint wants to know **all documents permitted to appear**:

```text
LookupResources(principal, permission="can_view", type="document")
```

A graph engine may provide LookupResources or an equivalent API. To serve a collection in production:

1. Verify the principal is allowed to invoke `document:list` in the tenant/project.
2. Bound the lookup or filter results by **verified tenant and scope**.
3. Combine with business filters, resource classification/state, and field-level policy.
4. Apply pagination, counts, and search over the **authorized set**, not across the entire DB first and filtering via the graph afterward.
5. If graph lookup uses an older revision, handle revocation/consistency per SLA.
6. Do not return raw graph/owner/group membership metadata of unauthorized objects.

### The post-filter after LIMIT bug

```ts
// WRONG: paginate first, then check relationships per row.
const page = await documents.findMany({
  where: { tenantId },
  take: 20
});
const visible = [];
for (const doc of page) {
  if (await rebac.canView(principal.id, doc.id)) visible.push(doc);
}
return { items: visible, totalCount: await documents.count({ tenantId }) };
```

`totalCount` leaks the total document count across the tenant, and pages can appear spuriously empty. Instead, use a query predicate, an authorized-ID set, or a safe lookup/stream mechanism, applying sorting and limits on the **authorized set** whenever possible. If an accurate `totalCount` cannot be supported without leaking data, omit the count.

### Discover permission vs. read permission

In complex products, `can_discover` may reveal that a document exists without granting access to its contents; `can_view` permits reading specific fields; `can_export` requires a special scope. Mapping and responses must separate:

| Logical permission | Behavior |
| --- | --- |
| `can_discover` | Appears in lists under minimal field projection |
| `can_view` | View permitted content per classification/ACL |
| `can_download` | Download original/attached files if granted |
| `can_export` | Export dataset with row, column, and destination checks |

Having a `viewer` relationship **does not automatically grant** export permission. Export workers also need to authenticate the service principal, check the initiator, and apply scope when generating the artifact.

## 22. Preventing cycles, graph explosion, and query-cost attacks

A permission graph can contain many nested team edges:

```text
team:A#member@team:B#member
team:B#member@team:C#member
team:C#member@team:A#member
```

If the schema allows nested teams without cycle checks or traversal limits, the engine can run excessive steps. Even without cycles, a single group assigned to hundreds of thousands of documents can cause query explosion in LookupResources.

Countermeasures:

- **Write-time validation** of relationships against type restrictions, tenant, and acyclicity rules for hierarchies that must be acyclic.
- **Cycle detection/visited-set** at evaluation; recursion semantics must be clearly defined.
- **Depth/branch/fan-out limits** and monitored query budgets.
- **Deadlines** for Check/Lookup; exceeding budget must fail closed, never automatically Permit.
- **Appropriate indexes and batching**; avoid N+1 Check calls per item when a standard lookup/predicate exists.
- **Rate limits, quotas, and abuse detection** for grant/lookup APIs, especially for callers able to target large resource sets.
- **Clean up invalid tuples** and manage expiry so the graph does not grow unboundedly.

### Care when enforcing limits

If traversal stops at depth 10 without finding a permission path, the system may **falsely deny** a user granted via a valid longer path. That is an availability trade-off. Never turn "budget exhausted" into `PERMIT` or claim evaluation was complete. Return `INDETERMINATE`/contract error, emit metrics, and optimize the schema if needed.

## 23. Consistency, caching, and TOCTOU in ReBAC

Data sources often change independently:

```text
Role/membership: user is suspended or leaves the tenant.
Relationship graph: document is unshared or changes owner.
Resource DB: document is moved or changes classification/state.
Policy/PAP: inheritance or can_share rules change version.
Session: token/revocation and step-up state change.
```

A `PERMIT` that was once valid can become invalid before the server sends data or commits:

```text
t1: PEP checks D42 can_edit -> ALLOWED.
t2: Admin revokes Lan's editor relation.
t3: D42 transitions to state PUBLISHED.
t4: API runs UPDATE D42 by id alone -> write succeeds.
```

This is TOCTOU. Depending on requirements, mitigations include:

1. **Read an appropriate graph revision** per the consistency contract.
2. **Version fence/recheck** at the enforcement point for critical relationships and resource state.
3. **Conditional writes** bound to tenant, resource version, and state/owner conditions, along with ACL/membership checks at appropriate sources.
4. If the DB and external graph live in separate transactions, use workflows ensuring causal ordering or reconciliation with pending states.
5. For high-risk actions, **do not use a cached Permit** without verifying freshness per SLA.

### Properly scoped cache keys

Wrong:

```text
cache["user-17:can_view"] = true
```

The key may need:

```text
principal / tenant / resource-type / resource-id / permission
  / graphRevision / policyVersion / contextVersion
```

These are only the dimensions to consider. A permission cache may also depend on membership revision, resource classification, and session; the key or invalidation must reflect **every input that changes the decision**. Never reuse a Permit for D42 to authorize D43, or a role in A for tenant B.

### Do not misuse graph consistency tokens

Some systems provide a revision token so a client writing a relationship can read at a revision at least as new as the write, reducing "shared but cannot view yet" issues. However, **read-after-write consistency** for one operation does not automatically solve all races and does not replace protection on source data. Document the causal consistency needed between the graph and resource DB.

## 24. ReBAC across multiple services and background jobs

An API Gateway, Document Service, GraphQL Service, and Export Worker may all need permission checks.

```mermaid
flowchart TD
    C["Client / actor"] --> G["Gateway: authentication"]
    G --> API["Document API PEP"]
    API --> R["Resource DB / PIP"]
    API --> AUTH["ReBAC service / PDP"]
    API --> POLICY["ABAC / tenant policy"]
    API --> JOB["Authorized export request"]
    JOB --> W["Worker with service principal"]
    W --> AUTH
    W --> R
    W --> S["Private artifact storage"]
    S --> DL["Download PEP: re-check permissions"]
```

**Never trust an `X-User-Id` header set by an untrusted service.** The gateway must verify credentials and the backend must authenticate the proxy source or verify the token itself, then pass a trusted principal/delegation. Internal gRPC/queues also require service identity, audience, scope, and actor validation on messages.

### Confused deputy

An `export-service` worker may have broad database privileges to process jobs. If a viewer submits a message `export tenant B` and the worker uses its service privilege without checking the initiator, the sender has exploited the **worker's privilege** to access unauthorized data.

Proper design:

- The worker authenticates **itself** via workload identity.
- The job carries **initiator, tenant, action, resource scope** from a protected source.
- The worker verifies the initiator's permissions/delegation within the execution scope, without trusting unverified payloads.
- Export queries retrieve only **authorized objects/fields**.
- Artifact downloads also require valid policy, TTL, and authorized recipient checks.

### Impersonation is not an ordinary relationship

A support agent must not create an `owner` or `member` tuple to "act as a customer". If impersonation exists, it requires an `identity:impersonate` action, approval/SoD, time limits, justification, and auditing of both the real actor and the effective principal. Never turn a direct tuple written by support into proof of customer authorization.

## 25. Auditing, explaining permissions, and reviewing relationships

To answer "Why can Minh read D42?", the system can trace a **permission path**:

```text
principal:Minh
   -> team:reviewers-A#member
   -> document:D42#viewer@team:reviewers-A#member
   -> document:D42#can_view

Also:
   tenant membership active
   classification and field policy satisfied
```

This path is very helpful for reviews, yet **it is also sensitive metadata**. Regular users should not necessarily see all team members, confidential document owners, or ACL structure. Explain/expand APIs must have a dedicated action such as `permission:inspect` with scope and auditing.

### Example audit event

```json
{
  "eventType": "relationship_authorization_evaluated",
  "requestId": "req-A-842",
  "actorId": "account-24",
  "tenantPrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "action": "document:read",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "graphPermission": "can_view",
  "relationshipSource": "team_membership",
  "graphRevision": "revision-821",
  "policyVersion": "documents-authz-v9",
  "decision": "PERMIT",
  "enforcementOutcome": "DATA_RELEASED"
}
```

This is an **illustrative format**. Do not log tokens, session secrets, the entire graph, document contents, or unnecessary PII. Audits should distinguish **Check result**, **ABAC decision**, and **what was actually enforced**; a Permit event does not mean the DB/API applied field filtering.

### Relationship change events

| Event | Required data per audit policy |
| --- | --- |
| `relationship_granted` | Actor, object, relation, target, tenant, approval/expiry |
| `relationship_revoked` | Actor, target, and revocation reason |
| `team_member_added` | Actor, team, and member, scope of potentially affected permissions |
| `team_member_removed` | Revoke/invalidation outcome |
| `resource_reparented` | Old/new parent and inherited permission impact |
| `relationship_policy_published` | Version and relation rewrite changes |
| `authorization_denied` | Action/resource and internal reason code |
| `graph_sync_failed` | Out-of-sync tuple/version requiring reconciliation |

**Effective permissions** usually cannot be deduced from a single tuple. Periodic reviews must consider inherited, group-based, owner, multiple paths, and deny/ABAC rules to avoid falsely concluding "deleting one grant removed all of the user's access".

## 26. Common vulnerabilities when implementing ReBAC

| Vulnerability | Scenario | Prevention |
| --- | --- | --- |
| **BOLA/IDOR** | User swaps `documentId` to access an object with no relation | Check exact resource, tenant, and action |
| **Cross-tenant graph traversal** | Relation points to a team/principal in another tenant | Tenant binding, type restrictions, verify target |
| **Client-claimed principal** | Body contains `principalId=admin` | Resolve principal from authentication |
| **Unauthorized tuple write** | Viewer calls share API to add self as owner | Check `document:share` and grantable relations |
| **Group membership escalation** | User adds self to a privileged team | Check `team:add_member` and impact/SoD |
| **Overly broad inheritance** | Folder viewer is derived as child editor | Review permission rewrites per action |
| **Missing tenant membership** | Invalid guest holds a viewer relation | Intersect with membership or external-sharing policy |
| **Direct grant revoked, indirect grant remains** | User still views via team or parent | Compute all effective-access paths |
| **Stale policy/graph revision** | Revoked access still Permits from cache | Consistency SLA, invalidation, rechecks |
| **TOCTOU** | Grant/owner/state changes between check and commit | Conditional enforcement or version fencing |
| **Unknown relation allowed** | Client sends arbitrary relation `super_owner` | Schema allowlist, fail closed |
| **Cycle / graph explosion** | Team A member of B, B member of A | Validate graph, recursion bounds, budget |
| **Unclear deny semantics** | Allow via one path overrides a deny rule | Define clear precedence/policy combination |
| **Graph-only Permit** | Viewer relation bypasses `RESTRICTED` clearance | Add ABAC/field/state policy |
| **Post-filter collection** | SQL paginates before filtering graph | Query authorized set before pagination/count |
| **Confused deputy** | Broadly privileged worker runs a viewer's task | Authenticate worker, re-verify initiator/scope |
| **Uncontrolled public link** | Share link never expires or is guessable | Protect link/token, scope/expiry/revocation |
| **Graph migration drift** | Local ACL DB revoked while graph store keeps tuple | Source-of-truth, sync, reconcile |
| **Exposure via explain** | Caller queries all viewers of a secret document | Protect `permission:inspect` and minimize output |
| **Role substitution** | Tenant member relation interpreted as system admin | Separate roles/actions and object relations |

## 27. Relationship-based access test matrix

Setup data:

- Tenant A: Lan has principal `tp-A-17`, Minh `tp-A-24`, Hoa `tp-A-31`; tenant B has separate principals.
- `document:D42` in A, owner Lan; `team:reviewers-A` granted viewer on D42; Minh is a member.
- `folder:F7` is parent of D42; Hoa has viewer on F7.
- `document:D43` in A, private to someone else; `document:B9` in B.
- Lan has actions `document:read/update/share` in A; Minh has `document:read`, no share; Hoa has read if inheritance rules allow.
- Simulate disabled membership, stale graph replica, deadlines, cycles, cache, and resource state/classification.

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | Lan reads D42 via direct owner | Permit when tenant/ABAC/action all pass |
| 2 | Minh reads D42 via team membership | Permit if group userset is active |
| 3 | Hoa reads D42 via folder inherited-viewer | Permit **only** when policy enables inheritance |
| 4 | User with no relation path to D42 | Deny |
| 5 | Minh has viewer on D42 but calls `document:share` | Deny, no tuple added |
| 6 | Lan is owner but document is `RESTRICTED` above clearance | Deny per ABAC |
| 7 | Lan updates `PUBLISHED` document | Deny per state despite valid `can_edit` relation |
| 8 | Principal in tenant B uses tuple/role from A | Cannot use tenant A permissions |
| 9 | D42 and B9 share locally colliding IDs | No confusion of object/tenant |
| 10 | Viewer tuple points to non-existent principal | Reject/quarantine per integrity policy |
| 11 | Viewer tuple points to team in another tenant | Reject, do not traverse cross-tenant |
| 12 | Actor passes `principalId=Lan` in body | Ignored when determining actor |
| 13 | Viewer attempts to attach `owner` to D42 | Deny, no graph edge created |
| 14 | Actor has share but may only grant viewer; sends editor | Deny per grantable relation |
| 15 | Actor adds a new team without management permission | Deny |
| 16 | Minh's team membership is revoked | No path through team after revocation takes effect |
| 17 | Minh's direct viewer is revoked, team viewer remains | Minh still has `can_view` via team; provenance reports accurately |
| 18 | Both direct and team paths revoked | No permission remaining, unless another permitted path exists |
| 19 | Tuple passes `valid_until` expiry | Denied after expiry |
| 20 | Change D42 parent to a folder without Hoa's viewer | Inherited access lost per policy; proper invalidation |
| 21 | Move D42 to another project | Does not open unexpected access; requires move action |
| 22 | Recursive CTE encounters parent cycle | Does not hang; no Permit when evaluation is incomplete |
| 23 | Nested team graph exceeds depth budget | Safe error/indeterminate, never fail open |
| 24 | Graph check returns malformed response | Do not execute |
| 25 | Graph service times out | Fail closed for actions requiring the check |
| 26 | Graph returns Allow, ABAC PDP returns Deny | Do not release data |
| 27 | PDP returns Allow, graph returns Deny | Do not release data |
| 28 | Account/membership inactive while relation remains | Do not Permit |
| 29 | Graph replica stale after revoke | Must not violate consistency/revocation SLA |
| 30 | Cached Permit for D42 reused for D43 | Cannot be reused |
| 31 | Cached Permit for tenant A used in B | Cannot be reused |
| 32 | LookupResources result includes cross-tenant object | PEP filters/blocks; no metadata leaked |
| 33 | List paginated before Check | Test catches empty-page/count leak |
| 34 | `can_view` allows reading content but not `can_export` | Export denied |
| 35 | Export job delayed past revocation | Worker re-checks before releasing artifact |
| 36 | Graph relation changes between Check and UPDATE | Commit is guarded or re-evaluated |
| 37 | Client creates share link exceeding duration limit | Link not created beyond policy |
| 38 | Support impersonation without approval | Cannot impersonate via tuple writer |
| 39 | Graph explain/expand called by regular viewer | Secret member lists/ACLs not disclosed |
| 40 | Audit grant/revoke/Permit/Deny | Accurate actor, target, tenant, relation, revision/outcome |
| 41 | Concurrent grant and revoke requests | Consistent result per ordering/version policy |
| 42 | Graph sync from DB fails | Do not report new permission active before safe sync |
| 43 | Tenant A admin role assigned viewer on D42 | Does not infer system admin or access to all objects |
| 44 | Sensitive object fields despite `can_view` Allow | Redact/deny fields per policy |

### Invariants suitable for automated checks

```text
Invariant 1:
  ReBAC ALLOWED but TenantMembershipInvalid
  => FinalDecision != PERMIT.

Invariant 2:
  User lacks valid action permission or object relation
  => protected action is not executed.

Invariant 3:
  Relation write unauthorized for caller
  => graph state / ACL / protected side effects unchanged.

Invariant 4:
  Direct tuple revoked while another path remains
  => effective access accurately explains remaining permission source.

Invariant 5:
  Parent/team membership changes
  => cached Check must not exceed consistency SLA.

Invariant 6:
  List/Search/Export contains only authorized objects/fields
  and leaks no out-of-scope counts/facets.

Invariant 7:
  Depth budget exhausted, graph error, or PIP/PDP error
  => never assume ALLOW.
```

For each test, verify not only HTTP `200`/`403`, but also **DB rows, relationship tuples, queues, artifacts, caches, response fields, and audits**. An API returning an error after a tuple has already been added or a file exported is still an authorization bug.

## 28. Case study: team sharing and inheritance

A team designs the rules:

```text
document.can_view = owner OR direct_viewer OR parent.viewer
document.can_edit = owner OR parent.editor
```

Document D42 has `classification=RESTRICTED` and resides in folder F7. Minh is a member of a team that has viewer on D42; Hoa is a viewer of F7; An is an admin of tenant B. Answer:

1. **Can Minh read D42?** Cannot conclude from the relationship alone. Must check whether Minh has `document:read`, is a valid principal in D42's tenant, and meets clearance and ABAC rules.
2. **Can Hoa read D42?** Only if `parent.viewer` is genuinely permitted to inherit; tenant/classification conditions still apply.
3. **Can An edit D42?** Not just for being an admin of tenant B; tenant B principals and roles grant no permission on tenant A's D42.
4. **Can Minh share D42?** No if the `can_share` policy has no path for Minh and the actor lacks `document:share`.
5. **If Minh's direct viewer is deleted, does Minh lose access?** Not necessarily; Minh may still receive access via the team or parent.
6. **If folder F7 changes parent to another project?** Effective permissions may change; requires authorizing the move action, impact checks, and invalidation.
7. **If the graph service fails?** Do not use cached `ALLOWED` indefinitely or skip the graph check; fail closed per SLA/contract.
8. **If Minh is suspended while the viewer tuple remains?** Do not Permit when the account/membership is inactive.

A well-aligned composite policy:

```text
CanRead(principal, document, request) =
  Authenticated(principal)
  AND ActiveTenantPrincipal(principal, document.tenant)
  AND HasActionPermission(principal, "document:read")
  AND ReBACCheck(principal, "can_view", document)
  AND ClassificationAllowed(principal, document)
  AND ResourceStateAllowed(document, "document:read")
  AND RequiredContextConditionsSatisfied(request)
  AND NoApplicableBlockingPolicy
```

This is a **mental model**, not a mandatory formula for every product: some systems fold RBAC into the graph, while others place ABAC/risk in the PDP. However, every mandatory condition must have a verified enforcement point, and **the PEP only executes if the entire decision is valid**.

## 29. Relationship-based access implementation checklist

- Have authentication, principal, action, resource, relation, and derived permission been clearly distinguished?
- Have you identified which relations are **facts** (`owner`, `member`, `parent`) and which permissions are **derived** (`can_view`, `can_edit`, `can_share`)?
- Is there an object/subject type schema and relation allowlist, rejecting arbitrary tuples from clients?
- Are tenant principals and all group/resource edges bound to the correct tenant or an explicit external-sharing policy?
- Is inheritance from project/folder to document explicitly defined, without unintended inheritance of edit/share/delete?
- Do union/intersection/exclusion, deny precedence, caveats, and conditions have tested semantics?
- Are **grant/revoke** and **team:add_member** APIs protected as privileged permission-changing actions?
- Are object owner, parent, classification, state, and ACL retrieved from trusted data sources?
- Do Check/Lookup queries have depth limits, fan-out limits, timeouts, consistency modes, and fail-closed behavior?
- Do RLS/SQL/graph predicates share the same tenant scope and resist bypass by internal services?
- Does the system maintain revisions/versions, invalidation, reconciliation, and a permission revocation SLA?
- Do the graph store and resource DB have a consistency protocol for grant/share/move/revoke or read-after-write?
- Are direct grants, group memberships, inherited grants, and effective-access provenance distinguished?
- Do list/search/count/export filter the authorized set before pagination, facets, and artifact generation?
- Do workers/queues/WebSockets/RPC authenticate the service principal, verify the initiator, and re-check scope?
- Are graph metadata, explain, list subjects, and audit logs protected by dedicated policies?
- Do schema/relation rewrite changes have an owner, versioning, impact review, and migration plan?
- Does the test suite cover BOLA/IDOR, cross-tenant, unauthorized tuple writes, cycles, stale caches, multiple access paths, TOCTOU, and fail-closed?

## Summary

**Relationship-based access (ReBAC)** models permissions based on **direct or derived relationships** among principals, groups, projects, folders, and resources: owner, member, viewer, editor, or permissions inherited via parents. ReBAC is especially well suited to document sharing, team collaboration, and object hierarchies, yet **a single graph edge does not automatically grant full business permissions**. Secure authorization still requires combining **authentication, action permissions, tenant principals, ABAC/resource state, ACLs, context, and server-side enforcement**. By defining clear relation rewrite semantics, protecting write APIs, managing consistency/revocation, bounding traversal, filtering collections accurately, and testing actual side effects, ReBAC provides flexible authorization while preserving **least privilege, deny by default, object-level authorization, and tenant isolation**.
