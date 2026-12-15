# API endpoint policy: Designing authorization policies for each API endpoint

## 1. What is an API endpoint policy?

An **API endpoint policy** is a set of rules defining **who is allowed to invoke which function through an endpoint**, on **which resource**, in **which tenant and context**, along with how the system enforces the decision on the server. An endpoint is not just a URL; it consists of at least the **HTTP method, route pattern, API version, and business action** executed by the handler.

For example:

```http
GET  /api/v1/tenants/T1/documents/D42
POST /api/v1/tenants/T1/documents/D42/publish
```

Both requests refer to document D42, yet **do not share the same permission**. `GET` typically maps to `document:read`, whereas `POST .../publish` maps to `document:publish` — a state-transition action that may require a reviewer, MFA, and the rule that the creator cannot self-approve.

An API with valid authentication that only checks `isLoggedIn()` on both routes can still suffer from **Broken Function Level Authorization (BFLA)**: a user who can read documents can also invoke the publish function. If it checks the function properly but omits document scope, it can suffer from **Broken Object Level Authorization (BOLA/IDOR)**. If it returns or modifies unauthorized fields, it can have a **field-level authorization** flaw.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson uses the **subject – action – resource – context** model as its foundation, combining RBAC, ABAC, ACL/ReBAC, object/tenant-level permissions, authorization decisions, and server-side enforcement.

### Learning objectives

After studying this lesson, readers will be able to:

1. Distinguish **endpoint policy**, **business action**, **resource policy**, **tenant isolation**, and authentication.
2. Design an auditable catalog of endpoint → action → resource → authorization conditions.
3. Apply **default deny**, least privilege, and separate function/object/field checks in a trusted order.
4. Build a server-side PEP and a PDP evaluator based on role, owner, tenant, state, MFA, and SoD.
5. Identify bypasses via route aliases, API versions, method overrides, HEAD/OPTIONS, GraphQL/RPC, and background jobs.
6. Ensure list/create/bulk/update/export/stream share the same policy without leaking metadata or causing unauthorized side effects.
7. Build positive/negative tests and audit evidence for policy changes as well as executed actions.

## 2. An endpoint is not synonymous with a permission

An endpoint is the **entry point** of a function; a permission represents the **business capability** required to invoke that function. You should not treat `GET`, `POST`, `PUT`, `PATCH`, `DELETE` as the entire permission policy.

| Concept | Example | Role |
| --- | --- | --- |
| Endpoint | `POST /documents/:id/publish` | HTTP entry point |
| Route ID | `document.publish.v1` | Stable identifier of the matched handler |
| Business action | `document:publish` | Action that must be authorized |
| Subject | `reviewer@T1` | Actor with verified identity/role |
| Resource | `document D43@T1` | Authoritative object from the data source |
| Context | MFA, state, time, purpose | Additional conditions |
| Policy decision | `PERMIT` or `DENY` | Conclusion after evaluating rules |
| PEP | Middleware/domain service/worker | Blocks or executes the action |

Another example:

```http
POST /documents                 -> document:create
POST /documents/D43/publish     -> document:publish
POST /documents/D43/export      -> document:export
POST /documents/D43/share       -> document:share
```

All four use `POST` yet have different privilege levels. Conversely, an API may have multiple routes/verbs performing the **same business action**; these paths require equivalent policies, and no alias may be overlooked.

### When does a single endpoint have multiple actions?

With a generic RPC endpoint such as `POST /rpc`, the body may select operation `publishDocument` or `readDocument`. If there is only a single generic rule `rpc:invoke`, users can invoke sensitive operations. You must map the **operation confirmed by the parser/dispatcher** to a specific action before execution.

Do not let the client self-grant permissions by sending:

```json
{"action": "document:read", "operation": "publishDocument"}
```

The backend must use the **action of the actual handler**, not a favorable action label claimed in the body.

## 3. Four authorization questions for a request

From request to decision, the API must answer:

1. **Subject:** who is the real caller or workload, and do they have valid tenant membership/entitlement?
2. **Action:** what is the handler actually about to do, and is that action explicitly declared?
3. **Resource:** which object or collection/parent is affected, and which tenant/owner/state does the authoritative object belong to?
4. **Context:** what required conditions apply, such as MFA, environment, time, purpose, policy version, or approval limits?

```text
authorize(
  subject = verifiedPrincipal,
  action = "document:publish",
  resource = authoritativeDocument("D43"),
  context = {
    tenantId: verifiedActiveTenant,
    mfaVerified: trustedMfaState,
    requestPurpose: serverValidatedPurpose
  }
)
```

**Authentication differs from authorization:** a signed, unexpired token proves part of the identity/grants issued, but does not guarantee the user is allowed to publish D43. `document:publish` is a decision based on **permission, tenant, object state, owner, and context at the time required**.

### Things that must not be assumed

- All `GET` routes are public; a `GET` may read PII.
- All `POST` routes are admin-only; some `POST` routes are non-sensitive and some `POST` routes are highly sensitive.
- Having `document:read` also grants `document:export`, `document:share`, or `document:delete`.
- Having the `tenant_admin@T1` role allows operating on T2 objects.
- An object not found in the tenant means it is safe to reload by unrestricted ID to "check".
- The frontend hid the publish button, so the server does not need to check.

## 4. Running example: Multi-tenant SaaS document API

Suppose a document management service has tenants `T1` and `T2`.

| User | Verified tenant/role | Key relationship |
| --- | --- | --- |
| An | `viewer@T1` | Can read published documents of T1 |
| Binh | `editor@T1` | Creator of D42 and D43 |
| Chi | `reviewer@T1` | Can review and publish documents in `in_review` |
| Dung | `viewer@T2` | Has permissions only in T2 |

| Document | Tenant | State | Creator | Classification |
| --- | --- | --- | --- | --- |
| D42 | T1 | `draft` | Binh | `internal` |
| D43 | T1 | `in_review` | Binh | `internal` |
| D44 | T1 | `published` | Binh | `internal` |
| D90 | T2 | `published` | Dung | `internal` |

Illustrative business policy:

- `viewer` reads **published** documents in the tenant; cannot read drafts or under-review copies.
- `editor` creates documents in the tenant, reads/edits drafts **created by themselves**, and submits drafts for review.
- `reviewer` reads `in_review` documents and publishes them if not the creator; publishing requires **valid MFA**.
- `tenant_admin` (if granted) administers sharing under a separate policy; does not bypass SoD or tenant isolation.
- Every action runs only within `verifiedTenantId` whose membership is verified by the server; `deleted` documents are not returned through normal endpoints.
- `export`, `delete`, and `share` require separate policies and are **not automatically inferred from read**.

This is **a learning model**, not a default rule for every product. Real organizations must define who can view items in review, how sharing works, and how restricted documents are handled.

## 5. Endpoint → action → resource catalog

A central catalog helps detect endpoints missing guards and serves as a basis for developing tests:

| Sample endpoint/route | Business action | Target under check | Key conditions |
| --- | --- | --- | --- |
| `GET /tenants/:tid/documents` | `document:list` | Collection in tenant | Membership, return only permitted objects |
| `POST /tenants/:tid/documents` | `document:create` | Collection/tenant | Editor role, verified tenant |
| `GET /tenants/:tid/documents/:id` | `document:read` | Authoritative document | Tenant + role/owner + state |
| `PATCH /tenants/:tid/documents/:id` | `document:update-content` | Authoritative document | Creator/editor, draft, field allowlist |
| `POST /tenants/:tid/documents/:id/submit` | `document:submit-review` | Authoritative document | Creator/editor, draft |
| `POST /tenants/:tid/documents/:id/publish` | `document:publish` | Authoritative document | Reviewer, in_review, not creator, MFA |
| `POST /tenants/:tid/documents/:id/export` | `document:export` | Authoritative document | Separate export permission and field policy |
| `PATCH /tenants/:tid/documents/:id/acl` | `document:share` | Document + grant target | Separate share management policy |
| `DELETE /tenants/:tid/documents/:id` | `document:delete` | Authoritative document | Separate delete permission, state/legal hold |

