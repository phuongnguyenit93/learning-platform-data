# Route authorization: Path-based Authorization in Web Applications

## 1. What is route authorization?

**Route authorization** is the evaluation and enforcement of policies governing **who is permitted to access a web path or execute the functionality associated with that path**, on which resource and tenant, and in what context. A route can be a server-rendered HTML page, a SPA UI page, a server loader, a server action, or a dedicated endpoint for receiving data.

For example, a document management SaaS has these routes:

```text
/login                                  → login page
/t/T1/dashboard                         → tenant T1 overview
/t/T1/documents                         → document list in T1
/t/T1/documents/D42                     → document D42 details
/t/T1/documents/D42/edit                → D42 edit UI
/t/T1/documents/D42/approval            → D42 approval UI
/platform/support                       → platform-wide support console
```

A valid login does not mean a user can open every route; having `editor@T1` does not allow viewing the `T2` admin page; and **being allowed to open the edit UI does not automatically grant permission to call the document update API**. The final decision must evaluate **subject – action – resource – context** on the server, not merely rely on the URL or browser state.

For example, if An is `viewer@T1` and D42 is Bình's private draft, entering the URL `/t/T1/documents/D42/edit` directly must not return the draft content or a form containing sensitive data. Merely hiding the "Edit" link in the sidebar is a **UX adjustment**, not a security barrier.

This lesson belongs to the **Web authorization** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module: mastering the fundamentals of authorization by subject, action, resource, and context, distinguishing authentication from authorization; practicing RBAC, ABAC, object/tenant permissions, server-side enforcement, policy, auditing, and unauthorized access testing.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **route authorization**, authentication, UI navigation, API invocation permissions, and object/field-level permissions.
2. Inventory routes → route actions → resource loaders → rules with **default deny** for protected routes.
3. Design guards for **SSR, SPA, nested/dynamic routes, loaders, server actions, and RPC/GraphQL**.
4. Verify **tenant membership, permissions, object ownership/state, SoD, and MFA** from trusted data sources.
5. Explain the limitations of redirects, protected layouts, hidden menus, middleware, and caching/prefetching.
6. Design TypeScript/SQL examples with PEP/PDP, field filters, and commit-time preconditions.
7. Test deep links, URL tampering, back/forward navigation, multiple tabs, role revocation, and bypass paths.

## 2. Concepts Commonly Confused

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the real caller? | Session verified as `user-an` |
| **Route authorization** | Is the caller allowed to access the route's functionality? | `document:read-page` at `/documents/D42` |
| **Function-level authorization** | Are they allowed to invoke the business operation? | `document:publish` |
| **Object-level authorization** | Do they have permission on the specific object? | Only documents belonging to T1 and shared |
| **Tenant isolation** | Is the tenant boundary preserved? | A role in T1 cannot be used on T2 |
| **Field-level authorization** | Which fields may be viewed/edited? | Has title but not `internalNotes` |
| **Navigation guard** | Does the UI display/redirect the page? | Hiding a button, redirecting to `/forbidden` |
| **PEP** | Who blocks unauthorized data/side effects? | Server loader/handler or domain service |
| **PDP/PIP/PAP** | Who decides, supplies facts, and manages policies? | Policy engine, membership store, policy admin |

**Route authorization does not replace API authorization.** The `/documents/D42/edit` page might be denied, but if `PATCH /api/documents/D42` can still be called directly and succeeds in modifying the record, the system remains vulnerable. Conversely, a secure API paired with a server-rendered page that discloses draft data in the HTML before redirecting is also a bug.

### Two Different Actions on the Same Path

```http
GET  /t/T1/documents/D42/edit      -> document:edit-page (reading form data)
POST /t/T1/documents/D42/edit      -> document:update-content (writing data)
```

Do not automatically collapse two requests into a single permission. `GET` requires permission to **read content for the form**; `POST` requires **edit** permission with a field allowlist and commit-time state/version preconditions. If a framework uses a server action with a different URL or a hidden action ID in the body, it must still map to a **server-determined** business action.

## 3. Four-Component Model for Routes

A decision requires four axes:

```text
subject: user-binh, editor@T1, membership active
action:  document:edit-page
resource: D42, tenant=T1, creator=user-binh, status=draft
context: verifiedTenant=T1, trusted session, policyVersion=v4
```

When the route `/t/T1/documents/D42/edit` is requested, **`T1` and `D42` in the URL are merely caller-chosen parameters**, not proof of authorization. The backend must:

1. Verify the actor's identity from the session/token.
2. Verify that the actor has a valid membership in the selected tenant.
3. Load D42 from an authoritative source and verify D42 belongs to that tenant.
4. Determine the action from the matched route/handler, not from a self-declared `body.action`.
5. Evaluate roles, owner/ACL, state, context, and mandatory denies.
6. Fetch/serialize data only when there is a valid `PERMIT` and according to the field policy.

```text
canViewEditPage(actor, doc, ctx) =
  authenticated(actor)
  AND activeMembership(actor, ctx.verifiedTenant)
  AND hasPermission(actor, "document:edit-page", ctx.verifiedTenant)
  AND doc.tenantId == ctx.verifiedTenant
  AND doc.creatorId == actor.id
  AND doc.state == draft
  AND doc.classification == internal
  AND noMandatoryDeny
```

This is a **sample policy**, not a mandatory requirement for all systems. An application might allow an editor to edit documents belonging to their team, in which case an additional relationship/ACL with accurate provenance and scope is needed.

## 4. Running Example: Multi-Tenant Portal

Assumptions:

| Subject | Tenant Role/Permission | Relationship |
| --- | --- | --- |
| An | `viewer@T1` | Views published documents of T1 |
| Bình | `editor@T1` | Creator of D42, D43 |
| Chi | `reviewer@T1` | Reviews `in_review` documents; cannot self-approve documents they created |
| Dũng | `viewer@T2` | No membership in T1 |
| Support-7 | `support_agent@platform` | Enters the support console only per ticket/approval |

| Resource | Tenant | State | Creator | Classification |
| --- | --- | --- | --- | --- |
| D42 | T1 | `draft` | Bình | `internal` |
| D43 | T1 | `in_review` | Bình | `internal` |
| D44 | T1 | `published` | Bình | `internal` |
| D90 | T2 | `published` | Dũng | `internal` |

Sample policy:

- An authenticated user **not belonging to T1** cannot use a T1 URL to retrieve data.
- `viewer@T1` can view D44, cannot view draft D42 or D43 under review.
- `editor@T1` can view/edit D42 created by themselves while still in `draft`.
- `reviewer@T1` can view D43 while `in_review`, but publish D43 only when MFA is valid and they differ from the creator.
- The support console is a **control-plane route**, which does not imply a support agent is authorized to read all customer objects.

**Do not infer permissions from the condition "the user has any role in this tenant."** Permission to view a page and execute sensitive actions depends on the specific role, resource, and context.

## 5. Building a Route–Action–Resource–Policy Matrix

| Route and method | Action to evaluate | Resource/parent | Core rule |
| --- | --- | --- | --- |
| `GET /login` | `public:login-view` | No tenant data | Public by explicit declaration |
| `GET /me` | `account:read-self` | Real actor | Authenticated, own profile only |
| `GET /t/:tid/dashboard` | `tenant:view-dashboard` | Tenant | Active membership; metrics scoped accordingly |
| `GET /t/:tid/documents` | `document:list` | T1 collection | Tenant + row-level filtering |
| `GET /t/:tid/documents/:id` | `document:read` | Real document | Role/owner/state/tenant |
| `GET /t/:tid/documents/:id/edit` | `document:edit-page` | Real document | Editor, owner, draft |
| `POST /t/:tid/documents/:id/edit` | `document:update-content` | Real document | Editor, owner, draft; fields+version |
| `GET /t/:tid/documents/:id/approval` | `document:review-page` | Real document | Reviewer, in_review |
| `POST /t/:tid/documents/:id/publish` | `document:publish` | Real document | Reviewer, different from creator, MFA, version |
| `GET /t/:tid/settings/members` | `tenant:members:view` | Tenant membership | Tenant admin with specific permission |
| `POST /t/:tid/settings/members` | `tenant:invite-member` | Tenant + target | Grant permission/ceiling/approval |
| `GET /platform/support` | `platform:support-console` | Platform | Separate global policy, not using tenant admin |

**List and dashboard routes** require controlling the returned data: `PERMIT` to enter the page is not `PERMIT` to view all rows/counts/charts of the tenant. Similarly, a link to the settings page does not automatically grant permission to submit member-change requests.

### Protected Routes and Public Routes

Every route must be associated with **one** reviewed classification decision: `public`, `authenticated` with a policy, or blocked/not deployed. Do not treat a route missing metadata as public. A public login page must still protect against session exposure, open redirects, and other input issues; "public" does not mean dropping all security controls.

