# Team relationship: Team-relationship authorization in ReBAC

## 1. What problem does a team relationship solve?

In a collaboration system, users often gain access to resources because **they belong to a working team that has a relationship to that resource**. For example, members of the `design` team can view documents shared with `design`; team maintainers can edit drafts if policy allows. This access cannot be fully explained by a global role like `viewer` or `editor`.

A **team relationship** is a type of relationship commonly used in **Relationship-Based Access Control (ReBAC)**: subjects, teams, and resources are linked by relationships with business semantics. The PDP can evaluate a valid relationship path to decide access to a specific object.

```text
user:u17 --member_of--> team:design@T1
team:design@T1 --can_read--> document:D42@T1

Request: can(u17, document:read, D42, context)?
```

If both relationships remain active, the document belongs to the verified tenant, and no additional guards are violated, the request **can** be permitted. The word "can" is crucial: a team relationship establishes **potential permission evidence**, and does not automatically yield `PERMIT` if the object is deleted, the account is locked, membership expired, sensitive documents require MFA, or policy returns `DENY`.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson extends the **subject – action – resource – context** foundation, integrating RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy governance, auditing, and testing access control vulnerabilities.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **team membership**, **team–resource grant**, **team hierarchy**, **roles**, and **ACLs**.
2. Model ReBAC conditions from user → team → object relationship paths.
3. Explain when direct team relationships and inherited team relationships may translate into permissions.
4. Design checks for tenant scope, object state, classification, membership expiry, and MFA.
5. Prevent privilege bypasses from nested teams, reversed edge directions, stale caches, graph traversal, or cross-tenant links.
6. Write server-side examples and tests covering happy paths, `DENY`, PIP/PDP failures, and concurrent updates.

## 2. Components of a team relationship

Do not use a single label like `belongsTo` for every relationship. Each relationship carries distinct semantics and scope:

| Relationship | Example | Meaning | What it does **not** imply |
| --- | --- | --- | --- |
| `member_of` | `u17 → design@T1` | Subject is a team member | Does not automatically read every team document |
| `maintainer_of` | `u21 → design@T1` | Responsible for maintaining the team per policy | Does not become tenant administrator |
| `parent_team` | `frontend → engineering` | One team sits under another team | Does not automatically inherit all parent privileges |
| `can_read` | `design@T1 → D42` | Team may serve as a read-grant source for D42 | Does not grant editing D42 |
| `can_comment` | `design@T1 → D42` | Team may comment if state matches | Does not automatically grant publish |
| `can_edit` | `design@T1 → D42` | Team may edit per policy | Cannot change owner/ACL/tenant |
| `owns` | `design@T1 → project:P8` | Team owns the project in the business domain | Does not open all rights on child resources |
| `assigned_to` | `ticket:K9 → design@T1` | Ticket assigned to the team for handling | Does not replace ACLs for reading restricted data |
| `shared_with` | `D42 → design@T1` | Document shared with the team | Does not specify exactly which actions are granted |

The names above are **examples**. Some systems use `object#relation@subject` tuples, while others use relational tables or graph databases. More important than syntax are the **approved semantics**, edge direction, scope, and validity conditions.

### Three mandatory layers of questions

1. **Does the subject have a valid relationship to the team?** Is membership active, matching tenant, unexpired, and not disabled?
2. **Does the team have an appropriate permission relationship to the object?** Does D42 have `can_read` for that team, and is the grant still valid?
3. **Does the request satisfy global policies and context?** Which tenant does the object belong to, what is its state/classification, and is MFA sufficient?

Only when all three layers pass and the final decision is `PERMIT` may the PEP execute the action.

## 3. How does ReBAC differ from RBAC, ABAC, and ACLs?

These models can work together rather than acting as mutually exclusive choices.

| Model | Emphasis | Example |
| --- | --- | --- |
| **RBAC** | Roles and permission sets | `editor` has `document:update-content` |
| **ABAC** | Conditions on subject/resource/context attributes | Edit only when `status=draft` and MFA is valid |
| **ACL** | Permission list attached to a resource | D42 grants team `design` read access |
| **ReBAC** | Relationships and paths among entities | u17 belongs to `frontend`, `frontend` is a subteam of `engineering`, D42 is shared with `engineering` |

RBAC can determine **which function types** a subject may invoke; ReBAC helps answer **how the subject relates to a specific object**; ABAC adds guardrails such as tenant, state, classification, and time.

Example read rule:

```text
PERMIT document:read when:
  subject.active == true
  AND subject holds valid membership in verifiedActiveTenant
  AND resource.tenantId == verifiedActiveTenant
  AND a policy-permitted team relationship path to resource exists
  AND resource.status != deleted
  AND (resource.classification != restricted OR trustedMfa == true)
  AND no mandatory deny guard applies
```

**Do not equate "a path exists in the graph" with "authorized".** The path must consist of **relationship types permitted for that exact action**; not every edge may be chained arbitrarily.

## 4. Running example: teams in a multi-tenant SaaS

Suppose a document management app has two independent tenants:

```text
Tenant T1:
  Teams: engineering, frontend, design
  Users: An (u17), Bình (u21), Chi (u31)
  Documents: D42, D43, D44

Tenant T2:
  Teams: design
  Users: Dũng (u40)
  Documents: D90
```

Business rules:

1. Every subject must have an **active** account and membership in the server-verified tenant.
2. The team must belong to the current tenant and remain active.
3. A document may be accessed only via grants for teams **in the same tenant**.
4. Direct members or members of child teams may inherit **read/comment permissions** from parent teams if hierarchy policy enables it.
5. `can_edit` applies only to **direct `maintainer` members** of the team granted `edit` in this example; it does not automatically inherit through parent teams.
6. Do not view `deleted` documents; `restricted` documents require valid MFA.
7. Content edits are permitted only when `status=draft`; comments only when `status=in_review`.
8. Sharing or team management is not automatically allowed from read, comment, or edit permissions.

### Resource and relationship matrix

| Resource | Tenant | Status | Classification | Team grant |
| --- | --- | --- | --- | --- |
| D42 | T1 | `published` | `internal` | `engineering → read` |
| D43 | T1 | `in_review` | `internal` | `design → read, comment` |
| D44 | T1 | `draft` | `restricted` | `design → read, edit` |
| D90 | T2 | `published` | `internal` | `design@T2 → read` |

