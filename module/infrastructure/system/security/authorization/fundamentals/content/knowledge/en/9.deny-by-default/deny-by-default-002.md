# Explicit Allow — Granting Access Only When an Explicit Allow Rule Exists

## Learning Objectives

After this lesson, learners can:

1. Explain **explicit allow** within the **deny by default** principle: granting access only when there is a clear, applicable, and successfully evaluated basis for allowance.
2. Distinguish "no reason found to deny" from "a Permit decision was reached"; distinguish **Permit**, **Deny**, **NotApplicable**, and **Indeterminate**.
3. Write explicit allow rules across **subject, action, resource, context**; combine RBAC, ABAC, object-level permissions, and tenant boundaries.
4. Apply explicit allow on the server for detail APIs, lists, write operations, files, and background jobs; protect even when policies, data, or evaluation services fail.
5. Build auditing and a test suite proving that only cases within the granted scope are executed.

## 1. What is Explicit Allow?

**Explicit allow** is an authorization principle: an action is allowed only when a **clearly defined allow rule** applies to the specific request, all required conditions are satisfied, and the system has received a **trusted final Permit decision**. Without a basis for permission, the safe outcome is **not executing**.

Consider a multi-tenant enterprise document management application:

- **Subject:** Minh is authenticated and has an `active` membership with the `editor` role in tenant `T-A`.
- **Action:** `document.update`.
- **Resource:** document `D-42` belonging to `T-A`, with `ownerId` set to Minh.
- **Context:** the document is in `draft` status, and the session satisfies additional authentication if required by the workflow.

An explicit allow rule can be stated as:

> **Permit** `document.update` **if and only if** the subject is an active editor of the tenant containing the document, is also the current owner, and the document is in draft status.

If Minh satisfies all of these conditions, the PDP can return `Permit`. If the role is missing, the tenant differs, Minh is not the owner, or the document is already approved, there is **no Permit under this rule**. The server must not let the request pass simply because Minh logged in successfully.

### Explicit allow does not mean listing every individual user

"Explicit" refers to an **identifiable and verifiable grant rule**, not necessarily listing individual users by name. All of the following can be explicit allow:

| Representation | Explicit allow rule |
| --- | --- |
| **RBAC** | A user with role `invoice_approver` in the corresponding tenant may perform `invoice.approve` under business conditions |
| **ABAC** | Sufficiently privileged users may edit a document only when `status = draft` and `classification` permits |
| **Object-level permission** | Subject has an `owner` relationship or `editor` share relationship with the specific resource |
| **Tenant isolation** | Subject must have an active membership in the **actual tenant of the resource** |
| **ReBAC** | A user belonging to a group with a `project_editor` relationship to the project containing the document may edit the document per policy |
| **Controlled capability** | Bearer holds a valid capability token with clear scope, audience, and expiration, accepted by policy for a specific action |

The common thread is that **the basis for permission must be verified using trusted sources**. A role name, tenant ID, or `ownerId` self-declared by the client is not proof of entitlement.

## 2. Why does explicit allow go together with deny by default?

Not every valid action is designed up front. When adding a new endpoint, resource type, action, or tenant, the system may not yet have a corresponding policy. If it defaults to allowing when no prohibition is found, new features inadvertently open broad access.

Two ways of thinking:

~~~text
Unsafe:
    If NO Deny rule is found => Allow.
    => Endpoints without a policy become accessible.

Safe:
    Only when a valid final Permit exists => Allow execution.
    All other cases => Do not execute.
~~~

For example, the `editor` role is allowed to edit `document`. The dev team adds `POST /documents/:id/transfer-ownership` without yet defining `document.transferOwnership`. If the system only checks "not forbidden", an editor could take over document ownership. With explicit allow, a new action without a policy is **not allowed** until policy administrators define clear permissions.

**No explicit Deny does not mean there is an explicit Allow.** This is the most important distinction in this lesson.

### Policy decisions and behavior at the enforcement point

Some policy engines support four effects:

| PDP result | Meaning | How the PEP handles it |
| --- | --- | --- |
| **Permit** | Applicable rule grants access and the final decision has been determined | May execute after fulfilling mandatory obligations |
| **Deny** | Applicable policy denies the request | Do not execute |
| **NotApplicable** | No policy applies to the request in the evaluated scope | Do not execute unless there is a final Permit from the policy combination step |
| **Indeterminate** | Cannot evaluate reliably due to error, missing required attribute, or dependency failure | Fail closed: do not execute and log the error |

