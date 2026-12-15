# Default deny: Default Denial in Authorization

## 1. What is Default deny?

**Default deny** is an authorization design principle: **a request is executed only when the system determines a valid basis for granting access; if no such basis exists, the request is denied**.

In a document management application, an authenticated user An calls:

```http
GET /api/documents/D42
```

The fact that An is authenticated does **not** prove that An is allowed to read document `D42`. If the system finds no rule allowing An to read this document, the enforcement result must be **not returning the document content**. No permission is implicitly generated simply because a developer forgot to write a rule or because the object exists in the database.

A practical formulation:

```text
ALLOW if and only if:
  identity and access scope are verified
  AND an applicable policy exists for the action and resource
  AND all required grant conditions are satisfied
  AND no overriding deny condition applies

Otherwise: do not execute the protected action.
```

Here, the **default deny rule** is the foundation of an *allowlist* strategy: only explicitly permitted cases are granted access. It aligns with the principle of **least privilege**, though it does not automatically guarantee a secure system if an `ALLOW` rule is written too broadly or if an API path bypasses checks.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, default deny helps learners enforce authorization across **subject – action – resource – context**, combining RBAC, ABAC, object-level permissions, tenants, policy governance, auditing, and testing for vulnerabilities such as BOLA/IDOR.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **default deny**, **explicit deny**, **deny-overrides**, and **fail-closed**.
2. Explain `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE` results in policy evaluation.
3. Write policies that only permit defined combinations of subject, action, resource, and context.
4. Enforce decisions safely on the server, even when encountering a new action, an invalid resource, or a failing dependency.
5. Build a test suite proving that any request without a valid `PERMIT` causes no unauthorized data access or modification.

## 2. How does default deny differ from other concepts?

| Concept | Meaning | Example |
| --- | --- | --- |
| **Default deny** | If there is no valid `PERMIT` basis after applying policies, do not execute | A new `document:archive` action has no allow rule yet |
| **Explicit deny** | A rule actively declares denial when a defined condition is true | `resource.tenantId != activeTenantId` |
| **Deny-overrides** | Combining algorithm: an applicable `DENY` rule can take precedence over `PERMIT` rules | `admin` can read in general but is blocked for resources in another tenant |
| **Fail-closed** | When the authorization check errors or lacks critical data, do not execute the action | Membership service timeout makes it impossible to determine permissions |
| **Least privilege** | Grant only the minimum permissions needed for the task | `viewer` can read but cannot export or delete |

These terms support one another but are **not identical**.

**Default deny** answers the question "what if there is no allow rule?". **Explicit deny** expresses a specific denial condition. **Deny-overrides** determines how multiple rules combine. **Fail-closed** describes the safe behavior of an enforcement point when permissions cannot be checked reliably.

A system can use default deny without many explicit `DENY` rules: `PERMIT` rules are narrowly specified and all remaining cases are blocked. Conversely, having many `DENY` rules is still dangerous if the system defaults to allowing cases that match no rule.

### Comparison example of three denial decisions

Suppose there is a policy: "An editor may update draft documents they own within their tenant."

| Scenario | Why is updating not allowed? | Scenario type |
| --- | --- | --- |
| `viewer` tries to update a draft document | No `PERMIT` rule exists for the viewer's action | Default deny |
| `editor` updates a document belonging to another tenant | Cross-tenant blocking rule applies | Explicit deny |
| Valid `editor`, but the system fails to load membership | Cannot determine permissions due to dependency failure | Fail-closed at PEP; evaluator may report `INDETERMINATE` |

In all three cases, **the document is not modified**. However, the system needs to preserve the reason for operations and auditing.

## 3. Default deny in policy decisions

A full-featured policy engine can return four decision types, commonly seen in models such as XACML:

| Rule/policy decision | Interpretation | Behavior at the enforcement point |
| --- | --- | --- |
| `PERMIT` | A basis for granting access has been determined | Can execute if this is the valid final decision and all obligations/execution conditions are met |
| `DENY` | A basis for denial exists | Do not execute |
| `NOT_APPLICABLE` | The rule or policy under evaluation does not apply to the request | Combine other policies; if there is no final `PERMIT`, do not execute |
| `INDETERMINATE` | An evaluation error or missing required fact prevents reaching a conclusion | Do not execute; log and handle the evaluation error |