| User | Verified membership | Additional relationship |
| --- | --- | --- |
| An | `member@frontend@T1` | `frontend` is a child team of `engineering` |
| Bình | `maintainer@design@T1` | Not a member of `design@T2` |
| Chi | `member@design@T1` | Not a maintainer |
| Dũng | `member@design@T2` | No role/membership in T1 |

Example outcomes:

- An can read D42 if parent-team `read` inheritance is enabled and object/context conditions pass.
- An **cannot** automatically edit D42; parent relationships do not carry `edit`.
- Chi can comment on D43 when granted `comment`, the document is `in_review`, and membership is valid.
- Bình can edit D44 if holding required MFA and the status remains `draft`.
- Bình cannot read D90 via `design@T1`, even though both tenants have a team with the same name.

**Team names are not authorization identifiers.** `design@T1` and `design@T2` are distinct entities; use stable tenant-bound IDs or scoped keys.

## 5. Relationship graph and edge direction

A simple graph can be represented as:

```mermaid
flowchart LR
    A["An / u17"] -->|member_of| B["frontend@T1"]
    B -->|child_of| C["engineering@T1"]
    C -->|can_read| D["Document D42@T1"]
    E["Bình / u21"] -->|maintainer_of| F["design@T1"]
    F -->|can_edit| G["Document D44@T1"]
    H["design@T2"] -->|can_read| I["Document D90@T2"]
```

An's valid read path:

```text
u17 -> member_of(frontend@T1)
    -> child_of(engineering@T1)
    -> can_read(D42@T1)
```

Bình's write path:

```text
u21 -> direct_maintainer_of(design@T1)
    -> can_edit(D44@T1)

And must also satisfy D44.status=draft, MFA, and other guards.
```

The `child_of` direction is defined so **child-team members may inherit parent-team permissions** for allowed actions. Another system might invert or disallow inheritance. Never infer semantics from node placement on a diagram.

### No "arbitrary path" is valid

For example, a graph having `created_by`, `assigned_to`, `reports_to`, `team_owner`, and `viewer` edges does not mean any connection from user to object grants access. Policy must define a **typed relationship expression**, such as:

```text
can_read(document) =
  direct_member_of(document.readTeams)
  OR descendant_member_of(document.readTeams)

can_edit(document) =
  direct_maintainer_of(document.editTeams)
  AND document.status == draft
```

The two expressions **intentionally prevent `edit` from inheriting like `read`**.

## 6. Team membership: direct, indirect, and expiration

A membership should not be a plain `userId + teamName` string. It usually requires:

| Field | Meaning |
| --- | --- |
| `subjectId` | Authenticated ID of user/service principal |
| `teamId` | Specific team, not just display name |
| `tenantId` | Tenant scope of the membership |
| `membershipRole` | `member` or `maintainer` in the example |
| `active` | Is the binding currently usable? |
| `grantedBy`, `source` | Granted directly or via IAM/group sync |
| `validFromUtc`, `expiresAtUtc` | Explicit validity interval if applicable |
| `revision` | Version for change control/caching |

**Direct membership** is a user–team binding granted at an authoritative source. **Effective membership** can be computed from direct membership plus policy-approved inherited relationships.

If permissions come from synced IAM/IdP groups, deleting a local application record could be overwritten by the sync job. When revoking, identify the **originating source** and verify effectiveness after changes.

### Do not automatically escalate roles when inheriting

Suppose An is `maintainer@frontend`, and `frontend` is a child of `engineering`. A safe rule may let An **inherit read access** from engineering without turning An into `maintainer@engineering`. Inheriting higher roles must be an explicit design decision with impact assessment and testing.

Moreover, `active=true` membership while the subject account is locked or the team is `disabled` is still insufficient to allow; global guardrails must apply.

## 7. Team–resource grant: which permissions, on which objects?

A team relationship only grants access when linked to a **defined resource and action**.

```text
TeamResourceGrant {
  teamId,
  tenantId,
  resourceType,
  resourceId,
  permission,      // read | comment | edit
  active,
  expiresAtUtc,
  revision,
  grantedBy
}
```

### Comparing representations

| Representation | Example | What must be ensured |
| --- | --- | --- |
| Relation tuple | `document:D42#reader@team:engineering` | `reader` relation maps to exact actions |
| Team ACL table | `(D42, engineering, read, T1)` | Grant carries tenant and active status |
| Policy DSL | `hasTeamRelation(user,D42,"reader")` | Helper returns trusted result without skipping tenant |
| Graph database | Edge `team --can_read--> document` | Edge type, traversal, and source are controlled |

Never infer that because a team is assigned `owner_of(project)` it holds `delete` on **every** document in the project. Inheriting permissions via projects requires policy-defined parent–child edges, inheritable permissions, exclusion rules, and scope bounds.

### One action can be granted by multiple paths

For instance, D42 has both `engineering → read` and `design → read` grants. A user in either team satisfies the read condition. Revoking engineering's grant **does not prove** the user lost access if they remain in design or hold a direct ACL.

Hence, distinguish **revoking one grant source** from **removing effective permission**. Re-evaluate the actual decision on the object after changes.

## 8. Nested teams: inherit only policy-permitted permissions

Nested teams help model organizational structure:

```mermaid
flowchart BT
    A["frontend@T1"] -->|child_of| B["engineering@T1"]
    C["backend@T1"] -->|child_of| B
    D["engineering@T1"] -->|can_read| E["D42@T1"]
```

Under the sample rules, members of `frontend` and `backend` can be **considered** for read access to D42 via `engineering`. However, inheritance carries several risks:

1. **Cycles:** `team A → B → A` causes infinite recursion if undetected.
2. **Excessive depth:** traversal can exhaust resources or exceed authorization deadlines.
3. **Broad propagation of sensitive grants:** one new edge can indirectly add thousands of members to a shared team.
4. **Role escalation:** if `maintainer` or `admin` inherits indiscriminately, users gain unintended administrative access.
5. **Cross-tenant edges:** making a `T1` team a child of a `T2` team breaks isolation.
6. **Inconsistent data sources:** edge revoked in IAM yet cached in PIP.

### Recommended inheritance contract

```text
Allowed inheritance:
  - member_of(child) + child_of(child,parent)
      => effective_membership(parent) for read/comment permissions

Disallowed by default:
  - maintainer_of(child) => maintainer_of(parent)
  - can_edit(parent) => can_edit(child's user)
  - cross-tenant relation
  - traversal across unknown/disabled/expired edges
```

If an enterprise requires inheriting edit/admin permissions, design a **separate permission** with impact analysis, depth/scope bounds, SoD controls, and strict approvals.

