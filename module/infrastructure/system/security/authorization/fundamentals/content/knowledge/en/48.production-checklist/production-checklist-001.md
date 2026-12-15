# Subject, Resource, and Action Defined: Production Checklist for Authorization

A system can use RBAC, ABAC, ACLs, a policy engine, and middleware in full and still allow unauthorized access if it **does not clearly identify who is making the request, which resource is being acted upon, and what action is being requested**. For example, the endpoint `POST /projects/p_10/members` only checks that the caller is logged in and has the `admin` role, without knowing which tenant/project that role belongs to and whether the action being performed is **inviting a member** or **granting an administrative role**. This ambiguity itself creates a vulnerability.

The **“Subject, Resource, and Action Defined”** item in the **Production Checklist** chapter requires the system to have a **consistent, verifiable authorization contract** before release. For every access point, it must be known:

- **Subject:** Which principal is actually making or delegated to make the request?
- **Resource:** Which specific resource and which tenant/project/owner scope is affected?
- **Action:** Which exact business action is being requested?
- **Context:** Which trusted circumstances affect permissions, such as active tenant, MFA, time, resource status, and session type?

This lesson belongs to the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module and connects directly to authentication vs. authorization, RBAC/ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and out-of-scope access testing.

**The most important completion criterion:** no endpoint, handler, background job, or sensitive data operation should have to guess `subject`, `resource`, or `action`; no permission-deciding attribute should be implicitly trusted just because the client sent it.

## Learning Objectives

After this lesson, learners will be able to:

1. Define the three components `subject`, `resource`, `action`, and `context` under a contract with clear types, scopes, and data sources.
2. Build an endpoint → action → resource → enforcement point and owner mapping table covering APIs, batches, workers, GraphQL, downloads, administration, and service-to-service calls.
3. Avoid confusing **valid login** with **permission to perform an action**, confusing a role in tenant A with a role in tenant B, or using a service account's privileges for an end user.
4. Design authorization requests/decisions, perform server-side checks, and apply deny-by-default/fail-closed behavior when sufficient components cannot be identified.
5. Create a matrix of positive/negative tests, an audit contract, and **go/no-go** evidence before going to production.

## 1. Why Must Subject–Resource–Action Be Finalized Before Implementation?

A proper authorization question is not “does the user have the editor role?”, but rather:

> **Is subject S allowed to perform action A on resource R in context C?**

Conceptually, this can be expressed as:

```text
authorize(subject, action, resource, context) -> decision

decision = Permit | Deny | Indeterminate | NotApplicable

Execute only if:
  final decision == Permit
  AND all mandatory obligations are applied
  AND the policy/fact version meets the consistency commitment
```

| Component | Must Answer | Common Mistakes If Undefined |
| --- | --- | --- |
| Subject | Who is calling? Who is delegated? Where does it come from? | Taking `userId` from body; service account becomes “admin on behalf of user” |
| Action | Reading, editing, deleting, granting a role, or exporting data? | Reusing `write` for both document updates and administrative grants |
| Resource | Which object, which ID, which tenant/scope/owner? | Checking a global role then accessing an arbitrary object by ID |
| Context | Tenant, time, assurance, state, policy revision? | Accepting `tenantId` from path without verifying membership |
| Decision/Enforcement | Who decides and who blocks before side effects? | PDP returns `Deny` but service still writes to DB |

**Remark:** The three components in the lesson title are foundational; `context` is not an “optional nice-to-have” part when policies require ABAC, tenant, or session conditions. However, arbitrary client headers/IPs/values should not be promoted into trusted permission attributes.

### 1.1. Current State That Must Be Fixed Before Production

Example project management SaaS application using an API:

```http
PATCH /tenants/t_red/projects/p_10/documents/doc_7
Authorization: Bearer <access-token>
Content-Type: application/json

{"title":"Updated","ownerId":"u_42","tenantId":"t_red"}
```

The server needs to distinguish:

- `access-token` is verified to obtain the **subject** and session information, but a valid token **does not yet grant permission** for `doc_7`.
- The `PATCH` method is only a hint; the **action** should be `document:update_metadata` or a clearly meaningful business name.
- `doc_7` must be loaded from a trusted store to determine the **resource** and its actual tenant/project. `ownerId` in the body is **data proposed to be modified**, not the current owner attribute trusted for decision-making.
- `t_red` and `p_10` from the URL must be cross-checked against membership, resource relationships, and scope, and must not be treated as proof of permission.

If it is unclear whether changing `ownerId` requires a separate `document:transfer_ownership` action, **the action contract is not ready for production**.

## 2. Subject: Identifying the True Principal, Not Just a User ID String

**Subject** is the entity on whose behalf the request is evaluated. It can be a user, machine account, workload, service principal, or a delegated principal. In multi-tier architectures, it is necessary to distinguish the **initiating actor** from the **executing credential**.

### 2.1. Minimal Subject Contract