**`NOT_APPLICABLE` is not synonymous with `DENY` at the individual rule level.** For example, an `invoice:read` policy receives a `document:update` request: that policy is irrelevant. The engine can still evaluate another policy meant for `document:update`. Default deny is applied after combining policies to decide that **there is no final grant of permission**.

**`INDETERMINATE` is not synonymous with `DENY` in evaluation records.** For example, the PIP loses connection while fetching MFA status: it is impossible to know whether MFA was satisfied. The PEP must still block execution, but logs must distinguish a system failure from a user genuinely lacking permission.

The final result also depends on combining algorithms such as `deny-overrides`, `permit-overrides`, `first-applicable`, and the engine's error handling. Do not use the slogan "default deny" to assume every `DENY` rule wins in every engine. You must clearly define the **combining semantics**, the default for policy sets, and PEP behavior.

### Abbreviated decision table

```text
Result of a single policy:
  PERMIT          -> candidate for allowance, still subject to policy combination
  DENY            -> denial according to policy
  NOT_APPLICABLE  -> check other policies, not treated as PERMIT
  INDETERMINATE   -> report evaluation error, not treated as PERMIT

After the combination step:
  ONLY a valid final PERMIT decision -> PEP may execute
  ALL other cases                    -> PEP does not execute
```

## 4. Placing default deny in the subject – action – resource – context model

A complete authorization question has the form:

```text
can(subject, action, resource, context) ?
```

| Component | Question to verify | Illustrative facts |
| --- | --- | --- |
| **Subject** | Who is requesting? Is the entitlement still valid? | `userId=u17`, active membership, role `editor` in `T1` |
| **Action** | What do they want to do? | `document:read`, `document:update`, `document:export` |
| **Resource** | On which object? | `D42`, belongs to `T1`, status `draft`, classification `internal` |
| **Context** | What are the current conditions? | Server-verified active tenant, MFA session, timestamp |
| **Policy** | Which combinations are allowed? | Editor may only edit their own drafts within the tenant |

Default deny requires not skipping these critical components:

- **Having permission on a resource type** does not mean having permission on every **specific object**. The `document:read` permission still requires checking ID, owner/ACL, classification, and tenant.
- **Having a role** in tenant A does not create the same role in tenant B.
- **Being logged in** only proves authentication succeeded; there is no authorization for a specific action yet.
- **Having read permission** does not imply permission to update, export, or delete; new actions require explicit rules.
- **Client-supplied values** such as `isAdmin`, `role`, `tenantId`, `mfaVerified` are not inherently trustworthy.

Default deny is only meaningful when the system establishes **enforcement points**: a correct rule in a design document cannot block a request if an API, GraphQL resolver, background job, or file download path bypasses authorization.

## 5. Example default deny rules for a document application

Suppose the application has tenants `T1` and `T2`, roles `viewer`, `editor`, `admin`, and a `document` resource with `tenantId`, `ownerId`, `status`, `classification`.

Illustrative business policy:

1. Only consider subjects with an **active membership in the verified tenant**.
2. The document must belong to that tenant and must not be deleted.
3. For `internal` documents, any member with one of the three roles above is allowed `document:read`.
4. For `restricted` documents, only `admin` with a valid MFA session is allowed `document:read`.
5. `editor` is allowed `document:update` when the document is `draft` and they are the owner; `admin` in the tenant is allowed to update `draft` documents.
6. `document:export` is reserved exclusively for `admin` with a valid MFA session.
7. Remaining actions, including `document:delete`, **are not granted** in this illustrative policy.

### Outcomes for different requests

