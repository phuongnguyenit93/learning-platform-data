# Not Relying on Framework Defaults: Proactive Deny by Default Design

A document management system uses a web framework with a login filter on several endpoints. A developer adds the API `GET /api/documents/:id/export`, assuming the framework will automatically apply authorization checks like `GET /api/documents/:id`. In practice, the new route has no authorization filter attached; a user only needs to be logged in to download documents outside the scope they manage.

The vulnerability occurs because the system **implicitly trusts the framework's default behavior**. Security mechanisms can depend on how routes are declared, middleware ordering, attached modules, annotations, plugins, or per-environment configuration. Simply having one call path bypass those mechanisms can invalidate the authorization principle.

**Deny by default** requires the system to execute an action only when there is a **valid and enforced ALLOW decision**. To uphold this principle, rules and enforcement points must be explicitly designed; do not assume the framework in use will automatically protect the entire application.

In the authorization module, distinguish:

- **Authentication:** verifying who the caller is.
- **Authorization:** which *action* they may perform, on which *resource*, in which *context*.
- **Enforcement:** the server checks the outcome and blocks the action when there is insufficient basis to allow.

Even a framework that requires login by default may **not automatically check object-level or tenant permissions**. A logged-in user can still view someone else's documents if the API only checks the session.

## 1. What is a "framework default" and why can't it be treated as a security policy?

A framework may provide many default settings: allowing access to a route if no middleware is attached, requiring login for a route group, returning an error when an annotation is missing, auto-registering controllers, or generating endpoints from configuration.

Those behaviors **are not synonymous with the product's authorization policy**.

| What can change | Risk of trusting defaults | Proactive design |
| --- | --- | --- |
| Route missing security middleware | New endpoint becomes unintentionally accessible | Every sensitive API passes through a mandatory enforcement point |
| Middleware/filter order | Handler runs before or outside the check layer | Enforce ordering, test real requests, and maintain route inventory |
| Inherited decorators/annotations | New controller or method does not inherit rules as expected | Declare specific actions and test inheritance branches |
| Framework/plugin auto-registers endpoints | New API path has no policy | Inventory endpoints; allow only classified routes |
| Missing policy for new action | System infers or skips checks | **No ALLOW policy ⇒ DENY** |
| Dev/test/prod environment differences | Tests pass because security is disabled or broadly mocked | Test the actual deployment configuration |
| Framework/plugin version upgrade | Route or middleware semantics change | Review behavioral changes and run security regression tests |
| Non-traditional HTTP APIs | GraphQL, WebSocket, jobs, or file downloads bypass REST filters | Enforce controls at **every entry point executing an action** |

**What must be verified for a specific framework** is how routes, filters, and security are configured; do not assert that all frameworks are "allow by default" or "deny by default". This lesson does not depend on any single framework or version: **product policy must be explicit and provable by tests**.

## 2. Deny by Default must be applied across multiple layers

Consider a decision:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Even if the API exposes only two outcomes to the execution step, a policy engine may have internal states such as `NotApplicable` (no rule applies) or `Indeterminate` (unable to evaluate). Only a **valid final ALLOW/PERMIT** may proceed.

| Layer | Question | Denial principle |
| --- | --- | --- |
| **Routing** | Which endpoint/method is exposed? | No route or route not registered via the protected mechanism ⇒ do not run sensitive handlers |
| **Authentication** | Is the identity trustworthy? | Unauthenticated ⇒ do not treat caller as an authorized subject |
| **Policy decision** | Does the subject have this action? | No ALLOW found, missing rule, or policy denies ⇒ DENY |
| **Object permission** | Is the action allowed on the *specific* resource? | Wrong ID, owner, sharing, or tenant ⇒ DENY |
| **Context conditions** | Are state, time, and sensitivity valid? | Required condition unmet ⇒ DENY |
| **Enforcement** | Does the PEP receive and apply the result and obligations? | No ALLOW yet or mandatory obligation cannot be fulfilled ⇒ do not execute |
| **Outbound data** | Do responses, exports, logs, or caches leak out-of-scope data? | Emit only authorized data and filter to the proper scope |