Not every system uses all four names. A simple application might return `true/false`, as long as **`true` appears only when every condition of an allow policy is verified** and all other cases are blocked.

Note: `NotApplicable` from **a single rule** is not always the final decision. If multiple policies are combined, the PDP must run the combining algorithm and send the **final effect** to the PEP. The PEP must not "see one Permit rule and execute immediately" while other constraints remain to be evaluated.

## 3. From request model to allow rules

To write explicit allow rules correctly, answer four groups of questions.

| Component | What to clarify | Trusted data |
| --- | --- | --- |
| **Subject** | Who is the caller? Which roles/memberships/delegations are currently valid? | Identity from authentication, membership database, verified delegation relationships |
| **Action** | Is it specifically read, update, share, delete, or transfer ownership? | Action code mapped by the server from command/route |
| **Resource** | What are the target object's ID, owner, tenant, parent project, and classification? | Records and relationships resolved from the database |
| **Context** | Which state, expiration, limit, step-up, or business conditions apply? | Server-verified attributes, authoritative clock/limits/workflows |

A well-written policy must also describe:

1. **Scope of applicability:** exact resource type and action; avoid a wildcard rule that unintentionally opens too broadly.
2. **Permit conditions:** the exact combination of role, relationship, tenant, attributes, and state must hold.
3. **Overriding deny rules:** prohibitions set by business requirements, e.g., cross-tenant or locked documents.
4. **Mandatory obligations:** masking sensitive fields, mandatory audit logging, or performing step-up authentication before returning data.
5. **Default when rule/data is missing:** do not permit and record the appropriate reason.
6. **Enforcement responsibility:** where the PEP must evaluate and block the action, including secondary access paths.

### Action codes must reflect business semantics

HTTP methods do not replace action names:

| Endpoint | Correct action | Risk if using generic permission |
| --- | --- | --- |
| `GET /documents/:id` | `document.read` | Someone allowed to view metadata can read full content |
| `PATCH /documents/:id` | `document.update` | Someone allowed to edit notes can alter owner/status |
| `POST /documents/:id/share` | `document.share` | Someone allowed to edit content can grant permissions to others |
| `POST /documents/:id/transfer` | `document.transferOwnership` | Editor transfers ownership to themselves |
| `GET /documents/:id/attachments/:fileId` | `attachment.download` | Document read permission interpreted as permission to download all files |
| `POST /reports/export` | `report.export` | List-page view permission used to download the entire dataset |

Do not infer that every `PATCH` needs the same permission. When an action creates new permissions or changes sensitive state, it must have its own allow rule.

## 4. Explicit allow in a multi-tenant system

Suppose the app has `T-A` and `T-B`. Minh is an editor in `T-A`, Hoa is an editor in `T-B`. Document `D-A` belongs to Minh in `T-A`; `D-B` belongs to Hoa in `T-B`.

The `document.update` rule can be:

~~~text
PERMIT if:
  subject is authenticated
  AND membership(subject, resource.tenantId) is active
  AND role in that tenant = editor
  AND subject.id = resource.ownerId
  AND resource.status = draft
  AND action = document.update

ALL OTHER CASES: no Permit.
~~~

If Minh changes the URL from `/documents/D-A` to `/documents/D-B`, the editor role in tenant `T-A` cannot be used to edit `D-B`. The server must fetch `D-B.tenantId` from the real resource, look up Minh's membership **in tenant `T-B`**, and check owner and status. Do not trust `tenantId` in the URL or body as proof of an authorized tenant.

### Distinguishing role, owner, and tenant

- **RBAC:** `editor` only determines which kinds of actions are permitted.
- **Object-level permission:** for that action, which **specific documents** the user may act upon.
- **ABAC:** whether `draft` status, `restricted` classification, or step-up authentication conditions allow the action at this time.
- **Tenant isolation:** whether the resource and membership share a valid organizational boundary.

A **valid Permit** for `document.read` does not create a Permit for `document.update`; a Permit on `D-A` likewise grants no permission on `D-B`. These dimensions must be checked together.

## 5. Explicit allow, explicit deny, and policy combination

Some systems have both **allow rules** and **deny rules**. For example:

- `R1`: active editor may update documents belonging to the tenant.
- `R2`: users may not edit `approved` documents.
- `R3`: cross-tenant document access is prohibited.

For a request to edit an approved document, `R1` might return Permit based on role while `R2` returns Deny. The final decision depends on the **policy combining algorithm**:

| Common algorithm | Simplified meaning | What to control |
| --- | --- | --- |
| **Deny-overrides** | Applicable Deny takes precedence over applicable Permit (per engine semantics) | Tenant/status deny rules can prevent overly broad allows |
| **Permit-overrides** | An applicable Permit can override Deny | Dangerous if a broad allow accidentally bypasses protective rules |
| **First-applicable** | The first matching rule decides | Policy ordering becomes part of security |
| **Only-one-applicable** | Only one policy may apply; multiple matching policies may error | Requires rule scopes not to overlap unexpectedly |

Engines have their own rules regarding `Indeterminate` and policy combination. Therefore, understand the exact semantics of your engine; do not assume all engines handle errors identically.

An easily testable design for small policies is **a single allow rule containing all mandatory conditions**, defaulting to deny otherwise. When splitting into multiple policies, clearly define combination rules and test cases where rules yield both Permit and Deny.

### Explicit allow does not justify bypassing Deny

Do not write:

~~~ts
// Wrong: role policy returned Permit so tenant/owner policies are skipped.
if (rbacDecision.effect === "Permit") {
  return updateAnyDocument(documentId);
}
~~~

With multi-layered models, wait for the **final decision** and verify all required conditions. A `Permit` from RBAC alone only proves part of the conditions.

## 6. Server-side implementation in TypeScript

We use a document application with three actions:

- `document.read`: active members can read `normal` documents belonging to their tenant; `restricted` documents can only be read by the owner.
- `document.update`: active editors can edit documents **they own** while in `draft`.
- `document.share`: active editors who are owners can share `draft` documents **after satisfying step-up**; recipients and grant levels must still be checked by a separate sharing policy at execution time.

No other actions are defined in the example. Therefore, they **do not receive a Permit**.

### Decision function: allowing only on explicit branches

~~~ts
type Action = "document.read" | "document.update" | "document.share";

type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
};

type Context = {
  stepUpSatisfied: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reason: string };

type RequestForDecision = {
  subject: Subject;
  action: string; // Unknown string from input must be validated.
  resource: Document;
  membership: Membership | null;
  context: Context;
};

function decide(input: RequestForDecision): Decision {
  const { subject, action, resource, membership, context } = input;
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.status !== "active" ||
      membership.tenantId !== resource.tenantId) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Allow rule 1: normal read within tenant, restricted only for owner.
  if (action === "document.read") {
    if (resource.classification === "normal" ||
        resource.ownerId === subject.id) {
      return { effect: "Permit", ruleId: "document.read.v1" };
    }
    return deny("READ_NOT_ALLOWED");
  }

  // Allow rule 2: editor edits draft document they own.
  if (action === "document.update" &&
      membership.role === "editor" &&
      resource.ownerId === subject.id &&
      resource.status === "draft") {
    return { effect: "Permit", ruleId: "document.update.v1" };
  }

  // Allow rule 3: editor/owner shares draft with valid step-up.
  if (action === "document.share" &&
      membership.role === "editor" &&
      resource.ownerId === subject.id &&
      resource.status === "draft" &&
      context.stepUpSatisfied) {
    return { effect: "Permit", ruleId: "document.share.v1" };
  }

  // No allow rule satisfied => Deny.
  return deny("NO_EXPLICIT_ALLOW");
}
~~~

In the sample code, `admin` does **not automatically** bypass all conditions: if business logic requires admins to perform an action, an explicit rule scoped by tenant/action/resource must be added and tested. This is a benefit of explicit allow when changing roles or features.

**Scope of the example:** the function only describes policy for the defined actions. For `document.share`, recipient permissions (membership/tenant) and sharing scope must be verified by a separate policy and handler; a sharing Permit must not be interpreted as permission to grant arbitrary roles to anyone. TypeScript types do not prevent mistyped runtime data: attributes loaded from the database or request must be validated.

### Enforcement point at the API

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // requireAuthenticatedSubject, repository, and responses are illustrative.
  const actor = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  // Look up by the real resource's tenant, not a tenantId from the body.
  const membership = await repository.findMembership(
    actor.id, document.tenantId
  );

  const decision = decide({
    subject: { id: actor.id, authenticated: true },
    action: "document.update", // Server maps canonical action.
    resource: document,
    membership,
    context: { stepUpSatisfied: false }
  });

  await auditDecision({
    actorId: actor.id,
    tenantId: document.tenantId,
    resourceId: document.id,
    action: "document.update",
    effect: decision.effect
  });
  if (decision.effect !== "Permit") return forbidden();

  // Field allowlist prevents client from assigning ownerId/tenantId/status.
  const changes = validateEditableFields(request);
  const result = await repository.updateOwnedDraftConditionally({
    documentId: document.id,
    verifiedTenantId: document.tenantId,
    expectedOwnerId: actor.id,
    expectedVersion: document.version,
    changes
  });

  if (!result) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(result));
}
~~~

