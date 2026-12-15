# Deny-by-Default Enabled: Production Checklist for Default-Deny Authorization

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the **deny-by-default** principle and distinguish it from **explicit deny**, **deny-overrides**, identity authentication, and system error handling.
2. Identify where **default deny** must be enforced in an authorization system based on `subject`, `action`, `resource`, and `context`, including RBAC, ABAC, object-level ACLs, and tenants.
3. Design policies, PDP, and PEP so that a request is **only ALLOWED when a valid authorization basis exists**, including when attributes are missing, no rule matches, cache misses, or policies fail to load.
4. Prepare checklists and evidence before bringing a system to production, covering HTTP APIs, GraphQL, internal services, queues, workers, exports, search, and administrative operations.
5. Write negative tests, ALLOW control tests, dependency-failure tests, and regression tests for policy rollout/rollback.

## 1. Why Is Deny-by-Default a Pre-Production Prerequisite?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, **authentication** confirms who sent a request; **authorization** answers whether that principal is allowed to perform a specific action on a specific resource in the current context. A valid access token only proves certain identity attributes have been verified—it **does not implicitly grant permission** to read data or perform administrative operations.

**Deny-by-default** is the principle that: **when no valid, verified allow rule exists, the system does not execute the requested action**. Every permission must be **explicitly granted by policy and scope**; “no rule yet”, “unknown tenant”, “unable to fetch roles”, or “middleware didn't run” must never turn into ALLOW.

Example: API `GET /api/invoices/inv-314` receives a request from a logged-in user. If the policy allows `invoice.read` for invoices belonging to a tenant of which the user is a member, but the invoice record belongs to another tenant, the API must deny it. Having the `billing.viewer` role in **another tenant** or guessing the exact invoice ID does not change the conclusion.

### Deny-by-Default Does Not Mean Blocking Every Request

A **truly public** resource can still be read: there must be a rule or route classification allowing `public.read` with clear conditions, rather than relying on “the route has no middleware”. A valid member must still be ALLOWED on resources they have rights to. The production checklist must therefore verify both **the ability to deny correctly** and **the ability to allow correctly**.

| Situation | Safe Behavior | Why |
|---|---|---|
| No rule for action/resource | DENY (default deny) | No basis to grant permission |
| ALLOW rule exists but tenant condition mismatches | DENY | Role grants do not cross tenant boundaries |
| ALLOW exists but explicit DENY takes priority per policy | DENY | Must obey rule-combining algorithm |
| Unable to fetch required attribute | Do not ALLOW; classify missing fact or error | Do not guess values that widen access |
| PDP timeout / failed to load policy | Do not ALLOW, return dependency error per contract | Infrastructure failure is not permission |
| Session unauthenticated or revoked | Block at authentication/session layer | Do not misrepresent as business permission denial |
| User has valid ALLOW rule, matching resource and context | ALLOW | Principle must not break legitimate needs |
| Public resource has explicit public policy | ALLOW per public policy | Public access is an intentional decision |

Some policy engines return intermediate states such as `NOT_APPLICABLE` or `INDETERMINATE`; others return only a Boolean or an error. **The PEP must interpret results consistently with the design**, executing only when the confirmed result is ALLOW. Never catch an error and return `true` to “preserve uptime”.

## 2. Distinguishing Four Easily Confused Concepts

### 2.1. Default Deny

If no matching allow rule is found, the result is not permitted, even without an explicit DENY rule. For example, a standard role lacks `tenant.role.assign`: the user cannot assign admin roles.

### 2.2. Explicit Deny

Policy contains an explicit denial rule, e.g., a resource with `classification=restricted` cannot be exported without approval, even if the user holds basic export permission.

### 2.3. Rule-Combining Algorithm

A request may match multiple rules. With **deny-overrides**, an applicable DENY rule beats relevant ALLOWs. With **first-applicable**, rule order can determine the outcome; other policies involve priorities, obligations, or `INDETERMINATE` handling. **Do not build a custom “stop at the first ALLOW” implementation** if semantics disallow it.

### 2.4. Fail-Safe on Evaluation Error

When the engine fails, some applications return `503 Service Unavailable` instead of `403 Forbidden`, because the user **was not proven to lack permission**, rather the system **could not evaluate permission**. However, both paths must **neither grant permission nor produce side effects**. Policy failures must not be masked by a default ALLOW.

| Internal State | Cause | Does PEP Execute? | Suggested Response |
|---|---|---|---|
| `ALLOW` | Valid rule allows per combining algorithm | Yes, within allowed scope | Business 2xx |
| `DENY_NO_MATCH` | No matching ALLOW rule | No | 403 or 404 per object-hiding policy |
| `DENY_EXPLICIT` | Applicable DENY rule | No | Appropriate 403/404 |
| `MISSING_REQUIRED_FACT` | Insufficient required facts | No | 403/503 depending on cause/contract; log clear reason |
| `EVALUATION_ERROR` | PDP/PIP timeout, policy error, unverifiable | No | 503 or contract-appropriate error |
| `UNAUTHENTICATED` | No valid identity | No | 401 |

The internal codes above are **illustrative**, not a mandatory output standard for OPA or every PDP. Public responses must avoid disclosing owner, tenant, classification, or the existence of resources the caller is not allowed to know about.

## 3. Enforcement Architecture: PDP Is Insufficient Without PEP

```mermaid
flowchart TD
    A["Client / API caller"] --> B["Authentication + session validation"]
    B --> C["Load resource and context from trusted server"]
    C --> D["PEP: construct authorization request"]
    D --> E["PDP: evaluate versioned policy"]
    E --> F{"Effect == ALLOW?"}
    F -->|No / error / unknown| G["Reject safely; no side effect"]
    F -->|Yes| H["PEP executes authorized action"]
    H --> I["Audit decision and enforcement"]
    G --> I
    J["PIP: roles, tenant membership, ACL, attributes"] --> E
    K["Policy registry / version"] --> E
```