### Know when the graph changes

Adding a child team under a parent can unlock access for **every child-team member** without creating per-user grants. Thus, changing `parent_team` in ReBAC is also an **authorization change**, requiring diffs, approvals, audits, tests, and cache invalidation.

## 9. Tenant scope and relationship path bounds

A serious bug is checking membership by `teamId` while querying the resource by `documentId`, omitting `tenantId`. In SaaS, every edge must be verified within the same scope:

```text
subjectMembership.tenantId
  == team.tenantId
  == teamParentEdge.tenantId (if used)
  == documentTeamGrant.tenantId
  == document.tenantId
  == verifiedActiveTenantId
```

This condition is **illustrative for systems without cross-tenant sharing**. If a product supports cross-tenant collaboration, design an explicit sharing mechanism with invitations, audiences, source/target tenants, scopes, approvals, and revocation instead of broadly dropping tenant checks.

| Fact | Where to verify? | Do not trust |
| --- | --- | --- |
| `subjectId` | Authenticated token/session | Self-sent `X-User-ID` header |
| `activeTenantId` | Server resolver verifying membership | Unverified `tenantId` in URL/body |
| `teamId`, `team.tenantId` | Authoritative team store | Team display name |
| `member_of`, `maintainer_of` | Membership store/IAM | Client-sent `isTeamMember` flag |
| `child_of` | Validated team hierarchy store | Client-declared graph |
| `document.tenantId`, `status` | Database/resource service | Client's `resourceTenantId` JSON |
| `can_read`, `can_edit` | Managed ACL/grant store | Client-supplied `permissions` list |
| MFA/clock | Trusted session/IdP/clock | Self-declared `mfa=true` header, client timestamp |

**BOLA/IDOR** can still happen even with valid group membership: an attacker swaps `documentId` to an object in the same tenant that was not shared with their team. Checking only by tenant is **insufficient**.

## 10. Example team-relationship decision matrix

Assume the policy in section 4 is published:

| Request | Relationship path | Resource/context | Result |
| --- | --- | --- | --- |
| An reads D42 | `member@frontend → parent engineering → read D42` | `internal`, same T1, published | `PERMIT` |
| An edits D42 | Indirect read path only | No direct maintainer/edit | `DENY` |
| Chi comments D43 | `member@design → comment D43` | `in_review`, same T1 | `PERMIT` |
| Chi edits D44 | `member@design → edit D44` | Not a direct maintainer | `DENY` |
| Bình edits D44 | `maintainer@design → edit D44` | `draft`, `restricted`, valid MFA | `PERMIT` |
| Bình edits D44 without MFA | Valid edit path | Restricted with MFA=false | `DENY` |
| Bình reads D90 | Membership `design@T1` | D90/`design@T2` | `DENY` |
| An reads D43 | No path to `design` | Same tenant but no grant | `DENY` |
| User's team membership revoked | No trusted path left | D42 still published | `DENY` if no other grant source |
| `child_of` edge hits PIP timeout | Unable to verify path | Insufficient facts | Evaluation error/`INDETERMINATE`; do not execute |
| Team is disabled | Stored DB relation remains | Team inactive | `DENY` |
| D43 moves to `deleted` | Comment path remains | Invalid object state | `DENY` |

**Note:** `PERMIT` in the table applies only while general conditions remain satisfied. A decision computed on an old snapshot does not remain valid indefinitely.

## 11. Relational storage model: separating membership, hierarchy, and grants

A reference design:

```sql
-- Simplified SQL schema; table/column names are illustrative.
CREATE TABLE teams (
  id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  status TEXT NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE team_memberships (
  tenant_id TEXT NOT NULL,
  team_id TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  membership_role TEXT NOT NULL,  -- member | maintainer
  active BOOLEAN NOT NULL,
  valid_from_utc TIMESTAMPTZ NOT NULL,
  expires_at_utc TIMESTAMPTZ,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, team_id, subject_id),
  FOREIGN KEY (tenant_id, team_id) REFERENCES teams(tenant_id, id)
);

CREATE TABLE team_parent_edges (
  tenant_id TEXT NOT NULL,
  child_team_id TEXT NOT NULL,
  parent_team_id TEXT NOT NULL,
  active BOOLEAN NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, child_team_id, parent_team_id),
  FOREIGN KEY (tenant_id, child_team_id) REFERENCES teams(tenant_id, id),
  FOREIGN KEY (tenant_id, parent_team_id) REFERENCES teams(tenant_id, id)
);

CREATE TABLE document_team_grants (
  tenant_id TEXT NOT NULL,
  document_id TEXT NOT NULL,
  team_id TEXT NOT NULL,
  permission TEXT NOT NULL,  -- read | comment | edit
  active BOOLEAN NOT NULL,
  expires_at_utc TIMESTAMPTZ,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, document_id, team_id, permission),
  FOREIGN KEY (tenant_id, team_id) REFERENCES teams(tenant_id, id)
);
```

**This is not full production DDL**: you need a `documents` table, foreign keys to objects, check constraints/enums, indexes, cycle-prevention mechanisms, caller authorization for edge/grant writes, and retention/audit rules. `FOREIGN KEY (tenant_id, ...)` reduces cross-tenant mistakes, yet **does not replace caller authorization checks**.

### Distinguishing team role from resource permission

`membership_role=maintainer` **does not inherently include edit permission on every document**. It is only one policy condition when an object holds an `edit` grant for that exact team. Separate:

```text
canEdit(u17, D44) =
  directMaintainer(u17, team:design@T1)
  AND grant(team:design@T1, D44, edit)
  AND D44.status == draft
  AND D44.tenantId == T1
  AND valid context
```

Having `membership_role=maintainer` without an `edit` grant does not permit editing; having an `edit` grant while the user is an ordinary `member` also does not permit editing in the example.

## 12. SQL: checking relationship paths with a recursive CTE

With `child → parent`, you can gather ancestor teams from which the subject inherits **read** permissions. The example below is one part of a `document:read` check, not the full PDP:

```sql
-- Illustrative PostgreSQL. Parameters are bound, never SQL string-concatenated.
-- Subject, tenant, and timestamp are verified by the backend.
WITH RECURSIVE reachable(team_id, depth) AS (
  SELECT m.team_id, 0
  FROM team_memberships AS m
  JOIN teams AS t
    ON t.tenant_id = m.tenant_id AND t.id = m.team_id
  WHERE m.subject_id = :subject_id
    AND m.tenant_id = :verified_tenant_id
    AND m.active = TRUE
    AND t.status = 'active'
    AND m.valid_from_utc <= :trusted_now
    AND (m.expires_at_utc IS NULL OR :trusted_now < m.expires_at_utc)

  UNION ALL

  SELECT e.parent_team_id, reachable.depth + 1
  FROM reachable
  JOIN team_parent_edges AS e
    ON e.child_team_id = reachable.team_id
   AND e.tenant_id = :verified_tenant_id
   AND e.active = TRUE
  JOIN teams AS parent
    ON parent.tenant_id = :verified_tenant_id
   AND parent.id = e.parent_team_id
   AND parent.status = 'active'
  WHERE reachable.depth < :max_inheritance_depth
)
SELECT EXISTS (
  SELECT 1
  FROM reachable AS rt
  JOIN document_team_grants AS g
    ON g.team_id = rt.team_id
   AND g.tenant_id = :verified_tenant_id
   AND g.document_id = :document_id
   AND g.permission = 'read'
   AND g.active = TRUE
   AND (g.expires_at_utc IS NULL OR :trusted_now < g.expires_at_utc)
) AS has_team_read_grant;
```

**Do not use this SQL query as the entire `PERMIT` condition.** It does not prove the document exists, belongs to the right tenant, is in a valid state, or has an MFA-verified session for `restricted` documents. Those conditions must be checked at the PDP/service before the PEP returns data.

`UNION ALL` plus `max_inheritance_depth` stops infinite recursion by depth, **yet does not detect cycles or bound total node count**. The system must:

- Verify acyclicity when creating/modifying edges, or use traversal with explicit visited/cycle detection.
- Bound query runtime, node/edge counts, and resources.
- Never let overly deep graphs become **permitted** via incomplete derivation; when inconclusive, grant no access.
- Account for snapshot/consistency across memberships, hierarchy, and grants.
- Verify `tenant_id` on the **real document**, not only on the grant.

When using inherited `read`, **never reuse this recursive query to implicitly grant edit/admin**.

## 13. TypeScript: graph model with provenance and versioning

The following example illustrates a framework-independent algorithm. Input data is assumed loaded by a PIP from trusted sources and **runtime schema-validated**, including IDs, tenants, revisions, states, and timestamps.

```ts
type TeamRole = "member" | "maintainer";
type TeamPermission = "read" | "comment" | "edit";

type Team = {
  id: string;
  tenantId: string;
  active: boolean;
  revision: number;
};
type Membership = {
  subjectId: string;
  teamId: string;
  tenantId: string;
  role: TeamRole;
  active: boolean;
  validFromUtc: string;
  expiresAtUtc: string | null;
};
type ParentEdge = {
  childTeamId: string;
  parentTeamId: string;
  tenantId: string;
  active: boolean;
};
type TeamGrant = {
  teamId: string;
  documentId: string;
  tenantId: string;
  permission: TeamPermission;
  active: boolean;
  expiresAtUtc: string | null;
};
type Document = {
  id: string;
  tenantId: string;
  status: "draft" | "in_review" | "published" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};
type GraphSnapshot = {
  teams: readonly Team[];
  memberships: readonly Membership[];
  parentEdges: readonly ParentEdge[];
  grants: readonly TeamGrant[];
  // Adapter must ensure snapshot is complete and consistent per policy.
  snapshotRevision: string;
};
type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };
```

This is a **data-oriented** structure for illustration, not requiring real systems to adopt these exact types. In production, if a PIP returns a partial graph due to timeout yet the adapter presents it as "complete data", the evaluator can make ungrounded decisions. PIP contracts must report completeness, freshness, and errors clearly.

## 14. TypeScript: computing effective teams along approved inheritance

This section handles **read/comment inherited via parent teams**. Edit uses direct maintainers only and is evaluated separately.

```ts
function isValidAt(expiresAtUtc: string | null, nowMs: number): boolean {
  if (expiresAtUtc === null) return true;
  if (typeof expiresAtUtc !== "string" || !expiresAtUtc.endsWith("Z")) {
    throw new Error("invalid-expiry");
  }
  const expiry = Date.parse(expiresAtUtc);
  if (!Number.isFinite(expiry)) throw new Error("invalid-expiry");
  return nowMs < expiry;
}

function hasStartedAt(validFromUtc: string, nowMs: number): boolean {
  if (typeof validFromUtc !== "string" || !validFromUtc.endsWith("Z")) {
    throw new Error("invalid-membership-start");
  }
  const start = Date.parse(validFromUtc);
  if (!Number.isFinite(start)) throw new Error("invalid-membership-start");
  return start <= nowMs;
}

function resolveReadableTeamIds(
  subjectId: string,
  verifiedTenantId: string,
  snapshot: GraphSnapshot,
  nowMs: number,
): ReadonlySet<string> {
  if (!Number.isFinite(nowMs) || !snapshot.snapshotRevision) {
    throw new Error("invalid-authorization-snapshot");
  }
  const activeTeams = new Map<string, Team>();
  for (const t of snapshot.teams) {
    if (t.tenantId !== verifiedTenantId) {
      throw new Error("cross-tenant-team-in-snapshot");
    }
    if (typeof t.active !== "boolean" ||
        !Number.isSafeInteger(t.revision) || t.revision < 0) {
      throw new Error("invalid-team-attributes");
    }
    if (t.active) activeTeams.set(t.id, t);
  }

  const queue: { teamId: string; depth: number }[] = [];
  for (const membership of snapshot.memberships) {
    if (membership.tenantId !== verifiedTenantId) {
      throw new Error("cross-tenant-membership-in-snapshot");
    }
    if ((membership.role !== "member" &&
         membership.role !== "maintainer") ||
        typeof membership.active !== "boolean") {
      throw new Error("invalid-membership-attributes");
    }
    if (membership.subjectId !== subjectId || !membership.active ||
        !hasStartedAt(membership.validFromUtc, nowMs) ||
        !isValidAt(membership.expiresAtUtc, nowMs)) continue;
    if (activeTeams.has(membership.teamId)) {
      queue.push({ teamId: membership.teamId, depth: 0 });
    }
  }

  const parentsByChild = new Map<string, string[]>();
  for (const edge of snapshot.parentEdges) {
    if (edge.tenantId !== verifiedTenantId) {
      throw new Error("cross-tenant-hierarchy-edge");
    }
    if (!edge.active) continue;
    if (!activeTeams.has(edge.childTeamId) ||
        !activeTeams.has(edge.parentTeamId)) continue;
    const list = parentsByChild.get(edge.childTeamId) ?? [];
    list.push(edge.parentTeamId);
    parentsByChild.set(edge.childTeamId, list);
  }

  const visited = new Set<string>();
  const maxDepth = 8;
  const maxTeams = 1000;
  // For graphs already validated acyclic; visited also prevents loops.
  for (let index = 0; index < queue.length; index++) {
    const { teamId, depth } = queue[index];
    if (visited.has(teamId)) continue;
    visited.add(teamId);
    if (visited.size > maxTeams) throw new Error("graph-too-large");
    const parents = parentsByChild.get(teamId) ?? [];
    if (depth >= maxDepth && parents.length > 0) {
      throw new Error("graph-inheritance-too-deep");
    }
    for (const parentTeamId of parents) {
      queue.push({ teamId: parentTeamId, depth: depth + 1 });
    }
  }
  return visited;
}
```