In a real application, ensure resource/membership loading and authorization evaluation handle failures in a **fail-closed** manner: exceptions or timeouts must never automatically return Permit. If auditing is a mandatory obligation, a proper audit mechanism must exist and sensitive actions must not proceed if the obligation fails.

### Checking at write time to prevent TOCTOU

A Permit decision at check time can become invalid before the update because owner, status, or membership changed. Therefore, in addition to policy, write commands need **guard conditions**:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_subject_id
      AND m.tenant_id = d.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

This is an SQL example for the `document.update` policy; actual tables/columns depend on the project. If 0 rows are updated, the operation did not complete and **must not** return success. To handle concurrent membership revocation or conditions outside the database, appropriate isolation/transactions/versioning or synchronization mechanisms are needed. `UPDATE ... WHERE` alone does not solve all race conditions in a distributed system.

## 7. Applying explicit allow to each flow type

### 7.1. Reading a single object

For `GET /documents/:id`, do not check only "logged in". The server must look up the document and apply the `document.read` policy to that specific object. If policy does not permit reading, return a safe response (either `403` or `404` depending on existence-hiding requirements) and **do not send the document content**.

### 7.2. Lists, search, and statistics

A list is a **collection of resources**. Only return items matching explicit allow for the read action. Do not fetch everything and filter in the browser or after pagination, as this can leak content, counts, or indices.

Example simplified version of the read rule:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND (d.classification = 'normal'
       OR d.owner_id = :authenticated_subject_id)
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

This query illustrates the **read** policy for a simple resource; when adding sharing, sensitive fields, project scope, or other rules, update the conditions to match the final policy. Counts/aggregations must apply the same filter scope before computing. If SQL cannot express the full policy, use another authorized query architecture; do not drop conditions to "query faster".

### 7.3. Creating a new resource

When executing `document.create`, there is no record yet to check `ownerId`, so an **allow rule for creation** on the parent resource/tenant is needed:

~~~text
PERMIT document.create if:
  subject is authenticated
  AND membership is active in the selected and verified tenant
  AND role = editor
  AND target project belongs to that tenant
  AND subject has permission to create documents in the project
~~~

After Permit, the server assigns `tenantId` and `ownerId` according to business rules, not trusting an arbitrary `ownerId` sent by the client. Permission to create a document does not inherently allow creating on behalf of someone else or assigning an owner in another tenant.

### 7.4. Attachments, exports, bulk actions, and background jobs

`document.read` permission does not imply `attachment.download` or `report.export`. Before issuing a signed URL, verify permissions on the actual file, parent document, and tenant. For exports, constrain the allowed **dataset** at job creation time and apply appropriate policies when downloading results.

For bulk updates, either **all resources** must satisfy the policy (all-or-nothing), or the system has a clearly designed partial-success rule, checks **each element**, and leaks no data about denied objects. Do not infer permission from the first ID and update the whole set.

Workers running under a service account with broad database privileges must still store the requesting actor, job scope, and re-evaluation rules when permissions are revoked. Do not treat a worker's technical privilege as the user's explicit allow.

## 8. Exceptions must have an Explicit Allow

### Administrators and break-glass

A system may need administrators to handle incidents, but **`admin` does not implicitly have every permission across every tenant**. If an emergency access mechanism (*break-glass*) exists, it must be a dedicated policy:

- Specify which roles/users are allowed to activate it and the tenant/resource scope.
- Require a clear reason, step-up authentication, and risk-based approval.
- Restrict actions and duration; the session must be revocable.
- Audit the real actor, reason, target object, outcome, and approver.
- Prohibit or separately control extremely sensitive actions, such as granting additional privileges.

**Valid break-glass is a controlled explicit allow**, not an exception branch saying "if PDP fails, allow admin" or "anyone with a token gets access".

### Public resources

A `public` document may be read without logging in if the system has a **clear rule** for reading resources determined to be public. Never infer that all documents are public when membership or the PDP is unavailable.

For example, an `anonymous document.read` policy permits only `visibility = public` obtained from a trusted source, never from a client-supplied value. Updating/deleting public documents still requires separate permissions.