Every endpoint does not necessarily require **a new permission**; what matters is avoiding lumping actions with **different risks and decisions** into one overly broad permission. A `GET` route may be `document:read`, whereas `GET /documents/:id/audit` may require a separate `document:audit:read`.

### Why record the resource type as well?

`document:create` has no existing `documentId`. The decision must evaluate the **tenant/collection or parent project**, and the new object must have its tenant assigned from a server source. If middleware requires looking up an object by `id` for every route, it will fail to protect create properly.

`document:list` also has no single ID; results must be **filtered by the object-level predicate before count, sort, and pagination**. Allowing entry into the endpoint does not mean viewing every row in the tenant.

## 6. Policy combining RBAC, ABAC, ReBAC, and tenant scope

No single model solves every layer on its own:

| Layer | Question | Example |
| --- | --- | --- |
| **RBAC** | Which role has the function? | `reviewer → document:publish` |
| **ABAC** | Do resource/context attributes satisfy conditions? | `status=in_review`, MFA=true |
| **Object-level ACL/ReBAC** | Does the subject have a relationship with the object? | Creator of D42; team share for D44 |
| **Tenant isolation** | Is the permission within the right tenant scope? | `role@T1` does not grant access to D90@T2 |
| **Field-level authorization** | Which fields may be read/modified? | Disallow PATCHing `tenantId`, `createdBy`, `approvalBy` |
| **SoD** | Can the person doing the prior step do the next step? | Creator cannot self-publish |
| **PEP/PDP/PIP** | Is the decision enforced from trusted data? | PEP proceeds only on a valid `PERMIT` |

Example publish expression:

```text
canPublish(actor, document, ctx) =
  authenticated(actor)
  AND activeMembership(actor, ctx.verifiedTenantId)
  AND hasPermission(actor, "document:publish", ctx.verifiedTenantId)
  AND document.tenantId == ctx.verifiedTenantId
  AND document.status == in_review
  AND document.createdBy != actor.id
  AND trustedMfaVerified(ctx) == true
  AND noMandatoryDeny
```

Even if Chi holds `reviewer@T1`, `POST /.../D90/publish` cannot succeed because D90 belongs to T2; even though Binh is editor/creator of D43, Binh cannot self-publish because they lack reviewer and violate SoD under the example.

## 7. Default deny and policy for undeclared routes

**Default deny** means only routes/operations that are registered **and** have a `PERMIT` decision from the appropriate policy may execute. Forgetting to declare a route must never be treated as a "public route".

```text
If route has no authz descriptor
  => do not invoke protected handler.

If subject cannot be authenticated
  => do not invoke protected handler.

If PDP returns DENY, NOT_APPLICABLE, INDETERMINATE, or error
  => do not execute protected action.

Only when PDP returns a valid final PERMIT
  => execute handler with scope and field constraints.
```

For **intentionally public** endpoints (for example, a health check page disclosing no data), declare `access: public` explicitly and review the output content. Do not use "missing policy configuration" as a signal for public access.

### Deny does not always mean returning HTTP 403

| Case | Common behavior |
| --- | --- |
| Missing authentication | `401` per authentication mechanism |
| Authenticated but lacking permission | `403`, or `404` to avoid leaking the object |
| Object not within tenant scope | Typically `404`/generic message |
| Policy/PIP failure, unable to verify | `500`/`503` depending on API, do not execute |
| Object version/state changed | `409` or contract-appropriate response |
| Intentionally public behavior | Run the handler explicitly marked public |

**Fail closed** is about **not disclosing data / not executing side effects**, not forcing every error to be `403`. Internal reason codes and audits must also be protected so they do not leak the existence of T2 objects.

## 8. Server-side evaluation sequence and trusted sources

```mermaid
flowchart TD
    A["Request enters API"] --> B["Router matches route ID and effective HTTP method"]
    B --> C{"Policy descriptor exists?"}
    C -->|No| D["Default deny; do not run handler"]
    C -->|Yes| E["Authenticate principal or explicit public rule"]
    E --> F["Verify tenant and membership on server"]
    F --> G["Load scoped resource/parent from PIP"]
    G --> H["PDP evaluates action, role, object, context"]
    H --> I{"Valid final PERMIT?"}
    I -->|No| D
    I -->|Yes| J["PEP enforces DB/field constraints and executes handler"]
    J --> K["Serialize permitted DTO + audit outcome"]
```

**Trusted sources do not come from the request body alone:**

| Fact | Appropriate source | Must not trust |
| --- | --- | --- |
| Subject ID | Verified session/token or workload identity | Client-supplied `X-User-ID` |
| Route/action | Code-reviewed router and descriptor | `body.action`, button label |
| Selected tenant | Server resolver checked against membership | `:tid`, unverified tenant header |
| Role and permission | Tenant-scoped IAM/entitlement/PIP, currently active | Role array from client |
| Resource tenant, creator, state | Repository/resource owner | `body.createdBy`, stale `body.status` |
| Object/team ACL | Properly governed relational data | Client-claimed ID or `canEdit=true` |
| MFA | Session/IdP verifying freshness | Header `mfa=true` |
| Policy version | Published by PAP/policy store | Ad-hoc policy in request |

A system may load the resource before calling the PDP or have the PDP use the PIP directly; what must be checked is that **no resource, field, or metadata is returned, nor any out-of-scope write performed** when the decision is not permitted.

## 9. Policy-as-data and route-attached policies

Endpoint policies can be expressed in YAML/JSON/DSL so every path has a clear ID, action, and guardrails. **Pseudocode** example, not the standard syntax of a specific policy engine:

```yaml
policyId: document-api-v1
version: 4
defaultDecision: DENY

routes:
  - routeId: document.get.v1
    method: GET
    routePattern: /api/v1/tenants/:tid/documents/:id
    action: document:read
    resourceLoader: documentByIdAndVerifiedTenant
    rules: [activeMembership, tenantMatch, canReadDocument]

  - routeId: document.publish.v1
    method: POST
    routePattern: /api/v1/tenants/:tid/documents/:id/publish
    action: document:publish
    resourceLoader: documentByIdAndVerifiedTenant
    rules:
      - activeMembership
      - tenantMatch
      - hasReviewerPermission
      - statusInReview
      - actorNotCreator
      - trustedMfa

onMissingRouteDescriptor: DENY
onMissingRequiredAttribute: DO_NOT_PERMIT
onPolicyEvaluationError: DO_NOT_PERMIT
```

A rule list like the above means **all mandatory conditions must be satisfied simultaneously**, not that a single rule returning `PERMIT` can override a deny in another rule. If an organization allows combining multiple grant paths with `OR`, it must define an explicit **combining algorithm** and preserve mandatory global/tenant guardrails.

### Policies must not be protected by name alone

Setting a key `adminOnly=true` does not mean the endpoint is protected. You must verify that **the handler receives the right descriptor, the PDP runs the right policy version, the PEP blocks when permission is missing, and real tests pass**. If YAML fails to load, route matching breaks, or publishing fails, the service must never silently fall back to allow.

## 10. TypeScript: route registry with action classification

The following example defines route IDs bound to actions on the **server**, without letting the client supply the action to the PDP:

```ts
type Action =
  | "document:list"
  | "document:create"
  | "document:read"
  | "document:update-content"
  | "document:submit-review"
  | "document:publish"
  | "document:export"
  | "document:share"
  | "document:delete";

type ResourceKind = "tenant-collection" | "document";

type RouteDefinition = {
  method: "GET" | "POST" | "PATCH" | "DELETE";
  action: Action;
  resourceKind: ResourceKind;
  access: "authenticated";
};

const ROUTES = {
  "document.list.v1": {
    method: "GET", action: "document:list",
    resourceKind: "tenant-collection", access: "authenticated",
  },
  "document.create.v1": {
    method: "POST", action: "document:create",
    resourceKind: "tenant-collection", access: "authenticated",
  },
  "document.get.v1": {
    method: "GET", action: "document:read",
    resourceKind: "document", access: "authenticated",
  },
  "document.patch.v1": {
    method: "PATCH", action: "document:update-content",
    resourceKind: "document", access: "authenticated",
  },
  "document.submit.v1": {
    method: "POST", action: "document:submit-review",
    resourceKind: "document", access: "authenticated",
  },
  "document.publish.v1": {
    method: "POST", action: "document:publish",
    resourceKind: "document", access: "authenticated",
  },
  "document.export.v1": {
    method: "POST", action: "document:export",
    resourceKind: "document", access: "authenticated",
  },
  "document.share.v1": {
    method: "PATCH", action: "document:share",
    resourceKind: "document", access: "authenticated",
  },
  "document.delete.v1": {
    method: "DELETE", action: "document:delete",
    resourceKind: "document", access: "authenticated",
  },
} as const satisfies Record<string, RouteDefinition>;

type RouteId = keyof typeof ROUTES;

function getProtectedRouteDefinition(
  matchedRouteId: string,
  effectiveMethod: string,
): RouteDefinition {
  if (!Object.prototype.hasOwnProperty.call(ROUTES, matchedRouteId)) {
    throw new MissingEndpointPolicyError();
  }
  const def = ROUTES[matchedRouteId as RouteId];
  if (def.method !== effectiveMethod) {
    throw new MethodPolicyMismatchError();
  }
  return def;
}
```

**Important:** this code only represents the **registry and guard**; the framework router must map the **actual matched route** to `RouteId`. Never take an arbitrary route ID sent by the client to trick the registry. A new unregistered endpoint must **never bypass the guard and still execute the handler**.

### Why check the effective method too?

If an API accepts method overrides or proxy rewrites, the request on the wire may be `POST` while the actual handler runs `PATCH`/`DELETE`. Authorization must be based on the **actual operation executed**, not just the initial method checked by middleware before the route was rewritten. It is best to restrict or disable method override if the product does not need it.

## 11. TypeScript: decisions by tenant, role, and object state

The following code illustrates a **miniature PDP**, not a full authorization framework. Data from IAM/resource adapters must undergo **runtime schema validation** before use.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";
type DocumentState =
  | "draft" | "in_review" | "published" | "archived" | "deleted";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  createdBy: string;
  state: DocumentState;
  classification: "internal" | "restricted";
  version: number;
};

type TrustedContext = {
  subjectId: string;
  verifiedTenantId: string;
  membership: Membership | null;
  document: Document | null;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizeDocumentAction(
  action: Action,
  ctx: TrustedContext,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  const m = ctx.membership;
  if (!m || m.active !== true ||
      m.userId !== ctx.subjectId ||
      m.tenantId !== ctx.verifiedTenantId) {
    return deny("invalid-tenant-membership");
  }
  if (!["viewer", "editor", "reviewer", "tenant_admin"].includes(m.role) ||
      typeof ctx.mfaVerified !== "boolean") {
    throw new Error("invalid-authorization-attributes");
  }

  if (action === "document:create") {
    return m.role === "editor"
      ? { effect: "PERMIT", reasonCode: "tenant-editor-create" }
      : deny("missing-create-permission");
  }
  if (action === "document:list") {
    // This is only permission to call the endpoint; row-level filter is still required.
    return { effect: "PERMIT", reasonCode: "tenant-document-list" };
  }

  const doc = ctx.document;
  if (!doc) return deny("document-not-found-in-scope");
  if (doc.tenantId !== ctx.verifiedTenantId) {
    return deny("document-tenant-mismatch");
  }
  if (!["draft", "in_review", "published", "archived", "deleted"]
      .includes(doc.state) ||
      !["internal", "restricted"].includes(doc.classification) ||
      !Number.isSafeInteger(doc.version) || doc.version < 0) {
    throw new Error("invalid-resource-attributes");
  }
  if (doc.state === "deleted") return deny("deleted-resource");
  // This example does not grant read/edit on restricted through normal endpoints.
  if (doc.classification !== "internal") {
    return deny("restricted-policy-not-available");
  }

  switch (action) {
    case "document:read":
      if (doc.state === "published") {
        return { effect: "PERMIT", reasonCode: "published-tenant-read" };
      }
      if (m.role === "editor" && doc.createdBy === ctx.subjectId &&
          doc.state === "draft") {
        return { effect: "PERMIT", reasonCode: "creator-draft-read" };
      }
      if (m.role === "reviewer" && doc.state === "in_review") {
        return { effect: "PERMIT", reasonCode: "reviewer-review-read" };
      }
      break;

    case "document:update-content":
      if (m.role === "editor" && doc.createdBy === ctx.subjectId &&
          doc.state === "draft") {
        return { effect: "PERMIT", reasonCode: "creator-draft-edit" };
      }
      break;

    case "document:submit-review":
      if (m.role === "editor" && doc.createdBy === ctx.subjectId &&
          doc.state === "draft") {
        return { effect: "PERMIT", reasonCode: "creator-submit-review" };
      }
      break;

    case "document:publish":
      if (m.role === "reviewer" && doc.state === "in_review" &&
          doc.createdBy !== ctx.subjectId && ctx.mfaVerified === true) {
        return { effect: "PERMIT", reasonCode: "independent-publish" };
      }
      break;

    // Do not open export/share/delete without dedicated policies.
    case "document:export":
    case "document:share":
    case "document:delete":
      return deny("explicit-privileged-policy-required");
  }
  return deny("no-applicable-document-rule");
}
```

This function intentionally **denies** `export`, `share`, and `delete` because no specific policies have been defined; that is **default deny**, not a finished product. In practice `document:list` also needs restrictions by collection/project ACL, classification, and other conditions if the business requires them; a `PERMIT` to call the endpoint is not a `PERMIT` to return every row.

### Example decisions

| Request | Result | Reason |
| --- | --- | --- |
| An reads D44 T1 | `PERMIT` | Viewer, published, matching tenant |
| An reads D42 T1 | `DENY` | Viewer cannot read drafts |
| Binh edits D42 T1 | `PERMIT` | Editor/creator, draft |
| Binh publishes D43 T1 | `DENY` | Lacks reviewer, and is also creator |
| Chi reads D43 T1 | `PERMIT` | Reviewer, in_review |
| Chi publishes D43 T1, MFA=true | `PERMIT` | Independent reviewer, valid state |
| Chi publishes D43 T1, MFA=false | `DENY` | Missing step-up |
| Dung at T2 reads D44 T1 | `DENY` | T2 membership does not grant T1 access |
| An calls export D44 T1 | `DENY` | Export requires a separate policy |

`PERMIT` in the table assumes the adapters supply accurate data and there is no additional global deny. If tenant, role, or state cannot be verified due to a PIP error, **it must never turn into PERMIT**.

## 12. Blocking at the PEP, not just in one screen

The PEP must run **at the server enforcement point** regardless of whether the request arrives from a frontend, curl, mobile app, script, or another service. Common middleware architecture:

```text
Router matches endpoint + HTTP method
  -> Authentication (or explicit public)
  -> Verified tenant resolution
  -> PIP loads membership/resource/ACL
  -> PDP evaluates subject, action, resource, context
  -> Only on PERMIT: handler/domain action
  -> Object/field enforcement at DB/serializer
  -> Response and decision/outcome audit
```

A "global guard" component at the gateway can be a useful additional layer, but it does not replace domain authorization when the handler changes a resource, parent, owner, state, or field. An internal service calling a repository directly must still undergo equivalent checks; never assume traffic inside the network is automatically safe.

### Do not check after causing side effects

```ts
// WRONG: record is already modified before the permission decision is verified.
await documents.update(documentId, body);
const decision = await authorizeDocumentAction(action, ctx);
if (decision.effect !== "PERMIT") throw new ForbiddenError();
```

**Correct order:** retrieve required data from trusted sources, evaluate permission, guard conditions at commit, and **only then** perform the write. If the handler emits a message/webhook before checking, returning `403` afterward is still a critical flaw.

## 13. Pseudocode for GET and PATCH handlers by route ID

The example below applies the registry and evaluator with hypothetical adapters. The goal is to illustrate how **action comes from the route**, **tenant comes from the verified session**, and **document comes from the repository**.

```ts
async function documentEndpointHandler(request: Request) {
  const matched = matchAndValidateServerRoute(request);
  const def = getProtectedRouteDefinition(
    matched.routeId, matched.effectiveMethod
  );
  const session = await requireVerifiedSession(request);
  const tenantId = await resolveVerifiedTenant(
    session, matched.params.tid
  );

  let context: TrustedContext;
  try {
    const membership = await loadTenantMembership(
      session.subjectId, tenantId
    );
    const document = def.resourceKind === "document"
      ? await loadDocumentByIdAndTenant(matched.params.id, tenantId)
      : null;
    context = {
      subjectId: session.subjectId,
      verifiedTenantId: tenantId,
      membership,
      document,
      mfaVerified: await loadVerifiedMfaState(session),
    };
  } catch (error) {
    await auditAuthorizationEvaluationFailureBestEffort({
      routeId: matched.routeId,
      actorId: session.subjectId,
      tenantId,
      reasonCode: "trusted-data-unavailable",
    });
    throw new AuthorizationUnavailableError();
  }

  const decision = authorizeDocumentAction(def.action, context);
  if (decision.effect !== "PERMIT") {
    await auditAuthorizationDenyBestEffort({
      actorId: session.subjectId,
      tenantId,
      action: def.action,
      reasonCode: decision.reasonCode,
    });
    throw new ForbiddenOrNotFoundError();
  }

  // The actual route handler must also enforce field/DB constraints.
  return dispatchAuthorizedRoute(matched.routeId, {
    session,
    tenantId,
    document: context.document,
    expectedDocumentVersion: context.document?.version,
    request,
  });
}
```

`matchAndValidateServerRoute`, `dispatchAuthorizedRoute`, and the adapters are **pseudocode**, not built-in functions. If the domain handler performs an extra action beyond `def.action` (for example, PATCH also creates a share ACL), that resulting action must be authorized **separately**. Audit and error handling must not accidentally return the raw document or tokens.

**Note:** the example maps a route to a policy, yet a PATCH request must still filter **editable fields** and verify state/version at commit. Checking `document:update-content` alone does not permit the body to update `tenantId`, `createdBy`, `classification`, or `approvedBy`.

## 14. Creation endpoints: authorize on collection and parent

On `POST /tenants/T1/documents`, the document does not exist yet, so `document.tenantId` cannot be loaded from the DB by a new ID. Instead, enforce:

1. **Authenticated actor** and tenant T1 verified by the server.
2. **Collection/parent** receiving the document belongs to T1, is active, and the actor has `document:create` in that scope.
3. **Input field allowlist** accepts only creatable fields; never accept `tenantId`, `createdBy`, or `publishedBy` from the client as authoritative attributes.
4. **ID, tenant, creator, and default state** are assigned by the server at write time.
5. **DB constraints** prevent creating records linked to a parent in another tenant or cross-tenant references.
6. If creating the document also creates attachments, ACLs, or tasks, each side effect has its own appropriate action and scope.

### Mass assignment counterexample

```json
{
  "title": "New record",
  "body": "Content",
  "tenantId": "T2",
  "createdBy": "admin-T2",
  "state": "published",
  "acl": [{"role": "everyone", "action": "edit"}]
}
```

If the backend runs `db.create({...request.body})`, an editor actor in T1 could attempt to create a resource in T2 or self-publish it. **An endpoint policy yielding `PERMIT` for `document:create` does not mean every field in the body is permitted.**

### Building input with an explicit schema

```ts
type CreateDocumentInput = {
  title: string;
  body: string;
};

function parseCreateDocument(body: unknown): CreateDocumentInput {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new BadRequestError();
  }
  const value = body as Record<string, unknown>;
  const allowedKeys = new Set(["title", "body"]);
  if (Object.keys(value).some(key => !allowedKeys.has(key))) {
    throw new BadRequestError("unexpected-create-field");
  }
  if (typeof value.title !== "string" ||
      typeof value.body !== "string" ||
      value.title.length < 1 || value.title.length > 200 ||
      value.body.length > 100_000) {
    throw new BadRequestError("invalid-document-fields");
  }
  return { title: value.title, body: value.body };
}

