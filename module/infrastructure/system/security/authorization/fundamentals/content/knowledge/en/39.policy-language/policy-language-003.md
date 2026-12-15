# Subject Matcher: Identifying Matching Subjects in an Authorization Policy Language

## 1. What Problem Does a Subject Matcher Solve?

In an authorization system, a policy typically answers the question: **which subject** (`subject`) may perform **which action** (`action`) on **which resource** (`resource`) under **which context** (`context`)? The part of a policy language used to describe or evaluate **which subjects match a rule** is called a *subject matcher*.

For example, a document management application has these rules:

- Owners can read their own documents in the current tenant.
- Users with the `viewer` role in a tenant can read `INTERNAL` documents belonging to that tenant.
- The `report-worker` service account may only generate reports via its assigned action.
- Users outside a tenant cannot use roles from another tenant to access resources.

A subject matcher is the building block for expressing conditions such as **`subject.id == resource.owner_id`**, **`subject has role viewer in tenant T`**, or **`subject.type == service`**. It can be combined with action matchers, resource matchers, and ABAC conditions to produce the final decision.

**Important:** a subject matcher must only be evaluated over verified identities and attributes. A validly authenticated token or session only tells the system who the subject is; *being authenticated* **is not synonymous with being authorized**. If the subject matcher matches but the action, resource, tenant, or context is invalid, the authorization result must still be `DENY`.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, subject matchers help express **RBAC**, **ABAC**, per-object permissions, and **tenant** boundaries simultaneously, while clarifying where decisions are enforced on the server side.

## 2. Distinguishing Identity, Subject, and Match Conditions

Typical processing pipeline:

```mermaid
flowchart TD
  A[Request from user or service] --> B[Authentication: verify credential]
  B --> C[Verified principal + active tenant]
  C --> D[Authorization: construct subject/action/resource/context]
  D --> E[Policy subject matcher]
  E --> F{Subject matches?}
  F -->|No| G[Do not apply this granting rule]
  F -->|Yes| H[Check action, resource, tenant, context]
  H --> I{All conditions met?}
  I -->|Yes| J[ALLOW per active policy set]
  I -->|No| K[DENY if no other valid rule permits]
  G --> K
  J --> L[PEP proceeds, enforces at data layer]
  K --> M[PEP blocks operation]
```

In a multi-rule system, **a non-matching matcher** usually means *that rule does not apply* (`NOT_APPLICABLE`), not necessarily that the whole policy returns `DENY`: another rule might allow it. However, if after combining all rules there is no valid `ALLOW`, **default deny** must apply. If the engine cannot evaluate due to missing data or errors, it must handle `ERROR`/`INDETERMINATE` *fail closed*, never converting it into `ALLOW`.

### Which Subject Data Is Trustworthy?

A subject object used in evaluation might look like:

```json
{
  "id": "user-104",
  "type": "user",
  "issuer": "https://id.example.test/",
  "active_tenant_id": "tenant-A",
  "roles_in_active_tenant": ["viewer"],
  "groups_in_active_tenant": ["project-17-reviewers"],
  "attributes": {
    "employment_status": "ACTIVE",
    "department": "finance"
  },
  "entitlement_version": 24
}
```

This is an **illustrative snapshot** built from authentication results, membership data, and entitlements verified by the server/authorization service. Do not trust `id`, `roles`, `groups`, `active_tenant_id`, or `department` fields self-sent by the client in a JSON body or arbitrary headers. Freshness checks for groups/roles and session validity may be needed when permissions are revoked.

`subject.id` must be interpreted within an appropriate **identity namespace**. With multiple IdPs, a `(issuer, subject_id)` pair can be safer than a bare short ID: two independent issuers might both issue `user-104`. **Users** and **service accounts** should also be kept distinct even with identical ID strings, avoiding accidental grants to the wrong principal type.

## 3. Basic Subject Matcher Patterns

There is no single mandatory syntax across all policy languages. The examples below describe **conceptual operators**, not standard syntax for a specific policy engine.

