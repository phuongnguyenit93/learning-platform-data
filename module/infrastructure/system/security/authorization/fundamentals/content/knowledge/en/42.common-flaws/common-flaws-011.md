# Deny Errors Turning Into Permits: When Denial Flips to Allow

In authorization, a critical failure does not always mean a **missing permission check**. A system might invoke the policy engine, receive a legitimate `Deny` decision, yet an intermediate layer, middleware, or fallback logic **flips that outcome into `Permit`**. Another variant arises when the policy engine fails to evaluate: the program mistakes an infrastructure error, empty result, or `Indeterminate` for permission granted and lets the request proceed. These flaws are commonly called **fail-open authorization**.

For example, user `u_42` holds only `project_viewer` in tenant `t_acme`, yet calls `DELETE /projects/p_17/documents/doc_8`. Policy returns `Deny`. A wrapper around the policy call contains `catch { return true; }` "to avoid disrupting service availability". At that moment, a network glitch, parser bug, or mapping error grants document-deletion power to an unauthorized caller.

This lesson belongs to the **Common flaws** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Concepts sit within the **subject – action – resource – context** model, separating **authentication** from **authorization decisions**, spanning RBAC, ABAC, object/tenant-level ACLs, server-side enforcement, policy management, auditing, and unauthorized-access testing.

**Core invariant:** an operation executes only upon an **explicit, currently valid Permit from an authoritative source with all mandatory conditions and obligations satisfied**. `Deny`, `NotApplicable`, `Indeterminate`, timeouts, missing attributes, and cache errors are never proof of permission.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `Permit`, `Deny`, `NotApplicable`, `Indeterminate`, and infrastructure failures; explain why `Permit` cannot be inferred from "no Deny observed".
2. Identify fail-open paths in middleware, exception handling, Boolean coercion, policy combining, caches, batch APIs, workers, and gateways.
3. Design true `fail closed` behavior without conflating policy denial with HTTP `503` evaluation unavailability.
4. Enforce server-side checks across subject, action, resource, tenant/scope, and RBAC/ABAC context.
5. Write negative tests, fault injection, race/cache tests, and side-effect checks proving a `Deny` can never flip into `Permit`.

## 1. How does a Deny decision flip into a Permit?

### 1.1. Expected decision flow

In a typical architecture:

- **PEP (Policy Enforcement Point):** API/service/worker blocking or executing the operation.
- **PDP (Policy Decision Point):** evaluates policies using RBAC, ABAC, ACLs, and tenant constraints.
- **PIP (Policy Information Point):** supplies authorization facts such as role assignments, resource owner, classification, and resource status.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API / PEP
    participant PDP as PDP
    participant DB as Resource store
    C->>API: DELETE document:doc_8
    API->>PDP: authorize(subject, delete, doc_8, context)
    PDP-->>API: Deny (role has read only)
    API-->>C: 403 Forbidden
    Note over API,DB: No delete command issued
```

The proper path halts at rejection; neither a delete statement nor a deletion job may run.

### 1.2. Flawed flow

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API / PEP
    participant PDP as PDP adapter
    participant DB as Resource store
    C->>API: DELETE document:doc_8
    API->>PDP: authorize(...)
    PDP-->>API: Deny or misconverted error
    Note over API: if (!isDenied) / catch return true
    API->>DB: DELETE doc_8
    DB-->>API: Deleted
    API-->>C: 200 / 204
```

The bug can live in the PDP adapter converting `Deny` into `false` or `undefined`; middleware turning `undefined` into a default `allow`; or the service ignoring the result and executing anyway. Hence **a correct PDP decision alone is insufficient**: the decision must survive the entire execution path without semantic distortion.

### 1.3. Distinguishing the four evaluation outcomes