## 9. When policies or data fail

**Deny by default must apply even when the system cannot evaluate permissions.** Common failures:

| Incident | Common mistake | Safe behavior |
| --- | --- | --- |
| PDP timeout or unreachable | "Let it pass temporarily to keep uptime" | Do not execute; log error and optionally return `503` |
| PIP fails to return owner/membership | Treat missing attribute as no prohibition | Do not grant Permit, fail closed |
| No policy for new action | Leave default route as allow | Deny until policy is defined |
| Policy returns NotApplicable | Treat NotApplicable as equivalent to Permit | Do not execute without a final Permit |
| Policy expression error | Skip failing rule and grant from any other rule | Apply defined policy combining semantics and deny when untrusted |
| Expired Permit result | Reuse cache until network recovers | Use only under clear freshness/revocation contract; otherwise deny |
| PDP returns Permit for a different request | Use it because effect = Permit | Verify subject, action, resource, tenant, expiration, and result source |
| Permit has unfulfilled obligations | Return data first, mask later | Do not execute when mandatory obligations are unmet |

There is never a reason to allow logic like:

~~~ts
// Wrong: error defaults to allow.
async function isAllowed(): Promise<boolean> {
  try {
    return await queryPdp();
  } catch {
    return true;
  }
}

// Correct principle: true only if there is a trusted final Permit.
async function isAllowedSafely(): Promise<boolean> {
  try {
    const decision = await queryPdp();
    return isTrustedFinalPermit(decision) &&
      await fulfillRequiredObligations(decision);
  } catch {
    return false;
  }
}
~~~

`queryPdp` and the verification functions in the snippet are illustrative. If an obligation must be performed in the same transaction as the action, do not split them in a way that causes side effects before success is guaranteed. **Fail closed does not require representing every error as HTTP 403**: a PDP failure may return `503` and record different telemetry from a real Deny, but neither may create out-of-policy permissions.

## 10. Explaining decisions and auditing

Explicit allow helps explain **why an action was executed**, though not every explanation should be exposed to the client.

An audit event may contain:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-88d",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-42",
  "tenantId": "T-A",
  "effect": "Permit",
  "matchedRule": "document.update.v1",
  "policyVersion": "1",
  "reasonCode": "ACTIVE_EDITOR_OWNS_DRAFT",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

The IDs and timestamp above are examples. When executing an action, you may also need to record `executionOutcome` to distinguish **Permit but update Conflict** from **Permit and operation succeeded**. In cases of impersonation/delegation, record both the real actor and the effective subject.

When denied, internal reasons can be `NO_EXPLICIT_ALLOW`, `CROSS_TENANT`, `ROLE_INSUFFICIENT`, or `POLICY_EVALUATION_ERROR`. These codes are useful for audits and tests, but public responses should not leak owner, tenant, or existence of resources the caller is not entitled to know about.

For example, the API can return `403 Forbidden` when the resource is known but permission is lacking, or `404 Not Found` to avoid disclosing existence. When the PDP errors, a `503` response may be more appropriate. Regardless of the code chosen, **decision effect** and **execution outcome** must be stored separately and accurately.

## 11. Case study exercise

Suppose a document system has the following policy:

1. A user with an `active` membership in a tenant may read `normal` documents of that tenant.
2. `restricted` documents may only be read by an active owner belonging to the tenant.
3. `document.update` grants Permit only to an active `editor` who owns a `draft` document.
4. `document.share` grants Permit only to an active `editor` who owns a `draft` document and has completed step-up; the recipient still must be checked under sharing policy.
5. `document.delete` **does not yet have** an allow rule in the current policy version.

**Data:**

| Document | Tenant | Owner | Classification | Status |
| --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | normal | draft |
| `D-2` | `T-A` | Lan | restricted | draft |
| `D-3` | `T-A` | Minh | normal | approved |
| `D-4` | `T-B` | Hoa | normal | draft |

Minh is an active `editor` in `T-A`, Lan is an active `viewer` in `T-A`, Binh is an active `editor` in `T-A`, Hoa is an active `editor` in `T-B`. Minh has completed step-up; other memberships grant no rights in tenants outside the stated scope.