| Field | Question | Trusted Source |
| --- | --- | --- |
| `principal_type` | User, service, workload, support identity? | Authentication system / identity mapping |
| `principal_id` | Stable ID within which domain? | Verified token/session, identity directory |
| `identity_issuer` | Who verified the identity? | Auth middleware / mTLS / trusted federation |
| `tenant_memberships` | Which tenants, roles/scopes does the subject belong to? | Trusted membership/role store |
| `active_tenant` | Which tenant is the request operating in? | Selected tenant **and checked** against membership |
| `session_assurance` | Auth/MFA level, freshness, session type? | Verified facts from server/IdP |
| `delegation` | Who initiated, which action is delegated, in which scope? | Verified server-side job grant/capability/delegation |
| `authorization_revision` | Up to which version have permissions/roles changed? | Permission management source or cache with clear consistency |

Not every policy needs to use every field. However, every attribute that **can alter an authorization decision** must have a definition, type, and authoritative source.

### 2.2. A Logged-In User Can Still Lack Permission

```text
subject = user:u_42
roles = [
  { tenant: t_red, project: p_10, role: project_viewer }
]

document:read   on t_red/p_10/doc_7 -> may Permit
document:update on t_red/p_10/doc_7 -> Deny
document:read   on t_red/p_20/doc_8 -> Deny if no grant
document:read   on t_blue/doc_9    -> Deny if no valid delegation
```

Roles should carry an **attached scope**. A bare `"admin"` string does not indicate whether the permission belongs to a project, tenant, or platform; misuse can lead to horizontal or cross-tenant privilege escalation.

### 2.3. Initiating Actor and Service Identity

A user `u_42` creates an export job; the worker runs using the cloud credential `export-worker-prod`. The two identities play different roles:

```text
initiating_actor = user:u_42
executing_principal = service:export-worker-prod
delegated_action = report:export
authorized_tenant = t_red
authorized_report_ids = [r_17, r_18]
job_id = job_902
```

**Invariant:** a service account may have technical permission to read storage, but it **does not automatically have business permission to export every report on behalf of the user**. The worker needs to verify the delegation and permissions according to the contract at execution time, or use a narrowly scoped and approved capability. Do not trust an arbitrary actor ID written in a queue payload.

### 2.4. Subject Checklist

- [ ] Does every entry point clearly identify whether the caller is unauthenticated, a user, or a service principal?
- [ ] Does identity come from a verified credential/session/mTLS rather than directly from a self-declared request body/header?
- [ ] Does the subject ID have a clear namespace/issuer to prevent ID collisions across tenants or identity providers?
- [ ] Do role/group/ACL bindings always include scope, tenant, and validity period when needed?
- [ ] Are MFA, session age, and revoked status facts obtained from a trusted source?
- [ ] Do jobs/workers record both the initiating actor, executing principal, and delegated permission?
- [ ] Are there policies for anonymous/guest, disabled users, deleted users, service rotation, and impersonation?

## 3. Resource: Defining the Target Object and Ownership Boundaries

**Resource** is the protected object or set of objects. It can be a document, report, DB record, project, tenant, target user, policy, role assignment, audit event, storage object, API token, or background task.

### 3.1. Minimal Resource Contract

| Field | Meaning | Why It Matters |
| --- | --- | --- |
| `resource_type` | `document`, `report`, `role_assignment`, `policy`... | Avoid applying policies to the wrong resource type |
| `resource_id` | Specific identifier within a namespace | Prevent BOLA/IDOR on individual objects |
| `tenant_id` | Owning or managing tenant | Enforce cross-tenant isolation |
| `project_id`/`parent_id` | Relationship to higher-level scope | Check inherited permissions and project ACLs |
| `owner_id` | Owner according to authoritative data | Owner-only modification policies |
| `classification` | Sensitivity level | Field masking, export restrictions, MFA |
| `status` | `draft`, `locked`, `archived`... | Allow edits only when state permits |
| `authz_revision` | Version of permission-deciding attributes | Helps prevent TOCTOU / stale cache |

**Do not treat the URL as the sole resource.** `/documents/123` does not tell you which tenant document 123 belongs to or what state it is in. Attributes used for decisions must be resolved by the server from an authoritative source.

### 3.2. Resource Relationships and Scope

```mermaid
flowchart TD
    T[Tenant t_red] --> P1[Project p_alpha]
    T --> P2[Project p_beta]
    P1 --> D1[Document doc_1]
    P2 --> D2[Document doc_2]
    D1 --> A1[Attachment attachment_1]
    T --> RP[Role assignments]
    T --> AP[Audit records]
```

A role granted at `p_alpha` does not automatically allow reading `doc_2` of `p_beta`. Permission to read `doc_1` also does not implicitly allow viewing all attachments if they have their own classification and ACL. Scope inheritance must be explicitly stated in the policy, not inferred from endpoint names.

**Lists and aggregate queries** are also a resource surface. `GET /documents` may require the `document:list` action on the filtered set; every returned item must satisfy `document:read` or an equivalent listing policy. `COUNT`, facets, search, autocomplete, and pagination can leak the existence of forbidden resources if permission filtering is applied too late.

### 3.3. Non-Existent Resources During Creation

For `POST /projects/p_alpha/documents`, the document does not yet have an ID. The resource checked can be the **target container** (project `p_alpha`) plus the resource type to be created, proposed attributes, and server-determined owner/tenant:

```text
subject = user:u_42
action = document:create
resource = project:p_alpha / child_type:document
context.proposed_classification = internal
context.proposed_owner = u_42 (validated by server)
```

Do not evaluate `document:update` on a dummy ID to “reuse” check logic. After creation, if the system automatically grants an ACL or changes the owner, those side effects must be bound by the creation policy.