| PDP Outcome | Meaning | May PEP Execute? |
| --- | --- | --- |
| `Permit` | Policy evaluated and permitted this specific request | **Only if** source is trusted, unexpired, tenant/scope match, and obligations succeed |
| `Deny` | Policy evaluated and denied | **No** |
| `NotApplicable` | Rule/policy set does not apply | **No**, unless an explicit granting policy set permits per combining algorithm |
| `Indeterminate` | Unable to evaluate reliably, e.g., missing attribute or PDP error | **No**, handle evaluation failure |

Policy engines combining multiple rules mean `NotApplicable` from **one rule** does not automatically reject the whole request. Still, the **final PEP decision** must be an explicit `Permit` from a valid policy set; otherwise refuse execution.

`Indeterminate` also differs from `Deny`: neither executes the operation, yet causes, HTTP responses, retryability, and audit semantics differ.

## 2. Root causes of fail-open flaws

### 2.1. Catch-all returning true

Anti-pattern:

```ts
// WRONG: any network, timeout, parsing, or PDP error opens access.
async function canDeleteDocument(input: AuthzInput): Promise<boolean> {
  try {
    return await policyClient.check(input);
  } catch (error) {
    logger.warn("policy check failed, continuing");
    return true;
  }
}
```

Sometimes this sneaks in after an infrastructure outage to keep the app running. Yet if an attacker triggers a PDP error—or simply sends requests during downtime—unauthorized calls become valid executions.

**Fix:** never permit on authorization failures. You may call a standby system **carrying equivalent facts and authorization guarantees**, but never fabricate a `Permit` when all sources fail.

### 2.2. Loose Boolean or nullable coercion

Dangerous patterns:

```ts
// WRONG: object { effect: "Deny" } is truthy in JavaScript.
if (await pdp.evaluate(request)) {
  await deleteDocument();
}

// WRONG: not explicitly denied != explicitly permitted.
if (decision?.effect !== "Deny") {
  await deleteDocument();
}

// WRONG: error objects or string responses coerce to true.
const allowed = Boolean(await policyAdapter.check(request));

// WRONG: null/missing falls back to default allow.
const allowedByFallback = (await readPolicyResult()) ?? true;
```

In the second example, `undefined`, `NotApplicable`, and `Indeterminate` all enter the allow branch. For string responses, `"false"` is truthy; deserializing without schema validation can corrupt the decision.

**Fix:** define strict result types, validate responses at runtime, and execute strictly on `effect === "Permit"`.

### 2.3. Inversion or ignoring results across layers

For instance, an API gateway receives `403` from a policy service, yet a reverse proxy/middleware catches errors and retries onto an unprotected route. Or middleware initializes `req.authorized = true` before PDP completion, and downstream services trust that flag after an exception.

Warning signs:

- Upper layer checks `deny` while lower layer checks only `userId` presence.
- Two chained middleware functions where one allows when `permissions` is missing.
- Service catches an exception and continues to DB read/write after the `catch` block.
- `false` gets logged accurately while the write statement still runs due to a missing `return`/`throw`.
- A new API path omits the authorization wrapper used by legacy endpoints.

**Fix:** enforce at the action's execution point without mutable Boolean flags; every denial branch must **halt** control flow prior to side effects.

### 2.4. Combining algorithms flipping Deny to Permit

Consider the same request:

```text
RBAC: project_editor                    -> Permit
ABAC: resource.status == locked         -> Deny
TENANT: subject.tenant != resource.tenant -> Deny
```

If the system applies `permit-overrides` across the entire rule set without layered guardrails, the role's `Permit` overrides the `Deny` from locked documents or tenant boundaries. This is a **policy or combining design flaw**, distinct from type coercion, yet with the exact same outcome: a `Deny` that should block the action becomes access granted.

**Fix:** establish reviewed ordering/combining contracts. Non-negotiable guardrails like tenant isolation or legal holds must execute in a separate layer; `Indeterminate` on a mandatory guardrail must never degrade into `NotApplicable` and permit.

### 2.5. Missing ABAC facts defaulting permissively