| Matcher | Example | Meaning and Pitfalls to Avoid |
|---|---|---|
| **Exact subject** | `subject.id == "user-104"` | Matches one specific identity; also check `issuer` and `type` when multiple identity sources exist. |
| **Subject type** | `subject.type == "service"` | Distinguishes user, service, or other actors. Matching type alone does not authorize an action. |
| **Role membership (RBAC)** | `subject.roles.contains("viewer")` | Role must belong to the **right tenant/scope** and remain active. |
| **Group membership** | `subject.groups.contains("project-17-reviewers")` | Groups may be nested/inherited; requires rules for resolution and membership updates. |
| **Attribute predicate (ABAC)** | `subject.employment_status == "ACTIVE"` | Attributes from trusted sources; handle missing/unknown strictly. |
| **Object relation** | `subject.id == resource.owner_id` | Depends on resource metadata; check data provenance and freshness at use time. |
| **Tenant membership** | `subject.active_tenant_id == resource.tenant_id` | Protects tenant boundaries; never treat client-supplied tenant as truth. |
| **Allowlist** | `subject.id in trusted_subject_ids` | Suitable only when the list is securely managed; revocation must refresh the data. |
| **Combined conditions** | `allOf(type=user, role=editor)` | A rule often needs multiple attributes; define `allOf`/`anyOf` explicitly. |
| **Delegation/acting on behalf of** | `actor is authorized to act for subject` | Must prove delegation relationship, scope, and expiry; do not simply swap `subject.id`. |

### Exact Match, Sets, and Patterns

Matching subject IDs should rely on **canonical identifiers**, not display emails, usernames, or partial strings. For instance, `id.startsWith("admin")` could unintentionally match `administrator-backup` or a user-chosen ID. Regexes/wildcards, if supported, must be bounded, checked for performance, and reserved for clear needs; never let a policy interpret arbitrary inputs as executable code.

When targeting multiple subjects, **well-governed roles, groups, or relationships** are usually preferred over hard-coded ID lists. With `anyOf`, only one branch needs to match; with `allOf`, all must match. A misplaced `not` can turn an exclusion condition into a broad grant, especially when an attribute is missing or `null`.

## 4. Representation Example in an Illustrative Policy Language

Suppose a system designs a custom DSL with `subject_match`, `action_match`, `resource_match`, and `conditions`. **This is illustrative syntax defined for this lesson** and should not be copied and assumed to run directly on Cedar, Rego, CEL, or any specific engine.

```yaml
policy_id: documents.read
version: v4
effect: allow
subject_match:
  any_of:
    - all_of:
        - subject_type: user
        - role_in_active_tenant: viewer
    - all_of:
        - subject_type: user
        - relation: subject_is_resource_owner
action_match:
  exact: document:read
resource_match:
  type: document
conditions:
  - subject_active_tenant_equals_resource_tenant: true
  - resource_status_equals: ACTIVE
default_effect: deny
```

Meaning: a user with the `viewer` role **or** the document owner *may* read it, but must still match the tenant, the `document:read` action, the `document` resource type, and `ACTIVE` status. A user with the `viewer` role in tenant B **does not automatically gain access** to tenant A's documents. Roles must be returned by the resolver for the verified tenant.

Conceptual rule evaluation formula:

\[
\operatorname{Allow} = \operatorname{SubjectMatch}(s,r,c)
\land \operatorname{ActionMatch}(a)
\land \operatorname{ResourceMatch}(r)
\land \operatorname{ContextMatch}(s,r,c)
\]

If any condition is false, this `allow` rule is insufficient to grant access. When there are multiple allow/deny rules, a clearly defined **decision combining algorithm** (e.g., deny-overrides or precedence policy) together with default deny is required. Avoid assuming all languages handle `deny`, `unknown`, and `not_applicable` identically.

### Example: Modifying a Subject Matcher While Preserving Tenant Boundaries

Changing from:

```yaml
subject_match:
  role_in_active_tenant: editor
```

to:

```yaml
subject_match:
  any_of:
    - role_in_active_tenant: editor
    - role_in_active_tenant: viewer
```