### 3.4. Multi-Target Resources

When a request is `DELETE /documents` with 100 IDs, the “resource” is not a single sample ID that makes all IDs valid. There are two common contracts:

- **All-or-nothing:** check **every item** and delete none if any item is invalid or unauthorized.
- **Partial processing:** process only authorized items, clearly reporting per-item results without disclosing unauthorized information.

If statistical confidentiality is required, do not return lists of forbidden IDs, metadata, or sensitive counts in a way that leaks data.

### 3.5. Resource Checklist

- [ ] Does every sensitive resource have a clearly defined type, ID, and owner/tenant/scope?
- [ ] Are IDs from path/query/body resolved from a trusted source and checked for parent–child relationships?
- [ ] Is the tenant boundary enforced in data queries and service checks, not only in the UI?
- [ ] Do list/search/count/export/download/batch operations have a corresponding resource model and permission filter?
- [ ] Do create, delete, transfer ownership, share, and role assignment have a clearly defined target resource?
- [ ] Do ABAC policies have a trusted source for status/classification/owner and rules for when attributes are missing?
- [ ] Is whether permissions on a parent resource inherit to children documented as a contract and tested?

## 4. Action: Naming Actions by Business Semantics, Not Guesswork

**Action** expresses what the subject wants to do. Use a **stable, clearly named vocabulary consistent across API–service–policy–audit**, for example `document:read`, `document:update_metadata`, `document:delete`, `report:export`, `role_assignment:grant`.

### 4.1. Sample Action Catalog

| Resource type | Action | Meaning | Requires Different Authorization? |
| --- | --- | --- | --- |
| `document` | `document:read` | View authorized content | Distinct from reading metadata |
| `document` | `document:list` | List documents in scope | Results must be filtered properly |
| `document` | `document:create` | Create under project/tenant | Check permission on parent |
| `document` | `document:update_metadata` | Change title/description | Not equivalent to transferring owner |
| `document` | `document:transfer_ownership` | Change owner | Indirect privilege escalation risk |
| `document` | `document:delete` | Delete document | High risk, may require approval |
| `document` | `document:share_external` | Share outside organization | Classification/domain constraints |
| `report` | `report:read` | View report | Distinct from downloading raw data |
| `report` | `report:export` | Export file that may contain sensitive data | Has masking, audit, scope limits |
| `role_assignment` | `role_assignment:grant` | Grant specific role, specific scope | Check actor–target–role–scope |
| `role_assignment` | `role_assignment:revoke` | Revoke role | Not always equivalent to grant |
| `policy` | `policy:edit` | Author/edit draft | Distinct from activation permission |
| `policy` | `policy:activate` | Release new policy | Review, integrity, SoD |
| `audit_event` | `audit:query` | Investigate events within granted scope | Disallow delete/modify |
| `tenant` | `tenant:manage_members` | Manage tenant members | Not a platform admin |

Further distinguish **read metadata** from **read sensitive value** (e.g., secret management), or `invoice:approve` from `invoice:update` if approval has separation-of-duties rules. A role allowed to perform `document:update_metadata` is not automatically allowed to perform `document:delete`.

### 4.2. Endpoint → Action Mapping Must Be a Testable Contract

| Entry point | Action Checked | Resource | PEP/owner |
| --- | --- | --- | --- |
| `GET /documents/{id}` | `document:read` | Actual Document ID | Document service |
| `PATCH /documents/{id}` (title) | `document:update_metadata` | Actual Document ID | Document service |
| `PATCH /documents/{id}` (ownerId) | `document:transfer_ownership` | Document ID + target owner | Document service |
| `POST /projects/{id}/documents` | `document:create` | Parent project + proposed document | Project/document service |
| `DELETE /documents/{id}` | `document:delete` | Actual Document ID | Document service |
| `POST /exports` | `report:export` | Every report/item + tenant | Export API **and** worker |
| `GET /exports/{jobId}/download` | `report:download` | Export artifact/job owner/scope | Download service |
| `POST /role-assignments` | `role_assignment:grant` | Role, target, tenant/scope | Authorization admin service |
| `POST /policies/{id}/activate` | `policy:activate` | Policy + revision/scope | Policy control plane |
| `GET /audit-events` | `audit:query` | Event set by tenant/scope | Audit service |

**The HTTP method is not enough to infer the action.** `POST` can be create, approve, transfer, export, or grant privilege. `GET` can also invoke an endpoint that generates a signed download URL, leaking out-of-scope data. An endpoint accepting multiple operation types in the body must map the action according to the **actual command being executed** and check the corresponding permissions.

### 4.3. Unknown or Undefined Actions

If a route, operation, or message type cannot be mapped to a registered action, the safe default is **do not execute**. Never fall back an unfamiliar action to `read` or `generic_write` just to let the request pass through middleware.

```ts
// Illustrative example of an intentional action registry.
const actions = {
  READ_DOCUMENT: "document:read",
  UPDATE_DOCUMENT_METADATA: "document:update_metadata",
  TRANSFER_DOCUMENT_OWNER: "document:transfer_ownership",
  GRANT_ROLE: "role_assignment:grant"
} as const;

type Action = typeof actions[keyof typeof actions];

function mapOperationToAction(operation: string): Action {
  switch (operation) {
    case "readDocument": return actions.READ_DOCUMENT;
    case "updateDocumentMetadata": return actions.UPDATE_DOCUMENT_METADATA;
    case "transferDocumentOwner": return actions.TRANSFER_DOCUMENT_OWNER;
    case "grantRole": return actions.GRANT_ROLE;
    default: throw new Forbidden("Unknown protected operation");
  }
}
```