| Request | Outcome | Cause |
| --- | --- | --- |
| Viewer in `T1` reads `internal` document of `T1` | `PERMIT` | Matches read rule |
| Viewer in `T1` reads `restricted` document | Not allowed | No matching `PERMIT` rule |
| Admin in `T1` reads `restricted` document of `T1`, valid MFA | `PERMIT` | Meets all conditions |
| Admin in `T1` reads `restricted` document of `T2` | Not allowed | Tenant boundary blocks access |
| Editor in `T1` edits a draft they own | `PERMIT` | Correct role, owner, status, and tenant |
| Editor edits a published document | Not allowed | No rule for this status |
| Admin in `T1` requests `document:delete` | Not allowed | Action has no allow rule yet |
| Authorized admin, but PIP fails to load membership state | Execution disallowed | Evaluation error: handled safely, may report `INDETERMINATE` |

If product requires admins to delete documents, you must design a **separate action, conditions, and test suite** for `document:delete`. Do not bundle delete permission into `document:update` or infer it from the role name `admin`.

### Illustrative YAML example

```yaml
# Policy pseudocode, not directly executable syntax for a specific engine.
id: document-access
version: 1
scope: tenant
defaultEffect: DENY
combiningAlgorithm: deny-overrides

rules:
  - id: deny-cross-tenant
    effect: DENY
    when: >-
      resource.tenantId != context.activeTenantId
      or subject.membership.tenantId != context.activeTenantId
  - id: deny-inactive-member
    effect: DENY
    when: subject.membership.active != true
  - id: allow-internal-read
    effect: PERMIT
    action: document:read
    when: >-
      resource.status != deleted
      and resource.classification == internal
      and subject.membership.role in [viewer, editor, admin]
  - id: allow-restricted-read
    effect: PERMIT
    action: document:read
    when: >-
      resource.status != deleted
      and resource.classification == restricted
      and subject.membership.role == admin
      and context.mfaVerified == true
  - id: allow-draft-update
    effect: PERMIT
    action: document:update
    when: >-
      resource.status == draft
      and (
        subject.membership.role == admin
        or (
          subject.membership.role == editor
          and resource.ownerId == subject.id
        )
      )
  - id: allow-export
    effect: PERMIT
    action: document:export
    when: >-
      resource.status != deleted
      and subject.membership.role == admin
      and context.mfaVerified == true
```

In a concrete engine, **the scope of `DENY` rules, policy combination, and handling of missing values must be precisely defined**. If `resource.tenantId` fails to load, the "cross-tenant" condition must not default to `false` and proceed to `PERMIT`. The YAML example only expresses the idea; implementation must map it to the chosen engine and test it in practice.

## 6. Server-side default deny enforcement flow

**PEP (Policy Enforcement Point)** is where the authorization result is enforced, typically at an API, service method, or data gateway. **PDP (Policy Decision Point)** evaluates policies and returns a decision. **PIP (Policy Information Point)** provides facts such as membership and document attributes. **PAP (Policy Administration Point)** manages and publishes policies.

```mermaid
flowchart TD
    A["Client requests an action on a resource"] --> B["PEP authenticates subject and tenant"]
    B --> C["Load membership, resource, context from trusted sources"]
    C --> D{"Are required facts valid?"}
    D -->|No| E["Evaluation error / do not execute"]
    D -->|Yes| F["PDP evaluates rules and combines policies"]
    F --> G{"Final decision = valid PERMIT?"}
    G -->|Yes| H["PEP executes action with appropriate constraints"]
    G -->|No| I["PEP blocks action"]
    E --> J["Log error / audit"]
    I --> J
    H --> J
```

The optimal order may vary by architecture. A system can block early if the user or tenant cannot be authenticated, before loading the resource. However, **no error branch is ever allowed to execute the action**.

### TypeScript example: permitting only defined cases

The following types are an illustrative model. Input data must be validated at runtime when fetched from sessions, databases, and other services.