**Expands the set of matching subjects.** If `action_match` is `document:update`, this change could accidentally let `viewer` edit documents. Reviewers must read the **entire rule** to understand the permission shift, run the `DENY -> ALLOW` diff suite, and approve before activating the new policy.

## 5. Matchers by Role, Group, Attribute, and Object Relationship

### 5.1. RBAC: Roles Must Be Scoped

A user may be `admin` in `tenant-A` yet only `viewer` in `tenant-B`. Storing a global `roles = ["admin"]` array and checking it against all resources can create cross-tenant vulnerabilities. Instead, the resolver returns verified roles **within the tenant scope of the decision**, or uses a relational model `(subject_id, role, tenant_id)`.

```text
user-104:
  tenant-A -> [admin]
  tenant-B -> [viewer]

resource doc-42:
  tenant_id = tenant-B

subject_match(role_in_resource_tenant = admin) = false
```

This result still holds even if the user selects `tenant-A` as their active tenant: a request to read `doc-42` must check the tenant/resource condition and must not apply tenant A's `admin` role to B.

### 5.2. ABAC: Attributes Must Have Valid Sources and Freshness

A rule `subject.attributes.department == "finance"` requires an attribute verified by HR/administration systems, with refresh rules and missing-value handling. Never trust `department` submitted in a frontend form. If the policy requires `employment_status == ACTIVE` but the system cannot read the status, it must not conclude the status does not matter: it must fail evaluation or deny access per fail-closed rules.

### 5.3. Owner and Relationship: Matchers Require the Resource

`subject_is_resource_owner` is a **relational** condition between subject and resource, so `resource.owner_id` must be fetched from a trusted database. This can extend to `subject_is_project_member`, `subject_is_document_editor`, or `subject_can_act_for_owner`, but relationship data, tenant scope, inheritance, and revocation flows must be clearly defined.

```text
doc-42: owner_id=user-104, tenant_id=tenant-A
user-104: active_tenant_id=tenant-A

owner matcher = true
tenant condition = true

doc-42 transfers owner_id to user-205
owner matcher for user-104 = false
```

When owner/ACL changes, the **authorization cache must be invalidated** or a sufficiently fresh resource version must be used. Even if the matcher previously matched, the repository must guard permissions at read/update time to mitigate TOCTOU risks (permissions changing between check and data use).

### 5.4. Users, Service Accounts, and Delegation

A cron job may run under `subject.type = service`, while user-called APIs have `subject.type = user`. A policy like `subject_type == service` only checks the **subject type** and does not grant permission to *all* services. Match the exact workload ID/identity, permitted actions, and resources; protect credentials and apply least privilege to service accounts.

For **impersonation/delegation**, distinguish `actor` (who is actually acting) from `subject`/`on_behalf_of` (who is being represented). Never allow clients to self-send `on_behalf_of = admin` and gain admin rights. Policies must verify the authorized actor, delegation scope, expiry, tenant, and purpose; audits should record both actor and represented subject where appropriate.

## 6. Example: Implementing a Typed Subject Matcher in TypeScript

This example implements a small set of operators for a policy language: matching user/service, ID, role, group, owner, and combining `all`/`any`. **It is not a complete production engine**, but suffices to show where conditions are handled and where permissions are enforced.