| Request | Expected outcome | Rule/condition |
| --- | --- | --- |
| Minh reads `D-1` | **Permit** | Active same tenant, normal |
| Lan reads `D-1` | **Permit** | Active same tenant, normal |
| Minh reads `D-2` | **Deny** | Restricted, Minh is not owner |
| Lan reads `D-2` | **Permit** | Lan is active owner of restricted document |
| Minh edits `D-1` | **Permit** | Editor, owner, draft |
| Binh edits `D-1` | **Deny** | Same-tenant editor but not owner |
| Minh edits `D-3` | **Deny** | Already approved |
| Hoa reads `D-1` | **Deny** | No membership in `T-A` |
| Minh shares `D-1` with valid step-up | **Permit at action evaluation step**, then check recipient | `document.share` rule applies |
| Minh shares `D-1` after step-up expires | **Deny** | Missing mandatory context |
| Minh deletes `D-1` | **Deny** | No explicit allow for `document.delete` |
| Minh edits `D-1` after membership is suspended | **Deny** | Membership no longer active |
| PDP cannot read owner of `D-1` | **Do not execute** | Cannot prove ownership |

### Review questions

1. Why can a user with role `editor` not automatically call `document.delete` when no allow policy exists?
2. If an RBAC policy returns Permit while a tenant policy returns Deny, how should a system using deny-overrides handle it?
3. If the server checks ownership only for `GET /documents/:id` while the list API returns other people's restricted documents, which principle is violated?
4. Why is accepting `ownerId` or `role` from the request body insufficient to issue a Permit?
5. Why can a stale Permit result be dangerous after membership or ownership changes?
6. If a user gets Permit to update a document but the SQL command returns 0 rows because the status switched to approved, how should authorization decision and execution outcome be logged?
7. A service account has database access to all tenants; can authorization be skipped for a user's export job?

**Answer hints:**

1. Permission on `document.update` does not automatically extend to `document.delete`; absence of a rule must default deny.
2. The final outcome is **Deny** under deny-overrides with determined rule results; do not execute.
3. List/search paths must apply the same read scope on each resource, filtering before counting and pagination.
4. Those fields are unverified; subject must come from authentication, and resource and membership from trusted sources.
5. Role/owner/tenant/status can change; caches must satisfy freshness and revocation contracts, otherwise deny.
6. **Authorization = Permit**, **Execution = Conflict/NotExecuted**; do not falsely log that the action updated successfully.
7. No. The worker must preserve actor, action, tenant, and permitted resource set; technical privileges do not replace business policy.

## 12. Explicit allow testing checklist

When writing automated tests, in addition to HTTP responses, verify **no unauthorized changes**, no out-of-scope exported files, and no side effects when no Permit exists.

| Group | Cases to test | Expectation |
| --- | --- | --- |
| **No rule** | New action or undefined resource type | Deny / NotApplicable, then do not execute |
| **RBAC** | Viewer tries update, editor tries admin action | No Permit outside valid roles |
| **Ownership** | Two editors in same tenant, different owners | Only the qualifying owner can edit |
| **Tenant** | Swap document ID to another tenant | Cannot read/edit another tenant's data |
| **ABAC** | draft→approved, restricted, expired step-up | Effect changes accurately with context |
| **Revocation** | Suspended membership, ownership transferred | Old permissions cannot be used beyond policy |
| **Policy combining** | Permit from role, Deny from tenant/status | Final decision follows configured algorithm |
| **Policy failure** | Timeout, malformed response, missing attributes | Fail closed; no side effects |
| **Input tampering** | Modify `tenantId`, `ownerId`, `role` in body | Not used as basis for permission |
| **Lists & bulk** | Search/count/export/bulk update containing unauthorized items | Unauthorized objects neither leaked nor updated |
| **Side effects** | Deny share/export/download; async jobs | No unauthorized links/files/jobs created |
| **Audit** | Permit, Deny, NotApplicable, Indeterminate | Accurate subject/action/resource/effect/reason and execution result |

**A recommended regression test:** create a new endpoint without declaring a policy; invoke it with both a regular account and an admin account. The default outcome must be **not executed** until a corresponding allow rule exists. This test prevents the "new endpoint is automatically accessible" bug as the product grows.

## 13. Key Takeaways

**Explicit allow** requires every permission to have a **clear and verified basis for allowance** for the exact **subject – action – resource – context**. RBAC, ABAC, ownership, and tenant supply conditions; the server-side PEP executes only when a **trusted final Permit** exists, all mandatory obligations are handled, and data is protected at write time. **Finding no Deny is not a Permit**: missing rules, PDP/PIP failures, expired decisions, or untrusted attributes must **deny by default**. Testing must cover allowed cases, missing-policy cases, and indirect access paths to ensure permissions are never expanded unintentionally.