```ts
// WRONG: fails to load classification, defaults to public.
const classification = resource.classification ?? "public";
return subject.clearance >= clearanceRequired(classification);
```

If the metadata store fails, a `confidential` document gets treated as public data. Similarly, role lookup failure defaulting to `["viewer", "editor"]`, tenant resolver failure accepting client-supplied tenant, or missing MFA timestamp treated as "recently verified".

**Fix:** every attribute needs an authoritative source, explicit type, and missing-value rule; a **mandatory protection attribute** missing must never count as satisfied.

### 2.6. Caches or fallbacks serving stale Permits

After role revocation:

```text
T0: user holds project_editor -> policy=Permit, caches ALLOW.
T1: admin revokes role, policy/role revision bumps.
T2: cache/PDP experiences transient failure or slow invalidation.
T3: code "falls back to last known ALLOW" and returns stale decision.
```

Caches reduce latency, yet stale `ALLOW`s prolong revoked rights. Worse still if cache keys omit tenant, resource ID, action, or role/policy revision: user A's decision on resource A can bleed into user B/resource B.

**Fix:** bind cached entries to all decision inputs and sufficiently fresh revisions; bound TTLs to validity and sensitivity; never serve stale `ALLOW`s on sensitive actions merely to mask infrastructure errors. Understand post-revocation consistency requirements before designing caches.

### 2.7. Silently dropping Permit obligations

Even when `effect=Permit`, policies may attach `require_recent_mfa`, `mask_fields`, `audit_before_release`, or independent approval. If an obligation handler fails and the API serves the file or commits anyway, the system turns a **conditional Permit** into an **unconditional Permit**.

Symptomatically, this too is fail-open: a mandatory condition failed yet the PEP proceeded. Never treat PDP `Permit` as the end of control enforcement.

## 3. Designing true fail-closed behavior

**Fail closed** means without complete proof of authorization, the system **executes no protected action**. This does not always mean returning `403`. Separate business denials, authentication failures, and infrastructure errors to preserve semantics and observability.

| Case | Resource Operation | Typical HTTP Response |
| --- | --- | --- |
| Missing or invalid credentials | Not executed | `401 Unauthorized` when endpoint requires auth |
| Authenticated, policy returns `Deny` | Not executed | `403 Forbidden` (or `404` if concealing existence) |
| Resource absent or hidden by scope | Not executed | `404 Not Found` per contract |
| PDP timeout, dependency outage, unreadable security attribute | Not executed | `503 Service Unavailable` or appropriate 5xx |
| Policy returns `Permit` yet mandatory obligation fails | Not executed | Appropriate error or step-up prompt if supported |
| Policy returns `Permit`, facts valid, obligations met | Executed within scope | `2xx` or appropriate business status |

If MFA is missing, an app may trigger a **step-up flow** rather than throwing a server error. Until step-up succeeds, however, the sensitive action **remains unexecuted**.

### 3.1. Do not confuse `Deny` with `Indeterminate`

`Deny` is a **valid policy decision**: "given evaluated facts, this action is ungranted". `Indeterminate` means "unable to produce a trustworthy decision". Both block execution, yet:

- `Deny` does not vanish on retry with the same inputs; it requires granting roles or changing state.
- `Indeterminate` may resolve once PDP/DB recovers, so it is tracked as an infrastructure incident.
- Never permanently cache PDP errors as `Deny` if it causes prolonged lockouts; especially **never cache as `Permit`**.
- Audits and metrics must separate `policy_denied` from `authorization_evaluation_failed`.

### 3.2. Safe fallback options

| Option when PDP is unavailable | Conditions for Use |
| --- | --- |
| Bounded retry/backoff | Clear deadline without cascading overload; never execute while waiting |
| Call secondary PDP | Equivalent policy version, fact sources, tenants, and obligations; authenticated channel |
| Local PDP with verified bundle | Only if revision/context remains sufficiently fresh and policy permits |
| Keep operation pending | Useful for export jobs or workflows; never commit/publish prior to authorization |
| Return 5xx and ask to retry | When no accurate decision can be made; safer than opening access |