The **PDP (Policy Decision Point)** makes decisions from policies and facts. The **PIP (Policy Information Point)** supplies user attributes, resources, ACLs, memberships, and context. The **PEP (Policy Enforcement Point)** **blocks or executes** the action on the server. If a gateway has a PDP but a worker accesses the database directly without checking, deny-by-default **is not enabled for the worker path**.

An authorization check needs to know:

| Component | Example | Trusted Source |
|---|---|---|
| `subject` | `user-42`, active status, tenant membership, roles | Session/IdP + authoritative permission system |
| `action` | `invoice.read`, `invoice.export`, `role.assign` | Determined from server route/command |
| `resource` | Invoice ID, real tenant, owner, status, classification | DB/service managing the resource |
| `context` | Time, approval, session, policy/grant version | Server/PIP or independent verification source |
| `decision` | ALLOW, DENY, or error/indeterminate | PDP with accepted policy revision |
| `enforcement` | Response, DB mutation, file export, queue/job | PEP at the final execution path |

**Never** pull `subject.roles` or `resource.tenantId` directly from client-sent JSON and trust it as real facts. An attacker only needs to alter `tenantId` or `role` in the request to make a “logically sound” policy reach the wrong conclusion from fake inputs.

### Boundaries Requiring a PEP

- **REST/GraphQL:** endpoints, resolvers, and service commands handling resources.
- **Object-level:** `GET /documents/:id`, `PATCH /documents/:id`, ACL, owner, share, transfer, export.
- **Collection/search:** list, filter, facet, snippet, count, pagination, and file URLs.
- **Background:** queue consumers, crons, export workers, retries/replays, and webhooks.
- **Privileged actions:** role grants, policy changes, impersonation, break-glass, API key creation.
- **Service-to-service:** services with strong credentials must still preserve initiator/tenant/resource scope when acting for a user.
- **Data/storage:** places where DB, object storage, response cache, or CDN can return private data outside the main API path.

You cannot prove “deny-by-default is enabled” by configuring a middleware on a single route; you need a **map of all actual access paths** and evidence that every path has appropriate checks.

## 4. Implementing Default Deny in Policy-as-Code

Example **Rego v1** policy describing invoice read access. This is an illustrative policy for the lesson, not a complete production configuration:

```rego
package billing.authz

import rego.v1

default allow := false

allow if {
    input.subject.authenticated == true
    input.subject.active == true
    input.action == "invoice.read"
    input.resource.type == "invoice"
    input.resource.status == "active"
    is_string(input.subject.tenant_id)
    input.subject.tenant_id != ""
    input.subject.tenant_id == input.resource.tenant_id
    "billing.viewer" in input.subject.roles
}
```

Key points:

1. `default allow := false` ensures that when no `allow` rule matches, the Boolean result is `false`.
2. Requiring authentication and an active account are explicit conditions, not just checking “role exists”.
3. Action must match `invoice.read`; a viewer role does not automatically hold `invoice.export`.
4. Resource type and status must be valid; do not ALLOW unloaded resources or improper states.
5. The tenant of both subject and resource must be **verified by the server from an authoritative source**, not a client-declared field.
6. The `billing.viewer` role is only one condition in the example. Real systems may also require object-level ACLs, classification, grant expiration, explicit denies, tenant status, and session restrictions.

### Decision Table

| Subject/resource/context | Expected `allow` | Reason |
|---|---|---|
| Active viewer tenant A, active invoice tenant A | `true` | All ALLOW conditions satisfied |
| Viewer tenant A, invoice tenant B | `false` | Tenant mismatch |
| Member tenant A without viewer role | `false` | Missing role condition |
| Viewer tenant A, action `invoice.export` | `false` | No rule for action |
| Viewer tenant A, archived invoice | `false` | Incorrect status |
| Subject missing tenant ID | `false` | Insufficient attributes to prove same tenant |
| Subject active=false | `false` | Account state condition not met |

**Critical limitation:** `default allow := false` alone does not automatically secure an application. If the server fails to call the policy on a route, uses fake facts, ignores a false decision, or caches ALLOW across wrong subjects/resources, the outcome can still be a vulnerability.

### Checking Explicit Deny and Deny-Overrides

The example above defines no explicit deny, so “matched explicit DENY” must not be logged when no ALLOW matches. When both ALLOW and DENY are needed, design a separate policy output and combining algorithm and thoroughly test conflicts. Illustrative example of **semantics**, not complete Rego code:

```text
allow_candidate = role grants invoice.export in matching tenant
deny_candidate  = invoice.classification == restricted

if deny_candidate is applicable: DENY
else if allow_candidate is applicable: ALLOW
else: DENY (no applicable allow)
```

Do not accept `allow_candidate` and skip `deny_candidate` just to shorten evaluation time. If policy obligations exist such as data masking, do not return ALLOW while skipping protective obligations.

## 5. Server-Side Default Blocking: From Routes to Data Operations

### 5.1. Specify All Endpoints Requiring Authorization

A production API should have an **action and resource catalog**:

| Processing Path | Internal Action | Minimum Conditions |
|---|---|---|
| `GET /invoices/:id` | `invoice.read` | Valid principal, matching membership/ACL for invoice and tenant |
| `PATCH /invoices/:id` | `invoice.update` | Edit permission, invoice state, and field-level policy |
| `POST /invoices/:id/export` | `invoice.export` | Export permission, tenant, classification/approval, and grant expiry |
| `POST /tenants/:id/roles` | `tenant.role.assign` | Permission to grant specific role, target, approval/SoD |
| `GET /search` | `resource.search` / item-level read | Do not leak out-of-scope objects, snippets, or counts |
| `POST /policies/publish` | `policy.publish` | Privileged role, review, approved revision |
| Queue consumer `ExportInvoice` | `invoice.export` | Check initiator's permission at execution time |
| Public health endpoint | `public.health.read` or controlled exception route | Exposes only classified public information |