The **Policy Decision Point (PDP)** is where decisions are made. The **Policy Enforcement Point (PEP)** is where those decisions are enforced. A framework can help attach the PEP to routes, but **the system must ensure the PEP exists at the right entry point** and has no shortcut bypassing it.

### Three different scenarios that are equally disallowed

1. **Explicit Deny:** policy forbids `document.export` for `restricted` documents.
2. **Implicit Deny:** no rule allows `viewer` to execute `document.update`.
3. **Unable to evaluate:** membership service or PDP is unavailable, so it is unknown whether the caller has permission.

The third case requires **fail closed**: do not execute the action. An appropriate system error such as `503` may be returned instead of always returning `403` and mislogging that the user definitely lacked permission. The critical point is **never converting errors into ALLOW**.

## 3. Classifying access paths: public is a defined exception

Deny by default **does not mean banning all public APIs**. Login pages, public documentation, or basic health checks may require unauthenticated access. However, public status must be **intentionally decided**, with bounded scope and data.

Example route declaration table:

| Method and path | Classification | Policy |
| --- | --- | --- |
| `GET /public/help` | Explicitly public | Only published help content |
| `POST /auth/login` | Public entrypoint | Input validation, rate limiting, and authentication mechanism |
| `GET /api/tenants/:tenantId/documents/:id` | Protected | `document.read` on exact ID and tenant |
| `PATCH /api/tenants/:tenantId/documents/:id` | Protected | `document.update` on exact ID and tenant |
| `POST /api/tenants/:tenantId/documents/:id/export` | Protected | `document.export` and data policy |
| `POST /api/tenants/:tenantId/members/:id/role` | Protected, high sensitivity | `member.role.change`, no self-escalation |
| Unclassified new route | **Not executed** | Must declare public/protected before opening |

To prevent "forgetting to attach a guard" from turning an endpoint public, use an **intentional route registration mechanism**: separate public groups, register protected groups through a helper requiring an action declaration, and run inventory checks when adding APIs.

An unmatched route may return `404`. However, **404 due to no route** differs from a policy denial decision; if someone adds a new route before the fallback without a PEP, that fallback no longer protects that route. Therefore, combine route registration design with tests covering all exposed endpoints.

### Do not confuse CORS, CSRF, and authentication with authorization

- **CORS** governs whether a browser lets JavaScript on another origin read a response; it **does not prove the caller has permission on the resource**. Non-browser clients can still send requests.
- **CSRF protection** prevents a class of unintended requests from using a user's session; it **does not decide** which documents that user may edit.
- **Authentication middleware** verifies a token/session; it does not inherently know whether the user has `document.export` on D-20.
- **Frontend route guards / hidden buttons** improve user experience; direct API requests must still be checked on the server.

All four mechanisms may be necessary, but they **do not replace** authorization checks.

## 4. Bug example: trusting route guards to apply automatically

Suppose a framework lets routes be declared with middleware:

```ts
// Design-level WRONG example, illustrative function names.
router.get("/api/documents/:id", authenticate, readDocument);

// Developer adds export route but forgets the guard.
// If the framework allows registering routes without a guard, the endpoint is open:
router.post("/api/documents/:id/export", exportDocument);
```

Even with `authenticate` on the export route, the handler can still be wrong if it relies only on a global role:

```ts
// STILL WRONG: an authenticated editor does not mean allowed to export every document.
async function unsafeExport(req: Request) {
  const user = await authenticate(req);
  if (user.role !== "editor") return forbidden();

  const document = await documents.findById(req.params.id);
  return download(document); // Missing export action, tenant, and ID checks.
}
```

Consider two distinct bug categories:

- **Enforcement attachment bug:** the handler never ran through a PEP.
- **Policy bug:** the PEP ran, but evaluation checked insufficient subject/action/resource/context conditions.

Deny by default requires addressing **both**, not merely adjusting framework configuration.

### Protecting route registration with a mandatory contract

The example below uses **framework-independent TypeScript pseudocode**. The core idea is that **all protected routes are registered through an API that requires a valid action**, rather than each handler having to remember to add a decorator.

