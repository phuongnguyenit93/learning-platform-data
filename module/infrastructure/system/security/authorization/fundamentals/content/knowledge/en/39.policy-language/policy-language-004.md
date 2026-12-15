# Resource Matcher: Matching Resources in an Authorization Policy Language

When writing a rule like "editors may edit documents in their own project," the hard part is not only checking the `editor` role. The system must determine **"which document?"**, which **tenant, project, and resource scope** the document belongs to, and then match it accurately against the selector described by the policy. A flawed matcher can let users read another tenant's documents, edit out-of-scope objects, or inherit permissions from an unrelated folder.

A **resource matcher** is the component that evaluates whether **a verified resource** belongs to the resource set targeted by a policy rule. A match result is an input condition to the authorization decision, **not an access grant by itself**.

This lesson belongs to the **Policy language** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Learners apply the **subject – action – resource – context** model, distinguish authentication from authorization, combine RBAC/ABAC, object-level permissions, and tenants, enforce on the server, audit, and test bypass paths such as IDOR/BOLA.

## 1. The Problem: A Rule Can "Match" the Wrong Resource

A document management system contains the following data:

| Resource | Tenant | Project | Owner | Status |
|---|---|---|---|---|
| `doc-101` | `tenant-A` | `project-8` | Alice | draft |
| `doc-102` | `tenant-A` | `project-9` | Bob | draft |
| `doc-103` | `tenant-B` | `project-8` | Charlie | draft |

The policy needs to allow editors of `project-8` in `tenant-A` to edit drafts they own. If the matcher only compares:

~~~typescript
// Wrong: projectId may collide across tenants.
return resource.projectId === "project-8";
~~~

then `doc-103` in tenant B also appears to match. If the matcher relies solely on the URL `/tenants/tenant-A/documents/doc-103`, a resource actually belonging to B could be misassigned to scope A. If the matcher treats any string prefixed with `/projects/8` as project 8, it can mistakenly match `/projects/80`.

These errors occur **even before evaluating roles**. Even if the system checks `editor`, matching the wrong resource set means enforcing the wrong permission boundary.

Three questions must be kept separate:

1. **Resource resolution:** which resource *in actual data* does the request refer to?
2. **Resource matching:** does that resource belong to the set targeted by the rule?
3. **Authorization decision:** is the subject authorized to perform the action on the matched resource under full RBAC/ABAC/context?

## 2. Contract of a Resource Matcher

A simple model:

~~~text
match(selector, trustedResource, trustedContext) -> true | false

authorize(subject, action, trustedResource, trustedContext, policies)
    -> ALLOW | DENY
~~~

`selector` describes the target resource set of a rule (e.g., "documents directly under project-8 in tenant-A"). `trustedResource` is a descriptor **fetched by the server from an authoritative source**. `trustedContext` holds the verified tenant and context attributes.

### Components of a Descriptor

| Field | Example | Source |
|---|---|---|
| `type` | `document` | Entity type from domain/repository |
| `id` | `doc-101` | Canonical ID from the record |
| `tenantId` | `tenant-A` | Foreign key / ownership constraint in DB |
| `projectId` | `project-8` | Relationship from record, tenant-checked |
| `ownerId` | `user-Alice` | Owner column or ACL relationship |
| `status` | `draft` | Current status |
| `classification` | `internal` | Governed ABAC attribute |
| `version` | `9` | Data version to detect changes |

**Client-supplied IDs are only lookup inputs**, not trusted descriptors. Clients must not self-assert `tenantId`, `ownerId`, `projectId`, or `classification` and make the matcher trust those values.

A solid resource matcher should have:

- **Determinism:** the same normalized selector, descriptor, and context produce the same result.
- **Explicit scope:** accurately matches tenant, type, and resource relationships.
- **No default grant:** missing fields, invalid values, or unsupported selectors → no match / deny.
- **No side effects:** the matcher does not mutate roles or read unauthorized resources just to guess results.
- **Testability:** each selector kind has positive/negative test cases, including cross-tenant objects.
- **Explainability:** includes `matcherId`/rule version to audit decisions without leaking sensitive info to clients.

## 3. Common Selector Types