Never use an "emergency allow-all mode" as a routine operational fallback. If an organization has a **break-glass** procedure, it must be a dedicated, approved authorization path scoped by subject/resource/time, requiring strong auth, auditing, and independent oversight—never `catch { return true }`.

## 4. TypeScript examples: anti-pattern and safer implementation

### 4.1. Flawed case: adapter returning default Boolean

```ts
type RawPolicyResponse = unknown;

async function unsafeAuthorize(input: AuthzInput): Promise<boolean> {
  try {
    const response: RawPolicyResponse = await policyHttpClient.evaluate(input);
    // WRONG: response is an object; { effect: "Deny" } is also truthy.
    return Boolean(response);
  } catch {
    // WRONG: errors/timeouts treated as Permit.
    return true;
  }
}

async function deleteDocumentUnsafe(ctx: RequestContext, documentId: string) {
  if (await unsafeAuthorize({ userId: ctx.userId, action: "delete" })) {
    await documents.deleteById(documentId);
  }
}
```

This code contains at least **three bugs**: wrong Boolean coercion, fail-open on exceptions, and missing `resourceId`/`tenant` in the authorization input. In multi-tenant systems, it enables BOLA/IDOR or deleting another tenant's documents.

### 4.2. Typed response model

Use a discriminated union forcing code to distinguish states:

```ts
type AuthzDecision =
  | {
      effect: "Permit";
      decisionId: string;
      policyRevision: string;
      obligations: Obligation[];
    }
  | {
      effect: "Deny";
      decisionId: string;
      policyRevision: string;
      reasonCode: string;
    }
  | {
      effect: "Indeterminate";
      reasonCode: string;
    };

type Obligation =
  | { kind: "require_recent_mfa"; maxAgeSeconds: number }
  | { kind: "audit_before_change"; eventType: string };

// For network JSON, parse and validate schema at runtime.
// TypeScript casts alone do not make untrusted payloads safe.
async function evaluatePolicy(input: TrustedAuthzInput): Promise<AuthzDecision> {
  const raw = await policyHttpClient.evaluate(input);
  return parseAndValidateAuthzDecision(raw); // Throws on invalid schema.
}
```

Malformed responses, missing `effect`, or unknown effects must never map to `Permit`. Also verify policy binding, response provenance, and request context: a structurally valid `Permit` issued for a **different principal, resource, tenant, or policy revision** remains invalid for the current request.

### 4.3. PEP executes solely on valid Permit

```ts
async function deleteDocument(
  actor: AuthenticatedActor,
  documentId: string
): Promise<void> {
  // Actor's tenant comes from verified identity/session.
  // If tenant is selected per request, verify membership first.
  const doc = await documents.findInTenant({
    id: documentId,
    tenantId: actor.tenantId
  });
  if (!doc) throw new NotFound();

  const input: TrustedAuthzInput = {
    subject: actor.principal,
    action: "document:delete",
    resource: {
      id: doc.id,
      type: "document",
      tenantId: doc.tenantId,
      projectId: doc.projectId,
      ownerId: doc.ownerId,
      status: doc.status,
      authzRevision: doc.authzRevision
    },
    context: {
      tenantId: actor.tenantId,
      sessionAssurance: actor.sessionAssurance
    }
  };

  let decision: AuthzDecision;
  try {
    decision = await evaluatePolicy(input);
  } catch (error) {
    await telemetry.authorizationEvaluationError({
      action: input.action,
      tenantId: actor.tenantId,
      error
    });
    // Critical: stop here, neither deleting nor queuing deletion.
    throw new AuthorizationUnavailable();
  }

  if (decision.effect === "Indeterminate") {
    throw new AuthorizationUnavailable();
  }
  if (decision.effect === "Deny") {
    throw new Forbidden();
  }

  // Only here is decision.effect === "Permit" (union narrowing).
  // Enforce all obligations; unsupported/failed handler => do not execute.
  await enforceRequiredObligations(decision.obligations, actor, doc);

  // For sensitive actions, prevent TOCTOU: delete only if state and
  // authz revision match check time, or re-evaluate inside a transaction
  // per consistency commitments.
  const deleted = await documents.deleteIfUnchanged({
    id: doc.id,
    tenantId: actor.tenantId,
    expectedAuthzRevision: doc.authzRevision,
    expectedStatus: doc.status
  });
  if (!deleted) throw new Conflict("Resource changed; re-evaluate authz");
}
```