```ts
type Action = "document.read" | "document.update" | "document.export";

type ProtectedRoute = {
  method: "GET" | "PATCH" | "POST";
  path: string;
  action: Action;
};

const documentRoutes: readonly ProtectedRoute[] = [
  {
    method: "GET",
    path: "/tenants/:tenantId/documents/:id",
    action: "document.read",
  },
  {
    method: "PATCH",
    path: "/tenants/:tenantId/documents/:id",
    action: "document.update",
  },
  {
    method: "POST",
    path: "/tenants/:tenantId/documents/:id/export",
    action: "document.export",
  },
];

// Pseudocode: SecureRouter and helpers are application abstractions.
for (const route of documentRoutes) {
  secureRouter.register(route.method, route.path, async (request) => {
    const principal = await authenticate(request);
    if (!principal) return unauthorized();

    // Path tenantId is only a client selection.
    const member = await loadVerifiedMembership(
      principal.id,
      request.params.tenantId,
    );
    if (!member || !member.active) return forbidden();

    // Load resource scoped to the verified tenant.
    const resource = await documents.findOne({
      id: request.params.id,
      tenantId: member.tenantId,
    });
    if (!resource) return notFound();

    let decision: Decision;
    try {
      const objectGrant = await loadVerifiedGrant(
        principal.id,
        resource.id,
        resource.tenantId,
      );
      decision = decide({
        member,
        action: route.action,
        resource,
        objectGrant,
      });
    } catch (error) {
      await reportPolicyEvaluationFailure(error);
      return serviceUnavailable(); // Fail closed.
    }

    if (decision !== "ALLOW") return forbidden();

    // Action handler runs ONLY AFTER ALLOW.
    return performAuthorizedAction(request, route.action, resource, member);
  });
}

// Routes outside the catalog do not run sensitive handlers.
secureRouter.fallback(() => notFound());
```

Maintain an **architectural invariant**: sensitive API modules may only be registered via `secureRouter`; other direct registration methods must be restricted through coding conventions, reviews, and automated checks. `fallback()` only handles **unmatched** requests; it cannot prevent a developer from accidentally adding a bypass handler on another router.

In a real system, `performAuthorizedAction` must also validate inputs, accept only editable fields, protect transactions/versions on writes, and fulfill mandatory obligations such as auditing or masking before emitting data. Pseudocode examples do not replace concrete framework implementations.

## 5. Explicit policy: without ALLOW, DENY

In addition to attaching a PEP to every route, the policy engine itself must have a **default deny rule**.

An example RBAC permission matrix:

| Action | viewer | editor | manager |
| --- | :---: | :---: | :---: |
| `document.read` | ✓ | ✓ | ✓ |
| `document.update` | — | ✓ | ✓ |
| `document.export` | — | — | ✓ |
| `document.share` | — | — | ✓ |

These are baseline permissions. The final decision must also satisfy:

- Subject has a valid membership **in the resource's tenant**.
- Action is **recognized and registered**.
- Subject has role permission for the action.
- Subject has permission **on the specific object**, such as ownership or a valid grant.
- Resource state and sensitivity attributes meet ABAC policy.
- No overriding deny rule exists.
- If masking or auditing is mandatory, the PEP is able to execute that obligation.

The following TypeScript snippet illustrates a **pure policy**, independent of framework defaults:

```ts
type Role = "viewer" | "editor" | "manager";
type Action =
  | "document.read"
  | "document.update"
  | "document.export"
  | "document.share";

type Member = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "draft" | "locked" | "archived";
  classification: "internal" | "restricted";
};

type Grant = {
  documentId: string;
  userId: string;
  actions: ReadonlySet<Action>;
};

type Decision = "ALLOW" | "DENY";

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  manager: new Set([
    "document.read",
    "document.update",
    "document.export",
    "document.share",
  ]),
};

const actions = new Set<string>([
  "document.read", "document.update",
  "document.export", "document.share",
]);

function decide(input: {
  member: Member | null;
  action: string;
  resource: Document | null;
  objectGrant: Grant | null;
}): Decision {
  const { member, action, resource, objectGrant } = input;

  // Unknown actions or missing information must not default to ALLOW.
  if (!member || !member.active || !resource) return "DENY";
  if (!actions.has(action)) return "DENY";
  if (member.tenantId !== resource.tenantId) return "DENY";

  // Check role permission at runtime, not solely via TypeScript types.
  const roleActions = roleGrants[member.role];
  if (!roleActions?.has(action as Action)) return "DENY";

  const isOwner = resource.ownerId === member.userId;
  const isGranted =
    objectGrant?.documentId === resource.id &&
    objectGrant.userId === member.userId &&
    objectGrant.actions.has(action as Action);

  if (!isOwner && !isGranted) return "DENY";

  if (action === "document.update" && resource.state !== "draft") {
    return "DENY";
  }
  if (action === "document.export" &&
      resource.classification === "restricted") {
    return "DENY";
  }

  return "ALLOW";
}
```

Key observations:

1. The function returns `DENY` from **default unmatched branches**; there is no `return "ALLOW"` for unknown actions.
2. A matching role still **does not bypass tenant** or object-level permissions.
3. Being the owner does not bypass state or classification conditions.
4. New actions must be explicitly added to the **action list, matrix, and execution routes**.
5. `member`, `resource`, and `objectGrant` must be server-verified. Never accept them directly from client JSON.

In the sample code, the `string` type for `action` is intentionally used to show that an unknown value at runtime is still DENIED. TypeScript types **do not validate data at runtime**.

### Do not mask system errors with an allow branch

Suppose the PDP or database reports a network error. That is not a reason to "let it through to avoid disrupting the system".

```ts
// WRONG: permission evaluation error results in granting access.
try {
  return await policy.evaluate(request);
} catch {
  return "ALLOW";
}
```

Proper approach:

```ts
try {
  const decision = await policy.evaluate(request);
  if (decision !== "ALLOW") return forbidden();
  return executeProtectedAction();
} catch (error) {
  await reportPolicyEvaluationFailure(error);
  return serviceUnavailable(); // Do not execute protected action.
}
```

A policy loading error differs from a real `DENY` returned by policy, so record distinct reason codes and monitoring. Neither, however, may lead to executing an action without a grant basis.

## 6. Where framework guards are commonly missed

A system may protect HTTP controllers well yet still leave many other paths to execute the same action.

| Entry point | Example mistake | Required enforcement |
| --- | --- | --- |
| REST controller | Forgetting `@Authorize` decorator when adding a route | Mandatory guard, action mapping, and object-level check |
| GraphQL resolver | Root query checked, nested resolver reads other users' data | Evaluate field/resource at resolver or data-access layer |
| WebSocket event | Authenticating only initial connection, allowing all events | Check action and resource on each sensitive event |
| RPC/gRPC | Internal service assumes "already on private network" suffices | Authenticate actor and check action permission on resource |
| Bulk API | Checking only one representative ID for the entire batch | Evaluate every object or use permission-constrained query conditions |
| File/static storage | API blocks download but object URL or CDN remains public | Protect URL issuance and download paths, bound lifetime and scope |
| Background job/cron | Worker uses a service account with full privileges | Bind actor/subject, tenant, action, and delegated permissions |
| Admin/support endpoint | Page hidden from regular users but API still callable | Explicit admin policy, scope, and audit |
| Search/list/autocomplete | Detail API is safe but list returns every record | Filter by tenant and object permission **inside the query** |
| Import/export/report | Data exported via a flow bypassing regular read endpoints | Separate policy by export action and actual resource set |
| Cache or snapshot | High-privilege payload reused for lower-privilege user | Cache key and permission/scope check before returning |
| Internal webhook | Trusting self-declared `userId`, `role`, or `tenantId` headers | Verify source, bind actor and task permissions |

**An action must have a consistent policy whether triggered from a browser, SDK, queue, or another service.** Never treat internal call paths as exempt from authorization merely because they do not pass through the web framework's middleware.

### List APIs and derived data

If someone has `document.read` on D-10 but not on D-20, the `GET /api/documents` response must contain only the documents they are permitted to read. Do not query everything and hide entries on the frontend. Also control counts, pagination, filters, filenames, and metadata to prevent unauthorized leakage.