## 6. Authentication Guards and Authorization Guards Are Different

Anti-pattern example:

```tsx
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  return currentUser ? children : <Navigate to="/login" />;
}
```

This component only reflects **frontend state** and redirects the user to the login page if `currentUser` is missing. It does not prove permission on the tenant, document, or action, and a user can:

- Call the underlying API directly with curl/Postman.
- Invoke a server action without going through the component.
- Use another route or deep link URL that lacks a UI guard.
- Keep stale frontend state even though their role/session has been revoked.
- Send the same request with an object ID from another tenant.

An **authentication guard** is useful for the login experience; an **authorization PEP** must exist at the server-side data/action boundary. For a SPA, a client guard can suppress rendering a menu or page, but must never be the final authority.

### The UI Should Not "Read First, Decide Later"

Wrong:

```text
1. GET /documents/D42 returns the full JSON.
2. SPA loads the JSON and renders.
3. Client sees the user lacks the editor role.
4. Client redirects to /forbidden.
```

Data already leaked in step 1. The right approach is for the backend to authorize before disclosing; the frontend can add a friendly redirect after the server returns the decision.

## 7. Differences Between SPA, SSR, and Server-Rendered Loaders

| Web model | Where the route is rendered | Point that must be protected |
| --- | --- | --- |
| SPA client-side router | Browser builds UI after loading JS | Real API/loader/BFF returning data and handling writes |
| SSR | Server builds HTML from user data | Server loader/render path before serializing HTML |
| Server components | Part of components run on server | Server data functions/actions and streaming output |
| Static generation/CDN | Pre-built HTML, possibly shared-cached | Never embed private data in public/static pages |
| BFF (Backend for Frontend) | Web server calls multiple downstream APIs | BFF PEP and domain PEP at the data service |
| Hybrid route (loader + action) | Page has GET loader and POST mutation | Guard **both loader and action** |

SSR is not automatically secure just because code runs on the server. If a loader fetches D42 and renders content before checking permissions, the HTML response still leaks data. A framework may run nested loaders concurrently or stream responses in chunks; **do not rely on a parent redirect to guarantee a child loader has not sent data**.

### Protected SSR Flow

```mermaid
sequenceDiagram
    actor User as Browser
    participant Router as Web router / PEP
    participant IAM as Session + Tenant PIP
    participant Doc as Resource store
    participant PDP as Authorization PDP
    User->>Router: GET /t/T1/documents/D42
    Router->>IAM: Authenticate actor, verify T1 membership
    IAM-->>Router: Trusted actor and tenant context
    Router->>Doc: Load D42 within T1 scope
    Doc-->>Router: D42 or no valid object
    Router->>PDP: document:read on D42
    PDP-->>Router: PERMIT or not
    alt PERMIT
        Router-->>User: HTML containing only allowed fields
    else Not PERMIT
        Router-->>User: Do not disclose D42
    end
```

In practice, the resource can be loaded via a PIP inside the PDP or repository, but **the server must not send protected information before the authorization decision**.

## 8. Nested Routes: Parent Layout Does Not Automatically Protect Children

A router structure might look like:

```text
/t/:tid                           -> TenantLayout
  /dashboard                      -> DashboardPage
  /documents                      -> DocumentList
    /:id                          -> DocumentDetails
      /edit                       -> EditDocument
      /approval                   -> ReviewDocument
```

The parent `TenantLayout` typically verifies that the user has a T1 membership. This is necessary but **insufficient**:

- `DocumentDetails` must verify that D42 belongs to T1 and the actor has read permission.
- `EditDocument` requires the editor/owner/state rule; T1 membership does not automatically grant edit access.
- `ReviewDocument` requires reviewer and `in_review` status.
- An underlying server action can be invoked without rendering the parent, so it must still check independently.
- If the framework runs child loaders in parallel with the parent loader, the child must protect its data itself rather than trusting the parent to redirect in time.

### Reusing Guards by Domain, Not Copying Individual Rules

To avoid policy drift, a shared `authorizeDocumentAction(...)` function can be used across loaders, actions, and domain services. **Sharing code does not mean a single call in the parent protects all child operations**: each action must fetch the appropriate data/resource state at its own execution time.

## 9. Dynamic Routes, Deep Links, and Untrusted URL Parameters

URLs containing:

```text
/t/T1/documents/D42
/t/T2/documents/D42
/users/u17/profile
/projects/P1/reports/R9
/invoices/INV-90/attachment/F4
```

All `tid`, `id`, `userId`, `projectId`, `reportId`, and `fileId` are **caller-modifiable inputs**. An authenticated attacker typically does not need someone else's password to try substituting IDs, so unguessable URLs cannot serve as access control.

### Tenant-Scoped Queries

```sql
SELECT id, tenant_id, created_by, state, classification, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` comes from the server after checking membership, not solely from the path `:tid`. Beyond the tenant condition, object ACL, state, and action must also be checked. If the document does not belong to the actor's tenant, returning `404` can avoid revealing the existence of a T2 object.

### Nested Resources Must Verify Every Link

For `/projects/P1/reports/R9`, you must verify **R9 belongs to P1 and the same tenant**, not merely that P1 belongs to T1. For `/documents/D42/attachments/F4`, verify F4 is attached to D42 and check the parent tenant/ACL. A child ID appearing under a permitted parent's URL **does not create that ownership relationship in the database**.

## 10. Redirect UX, Status Codes, and Avoiding Object Existence Leaks

A system may handle navigation as follows:

| Scenario | Suggested UX | Security requirement |
| --- | --- | --- |
| Unauthenticated, opening protected page | Redirect to login | Do not disclose data before redirecting |
| Authenticated but lacking route permission | `403`/forbidden page | Do not return sensitive body/headers |
| Object not in scope | `404`/not found page | Do not expose objects belonging to other tenants |
| Session expired | Re-login | Do not restore identity from the URL |
| PIP/PDP error | Appropriate temporary error page | Do not fall back to allow |
| Role recently revoked | Redirect to safe page | Server-side APIs/actions must also block |

**There is no single HTTP status for every case.** For HTML navigation, redirects may suit UX; for XHR/API, returning a JSON error code and letting the client handle navigation is usually preferable. However, UI choices do not alter the rule: **do not execute without a PERMIT**.

### Return URL After Login

For example, `/login?returnTo=/t/T1/documents/D42` can help return the user to their desired page **after authentication**. However:

- Allow only **internal relative return URLs or URLs on a safe allowlist** to prevent open redirects.
- Always **re-authorize the route** after login; `returnTo` is not proof of permission.
- Never place tokens, impersonation credentials, or secrets in the query string.
- For another tenant, verify active tenant and membership rather than trusting `returnTo`.

## 11. Route Authorization Invariants

```text
RA1: Protected route without policy/descriptor => do not execute.

RA2: Client-side redirect/hidden UI does not replace server PEP.

RA3: Route params, query, and body are not trusted sources of actor/tenant/role.

RA4: Loader/SSR must not return HTML/JSON/metadata before PERMIT.

RA5: Parent layout permission does not replace child object/action policy.

RA6: Permission to view a page does not grant permission to execute the corresponding mutation.

RA7: Without a valid final PERMIT => do not write DB, emit events, or create files.

RA8: Role/policy/session changes => cached permissions must not be misused.

RA9: Other tenants' data must not appear in bodies, counts, links, files,
     errors, caches, or subscriptions without a valid sharing policy.

RA10: All entry points that effectively have the same business action must enforce equivalently.
```

These invariants form the baseline for reviewing routers, writing tests, and scoping audits. A test showing `GET /D42/edit` returns `403` **does not prove** `POST /D42/edit` is safe if POST lacks a server guard.

## 12. Policy-as-Data for Deployed Routes

A route-policy descriptor should describe the **route ID, real method/operation, action, resource type, resource loader, mandatory conditions, and policy version**. The YAML example is illustrative, not an executable config for a specific framework:

```yaml
policyId: web-document-routes
version: 4
defaultDecision: DENY

routes:
  - routeId: tenant.dashboard.get
    method: GET
    pathPattern: /t/:tid/dashboard
    access: authenticated
    action: tenant:view-dashboard
    resourceKind: tenant
    requiredRules:
      - verifiedTenantMembership
      - tenantDashboardPermission

  - routeId: document.detail.get
    method: GET
    pathPattern: /t/:tid/documents/:id
    access: authenticated
    action: document:read
    resourceKind: document
    resourceLoader: byIdAndVerifiedTenant
    requiredRules:
      - verifiedTenantMembership
      - tenantMatch
      - documentReadPolicy

  - routeId: document.edit.post
    method: POST
    pathPattern: /t/:tid/documents/:id/edit
    access: authenticated
    action: document:update-content
    resourceKind: document
    resourceLoader: byIdAndVerifiedTenant
    requiredRules:
      - verifiedTenantMembership
      - tenantMatch
      - creatorDraftEdit
      - authorizedWriteFields
      - writePreconditions

onMissingRouteDescriptor: DENY
onMissingRequiredAttribute: DO_NOT_PERMIT
onEvaluationError: DO_NOT_PERMIT
```