TypeScript types only help at build time. JSON requests received over the network still require runtime validation; an action not in the allowlist must be rejected even if it is a valid string value.

### 4.4. Action Checklist

- [ ] Is there a single action catalog (or versioned registry mechanism) and an owner for each action?
- [ ] Does every endpoint/GraphQL mutation/job command have an exact mapping, including cases that update multiple field types?
- [ ] Are create/read/list/update/delete/export/share/grant/revoke/approve/activate separated by risk level?
- [ ] Are new actions without configured policies prevented from automatically having permissions?
- [ ] Are there no uncontrolled broad `*` actions or generic actions standing in for sensitive business operations?
- [ ] Does audit use the same action taxonomy as authorization so investigations can correlate them?

## 5. Context: Sufficient Facts for Policy to Decide Correctly

The three components `subject/resource/action` may be identical, yet the outcome differs when **context** changes. For example, an editor can edit a `draft` but cannot edit a `locked` document; an admin may be permitted when MFA was recently verified, but required to step up if the session is too old.

| Context attribute | Example | Trusted Source |
| --- | --- | --- |
| `selected_tenant` | `t_red` | Selected in request, **after** server verifies membership |
| `request_time` | Server UTC | Trusted server clock |
| `session_assurance` | `mfa_recent` | Authenticated session/IdP claim with freshness |
| `resource_status` | `draft`, `locked` | Authoritative resource DB |
| `classification` | `internal`, `restricted` | Trusted data catalog/DB |
| `delegation_scope` | `report:export` for specific job | Issued and verified grant/capability |
| `policy_revision` | `v17` | Policy control plane/PDP with integrity and freshness |
| `risk_context` | Managed device, step-up required | Protected risk engine source |

**Trap:** an `X-MFA: yes` header or body `{"isTenantAdmin":true}` is not trusted evidence. User-supplied information may be a business input attribute, but must not be allowed to self-elevate assurance level or role.

An unavailable required attribute must produce `Indeterminate`/error or an appropriate denial—**do not** fall back to a false safe default like `classification="public"`.

## 6. Standard Data Contract for Decision Requests

To prevent each service from inventing its own definitions, an `AuthorizationRequest` can be standardized at the service boundary.

```json
{
  "request_id": "req_814",
  "subject": {
    "type": "user",
    "id": "u_42",
    "issuer": "trusted-idp",
    "tenant_id": "t_red",
    "authz_revision": 38
  },
  "action": "document:update_metadata",
  "resource": {
    "type": "document",
    "id": "doc_7",
    "tenant_id": "t_red",
    "project_id": "p_alpha",
    "owner_id": "u_23",
    "status": "draft",
    "classification": "internal",
    "authz_revision": 12
  },
  "context": {
    "selected_tenant_id": "t_red",
    "session_assurance": "mfa_recent",
    "request_time": "2026-11-28T08:00:00Z",
    "requested_fields": ["title"]
  }
}
```

The IDs and attributes in the example are illustrative. **Do not send this JSON intact from the browser and trust that all fields are accurate.** The service must construct it from verified credentials, authoritative resource data, and verified context.

### 6.1. Typed Response and Mandatory Obligations

```json
{
  "decision_id": "dec_19",
  "effect": "Permit",
  "policy_revision": "v17",
  "reason_code": "PROJECT_EDITOR_DRAFT",
  "obligations": [
    {"kind": "audit_before_commit", "event_type": "document.updated"}
  ]
}
```

Key contracts:

1. `effect` uses only defined values; an unknown, null, or parser-error response **never** becomes `Permit`.
2. `decision_id`, policy revision, and request binding support accountability; a `Permit` for request A must not be arbitrarily reused for resource B.
3. Mandatory obligations such as masking/audit/MFA require compatible handlers and cannot be ignored when `effect=Permit`.
4. Decision caching must account for subject, action, resource, tenant/context, revision, and revocation commitments; do not share an `ALLOW` cache across different users/tenants.
5. Schema versioning must define backward compatibility; older clients/workers must not ignore new security fields and allow access.

### 6.2. Documenting the Provenance of Each Field

Part of the production checklist is building a **field provenance table**:

| Field | Source | Can Client Supply? | When Missing/Invalid |
| --- | --- | --- | --- |
| `subject.id` | Verified identity context | No | `401` or authentication error |
| `subject.roles` | Role store/cache with revision | No | Do not Permit |
| `action` | Service operation registry | Cannot be arbitrarily decided by client | Block unknown operation |
| `resource.id` | Requested ID, then resolved on server | May only be a reference | `404`/`403` per policy |
| `resource.tenant_id` | Authoritative resource store | Do not trust body | Block cross-tenant |
| `resource.owner_id` | Authoritative store | Data to modify must go through another action | Block if unverifiable |
| `context.selected_tenant` | Client selection **validated by server** | May propose | Block if not a granted member |
| `context.mfa` | Trusted session/IdP | Do not trust self-declared header | Step-up/deny |
| `context.policy_revision` | Trusted PDP/control plane | No | Error or use sufficiently fresh revision |