Similarly, a service allowed to view a report is not inherently allowed to export thousands of records or obtain long-lived file download links. `document.read` and `document.export` must be evaluated separately.

## 7. Framework upgrades or configuration changes: preserving permission boundaries

A framework change can alter how middleware attaches to routes, annotation precedence, how controllers are registered, or how security plugins interpret endpoints.

Therefore, upgrades must be accompanied by **re-proving security invariants**, not merely checking that main pages still work.

**Testable invariants:**

- Protected routes cannot reach handlers if unauthenticated.
- Authenticated users lacking an ALLOW policy cannot run sensitive handlers.
- New routes lacking action mapping or approved public declaration do not open access.
- Every resource operation checks tenant and object-level permissions.
- Policy, membership, or mandatory obligation failures prevent the request from **executing**.
- No GraphQL, WebSocket, worker, or export path leaks out-of-scope data.
- Production environments do not enable development mocks or bypass configurations.

**Never assume** that a "secure by default" framework replaces those tests. A security mechanism may protect most routes very well yet still not understand relationships among accounts, projects, documents, and tenants.

### Reconciling route inventory with policies

A useful technique is generating an inventory of actual endpoints registered by the application (from the framework router) and comparing it against the public/protected classification list and action mapping:

```text
Registered endpoint                Classification  Action
GET  /public/help                  PUBLIC          -
GET  /api/documents/:id            PROTECTED       document.read
PATCH /api/documents/:id           PROTECTED       document.update
POST /api/documents/:id/export     PROTECTED       document.export
POST /api/members/:id/role         MISSING         <-- FAIL CI
```

For a new endpoint missing classification, the build or CI check should **fail**, requiring action and policy declaration before going live. Account for HTTP methods, wildcards, route aliases, version prefixes, dynamically generated routes, and plugin-added routes so the inventory misses nothing.

Do not make `PUBLIC` the default value of the mapping table. Every public exception must be confirmed to **neither disclose nor modify sensitive resources**, even when accessed unauthenticated.

## 8. Testing denial capability: changing one variable at a time

Passing tests for an admin role are **not enough** to prove deny by default. Negative tests and missing/invalid configuration scenarios are required.

Suppose An is an `editor` in tenant A, allowed to update D-10 but only read D-20. Binh has role `editor` in tenant B and owns D-30.

| Test case | Request or variation | Expected outcome |
| --- | --- | --- |
| 1 | An reads D-10, valid permissions | ALLOW if other conditions hold |
| 2 | An updates D-20 (shared read-only) | DENY |
| 3 | An reads D-30 in tenant B | DENY |
| 4 | Viewer A calls `document.update` | DENY |
| 5 | Editor A calls new action `document.bulkDelete` without policy | DENY |
| 6 | Add new protected endpoint without declaring action | Registration/CI fails or runtime does not execute handler |
| 7 | Unauthenticated user calls protected route | Handler does not run; typically 401 |
| 8 | PDP returns `NotApplicable` | Do not execute |
| 9 | PDP timeout or missing membership data | Do not execute; appropriate error response |
| 10 | Policy returns `PERMIT` with unsupported mask obligation | Do not emit unmasked data |
| 11 | An modifies `tenantId`, `role`, `ownerId` in body/header | Permissions unchanged; server still DENIES when appropriate |
| 12 | An calls export via GraphQL, WebSocket, or worker | Requires separate export permission on exact resource |
| 13 | Batch has valid D-10 and unauthorized D-20 | Do not update D-20, per batch policy |
| 14 | Cache holds record viewed by manager | Editor receives no out-of-scope data |
| 15 | Alter middleware ordering in test environment | Security tests catch the bypass path |
| 16 | Upgrade framework/plugin | Inventory and negative tests continue to pass |
| 17 | Disable test mock bypass in production | Requests are not automatically ALLOWED |
| 18 | Permission revoked or document changes tenant mid-operation | Do not commit out-of-policy action per chosen consistency policy |