async function createDocumentForEditor(
  ctx: TrustedContext,
  rawBody: unknown,
) {
  if (authorizeDocumentAction("document:create", ctx).effect !== "PERMIT") {
    throw new ForbiddenError();
  }
  const input = parseCreateDocument(rawBody);
  return repository.createWithServerFields({
    id: createServerSideId(),
    tenantId: ctx.verifiedTenantId,
    createdBy: ctx.subjectId,
    state: "draft",
    classification: "internal",
    title: input.title,
    body: input.body,
  });
}
```

The example has only two input fields; production also needs file size limits, sanitization, quotas, parent ACLs, database constraints, and tests confirming **no record can be created in T2**. Input schema does not replace authorization, just as authorization does not replace validation.

## 15. List/search endpoints: enforce row scope before count and pagination

`GET /tenants/T1/documents` needs endpoint call permission (`document:list`) **and** per-object viewing policy. You must not merely check that the user belongs to the tenant and return all T1 documents when private `draft` or `in_review` items exist.

In the sample example, the permitted document list comprises:

```text
member@T1
  AND (
    document.state == published
    OR (role == editor AND document.createdBy == actor.id
        AND document.state == draft)
    OR (role == reviewer AND document.state == in_review)
  )
  AND document.classification == internal
  AND document.tenantId == verifiedTenantId
```

SQL example illustrating the predicate:

```sql
-- Parameter :role comes from the membership store, not a query param.
-- :subject_id, :verified_tenant_id have been verified by the server.
SELECT d.id, d.title, d.state, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.classification = 'internal'
  AND d.state <> 'deleted'
  AND (
    d.state = 'published'
    OR (:role = 'editor'
        AND d.created_by = :subject_id AND d.state = 'draft')
    OR (:role = 'reviewer' AND d.state = 'in_review')
  )
ORDER BY d.id
LIMIT :validated_limit OFFSET :validated_offset;
```

**When counting results**, use the same protective predicate as the list query. Likewise, search snippets, faceting, sorting, autocomplete, and `totalCount` must not reveal information about documents the actor is not authorized to view. If using an eventually consistent search index, you may need to re-check sensitive resource permissions before release.

### Sorting and filtering on sensitive fields

Even if `riskScore` is omitted from the response, an API allowing `sortBy=riskScore` or `filter.internalNotes=...` can reveal results indirectly. **Field-level authorization also covers the right to search/filter/sort**, not only the right to receive values.

For pagination, do not apply `LIMIT` across the whole collection and then strip unauthorized rows at the end if `totalCount`, cursors, and empty pages still leak data or yield inconsistent results. Query optimizations must preserve policy semantics.

## 16. SQL: protecting state and tenant at write time

**TOCTOU** occurs if the API checks permission on an `in_review` document, but before the write executes, the document has already been published, the role was revoked, or the creator/ACL changed.

```mermaid
sequenceDiagram
    actor Reviewer as Chi
    participant API as Publish API / PEP
    participant PDP as PDP + PIP
    participant DB as Documents DB
    actor Editor as Binh
    Reviewer->>API: POST /D43/publish
    API->>PDP: reviewer, tenant T1, MFA, D43 in_review
    PDP-->>API: PERMIT on snapshot/version 5
    Editor->>DB: Change D43 to another state under valid permission
    DB-->>Editor: version 6
    API->>DB: UPDATE with tenant, state, and expected_version=5
    DB-->>API: 0 rows; do not publish
    API-->>Reviewer: Conflict or appropriate denial