```ts
type Role = "viewer" | "editor" | "admin";
type Decision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "deleted";
  classification: "internal" | "restricted";
};

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type AuthzInput = {
  subjectId: string;
  action: string;
  activeTenantId: string;
  membership: Membership | null;
  resource: Document | null;
  mfaVerified: boolean;
};

function authorizeDocument(input: AuthzInput): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const permit = (reason: string): Decision => ({ effect: "PERMIT", reason });
  const { subjectId, action, activeTenantId, membership, resource, mfaVerified } = input;

  // Baseline conditions applied to every protected action.
  if (membership?.active !== true) return deny("no-active-membership");
  if (!resource || resource.status === "deleted") return deny("missing-resource");
  if (membership.role !== "viewer" && membership.role !== "editor" &&
      membership.role !== "admin") return deny("invalid-role");
  if (resource.status !== "draft" && resource.status !== "published") {
    return deny("invalid-resource-status");
  }
  if (resource.classification !== "internal" &&
      resource.classification !== "restricted") {
    return deny("invalid-classification");
  }
  if (membership.tenantId !== activeTenantId ||
      resource.tenantId !== activeTenantId) {
    return deny("tenant-mismatch");
  }

  // No default PERMIT branch when encountering a new action.
  switch (action) {
    case "document:read":
      if (resource.classification === "internal") {
        return permit("internal-read");
      }
      if (resource.classification === "restricted" &&
          membership.role === "admin" && mfaVerified === true) {
        return permit("restricted-read");
      }
      break;

    case "document:update":
      if (resource.status !== "draft") break;
      if (membership.role === "admin" ||
          (membership.role === "editor" && resource.ownerId === subjectId)) {
        return permit("draft-update");
      }
      break;

    case "document:export":
      if (membership.role === "admin" && mfaVerified === true) {
        return permit("admin-export-with-mfa");
      }
      break;
  }

  // Unknown action, insufficient role, or unmet condition grants no permission.
  return deny("no-permit-rule-matched");
}
```

This is a **two-outcome business evaluator** after data has been validated. A policy engine may additionally support `NOT_APPLICABLE` and `INDETERMINATE`; at this layer, they must never turn into `PERMIT`.

**Implementation note:** TypeScript does not automatically protect a program from invalid data types at runtime. Adapters loading membership/resources must validate role, status, classification, and tenant; missing values, invalid values, or PIP errors must halt authorization. If using a four-outcome evaluator, attribute source failures should be reported as evaluation errors rather than conflated with membership genuinely not existing.

### API example: PEP enforces check before returning data

```ts
async function readDocument(request: Request, documentId: string) {
  const session = await requireAuthenticatedSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);

  let membership: Membership | null;
  let document: Document | null;
  try {
    // Query functions throw when the data source is unavailable.
    membership = await loadCurrentMembership(session.userId, activeTenantId);
    document = await findDocumentInTenant(documentId, activeTenantId);
  } catch (error) {
    await auditEvaluationError({
      subjectId: session.userId,
      action: "document:read",
      resourceId: documentId,
      reason: "attribute-source-unavailable",
    });
    // Do not treat dependency failure as a grant or missing membership.
    throw new ServiceUnavailableError();
  }

  const decision = authorizeDocument({
    subjectId: session.userId,
    action: "document:read",
    activeTenantId,
    membership,
    resource: document,
    mfaVerified: session.mfaVerified,
  });
  await auditAuthorizationDecision({
    subjectId: session.userId,
    action: "document:read",
    resourceId: documentId,
    tenantId: activeTenantId,
    ...decision,
  });

  if (decision.effect !== "PERMIT" || !document) {
    throw new NotFoundError(); // Example choice to conceal object existence.
  }
  return toAuthorizedDocumentView(document);
}
```

`loadCurrentMembership` returns `null` only when it has successfully verified that no membership exists; connection errors must **throw**. Similarly, `findDocumentInTenant` must query with a tenant constraint; never let the client decide `activeTenantId` or `mfaVerified`. `toAuthorizedDocumentView` returns only the fields permitted to be read.

If using an evaluator that may throw exceptions, the PEP must catch evaluation errors at the appropriate layer and **return no data**. Read documents must also be consistent with the checked data; for write operations or resources changing tenants, consider transactions, re-checks, or conditional updates at execution time.

## 7. How does default deny apply to RBAC, ABAC, and object permissions?