Tests should call **real endpoints**, inspecting responses, database state, and side effects, rather than unit-testing only the `decide` function. A correct policy function does not protect an endpoint that **forgot to call** it.

### Testing concurrent update operations

For `document.update`, consider this scenario:

1. Server verifies An can edit D-10.
2. Manager revokes An's permission or moves D-10 to another tenant.
3. An's request attempts to update based on stale data.

If the system requires permissions to remain valid up to commit time, an appropriate strategy is required: transactions, locks or versioning of permission and resource records, or re-evaluation prior to writing. Checking only when opening the request may not suffice.

### Monitoring and auditing

Monitor signals related to lost enforcement: high request counts to unmapped endpoints, abnormal `DENY` rates, policy service timeouts, actors targeting wrong tenants, or sensitive operations executed without a corresponding policy decision.

An audit event can record:

```json
{
  "actorId": "user-An",
  "tenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-20",
  "decision": "DENY",
  "reasonCode": "OBJECT_ACCESS_DENIED",
  "policyVersion": "documents-v3",
  "correlationId": "req-901"
}
```

Auditing aids investigation but **does not replace blocking requests**. Do not log passwords, tokens, full document contents, or unnecessary private data. For sensitive policies, auditing may be a mandatory obligation; when that obligation fails, the PEP must handle it per the fail-closed contract.

## 9. Case study exercise: new endpoint bypassing the guard

A customer management app has three roles per tenant:

- `viewer` has `customer.read` on assigned customers.
- `sales` has `customer.read` and `customer.update` on assigned customers.
- `manager` additionally has `customer.export` on the set of customers belonging to their managed team.
- Each tenant is isolated. No role in tenant A implicitly has rights in tenant B.

Two existing endpoints are protected by middleware, where `requireCustomerAction` is a PEP loading the customer and checking membership, tenant, and object-level permissions on the server:

```ts
router.get("/customers/:id", requireLogin,
  requireCustomerAction("customer.read"), readCustomer);
router.patch("/customers/:id", requireLogin,
  requireCustomerAction("customer.update"), updateCustomer);
```

A developer adds a route:

```ts
router.get("/exports/customers", exportAllCustomers);
```

Inside `exportAllCustomers`, the code queries the customers table by a client-supplied `tenantId` and returns a CSV.

**Questions:**

1. Point out **at least three vulnerabilities** in the new export flow.
2. If a tenant A manager calls export for tenant B data, how must the server handle it?
3. Design a mechanism forcing all new routes to declare `PUBLIC` or `PROTECTED + action`.
4. Propose three negative tests to prevent regression.

### Answer hints

**Three main vulnerabilities:** the export route has no enforcement attached; it does not check `customer.export` and team-scoped customer permissions; it trusts client-supplied `tenantId`. Adding only `requireLogin` is still insufficient, because logged-in users could export data outside their authority.

**Tenant A manager requesting tenant B:** **DENY or conceal resource existence** because there is no valid membership/scope in B. Never execute an export query using a tenant chosen solely by the client.

**Design mechanism:** separate an approved public route catalog; force protected routes to register through a wrapper requiring an action; have the PEP load membership and resources from the server; verify full route inventory against the catalog in CI; block any action lacking an ALLOW policy.

**Three suggested tests:**
- Viewer A calls export on their own customer: **DENY** due to lacking the export action.
- Manager A sends `tenantId=B`: **DENY**, no CSV rows or metadata from B returned.
- Register another export route without declaring an action/PEP: **CI or route registration fails**, or the handler is disallowed from running.

Additional tests can cover policy timeouts, direct SDK calls, list queries, and exports containing customers outside the team.

## Key Takeaways

**Not relying on framework defaults** means the application **proactively designs and verifies Deny by Default** from route registration down to policy evaluation and enforcement on concrete resources. A framework can provide middleware, annotations, or filters, but the product must ensure every sensitive action has an enforcement point, unmatched policies yield no ALLOW, and authorization evaluation failures do not open access. Verify full subject–action–resource–context, tenant, and object-level permissions, protect all APIs/workers/exports, inventory routes, and run negative tests whenever adding features or upgrading frameworks.