| Matcher Type | Meaning | Example | Mandatory Conditions |
|---|---|---|---|
| **Exact** | One specific resource | `document:doc-101` | Type, ID, and tenant must all match |
| **Type-wide** | All resources of a type in a valid scope | Tenant A's documents | Tenant and object-level permissions still evaluated |
| **Project scope** | Documents belonging to a specific project | `tenant-A / project-8 / documents` | Project–tenant relationship verified |
| **Hierarchy/subtree** | Resources under a parent node | Files in folder-7 and descendants | Ancestry relationship verified; never use string prefixes |
| **Attribute selector** | Resource set satisfying ABAC attribute | `classification=internal` | Attributes fetched from trusted sources |
| **Owner selector** | Resources owned by a subject | `ownerId=actorId` | Both actor and owner verified |
| **ACL relation** | Direct sharing or via group | User belongs to granted group | Relationship and group status must still be active |

A single policy rule can use multiple matchers together. For instance, `project-8` matches only documents in tenant A, while the `document.update` action condition requires the document to still be in draft state and the user to be the owner.

**Resource match does not replace subject match and action match.** A rule matching the right document but with the wrong action or an unprivileged user must still return DENY.

## 4. Designing a Selector Language with Clear Semantics

Suppose we define an illustrative JSON-based DSL. This is **syntax designed for this lesson**, not built-in syntax of Rego, Cedar, or a specific engine:

~~~json
{
  "ruleId": "edit-own-project-draft",
  "effect": "ALLOW",
  "subjects": {
    "tenantRole": "editor",
    "membershipStatus": "active"
  },
  "actions": ["document.update"],
  "resource": {
    "selectorKind": "projectDocuments",
    "tenantId": "$verifiedTenantId",
    "projectId": "project-8"
  },
  "conditions": {
    "ownerIsActor": true,
    "statusEquals": "draft"
  }
}
~~~

The string `$verifiedTenantId` is a variable **resolved by the engine from trusted context**, not content an HTTP client can inject to switch tenants. The engine must validate schemas, enum types, variable names, and resolution sources before evaluation.

A DSL must clearly specify:

1. **ID format:** canonical IDs or aliases, and how case sensitivity is handled?
2. **Scope meaning:** does a project selector include only direct documents or also sub-projects?
3. **Wildcard breadth:** does `*` match one segment or multiple levels? Can it ever match all tenants?
4. **Condition combination:** are conditions ANDed or ORed?
5. **Conflict handling:** does DENY override ALLOW? Which rules are evaluated?
6. **Missing attributes:** no match, evaluation error, or deny? Never guess allow.
7. **Data provenance:** which attributes come from the database, the session, or the policy?
8. **Versioning:** how do policy and resource changes affect cached decisions?

These parameters must be documented and tested. "Looks like a glob" is not enough to be a security definition.

### Specific Scope and Wildcards

The examples below illustrate selectors only:

~~~text
tenant-A/document/doc-101             # One specific document
tenant-A/project/project-8/document/* # Documents directly under project 8
tenant-A/folder/folder-7/**           # Resources at all levels under folder 7
*/document/*                          # Very broad: should not be permitted by default
~~~

If a design uses this syntax, specify that `*` matches **one segment** and `**` matches **multiple segments**, while requiring the tenant to still be verified at an outer layer. Never apply such patterns directly to raw URLs using ad-hoc regexes. Wildcards may be valid internally, but **must not implicitly create cross-tenant rights**; system-wide access needs dedicated policies that are reviewed and audited.

## 5. Never Use URL Strings as the Source of Truth for Resources

An API endpoint:

~~~http
GET /tenants/tenant-A/projects/project-8/documents/doc-101
~~~

might be parsed by the router into `requestedTenantId`, `requestedProjectId`, and `requestedDocumentId`. However, **the database itself** must confirm:

- Which tenant does `doc-101` actually belong to?
- Does it belong to `project-8`?
- Does `project-8` belong to tenant A?
- Was the record moved or deleted since the previous request?

Unsafe approach:

~~~typescript
// Wrong: uses request-claimed attributes directly as the descriptor.
const resource = {
  id: request.params.documentId,
  tenantId: request.params.tenantId,
  projectId: request.params.projectId
};
if (matchResource(selector, resource)) return readRawDocument();
~~~

Appropriate approach:

1. Take ID/path from the request as **query input** and validate its format.
2. Authenticate the principal and tenant context.
3. Resolve the resource via a **tenant-scoped** repository, verifying project/parent relationships.
4. Return the canonical descriptor from the database or `null`.
5. The matcher evaluates that descriptor within the verified context.
6. The PEP checks role, action, owner/ACL/ABAC; only then does it return data or execute.
7. When writing data, verify tenant/owner/version in the update statement to prevent TOCTOU.

For private resources, the resolver may intentionally avoid distinguishing "does not exist" from "not visible"; the API returns 404 for both under a concealment policy. **Do not run an extra unscoped query just to return a more specific error message**, as that query or its logs could leak the object's existence.

## 6. Canonicalization: Avoiding Mismatches from Different Representations

Resources may be referenced by UUID, integer ID, slug, URL path, or alias. Two strings that look similar are not necessarily the same object; two different strings may also resolve to the same resource.

Cases to handle:

| Input / Situation | Risk | Mitigation |
|---|---|---|
| `/projects/8` and `/projects/80` | Using `startsWith` causes false matches | Compare by segment or relational ID |
| `/folder/a/../b` | Path traversal shifts scope | Canonicalize first; reject invalid paths |
| `%2F` or double-encoded slash | Router and authorization interpret differently | Decode once per convention; reject ambiguous encodings |
| Uppercase/lowercase in slugs | Matching layer differs from query layer | Canonical IDs; define consistent case rules |
| Unicode normalization | Two visually identical representations | Normalize names if used; avoid names as IDs when possible |
| IDs with leading zeros | Does `007` differ from `7` at some layer? | Define canonical type and form |
| Tenant slug changed or reused | Alias points to different object over time | Use immutable tenant IDs from the database |
| Paths with inconsistent separators | Path matcher allows what storage interprets differently | Shared parser and schema; no ad-hoc path concatenation |

**Do not build an overly aggressive "normalize every string" pass.** Canonicalization must match the semantics of the router, storage, and domain. For example, filenames may be case-sensitive in one system and case-insensitive in another; blindly lowercasing can create new collisions.

Best practice: use **opaque, immutable IDs typed and bound to tenants**, retrieving authoritative relationships from the database. When path matchers must be supported, parse into normalized segments, validate syntax, and match segment-by-segment rather than by string prefix.

## 7. TypeScript Example: Separating the Matcher from the Authorization Decision

The following example models three selector types: a specific document, all documents in a tenant, and documents **directly** belonging to a project in a tenant. There is no glob parser and no guessing hierarchy via name strings. This illustrative code can serve as a domain contract, while database resolution and authentication steps must still be implemented separately.

~~~typescript
type ResourceType = "document" | "project";

type TrustedResource = {
  type: ResourceType;
  id: string;
  tenantId: string;
  projectId: string | null;
  ownerId: string | null;
  status: "draft" | "published" | "archived";
};

type VerifiedContext = {
  tenantId: string; // Verified by server from membership/authorization
};

type ResourceSelector =
  | {
      kind: "exact";
      tenantId: string;
      resourceType: ResourceType;
      resourceId: string;
    }
  | {
      kind: "tenantDocuments";
      tenantId: string;
    }
  | {
      kind: "projectDocuments";
      tenantId: string;
      projectId: string;
    };

function matchResource(
  selector: ResourceSelector,
  resource: TrustedResource,
  context: VerifiedContext
): boolean {
  // Any tenant mismatch results in no match.
  if (selector.tenantId !== context.tenantId) return false;
  if (resource.tenantId !== context.tenantId) return false;

  switch (selector.kind) {
    case "exact":
      return resource.type === selector.resourceType &&
             resource.id === selector.resourceId;

    case "tenantDocuments":
      return resource.type === "document";

    case "projectDocuments":
      return resource.type === "document" &&
             resource.projectId === selector.projectId;

    default: {
      // If a new selector is unimplemented, never ALLOW.
      const exhaustive: never = selector;
      return false;
    }
  }
}
~~~

Notable points:

- Every branch uses the **verified tenant**. A selector containing `tenantId` is validated policy configuration data, never taken directly from clients.
- `exact` requires both type and ID; the same ID string across different resource types is not treated as the same.
- `projectDocuments` matches documents whose `projectId` is confirmed by the database; it does **not** implicitly include sub-projects.
- The matcher returns only a boolean; it does not grant permission to an actor on its own. If `resource` is forged by a client, the function could still return true, so trusted inputs are an architectural requirement.
- Unknown fields / unsupported selectors must fail to match or be rejected by a validator before saving policies.

### Combining RBAC/ABAC and DENY Precedence

Suppose we have structurally validated policy rules:

~~~typescript
type Membership = {
  tenantId: string;
  userId: string;
  status: "active" | "suspended";
  role: "reader" | "editor" | "admin";
};

type Subject = { userId: string }; // From authenticated session

type Action = "document.read" | "document.update";

type Rule = {
  id: string;
  effect: "ALLOW" | "DENY";
  action: Action;
  selector: ResourceSelector;
  condition: (ctx: {
    subject: Subject;
    membership: Membership;
    resource: TrustedResource;
  }) => boolean;
};

function decide(
  subject: Subject,
  action: Action,
  resource: TrustedResource,
  context: VerifiedContext,
  membership: Membership | null,
  rules: readonly Rule[]
): "ALLOW" | "DENY" {
  if (!membership ||
      membership.status !== "active" ||
      membership.userId !== subject.userId ||
      membership.tenantId !== context.tenantId ||
      resource.tenantId !== context.tenantId) {
    return "DENY";
  }

  let hasAllow = false;

  for (const rule of rules) {
    if (rule.action !== action) continue;
    if (!matchResource(rule.selector, resource, context)) continue;

    const applicable = rule.condition({
      subject, membership, resource
    });
    if (!applicable) continue;

    if (rule.effect === "DENY") return "DENY";
    if (rule.effect === "ALLOW") hasAllow = true;
  }

  return hasAllow ? "ALLOW" : "DENY";
}
~~~

This is an **illustrative combining convention: DENY-overrides, default DENY**. If a DENY rule's condition holds, it overrides ALLOW rules; lacking a valid ALLOW also returns DENY. Rules also require a schema/registry protected against unauthorized modification and review of permission-expanding changes.

Example policy:

~~~typescript
const rules: Rule[] = [
  {
    id: "deny-archived-update",
    effect: "DENY",
    action: "document.update",
    selector: { kind: "tenantDocuments", tenantId: "tenant-A" },
    condition: ({ resource }) => resource.status === "archived"
  },
  {
    id: "allow-own-project-draft",
    effect: "ALLOW",
    action: "document.update",
    selector: {
      kind: "projectDocuments",
      tenantId: "tenant-A",
      projectId: "project-8"
    },
    condition: ({ subject, membership, resource }) =>
      membership.role === "editor" &&
      resource.ownerId === subject.userId &&
      resource.status === "draft"
  },
  {
    id: "allow-admin-read",
    effect: "ALLOW",
    action: "document.read",
    selector: { kind: "tenantDocuments", tenantId: "tenant-A" },
    condition: ({ membership, resource }) =>
      membership.role === "admin" &&
      resource.status !== "archived"
  }
];
~~~

If editor Alice accesses `doc-101` (draft, project-8, owner Alice, tenant A), the rule allows the update. `doc-102` in project-9 **does not match**. `doc-103` in tenant B **does not match**. An archived document will be denied on update even if a broader ALLOW rule is accidentally added later.

Note: the illustrative rule for `allow-admin-read` does not imply editors can read or documents can be published. Never infer functionality absent from the policy; real products must define complete actions and corresponding fixtures.

## 8. Matchers with Hierarchical Resources and Inherited Permissions

Real-world resources can form a tree:

~~~text
Tenant A
└── Project 8
    ├── Folder 7
    │   ├── Document 101
    │   └── Folder 9
    │       └── Document 108
    └── Folder 20
        └── Document 110
~~~

If a policy grants read access to the entire **subtree of Folder 7**, it must match `Document 101`, `Folder 9`, and `Document 108`, but not `Document 110`.

Different semantics:

| Selector | What Matches? | What Does Not Match? |
|---|---|---|
| `exact(folder-7)` | Folder-7 itself | Does not automatically match documents inside |
| `children(folder-7)` | Direct child nodes | Grandchild-level nodes |
| `descendants(folder-7)` | All valid descendants | Folder-7 itself, unless additionally specified |
| `subtree(folder-7)` | Folder-7 and descendants | Nodes outside that branch |
| `projectDocuments(project-8)` | Documents directly under project-8 per example definition | Does not implicitly match sub-folders unless specified |

**Do not rely on a `/folder/7` prefix** to guess ancestry relationships. Use an adjacency/closure table or tenant-scoped relational query. If tables `folders(id, tenant_id, parent_id)` and `documents(folder_id, tenant_id)` exist, enforce same-tenant parent–child constraints right in the database whenever possible.

Example using a closure table:

~~~sql
SELECT 1
FROM folder_closure AS c
JOIN documents AS d
  ON d.folder_id = c.descendant_folder_id
 AND d.tenant_id = c.tenant_id
WHERE c.tenant_id = $1
  AND c.ancestor_folder_id = $2
  AND d.id = $3
  AND d.deleted_at IS NULL
LIMIT 1;
~~~

This assumes `folder_closure` stores only valid ancestor/descendant relationships with foreign keys and tenant constraints. For DAGs with multiple parents or aliases, semantics must be explicitly defined: a node under multiple branches could receive permissions from several sources, complicating DENY/ALLOW rules and revocation.

When moving a document or folder to another branch, **inherited permissions can change**. Update relationships and invalidate caches; never use a stale ancestry snapshot to grant access after a move.

## 9. Attribute-Based Matching Must Not Lose Tenant Boundaries

An ABAC policy might say: "`compliance-reviewer` can read `classification=internal` documents within their assigned scope." An attribute matcher:

~~~text
resource.type == "document"
AND resource.classification == "internal"
~~~

describes only the data type/label and **does not guarantee tenant isolation**. It must be combined with:

~~~text
resource.tenantId == verifiedTenantId
AND membership(verifiedTenantId, actor).status == "active"
AND action == "document.read"
AND actorHasPermission("document.read", resource, context)
~~~

Alongside classification, there are owner, region, retention state, security labels, and allowed groups. ABAC attributes are only meaningful if sourced reliably and kept up to date.

**Avoid ABAC "shortcuts":** if a policy states `department == "finance"`, never pull `department` from query `?department=finance`. Likewise, never accept client-set `resource.ownerId=me`, `isPublic=true`, or `tenantId` to satisfy a matcher.

## 10. Query Pushdown: Never Filter After Exporting Data

A rule with a project/tenant selector might apply over thousands of records. Loading all documents and running `matchResource` in a loop at the API risks:

- Loading unauthorized data into memory/caches/logs before filtering.
- Paginating prior to filtering, leaking record counts or returning incomplete pages.
- Search/count/export using different logic from get-by-id.
- Poor performance and bypass paths across multiple services.

The solution is pushing matcher conditions down into an **equivalent query scope** at the repository, constrained by tenant/member/action:

~~~sql
SELECT d.id, d.title, d.status, d.owner_id
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.tenant_id = $2
  AND d.project_id = $3
  AND d.deleted_at IS NULL
  AND (
    (m.role = 'admin' AND d.status <> 'archived')
    OR (m.role = 'editor' AND d.owner_id = m.user_id)
  )
ORDER BY d.id
LIMIT $4;
~~~

This is an **example of a list-read query for a specific illustrative policy**; role/status conditions must stay synchronized with the actual read policy before use. It is **not** an exact translation of the `document.update` rule above. Never silently use a read query as proof of update authorization.

For complex policies, maintain consistency between PDP and SQL predicates (policy-to-query, row-level security, or repository methods tested for equivalence). If equivalence cannot be proved, restrict query capabilities or design APIs to access only pre-verified resource sets rather than pulling unauthorized rows out of the database.

**Counts and exports must share the same tenant/resource scope.** If a user can see 10 documents but the API returns the tenant's total=500, the count leaks information. With cursor pagination, ordering and cursors must operate strictly over the authorized result set.

## 11. Caching and Validity Window of Resource Matches

A matcher can be called very frequently; results like `match(project-8, doc-101)=true` are tempting to cache. However, their truth depends on relationships:

- The document is moved to project-9.
- The project moves tenants or is deactivated.
- A folder changes parent; inherited permissions change.
- The actor's ACL/role or policy definition changes.
- The resource becomes archived and is no longer eligible.
- The user's tenant membership is revoked.

A **matcher cache** caches only "resource belongs to this resource set," whereas a **decision cache** also depends on subject/action/context. The two must be kept distinct and invalidated according to the data affecting each.

| Cache Entry | Scope to Bind | Risk if Stale |
|---|---|---|
| `resourceId → tenant/project/parent` | Resource version, tenant/ancestry revision | Matches wrong tenant or project after a move |
| `selector + resource → bool` | Selector version + resource relationship version | Wrong matching when policy or resource changes |
| `subject + action + resource → ALLOW` | Membership/role/policy/resource/context versions | Continues granting access after revocation |
| Project-scoped search/list | Tenant, principal/permission scope, filter, revision | Leaks another user's records or counts |

Never rely on TTL as a guarantee of **immediate** revocation. If a high-risk action requires up-to-date authorization, re-evaluate on the server at commit time with proper database constraints. If tenant/attributes/policy cannot be verified due to cache or PIP failure, **fail closed**.

## 12. Reasons, Auditing, and HTTP Codes When Selectors Do Not Match

Clients should not learn that another tenant's document exists merely because a matcher failed to match. An API may use:

- **401** when valid authentication credentials are missing, with an appropriate authentication challenge.
- **403** when the caller is authenticated but lacks functional/action permissions.
- **404** when the resource is not visible or does not exist and existence should be concealed.

Do not equate `matcher=false` with `TENANT_MISMATCH`: a scoped query returning zero rows might mean the ID does not exist, the object is not in that project, permission is missing, or it was deleted. Record a neutral code like `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` when the exact cause is undetermined.

An access-controlled decision/audit event may contain:

~~~json
{
  "eventType": "authorization.decision",
  "decisionId": "dec_6102",
  "requestId": "req_718",
  "subjectId": "user-Alice",
  "verifiedTenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceReference": "doc-102",
  "matcherId": "project-documents-v2",
  "policyVersion": "2026.11.28.1",
  "effect": "DENY",
  "reasonCode": "RESOURCE_OUT_OF_SCOPE",
  "httpStatus": 404
}
~~~

Record `RESOURCE_OUT_OF_SCOPE` only when there is reliable evidence for that conclusion, and restrict audit read access. `resourceReference` may need masking or tokenization; never put raw tokens, passwords, cookies, OTPs, policy secrets, or responses containing private data into logs.

If the matcher or PIP fails, distinguish **evaluation error** from a normal policy deny; both must block access, but they should not misreport the cause. Audit policy/matcher versions to investigate issues after rollouts.

## 13. Resource Matcher Test Matrix

Prepare at least two tenants, projects with identical IDs in each tenant, documents across multiple projects, different owners, and two folders with easily confused paths. Test matchers alongside the **PEP and repository**; unit testing a boolean function alone is insufficient to catch API leaks.

| Case | Resource Match | Expected Decision / Outcome |
|---|---|---|
| `doc-101` in tenant A, project-8, selector A/project-8 | **true** | ALLOW only if RBAC/ABAC/action also pass |
| `doc-102` in project-9, selector A/project-8 | **false** | DENY |
| `doc-103` in tenant B with `projectId=project-8` | **false** | Do not return B's data |
| Same ID string, different resource type | **false** for exact selector | Do not confuse document with project |
| Actor lacks active membership in tenant A | Matcher might match resource A | Decision remains DENY |
| Actor is reader, action `document.update` | Might match selector | Decision DENY due to role/action |
| Editor A edits own draft in project-8 | **true** | ALLOW per example policy |
| Editor A edits someone else's draft in project-8 | **true** | DENY due to owner |
| Admin A updates archived document despite broad ALLOW rule | Might match selector | DENY per restrictive rule if applicable |
| Exact selector missing tenant or type | Invalid | Reject policy/schema or fail closed |
| Path `/projects/8` vs `/projects/80` | **false** | Do not use string prefix |
| Path contains `..`, encoded slash, or duplicate separator | Validated/canonicalized per convention | Does not widen scope unintentionally |
| Tenant alias/slug changes while canonical ID stays same | Based on canonical ID | No cross-tenant data mixing |
| Document moved to another project after first read | Matcher must update | Stale cache does not mis-authorize |
| Folder 7 has grandchild Folder 9 containing doc-108 | True for subtree, false for direct-child | Correct hierarchy semantics |
| Folder in another tenant with same name/path | No match | No cross-tenant permission inheritance |
| Count/search query in project-8 | N/A, needs equivalent predicate | Counts/returns only in-scope records |
| PDP/matcher receives client-forged resource descriptor | Input blocked or untrusted | No bypass via fake owner/tenant |
| PIP fails, missing tenant or parent info | Cannot evaluate safely | Fail closed |
| Both DENY and ALLOW rules apply to resource | Both selectors may match | DENY per configured combining policy |
| Rule with non-matching action | Resource match may be true | Does not grant a different action |
| Cache warmed by admin, then reader requests private resource | Possibly same ID | Authorization not bypassed on cache hit |
| API returns 404 for out-of-scope resource | Resource not visible | Does not leak existence/tenant via body, count, or public logs |

### Advanced Testing

1. **Property-based:** invariant "never ALLOW if `resource.tenantId != verifiedTenantId`," even with strange ID values.
2. **Mutation tests:** temporarily drop a tenant, type, owner, or status condition; the test suite must catch the widened rule.
3. **Differential tests:** compare in-memory policy evaluation decisions against SQL query scopes on the same fixtures.
4. **Fuzz matcher/path:** encoded slashes, Unicode, separators, long strings, complex wildcards, missing fields, ambiguous IDs.
5. **Concurrency:** change project/parent/owner while a request is in flight; verify versioning and DB write predicates.
6. **Cross-entrypoint:** REST, GraphQL, download/export/search, and background jobs all apply matching scope boundaries.
7. **Cache/invalidation:** change ACL, membership, parent folder, policy version; no stale ALLOW remains.
8. **Logs/audits:** events are sufficient for investigation without revealing other tenants' resource details to end users.

## 14. Implementation Checklist

- [ ] Separate **resource resolution**, **matching**, **authorization decision**, and **enforcement** into clear responsibilities.
- [ ] Resource descriptors are fetched by the server from authoritative data, not arbitrary client body/header values.
- [ ] Every selector has a type and tenant scope or is wrapped in a policy with mandatory tenant guards.
- [ ] Canonical IDs, parent/project relations, and wildcard matching are explicitly specified and tested.
- [ ] Non-matching matchers or missing attributes fail closed; no system-wide wildcards outside dedicated policies.
- [ ] Policies combine matchers with **subject, action, RBAC, ABAC, owner/ACL, and context** before ALLOW.
- [ ] List/search/count/export queries and mutations preserve equivalent resource boundaries.
- [ ] Hierarchical data and inherited permissions rely on true DB relationships; caches are invalidated when moving resources.
- [ ] Policy/matcher versioning, access-controlled audits, and error codes that do not leak resource existence are in place.
- [ ] Test cross-tenant, exact match, prefix collision, wildcards, concurrency, caching, and live APIs.

### Self-Check

1. Why is "resource matcher returns true" insufficient to conclude a user has `document.update` permission?
2. How could selector `project-8` accidentally match tenant B's resources if a tenant guard is missing?
3. Why is checking `startsWith("/projects/8")` unsafe, and what should be used instead?
4. If a folder is moved to another parent, what data or caches must a subtree-based resource matcher update?
5. When a policy has both an ALLOW and a DENY matching, what must the system do and where is that defined?
6. Why should `ownerId`, `classification`, or `tenantId` never be taken from the request body and passed to the matcher?
7. Is a tenant-scoped search query without owner/ACL conditions safe for private documents?
8. When a scoped query returns 0 rows, can we conclude for certain that the resource exists in another tenant?
9. Which cases should be tested to prove that the resource matcher and SQL predicate enforce the same policy?

**Key takeaway:** A resource matcher defines **which resources fall within a rule's scope**. Safe matching must rely on **verified IDs, types, tenants, relationships, and attributes**, never URLs or client-claimed values. Matchers must be combined with subject–action–context checks, default deny, server-side enforcement, and end-to-end testing across policy, database, cache, and audit.