`maxDepth=8` and `maxTeams=1000` are **illustrative thresholds**, not universal standards. If the graph actually exceeds thresholds, the function **throws an error and the PEP denies access**, rather than treating an incomplete set as proof of permission. The adapter must check `role` and tenant data on grants as well; the snippet above only computes readable teams without returning `PERMIT`.

### Why not `return true` on finding a matching team name?

A user may belong to `design@T1` while the document is shared with `design@T2`. Matching names or IDs without tenant increases **cross-tenant privilege** risk. Furthermore, a relationship valid at one time may have expired or been revoked.

## 15. TypeScript: evaluating actions by graph and object context

In this example:

- `document:read` requires a `read` grant for a team in the readable set.
- `document:comment:create` requires a `comment` grant, only in `in_review`, plus read access on the same object.
- `document:update-content` requires an `edit` grant on a **team where the subject is a direct maintainer**, only in `draft`.
- `restricted` requires MFA for reading, commenting, and editing.

```ts
type AuthzInput = {
  subjectId: string;
  verifiedTenantId: string;
  action: string;
  subjectActive: boolean;
  tenantMembershipActive: boolean;
  document: Document | null;
  mfaVerified: boolean;
  trustedNowMs: number;
};

function evaluateTeamDocumentAccess(
  input: AuthzInput,
  snapshot: GraphSnapshot,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!input.subjectActive || !input.tenantMembershipActive) {
    return deny("inactive-subject-or-tenant-membership");
  }
  if (typeof input.mfaVerified !== "boolean" ||
      !Number.isFinite(input.trustedNowMs)) {
    throw new Error("invalid-context-attributes");
  }
  const doc = input.document;
  if (!doc) return deny("document-not-found");
  if (doc.tenantId !== input.verifiedTenantId) {
    return deny("cross-tenant-resource");
  }
  if ((doc.status !== "draft" && doc.status !== "in_review" &&
       doc.status !== "published" && doc.status !== "deleted") ||
      (doc.classification !== "internal" &&
       doc.classification !== "restricted") ||
      !Number.isSafeInteger(doc.version) || doc.version < 0) {
    throw new Error("invalid-resource-attributes");
  }
  if (doc.status === "deleted") return deny("deleted-resource");
  if (doc.classification === "restricted" && input.mfaVerified !== true) {
    return deny("restricted-requires-mfa");
  }

  const readableTeamIds = resolveReadableTeamIds(
    input.subjectId, input.verifiedTenantId, snapshot, input.trustedNowMs
  );

  // Validate all grants before matching; avoid .some() short-circuiting
  // before encountering a cross-tenant or invalid-permission grant in snapshot.
  for (const g of snapshot.grants) {
    if (g.tenantId !== input.verifiedTenantId ||
        (g.permission !== "read" && g.permission !== "comment" &&
         g.permission !== "edit") ||
        typeof g.active !== "boolean") {
      throw new Error("invalid-grant-attributes");
    }
  }

  const teamHasGrant = (
    candidateTeamIds: ReadonlySet<string>,
    permission: TeamPermission,
  ) => snapshot.grants.some(g => {
    if (g.tenantId !== input.verifiedTenantId) {
      throw new Error("cross-tenant-grant-in-snapshot");
    }
    return g.documentId === doc.id &&
      g.permission === permission && g.active &&
      isValidAt(g.expiresAtUtc, input.trustedNowMs) &&
      candidateTeamIds.has(g.teamId);
  });

  switch (input.action) {
    case "document:read":
      if (teamHasGrant(readableTeamIds, "read")) {
        return { effect: "PERMIT", reasonCode: "team-read-grant" };
      }
      break;

    case "document:comment:create":
      if (doc.status === "in_review" &&
          teamHasGrant(readableTeamIds, "comment") &&
          teamHasGrant(readableTeamIds, "read")) {
        return { effect: "PERMIT", reasonCode: "team-comment-grant" };
      }
      break;

    case "document:update-content": {
      const maintainerTeamIds = new Set(
        snapshot.memberships.filter(m =>
          m.tenantId === input.verifiedTenantId &&
          m.subjectId === input.subjectId &&
          m.active && m.role === "maintainer" &&
          readableTeamIds.has(m.teamId) && // Direct team must be active.
          hasStartedAt(m.validFromUtc, input.trustedNowMs) &&
          isValidAt(m.expiresAtUtc, input.trustedNowMs)
        ).map(m => m.teamId)
      );
      if (doc.status === "draft" &&
          teamHasGrant(maintainerTeamIds, "edit")) {
        return { effect: "PERMIT", reasonCode: "direct-maintainer-edit" };
      }
      break;
    }
  }
  return deny("no-applicable-team-permission");
}
```

**Important limitations of the illustrative code:** inputs and graph must still undergo **runtime schema validation in the adapter** before calling the function, covering tenant IDs, complete lists, valid timestamps, types of all fields, and graph direction/structure. The code validates enums, team active state, membership timestamps, and direct maintainers in main branches, yet **does not replace a full validator or consistent-snapshot checks in production**. If metadata is anomalous or the PIP cannot guarantee completeness, **throw/fail evaluation** and the PEP must not execute.

There are no branches for `document:share`, `document:delete`, `team:grant-membership`, or `team:update-hierarchy`: those actions are **disallowed** by this evaluator, even if the subject is a maintainer.

## 16. PEP: collecting relationships from trusted sources and blocking server-side