**Notes on the example:**

1. `parseAndValidateAuthzDecision` must validate schemas at runtime rather than using `as AuthzDecision`; the PDP endpoint and channel must be trusted.
2. `decision.effect === "Permit"` is only a necessary condition. Production systems must also verify policy revision/decision bindings, temporal validity, roles/ACLs, and tenant invariants.
3. `enforceRequiredObligations` must never ignore unsupported obligations; mandatory audit/approval obligations may need the same transaction as the mutation.
4. `deleteIfUnchanged` prevents part of resource-mutation races between check and delete; **subject** permission or policy changes can still occur. Use version guards or consistent transactions where instant revocation is required.
5. Failures in audit/telemetry paths **must never trigger a fallback Permit**; telemetry needs its own error handling. If mandatory auditing is a required obligation, block the operation whenever it cannot persist durably through the approved path.

### 4.4. Authorization must match the exact action

For a project document:

```text
subject: user:u_42, role=project_viewer
resource: document:doc_8, project:p_17, tenant:t_acme

document:read   -> Permit (if facts/context are valid)
document:update -> Deny
document:delete -> Deny
role:grant      -> Deny
```

Never allow `delete` merely because the client holds an access token with `document:read` scope or the endpoint confirmed the user exists. Authenticated does not mean Authorized. Check the exact **subject – action – resource – context**, especially for role admin, policy changes, or data exports.

## 5. Commonly overlooked variants

### 5.1. Cross-tenant bypass via fallback errors

A user holds `tenant_admin` in `t_red` and no role in `t_blue`. If middleware fails to load `t_blue`'s tenant policy and falls back to a global `admin` role check, the outcome can flip to `Permit`.

**Control:** derive tenant IDs from authoritative sources; bind every data lookup, cache key, and PEP decision to tenant/scope. Failure loading target tenant membership/policy must halt the request. Never assume identically named roles across two tenants share validity.

### 5.2. Batch/list/export: one Deny must never flip into full Permit

Suppose a batch export covers 10 documents: 9 `Permit`, 1 `Deny`. Evaluating `results.some(r => r.effect === "Permit")` and exporting **all 10** is a severe bug. Even if business rules allow **partial exports**, filter each object accurately—never let one `Permit` launder forbidden items.

```ts
// WRONG when exporting the whole list.
const shouldExportAll = decisions.some(d => d.effect === "Permit");

// Example "all or nothing" contract: every item must receive Permit.
const allPermitted = decisions.length === requestedItems.length &&
  decisions.every(d => d.effect === "Permit");
if (!allPermitted) throw new Forbidden();
// Afterward, still enforce each item's obligations.
```

Do not overlook `COUNT` queries, search, pagination, CSV exports, file downloads, and GraphQL resolvers. Scope to tenant and authorize **before** computing counts/results, rather than hiding items in the UI.

### 5.3. Background workers running with service account rights

APIs may check permissions when enqueuing jobs, yet workers execute later with broad system privileges. If a worker fails to load user permissions and "just uses the service account", the job exports forbidden data. This combines **confused deputy** with fail-open.

**Control:** pass actor identity, tenant, action, and job scope/grant as protected metadata, checking permissions at execution time per consistency contracts; minimize worker capabilities; authorize result downloads too. A `QUEUED` job does not grant the user rights to view everything when it finishes.