| Permission model | Grant condition | If missing or mismatched |
| --- | --- | --- |
| **RBAC** | Subject has role and permission for exact action and scope | Do not infer permission from a similar role or another tenant's role |
| **ABAC** | Subject/resource/context attributes satisfy policy | If required attributes are untrusted, grant no permission |
| **ACL** | Valid relationship/share exists on the specific resource | Do not infer permission from another object of the same type |
| **ReBAC** | Valid owner/collaborator relationship with target resource | Do not assume parent/child relationships always create inheritance |
| **Multi-tenant** | Membership and resource both belong to the verified tenant | Block cross-tenant access even if role is `admin` |
| **Field-level** | Subject has permission to edit/read the specific field | Do not return or edit sensitive fields just because object access is allowed |

An example of **field-level default deny**: a user has `employee:read` to view colleague profiles but has not been granted permission to read `salary`. The API must use a policy-driven projection/serializer rather than returning the entire record and relying on the frontend to hide the salary column.

For **update**, a client sending `{ "ownerId": "u17" }` or `{ "isAdmin": true }` does not create permission to change ownership or escalate privileges. Fields not permitted for updates via that action must be rejected using an allowlist and dedicated policy. Default deny protects fields only when **the enforcement point actually checks the field/action**.

## 8. Default deny for lists, search, file downloads, and background jobs

A common vulnerability is protecting the single-object view endpoint while forgetting other paths to the same data.

### Lists and pagination

Suppose a user can view `internal` documents of tenant `T1`; if they are an admin with MFA, they can also view `restricted` documents. An illustrative query:

```sql
-- Execute only after the server has verified active tenant membership.
SELECT id, tenant_id, owner_id, status, classification
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND status <> 'deleted'
  AND (
    classification = 'internal'
    OR (
      classification = 'restricted'
      AND :is_tenant_admin = TRUE
      AND :mfa_verified = TRUE
    )
  )
ORDER BY id
LIMIT :page_size;
```

The `is_tenant_admin` parameter must be derived from trusted membership; `verified_tenant_id` is server-verified. This filter rule must be **equivalent to the read policy**. Paginate *only after* filtering permissions; also control `count`, search suggestions, statistics, and exports to avoid leaking metadata of forbidden resources.

### File download URLs and direct access

Attachments, PDFs, CSV data exports, object-storage URLs, and `/download` endpoints are all paths to resources. Default deny requires download permissions to have clear rules and checks at the appropriate time. Signed URLs, if used, must have appropriate scope, expiration, and revocation capabilities; hard-to-guess URLs do not replace policy.

### Bulk operations and background jobs

With `bulk-export`, `bulk-update`, or background processing, each resource may belong to different tenants, owners, and statuses. You must check **each resource and action** or use a proven-equivalent filter. Service accounts/workers may have their own policies, but must not implicitly bypass the data boundaries of the user who initiated the task.

## 9. Fail-closed when data is missing or check components error

Default deny works when every check failure leads to non-execution:

| Incident | Safe handling | Must distinguish in logs |
| --- | --- | --- |
| No rule for new action | Do not execute | No allow rule |
| Membership lookup succeeds but does not exist | Do not execute | Permission not granted |
| PIP timeout, cannot load membership | Do not execute, return appropriate error | Dependency error, not user definitely lacking permission |
| Failed to load policy version | Do not execute | Policy configuration/distribution error |
| Resource does not exist or is outside tenant | Do not return data | Search/scope result, avoid disclosing object |
| Policy engine returns `INDETERMINATE` | Do not execute | Evaluation error and reason code |
| Cache holds `PERMIT` after revocation | Respect designed TTL and invalidation | Stale permission, cache/version mismatch |

Avoid the following buggy code:

```ts
// WRONG: permission check error turns into allow.
async function unsafeCheck(request: unknown): Promise<boolean> {
  try {
    return await authorizationService.isAllowed(request);
  } catch {
    return true;
  }
}
```

Safer code distinguishes **not allowed** from **unable to evaluate**:

```ts
async function enforceAuthorization(request: AuthzRequest): Promise<void> {
  let decision: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  try {
    decision = await authorizationService.evaluate(request);
  } catch (error) {
    await auditAuthorizationFailure(request, "evaluation-error");
    throw new ServiceUnavailableError();
  }

  if (decision === "INDETERMINATE") {
    await auditAuthorizationFailure(request, "indeterminate");
    throw new ServiceUnavailableError();
  }
  if (decision !== "PERMIT") {
    throw new ForbiddenError();
  }
}
```

Here `AuthzRequest` and the services used are illustrative contracts. In a real system, you must also validate the structure of the decision, policy version, scope, and all mandatory obligations before executing. A cached `PERMIT` does not stay valid forever; you must design TTL, cache key partitioning by subject/action/resource/tenant/context, and revocation mechanisms.

**Fail-closed does not mean every error must return HTTP `403`.** When unauthenticated, APIs typically use `401`; when evaluated and denied, `403` or `404` may be used to avoid disclosing objects; evaluation failures may use `500`/`503`. The mapping must be consistent, while the invariant remains that **no protected action is executed without a valid final `PERMIT`**.

## 10. Common mistakes that break default deny

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `true` when no rule matches | New actions are allowed before a policy exists | Default `DENY`, return `PERMIT` only from valid rules |
| Protecting only the UI or buttons | Direct API calls still gain access | Place PEP on the server and all data access points |
| Checking `isAuthenticated` instead of object permission | BOLA/IDOR: swapping IDs to view/edit others' data | Check subject, action, resource, and context |
| Unscoped `admin` role | Tenant T1 admin affects tenant T2 | Bind role/membership to tenant and match against resource |
| Missing attribute defaults to an allowing value | Missing `classification` interpreted as `internal` | Validate schema, handle `INDETERMINATE`/fail-closed |
| Using `permit-overrides` accidentally overrides deny rules | Broad `ALLOW` rule weakens safeguards | Define rule combination, write conflict tests |
| Skipping field/update checks | Content editor changes `ownerId`/`tenantId` | Allowlist and separate actions for sensitive fields |
| Dependency error returns `ALLOW` | PIP/PDP failure becomes a bypass | Catch errors without granting access, log and alert |
| Permission cache lives too long | Revoked permissions remain active | Version/TTL/invalidation and re-check for sensitive actions |
| Check-then-write lacks conditional guard | Resource changes tenant/status between check and write | Transactions, version checks, appropriate write conditions |
| Testing only valid requests | Misses cross-tenant access or undefined action bugs | Test `DENY` matrix and evaluation error cases |

A default deny policy **does not automatically solve all vulnerabilities** such as CSRF, injection, missing validation, or log leaks. Those protective layers must still exist; default deny focuses on **not granting permissions without a policy basis**.

## 11. Auditing, operations, and policy changes

Policies should be managed with **ID, version, scope, owner, and an approval process**. Whenever adding a role, action, or resource type, verify both newly opened permissions and requests that continue to be blocked.

For each decision, internal logs can record:

```json
{
  "subjectId": "u17",
  "action": "document:export",
  "resourceType": "document",
  "resourceId": "D42",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "no-permit-rule-matched",
  "policyId": "document-access",
  "policyVersion": "v1"
}
```

Do not log tokens, MFA secrets, or document contents. Detailed reason codes should stay in internal audits when publicizing them might reveal the existence of a resource or sensitive rules.

A system can monitor signals such as:

- **Abnormal spike in `DENY`:** may indicate a policy change, client bug, or invalid access attempts.
- **Spike in `NOT_APPLICABLE`:** may indicate a new action/resource without an attached policy.
- **Spike in `INDETERMINATE`:** usually indicates attribute source errors, policy version issues, or evaluation errors.
- **`DENY → PERMIT` transitions when releasing a new version:** must be reviewed by a human because they expand permissions.

At the **PAP**, each approved policy should have an immutable version; the **PDP** must know which version it is evaluating; the **PEP** must block if there is no valid decision. Role/ACL changes at the PIP need synchronization and revocation mechanisms designed so stale permissions do not persist too long.

## 12. Default deny test suite

From the document policy in section 5, the following cases need both unit tests for the evaluator and integration tests through the API:

| Test case | Input / scenario | Expected outcome |
| --- | --- | --- |
| Valid `internal` read | Active viewer, same-tenant document, not deleted | `PERMIT` |
| `restricted` read lacking role | Same-tenant viewer, valid MFA | Not allowed |
| `restricted` read lacking MFA | Same-tenant admin, MFA `false` | Not allowed |
| Valid `restricted` read | Same-tenant admin, MFA `true` | `PERMIT` |
| Owner draft edit | Editor, same-tenant draft document, matching owner | `PERMIT` |
| Non-owner draft edit | Editor, `ownerId` differs from subject | Not allowed |
| Edit published document | Same-tenant admin, `published` document | Not allowed |
| Cross-tenant access | T1 admin, T2 document | Not allowed, no data leaked |
| Inactive membership | Role still named but `active=false` | Not allowed |
| Undeclared new action | `document:archive` | Not allowed |
| Invalid action type/name | Client sends arbitrary action string | Validation rejects or default deny |
| Non-existent resource | Valid lookup returns `null` | Not allowed |
| Missing trusted classification | PIP returns invalid data | Do not grant, log data error |
| PIP/PDP timeout | Evaluation service fails | Do not execute; log error |
| Bulk update | Subset of objects permitted, rest forbidden | No forbidden objects modified |
| Revoked permission | Membership lost rights, cache holds old decision | Do not grant beyond approved revocation strategy |
| Direct file download API | No read permission on parent resource | Do not return file content |
| Conflicting rules | Broad `PERMIT` and matching tenant/scope `DENY` | Follows defined combining rule; does not bypass guardrails |

### Security invariants to verify

```text
For every request:
  if there is no valid final PERMIT,
  protected resources and data are neither accessed nor modified.

For every subject with membership only in T1:
  no action may affect a resource belonging only to T2,
  unless an explicit, valid cross-tenant sharing policy exists.

For every new action without a granted rule:
  the default enforcement outcome is denial.
```

**Property-based testing** can be used to generate many combinations of subject, action, resource, and context, not just a few fixed IDs. For write operations, besides checking the HTTP status, **re-read the database** to confirm denied requests did not alter data, status, version, or ownership.

## 13. Applied exercise: ticket update authorization

A support ticket system has two tenants `A`, `B`. A ticket has attributes `id`, `tenantId`, `assigneeId`, `status`, `classification`, `version`. Roles: `agent`, `lead`, `auditor`.

Business requirements:

1. `agent` is allowed `ticket:update-description` when the ticket belongs to their tenant, is assigned to them, and is `open`.
2. `lead` is allowed `ticket:assign` on same-tenant `open` tickets; the new assignee must have a valid membership in that tenant.
3. `auditor` is only allowed `ticket:read` within their tenant; `restricted` tickets require a verified MFA session.
4. No one may edit a `closed` ticket via normal update actions.
5. The action `ticket:delete` is not yet supported by the product, so no role may execute it.

**Practice prompt:** write a policy table describing explicit `PERMIT` rules for each action; state conditions blocking cross-tenant access and revoked memberships; identify which attributes must be read from the server; design handling when the ticket or membership fails to load; write at least eight test cases, including an unknown action, a payload attempting to alter `tenantId`, missing MFA, and a policy service timeout.

**Self-check hints:** `lead` does not automatically get to delete tickets; `agent` cannot change `assigneeId` via the description update API; `auditor` has read permission, not edit permission; `tenantId` must be verified from the real resource. Cases where the engine cannot evaluate must **block execution and report an appropriate error**, whereas cases where facts clearly show insufficient permission are denied by policy.

## 14. Key Takeaways

**Default deny** means **no permissions are granted implicitly**: without a valid final `PERMIT` decision, the PEP must not execute the action on the resource. It must be combined with server-side checks of subject, action, object, context, and tenant boundaries. **Explicit deny**, policy combining algorithms, and **fail-closed** provide complementary mechanisms; distinguish them to log and handle errors accurately. When adding a new action, resource, or role, start from **no permissions**, opening only cases that have been thoroughly specified and tested.