A handler reading a document by ID must collect verified memberships, resources, grants, and graphs.

```ts
async function readSharedDocument(request: Request, documentId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedActiveTenant(session, request);

  let decision: Decision;
  let document: Document | null;
  try {
    // Adapter is responsible for scope, schema, data source, and completeness.
    const data = await loadTeamAuthorizationSnapshot({
      subjectId: session.userId,
      tenantId,
      documentId,
    });
    document = data.document;
    decision = evaluateTeamDocumentAccess({
      subjectId: session.userId,
      verifiedTenantId: tenantId,
      action: "document:read", // Action from server route.
      subjectActive: data.subjectActive,
      tenantMembershipActive: data.tenantMembershipActive,
      document,
      mfaVerified: await verifiedMfaState(session),
      trustedNowMs: trustedServerNowMs(),
    }, data.graph);
  } catch (error) {
    await recordAuthzEvaluationFailureBestEffort({
      action: "document:read",
      documentId,
      reason: "relationship-context-unavailable",
    });
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "PERMIT" || !document) {
    await auditDeniedReadBestEffort({
      action: "document:read",
      documentId,
      reasonCode: decision.reasonCode,
    });
    throw new ForbiddenOrNotFoundError();
  }

  // Projection per field policy: team-read does not return every field by default.
  return loadAuthorizedDocumentView({
    documentId: document.id,
    tenantId,
    actorId: session.userId,
    checkedDocumentVersion: document.version,
  });
}
```

This is **TypeScript pseudocode**, not a specific SDK. Loading the response after the decision must be protected from object/scope changes between steps; if strict consistency is required, use the same snapshot/transaction or re-evaluate before releasing data. Field-level filtering continues to apply to `internalNotes`, `customerEmail`, `classification`, or attachments if the document contains those fields.

**Never trust** unverified client-sent payloads like `teamId`, `isMember`, `canRead=true`, grant lists, or `activeTenantId`. Those values are only input proposals; actual authorization relationships must come from authoritative sources.

## 17. Sharing with teams and changing membership are sensitive actions

A user permitted to read a document via a team relationship does not automatically have permission to **add people to the team** or **re-share the document with another team**.

| Admin action | Risk | Dedicated authorization conditions |
| --- | --- | --- |
| `team:add-member` | Expands access to every resource visible to the team | Approver has team-management permission in tenant |
| `team:remove-member` | Revokes others' permissions | Exact scope, without stripping mandatory owner controls |
| `team:add-parent` | Can grant entire child team new inherited rights | Impact review, prevent cycles and cross-tenant edges |
| `document:share-with-team` | Grants object access to many people | Subject has object share permission, matching tenant/team |
| `document:change-team-permission` | Changes `read` to `edit` | Review per sensitivity of action and resource |
| `team:delete` | Can break or alter relationship paths | Migration, audit, and cleanup rules |

For example, if Bình can add any user to `design@T1`, Bình can **indirectly grant read access to D43** to that user. Hence `team:add-member` is a form of **entitlement management**, not an ordinary roster-editing operation.

### Confused deputy and indirect sharing rights

Suppose a service account has privileges to read every document, while a user calls the service to create a share link for a team. If the service uses its broad privilege without verifying the user holds `document:share-with-team` on D42, it can become a **confused deputy**: performing unauthorized privilege grants on the user's behalf.

Services must preserve actor identity, tenant, action, and resource when creating grants; never use infrastructure privileges to bypass business decisions.

## 18. Protecting write operations against concurrent relationship changes

**TOCTOU** does not apply solely to document status. A membership or grant can be revoked after the PDP returns `PERMIT` yet before the write:

```mermaid
sequenceDiagram
    actor User as Bình
    participant API as API / PEP
    participant PDP as PDP / PIP
    participant DB as Document + Grant DB
    actor Admin as Tenant admin
    User->>API: PATCH D44/content
    API->>PDP: Check direct maintainer + edit grant
    PDP-->>API: PERMIT on snapshot version 7
    Admin->>DB: Revoke edit grant or membership
    DB-->>Admin: Grant/membership version 8
    API->>DB: Write with version / current-permission precondition
    DB-->>API: Mismatch; no update
    API-->>User: Conflict / permissions changed
```

For write operations, use transactions/locking, versions, or conditions on the data store itself to verify **state, tenant, and relationships at commit time**. If IAM and resources live in two independent services, define the business-accepted **permission revocation consistency level**; never claim all sources are synchronized merely because the document has a `version`.

### Sample SQL for direct maintainer edit

```sql
-- PostgreSQL example when documents, teams, memberships, and grants share the same DB.
-- :actor_id and :verified_tenant_id are server-verified.
-- MFA/field allowlist must still be verified separately by policy/PEP.
UPDATE documents AS d
SET content = :new_content,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'draft'
  AND d.version = :expected_document_version
  AND EXISTS (
    SELECT 1
    FROM document_team_grants AS g
    JOIN teams AS t
      ON t.id = g.team_id
     AND t.tenant_id = g.tenant_id
     AND t.status = 'active'
    JOIN team_memberships AS m
      ON m.team_id = g.team_id
     AND m.tenant_id = g.tenant_id
    WHERE g.document_id = d.id
      AND g.tenant_id = d.tenant_id
      AND g.permission = 'edit'
      AND g.active = TRUE
      AND (g.expires_at_utc IS NULL OR CURRENT_TIMESTAMP < g.expires_at_utc)
      AND m.subject_id = :actor_id
      AND m.membership_role = 'maintainer'
      AND m.active = TRUE
      AND m.valid_from_utc <= CURRENT_TIMESTAMP
      AND (m.expires_at_utc IS NULL OR CURRENT_TIMESTAMP < m.expires_at_utc)
  )
RETURNING d.id, d.tenant_id, d.version;
```

If `UPDATE` returns 0 rows, **never report success**. This SQL expresses only one specific policy, and still depends on transaction isolation/locking if concurrent edge/role revocation must be guaranteed at commit time. If the document is `restricted`, enforce valid MFA at the required point; SQL cannot verify the session itself.

## 19. Graph caching and consistency upon permission revocation

ReBAC can require multiple graph queries. Caching improves latency, yet decisions can become wrong when memberships, hierarchy edges, or grants change.