In this example, `requiredRules` means **mandatory constraints that must all be satisfied simultaneously**, not a list where a single allowing rule suffices. If the PDP uses an `OR` combining algorithm for granting branches, it must keep tenant isolation, explicit denies, state, and SoD guardrails **from being overridden by another permit rule**.

### Policy Governance

The PAP or governance process needs owners, versions, reviews, approvals, testing, and rollbacks. When adding a new route, **a route without a descriptor must be blocked** or not deployed. Never treat the fact that a document URL sits under `/t/:tid` as a reviewed permission rule.

## 13. TypeScript: Registry Binding Real Routes to Business Actions

This section uses framework-agnostic TypeScript pseudocode; a real router must provide the **matched route ID** after path and method normalization. Never accept `matchedRouteId` from a client-supplied query/body.

```ts
type WebAction =
  | "tenant:view-dashboard"
  | "document:list"
  | "document:read"
  | "document:edit-page"
  | "document:update-content"
  | "document:review-page"
  | "document:publish"
  | "tenant:members:view";

type ResourceKind = "tenant" | "collection" | "document";
type RouteDefinition = {
  method: "GET" | "POST";
  action: WebAction;
  resourceKind: ResourceKind;
  access: "authenticated";
};

const WEB_ROUTE_POLICY = {
  "tenant.dashboard.get": {
    method: "GET",
    action: "tenant:view-dashboard",
    resourceKind: "tenant",
    access: "authenticated",
  },
  "document.list.get": {
    method: "GET",
    action: "document:list",
    resourceKind: "collection",
    access: "authenticated",
  },
  "document.detail.get": {
    method: "GET",
    action: "document:read",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.edit.get": {
    method: "GET",
    action: "document:edit-page",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.edit.post": {
    method: "POST",
    action: "document:update-content",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.approval.get": {
    method: "GET",
    action: "document:review-page",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.publish.post": {
    method: "POST",
    action: "document:publish",
    resourceKind: "document",
    access: "authenticated",
  },
  "tenant.members.get": {
    method: "GET",
    action: "tenant:members:view",
    resourceKind: "tenant",
    access: "authenticated",
  },
} as const satisfies Record<string, RouteDefinition>;

type WebRouteId = keyof typeof WEB_ROUTE_POLICY;

function routePolicyFor(
  matchedRouteId: string,
  effectiveMethod: string,
): RouteDefinition {
  // Prevent prototype-inherited keys, missing/mismatched route IDs.
  if (!Object.prototype.hasOwnProperty.call(
    WEB_ROUTE_POLICY, matchedRouteId
  )) {
    throw new MissingWebRoutePolicyError();
  }
  const def = WEB_ROUTE_POLICY[matchedRouteId as WebRouteId];
  if (def.method !== effectiveMethod) {
    throw new RouteMethodPolicyMismatchError();
  }
  return def;
}
```

### Assumptions Not to Overlook

- The framework's `matchWebRoute` must produce the ID **from a trusted router**, not from an `X-Route-ID` header off the Internet.
- A `POST` route executing a different server action from `GET` must have its own descriptor or explicit action policy.
- `HEAD` automatically mapped to GET by a framework needs equivalent protection regarding sensitive metadata.
- `OPTIONS` preflight must not leak object data; CORS can have its own framework policy.
- `public` routes should be listed in a dedicated manifest and reviewed, not fall through a "missing descriptor means public" branch.
- The registry only maps functionality; it is **not yet** the complete object/field/tenant control.

## 14. TypeScript: Evaluator by RBAC, ABAC, Object, and Tenant

Let us define a simple policy for the portal described above. This is a **minimal decision function**; the adapter must fully verify the schema and provenance of the session, membership, and resource before calling it.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";

type TenantMembership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type WebDocument = {
  id: string;
  tenantId: string;
  creatorId: string;
  state: "draft" | "in_review" | "published" | "archived" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};