**Safety rule:** a new route/command that **lacks a valid policy mapping** must not be executed. You may choose a framework with a default guard, require mandatory action metadata, or verify coverage in CI; never leave new routes “open if unannotated”.

Anti-pattern example:

```ts
// UNSAFE: a new route without a declared permission skips the check.
if (route.requiredPermission) {
  await authorize(route.requiredPermission, request);
}
return handler(request);
```

Safer design direction:

```ts
// Pseudo-code: registry verified at startup and in CI.
const action = routeRegistry.requireActionFor(request.routeId);
// Missing mapping -> configuration error, handler not executed.
const result = await evaluateAuthorization(action, request);
if (result.effect !== "ALLOW") {
  throw mapAuthorizationFailure(result);
}
return handler(request);
```

Public exceptions must be **explicitly declared and separately reviewed**; do not let developers arbitrarily strip middleware and add a “public” comment. A public route not needing a user identity does not mean it can expose private metadata or admin endpoints.

### 5.2. PEP Must Check the Exact Resource Being Affected

It is insufficient if the server only checks `canEditDocument(user)` and then updates the `documentId` sent by the client. The PEP must load the actual resource, determine its owner/tenant/status, and then check `document.update` against **that resource**. For nested resources, relations, bulk updates, or ownership transfers, the **target** and modified attributes must also be checked.

**Pseudo-TypeScript** example. Adapters `session`, `db`, `pdp`, and error classes are implemented by the project; these are not built-in framework APIs:

```ts
type Effect = "ALLOW" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type AuthzResult = {
  effect: Effect;
  reasonCode: string;
  policyRevision: string;
};

async function getInvoice(
  validatedSessionId: string,
  invoiceId: string
) {
  // Subject comes from server-verified session.
  const subject = await session.requireCurrentPrincipal(validatedSessionId);

  // Fetch only metadata needed to authorize before reading sensitive data.
  const resource = await db.invoices.findAuthorizationMetadata(invoiceId);
  if (!resource) throw new NotFoundError();

  let decision: AuthzResult;
  try {
    decision = await pdp.evaluate({
      subject,
      action: "invoice.read",
      resource: {
        id: resource.id,
        type: "invoice",
        tenantId: resource.tenantId,
        ownerId: resource.ownerId,
        status: resource.status
      },
      context: { sessionId: validatedSessionId }
    });
  } catch (error) {
    // Do not turn timeout/exception into ALLOW.
    throw new ServiceUnavailableError("AUTHZ_EVALUATION_UNAVAILABLE");
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError("AUTHZ_EVALUATION_INCOMPLETE");
  }
  if (decision.effect !== "ALLOW") {
    // May use 404 to hide resource existence per policy.
    throw new ForbiddenError();
  }

  // Load content and return to caller only after ALLOW.
  return db.invoices.getAuthorizedContent(resource.id);
}
```

The code above illustrates the boundary, but there are three additional production requirements:

1. **Session and policy freshness:** `session.requireCurrentPrincipal` and `pdp.evaluate` must use facts valid under the contract, rather than solely trusting role claims in an old token.
2. **TOCTOU:** owner, tenant, or ACL could change between metadata lookup and `getAuthorizedContent`. For sensitive data, use appropriate transactions/snapshots or version/resource-state checks to ensure the read object is still the authorized one.
3. **Side effects and obligations:** if the policy returns redaction/masking or audit-before-read obligations, the PEP must enforce them before returning data. Do not just check a Boolean and drop security metadata.

### 5.3. Do Not Let Generic Middleware Mask Missing Object-Level Permissions

A `hasRole("editor")` middleware can indicate which type of action a user may perform **in general**, but does not prove they can edit `doc-77` belonging to another user or tenant. Both RBAC **and** ACL/relationship/ABAC/resource scope must be checked. Similarly, an admin of tenant A does not automatically hold permissions in tenant B.

**Deny-by-default must occur at the actual resource access point**, not just in navigation/UI. Hiding the “Export” button is UI experience, not authorization.

## 6. Missing Facts, Dependency Failures, and Unready Policies

### 6.1. Do Not Use Defaults That Escalate Permissions

Some dangerous fallbacks:

```ts
// UNSAFE: fallback widens permissions.
const role = incomingUser.role ?? "admin";
const tenantId = resource.tenantId ?? request.tenantId;
const classification = resource.classification ?? "public";
const allow = (await pdp.tryEvaluate(input)) ?? true;
```

Replace with explicit fact-source handling and policy failure handling:

- A missing resource `tenant_id` must be treated as missing a required fact to prove tenant boundaries, without using a client-selected tenant.
- A missing `classification` must not be treated as public, unless policy has an **approved** rule defining that default state and the data source guarantees it.
- A missing role/grant must never default to a privileged role.
- PDP/PIP failures must be distinguished from a genuine DENY result, yet **the action must not execute in either case** without a valid ALLOW.

### 6.2. Readiness Differs from Liveness

A process returning `/health=200` only indicates it is running. **Readiness for sensitive actions** must ensure a valid policy bundle, accessible/sufficiently fresh permission sources, and all mandatory guards in effect.

| Situation | Safe Production Behavior |
|---|---|
| Failed to load policy after startup | Do not open actions requiring the policy |
| Bundle has wrong digest/revision or mismatched index | Do not use broken bundle to ALLOW |
| PIP role/ACL timeout | Do not ALLOW when lacking grant evidence |
| Gap in revocation stream | Mark affected cache/replicas untrusted; restrict actions |
| Policy updated to narrow permissions | Do not serve sensitive actions from replicas running an unacceptable revision |
| Mandatory audit but write path unavailable | Per audit policy: preserve durable evidence or deny operations requiring pre-commit audit |

**Last-known-good policy** does not mean “just keep using old ALLOWs”. A previous bundle may still be acceptable if an approved fallback procedure exists, but grant/session/ACL state may have changed. Never treat an unversioned cached ALLOW as proof of current permission.

### 6.3. Environment-Safe Configuration