```ts
type SubjectType = "user" | "service";

type Subject = {
  id: string;                   // from server-authenticated principal
  type: SubjectType;
  issuer: string;
  activeTenantId: string;       // tenant with verified membership
  rolesInActiveTenant: readonly string[];
  groupsInActiveTenant: readonly string[];
};

type Resource = {
  id: string;
  type: "document";
  tenantId: string;             // from authoritative repository
  ownerId: string;
  status: "ACTIVE" | "ARCHIVED";
  authzVersion: number;
};

type SubjectMatcher =
  | { op: "type"; value: SubjectType }
  | { op: "id"; issuer: string; value: string }
  | { op: "role"; value: string }
  | { op: "group"; value: string }
  | { op: "isOwner" }
  | { op: "all"; of: readonly SubjectMatcher[] }
  | { op: "any"; of: readonly SubjectMatcher[] };

function matchesSubject(
  matcher: SubjectMatcher,
  subject: Subject,
  resource: Resource
): boolean {
  switch (matcher.op) {
    case "type":
      return subject.type === matcher.value;
    case "id":
      return subject.issuer === matcher.issuer &&
             subject.id === matcher.value;
    case "role":
      return subject.rolesInActiveTenant.includes(matcher.value);
    case "group":
      return subject.groupsInActiveTenant.includes(matcher.value);
    case "isOwner":
      return subject.type === "user" && subject.id === resource.ownerId;
    case "all":
      // Do not treat an empty condition set as matching everything.
      return matcher.of.length > 0 &&
             matcher.of.every(m => matchesSubject(m, subject, resource));
    case "any":
      return matcher.of.some(m => matchesSubject(m, subject, resource));
  }
}

const documentReaderMatcher: SubjectMatcher = {
  op: "any",
  of: [
    { op: "all", of: [
      { op: "type", value: "user" },
      { op: "role", value: "viewer" }
    ] },
    { op: "isOwner" }
  ]
};

function canReadDocument(
  subject: Subject,
  action: string,
  resource: Resource
): boolean {
  // Boundary conditions always accompany the subject matcher.
  if (action !== "document:read") return false;
  if (resource.type !== "document" || resource.status !== "ACTIVE") {
    return false;
  }
  if (subject.activeTenantId !== resource.tenantId) return false;

  return matchesSubject(documentReaderMatcher, subject, resource);
}
```

In the example, `rolesInActiveTenant` and `groupsInActiveTenant` **must be resolved for the verified tenant**; otherwise, role/group conditions could be evaluated against the wrong scope. The `isOwner` matcher relies on a trusted `ownerId`; in systems using `(issuer, subject_id)` pairs for owners, resources must also store sufficient namespace information for comparison. Production engines must **validate matcher schemas at publish time** and **reject unrecognized operators**; parse/lookup failures must never silently become valid grants.

The code returns `boolean` because metadata and matchers are assumed valid. In real systems, when `resource.ownerId` fails to load, group membership cannot be read, or the PDP errors, `ERROR` must be separated from `DENY` in audits/metrics; the PEP must **fail closed** and return an appropriate error code rather than concluding the user tried to access resources illegally.

**Protection at execution time:** `canReadDocument(...) === true` does not allow `repository.getDocument(id)` to skip tenant/owner checks. After the check, owner/status may change; read or update paths must use transactions, query predicates (`tenant_id`, `authz_version`, relevant permissions), or another mechanism ensuring the decision still holds when the data is used.

## 7. A Subject Can Match the Matcher and Still Be Denied

Suppose policy `documents.read@v4` uses the matcher from the previous section, and document `doc-42` has `tenant_id = tenant-A`, `owner_id = user-205`, `status = ACTIVE`.

| Subject/Context | Subject Matcher | Remaining Checks | Final Decision |
|---|---|---|---|
| `user-104`, `viewer` role in A, reads `doc-42` | Matches via role | Action, resource, tenant, and status all match | `ALLOW` |
| `user-104`, `viewer` role in B, reads `doc-42` | Could match if evaluating tenant B role | Not in same tenant A | `DENY` |
| `user-205`, no role, same tenant A | Matches via owner | Remaining conditions valid | `ALLOW` |
| `user-104`, `viewer` role in A, updates `doc-42` | Matches via role | Action differs from `document:read` | `DENY` |
| `service-7`, no role, same tenant A | Does not match | Right tenant alone is insufficient | `DENY` |
| `user-104`, `viewer` role in A, `ARCHIVED` document | Matches via role | Resource status invalid | `DENY` |

Looking at the subject matcher column alone can create the false impression that access was granted. When evaluating multiple rules, the policy engine must produce a **combined decision** across all applicable rules and account for all mandatory conditions. For policies with explicit denies (e.g., locked account), explicitly define deny/allow precedence and ensure an `anyOf` subject branch does not accidentally bypass a prohibition.