type TrustedRouteContext = {
  actorId: string;
  verifiedTenantId: string;
  membership: TenantMembership | null;
  document: WebDocument | null;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizeWebRoute(
  action: WebAction,
  ctx: TrustedRouteContext,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  const m = ctx.membership;
  if (!m || m.active !== true ||
      m.userId !== ctx.actorId ||
      m.tenantId !== ctx.verifiedTenantId) {
    return deny("inactive-or-wrong-tenant-membership");
  }
  if (!["viewer", "editor", "reviewer", "tenant_admin"]
      .includes(m.role) || typeof ctx.mfaVerified !== "boolean") {
    throw new Error("invalid-trusted-context");
  }

  if (action === "tenant:view-dashboard" ||
      action === "document:list") {
    // Only permits entering the route; list/chart data must still be filtered.
    return { effect: "PERMIT", reasonCode: "tenant-collection-route" };
  }
  if (action === "tenant:members:view") {
    return m.role === "tenant_admin"
      ? { effect: "PERMIT", reasonCode: "tenant-member-admin" }
      : deny("missing-tenant-member-permission");
  }

  const d = ctx.document;
  if (!d) return deny("resource-not-in-authorized-scope");
  if (d.tenantId !== ctx.verifiedTenantId) {
    return deny("resource-tenant-mismatch");
  }
  if (!["draft", "in_review", "published", "archived", "deleted"]
      .includes(d.state) ||
      !["internal", "restricted"].includes(d.classification) ||
      !Number.isSafeInteger(d.version) || d.version < 0) {
    throw new Error("invalid-resource-attributes");
  }
  if (d.state === "deleted") return deny("deleted-resource");
  // Sample rule does not yet grant access for restricted.
  if (d.classification !== "internal") {
    return deny("restricted-requires-separate-policy");
  }

  const ownerDraft = m.role === "editor" &&
    d.creatorId === ctx.actorId && d.state === "draft";
  const reviewerCanRead = m.role === "reviewer" &&
    d.state === "in_review";

  switch (action) {
    case "document:read":
      if (d.state === "published" || ownerDraft || reviewerCanRead) {
        return { effect: "PERMIT", reasonCode: "document-readable" };
      }
      break;
    case "document:edit-page":
    case "document:update-content":
      if (ownerDraft) {
        return { effect: "PERMIT", reasonCode: "owner-draft-editor" };
      }
      break;
    case "document:review-page":
      if (reviewerCanRead) {
        return { effect: "PERMIT", reasonCode: "reviewer-page" };
      }
      break;
    case "document:publish":
      if (m.role === "reviewer" && d.state === "in_review" &&
          d.creatorId !== ctx.actorId && ctx.mfaVerified === true) {
        return { effect: "PERMIT", reasonCode: "independent-publish" };
      }
      break;
  }
  return deny("no-applicable-web-route-rule");
}
```

**Notable points:** `reviewer` is allowed to view the review page for D43, but cannot necessarily `publish` if MFA is insufficient. `viewer@T1` can read D44, but cannot edit D42. **Tenant admin** is only allowed to view the member list in this example; it does not automatically bypass owner, state, or SoD on documents.

In production, a user may have multiple roles and permissions coming from groups/ACLs/delegations; in that case, the single `membership.role` must be replaced by **tenant-scoped effective entitlements** with appropriate expiration/revision. When the PIP returns missing required data, **never infer a permissive role**.

## 15. TypeScript: Server Route Guard and Protected Loader

A server loader/handler should follow this sequence:

```text
Router matches route and effective method
→ Fetch descriptor from registry
→ Authenticate principal
→ Resolve verified tenant
→ Load membership and document belonging to tenant
→ PDP authorizes route action
→ If PERMIT: load/serialize exact fields to render
→ Otherwise: return no data; redirect/error per contract
```

Pseudocode:

```ts
async function authorizeMatchedWebRequest(request: Request) {
  const match = matchActualServerRoute(request); // Trusted router.
  const def = routePolicyFor(match.routeId, match.effectiveMethod);
  const session = await requireAuthenticatedSession(request);

  // :tid from path is only the selected tenant, must verify with IAM.
  const verifiedTenantId = await resolveVerifiedTenant(
    session, match.params.tid
  );

  let membership: TenantMembership | null;
  let document: WebDocument | null = null;
  let mfaVerified: boolean;
  try {
    membership = await loadActiveMembership(
      session.actorId, verifiedTenantId
    );
    if (def.resourceKind === "document") {
      document = await findDocumentInTenant(
        match.params.id, verifiedTenantId
      );
    }
    mfaVerified = await getVerifiedMfaState(session);
  } catch (err) {
    await auditRouteEvaluationFailureBestEffort({
      routeId: match.routeId,
      actorId: session.actorId,
      verifiedTenantId,
    });
    throw new AuthorizationUnavailableError();
  }

  const context: TrustedRouteContext = {
    actorId: session.actorId,
    verifiedTenantId,
    membership,
    document,
    mfaVerified,
  };
  const decision = authorizeWebRoute(def.action, context);
  if (decision.effect !== "PERMIT") {
    await auditRouteDenyBestEffort({
      actorId: session.actorId,
      action: def.action,
      routeId: match.routeId,
      reasonCode: decision.reasonCode,
    });
    throw new ForbiddenOrNotFoundError();
  }
  return { match, def, session, context };
}

async function renderDocumentEditPage(request: Request) {
  const authorized = await authorizeMatchedWebRequest(request);
  if (authorized.def.action !== "document:edit-page" ||
      !authorized.context.document) {
    throw new RouteActionMismatchError();
  }
  const d = authorized.context.document;
  // HTML/JSON contains only fields allowed for the form, never spread ORM entity.
  return renderPrivateHtml({
    documentId: d.id,
    state: d.state,
    expectedVersion: d.version,
  });
}
```

Helpers such as `matchActualServerRoute`, `resolveVerifiedTenant`, and `renderPrivateHtml` are **hypothetical adapters**. The example illustrates PEP logic, not runnable out-of-the-box code for a specific framework. When HTML needs `title`/`body`, the repository must fetch **scoped content data**, and the serializer ensures no extra fields are disclosed; the abbreviated code here renders only approved metadata.

### Never Catch Permission Errors and Render Data HTML

If code does `catch(ForbiddenError) { return renderPageWithData() }`, the denial mechanism is neutralized. An authorization error can be turned into a redirect or a 403/404 page **containing no protected data**, and must never self-evaluate "the user is logged in so let them through."

## 16. Server Actions: A Safe GET Route Is Not Enough

Web frameworks may support server actions invoked via POST, form submission, RPC ID, or serialized callback. **A server action must enforce authorization like an API mutation.**

```ts
async function saveDocumentForm(
  request: Request,
  rawForm: unknown,
) {
  const authorized = await authorizeMatchedWebRequest(request);
  if (authorized.def.action !== "document:update-content" ||
      !authorized.context.document) {
    throw new RouteActionMismatchError();
  }

  // Cookie-authenticated write requires appropriate CSRF protection.
  await verifyCsrfForBrowserMutation(
    request, authorized.session
  );
  const input = parseAuthorizedEditFields(rawForm);

  const affected = await documentStore.updateDraftWithPreconditions({
    actorId: authorized.session.actorId,
    tenantId: authorized.context.verifiedTenantId,
    documentId: authorized.context.document.id,
    expectedVersion: input.expectedVersion,
    allowedTitle: input.title,
    allowedBody: input.body,
  });
  if (affected !== 1) throw new ConflictOrForbiddenError();
  return redirectAfterSuccessfulMutation(
    `/t/${encodeURIComponent(authorized.context.verifiedTenantId)}/documents/` +
    encodeURIComponent(authorized.context.document.id)
  );
}
```

This is pseudocode with application-dependent helpers; in production, the handler/router must bind the `document:update-content` action **to the exact running server action**, rather than deriving a convenient method/action from the request. `expectedVersion` is used as a **precondition**, not a permission. If `updateDraftWithPreconditions` omits `tenant_id` or state checks, the route guard alone does not secure the write after the resource changes.

### Form Submitted from a Stale Tab After Losing Permission

The edit page was opened while Bình was still an editor; later the role is revoked, yet Bình keeps the tab open and submits. **POST must re-evaluate authorization at execution time**, not use a `canEdit=true` flag sent by the old loader. Similarly, the client can tamper with hidden inputs `documentId`, `tenantId`, and `expectedVersion`; the server must verify those values against the authoritative source.

## 17. Write Policy for Form Fields and Preventing Mass Assignment

Form input must not be allowed to arbitrarily change:

```json
{
  "title": "New Report",
  "body": "Content",
  "tenantId": "T2",
  "creatorId": "admin-T2",
  "state": "published",
  "approvedBy": "user-binh"
}
```

If the server has:

```ts
// WRONG: form data becomes every field of the ORM entity.
await documents.update({
  where: { id: documentId },
  data: { ...requestBody },
});
```

a draft editor could try to bypass field-level authorization or change owner/state/tenant.

An illustrative parser accepting only valid fields:

```ts
type EditForm = {
  title: string;
  body: string;
  expectedVersion: number;
};

function parseAuthorizedEditFields(raw: unknown): EditForm {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new BadRequestError();
  }
  const v = raw as Record<string, unknown>;
  const keys = new Set(["title", "body", "expectedVersion"]);
  if (Object.keys(v).some(key => !keys.has(key))) {
    throw new BadRequestError("unexpected-form-field");
  }
  if (typeof v.title !== "string" || v.title.length > 200 ||
      v.title.length < 1 ||
      typeof v.body !== "string" || v.body.length > 100_000 ||
      typeof v.expectedVersion !== "number" ||
      !Number.isSafeInteger(v.expectedVersion) ||
      v.expectedVersion < 0) {
    throw new BadRequestError("invalid-form-fields");
  }
  return {
    title: v.title,
    body: v.body,
    expectedVersion: v.expectedVersion,
  };
}
```

This parser only solves **input schema/allowlisting**; it does not prove edit permission. It must be combined with the PDP action, tenant/object state, and version precondition at the database. With JSON Patch, **every path** must be allowlisted and nested field edits checked.

## 18. SQL: Enforcing Tenant/State Boundaries at Commit Time

If the GET loader verified Bình as editor/creator at 10:00, but at 10:01 D42 was submitted for review, a POST saving the stale form must **not overwrite** a document whose state has changed.

```sql
-- :actor_id and :verified_tenant_id are verified by the server.
-- Permission must still be evaluated by the PDP; external IAM data needs
-- a consistency mechanism per policy.
UPDATE documents AS d
SET title = :validated_title,
    body = :validated_body,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.created_by = :actor_id
  AND d.state = 'draft'
  AND d.classification = 'internal'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.subject_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'editor'
      AND m.active = TRUE
  )
RETURNING d.id, d.version;
```

If `0 rows` are returned, do not report "saved successfully": the object may belong to another tenant, its state/version may have changed, the role may no longer be active, or the object may not exist. You can choose `403`, `404`, or `409` per the contract and object-enumeration prevention rules.

### TOCTOU and Multi-Service Systems

An `UPDATE` with conditional predicates protects state/tenant/role **within the illustrative DB**. If roles are managed by an external IAM service outside the database, a local membership snapshot can lag. The architecture must define the authority cutoff point, consistency guarantees, or fencing/short-lived capabilities for sensitive mutations. You cannot call a `SELECT` from IAM and assume it is atomically locked with an `UPDATE` in another DB.

For publish, add `state='in_review'`, `created_by <> :actor_id`, reviewer role, expected version, and MFA verification per policy. An action emitting events or creating files must handle transaction/outbox semantics so nothing is published before a valid decision/commit.

## 19. List Pages, Dashboards, and Internal Data Permissions

`GET /t/T1/documents` may return `PERMIT` for all T1 members, yet **the returned list must be filtered by object policy**, not include every document in the tenant.

```sql
-- Example logic matching the learning policy above.
SELECT d.id, d.title, d.state, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.classification = 'internal'
  AND (
    d.state = 'published'
    OR (:role = 'editor'
        AND d.created_by = :actor_id AND d.state = 'draft')
    OR (:role = 'reviewer' AND d.state = 'in_review')
  )
ORDER BY d.id
LIMIT :validated_limit OFFSET :validated_offset;
```

**`totalCount`, facets, pagination cursors, search snippets, and chart aggregates** must obey the same protected data scope. If the backend counts all T1 documents while returning only 2 permitted rows, count metadata can still leak sensitive information.

### Protecting Dashboard Widgets

A dashboard page can contain multiple sections with different permissions:

| Widget/loader | Permission to evaluate |
| --- | --- |
| Published documents | `document:list/read` on the allowed object set |
| My drafts | `document:read` with creator/state |
| Review queue | `document:review-page`/reviewer collection rule |
| Financial figures | Separate `finance:dashboard:read` |
| Tenant user list | `tenant:members:view` |
| Audit reports | `audit:read` and field filtering |

**Having permission to open `/dashboard` does not grant permission to open every widget.** A denied widget can display "no permission" while the page remains functional if widgets represent independent actions; never send that widget's data in HTML/JSON to the frontend and merely hide it with CSS.

## 20. Switching Tenants and Route Context Within the Same Session

A user can belong to both T1 and T2, with different roles:

```text
An:
  viewer@T1
  editor@T2