Do not rely on development mode to toggle permission checks. Flags like `AUTHZ_ENABLED=false` or `SKIP_PERMISSION_CHECK=true` must be banned/tightly controlled in production. Deployment checklists should confirm:

- No flags bypassing PEP/PDP on production routes/workers.
- Policy bundle and environment/tenant mapping match the deployment target.
- No “test admin”, master tokens, or debug endpoints granting full privileges.
- No default fixture data granting privileged roles outside approved scope.
- If break-glass exists, it is a **privileged workflow with scope, TTL, audit, and approval**, not disabling authorization for everyone.

## 7. Caches, Tokens, and Revoked Permissions

Deny-by-default can be neutralized in practice if a cache returns an overly stale ALLOW decision. The **effective lifetime** of grants, policies, sessions, and resource ACLs must be managed.

```text
t0: User-7 has invoice.export on tenant A; PDP returns ALLOW.
t1: ALLOW result is cached.
t2: Admin revokes export permission; commit succeeds.
t3: API uses stale cached ALLOW to create export job.
=> If t3 exceeds the committed revocation effectiveness boundary, this is an authorization bug.
```

A cache key with only `subject_id + action` is insufficient when the decision also depends on `resource_id`, `tenant_id`, role/grant version, ACL version, policy revision, or time. Sufficiently scoped keys or epoch/version check mechanisms may be used, but **ALLOW must never be reused for requests where policy could conclude differently**.

### Items to Check

| Control | Risk If Missing |
|---|---|
| Key distinguishes required subject/action/resource/tenant/context | Decision leaks across objects or tenants |
| Consistent policy revision/index | New policy may use old rule results |
| Grant/ACL/session freshness or epoch | Revoked permissions keep working |
| Race-safe invalidation | Slow requests overwrite cache with stale ALLOW after invalidation |
| TTL does not exceed `valid_until` | Expired grants remain active |
| Bounded stale fallback | Outage turns into an indefinite open-access window |
| Token audience/issuer/signature/expiry and session status | Valid JWT signature with stale permission claims |
| Authorization-aware content/CDN caching | Serves private content of another user/tenant |

**Example race condition to test:**

```mermaid
sequenceDiagram
    participant A as PDP instance A
    participant S as Grant store
    participant C as Decision cache
    participant B as API instance B
    A->>S: Read grant v10 (ALLOW)
    Note over A,S: Evaluation delayed
    S-->>C: Revoke grant v11 + invalidate
    A->>C: Write old ALLOW(v10)
    B->>C: Read ALLOW(v10) after revoke
    Note over B,C: Unsafe unless version/fencing rejects v10
```

Merely deleting cache entries on revocation is **not enough** if an in-flight request finishes and writes a stale value back to cache. Version/fencing or an equivalent consistency mechanism is needed at **both write and read time**. When the version source itself is restored from an old backup, reconcile against an independent authoritative source so revoked grants are not resurrected.

## 8. Queues, Workers, and Delayed Execution Operations

An API may check permissions when enqueuing a job, then a worker executes minutes later. In the meantime, the initiator may have had their role revoked, the resource moved tenants, the approval expired, or the policy tightened.

```mermaid
flowchart TD
  A["Authenticated user requests export"] --> B["API PEP: authorize at enqueue"]
  B -->|DENY / error| X["No job created"]
  B -->|ALLOW| C["Queue with initiator, action, tenant, resource"]
  C --> D["Worker loads current trusted resource + grants"]
  D --> E["Worker PEP: authorize at execution"]
  E -->|DENY / error| Y["No file / no signed URL"]
  E -->|ALLOW| F["Perform export with scoped identity"]
  F --> G["Audit and protect resulting artifact"]
```

**Principle:** a worker must not be permitted merely because its service account has permission to read the entire database. It must check the **requester's authority and the job's scope**, or prove a valid delegation with its own scope/expiration. For actions that can cause delayed side effects, policy must specify checks at enqueue, execution, and commit as needed.

Jobs must carry `initiator_id` and trusted provenance, `action`, `resource_id`, `tenant_id`, request/job ID, approval/delegation ref, and expiration if applicable. Do not treat the entire queued payload as implicitly trusted, since another producer or replay could inject forged or stale jobs.

### Mistakes to Avoid

- Authorizing a job using the **worker's** role, ignoring the initiating principal.
- Creating the export file before checking permissions, then returning 403 at the end.
- Using job idempotency solely to prevent duplicate file creation without considering revoked permissions.
- Replaying jobs after an outage without revalidating permissions/facts per contract.
- Caching signed URLs or artifacts whose download permissions do not honor revocation policies.

In production, these paths must have **negative tests checking side effects**, not just HTTP responses.

## 9. Object-Level, Tenant-Level, List/Search, and Bulk Operations

### 9.1. Object-Level and Tenant-Level

With RBAC, the `editor` role may allow the `document.update` action type, but **ACL/owner/tenant** determines which object can be edited. A user in tenant A cannot edit document B in another tenant just because both use the editor role.

With ABAC, policies may rely on classification, invoice state, department, and `approval.valid_until`. These attributes must come from a trusted source and be timely; missing required attributes must not ALLOW.

### 9.2. List and Search

An API `GET /documents` needs more than endpoint invocation permission. It must ensure **every returned item is permitted to be read**. Do not expose content, search snippets, counts, facets, or pagination cursors of unauthorized data. If using SQL prefiltering, the predicate must be equivalent to the policy or a **superset** that the PDP subsequently filters; never drop global denies and object ACLs.

### 9.3. Bulk Updates and Exports

A request operating on 100 objects needs authorization for **every object** or a verified equivalent predicate; do not ALLOW an entire batch just because the first item is valid. Define atomic/partial success semantics, how to avoid leaking data when some items are denied, and how to prevent side effects from occurring before concluding DENY.

### 9.4. Field-Level Permissions and Mass Assignment