## 8. Security When Designing a Matcher Language

An expressive policy language without controls can create vulnerabilities itself. These rules help limit errors:

1. **Default deny:** if no valid rule grants access, the PEP blocks; syntax errors or missing attributes never open permissions.
2. **Typed, schema-validated matchers:** operators like `role`, `id`, `all`, `any` must be parsed and type-checked; never execute arbitrary expressions from requests.
3. **Explicit tenant scoping:** roles and groups must be resolved per tenant, while independently verifying tenant/resource alignment.
4. **Canonical identities:** match issuer + subject ID, user/service type, and namespace where needed; avoid emails, display names, and substrings.
5. **Trusted attributes:** roles, groups, account status, MFA, and resource metadata come from verified sources; check freshness and versions.
6. **Complexity limits:** bound deeply nested `all`/`any` trees, ID list sizes, regexes, and nested group lookups to prevent resource exhaustion or loops.
7. **Change control:** policies need immutable IDs/versions, review, and tests before publish; only authorized principals may edit matchers or activate new versions.
8. **Maintain enforcement:** the frontend may hide features based on matchers to improve UX, but the server and data layer decide actual access.

### Common Mistakes

| Mistake | Exploitation Scenario | Remediation |
|---|---|---|
| Global roles | `admin` in tenant A accesses B's resources | Scope roles to tenant and check resource tenant. |
| Trusting `subjectId`/`role` from body/header | Client sets themselves as `admin` | Build subject strictly from trusted authentication and entitlement service outputs. |
| Matching only role, skipping action | `viewer` calls data-deletion endpoint | Combine subject + action + resource + context on the server. |
| Adding `everyone` to `anyOf` | One true branch widens policy to all users | Review behavioral diffs, add deny invariants, negative tests. |
| `not(group=blocked)` with missing group data | Engine treats unknown as false, negates to true | Handle unknown/error explicitly, fail closed; avoid negating missing attributes. |
| Matching email/display name | Changing email or using a lookalike name to match allowlist | Use stable IDs with identity namespaces. |
| Trusting stale owner cache | Document owner changed, old `ALLOW` persists | Invalidate by resource/ACL version; enforce at retrieval. |
| Overly broad service type match | Any workload can call admin APIs | Bind specific service identity, action, scope, and resource. |
| Self-declared delegation | Client sets `on_behalf_of=admin` | Verify delegation, actor, expiry, and tenant on the server. |

## 9. Auditing and Caching for Subject Matchers

When a `DENY` or `ALLOW` decision occurs, the audit event should record **policy ID/version, subject ID/type, action, resource ID/type, tenant, reason code, and enforcement point** along with `request_id`/`trace_id`. You can record **matcher ID or rule ID** involved in the evaluation to investigate "why did this user match the rule?". Do not dump tokens, full group memberships, or unnecessary personal data into logs. If the matcher errors, record `ERROR`/`INDETERMINATE` separately so operational errors are not masked.