URL:
  /t/T1/documents/D44         → may read published D44
  /t/T2/documents/D90/edit    → allow edit only if owner/state satisfied
  /t/T1/documents/D90/edit    → invalid even though An is editor in T2
```

Switching tenants changes the **authorization context**, not just the URL prefix. The server must:

1. Read `requestedTenantId` from the route/tenant selector.
2. Verify the actor has a valid membership in the target tenant.
3. Establish `verifiedTenantId` for the request and query roles within **that scope**.
4. Verify the real resource belongs to the right tenant and parent.
5. Never reuse cached `PERMIT` decisions, objects, or UI data from the old tenant.
6. Keep the real actor's session immutable; never use a T2 role to evaluate a T1 object.

### Tenant Switching Must Not Allow Privilege Escalation

If `GET /t/T1/settings/members` is protected but `GET /t/T2/settings/members` is not, an attacker only needs to alter the URL. Therefore, route guards must evaluate **tenant context on every request**. Likewise, `tenant_admin@T1` does not grant `platform_admin`.

### Tenant Specified in Multiple Places

Some applications use a subdomain `t1.example.test`, path `/t/T1`, session active tenant, and header `X-Tenant-ID`. If they disagree, do not arbitrarily pick a convenient value. Define a **canonical tenant resolver** and reject/handle mismatches, avoiding trusting caller-supplied IDs as proof of authority.

## 21. Menus, Navigation, Buttons, and Feature Flags

For clear UX, server-computed `canRead`, `canEdit`, and `canPublish` values (computed at render time) can be used to **hide/disable** invalid links or buttons.

```tsx
// This is only a UI hint, NOT enforcement.
function DocumentToolbar(props: {
  documentId: string;
  canEdit: boolean;
  canPublish: boolean;
}) {
  return (
    <nav>
      {props.canEdit && <a href={`/documents/${props.documentId}/edit`}>
        Edit
      </a>}
      {props.canPublish && <button type="submit">
        Publish
      </button>}
    </nav>
  );
}
```

**Two important limitations:**

- UI hints can go stale when roles, ACLs, or object states change; the server must still authorize on GET page and POST action.
- Hidden links do not stop requests sent via tools. A feature flag controlling rollout **is not itself a permission**; "feature enabled" and "user permitted to act" are two different questions.

For accessibility and UX, if a button is disabled, provide an appropriate reason without leaking sensitive information. Do not send "secret admin roles," lists of forbidden objects, or internal policy values to the client just to render a tooltip.

## 22. Prefetching, SSR Streaming, Hydration, and Cached Content

Modern web frameworks may **prefetch** route data when the user hovers a link or scrolls, even before clicking. If the prefetch loader lacks authorization checks, data can reach the browser even if navigation is later blocked.

```text
Hover link to /documents/D42
  -> prefetch D42 server loader
  -> cache payload in browser
  -> user does not click

If loader lacks authz: D42 has already leaked!
```

### Points to Check

| Technique | Risk | Mitigation |
| --- | --- | --- |
| Route prefetch | Loads content before click | PEP inside loader/prefetch request |
| SSR streaming | Sensitive chunk flushed before deny | Authorize before streaming protected data |
| Server components | Server function loads object without checking role | Authz at data function/server boundary |
| Hydration payload | Sensitive data inside script state | Serialize per field policy |
| Static HTML build | Embedding tenant data into static pages | Never build public pages with private data |
| Browser back-forward cache | Displays stale content after logout/revoke | Cache/UX policy, server reauth on subsequent actions |
| CDN/edge cache | Reuses another user's HTML/JSON | Cache-Control and partition by authorization context |
| Revalidation | Auto-refetch on tab focus | Every refetch must still authorize |

### Sent Data Cannot Be Recalled

Once HTML/JSON reaches a device, revoking a role **cannot reliably erase every copy**. You can use `Cache-Control: no-store` for sensitive content, clear client state on logout/tenant switch, and avoid rendering unnecessary data. However, the decisive control is **never disclosing unauthorized data in the first place**.

### A Redirect Appearing After Data Has Been Streamed

If the server sends `<script>window.__DATA__=...` containing D42 content, and only redirects `403` at the end of the stream, a vulnerability has occurred. Authorization for data must complete **before the first chunk containing protected information**; if a stream carries multiple resources, each portion must apply policy before disclosure.

## 23. Caching HTML/JSON by Subject, Tenant, Resource, and Policy

Route access and page data depend on multiple axes. Example of broken caching:

```text
cache["/t/T1/documents/D43"] = reviewer's HTML

viewer@T1 opens the same URL
  -> receives reviewer's HTML with internal review notes