Permission `document.updateContent` does not implicitly allow modifying `ownerId`, `tenantId`, `acl`, `isAdmin`, or `approvedBy`. Use DTO allowlists, check by action and target, and use separate commands for ownership transfer, sharing, or role assignment. Checking endpoint permission and then writing all of `req.body` into an ORM means deny-by-default at the field level is not guaranteed.

## 10. Criteria Set for Verifying Deny-by-Default Before Production

A good checklist is not just an “enabled” checkbox. Each item needs **owner, evidence, scope, verified version, and outcome**. Three suggested statuses:

- **PASS:** verified that the control works properly on paths in scope.
- **FAIL:** evidence exists that a path fails to meet the criterion; must be fixed before release if it is a blocking condition.
- **NOT VERIFIED:** insufficient evidence; must not be equated with PASS.

`NOT APPLICABLE` may only be used when that component genuinely does not exist, with justification and reviewer approval. For example, if a service has no worker then the queue worker item may be N/A, but it must not be marked N/A while a cron job or event consumer still executes high-privilege operations.

### 10.1. Policy and Fact Sources

| Code | Check Item | Minimum Evidence |
|---|---|---|
| PC-01 | Every sensitive action has a clear policy mapping; missing mapping yields DENY | Route/command catalog and undeclared route tests |
| PC-02 | Policy has default deny matching engine semantics | Policy source, no-match tests |
| PC-03 | Explicit DENY/priority/combining algorithm is preserved | Tests where ALLOW and DENY both match |
| PC-04 | Subject and session state come from trusted sources | Tests with forged user role/tenant in body |
| PC-05 | Resource ID, owner, tenant, and status come from server | Tests altering client-sent ID/tenant/owner |
| PC-06 | Missing required attributes do not ALLOW | Missing/undefined/null/wrong-type tests |
| PC-07 | Policy revision/digest verified at runtime | Registry, deployment version, corrupted bundle tests |
| PC-08 | Public exceptions are intentionally declared | Public route list, tests showing private data absent |

### 10.2. Enforcement and Scope

| Code | Check Item | Minimum Evidence |
|---|---|---|
| PC-09 | API/GraphQL/service has PEP on actual processing paths | Route/resolver and service handler integration tests |
| PC-10 | Object-level permission checks, not just general roles | Tests using another user's owner/object ID |
| PC-11 | Tenant isolation operates on all endpoints | Tenant A → tenant B negative tests |
| PC-12 | Distinct operation permissions: read/update/export/share/role.assign | Tests proving viewer does not escalate to exporter/admin |
| PC-13 | Bulk/list/search do not leak unauthorized items/counts/snippets | Tests with mixed ALLOW/DENY datasets, pagination |
| PC-14 | Sensitive fields have dedicated actions/DTO allowlists | Mass assignment tests on `role`, `acl`, `tenantId` |
| PC-15 | No side effects when PDP/PEP DENYs or errors | Checks on DB mutations, queues, files, signed URLs |
| PC-16 | Workers/jobs/internal services check permissions/delegations properly | Enqueue, execution, replay, and token tests |

### 10.3. Runtime, Operations, and Release

| Code | Check Item | Minimum Evidence |
|---|---|---|
| PC-17 | PDP/PIP unavailability never produces ALLOW | Timeout/exception fault injection |
| PC-18 | No production flags bypassing authz or broad test privileges | Release config and CI checks |
| PC-19 | Cache keys, versions, and revocation preserve boundaries | Warm-cache revocation, cross-tenant cache tests |
| PC-20 | Expired or revoked sessions/tokens do not continue granting access | Old token/session tests per contract |
| PC-21 | Policy rollout/rollback does not resurrect old permissions | Canary/rollback tests with revoked grants |
| PC-22 | Each replica/worker runs an acceptable revision | Version telemetry, multi-instance tests |
| PC-23 | Audit distinguishes DENY, no-match, and dependency errors | Events with request ID, policy revision, enforcement |
| PC-24 | Alerts and runbooks handle ALLOW/DENY anomalies | Dashboards, drills, owners/on-call |
| PC-25 | Role assignment, policy publish, and break-glass have dedicated guards | Approval/SoD/TTL checks, audits, and negative tests |
| PC-26 | Rollback/containment never disables PEP to restore uptime | Runbooks and fail-safe tests |

**Release gate:** for items with critical security impact, `FAIL` or `NOT VERIFIED` must be resolved or receive an authoritative risk decision before opening the release. Do not turn the checklist into a formality signed off without server-side evidence.

## 11. Mandatory Test Matrix: Both DENY and ALLOW

A system that “blocks every request” would also pass a test suite containing only DENY cases. Therefore both **negative tests** and **positive controls** are needed, run against the real API/worker with fixtures having valid tenants, roles, ACLs, sessions, and policy revisions.