```

Conditional update example in PostgreSQL:

```sql
-- Role/subject/tenant are server-verified values.
-- MFA, policy context, and source permissions must still be guaranteed by PEP/PDP.
UPDATE documents AS d
SET state = 'published',
    published_by = :reviewer_id,
    published_at = CURRENT_TIMESTAMP,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.state = 'in_review'
  AND d.created_by <> :reviewer_id
  AND d.version = :expected_document_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = :verified_tenant_id
      AND m.subject_id = :reviewer_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.state, d.version;
```

Key takeaways:

- **No rows are updated** if the object belongs to another tenant, is no longer `in_review`, changed version, the reviewer is the creator, or no local membership matches the conditions.
- The SQL statement **does not verify MFA on its own** or permissions fetched from an external IdP; those guardrails must be evaluated and enforced consistently by design.
- If membership/role lives in another service's DB, the `EXISTS` check on a local table can be stale. You must define the authoritative source and revocation commitments.
- A transaction writing events/outbox should be coordinated with the update, never emitting a "published" event before the actual commit.
- `UPDATE ... RETURNING` 0 rows must be handled as **unsuccessful**, never returning `200 Published` based on the earlier PDP decision.

### Avoid confusing update and transition permissions

`PATCH /documents/D43` must not allow directly modifying `state="published"` when policy requires going through `document:publish`. The PATCH handler should accept only permitted content fields, disallowing the client from changing `publishedBy`, `createdBy`, or `tenantId`. **Business invariants must hold at the domain boundary**, even for write paths that do not go through HTTP.

## 17. Field-level policy for request and response

Endpoint policy only decides **whether the action may be invoked**; update/read actions also require field-level permissions.

| Request | Field | Control requirement |
| --- | --- | --- |
| `GET /documents/D44` | `id`, `title`, `state` | DTO outputs only approved fields |
| `GET /documents/D44` | `internalNotes`, `riskScore` | Do not expose merely because the ORM has the columns |
| `PATCH /documents/D42` | `title`, `body` | Editor/creator on draft only in this example |
| `PATCH /documents/D42` | `createdBy`, `tenantId` | Disallow modification via payload |
| `PATCH /documents/D42` | `state`, `publishedBy` | Change only via separate transition action |
| `PATCH /documents/D42/acl` | `grants[]` | `document:share` + validate recipient/role/scope |

### Techniques to combine

1. **Input validation:** explicit schema, reject unknown fields, check types and constraints.
2. **Write authorization:** is the caller allowed to modify each field; JSON Patch paths must also be checked.
3. **Object-level checks:** object belongs to valid tenant, owner, and state at modification time.
4. **Response projection:** return only permitted fields instead of returning the raw ORM entity.
5. **Derived/nested fields:** attachment URLs, customer relations, and audit trails also need dedicated checks.

Bad example:

```ts
// DANGEROUS: authorized update-content yet still spreads every field.
if (decision.effect === "PERMIT") {
  await db.documents.update({
    where: { id: documentId },
    data: { ...requestBody },
  });
}
```

With no tenant predicate and no field restriction, this easily becomes **mass assignment** and **BOLA**. Fixed code must accept an allowed DTO field set, bind the tenant on the server, and use preconditions/versioning.

## 18. HTTP methods, HEAD/OPTIONS, CORS, and CSRF

Protected endpoints must account for how HTTP is implemented in routers and proxies:

| Case | Risk | Rule |
| --- | --- | --- |
| `GET` returning sensitive data | Skipping auth because GET is assumed safe | Enforce read with proper object/tenant scope |
| `HEAD` on sensitive resource | Leaks existence, `Content-Length`, ETag, or headers | Apply read-equivalent policy to protected metadata |
| `OPTIONS` preflight | Confusing CORS with endpoint call permission | Preflight may return without login, but must not disclose protected data |
| CORS allow-origin | Browser is allowed to read response if CORS passes | **Does not** grant permission to the subject |
| Cookie session on POST/PATCH | CSRF can trigger side effects | Use anti-CSRF, SameSite/Origin validation as appropriate |
| Method override `_method=DELETE` | Guard checks only POST while handler executes DELETE | Authorize based on the actual effective operation |
| Route accepts any method | PATCH/DELETE unexpectedly invokes generic handler | Allow only explicitly declared methods |
| GET with side effects | Triggered by crawlers/prefetch | Change to a mutation verb + proper authz/CSRF |

### HEAD is not "no read, so no permission needed"

A HEAD response can reveal whether document D42 exists, its file size, modification time, or ETag. **Metadata is still data**; never assume no body means no leak.

### OPTIONS is not a permission bypass

CORS preflight is sent by browsers before cross-origin requests. Generic CORS metadata may be returned so the browser knows supported methods/headers, but **the actual request must still pass authentication/authorization**. Do not include document names, owners, ACLs, or resource status responses in preflight for unauthorized callers.

### CSRF differs from BFLA

CSRF exploits the browser's automatic credential sending in a request not intentionally confirmed by the user. BFLA is insufficient control to block unauthorized functions. An endpoint can have proper CSRF protection and still suffer from BFLA, or vice versa; **both are needed where applicable**.

## 19. Route aliases, versions, canonicalization, and policy drift

A single business action may be reachable via multiple paths:

```http
POST /api/v1/tenants/T1/documents/D43/publish
POST /api/v2/docs/D43/workflow/publish
POST /internal/document-publisher/execute
```

If v1 has a guard while v2 or an internal route calls the domain service directly, users can bypass the policy. **The endpoint inventory must cover all actually deployed routes**, including legacy paths, aliases, and router rewrites.

### Surfaces to audit

- Trailing slashes, case sensitivity, percent-encoding, and path normalization.
- Dynamic routes with wildcards, overlapping parameters, or unexpected precedence order.
- URL rewrites at the API gateway/reverse proxy before or after the guard.
- Legacy API versions, deprecated endpoints, debug/admin routes, and accidentally exposed staging routes.
- Method overrides, request tunneling through POST, and fallback routers.
- Proxies injecting identity/tenant headers that clients can spoof if the trust boundary is wrong.
- Cases where a route matches one handler while the authz descriptor belongs to another handler.

**Do not solve this by blacklisting a few dangerous URLs.** You need a route registry covering all allowed routes, actions bound to authoritative handlers, and automated tests detecting new routes **missing a descriptor**.

### Use stable route IDs

Policies should bind to a **route ID/operation ID** obtained from the matched router or reviewed code configuration, rather than parsing URL strings with fragile rules. Path normalization must be consistent across the router, PEP, and downstream services behind the gateway.

## 20. GraphQL, gRPC, RPC, WebSockets, and background APIs

Endpoint policy is a **concept beyond HTTP REST**. Some protocols multiplex multiple operations over a single URL, method, or long-lived connection.

| Protocol/call path | Unit requiring authorization | Example |
| --- | --- | --- |
| REST | Route + HTTP method + business action | `document:publish` |
| GraphQL | Root operation, field resolver, and resource | `Mutation.publishDocument` |
| JSON-RPC | Verified method name + resource parameters | `publishDocument(D43)` |
| gRPC | Service method + resource IDs in request | `DocumentService.Publish` |
| WebSocket | Message/command/subscription and scope at use time | `publish`, `subscribeDocument` |
| SSE | Subject and event resource for long-lived streams | Events for D43 are not automatically public |
| Background worker | Job type + actor/delegation + tenant/resource | `document.export` |
| Internal service | Domain action even without a public route | `document:share` |

### GraphQL field-level checks

GraphQL lets clients select fields:

```graphql
mutation Publish($id: ID!) {
  publishDocument(id: $id) {
    id
    state
    internalNotes
  }
}
```

Two **separate** checks are required: whether the publish operation is permitted on the object, and whether the client is permitted to receive `internalNotes`. Fragments/aliases or nested resolvers must not bypass field/object policy.

### Workers must not use infrastructure privileges to bypass

A worker with broad DB credentials may process multiple tenants. A job payload `{authorized:true, tenantId:"T1"}` **does not create permission** for the operation. The worker must verify the message source, actor/delegation/service principal, tenant, resource, action, expiration, and policy at the business-required time.

For tasks carrying an approved capability, that capability must have scope/audience/expiry and revocation rules; never silently turn `authorize-at-use` into "allowed once, runs forever".

## 21. Policies for privileged actions and entitlement administration

The following endpoints are **permission-changing operations**:

```http
POST  /tenants/T1/members
PATCH /tenants/T1/members/u17/roles
PATCH /tenants/T1/documents/D43/acl
POST  /tenants/T1/delegations
POST  /platform/support/impersonations
```

They typically require **dedicated function permissions** such as `tenant:invite-member`, `tenant:grant-role`, `document:share`, `delegation:create`, `impersonation:start`, not simply `admin=true`.

### A permission change requires checking three sides

1. **Actor:** what authority does the actor have to make changes within the tenant/project/resource scope?
2. **Target:** which scope does the target (user, group, role, resource) belong to, and is it valid?
3. **New permission:** does it violate privilege ceilings, SoD, expiry, approvals, or tenant isolation?

For example, `tenant_admin@T1` may be permitted to grant `viewer@T1` to members, but must not self-assign `platform_admin`, grant `reviewer@T2`, or alter global policies. This is an **authorization problem for permission-granting actions**, not an ordinary role-table update.

### SoD and workflows

A user with `document:create` does not automatically get `document:publish`; creator and reviewer must be separated when policy specifies. For high monetary amounts or high sensitivity, two approvers, MFA, grant expiry, and audits may be required. **A valid role is only one condition**, not a substitute for workflow rules on the authoritative object.

## 22. Caching, policy versions, and revoked permissions

An API can evaluate permissions correctly the first time and then reuse a stale `PERMIT`. For example, Chi is allowed to publish D43, then loses the reviewer role, yet the decision cache keeps returning `PERMIT`.

| Cache type | Risk | Control |
| --- | --- | --- |
| Effective roles | Using a revoked role | Subject, tenant, source/revision, reasonable TTL |
| PDP decision | Reusing `PERMIT` for another action/object | Key includes action, object, subject, tenant, policy/context version |
| Resource cache | State/version changed while reading stale draft | Resource version, invalidation, verify at commit |
| Response cache | Returning reviewer response to viewer | Private/no-store or proper identity/field-set partitioning |
| GraphQL normalized cache | Sensitive field data persists after role change | Clear/segregate by user/tenant/permission context |
| CDN | Caching T1 body/headers for T2 | Configure cache-control, auth, and key/scope |
| Search result cache | Returning counts/hits under stale permissions | Tenant + filter/policy/permission revision |

Conceptual decision-cache key example:

```text
subjectId + verifiedTenantId + action + resourceId
+ resourceVersion + effectivePermissionRevision
+ relevantContext/MFA + policyVersion
```

**Not every factor must be concatenated verbatim into a cache key**, but the cache must preserve all attributes that can **change the decision outcome**. Never reuse a `PERMIT` based solely on route ID, HTTP method, or role name. If freshness cannot be guaranteed for a sensitive action, **do not cache** or require re-checking.

### ETags and permission-dependent responses

`GET /documents/D44` may return different fields to an editor, reviewer, or viewer. ETag/304 must bind to the **representation permitted for the current actor**, never using the ETag of a sensitive response to serve a cached copy to a lower-privileged actor. A `304 Not Modified` must never bypass authorization for the current request.

## 23. Auditing decisions and execution outcomes

To audit API endpoint policies, logs must be able to answer:

- Which endpoint/operation matched, and what action did it map to?
- Which actor, tenant, object, and policy version were used?
- Did the PDP decide `PERMIT`, `DENY`, or evaluation failure, and under what conditions?
- Did the PEP actually execute the action? Was the DB committed, file released, or event emitted?

Example **decision** event:

```json
{
  "event": "authorization.api_decision",
  "requestId": "req-771",
  "actorId": "user-chi",
  "verifiedTenantId": "T1",
  "routeId": "document.publish.v1",
  "method": "POST",
  "action": "document:publish",
  "resourceType": "document",
  "resourceId": "D43",
  "decision": "PERMIT",
  "reasonCode": "independent-publish",
  "policyId": "document-api-v1",
  "policyVersion": 4,
  "resourceVersionAtDecision": 5
}
```

Separate outcome event:

```json
{
  "event": "authorization.api_action_result",
  "requestId": "req-771",
  "routeId": "document.publish.v1",
  "action": "document:publish",
  "resourceId": "D43",
  "result": "COMMITTED",
  "resourceVersionAfter": 6
}
```

If PDP returns `PERMIT` but the conditional UPDATE returns 0 rows, the outcome must be **`NOT_COMMITTED`/`CONFLICT`**, never recorded as "published successfully". When an audit record is mandatory to prove a transaction, a **transactional outbox** can be used to write atomically alongside DB state.

### Do not turn audits into a data leak

Do not log bearer tokens, cookies, MFA secrets, raw requests/responses containing PII, `internalNotes`, exported files, or signed URLs. `resourceId` and reason codes can also be sensitive; log read access must be restricted by tenant/role with appropriate retention. Client-facing messages are usually less detailed than internal audits to prevent probing object existence.

### Useful operational metrics

| Metric | Purpose |
| --- | --- |
| Count of endpoints with/without policy descriptors | Detect uncovered routes |
| DENY rate by action and tenant | Monitor drift or abuse without inferring intent |
| PIP/PDP error and fail-closed count | Detect availability issues |
| Time from role revocation to enforcement | Measure stale-permission lag |
| Actions with decision but no commit | Observe conflicts/version mismatches |
| Open bypass findings | Track remaining risk |
| Test coverage by route/action | Govern API changes |

## 24. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| "Logged in means allowed to call POST" | BFLA | Map route→action and check permissions |
| "GET needs no auth" | Data/metadata exposure | Scope-accurate read authorization |
| Only hiding admin buttons on frontend | Direct API calls still work | Mandatory server PEP |
| Unscoped `role === "admin"` | Privilege escalation/cross-tenant | Scope- and action-bound roles |
| Taking `tenantId` straight from header | Tenant spoofing | Verified tenant resolver |
| Checking role without checking object ID | BOLA/IDOR | Object-level policy/ACL and predicates |
| Publish endpoint uses read rules | Readers can publish | Separate action + workflow state/MFA/SoD |
| PATCH spreads body into entity | Mass assignment/BOPLA | Input schema + field write policy |
| Guarding REST while skipping internal service/worker | Side-door bypass | Enforce at business boundary |
| `POST /rpc` only checks `rpc:invoke` | Sensitive operations unprotected | Map operation after parse and authorize |
| Unrestricted nested GraphQL resolvers | Unauthorized object/field exposure | Resolver/domain authorization |
| Treating CORS allow-origin as permission | Missing authentication/authorization | Protect the actual request |
| HEAD/OPTIONS leaking object data | Metadata disclosure | Policy and minimal responses |
| Custom URL regex differing from router | Alias/normalization bypass | Trusted route IDs |
| Allowing when policy is missing | Default allow | Missing descriptor = do not execute |
| Using high default role on PIP timeout | Fail-open | Evaluation error, no PERMIT |
| Checking permission then writing without preconditions | TOCTOU | Transactions, tenant/state/version predicates |
| Filtering list rows after pagination | Leaking counts/cursors, broken pages | Row policy before count/sort/pagination |
| Caching decision only by user+route | PERMIT reused on wrong object/action | Full-context key, invalidation |
| Auditing `PERMIT` as committed | False evidence | Log decision and outcome separately |
| Leaving old API versions untested | Post-refactor bypass | Route inventory and regression tests |

## 25. API endpoint policy test matrix

Tests must cover **every route/operation**, valid paths, and unauthorized variants. For update/delete/publish, read back the DB and outbox to prove there are no side effects. For read/list/export, inspect **response bytes and artifacts**, not only HTTP status.

| ID | Scenario | Expected |
| --- | --- | --- |
| AP01 | An viewer@T1 reads published D44 | Read permitted, only valid fields returned |
| AP02 | An viewer@T1 reads draft D42 | Do not return D42 or private metadata |
| AP03 | Binh editor/creator@T1 reads draft D42 | Permitted per policy |
| AP04 | Binh editor/creator PATCHes D42 content | Permitted with valid field allowlist/state |
| AP05 | Binh PATCHes D42 changing `tenantId=T2` | Do not move tenant |
| AP06 | Binh PATCHes D42 changing `createdBy` | Disallow unauthorized creator change |
| AP07 | Binh PATCHes D42 setting `state=published` | Do not bypass publish transition |
| AP08 | Binh submits D42 for review via submit action | Permitted per state and scope |
| AP09 | Binh publishes self-created D43 | DENY per role/SoD |
| AP10 | Chi reviewer@T1 reads D43 in_review | Permitted per policy |
| AP11 | Chi reviewer publishes D43 with valid MFA | May PERMIT if version still matches |
| AP12 | Chi publishes D43 without MFA | Do not publish |
| AP13 | Chi publishes already-published D44 | Do not publish again |
| AP14 | Chi publishes D43 whose version changed | Do not write, return appropriate conflict |
| AP15 | Dung viewer@T2 reads T1's D44 | Do not expose object |
| AP16 | An viewer T1 reads T2's D90 by ID | Do not expose object |
| AP17 | T1 user changes path `:tid=T2` | Tenant resolver does not grant T2 scope |
| AP18 | Client injects `X-Role: reviewer` header | Role does not change |
| AP19 | Client sends `action=document:read` in publish body | Handler still authorizes publish |
| AP20 | Unauthenticated request calls protected route | Do not execute, appropriate authn response |
| AP21 | T1 membership is deactivated | Stop granting permissions |
| AP22 | PIP times out loading role/object | Evaluation error, do not execute |
| AP23 | Document has `classification=restricted` | Not allowed via internal policy |
| AP24 | Document is deleted | Cannot read/publish via normal endpoints |
| AP25 | New route has no descriptor | Default deny, handler does not run |
| AP26 | Public health check explicitly declared | Expose only reviewed public content |
| AP27 | GET route ID mispoints to publish policy | Action denied due to mismatch |
| AP28 | Calling PATCH/DELETE via HTTP method override | Check effective operation, no escalation |
| AP29 | HEAD D42 by unauthorized user | Do not leak protected ETag/Content-Length |
| AP30 | OPTIONS preflight | May return generic CORS, no object data |
| AP31 | Cookie session subject to CSRF on POST publish | Require anti-CSRF per architecture |
| AP32 | v2 route alias publishes D43 | Policy equivalent to v1 |
| AP33 | Legacy/deprecated route not removed | Leaves no bypass path |
| AP34 | Percent-encoded/trailing slash path variation | Consistent router/PEP |
| AP35 | Overlapping dynamic wildcard route | Action follows actual matched handler |
| AP36 | `POST /rpc` with publish operation | Do not rely on generic `rpc:invoke` |
| AP37 | GraphQL mutation publishes using alias | Same publish policy |
| AP38 | GraphQL response requests `internalNotes` | Blocked by field-level policy |
| AP39 | gRPC DocumentService.Publish | Same tenant/object/role/context |
| AP40 | WebSocket publish message after role revocation | Do not use stale decision |
| AP41 | List API mixes D42/D43/D44 for viewer | Only D44 in example |
| AP42 | `totalCount` computed before permission filter | Test catches count leak |
| AP43 | Search/facet contains secret from private draft | Do not return unauthorized hit/snippet/count |
| AP44 | Sort by field user is not allowed to view | Block or handle per explicit policy |
| AP45 | User calls export D44 with only read | Do not auto-grant export |
| AP46 | Bulk publish includes D43 and D90 | Do not mutate cross-tenant object |
| AP47 | Attachment of D44 belonging to another parent/tenant | Do not issue unauthorized signed URL |
| AP48 | Job uses `authorized=true` from queue | Cannot replace server permission |
| AP49 | Worker has broad service credential while actor lacks permission | Do not bypass business PEP |
| AP50 | CDN/shared cache holds reviewer response | Do not serve sensitive fields to viewer |
| AP51 | PDP cache holds stale PERMIT after role revocation | Do not reuse beyond approved consistency |
| AP52 | Policy version unpublished or fails to load | Fail closed |
| AP53 | SQL UPDATE query filters only by document ID | Test catches cross-tenant write |
| AP54 | API returns 403 yet outbox emits `published` | Test marks FAIL |
| AP55 | Admin@T1 grants reviewer@T2 | Do not create T2 entitlement |
| AP56 | SoD creator self-publishes via service account | Do not bypass rule via confused deputy |
| AP57 | `304` returned after read permission revoked | Do not reuse unauthorized representation |
| AP58 | Audit PERMIT yet transaction rolls back | Log outcome `NOT_COMMITTED` |
| AP59 | Client submits JSON Patch to `/tenantId` | Blocked by field write policy |
| AP60 | Error handler serializes raw ORM document | Must not leak internal fields |

### Invariants for the test suite

```text
No descriptor for actual endpoint
  => Do not invoke protected handler.