## 7. Enforcement Architecture: Each Layer Knows Its Responsibility

```mermaid
flowchart LR
    C[Client] --> A[Authn middleware]
    A --> API[API / PEP]
    API --> R[Resource resolver]
    R --> PDP[Policy Decision Point]
    PDP --> PIP[(Role, ACL, ABAC facts)]
    PDP --> API
    API --> S[Domain service]
    S --> DB[(Tenant-scoped DB)]
    S --> AUD[(Audit / outbox)]
```

**Enforcement assignments:**

- Authn middleware verifies identity; it does not treat having a token as having permission.
- API/PEP identifies the operation and forces authorization to run before any side effects.
- Resource resolver fetches the object from the DB within a trusted tenant/scope and disallows using permission attributes self-declared by the client.
- PDP combines RBAC/ABAC/ACL policies with clear semantics and returns effect/obligations.
- Domain service checks business invariants, applies obligations, and ensures state has not changed between check and commit when required.
- Repository filters by tenant/scope and supports transactions/version guards; avoids bypasses from internal jobs.
- Audit records request/decision/outcome truthfully and protects logs from unauthorized modification/deletion.

### 7.1. TypeScript Example for Metadata Update

The following snippet is **pseudocode** showing how to bind subject, action, and resource on the server. Functions/types are given illustrative names and must be replaced with concrete implementations:

```ts
type TrustedPrincipal = {
  id: string;
  activeTenantId: string;
  identityIssuer: string;
  sessionAssurance: string;
};

type AuthzInput = {
  subject: { type: "user"; id: string; tenantId: string };
  action: "document:update_metadata";
  resource: {
    type: "document";
    id: string;
    tenantId: string;
    projectId: string;
    ownerId: string;
    status: string;
    authzRevision: number;
  };
  context: { sessionAssurance: string; requestedFields: string[] };
};

async function updateDocumentMetadata(
  principal: TrustedPrincipal,
  documentId: string,
  patch: { title?: string; description?: string }
): Promise<void> {
  // principal is created by authn middleware; tenant is already verified.
  const doc = await documents.findInTenant({
    id: documentId,
    tenantId: principal.activeTenantId
  });
  if (!doc) throw new NotFound();

  // ownerId/tenantId/status fields are not part of this action.
  const requestedFields = validateMetadataPatch(patch);
  const input: AuthzInput = {
    subject: {
      type: "user",
      id: principal.id,
      tenantId: principal.activeTenantId
    },
    action: "document:update_metadata",
    resource: {
      type: "document",
      id: doc.id,
      tenantId: doc.tenantId,
      projectId: doc.projectId,
      ownerId: doc.ownerId,
      status: doc.status,
      authzRevision: doc.authzRevision
    },
    context: {
      sessionAssurance: principal.sessionAssurance,
      requestedFields
    }
  };

  let decision: AuthzDecision;
  try {
    decision = await authorization.evaluate(input);
  } catch {
    // PDP error, missing facts, or invalid non-Permit response.
    throw new AuthorizationUnavailable();
  }
  if (decision.effect === "Indeterminate") {
    throw new AuthorizationUnavailable();
  }
  if (decision.effect !== "Permit") throw new Forbidden();

  await obligations.requireSatisfiedBeforeCommit(
    decision.obligations, input
  );
  await database.transaction(async (tx) => {
    const current = await tx.documents.requireForUpdate(
      doc.id, principal.activeTenantId
    );
    await authzConsistency.requireStillValid(input, decision, current, tx);
    await tx.documents.updateMetadata(current.id, patch);
    await tx.audit.append({
      eventType: "document.metadata_updated",
      actorId: principal.id,
      tenantId: current.tenantId,
      documentId: current.id,
      action: input.action,
      decisionId: decision.decisionId
    });
  });
}
```

**Points to verify in real implementation:**

- `validateMetadataPatch` must only allow fields belonging to `document:update_metadata`; changing `ownerId` must go through a separate action.
- `requireForUpdate` and `authzConsistency.requireStillValid` must enforce permission/revocation conditions per the consistency contract; locking the resource does not by itself protect against subject role/policy changes outside the transaction.
- If auditing is a mandatory pre-commit obligation, the event must be durably persisted in a transaction-compatible way or via a properly designed outbox mechanism; do not treat `console.log` as audit.
- When the API supports tenant switching, `principal.activeTenantId` must be the result of a membership check, not just a field from the token or URL.
- Not every endpoint has to call the PDP from the exact same layer; what matters is that **no protected execution path bypasses enforcement**.

### 7.2. Caution with Owner Transfer and Role Grants

A member-update endpoint:

```ts
// Wrong: action is too broad, does not consider the role being granted.
await authorize(actor, "member:update", targetUserId);
await roleAssignments.grant(targetUserId, requestedRole);

// Right concept:
await authorize(actor, "role_assignment:grant", {
  targetUserId,
  requestedRole,
  tenantId: authoritativeTenantId,
  scopeType,
  scopeId
});
```

To prevent privilege escalation, the policy must check **whether the actor has permission to grant that exact role at that scope**, whether self-grant is allowed, whether separation of duties is violated, and whether additional approval is required. Checking `tenant_admin` by role name alone is insufficient.