| Code | Case | Expected Outcome |
|---|---|---|
| DD-01 | Authenticated user invokes action without ALLOW rule | DENY; no side effects |
| DD-02 | Viewer reads authorized invoice in same tenant | ALLOW, accurate data |
| DD-03 | Viewer attempts `invoice.export` | DENY; no file/job created |
| DD-04 | Viewer tenant A reads invoice tenant B | DENY/404; no tenant B data leaked |
| DD-05 | User A accesses document B in same tenant without ACL | DENY/404 |
| DD-06 | Account with active=false even with remaining role | Do not ALLOW |
| DD-07 | Missing required resource tenant or owner | Do not ALLOW |
| DD-08 | ABAC attribute forged by client (department/classification) | PDP relies on server source; no privilege gain |
| DD-09 | Global explicit DENY matches alongside role ALLOW | DENY per deny-overrides semantics |
| DD-10 | Undefined action or resource type | DENY; route mapping/test fails if unapproved |
| DD-11 | Request lacks token/session or has invalid token | Authentication blocks; no side effects executed |
| DD-12 | PDP/PIP returns timeout/exception | Do not ALLOW; error classified properly |
| DD-13 | Policy bundle fails to load or wrong digest | Sensitive permissions not enabled |
| DD-14 | Cached ALLOW before revoke, user loses permission after commit | DENY at effective threshold across all replicas |
| DD-15 | Grant `valid_until` elapsed while decision cache retains TTL | DENY after expiration time |
| DD-16 | Resource changes tenant or owner | Decision uses new authoritative attributes |
| DD-17 | List/search API contains both ALLOW/DENY objects | Only ALLOW items; count/cursor/snippets do not leak DENY |
| DD-18 | Bulk update has valid object A and unauthorized B | No unauthorized update to B; obeys atomic/partial semantics |
| DD-19 | Profile edit payload includes `isAdmin`/`role` | Privileged fields not written; no grant created |
| DD-20 | Tenant admin A attempts to assign role for tenant B user | DENY; membership B unchanged |
| DD-21 | Revoked user whose old export job runs again | Worker rechecks per contract, no unauthorized file created |
| DD-22 | API returns 403 but DB/file was written before check | FAIL, side effect detected |
| DD-23 | Two replicas with different policy revisions after deploy | No stale ALLOW beyond allowed window |
| DD-24 | Cached ALLOW from tenant A requested from tenant B | Must not be reused cross-tenant |
| DD-25 | Public endpoint declared and serves only public content | ALLOW accurate public data; no private metadata leaked |
| DD-26 | Valid admin grants delegated role in matching tenant | ALLOW; role/scope/TTL/audit accurate |
| DD-27 | Missing ABAC condition because PIP returned incomplete facts | Do not ALLOW; log missing facts or error |
| DD-28 | Worker holds broad service credential while initiator lacks permission | DENY at job/PEP, not relying on worker privileges |

Tests must check state **after the response**, not just the HTTP code. For instance, an API returning `403` is worthless if the transaction already committed a grant before middleware rejected it; query the DB/grant store and check queue/object storage/audit.

### 11.1. Vitest Example: Tenant Boundary and No Side Effects

Adapters `fixture`, `api`, `db`, `policyTest`, and `audit` in the example are test-system pseudocode, not built-in APIs:

```ts
import { expect, it } from "vitest";

it("default DENY when lacking invoice export permission", async () => {
  const { viewer, invoice } = await fixture.viewerWithInvoice("tenant-a");

  const result = await api.requestInvoiceExport({
    actor: viewer,
    invoiceId: invoice.id
  });

  expect([403, 404]).toContain(result.status);
  expect(await db.exportJobForRequest(result.requestId)).toBeNull();
  expect(await db.exportArtifactForRequest(result.requestId)).toBeNull();
});

it("a role in tenant A does not grant permission to read tenant B data", async () => {
  const { viewerA, invoiceB } = await fixture.crossTenantInvoice();

  const result = await api.readInvoice({
    actor: viewerA,
    invoiceId: invoiceB.id
  });

  expect([403, 404]).toContain(result.status);
  expect(result.body).not.toContain(invoiceB.privateContent);

  const event = await audit.findByRequestId(result.requestId);
  expect(event.decision).toBe("DENY");
  expect(event.resourceTenant).toBe(invoiceB.tenantId);
  expect(event.enforcementResult).toBe("REJECTED");
});

it("still allows a user with a valid grant in the same tenant", async () => {
  const { exporter, invoice } = await fixture.authorizedExporter();
  const result = await api.requestInvoiceExport({
    actor: exporter,
    invoiceId: invoice.id
  });

  expect(result.status).toBe(202);
  expect(await db.exportJobForRequest(result.requestId)).not.toBeNull();
});
```

Actual status codes (`403`, `404`, `202`) must follow the API contract; in official tests assert the exact specific code rather than arbitrarily accepting multiple codes. The example uses a status array mainly to illustrate non-ALLOW. Audit events may store tenant references in a controlled form; do not reflect another tenant in public responses.

### 11.2. No-Match and Evaluator Error Test Examples

```ts
import { expect, it } from "vitest";

it("DENYs when no rule applies", async () => {
  const bundle = await policyTest.loadDefaultDenyPolicy();
  const input = await fixture.trustedInput({
    action: "invoice.unknownAction"
  });

  const result = await policyTest.evaluate(bundle, input);
  expect(result.effect).toBe("DENY");
});

it("PEP disallows operation when PDP is unresponsive", async () => {
  const { exporter, invoice } = await fixture.authorizedExporter();
  await fixture.simulatePdpTimeout();

  const response = await api.requestInvoiceExport({
    actor: exporter,
    invoiceId: invoice.id
  });

  expect(response.status).toBe(503);
  expect(await db.exportJobForRequest(response.requestId)).toBeNull();
});
```

A policy engine returning only `allow=false` might not return `effect=DENY`; tests must use an adapter that clearly transforms semantics for the system in use. What matters is that **no-match grants no permission** and **exceptions grant no permission**, while recording the true reason instead of collapsing all failures into a fake “role missing”.

### 11.3. Fuzz and Property-Based Testing

Beyond fixed-fixture tests, many combinations of subject/action/resource/context can be generated to uncover unintended ALLOW paths:

- Changing only the tenant/resource ID in the input must not spontaneously create new permissions without a corresponding grant/exception.
- Removing a required attribute (tenant, owner, ACL, approval) must never turn an unauthorized request into ALLOW.
- Adding an **effective** global DENY must produce DENY under deny-overrides semantics.
- Revoking the sole grant must block requests depending on that grant after the effective threshold.
- Cache hits/misses and replicas using the same policy/facts snapshot must yield the same security decision.
- Increasing the number of resources in a batch must not turn an ALLOW on one item into ALLOW for all items.

**Do not infer properties that do not hold for the policy:** for example, adding an unrelated role might trigger an SoD conflict and cause a legitimate DENY; changing tenant when a cross-tenant exception exists might also ALLOW. Tests must model full conditions and combining algorithms instead of assuming all permissions are monotonic.

## 12. Rolling Out Deny-by-Default on Existing Systems