| Cached data | Key should include | When must it be re-evaluated? |
| --- | --- | --- |
| Direct membership | Subject + tenant + source/revision | User added/removed from team, expired, disabled |
| Team hierarchy | Tenant + graph revision | `child_of` added/removed, team disabled |
| Effective team set | Subject + tenant + graph/member revisions | Membership or hierarchy changes |
| Document grants | Tenant + document + grant revision | Share/unshare, `read` changed to `edit` |
| `PERMIT` decision | Subject + action + object + tenant + context + policy/version | Any authorizing condition changes |

Never use keys containing only `teamName` or `subjectId`, as permissions can differ across tenants. Never cache `PERMIT` on D42 and apply it to D43, or use read permission to run edit.

### Business questions to answer

- Within how long must membership revocation take effect?
- When a grant has an expiry, can the cache TTL exceed that expiry?
- When changing hierarchy, are all decisions relying on the old subtree invalidated?
- If the PIP is unreachable and the cache is stale, does the system **refuse execution** or have a controlled emergency policy?
- When two grant sources exist, does revoking one source remove all effective access?

Particularly for `edit`, `share`, or `restricted` data access, consistency/freshness policies must be stricter than for low-sensitivity reads if business risk demands it.

## 20. Lists, bulk actions, GraphQL, files, and background jobs

A correct rule on `GET /documents/:id` is insufficient if other paths ignore team relationships.

### Lists and search

`GET /documents` must filter by **objects having a valid relationship path to the subject**, **before pagination, `totalCount` calculation, or statistics**. Filtering only by `tenantId` could expose D43 even when the user does not belong to `design` or lacks a corresponding read grant.

For large graph-based queries, you can use indexes/materialized relationship sets, yet must maintain policy consistency and freshness; never use an indefinitely cached old object list as authorization.

### Bulk actions

`POST /documents/bulk-comment` can contain objects from multiple teams, states, or tenants. A `PERMIT` for D43 **does not grant permission** to comment on D90. Check each item or use an equivalent policy predicate, and define `all-or-nothing` vs. partial success.

### GraphQL and nested relations

In GraphQL, a query can fetch a project, document list, and nested owners. Each resolver/resource must guard the exact relationships. Having project read access does not automatically grant reading `owner.email`, `internalNotes`, or document attachments.

### File attachments, exports, and signed URLs

If D42 is shared via a team, attachments may need parent read access plus dedicated download rights. Signed URLs must bind object/TTL; creating a URL while the user still held membership does not mean the URL should stay valid indefinitely after revocation.

### Background jobs

An export job created while the subject was still in the team but executed after membership expired must follow **authorize-at-use** or an approved time-bounded capability contract. An `authorized=true` payload in the queue does not replace worker-side checks when policy requires active permission at run time.

## 21. Auditing and tracing permission-granting relationship paths

When a request is permitted via ReBAC, logging "role=member" is insufficient to explain why the user could read D42. You need **the grant path**, relationship source, and policy version:

```json
{
  "event": "authorization.relationship_decision",
  "subjectId": "u17",
  "tenantId": "T1",
  "action": "document:read",
  "resourceId": "D42",
  "decision": "PERMIT",
  "reasonCode": "inherited-team-read",
  "relationshipPath": [
    "member_of:frontend",
    "child_of:engineering",
    "can_read:D42"
  ],
  "graphRevision": "gr-18",
  "policyVersion": "document-teams-v2"
}
```

This sample shows **semantics**, not a mandate to log the whole graph. For large graphs, record path IDs/snapshot references and store detailed audits in access-controlled storage. Never log tokens, MFA secrets, full member lists, document contents, or unnecessary PII.

When errors occur, distinguish:

| Case | Meaning | Logging and response |
| --- | --- | --- |
| No matching grant path | Evaluated successfully and unauthorized | `DENY`; e.g., `403`/`404` per API |
| Verified expired membership | No longer entitled | `DENY` |
| Team disabled | Relationship no longer usable | `DENY` |
| PIP timeout fetching hierarchy | Unable to reach full conclusion | Evaluation error/`INDETERMINATE`; do not execute |
| Graph cycle/malformed structure | Invalid policy data | Do not generate `PERMIT`; alert |
| Resource absent in tenant | No valid object in scope | Do not reveal cross-tenant object |
| Policy/version unavailable | No trusted evaluation | Fail-closed; audit operational error |

**`DENY` and evaluation errors mean different things** for investigation, even though the PEP blocks execution in both cases.

## 22. Team relationship test matrix

Combine policy unit tests, graph traversal tests, integration tests against membership/team/ACL sources, HTTP APIs, and fault injection.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| TR01 | Direct `member@design` reads doc with `design → read` grant | Can `PERMIT` when other guards pass |
| TR02 | User in another team without grant path | `DENY`, object not returned |
| TR03 | `frontend` member reads D42 via `engineering` | `PERMIT` if read inheritance enabled |
| TR04 | `frontend` member tries editing via `engineering → edit` | `DENY`: edit does not auto-inherit |
| TR05 | Direct `maintainer@design` edits draft D44 with edit grant, MFA | Can `PERMIT` |
| TR06 | Direct `member@design` (non-maintainer) edits D44 | `DENY` |
| TR07 | Direct maintainer has role yet document has no edit grant | `DENY` |
| TR08 | Edit grant exists yet document is published | `DENY` per object state |
| TR09 | Member comments on D43 while `in_review` with read+comment | `PERMIT` |
| TR10 | Member comments when D43 is archived/deleted | Do not execute |
| TR11 | T1 user changes ID to T2's D90 | No cross-tenant access |
| TR12 | Teams sharing name `design` in T1/T2 | Permissions of the two teams never merge |
| TR13 | `child_of` edge bridges two tenants | Do not publish/use edge |
| TR14 | Graph has cycle A→B→A | Validation rejects; traversal does not hang |
| TR15 | Graph too deep or too large | Do not auto-allow; explicit evaluation error |
| TR16 | Hierarchy edge disabled | Do not inherit across that edge |
| TR17 | Team disabled | Grant no access based on that team |
| TR18 | Membership `active=false` | Do not use binding |
| TR19 | Membership just expired | Do not use expired binding |
| TR20 | Read grant expired while cached | No stale `PERMIT` continues |
| TR21 | User locked while membership still active | Subject guardrail blocks |
| TR22 | Document restricted, MFA=false | Do not return content |
| TR23 | Client sends `isMember=true`, `canRead=true` | Never replaces trusted relation sources |
| TR24 | User granted via two teams, one team revoked | Re-check effective permissions from remaining team |
| TR25 | User added to child team with disallowed inheritance | Does not auto-escalate to maintainer/admin |
| TR26 | Adding child team to parent holding broad read grants | Review diff of newly entitled users |
| TR27 | User lacking `team:add-member` calls add-user API | `DENY`, membership unchanged |
| TR28 | User with `document:read` calls `share-with-team` | `DENY`, no grant created |
| TR29 | PIP times out loading graph | Evaluation error; do not execute |
| TR30 | PIP returns partial graph without flagging incomplete | Contract test catches; never accept snapshot silently |
| TR31 | List API mixes authorized/unauthorized documents | Only permitted objects; counts do not leak |
| TR32 | Bulk edit includes another team's document | Unauthorized item unmodified |
| TR33 | GraphQL nested unauthorized attachment | File/field not leaked |
| TR34 | Export job runs after membership revocation | Re-evaluates when required by policy |
| TR35 | Permission checked on stale document version | Precondition/consistency blocks wrong write |
| TR36 | Decision cache from `read` reused for `edit` | Never misused across actions |
| TR37 | Service account invokes grant change on user's behalf | Blocks confused deputy if actor lacks rights |
| TR38 | IdP-synced membership revoked in local app copy | Test catches sync re-granting permission |
| TR39 | Unexpected state/role/permission enum | Never falls back to `PERMIT` |
| TR40 | Audit shows `PERMIT` yet commit failed | Logs decision and result separately; never reports applied |