```

A proper cache key must capture or guarantee the context **affecting the representation**:

```text
routeId + verifiedActor/permission-scope + verifiedTenant
+ resourceId + resourceVersion + fieldSet
+ policy/entitlementRevision + relevantContext
```

This is a **mental model**, not a mandatory string-concatenation recipe. For highly sensitive data, **disabling shared caching** may be the better choice.

### Analysis Table

| Cache | Pitfall to avoid |
| --- | --- |
| Server-side HTML cache | Serving Chi's HTML to An because the path matches |
| CDN edge cache | Public cache for responses carrying cookies or tokens |
| Data loader cache | Serving impersonation target data to the original actor |
| PDP decision cache | Stale `PERMIT` after role revocation |
| GraphQL normalized cache | Reviewer fields lingering on client across user/tenant switches |
| IndexedDB/local storage | Unapproved long-term storage of private drafts |
| Browser HTTP cache | `304` reusing pre-revocation representation without rechecking |

In particular, a `304 Not Modified` response **does not replace authorization**. ETags must correspond to the representation the actor is currently allowed to view; do not let a lower-privileged user keep using a cached copy containing sensitive fields simply because the resource version has not changed.

## 24. Browser History, Deep Links, and Recently Revoked Accounts

Browser state can diverge from the server:

- The user opens the edit page, and then an admin revokes the editor role.
- The user switches from T1 to T2 in another tab.
- The user presses Back to return to an old page after logging out.
- The token expires while the tab sits in the background.
- A WebSocket subscription keeps receiving events after permission is lost.
- A route was cached offline and the app displays it without network connectivity.

**Correct behavior:** the server rejects requests/operations using revoked permissions per the defined consistency policy. The frontend should clear state and navigate to a safe page; an old `PERMIT` from cache must never be allowed to execute a mutation.

### Offline Scenarios

An offline-first application might display previously legitimately fetched data to support work. If high security is required, define **acceptable offline data exposure, local encryption, expiry, and remote wipe where possible**. Never treat an offline action as "already authorized" without server-side synchronization and re-verification upon submission.

## 25. HTTP GET, HEAD, OPTIONS, CSRF, and Redirect Semantics

Web route guards must understand real methods and browser-initiated requests.

| Case | Key point |
| --- | --- |
| `GET /documents/D42` | Even though safe per HTTP, still requires read authorization |
| `HEAD /documents/D42` | Headers, ETag, and Content-Length can leak metadata |
| `OPTIONS`/CORS preflight | Can return general CORS headers, never grants data access |
| `POST /documents/D42/edit` with cookie | Requires proper CSRF defense alongside authorization |
| Form submit/mutation | Never trust hidden inputs for actor/tenant/role |
| Method override | Must enforce the **effective operation** after routing |
| Redirect after POST | Does not automatically confer read permission on the target URL |
| GET with side effects | Never use for mutating publish/delete/logout operations |

### CORS Does Not Decide Authorization

CORS is a browser mechanism deciding which origin's JavaScript may read a response. **CORS allow-origin is not a permission** to call an API. An attacker can send requests using a non-browser client; the server must independently verify identity and tenant/action/object at every entry point.

### CSRF Does Not Replace BOLA/BFLA

CSRF prevents requests not intentionally initiated by the user when the browser automatically attaches cookies. BOLA/BFLA is missing access control on objects/functions. An endpoint with anti-CSRF can still allow a viewer to edit an object if its function/object policy is flawed.

### Appropriate Redirect Statuses

When an unauthenticated GET hits a protected route, redirecting to login can make sense. When an unauthorized POST action is attempted, returning a clear error is generally right—**do not redirect and continue executing the action**. For post-login `returnTo`, allow only internal relative paths/allowlists to prevent **open redirects**, and then **re-evaluate route permissions** before rendering.

## 26. Route Aliases, Rewrites, Wildcards, and Canonicalization

A web router can have multiple paths leading to the same handler:

```text
/t/T1/documents/D43/approval
/app/tenants/T1/docs/D43/review
/legacy/documents/D43/approve
/t/T1/documents/D43/approval/
```

Protecting only the first URL is insufficient if aliases can still invoke the sensitive operation. Route normalization across gateway, server, and middleware can also differ.

### Route Matching Review Checklist

1. Which **Route ID/manifest** is actually matched after rewrites?
2. Does middleware check the method before or after method override?
3. Does a wildcard route swallow admin/protected endpoints unexpectedly?
4. Are route case sensitivity, trailing slashes, and URL percent-decoding consistent?
5. Does a nested group have a "public layout" accidentally wrapping internal paths?
6. Do legacy/deprecated routes and older API versions still have active handlers?
7. Can proxy redirects/rewrites route to unchecked domains/resources?
8. Is a static file route configured with a fallback that makes private files public?

**It is better to attach policy to the router-matched route/operation ID and derive the action from the handler/domain**, rather than inferring actions via hand-written URL regexes that diverge from router logic.

### Example Route Group Bug

```text
/(public)/reports/:id      -> shared-cached
/(app)/reports/:id         -> requires membership/ACL
```

If both routes call the same unguarded data loader and differ only by layout, the "public" route can leak private reports. **A layout/route group is not proof of data-source authorization.**

## 27. File Downloads, Image Optimization, and Static Assets

A web page might protect `/documents/D42` yet leak attachments via:

```text
/download?file=F42
/media/preview/F42
/images/resize?url=...
/exports/E123.csv
/static/private/T1/D42.pdf
```

These URLs require policies based on **file, parent resource, tenant, action, and audience**. Guarding the page loader while leaving the object bucket public or allowing `download` to take any file ID is a vulnerability.

### Required Controls

| Surface | Rule |
| --- | --- |
| Attachment metadata | Resource F42 genuinely belongs to D42/T1 |
| File content | Actor holds `document:download` or defined permission |
| Preview/thumbnail | Never treat previews as public data by default |
| Export file | Has owner/tenant, proper action scope, expiry, and recipient |
| Signed URL | Issued only after authorization, scoped to object and TTL |
| Image proxy/optimizer | Never turn it into an arbitrary URL/internal-resource proxy |
| CDN response | Never share-cache across subjects/tenants |

**A signed URL is typically a time-limited bearer capability**: anyone possessing the URL can access it within the TTL depending on the storage system. Therefore, govern URL issuance, lifetime, scope, and revocation, and do not log full signed URLs into general logs.

A file does not necessarily share the policy of the page linking to it: `document:read` might allow viewing metadata while `document:export` or `attachment:download` requires separate permissions.

## 28. GraphQL, RPC, WebSockets, and Server Functions Bypassing Web Pages

A SPA can communicate over multiple protocols:

| Entry point | Where action is determined | Example |
| --- | --- | --- |
| REST | Real route + method | `PATCH /api/documents/D42` |
| GraphQL | Operation and field resolver | `Mutation.publishDocument` |
| RPC/server function | Real procedure ID/server action | `documents.publish` |
| WebSocket | Message type and resource scope | `publish`, `subscribe:D43` |
| SSE | Subscription + each scoped event | `document.updated` |
| Background job | Job type and verified caller/delegation | `document.export` |
| SSR data function | Directly invoked loader/action | `loadDocument(D42)` |

In GraphQL, the caller can select nested fields/aliases/fragments; each resolver must protect the appropriate object/field. An authenticated `POST /graphql` does not mean all mutations are allowed.

In WebSockets, authentication at **handshake** does not grant permission to send every message or receive every subsequent event. Checks must run per operation/target and track membership, subscription, and revocation changes.

**Do not substitute network trust for authorization.** A worker calling a domain service inside a VPC still requires appropriate service/delegation permissions and tenant/object scoping; a worker's broad DB credentials do not prove the requester's business authority.

## 29. Impersonation, Delegation, SoD, and Admin Pages

A support agent may impersonate a user to diagnose issues. If a web route checks only `effectiveUserId` without preserving `actorId`, audit logs will misattribute actions to the customer and may grant unintended permissions.

```text
realActorId = support-7
effectiveSubjectId = user-binh
verifiedTenantId = T1
impersonationId = IMP-91
allowedImpersonationActions = {document:read}
```

Then:

- Route `/t/T1/documents/D44` can be viewed if the support policy permits read.
- Route `/t/T1/documents/D43/approval` does not open automatically just because Bình or support holds a role elsewhere.
- Action `document:publish` must enforce SoD **for the appropriate business actor**, never treating a service/impersonation account as an independent reviewer.
- When impersonation is STOPPED/REVOKED, route loaders/actions must reject any permissions based on the old IMP.
- When delegating through workers, verify chain/root, recipient, tenant, resource, scope, and expiry.

### Control-Plane Routes Require Separate Guardrails

`/platform/support`, `/platform/roles`, and `/t/T1/settings/members` must not share an `isAdmin` rule. `tenant_admin@T1` does not mean `platform_admin`, and `support_agent` is not permitted by default to change roles or view all tenants.

Administrative operations such as `tenant:grant-role`, `policy:publish`, `impersonation:start`, and `delegation:create` require separate actions checking **actor, target, scope, approval, duration, and separation of duties**.

## 30. Auditing Route Authorization and Tracing Requests

An audit event must explain **which route, actor, tenant, action, object, and rule** led to the decision. For mutations, it must also distinguish the **authorization decision** from the **execution outcome**.

Example event when a viewer attempts to open D42's edit page:

```json
{
  "event": "authorization.web_route_decision",
  "requestId": "req-881",
  "realActorId": "user-an",
  "verifiedTenantId": "T1",
  "routeId": "document.edit.get",
  "httpMethod": "GET",
  "action": "document:edit-page",
  "resourceType": "document",
  "resourceId": "D42",
  "policyId": "web-document-routes",
  "policyVersion": 4,
  "decision": "DENY",
  "reasonCode": "no-applicable-web-route-rule",
  "enforcementResult": "NOT_RENDERED"
}
```

Example for a POST that got PDP `PERMIT` but was blocked by DB due to a changed version:

```json
{
  "event": "authorization.web_route_execution_result",
  "requestId": "req-882",
  "routeId": "document.edit.post",
  "action": "document:update-content",
  "resourceId": "D42",
  "decision": "PERMIT",
  "executionResult": "NOT_COMMITTED",
  "reasonCode": "resource-version-conflict"
}
```

**Never log entire requests/responses for investigative convenience.** Cookies, session tokens, MFA secrets, document contents, signed URLs, and PII must be minimized/redacted. The audit store itself must have scoped access control; a T1 user cannot automatically read T2 logs.

### Milestones to Correlate

| Milestone | Audit question |
| --- | --- |
| Router match | What were the real route and method? |
| Authentication | Was the real actor verified? |
| Tenant resolution | Which membership established the active tenant? |
| Resource load | Which tenant does the object/parent belong to, and at what state/version? |
| PDP | What did the policy version and reason code decide? |
| PEP | Was any HTML/JSON/file sent before the decision? |
| Database | Did the side effect commit, roll back, or conflict? |
| Worker/outbox | Was the event/job emitted and received by the right tenant? |
| Cache/CDN | Was another user's representation served? |

**A `DENY` audit record does not prove no side effect occurred.** A request could be denied after already streaming an HTML chunk or writing to an outbox; tests and traces must verify actual timing and data.

## 31. Anti-Patterns and Mitigations

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| `currentUser ? children : redirect` as sole check | API/loader can be called directly | Mandatory server-side PEP |
| Hiding "Edit" link and assuming no access | Deep link bypass | Guard both GET route and POST action |
| Checking only that session is logged in | BFLA, cross-tenant/object access | RBAC/ABAC/resource policy |
| Using client-store roles as authority | Forged or stale state | Load entitlements from server |
| Parent layout checks membership, child loads D42 freely | Private object leak | Child/domain data boundary checks itself |
| Server renders D42 then redirects | HTML/hydration leak | Authorize before serializing/streaming |
| Unauthenticated/unguarded preview/prefetch | Data leaked before click | Guard inside prefetch loader |
| Using route path to pick tenant without verification | Cross-tenant access | Membership-backed tenant resolver |
| Treating `doc.id` from URL as sufficient permission | BOLA/IDOR | Document tenant/owner/state/ACL |
| `POST edit` trusts `canEdit` from GET loader | Revoked role can still edit | Reauthorize at-use |
| Spreading all form fields into ORM | Mass assignment | Input schema/field allowlist |
| GET edit page and POST update share one permission | Overly broad mutation access | Separate actions and write policy |
| Route missing policy => public | Default allow | Mandatory descriptor or explicit public |
| Caching HTML solely by URL | Reviewer HTML served to viewer | Private or permission-partitioned cache |
| Backend returns data, frontend hides via CSS | Data already disclosed | Server-side field projection |
| Sorting/searching on unreadable fields | Side channel/metadata leak | Filter, sort, and count authorization |
| Skipping HEAD checks due to no body | ETag/size leak | Read/metadata policy |
| Treating CORS origin as permission | API still callable from other clients | Independent authn/authz |
| CSRF protection without object permissions | Valid user edits another's object | CSRF + separate authorization |
| Protected route only on v2 while v1 stays active | Legacy bypass | Route manifest/regression tests |
| Worker uses broad service credentials | Confused deputy | Domain authorization/delegation |
| Policy error/PIP timeout renders partial sensitive content | Fail-open | Do not disclose without PERMIT |
| Support impersonation loses real actor | Wrong audit and SoD | Keep real actor/effective subject separate |
| Unconstrained `returnTo` redirect | Open redirect/phishing | Internal URL/allowlist and reauthorize |
| Treating `PERMIT` log as completed write | Inaccurate audit | Separate decision and execution outcome |

### A Subtle Anti-Pattern: Parallel Nested Loaders

A parent route checks membership and redirects, while a child loader already fetched and returned JSON because it lacked an authz check. Fix this by **enforcing at the data source/child loader**; never assume sequential parent–child execution across every framework or streaming mode.

## 32. Route Authorization Test Matrix

Use at least two tenants, various roles, and different object states. Tests must cover **HTML/SSR, client navigation, direct deep links, prefetch, loaders, actions, APIs, and secondary paths**. For denied responses, check **body, headers, hydration, cache, DB, and events/files**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| WA01 | Anonymous GET declared public login page | Render only public content |
| WA02 | Anonymous GET `/t/T1/dashboard` | No tenant data disclosed; appropriate login flow |
| WA03 | An viewer@T1 GET T1 dashboard | PERMIT if active member |
| WA04 | Dũng viewer@T2 directly accesses T1 dashboard | No T1 data viewed |
| WA05 | User tampers with `:tid` from T1 to T2 | Tenant resolver verifies real membership |
| WA06 | User with viewer@T1, editor@T2 switches tenants | T2 role not used in T1 |
| WA07 | An GET published D44 in T1 | Read exact allowed fields |
| WA08 | An GET draft D42 in T1 | Do not return D42 or private metadata |
| WA09 | An enters deep URL `/D42/edit` directly bypassing menu | No form or D42 data returned |
| WA10 | Bình editor/creator GET `/D42/edit` | PERMIT per draft state |
| WA11 | Bình submits D42 edit POST form | Only valid fields; conditional update |
| WA12 | Bình submits `tenantId=T2` in form | Document not moved |
| WA13 | Bình alters `creatorId` via hidden field | Creator unchanged |
| WA14 | Bình submits `state=published` via POST edit | Publish workflow not bypassed |
| WA15 | Bình keeps edit tab open, role revoked, then POSTs | No update based on stale permission |
| WA16 | Bình keeps edit tab open, document moves to in_review | Conditional write does not write |
| WA17 | Bình POSTs with stale expectedVersion | No update; proper conflict |
| WA18 | Chi reviewer GET D43 approval page | Viewable per policy |
| WA19 | An viewer GET D43 approval page | No review data disclosed |
| WA20 | Chi POST publish D43 with valid MFA | PERMIT if state/role/SoD still valid |
| WA21 | Chi POST publish with invalid MFA | Not published |
| WA22 | Creator attempts to publish own document | Blocked by SoD |
| WA23 | Reviewer attempts to publish D90 of tenant T2 | No cross-tenant access |
| WA24 | Document classified restricted with no policy yet | Not exposed via regular route |
| WA25 | Object deleted or absent from tenant | Resource not disclosed |
| WA26 | Parent tenant layout permits entry, child object unauthorized | Child loader blocks independently |
| WA27 | Framework runs nested loaders in parallel | No JSON leaked before redirect |
| WA28 | SSR streaming starts before PDP decision | Test detects if data is flushed |
| WA29 | Hover/prefetch D42 route as viewer | No private data prefetched |
| WA30 | Hydration state contains `internalNotes` though UI hides it | Test detects leakage |
| WA31 | Viewer receives cached HTML of reviewer | No sensitive fields returned |
| WA32 | Switch tenant in tab A, tab B uses stale cache | Wrong tenant not authorized |
| WA33 | Browser Back to edit page after revocation | Cannot submit mutation with old permission |
| WA34 | Policy route missing descriptor | Default deny |
| WA35 | Explicit public health route | Only reviewed content is public |
| WA36 | POST method to route declared only as GET | Undeclared action does not run |
| WA37 | HEAD on viewer's draft object | No sensitive ETag/Content-Length leaked |
| WA38 | OPTIONS/CORS preflight | No object data returned; real request still authz'd |
| WA39 | CSRF forged form POST using operator's cookie | Blocked by CSRF defense |
| WA40 | Encoded path/trailing slash route alias | Policy not bypassed |
| WA41 | Legacy/v1 route to same edit action | Must enforce equivalent policy |
| WA42 | Wildcard route mistakenly matches protected handler | Action descriptor not skipped |
| WA43 | `returnTo` contains external domain URL | No open redirect |
| WA44 | Post-login redirect back to D42 | D42 permission re-evaluated |
| WA45 | Finance dashboard widget when viewer lacks permission | No widget metrics leaked |
| WA46 | Document list returns right rows, count includes forbidden drafts | Test catches metadata leak |
| WA47 | Search suggests private draft title | No unauthorized snippets/facets returned |
| WA48 | Sort/filter by restricted field | Allowed only when policy permits |
| WA49 | Attachment F4 of D90/T2 under D42/T1 URL | Unauthorized file not served |
| WA50 | Signed URL requested with under-privileged token | Link not issued |
| WA51 | Image optimizer reads private file out of scope | Preview not disclosed |
| WA52 | GraphQL nested resolver fetches unauthorized D42 | Object/field blocked |
| WA53 | RPC/server action called directly bypassing page | Policy still enforced |
| WA54 | WebSocket subscribes D42 when viewer cannot read | No D42 events received |
| WA55 | Active WebSocket subscription then role revoked | Stop publishing per revocation policy |
| WA56 | Worker enqueued from page without caller grant | Broad service privileges not abused |
| WA57 | Impersonation STOPPED, old tab loads target route | Old IMP not accepted |
| WA58 | Tenant admin tries platform support route | Tenant admin not treated as platform admin |
| WA59 | Role/policy PIP timeout | Neither data rendered nor mutated |
| WA60 | API returns 403 yet outbox/file emitted | Test marks FAIL |
| WA61 | ETag/304 after read permission revoked | Unauthorized representation not reused |
| WA62 | Session expires in background tab then revalidates | Login not restored from stale state |
| WA63 | Static/public route points to tenant private file | File not made public |
| WA64 | Audit logs DENY without actor/route ID | Test catches missing provenance |
| WA65 | Publish API `PERMIT` but DB version conflict | Audit outcome `NOT_COMMITTED` |

### Invariants for Property-Based Tests

```text
routeDescriptor == missing AND route != reviewedPublic
  => No protected response or side effect.