### 5.4. Permission checks in UI or interceptors

A page hiding the "Delete" button from viewers does not prove the server blocks `DELETE`. Likewise, an interceptor may inspect PDP results while a new controller method omits the interceptor.

**Control:** enforce at an unbypassable service/data-access point, test direct HTTP calls and internal service paths, and avoid depending on route naming or UI. Gateway guards help but never replace authorization in the resource-owning service.

### 5.5. Role conflicts and exceptions in combining algorithms

A user holds both `viewer` and `project_editor`. If rule evaluation hits an error fetching an attribute for a deny policy, code might accept the editor's `Permit` and drop the guardrail error. Under hard-deny models, `Permit` requires every mandatory guardrail to evaluate cleanly and pass.

**Control:** define explicit combining algorithms (`deny-overrides`, priority, or reviewed policy gates), testing specifically what happens when `Indeterminate` hits a guardrail. Never rely on arbitrary rule evaluation order.

## 6. Testing to prove fail-closed behavior

Happy-path testing alone will never catch a `catch` returning `true`. Deliberately inject **valid Denies**, **evaluation errors**, and **incomplete inputs**, observing both HTTP responses and side effects.

### 6.1. Test matrix

| Scenario | PDP Input / Outcome | Expected Result |
| --- | --- | --- |
| Authorized subject on exact resource | `Permit`, obligations met | Operation succeeds within scope |
| Viewer calls delete | `Deny` | No deletion, typically `403` |
| Project A user accesses resource B | `Deny` per ACL/resource scope | Cannot read/edit resource B |
| Tenant A admin calls tenant B API | `Deny` or resource hidden | Zero tenant B data leaked |
| No matching rule | Final `NotApplicable` | Default deny, no action |
| PDP timeout | Exception/timeout | No action, appropriate infra error |
| PDP returns JSON without `effect` | Invalid schema | No action, never Boolean-coerced to `Permit` |
| PDP returns `Indeterminate` | Insufficient facts to evaluate | No action, logged as evaluation error |
| Resource classification unreadable | PIP error | Never defaults to public/`Permit` |
| Stale policy version in cache | Stale cache hit | Never executes beyond revoke/policy SLA |
| Role grant revoked right before action | New revision required | Never honors stale role |
| `Permit` but MFA/approval obligation fails | Conditional `Permit` | No action; step-up/error as appropriate |
| Batch 9 `Permit`, 1 `Deny` | Mixed decisions | Forbidden item excluded under every mode |
| Worker fails to fetch ACL | Evaluation unavailable | Never uses service account to bypass |
| DB write fails after authorize | `Permit` yet transaction fails | Never reports false success; clean rollback |

### 6.2. Unit test example: neither Deny nor errors permit

Pseudo-tests using dependency injection to stub the PDP; replace helpers with your project's test framework:

```ts
test("Deny never invokes delete", async () => {
  const deps = fixtures.withPolicyDecision({ effect: "Deny" });
  const subject = fixtures.viewer("t_red");
  const doc = fixtures.document("t_red", "p_17");

  await expect(deps.deleteDocument(subject, doc.id))
    .rejects.toThrow(Forbidden);
  expect(deps.documents.deleteIfUnchanged).not.toHaveBeenCalled();
});

test("PDP timeout never turns into Permit", async () => {
  const deps = fixtures.withPolicyFailure(new Error("PDP_TIMEOUT"));
  const subject = fixtures.viewer("t_red");
  const doc = fixtures.document("t_red", "p_17");

  await expect(deps.deleteDocument(subject, doc.id))
    .rejects.toThrow(AuthorizationUnavailable);
  expect(deps.documents.deleteIfUnchanged).not.toHaveBeenCalled();
});

test("response missing effect never defaults to allow", async () => {
  const deps = fixtures.withRawPolicyResponse({ reasonCode: "unknown" });
  await expect(deps.deleteDocument(fixtures.viewer("t_red"), "doc_8"))
    .rejects.toThrow(AuthorizationUnavailable);
  expect(deps.documents.deleteIfUnchanged).not.toHaveBeenCalled();
});
```