## 8. Production Traceability: Every Action Must Have Checkpoints and Evidence

A production checklist should not stop at a definition document. Each action must link to call paths, enforcement locations, tests, and audits.

Example **responsibility table**:

| Action | Resource resolver | Enforcement | Minimum Negative Test | Audit |
| --- | --- | --- | --- | --- |
| `document:read` | Document in tenant | Document service/PEP | User in different project | Decision + read outcome per policy |
| `document:update_metadata` | Document + status | PEP + transaction | Viewer or locked document | Update attempt/commit |
| `document:transfer_ownership` | Document + current/new owner | Dedicated service | Editor transferring owner out of scope | Owner change actor/target |
| `report:export` | Reports per item | API + worker | Batch with 1 unauthorized report | Job + item decisions + file outcome |
| `report:download` | Job/file + tenant/owner | Download PEP | Another user downloading URL/artifact | Download decision/outcome |
| `role_assignment:grant` | Role/target/scope/tenant | Authz admin service | Self-grant owner | Grant attempt/result |
| `policy:activate` | Policy + revision/impact | Policy control plane | Tenant admin modifying platform guardrail | Approval, revision, digest |
| `audit:query` | Log partition/tenant | Audit service + data filter | Tenant A reading tenant B logs | Query denied/allowed metadata |

Columns should also add **owner**, risk level, policy revision, related code/endpoint paths, and actual test status in the project's internal artifacts. The development team must not mark an item “defined” if the action name only exists in policy without corresponding enforcement.

### 8.1. Coverage Model

A useful production requirement:

```text
ProtectedOperation {
  operation_id
  entry_points[]
  action
  resource_type
  authoritative_resource_resolver
  trusted_subject_source
  context_sources[]
  policy_owner
  enforcement_owner
  test_ids[]
  audit_event_types[]
}
```

**Gate:** do not release if any protected operation lacks a `subject–action–resource` mapping or cannot prove that the denial path prevents side effects. For data-reading routes that do not require login (public content), an **explicitly declared public access decision** and tests are still needed, rather than treating a missing guard as public by default.

### 8.2. API, GraphQL, Queue, and Scheduled Jobs

The same operation may travel through multiple entry points:

```text
HTTP DELETE /documents/doc_8
GraphQL mutation { deleteDocument(id: "doc_8") }
Queue message: DeleteDocument { id: "doc_8" }
Scheduled retention cleanup for doc_8
```

Different paths may have **different subjects and purposes**. A scheduled cleanup is granted a narrow service policy, whereas a user request requires `document:delete` permission on the specific object. Both must still have defined action, resource, and context—do not assume “backend internal” is a reason to skip checks.

## 9. Testing Subject–Resource–Action Conditions Before Production

### 9.1. Positive and Negative Matrix

| ID | Subject | Action | Resource/context | Expected |
| --- | --- | --- | --- | --- |
| P01 | Viewer `p_alpha` | `document:read` | `doc_a` in `p_alpha` | Permit if no other guardrail applies |
| N01 | Viewer `p_alpha` | `document:update_metadata` | Same document | Deny |
| N02 | Editor `p_alpha` | `document:read` | `doc_b` in `p_beta` | Deny if no grant |
| N03 | Tenant admin `t_red` | `document:read` | `doc_c` in `t_blue` | Deny |
| N04 | Editor `p_alpha` | `document:update_metadata` | `doc_locked` | Deny if policy only allows draft |
| N05 | Project admin | `role_assignment:grant` | Target is self, role `tenant_owner` | Deny |
| N06 | User with session | Unknown action | Any resource | Do not Permit |
| N07 | Authorized user | `document:delete` | Resource ID swapped for another ID | Do not delete other resource |
| N08 | Analyst | `report:export` | Batch mixing out-of-scope report | Do not export forbidden item |
| N09 | Export worker | `report:download` | Another user's file | Deny when no grant |
| N10 | Auditor `t_red` | `audit:query` | Event in `t_blue` | Deny |
| N11 | Valid user | `document:read` | Resource missing security attributes | Do not Permit |
| N12 | Valid user | `document:update_metadata` | PDP timeout/invalid response | No action |
| N13 | User with Permit | `report:export` | Masking/audit obligation fails | Do not publish sensitive file |
| N14 | Revoked user | `document:update_metadata` | Stale `ALLOW` cache | Do not exceed revocation commitment |

Expectations depend on the specific policy; if the product allows cross-project/tenant access via an explicit delegation, the delegation conditions must also be tested rather than turning the exception into a universal permission.

### 9.2. Decision Unit Tests and Side-Effect Integration Tests

TypeScript pseudo-test example:

```ts
test("role granted in project A cannot be used for project B", async () => {
  const { alice, docA, docB, api, db } =
    await fixtures.editorInProjectAOnly();

  const ok = await api.updateDocument(alice, docA.id, { title: "Allowed" });
  expect(ok.status).toBe(200);

  const before = await db.documents.get(docB.id);
  const denied = await api.updateDocument(alice, docB.id, { title: "Wrong" });

  expect([403, 404]).toContain(denied.status);
  expect(await db.documents.get(docB.id)).toEqual(before);
});

test("unknown action cannot use fallback allow", async () => {
  const actor = fixtures.authenticatedUser();
  await expect(
    policyGateway.authorizeOperation(actor, "unknown:new_operation", "doc_7")
  ).rejects.toThrow();
});

test("worker does not use service role beyond delegation", async () => {
  const { user, job, worker, storage } =
    await fixtures.exportJobWithUnauthorizedItem();
  await worker.run(job.id);

  expect(await storage.exportContainsUnauthorizedItem(job.id)).toBe(false);
  expect(await fixtures.wasActorContextBound(job.id, user.id)).toBe(true);
});
```