PDP does not return a valid final PERMIT
  => No protected side effects or response.

Actor has action permission but resource is in wrong tenant
  => Must not access resource.

Actor has document:read permission
  => Does not implicitly grant document:export/share/delete/publish.

Creating/updating document with payload containing non-allowlisted fields
  => Must not self-grant permissions or alter tenant/owner/state.

Adding a new API route/version/transport
  => Must still map action and enforce equivalent policy.
```

## 26. Integration test and side-effect verification examples

The illustrative snippet uses **hypothetical** fixtures and helpers in an authorized test environment:

```ts
describe("document endpoint policy", () => {
  test("viewer cannot publish a document", async () => {
    const before = await testDb.document("D43");
    const outboxBefore = await testDb.outboxCountFor("D43");

    const response = await testApi.post(
      "/api/v1/tenants/T1/documents/D43/publish",
      { session: fixtures.anViewerAtT1 }
    );

    expect([403, 404]).toContain(response.status);
    expect(await testDb.document("D43")).toEqual(before);
    expect(await testDb.outboxCountFor("D43")).toBe(outboxBefore);
  });

  test("cross-tenant ID cannot be read", async () => {
    const response = await testApi.get(
      "/api/v1/tenants/T1/documents/D90",
      { session: fixtures.anViewerAtT1 }
    );

    expect([403, 404]).toContain(response.status);
    const raw = await response.text();
    expect(raw).not.toContain("ONLY_TENANT_T2_TEST_MARKER");
  });

  test("unknown protected route cannot execute", async () => {
    const response = await testApi.post(
      "/api/v1/tenants/T1/legacy-publish/D43",
      { session: fixtures.anViewerAtT1 }
    );
    expect([403, 404, 405]).toContain(response.status);
    expect(await testDb.documentState("D43")).toBe("in_review");
  });

  test("policy-data outage never allows publish", async () => {
    testPip.failNextMembershipLookup();
    const response = await testApi.post(
      "/api/v1/tenants/T1/documents/D43/publish",
      { session: fixtures.chiReviewerMfaAtT1 }
    );
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(await testDb.documentState("D43")).toBe("in_review");
  });
});
```

Helpers `testApi`, `testDb`, `fixtures`, and `testPip` are **pseudocode**, not existing packages. For publish tests, **reset fixtures each run** or use isolated transactions. When data is no longer in `in_review`, a rejected response does not prove authorization works; happy-path tests are also needed to verify the system does not accidentally block everything.

### Automated route coverage checks

From the built router manifest, you can verify:

```text
for each deployedRoute:
  assert deployedRoute has exactly one descriptor
  OR is declared public and reviewed