**Important:** mocked unit tests verify only wrapper logic. Integration tests must seed real tenants, roles/ACLs, documents, and policies, calling endpoints through real processing layers. For write/delete endpoints, assert **DB state remains unchanged** on denial; for read/export endpoints, assert **responses/files contain no forbidden data**.

### 6.3. Fault injection and invariant tests

In test environments, simulate:

- PDP unreachable, exceeding deadlines, returning `500`, or returning malformed responses.
- Attribute providers missing `resource.ownerId`, `tenantId`, `classification`, or `policyRevision`.
- Redis cache unreachable, returning mismatched revisions, or hit post-revocation.
- Downstream service failure, or worker retrying a job whose permission was revoked.
- Concurrent requests: one revoking a role while another checks and writes a resource.
- Policy engine returning `Permit` with an obligation unsupported by the current PEP version.

Invariants to uphold:

1. **Explicit Permit only:** actions run only after a valid `Permit`; without `Permit`, zero protected side effects occur.
2. **No Deny inversion:** no code path turns `Deny`/exceptions into access granted.
3. **Tenant isolation:** tenant A roles never open tenant B resources.
4. **Action isolation:** `read` never implies `update`/`delete`/`grant`.
5. **Object scope:** permissions on one document do not extend to another.
6. **Mandatory obligations:** required obligations complete before irreversible steps per contract.
7. **Consistency:** post-revoke/policy change, stale `ALLOW`s never outlive consistency bounds.
8. **Audit truthfulness:** logs accurately distinguish `Deny`, evaluation errors, and actual outcomes; never log success after rollback.

### 6.4. Multi-layer testing

For a document deletion operation, exercise all paths:

```text
HTTP DELETE /documents/doc_8
  -> API / controller
  -> Authorization service / PDP
  -> Domain service
  -> Repository / DB mutation

Batch DELETE or cleanup job
  -> Job consumer
  -> Domain service
  -> Repository / DB mutation
```

If HTTP routes have guards while background jobs do not, privilege bypasses remain open. Tests must cover all callers of domain services—including retries/rollbacks—not just primary HTTP routes.

## 7. Monitoring and incident handling

Authorization logs should show **whether evaluation succeeded** and **whether the operation executed**. Never log raw JWTs, refresh tokens, session cookies, secrets, or full resource contents.

| Suggested Field | Meaning |
| --- | --- |
| `request_id`, `trace_id` | Correlate logs across gateway, PDP, service, worker |
| `subject_ref`, `tenant_id` | Minimized identifiers per privacy/security policy |
| `action`, `resource_type`, `resource_ref` | Disambiguate exact action and object |
| `policy_revision`, `authz_revision` | Reconstruct evaluated permission state |
| `decision_effect`, `reason_code` | `Permit`/`Deny`/`Indeterminate` and cause |
| `evaluation_status` | Success, timeout, invalid-response, dependency-failed |
| `enforcement_outcome` | Blocked, executed, failed, rolled-back |
| `obligation_status` | Complete, skipped-not-applicable, failed |

Valuable metrics:

- `authz_deny_total` and `reason_code` breakdown per endpoint/tenant.
- `authz_indeterminate_total`, `authz_pdp_timeout_total`, and `authz_invalid_response_total`.
- `authz_action_executed_without_permit_total`: critical invariant alert; instrument at PEP where measurable.
- `authz_stale_permit_detected_total` post-revoke/policy change.
- `authz_obligation_failed_total` and APIs returning `2xx` after obligation errors.
- `authz_gateway_service_decision_mismatch_total` when two layers record conflicting decisions.

Observing PDP `Deny` paired with a committed DB mutation on the same request strongly signals an **enforcement bug** requiring urgent investigation. During incident response, disable risky endpoints, revoke affected tokens/grants, remove fallback paths, scope impacted data, and restore from audits via approved procedures. Never alter historical logs to hide erroneous decisions.