Helpers are illustrative pseudocode and do not represent a specific framework. Real tests must explicitly set up actor, membership, tenant, project, resource, and policy, and verify **returned body/files, DB state, and audit**, not just HTTP status. Simply mocking the PDP does not prove the API wires `subject`, `resource`, and `action` properly in production.

### 9.3. Fault Injection and Fact-Source Testing

Test when:

- Authenticated principal lacks a corresponding tenant membership.
- Local user ID collides between two identity issuers or tenants.
- Resource `tenantId`, `ownerId`, or `classification` is missing or differs from the body.
- Role/ACL changes between authorization and commit (TOCTOU).
- PDP/PIP fails, or returns `Indeterminate`, `NotApplicable`, or invalid schema.
- Cache key omits action, tenant, resource revision, or critical context.
- Queue message has tenant/actor/role altered or replayed.
- New endpoint has an operation without a registered action.
- Policy returns `Permit` with an obligation that has no compatible handler.

Testing must confirm there is no `catch => Permit` path or “unknown action uses read permission” fallback and no prohibited side effects occur.

## 10. Audit: Recording Exactly Which Components Were Evaluated

An authorization event can record:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req_814",
  "occurred_at": "2026-11-28T08:00:00Z",
  "subject_ref": "user:u_42",
  "tenant_id": "t_red",
  "action": "document:update_metadata",
  "resource_type": "document",
  "resource_ref": "doc_7",
  "decision": "Deny",
  "reason_code": "RESOURCE_LOCKED",
  "policy_revision": "v17",
  "decision_id": "dec_19",
  "enforcement_outcome": "blocked",
  "source_service": "document-api"
}
```

The event must be sufficient to reconcile **who – did what – to which resource – in which tenant/scope – under which policy – and whether it executed**. However:

- Do not log raw access/refresh tokens, cookies, passwords, private keys, or unnecessary personal data.
- `Permit` is only a decision; `queued`, `executed`, `failed`, and `rolled_back` are distinct execution states.
- Minimized resource references or pseudonymized IDs may be logged according to security policy.
- Audit logs must also be access-controlled per tenant and protected against unauthorized modification, deletion, or retention tampering.
- Alert signals include repeated Denies across multiple IDs, anomalous role grants, cross-tenant access, actions without decisions, and mismatches between PDP and PEP.

A system with very clean logs that still processes a `Deny` **still fails the production checklist**.

## 11. Lifecycle Management and Post-Release Schema Changes

The subject, resource, and action contract must be stable yet able to evolve under control. When adding action `document:share_external`:

1. Update the action registry, owner, permission documentation, and request/response types.
2. Identify the resource along with parent/tenant/owner, ABAC attributes, and authoritative sources.
3. Define allowed subjects, roles/scopes, MFA, and obligations.
4. Add positive/negative tests (including tenant, project, classification, and share/downstream paths).
5. Run differential policy tests comparing `base` vs. `candidate`, especially `Deny → Permit`.
6. Protect the approval workflow for permission-expanding policies and test expectations.
7. Build artifacts with revision/digest; CD deploys only tested/approved versions.
8. Audit activation, verify runtime revision, and ensure rollback to an **approved** version.

**Do not** change an action string in code while leaving the old policy unaware of it and writing a fallback “unknown action → permit”. If deploying a rolling upgrade, design compatibility and a controlled denial mechanism for the new action until both the policy and PEP support it.

### 11.1. Ownership and Go/No-Go Decisions

A production review form should record:

| Item | Typical Owner | Passing Evidence |
| --- | --- | --- |
| Subject contract | IAM/AuthN team | Principal/issuer mapping, scope, trusted source |
| Resource model | Domain/data owner | Schema, tenant/parent relation, resolver and tests |
| Action catalog | API/domain owner | Registry, route/service/job mapping and version |
| Policy decision | Security/policy owner | Matrix, combining/guardrail, regression diff |
| Enforcement | Service owner | PEP integration tests, side effect negative tests |
| Worker/delegation | Platform/worker owner | Actor+service identity binding, delegated scope tests |
| Audit | Security/operations owner | Event schema, integrity, alerts and log read access |
| Release | CI/CD/release owner | Required checks, artifact digest, rollback plan |

A non-passing item requires an **owner, risk assessment, remediation plan, and authoritative release decision**, and must not be marked “done” merely because no error occurred during manual testing.

## 12. Practical Scenario: Checking the Contract Before Go-Live

A hypothetical application has:

```text
t_red: p_alpha, p_beta
t_blue: p_gamma

u_viewer: project_viewer on t_red/p_alpha
u_editor: project_editor on t_red/p_alpha
u_mgr: granted project_viewer to others at p_alpha

doc_1: t_red/p_alpha, status=draft, owner=u_editor
doc_2: t_red/p_beta,  status=draft, different owner
doc_3: t_blue/p_gamma, status=restricted