actorTenant != resourceTenant AND no valid sharing grant
  => No PERMIT on the resource.

GET edit page PERMIT at t0
  => Does NOT grant POST edit at t1 once role/state has changed.

PDP result != PERMIT
  => Do not disclose data/chunks/files and do not commit action.

UI hides link/button
  => Must not be treated as proof of API/loader authorization.
```

For every negative test, assert on **response body/headers, rendered HTML, hydration payload, database state, outbox, files, and cache keys** as appropriate. Having an endpoint return `403` while still generating an export file is a **failure**, even if the UI displays the right error message.

## 33. Multi-Tenant Integration Test Example

The following pseudocode uses independently controllable fixtures:

```ts
describe("web route authorization", () => {
  test("viewer deep link to another user's draft is denied", async () => {
    const response = await webTest.get(
      "/t/T1/documents/D42/edit",
      { session: fixtures.anViewerT1 }
    );
    expect([403, 404]).toContain(response.status);
    const html = await response.text();
    expect(html).not.toContain("DRAFT_PRIVATE_MARKER");
    expect(html).not.toContain("internalNotes");
  });

  test("editor cannot post edited form after role revoked", async () => {
    const page = await webTest.get(
      "/t/T1/documents/D42/edit",
      { session: fixtures.binhEditorT1 }
    );
    expect(page.status).toBe(200);

    await fixtures.revokeRole("user-binh", "editor", "T1");
    const before = await testDb.documentSnapshot("D42");
    const outboxBefore = await testDb.outboxCountFor("D42");

    const response = await webTest.post(
      "/t/T1/documents/D42/edit",
      {
        session: fixtures.binhEditorT1,
        csrf: fixtures.validCsrfForBinh,
        form: {
          title: "Must not be written",
          body: "Test",
          expectedVersion: before.version,
        },
      }
    );
    expect([403, 404, 409]).toContain(response.status);
    expect(await testDb.documentSnapshot("D42")).toEqual(before);
    expect(await testDb.outboxCountFor("D42")).toBe(outboxBefore);
  });

  test("cross-tenant path does not change verified scope", async () => {
    const response = await webTest.get(
      "/t/T1/documents/D90",
      { session: fixtures.anViewerT1 }
    );
    expect([403, 404]).toContain(response.status);
    expect(await response.text()).not.toContain("T2_SECRET_MARKER");
  });

  test("PIP outage cannot render protected HTML", async () => {
    fixtures.pip.failNextMembershipLookup();
    const response = await webTest.get(
      "/t/T1/documents/D44",
      { session: fixtures.anViewerT1 }
    );
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(await response.text()).not.toContain("D44_CONTENT_MARKER");
  });
});
```

`webTest`, `fixtures`, `testDb`, and `pip` are **hypothetical** helpers, not pre-built packages. When testing role revocation, use a fresh session or a **test mechanism ensuring the PIP observes the revocation** per the consistency contract; otherwise a failure could stem from stale test infrastructure rather than policy behavior.

### Real HTML Must Be Tested

For SSR, asserting `status === 403` alone is not enough. Check:

- Do raw response body/stream chunks and hydration state contain T2 markers or sensitive fields?
- Does `Link` prefetch/loader fetch leak data before clicking?
- Do headers such as ETag, Content-Length, or cache-control expose the object?
- Does a blocked POST operation modify the DB or emit events/outbox?
- When the caller switches tenants, are client/server caches partitioned?

**Use only synthetic fixtures and authorized test environments.** Real customer data is never needed to prove vulnerabilities.

## 34. Automated Route Coverage Audits in CI/CD

A development team can maintain a **deployed route manifest** generated by the router/build tool and cross-check it against the registry:

```text
For each deployed route/operation:
  if reviewedPublic(route) then
    assert public response/side effects are appropriately reviewed
  else
    assert descriptor exists
    assert route method/operation matches descriptor
    assert business action is in permission catalog
    assert server PEP is attached to real loader/action/handler
    assert positive and negative tests cover route