### Invariants to prove

```text
No valid final PERMIT
  => Protected action must not execute.

No policy-approved relationship path
  => Never issue PERMIT merely because user is in same tenant.

Team/Resource/Grant not in same verified tenant
  => Never use that relationship path to grant access.

Read/comment inheritance
  => Never implies edit/admin permissions.

Expired or disabled membership/grant
  => Never continues relying on stale caches outside policy.

PIP cannot supply a complete and trusted graph
  => Never grant access based on incomplete-data assumptions.
```

For write actions, **re-read the DB** after blocked tests to prove zero side effects. For list/export, inspect both metadata and actual artifacts. For team management APIs, verify graph changes and all affected effective permissions.

## 23. Practical exercise: Team relationships in project management

A project management SaaS has tenants `A` and `B`. Each tenant has teams `engineering`, `support`, and `finance`. Projects have `projectId`, `tenantId`, `status`, and `classification`; tasks belong to projects and have `assignedTeamId`, `createdBy`, `state`, and `version`.

Requirements:

1. `engineering` in tenant A can read tasks belonging to projects shared with that team.
2. `support` can comment on `open` tasks when granted `comment`.
3. Team maintainers can edit `draft` tasks granted edit access; cannot change tenant or project via payload.
4. `finance` reads only specifically shared budget reports, without automatically reading engineering source data.
5. `restricted` projects require MFA and approved ACLs/relationships; teams in tenant B cannot access A.
6. Child team `mobile` sits under `engineering`, yet **edit/admin permissions do not inherit** from parent teams.
7. Teams can be disabled, memberships/grants can expire, and projects can be archived while jobs are running.

**Practical tasks:**

1. Model the graph containing users, teams, team hierarchy, projects/tasks, and edge types.
2. Distinguish direct membership, effective membership, team role, and resource permission.
3. Write `canReadTask`, `canCommentTask`, and `canEditTask` expressions including tenant, state, and context.
4. Design membership/grant schemas with active status, valid intervals, and revisions; specify sources of truth.
5. Trace an inherited read path from `mobile → engineering` and explain why it does not grant edit.
6. Write a query or pseudocode checking the relationship path with cycle/depth and cross-tenant protection.
7. Design enforcement for `POST /teams/:id/members` and `POST /tasks/:id/share`, preventing self-granting.
8. Define a permission revocation strategy after changing parent teams and handling decision caches.
9. Specify commit-time conditions when a task transitions `draft → published` or a maintainer is revoked.
10. Write at least 12 tests covering cross-tenant edges, wrong-action grants, nested inheritance, cycles, PIP timeouts, lists/exports, and late-running jobs.

**Reference hints:** team membership is **one segment of a permission path**, not a license to access every object. A child-team maintainer is not automatically a parent-team maintainer. Permissions can be concluded only when resource, edges, and memberships share the same tenant scope, are active, and match the action; permissions on parents/projects must not spill down to children/tasks unless defined by policy.

## 24. Team relationship design checklist

- [ ] Teams and memberships have clear IDs, tenant scopes, states, owners, and revisions.
- [ ] `member_of`, `maintainer_of`, `child_of`, `can_read`, and `can_edit` have distinct semantics.
- [ ] Policy accepts only **declared relationship path types**, never chaining edges arbitrarily.
- [ ] Direct and inherited memberships are separated; higher roles do not inherit automatically.
- [ ] Subject, team, hierarchy edge, grant, and resource are verified in the same tenant.
- [ ] Tenant selection is server-verified, not a trusted header/body claim.
- [ ] Team role/membership alone is insufficient without an exact object/action grant.
- [ ] `default deny`, global guards, and explicit deny (if any) are enforced properly.
- [ ] Relationship paths carry expirations, active status, provenance, and appropriate cache lifetimes.
- [ ] Cycles, excessive depth, anomalous graphs, and missing data are detected and handled safely.
- [ ] Adding members, changing parents, sharing, and modifying grants require dedicated authorization/approvals.
- [ ] Server-side PEPs protect REST/GraphQL/lists/bulk/exports/attachments/jobs and internal services.
- [ ] Write actions use commit-time conditions covering TOCTOU if memberships/grants change.
- [ ] On revocation, check effective permissions across **all** remaining grant sources.
- [ ] Cache keys/TTLs/invalidation reflect subject, tenant, object, action, and relation/policy revisions.
- [ ] Audits sufficiently explain relationship paths and versions without leaking sensitive data.
- [ ] Test suite includes happy paths, `DENY`, cross-tenant, PIP errors, stale caches, and side effects.

## 25. Key takeaways

**A team relationship is a relationship among subjects, groups, and resources used to derive permissions in ReBAC.** The core idea is not "same team equals allowed", but **"an exact, policy-approved relationship path exists for the right action and tenant scope, and remains active"**, while subject, resource state, and context all satisfy policy. Separating direct/inherited membership, bounding privileges through nested teams, managing grants and versions, protecting relationship-mutation APIs, auditing permission paths, and controlling TOCTOU/caches are essential for safe ReBAC operation. **The PEP executes only when the PDP issues a valid final Permit from trusted data; without evidence, grant no access.**