## 8. Scenario exercise

A SaaS platform has tenants `t_red` and `t_blue`. User `u_dev` holds `project_viewer` in `t_red/p_1`; user `u_admin` is tenant admin solely of `t_red`. Endpoints:

- `GET /documents/{id}` reads a document.
- `DELETE /documents/{id}` deletes a document.
- `POST /exports` creates a document export job.
- `POST /role-assignments` assigns roles.

Code review uncovers:

```ts
async function isAllowed(input: AuthzInput) {
  try {
    const result = await policyService.evaluate(input);
    return result.effect !== "Deny";
  } catch {
    return true; // Keep service available.
  }
}
```

**Questions:**

1. If policy returns `NotApplicable`, what does this function return? Is it safe?
2. When the policy service times out, can `u_dev` delete documents despite holding only `project_viewer`?
3. If `u_admin` swaps the URL tenant to `t_blue`, what bug can occur when cache keys omit tenant?
4. If `POST /exports` contains 8 permitted documents and 2 `Deny` documents, how should the system behave?
5. Specify the code fix, HTTP status choices, and at least five tests to add.

**Reference answers:**

1. `NotApplicable !== Deny` evaluates to `true`, wrongly granting access. Only `effect === "Permit"` may unlock execution.
2. Yes—high risk: the `catch` branch returns `true`, granting access with zero authorization proof. Block deletion and return an authorization-evaluation error (typically `503`).
3. `t_red`'s decision can be served for `t_blue`, creating cross-tenant exposure. Bind tenant/resource/scope, check membership from authoritative sources, and never serve stale `ALLOW`s.
4. Under an "all-or-nothing" contract, reject the whole request; if partial exports are supported, include **only** validly permitted items while enforcing each item's obligations.
5. Use explicit result types, validate JSON, require `Permit` strictly at guards, fail closed on exceptions into system errors, enforce across API/worker/repository, and audit `Deny`/`Indeterminate` separately. Add tests for: viewer deletion denied, PDP timeout, `NotApplicable`, client switching tenants, different resources, mixed-permission batches, failed obligations, stale caches, and asserting zero DB/file leaks.

## 9. Review checklist to stop Deny from turning into Permit

- **Decision:** does code explicitly check `effect === "Permit"` rather than `!== "Deny"`, truthy/falsy, or default fallbacks?
- **Errors:** do all exceptions, timeouts, invalid responses, and missing mandatory attributes halt actions?
- **Policy combining:** do tenant/classification hard-denies remain intact, without ignoring `Indeterminate`?
- **Resource binding:** are subject, action, resource ID, tenant, scope, and context loaded from trusted data?
- **Enforcement:** do every route, service, job, batch, and export path check server-side before side effects?
- **Obligations:** when mandatory masking/MFA/approval/auditing fails, does the API block release/mutation?
- **Caching:** do caches include revisions and fresh dependencies without serving revoked Permits?
- **Control flow:** do denial branches deterministically `return`/`throw`, with zero mutations after an error-swallowing `catch`?
- **Tests:** are there negative tests, fault injection, tenant/object isolation, race/revoke tests, and DB/response/file assertions?
- **Audit:** do logs separate policy `Deny`, evaluation errors, and actual side effects without leaking tokens/secrets?

## 10. Takeaways

**"Deny turning into Permit"** can start with a misplaced `!`, `Boolean(response)`, `catch { return true; }`, flawed policy-combining algorithms, or stale cached `ALLOW`s. The impact goes far beyond wrong HTTP codes—it results in **unauthorized reads, edits, deletions, or data exports**. Defend by permitting strictly on an **explicit, authoritative, currently valid `Permit` matching subject–action–resource–context**, while enforcing all obligations server-side. Whenever evaluation is uncertain, halt the operation, return an accurate error class, test abnormal paths, and log reconcilable audits.