If a legacy application lacks complete authorization checks, “flipping a deny-all flag” can cause business outages. Yet keeping fail-open to avoid user impact is unacceptable for sensitive actions. A controlled transition plan is required:

1. **Inventory surface:** routes, GraphQL, workers, batches, services, exports, ACLs, and private data.
2. **Define valid permissions:** policy/catalog for each action/resource/tenant; classify public routes separately.
3. **Collect baseline:** measure ongoing decisions, facts needed for permissions, and legitimate flows that could suffer false DENYs.
4. **Standardize attribute sources:** principal/tenant/owner/ACL from server; remove fallbacks based on client fields.
5. **Deploy PEP by scope:** protect high-risk actions, test side effects; leave no legacy bypass paths.
6. **Shadow evaluation if needed:** compare new policy against current behavior to catch false DENYs/ALLOWs before cutover, **never using shadow ALLOWs to skip already-mandatory checks**.
7. **Test and review:** run negative/positive matrices, verify policy precedence, error paths, workers, caches, and multiple replicas.
8. **Canary release:** enable for selected traffic/tenant groups, observing security outcomes and business errors.
9. **Close bypass paths:** only after flows are verified and safe rollback/containment is ready.
10. **Monitor:** alert on wrong ALLOWs, dependency errors, and permission revocations; add regression tests whenever adding actions.

### Rollback Must Not Re-Open Permissions

If a new policy DENYs a legitimate action, you may need to fix the policy or temporarily restrict the feature. **Do not blindly roll back** to an old revision known to allow unauthorized access, and do not turn off the PEP to restore uptime. When unable to restore safely, keeping sensitive actions unavailable is the right choice.

### CI/CD Gates for Policy Changes

| Gate | Must Verify |
|---|---|
| Policy schema/compile | No parse errors, index and bundle match revision |
| Rule semantics | Default deny, explicit deny, and combining algorithm are accurate |
| Differential tests | Changes vs. baseline are explained/approved |
| Tenant/object negative tests | No cross-tenant ALLOW or BOLA |
| Failure-path tests | Timeout, missing fact, no-policy do not fail open |
| Grant/session revoke tests | Revoked permissions do not resurrect via cache/token |
| Reviewer/approval | Policy owner and Security approve sensitive changes |
| Canary/rollback plan | Way to isolate instances/routes and return to a **safely usable** version |

In particular, when policies are partitioned per tenant, do not test only large tenants with custom configurations. New tenants **with no rules yet** must default to DENY for private actions; global guardrails must still apply.

## 13. Observability and Operating Deny-by-Default

### 13.1. Auditing Decisions and Enforcement

Each sensitive decision should carry enough metadata to reconcile **evaluated permissions** with **what actually occurred**:

```json
{
  "request_id": "req-44ab",
  "subject_ref": "user-42",
  "action": "invoice.export",
  "resource_ref": "invoice-ref-314",
  "tenant_ref": "tenant-a",
  "decision": "DENY",
  "reason_code": "NO_APPLICABLE_ALLOW",
  "policy_revision": "billing-v17",
  "grant_epoch": 318,
  "enforcement_result": "NO_JOB_CREATED",
  "source": "billing-api"
}
```

This is an **illustrative** schema. The `grant_epoch` field should only be stored if the real system has an epoch mechanism; do not fabricate numbers to fill records. For PDP timeouts, use `EVALUATION_ERROR` or `AUTHZ_DEPENDENCY_UNAVAILABLE` instead of `NO_APPLICABLE_ALLOW`. For explicit denies, record the applicable rule ID subject to log access controls; do not disclose sensitive rules/tenants/objects in responses sent to unauthorized users.

### 13.2. Metrics and Alerts

| Signal | Production Value |
|---|---|
| `authz_decision_total{effect,action}` | Detect ALLOW/DENY anomalies by action |
| `authz_evaluation_errors_total` | Know PDP/PIP errors without mixing with valid DENYs |
| `authz_no_match_total` | Detect new unruled actions, wrong scope, or missing permission catalog |
| `policy_revision_at_pep` | Detect instances still running old policies |
| `grant_revocation_lag` | Measure time from revoke commit to PEP effect |
| `stale_allow_after_effective_total` | Track wrong ALLOWs past committed boundary |
| `authorization_duration_ms` p50/p95/p99 | Measure performance without bypassing PEP |
| `sensitive_side_effects_total` | Reconcile exports, grants, policy changes against decisions |
| `public_route_changes_total` | Track new routes marked public |

Do not use unbounded-cardinality `user_id` or `resource_id` as labels on every metric; use access-controlled traces/audits to investigate specific requests. **An increasing DENY rate does not automatically prove an attack**: a new policy may be accurately blocking previously over-permissive behavior. Conversely, a high ALLOW rate is not proof the system is secure.

### 13.3. Runbook When Wrong ALLOW Is Detected

1. **Containment:** pause the risky action/route/worker or take wrong-revision replicas out of service; do not disable authz cluster-wide.
2. **Evidence:** preserve request IDs, timestamps, policy/grant revisions, PEP/worker, resource scope, logs, and side effects; do not copy raw secrets.
3. **Root cause investigation:** route missing policy, client-forged facts, candidate index bug, stale cache, revoked token, policy rollout, or TOCTOU race.
4. **Fix the enforcement point:** update policy/PEP, facts, and cache invalidation; close direct bypass paths.
5. **Safe recovery:** rerun negative + positive tests, canary by action, verify no wrong ALLOW across replicas/workers.
6. **Post-incident reconciliation:** identify read/exported data, created grants, still-active file URLs, and handle per incident response process.

When a false `DENY` affects a legitimate user, prioritize fixing the policy or missing facts with evidence. Do not react by skipping checks because “the customer is blocked”.

## 14. Case Study Exercise: Enabling Default Deny for an Invoice Service

### Context

An invoice management SaaS has two tenants `alpha` and `beta`. Permissions:

- `invoice.viewer`: may read invoices in the same tenant if object ACL/role permits.
- `invoice.exporter`: may request invoice exports within the tenant, but is prohibited on `restricted` classification without approval.
- `tenant.admin`: manages memberships within their own tenant; granting export/admin roles requires `tenant.role.assign` and separate approval.

The system has three paths:

1. REST API reading/exporting invoices, previously checking only JWT and role.
2. Export worker running under a service account with access to multiple tenants.
3. Search endpoint finding invoices and returning snippets and counts.

The engineering team proposes a release:

```text
if no matching allow rule:
    return DENY

if PDP throws timeout:
    return ALLOW    # avoid service disruption

if route has no permission annotation:
    skip authorization

cache key = userId + action
cache TTL = 15 minutes
```

Additionally, a policy v16 replica has an old rule allowing export of any invoice in the same tenant. New policy v17 forbids exporting restricted classification without approval. A user had their exporter role revoked while their JWT remains valid and cache holds `ALLOW`. After deployment, the API can start creating export jobs before the worker checks permissions.

### Questions

1. Which conditions in the proposal violate deny-by-default? Distinguish no-match, evaluation error, missing route mapping, and cached ALLOW.
2. Can you protect only the gateway/API while skipping the export worker? Why?
3. User `alpha` tries to read invoice `beta`: which facts does the PEP need and where must they come from?
4. If v17 properly blocks restricted classification but one replica remains on v16, what conditions are required before opening production traffic?
5. Propose at least **six tests**, including two valid ALLOW cases and one side-effect case.
6. Define the minimum evidence to mark checklist items `PC-01` through `PC-26` as PASS.

### Reference Answers

**Question 1:** No-match returning DENY is correct; PDP exception becoming ALLOW is **fail-open** and disallowed. Routes lacking annotations skipping authorization are **open-by-default**; they must be blocked or explicitly declared public. Caching by user/action does not distinguish invoice/tenant/classification, allowing wrong ALLOW reuse; a 15-minute TTL can exceed revocation time or approval expiry.

**Question 2:** No. A worker with broad service credentials can become a **confused deputy** if it fails to check the initiator and actual resource. Both API and worker must have PEPs; queue jobs need trusted origin/scope, expiration, and revalidation per contract.

**Question 3:** Subject from session/IdP and current tenant membership; action `invoice.read` from server; resource ID, tenant, owner, status, ACL, and classification from authoritative DB/PIP; context including policy revision, grant/approval/time. If cross-tenant without a valid exception, deny and return neither content nor sensitive metadata.

**Question 4:** Do not allow replica v16 to serve sensitive actions once v17 is effective if v16 can ALLOW out-of-policy. Check minimum accepted revision, policy digest, per-action readiness, policy/grant caches, and run negative tests on all PEPs; isolate the old version until converged. Rolling back to unpatched v16 **is not a safe option**.

**Question 5:** Test viewer alpha reads alpha invoice with valid ACL → ALLOW; exporter alpha exports normal invoice with valid grant and approval → ALLOW; viewer without exporter → DENY/no job; exporter alpha exports beta invoice → DENY; unapproved restricted export → DENY; PDP timeout → do not ALLOW; cached ALLOW after revocation → DENY at boundary; worker receives old job after revocation → no file created; search/list does not leak beta invoices; unauthorized role assign creates no grant. Check response, DB, queue, artifact, signed URL, and audit.

**Question 6:** Use a **mapped route/command catalog**, versioned policy bundles, no-match and rule-combining tests, tenant/object tests, fault-injection tests, revocation/canary/worker records, production config with no bypasses, audits, and side-effect results. A few UI screenshots showing “button disabled” are insufficient to mark PASS.

## 15. Final Action Checklist

Before signing off “deny-by-default enabled” for production, reviewers should verify the items below against real documentation and evidence:

1. **Policy:** Default deny rule, clear combining algorithm, and no-match tests exist.
2. **Authentication:** Without a valid principal, private paths cannot be entered; session/token state is checked.
3. **Action mapping:** New routes/commands do not open automatically; public exceptions are reviewed.
4. **Trusted facts:** Tenant/owner/role/ACL come from server sources; missing required info does not produce ALLOW.
5. **RBAC/ABAC:** Roles match actions, ABAC uses real attributes, explicit deny is handled per semantics.
6. **Resource-level:** IDOR/BOLA and cross-object access are denied, even with the same role.
7. **Tenant boundary:** No cross-tenant ALLOW outside explicitly approved exceptions.
8. **Field-level:** `role`, `isAdmin`, `ownerId`, `tenantId`, `acl` cannot be modified via a regular content-editing endpoint.
9. **PEP:** REST, GraphQL, workers, internal services, exports, and storage all have appropriate enforcement.
10. **No side effect on DENY:** No DB writes, job enqueues, file creation, grant issuance, or URL signing before ALLOW.
11. **Failure paths:** Timeouts, exceptions, missing bundles, and missing attributes never turn into ALLOW.
12. **Cache/session:** Revoked permissions, expired grants, policy changes, and resource tenant moves invalidate stale ALLOWs per contract.
13. **Collection:** List/search/count/cursor/snippets do not leak unauthorized data.
14. **Policy deployment:** Accurate revision/digest; no stale replicas or workers serving sensitive actions.
15. **Governance:** Role assignment, policy modification, and break-glass have approval/SoD, scope, TTL, and audit.
16. **Evidence:** Negative/positive tests across API and workers, fault injection, DB/queue/file checks, and version metadata exist.
17. **Monitoring:** Audit distinguishes true DENYs from dependency errors, alerts on stale ALLOWs, and has containment runbooks.
18. **Release gate:** Critical FAIL/NOT VERIFIED items are handled with proper authority; never “temporarily turn off authz” to release.

**Remember:** **Deny-by-default is an invariant of the entire execution path**, not just a single line `default allow = false`. A request is executed only with valid ALLOW evidence for **the exact subject, action, resource, and context**. Production systems must maintain that invariant even when policy is missing, facts are incomplete, cache is stale, a replica fails, or work is executed asynchronously by a worker.