for each protected descriptor:
  assert handler matches routeId/effectiveMethod
  assert action is defined in the permission catalog
  assert positive and negative tests are registered
```

This is a **verification algorithm** requiring a framework adapter. If the system uses dynamically generated routes or plugins, you must inspect runtime registration after startup rather than relying on static source scans alone. Automated tooling is a supporting layer; integration tests must still verify real paths.

### Mutation and property-based testing

You can generate combinations of:

```text
subjectRole × subjectTenant × resourceTenant × resourceState
× action × MFA × objectOwner × API transport
```

and assert that cases **without a valid allow rule** produce no side effects. A test mutation that intentionally drops the tenant predicate or route guard **must cause the suite to fail**. Otherwise, current coverage may fail to catch BOLA/BFLA.

## 27. Policy lifecycle management and safe rollout

Endpoint policies are **part of the security API contract**. When adding endpoints, changing operations, editing roles, or altering workflows, manage them as permission changes:

1. **Inventory:** route ID, method, action, resource loader, business owner, sensitivity tier.
2. **Design review:** distinguish read/edit/export/share permissions, object/tenant state, SoD.
3. **PAP governance:** policies have versions, reviewers, approvals, changelogs, and rollbacks.
4. **Static checks:** no routes without descriptors; no unknown action/role IDs.
5. **Regression tests:** happy path + deny + cross-tenant + field + concurrent updates.
6. **Controlled dry run/shadow evaluation:** compare new vs. old policy outcomes without using trial results to open access.
7. **Rollout:** distribute policy versions consistently to PEP/PDP, avoiding services running stale versions beyond allowed windows.
8. **Post-deploy verification:** check traces, decisions, DB side effects, and actual route coverage.
9. **Rollback:** never silently revert to a broader policy; have a migration/cache-invalidation plan.
10. **Audit evidence:** record changes, approvers, and test results.

### Avoiding drift between documentation and code

OpenAPI/operation IDs can be used to **record required metadata**, yet an OpenAPI file does not protect endpoints on its own. Systems should reconcile the **deployed router manifest, endpoint registry, permission catalog, policies, and tests** to avoid deploying routes whose documentation is out of date.

When renaming paths or splitting a service, re-check the domain PEP and service-to-service callers; do not treat route changes as "frontend-only".

## 28. Practice exercise: Designing an invoice management API policy

An invoice management SaaS has tenants `A` and `B`, and roles `employee`, `finance_approver`, `finance_auditor`, and `tenant_admin`. Each invoice has:

```text
Invoice {
  id, tenantId, createdBy, assignedTeamId,
  status, amountMinorUnits, vendorBankAccount,
  approvalHistory, version
}
```

APIs:

```http
GET    /api/v1/tenants/{tid}/invoices
POST   /api/v1/tenants/{tid}/invoices
GET    /api/v1/tenants/{tid}/invoices/{id}
PATCH  /api/v1/tenants/{tid}/invoices/{id}
POST   /api/v1/tenants/{tid}/invoices/{id}/submit
POST   /api/v1/tenants/{tid}/invoices/{id}/approve
POST   /api/v1/tenants/{tid}/invoices/{id}/export
PATCH  /api/v1/tenants/{tid}/invoices/{id}/share
```

Business requirements:

- Employees create/read/edit invoices **created by themselves** in the tenant when state permits; cannot self-approve.
- Approvers approve `submitted` invoices assigned to the right team, not created by themselves, with valid MFA and within approval limits.
- Auditors read minimized history and do not automatically receive vendor bank account numbers.
- Export has a separate permission, potentially requiring step-up or quantity limits.
- Tenant admins manage roles/shares within the tenant subject to a permission ceiling, without becoming platform admins.
- Data from tenant B must never be exposed to actors authorized only in A, including via list, search, export, and files.

**Tasks:**

1. Build a table of `endpoint + method + routeId + business action + resourceKind + condition`.
2. Distinguish policies for `invoice:create`, `invoice:list`, `invoice:read`, `invoice:approve`, and `invoice:export`.
3. Design **default deny** when an endpoint lacks a descriptor or PIP fails.
4. Write ABAC/SoD rules for `invoice:approve` covering tenant, state, creator, team, and MFA.
5. Design an input allowlist blocking modifications to `tenantId`, `createdBy`, `approvalHistory`, and `vendorBankAccount` via ordinary PATCH.
6. Write tenant-scoped SELECT/UPDATE queries with version preconditions and explain limitations when IAM lives outside the DB.
7. Choose how to represent `403`/`404` and audits without disclosing the existence of another tenant's invoices.
8. Propose how to apply policy when GraphQL mutations and an export worker using broad credentials exist.
9. Design field-level permissions for list/detail/audit responses.
10. Specify how to partition/invalidate caches after revoking the approver role.
11. Write at least 15 tests covering forged tenant, endpoint bypass, body mass assignment, HEAD, API v2, RPC, SoD, PIP errors, and side effects.
12. Present a policy review/release plan, route manifest coverage, and evidence to close findings.

**Self-check hint:** An invoice belonging to the right tenant is **not enough** to approve it; holding the approver role is **not enough** if the actor is the creator; `POST /export` is not automatically granted by `GET /invoices/{id}`; and a denied HTTP status **does not prove DB/files/events remained unchanged**.

## 29. API endpoint policy design checklist

- [ ] Every route/operation has a reviewed descriptor or an explicit public rule.
- [ ] Route ID, effective method, and business action are determined by the server router/dispatcher.
- [ ] **Default deny** when descriptor, attributes, or policy are missing, or PDP does not return PERMIT.
- [ ] Actor is authenticated; tenant is verified on the server via active membership.
- [ ] Permissions are scoped by tenant/project/object, never using implicit global roles.
- [ ] Resource or parent collection is loaded with tenant scope; body claims for owner/state/ACL are never trusted.
- [ ] RBAC, ABAC, ACL/ReBAC, SoD, and context are combined with mandatory guardrails.
- [ ] `create`, `list`, `read`, `update`, `publish`, `share`, `export`, and `delete` have clear boundaries.
- [ ] Input schemas/field write policies prevent mass assignment and transition bypasses.
- [ ] Response DTOs/field filtering prevent outputting unauthorized fields/nested relations.
- [ ] List/search/count/filter/sort/pagination never leak out-of-scope objects.
- [ ] SQL reads/writes include tenant/object/state/version predicates or equivalent mechanisms.
- [ ] Sensitive writes handle TOCTOU, role revocation, and outbox at the appropriate commit point.
- [ ] HEAD/OPTIONS/CORS/CSRF/method overrides are handled with correct semantics.
- [ ] Route aliases, API v1/v2, URL normalization, and gateway rewrites are controlled.
- [ ] GraphQL, RPC, gRPC, WebSocket/SSE, files, and workers protect the real operation.
- [ ] Actions managing roles/grants/ACLs/delegation/impersonation have dedicated policies.
- [ ] Caches/PDP decisions/ETags bind properly to actor, tenant, action, resource, policy/context.
- [ ] Audits record actor, route, action, resource, policy version, decision, and execution outcome.
- [ ] Tests cover happy path, deny, cross-tenant, state, field, bypass, and fault injection.
- [ ] Denied tests verify **zero side effects** in DB, events, files, and caches.
- [ ] Route-policy inventory is synchronized and automatically verified in CI/CD.
- [ ] Policy changes have recorded owners, reviews, approvals, rollouts, and rollbacks.

## 30. Key takeaways

**API endpoint policy binds a technical endpoint to an explicitly authorized business action.** Every request must be verified across **subject–action–resource–context**: trusted actor and tenant, function permission, object/collection permission, resource state, field policy, and guardrails such as MFA or SoD. **Never equate HTTP methods with permissions or authentication with authorization.** A secure system binds policies to real routes/operations, **denies by default**, enforces on the server, protects mutations at commit time, covers both REST and alternate paths, and proves via tests and audits that unauthorized requests **receive no data and cause no side effects**.