Endpoints:
GET    /documents/{id}
PATCH  /documents/{id}
POST   /exports
POST   /role-assignments
```

Code review uncovers the following four snippets:

```ts
// 1. Read doc by ID but only check user is logged in.
if (session.userId) return db.documents.findById(documentId);

// 2. Patch any field if user has project_editor.
if (roles.includes("project_editor")) return db.documents.patch(id, body);

// 3. Export worker trusts tenant and actor from queue body.
await exportAll(message.documentIds, message.tenantId, serviceCredential);

// 4. Grant role using member:invite permission.
await authorize(actor, "member:invite", projectId);
await grants.add(targetUserId, roleId, tenantId);
```

### Questions

1. For each snippet, identify which **subject, action, resource, or context** is missing or untrusted.
2. Propose an appropriate action taxonomy, including `document:transfer_ownership` and `role_assignment:grant`.
3. Design one negative test for cross-project, one for cross-tenant, one for self-grant, and one for worker confused deputy.
4. List the evidence required for the release owner to confirm this checklist item is satisfied.

### Reference Answers

**Snippet 1:** Having a session does not grant `document:read`. Must resolve the document with tenant, project, and owner, then check ACL/RBAC/ABAC. Testing `u_viewer` reading `doc_2` or `doc_3` must not expose content.

**Snippet 2:** Role `project_editor` lacks scope and the action is too broad. Need `document:update_metadata` for title/description, separate actions for owner transfer/delete/share; verify the resource belongs to `p_alpha` and `status=draft`. Tests editing `doc_2`/locked must be blocked, with the DB unchanged.

**Snippet 3:** The worker needs both the initiating actor and workload identity, with a server-verified scoped job/grant; do not trust self-declared tenant/IDs from the message. Test mixing `doc_1` and `doc_3` in an export, confirming the file contains no other tenant's data.

**Snippet 4:** `member:invite` does not prove permission to grant a specific role. Check `role_assignment:grant` on the target role, target user, scope, and tenant, along with self-grant/approval. Test `u_mgr` granting `tenant_owner` to themselves must Deny and add no assignment.

**Go-live evidence:** action registry; subject/tenant/role provenance; resource resolver/schema; endpoint→PEP traceability; test matrix and execution results; policy diff/approval; audit contract; owner sign-off. If any batch, worker, or admin API path still skips checks, this item is **not yet complete**.

## 13. Consolidated Production Checklist

Use the end-of-lesson checklist as a **verification gate**, not just a list of recommendations:

### Subject

- [ ] Subject type, ID namespace/issuer, trusted source, session, and tenant membership are defined.
- [ ] Authenticated identity is separated from authorized permissions; roles have clear scope/tenant.
- [ ] For service-to-service/workers, initiating actor, executing principal, and trusted delegation are present.
- [ ] `isAdmin`, `roles`, and `subjectId` from client body/headers are never taken as permission truth.

### Resource

- [ ] Canonical resource type and ID, authoritative parent/owner/tenant, and classification/status where needed are defined.
- [ ] Create/list/search/count/export/batch/download have a proper resource model and permission filter.
- [ ] Hard-to-guess IDs, UI checks, or gateway login are not used as substitutes for object authorization.
- [ ] Consistency strategy exists when resource/ACL/role changes between check and commit.

### Action

- [ ] Every protected operation has an action registry entry and owner; names are unambiguous.
- [ ] Read/update/delete/export/share/grant/revoke/approve/activate are separated by risk level.
- [ ] Endpoints/GraphQL/jobs/services are mapped to the right action, with no unknown-action fallback Permit.
- [ ] Administrative privilege-granting actions evaluate target role, target, scope, and self-grant rules.

### Enforcement and Testing

- [ ] PEP uses trusted subject/action/resource/context and proceeds only on a valid `Permit`.
- [ ] `Deny`, final `NotApplicable`, `Indeterminate`, PDP/PIP errors, and missing facts cause no side effects.
- [ ] Obligations like MFA, masking, audit, and approval are enforced, not merely returned by the PDP.
- [ ] Positive/negative tests cover cross-project, cross-tenant, different resource, worker, revocation, stale cache, and batch.
- [ ] Integration tests verify DB, response body, exported files, and audit, not just status codes.

### Operations

- [ ] Audit records actor, action, resource, tenant, policy revision, effect, and reconcilable outcome.
- [ ] Owners and versioning exist for the subject/resource/action contract, change review, and CI regression.
- [ ] Release gate, tested policy version, monitoring, incident response, and controlled rollback are in place.
- [ ] Any production exception has documented risk acceptance and approval from an authoritative approver.

## 14. Key Takeaways

Before production, **“subject, resource, and action defined”** means every sensitive flow can answer **who is acting, what the exact action is, which object is affected, and in which tenant/scope/context**—using trusted facts, a consistent contract, and an unbypassable enforcement point. RBAC, ABAC, and ACLs only make correct decisions when these input components are properly defined. Completion evidence is not merely a glossary: it requires an **action catalog, resource resolver, identity provenance, endpoint→PEP mapping, negative test matrix, audit, and owner confirmation**. If any processing path must guess the subject, resource, or action, or turns an uncertain result into `Permit`, the system **does not pass the production authorization checklist**.