For each protected descriptor:
  assert route exists in deployed manifest
  assert action matches handler business logic
```

This is a descriptive algorithm requiring an adapter for each framework and build pipeline. For plugin routes or dynamic dispatch after startup, add runtime registration checks and integration tests, not just static scans.

### Changes Requiring Security Review

| Change | What to verify |
| --- | --- |
| Add route/page | Authn/authz descriptor and resource loader |
| Change nested layout | Child loaders/actions still enforce PEP |
| Change route group/alias/rewrite | Any bypass path to handler |
| Change role or permission catalog | Which route actions broaden or narrow |
| Change tenant selector | Context has verified membership |
| Adopt new SSR streaming/prefetch | Is data authorized before flushing |
| Change CDN/cache policy | Any cross-permission HTML/JSON reuse |
| Add server action/GraphQL | Does operation have its own action and PEP |
| Add file export/preview | Are download URLs and storage protected |
| Change session/impersonation design | Real actor, effective subject, and cache epoch |

Every policy change should have an owner, version, approval, test baseline, rollout, and rollback. During an incident, you need to know **which route/policy version was deployed** to investigate, not rely solely on current source code.

## 35. Hands-On Exercise: Route Authorization for a Project Portal

A SaaS application has:

```text
Tenant A and Tenant B.

Roles:
  project_viewer, project_editor, project_reviewer, tenant_admin

Resources:
  Project { id, tenantId, ownerId, status, version }
  Task    { id, projectId, tenantId, assignedUserId, state, version }
  File    { id, parentTaskId, tenantId, storageKey }

Routes:
  GET  /t/{tid}/projects
  GET  /t/{tid}/projects/{projectId}
  GET  /t/{tid}/projects/{projectId}/tasks/{taskId}
  GET  /t/{tid}/projects/{projectId}/tasks/{taskId}/edit
  POST /t/{tid}/projects/{projectId}/tasks/{taskId}/edit
  GET  /t/{tid}/projects/{projectId}/review
  POST /t/{tid}/projects/{projectId}/approve
  GET  /t/{tid}/settings/members
  GET  /download/{fileId}
```

**Context:** User Lan is `project_editor@A` and `project_viewer@B`, assigned Task T-A1 in Project P-A1. User Minh is a reviewer of A. Project P-B1 in tenant B has Task T-B1 and File F-B1. The app uses nested routes with layout loaders, SPA prefetching, and edge HTML caching.

**Tasks:**

1. Build a table of **route ID + method + business action + resourceKind + key conditions** for all routes.
2. Identify which routes are public, authenticated, or restricted; how are routes missing a descriptor handled?
3. Trace the flow from authentication to verified tenant and object policy for the deep link `/t/A/projects/P-A1/tasks/T-A1/edit`.
4. Explain why **a parent layout checking only A membership is insufficient** for Task T-B1 under A's URL.
5. Write `task:edit-page` and `task:update` rules by role, tenant, assignee, project state, and task state.
6. Design a POST edit input schema rejecting unauthorized `tenantId`, `projectId`, and `assignedUserId`.
7. Write SQL `UPDATE tasks` with tenant, project, task, owner/assignee, state, and expected version.
8. Design `project:approve` controls so a reviewer cannot approve a project they created when SoD requires it.
9. Explain why a successful edit page GET **does not grant permission** for an edit POST after role revocation.
10. Propose protections for **prefetch and SSR streaming** to avoid returning Task T-B1 before redirecting.
11. Configure route/private HTML caching so reviewer B never receives editor A's HTML.
12. Explain the policy for file F-B1: parent Task, tenant, and download permission.
13. Choose how to distinguish `401`, `403`, `404`, and `409` for good UX without leaking cross-tenant objects.
14. Write audit events for a denied deep link and for a POST hitting a commit-time conflict.
15. Write at least 20 tests, covering changing `:tid`, deep links, route aliases, HEAD, cached 304, CSRF, prefetch, workers, and role revocation.

**Reference hint:** `/edit` is the name of a UI view, not proof of permission. Resources must be verified on the backend; data in child loaders, HTML hydration, search, files, and server actions must all be protected. For `POST`, a denied response meets requirements only when no unauthorized DB/file/event changes occur.

## 36. Route Authorization Checklist

- [ ] Maintain a route inventory from the real deployed router, including aliases/legacy/route groups.
- [ ] Every route has an explicit descriptor or is reviewed as public; missing metadata defaults to deny.
- [ ] Route ID and effective method are determined by the router, not declared by the client.
- [ ] Actor is authenticated on the server; tenant is verified from membership.
- [ ] Roles, ACLs, object state, and context come from authoritative sources, never trusting frontend stores.
- [ ] Each route maps to a business action matching its handler.
- [ ] Parent layouts, nested child loaders, and server actions all have necessary enforcement.
- [ ] SSR/server components do not send sensitive HTML/hydration or streams prior to `PERMIT`.
- [ ] SPA route guards/hidden menus are UX only, not replacements for backend PEPs.
- [ ] Route parameters for object/tenant/project/file are fully scope-checked.
- [ ] `GET` pages, `POST` forms, server actions, RPCs, and APIs are evaluated per distinct action.
- [ ] List/dashboard pages enforce row/widget/field filtering and scoped counts/sorts/searches.
- [ ] Form inputs have schema allowlists, preventing owner/tenant/state changes via mass assignment.
- [ ] SQL writes enforce tenant, object, state, and version preconditions and check authority per the consistency model.
- [ ] Deep links, `returnTo` redirects, browser back/forward, and tenant switches do not elevate privileges.
- [ ] Prefetch, streaming, caches, ETags, CDNs, and hydration do not leak cross-permission data.
- [ ] HEAD/OPTIONS, CORS, CSRF, method overrides, and URL canonicalization are explicitly handled.
- [ ] Downloads, attachments, previews, exports, and signed URLs are authorized independently.
- [ ] GraphQL/RPC/WebSocket/SSE/background jobs enforce equivalent policies.
- [ ] Impersonation/delegation/SoD and control-plane routes have appropriate policies.
- [ ] PIP/PDP errors, missing policies, or missing context never turn into `PERMIT`.
- [ ] Audit records actor, tenant, route/action, object, policy version, decision, and execution outcome.
- [ ] Tests cover happy paths and negative paths, checking both responses and actual side effects.
- [ ] Route manifest, policy catalog, test coverage, and security review are integrated into CI/CD.

## 37. Key Takeaways

**Route authorization is authorization for web paths and functionality within a verified actor–action–resource–context.** Proper page protection requires a **server-side PEP** before sending HTML/JSON/files and before executing mutations, not just hiding menus or redirecting on the frontend. Nested layouts, SPA routers, SSR loaders, server actions, prefetching, caches, route aliases, tenant switching, and background workers can all become bypass paths if checks exist at only one point. **A valid login does not automatically permit every route; opening a page successfully does not automatically permit submitting; permissions on one tenant or object do not apply to another tenant or object.** Only when a valid final `PERMIT` decision exists and conditions still hold at execution time may the system disclose data or persist changes.