A simple log entry:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "request_id": "req-7f21",
  "subject": { "id": "user-104", "type": "user" },
  "action": "document:read",
  "resource": { "type": "document", "id": "doc-42" },
  "tenant_id": "tenant-A",
  "policy_id": "documents.read",
  "policy_version": "v4",
  "matched_rule": "tenant-viewer-read",
  "decision": "ALLOW",
  "reason_code": "ROLE_AND_RESOURCE_CONDITIONS_MET"
}
```

Caching subject matcher results can reduce role/group lookup overhead, but **match results can change** when a user leaves a group, a role is revoked, a tenant changes, or a resource changes owners. If caching full authorization decisions, the key must reflect subject ID/namespace, tenant, action, resource, policy version, entitlement version, resource authorization version, and relevant context. TTL alone does not guarantee immediate revocation; sensitive operations must verify sufficiently fresh versions or re-evaluate at the enforcement point.

## 10. Testing Matchers and Authorization Decisions

Test **matcher units** together with **PEP/PDP/repository integration**. A test merely confirming `matchesSubject=true` does not prove the endpoint leaks no data.

| Test Case | Outcome to Verify |
|---|---|
| Exact ID and right issuer | Matcher matches the designated ID and does not match the same ID from another issuer. |
| Tenant A `viewer` role on resource A | Matches subject and granted access if action/resource/context are valid. |
| `admin` role only in tenant A, resource in B | `DENY`; A's role is not used for B. |
| User is object owner | `isOwner` matcher matches when trusted metadata confirms right owner and tenant. |
| Change owner/ACL or revoke role after caching | Stale `ALLOW` is not reused; data state is not accessed unauthorized. |
| Subject matches, different action | `DENY` and sensitive action does not execute. |
| Subject matches, resource locked/ARCHIVED | `DENY` per context/resource condition. |
| Nested groups, membership change | Resolver respects structure and permission version, with loop limits. |
| Missing `employment_status` attribute | Missing data does not become a match; fails closed, errors observable as needed. |
| Nested `allOf` and `anyOf`, empty lists | Clear semantics; does not accidentally grant access to all subjects. |
| Client forges `subjectId`, role, tenant, actor | Server ignores forged data, uses verified principal. |
| Service account attempts user-only permission | Blocked if policy requires `subject.type=user`. |
| Actor without valid delegation tries to act for admin | Blocked and leaves audit trail. |
| Policy language has invalid operator or excessive complexity | Validation rejects; PDP never returns `ALLOW` on error. |
| BOLA/IDOR: swap another user's same-tenant/cross-tenant object ID | No data leaked via API, search, export, job, or repository. |
| BFLA: direct call to admin endpoint | Server blocks even though UI hid the button. |

### Practice Exercise: Reading a Subject Matcher

Suppose `document:read` has the subject matcher:

```yaml
subject_match:
  any_of:
    - all_of:
        - subject_type: user
        - role_in_active_tenant: reviewer
    - relation: subject_is_resource_owner
conditions:
  - subject_active_tenant_equals_resource_tenant: true
  - resource_classification_not: RESTRICTED
```

User `user-7` is a `reviewer` in `tenant-A` and wants to read document `doc-99` in `tenant-B`, classified `INTERNAL`. Another user `user-8` is the owner of a document in `tenant-A`, but the document is classified `RESTRICTED`.

**Question:** Are the two requests permitted? What happens if the service only checks the subject matcher?

**Solution hint:** `user-7` may match the role branch, but does not share a tenant with the resource, so the result must be `DENY`. `user-8` matches the owner branch, but fails the classification condition, so the result must also be `DENY`. If the service stops checking after the subject matcher returns true, it skips the resource/context constraints and introduces an access vulnerability. The entire policy must be enforced on the server, alongside object/tenant boundary checks when querying data.

## 11. Checklist for Designing Subject Matchers in Production

1. **Initialize from trusted principal:** subject ID/type, issuer, tenant, roles/groups, and attributes are never taken from unverified client inputs.
2. **Define clear operators:** `id`, `type`, `role`, `group`, `attribute`, `owner`, `all`, `any`; manage types, missing data, negation, and complexity.
3. **Preserve RBAC/ABAC scopes:** roles/groups are tenant-bound; object relationships come from authoritative sources; context has appropriate freshness.
4. **Combine all conditions:** subject matcher matching is only one part; check action, resource, and context, then combine decisions with default deny.
5. **Enforce on the server:** PEP at API, service, background job, search/export, and data access layers; handle TOCTOU and stale caches.
6. **Govern the policy language:** version, review, validate, test, roll out, and roll back; never let users choose which policy or version applies.
7. **Monitor and audit:** store policy/rule ID, subject, action, resource, reason code, decision, and correlation ID without logging secrets or sensitive data.

A **subject matcher** clearly expresses who *may become the subject of an authorization rule*. The final decision is safe only when subject, action, resource, and context are all evaluated over trusted data, with the active policy and server-side enforcement points.
