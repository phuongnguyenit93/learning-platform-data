# Reference monitor

## 1. What is a reference monitor and what problem does it solve?

An application can authenticate identities accurately and still leak data if **even one access path bypasses permission checks**. For example, the invoice-read API strictly verifies the user's tenant, yet the attachment download endpoint uses a direct URL to object storage without checking permissions. Attackers do not need to break the authorization algorithm: they just find the path around it.

A **reference monitor** is a conceptual model for an intermediary mechanism governing access requests from **subjects** to **objects/resources**. Before an operation executes, this mechanism evaluates the request against security policy and decides whether to allow it. In practice, the model can be realized through OS access controls, hypervisors, databases, gateways combined with services, middleware, policy engines, and enforcement points along the data path.

Example request:

~~~text
Subject:   user-125 of tenant-A
Action:    invoice.read
Object:    invoice-952 belonging to tenant-B
Context:   Production API, authenticated request
Policy:    allow read only if matching tenant AND holding invoice:read permission
Decision:  DENY
~~~

A reference monitor is not the name of a specific product or library. It is **a design goal**: ensuring every protected access is mediated at a point that cannot be arbitrarily bypassed, using mechanisms that are trustworthy and verifiable.

Within the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, this model embodies core secure design principles: **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, establishing **trust boundaries**, and **attack-surface minimization**. When reviewing an architecture, the central question is: **"Is there any path from caller to protected resource that is not governed by the exact same security invariant?"**

### Learning outcomes

After this lesson, learners can:

1. Explain the three classic properties of a reference monitor: **complete mediation**, **tamper resistance**, and **verifiability/smallness**.
2. Distinguish **authentication** (verifying identity), **authorization** (granting permissions), **policy decision**, and **policy enforcement**.
3. Identify objects, subjects, operations, attribute sources, and trust boundaries in a multi-service architecture.
4. Design appropriate enforcement points protecting APIs, databases, object storage, queues, and background workers.
5. Evaluate caches, permission sessions, evaluator failures, attribute mutations, and **TOCTOU** risks.
6. Test bypass paths, produce forensic evidence, and construct pre-deployment checklists.

## 2. Three core properties of a reference monitor

Under the classic reference monitor model, the protection mechanism must satisfy three properties. They are closely related, yet **none replaces the others**:

| Property | Review question | Example failure |
| --- | --- | --- |
| **Complete mediation** — mediates every access | Must every operation on the resource pass through appropriate control? | A secondary endpoint reads the DB directly, bypassing checks in the main API |
| **Tamper-proof / tamper resistant** — cannot be easily altered or disabled | Can unauthorized subjects modify policies, disable enforcement, or forge results? | Caller sends `X-Is-Admin: true` and middleware blindly trusts it |
| **Small enough to verify** — compact and simple enough to prove correct | Can the mechanism be understood, reviewed, tested, and independently evaluated? | Authorization logic scattered across hundreds of handlers, each coded differently |

### 2.1. Complete mediation: no bypass paths

Before any sensitive operation, verify the corresponding authorization conditions. Operations are not limited to `GET` or `POST`; in real systems they include:

- Reading, modifying, deleting, listing, or exporting records.
- Downloading files and requesting file-access URLs.
- Triggering jobs, retries, event replays, or scheduled reports.
- Querying caches, search indexes, analytics replicas, or backups.
- Performing administrative actions, impersonation, or emergency support.
- Forwarding requests across gateways, proxies, webhooks, or internal services.

**Complete mediation does not necessarily mean calling a remote authorization server over the network for every byte.** Designs may use distributed enforcement points, conditional decision caches, and time-limited capability grants. What must be proven is that **every resource use** remains covered by defined policy guarantees, including freshness and revocation where required.

### 2.2. Tamper resistance: do not let subjects alter the gatekeeper

Unauthorized parties must never be able to:

- Edit rules or permission lists applying to themselves.
- Skip middleware via an alternate route.
- Inject privileged metadata into requests and have it trusted immediately.
- Flip `deny` into `allow` on the PDP -> PEP channel.
- Disable auditing or alter monitor config without leaving a trace.

This does not mean every mechanism must withstand an attacker who already owns the entire kernel, hypervisor, or trusted administrative plane. **Trust assumptions** must be documented: who can change code, policies, registries, signing keys, configurations, and runtime environments.

### 2.3. Small enough to verify: shrink the trusted mechanism

The more complex a reference monitor grows, the harder it becomes to prove every call path correct. The **Trusted Computing Base (TCB)** is the set of components on which the correctness and security of the protection mechanism depend; in application architectures, this can span identity providers, policy engines, PEPs, attribute stores, infrastructure configs, and storage access controls.

"Small" is not just line count. Reduce:

1. The number of places allowed to make privileged decisions.
2. The ways callers can supply inputs influencing decisions.
3. Exceptions and administrative overrides bypassing the main flow.
4. Interfaces requiring trust and the execution privileges of each interface.
5. Unnecessary complex dependencies along the authorization path.

A centralized policy engine with a narrow API is typically easier to review than `if (role === "admin")` checks scattered across the codebase, yet **does not guarantee security on its own** if any service can touch the database without going through the engine.

## 3. Architectural components: who decides and who enforces?

Authorization systems commonly involve these roles:

| Role | Function | Example |
| --- | --- | --- |
| **Subject** | Entity initiating an action | User, service account, workload, job |
| **Object / Resource** | Asset requiring protection | Invoice, bucket, customer record, payment order |
| **Action** | Requested operation | `read`, `update`, `export`, `approve` |
| **PEP** — Policy Enforcement Point | Blocks or executes actions per decision | Middleware, API handler, database RLS, storage gateway |
| **PDP** — Policy Decision Point | Evaluates policies and returns decisions | AuthZ service, local evaluator |
| **PIP** — Policy Information Point | Supplies attributes needed for evaluation | Identity store, tenant registry, resource store |
| **PAP** — Policy Administration Point | Manages and approves policies | Policy repository, controlled admin UI |

Basic flow:

~~~text
      [Subject / request]
               |
               v
      [PEP: entry point]
          |          |
          | asks     | blocked until decision
          v          |
      [PDP / policy] |
          |          |
       [PIP]         |
          |          |
          +----> ALLOW / DENY
                     |
          +----------+-----------+
          |                      |
         DENY                   ALLOW
          |                      |
      Safe response       [Protected operation]
~~~

**The PDP does not replace the PEP.** A PDP only returns a decision. If the application ignores `deny`, or if the resource has another access path, the system lacks complete mediation. Conversely, a PEP that blocks properly while consuming client-forged permission attributes is equally untrustworthy.

### 3.1. Authentication and authorization are distinct

Authentication answers **"who is this?"**; authorization answers **"what can this subject do to this specific resource in the current context?"**

For instance, a token proving someone is `user-125` does not prove `user-125` may read `invoice-952`. Allowing access may require checking all of:

- Subject's tenant from verified authentication identity.
- Invoice's tenant and owner from trusted data stores.
- Current `invoice:read` permission.
- Invoice state, extra security conditions, and session freshness.
- Policy authorized for use in this environment.

An **HTTP 200** response or a validly signed JWT is not proof that all of those conditions were evaluated.

### 3.2. Place PEPs where side effects can be prevented

An effective enforcement point sits **before** resources are read or written, with no easy alternate path around it.

Example:

~~~text
                  Public internet
                         |
                    API Gateway
                         |  authn checks, edge protection
                         v
                  Invoice Service
                         |  business PEP: tenant + action + resource
                         v
                 Database / Object Store
                         ^  storage permissions / row-level policy
                         |
                 Background Worker
                   Independent PEP before execution
~~~

The Gateway can serve as the first line of defense, yet usually **lacks sufficient object context** to decide read permissions on a specific invoice. Controls at the service and data source provide defense in depth; workers must uphold the same invariants because they often bypass the gateway.

## 4. Mapping trust boundaries and bypass paths

A practical way to review a reference monitor is building a **graph of access paths to resources**, rather than merely counting protected endpoints.

~~~text
 [User] --HTTP--> [Gateway] ---> [Invoice API] ---> [Database]
                                       |
                                       +-------> [Object Storage]
                                       |
                                       +--event--> [Queue] ---> [Worker]
                                                          \       |
                                                           \      v
                                                            [Database]

 [Support Admin] --------------------------------------------^
 [Batch Job] ------------------------------------------------^
 [Internal Service] -----------------------------------------^
~~~

For every edge, answer:

1. Who controls the request source or payload?
2. What level of identification/authentication has been proven?
3. Does the downstream component trust metadata from upstream?
4. Who actually holds permissions to access the database, bucket, queue, or decryption keys?
5. **Where and before which action** are permissions evaluated?
6. If the outer protective layer fails, what still blocks access?
7. Do administrative, debug, backup, import/export, or emergency bypass paths exist?

### 4.1. Frequently overlooked bypass paths

| Bypass path | Why it is dangerous | Control direction |
| --- | --- | --- |
| Separate file download endpoint | API checks invoice permissions, but attachment endpoint skips them | PEP verifies file–invoice–tenant relation before granting download |
| Overly broad direct object URL | URL can be shared or remains valid too long | Narrow-scoped, short-lived URLs issued post-authz; bound object keys |
| Queue-processing worker | Bypasses HTTP middleware | Worker authenticates message provenance and checks permissions at execution |
| Admin/support tool | Direct database access path | Least privilege, separate admin access, audit, and approval |
| Search index/analytics | Data copy carries different policy than primary DB | Enforce tenant and scope checks directly on replica read paths |
| Feature flag or debug route | Enables unguarded secondary handler | Review new routes, test, and restrict flag-toggling privileges |
| Internal service mTLS | Workload identity mistaken for user data permissions | Combine workload authn with purpose, subject, and resource checks |
| Scheduled background job | Lacks a direct interactive user | Scoped service principal; explicit job delegation policy |

A design achieves complete mediation when **every path within the threat model** traverses an appropriate PEP or equivalent mechanism capable of blocking side effects. Include **data copies** and data recovery paths in this analysis.

### 4.2. Trust boundaries do not vanish inside the internal network

Never assume "it passed the gateway, so internal services deserve absolute trust." Internal requests can be forged from compromised workloads, misconfigured jobs, or over-privileged apps.

Between two services, enforce at minimum:

- Workload identity verified over an appropriate channel.
- **Service-to-service** authorization for the specific call.
- Object and tenant verification at the business layer.
- Distrust of `x-user-id` and `x-tenant-id` headers reachable by clients unless stamped/verified by a trusted component.
- Controls on callbacks, retries, replays, and acting on behalf of users.

**Network segmentation and mTLS protect the transport channel, not resource-specific action permissions.**

## 5. Designing an authorization decision contract

A sound policy contract clarifies **trusted inputs**, **required fields**, **outcomes**, and **error semantics**. Expressible as:

~~~text
Authorize(
    principal,       // authenticated subject
    action,          // standardized business operation
    resource,        // resource and attributes from trusted source
    context,         // tenant, timestamp, assurance, environment
    policy_version   // governed policy artifact
) -> ALLOW | DENY | ERROR
~~~

During enforcement, `ERROR` **is not allow**. The PEP must map errors to fail-secure handling: deny or defer sensitive actions per policy, record enough reason to investigate, and avoid leaking excessive internal details to callers.

### 5.1. Invariant precedence rules

Example invoice read policy:

~~~text
ALLOW invoice.read WHEN:
    principal.authenticated
    AND principal.tenant_id == invoice.tenant_id
    AND hasPermission(principal, "invoice:read")
    AND invoice.state == "active"
    AND policy_is_valid

DENY otherwise
~~~

These conditions illustrate one concrete policy; real systems may include special support privileges or other states. Every exception must carry **scope, justification, owner, expiration, and audit**. Never sprinkle `OR isAdmin` branches bypassing tenant checks without explicitly modeling that privilege.

### 5.2. RBAC, ABAC, and ReBAC are expressions, not PEPs themselves

| Model | Relies on | Example |
| --- | --- | --- |
| **RBAC** | Roles or permission groups | `finance_readonly` reads data within granted scope |
| **ABAC** | Subject/resource/context attributes | Allow read only if `subject.tenant_id == resource.tenant_id` |
| **ReBAC** | Relationships among entities | User belongs to a team granted access to a project containing the document |
| **Capabilities** | Scoped token/handle encapsulating rights | Download URL for one object, bounded by action and expiry |

All four can be combined. Regardless of policy expression, prove that **every place executing an action** enforces those exact semantics and that evaluation inputs cannot be forged.

### 5.3. Default deny and intentional public access

Secure defaults do not mean every resource requires login. A public endpoint can be permitted **under an explicit public policy**. What is unsafe is allowing access simply because no rule matched, attributes were missing, or the policy engine errored.

Example:

~~~text
resource.type == "public-article"
AND resource.published == true
AND action == "read"
    -> ALLOW by explicit public policy

unknown_action OR missing_required_context OR evaluator_error
    -> DENY / restricted failure
~~~

This prevents confusing "no deny rule matched" with "explicit grounds to allow."

## 6. Complete mediation in real operations

A classic mistake is checking permissions only when opening a screen, then assuming subsequent requests are valid. In multi-endpoint systems, **permissions must bind to real actions and real resources**.

### 6.1. Object-level authorization and BOLA/IDOR

Suppose an endpoint is:

~~~text
GET /api/invoices/{invoiceId}
~~~

If the system checks only that the user is logged in without checking whether **that `invoiceId` falls within permitted bounds**, an attacker can swap IDs to read other invoices. This is **Broken Object Level Authorization (BOLA)**; unpredictable IDs or UUIDs do not replace permission checks.

Checks should include:

1. Subject is authenticated, and tenant comes from trusted context.
2. Resource retrieval enforces appropriate tenant/scope predicates.
3. Specific action is authorized.
4. Decision is enforced **before** returning or modifying data.
5. List/search/export paths enforce the same scope, not just single-ID reads.

### 6.2. List, search, and aggregate operations are also resource access

A list API can leak data even when the detail endpoint checks permissions:

~~~sql
-- Avoid: returning all invoices filtered only by date.
SELECT id, amount, tenant_id
FROM invoices
WHERE created_at >= :from_date;
~~~

If the user may only view the active tenant, queries must constrain object scope alongside necessary policy predicates:

~~~sql
-- Illustration: tenant_id must come from a trusted principal,
-- never raw from a client-controlled query string.
SELECT id, amount
FROM invoices
WHERE tenant_id = :trusted_tenant_id
  AND created_at >= :from_date;
~~~

For exports, search, statistics, and aggregations, verify **result-set scope** too. Aggregate queries can disclose cross-tenant information without returning individual rows. When using database RLS (row-level security), verify session context, connection pooling, database roles, stored procedures, and bypass privileges on application accounts.

### 6.3. Read, write, delete, and export are distinct permissions

An operation may require multiple checks:

| Action | Typical minimum checks | Often-missed risk |
| --- | --- | --- |
| `invoice.read` | Matching tenant, read right, valid resource | Returning sensitive details to users permitted only to view list summaries |
| `invoice.update` | Edit right, allowed state, permitted fields | Mass assignment, altering owner/tenant |
| `invoice.delete` | Separate delete right, retention rules, data dependencies | Deletion via side endpoints or background jobs |
| `invoice.export` | Export right, volume limits, purpose | Checking only `read` then letting users bulk-export |
| `invoice.approve` | Approval right and separation of duties | Creator self-approving due to missing condition |
| `attachment.download` | Permission on parent invoice and object key | Object storage accessed directly via unguarded URLs |

Never assume `read` automatically implies `export` or `approve`. That is a business policy decision requiring explicit design and testing.

### 6.4. Preventing TOCTOU

**Time-of-check to time-of-use (TOCTOU)** arises when state mutates between permission check and execution.

Example:

~~~text
T1: verify invoice belongs to tenant A -> ALLOW
T2: invoice moves to tenant B or permission is revoked
T3: update executes against old invoice ID -> out-of-scope mutation
~~~

Mitigations depending on system architecture:

- Embed resource/attribute predicates directly into the **database update statement**.
- Use transactions and appropriate isolation levels when reading multiple linked rows.
- Check version/ETag or apply optimistic concurrency control.
- Bound decision lifetimes; re-check near execution for long-running jobs.
- For sensitive revocations, verify entitlement/policy freshness per defined SLA.

An allow decision at T1 **is not a permanent license** to execute mutations at T3.

## 7. Tamper resistance and TCB boundaries

For a reference monitor to remain a true control point, ordinary subjects must be unable to alter or disable it.

### 7.1. Who may alter policies or enforcement code?

| Asset to protect | Minimum administrative privilege | Expected evidence |
| --- | --- | --- |
| Policy source | Designated proposers and reviewers | PRs/diffs, approvals, tests |
| Policy artifact | Authenticated release pipeline, immutable artifact | Digest, provenance, signatures/attestations |
| Runtime assignment | Environment-scoped release controller | Release logs, epochs, node states |
| PEP code/config | Application/infrastructure change workflow | Build/release IDs, tests, audits |
| PDP–PEP channel | Authenticated workloads, trusted channel | Service identity, scoped rights, transport protection |
| PIP / attribute source | Owners of identities, resources, or permissions | Data provenance, versions, integrity checks |
| Audit policy | Dedicated operational roles with delete/edit restrictions | Retention, access logs, loss alerts |

A validly signed policy artifact can still be **revoked**. Verify provenance, current validity, version scope, and protection against unauthorized rollbacks.

### 7.2. Hardening the execution environment

Defense-in-depth measures may include:

- Run PEP/PDP under minimal workload identities and OS privileges.
- Prevent application processes from modifying the policy registry or rotating signing keys.
- Restrict evaluator network egress, especially if policies can call external services.
- Mutually authenticate service-to-policy-API channels where warranted.
- Lock down bypass paths for admin, emergency, migrations, scheduled jobs, and monitoring.
- Secure runtime configs, images/containers, secrets, and deploy pipelines under operational policy.
- Detect enforcement disabling, unreviewed rule edits, or narrowed audit coverage.

**Infrastructure hardening cannot rescue broken logic.** If a policy is authored wrongly—e.g., granting admins unconditional cross-tenant access—the monitor faithfully enforces an insecure decision. Therefore, test **policy semantics** as well.

### 7.3. Governing operational privileges

Support/admin paths may genuinely require broad privileges for incident remediation. Such privileges should:

1. Bind to named staff/workload identities.
2. Carry a recorded purpose, ticket, or justification.
3. Scope tenant, resource, action, duration, and location where feasible.
4. Require approvals and audits for sensitive operations.
5. Support revocation and alerting when privileges are no longer needed.

Avoid hardcoding `if (user.isAdmin) return true` across handlers. That creates **implicit bypasses** that bloat the TCB and resist verification.

## 8. Economy of mechanism: making authorization paths testable

Good design minimizes duplicated security logic without **creating a single point of bypass**.

### 8.1. Decouple policy from business logic, keep enforcement close to resources

~~~text
[Order API] ---authorize---> [Policy module/PDP]
    |                               ^
    v                               |
[Order DB]                    [Trusted attributes]

[Export Worker] ---authorize---> [Policy module/PDP]
    |
    v
[Object Storage]
~~~

A policy module can deliver uniform decisions. Each service must still:

- Invoke the right action and resource.
- Pass inputs originating from trusted context.
- Refuse execution on `deny` or evaluator errors.
- Block bypasses through alternate data paths.
- Configure timeouts, caches, and revocation according to risk.

Authorization contracts should be **simple in interface** while enforcement remains distributed near resources. Avoid over-coupling every byte to remote network calls that freeze the system during outages, without ever turning outages into `allow`.

### 8.2. An explicit authorization API

Illustrative TypeScript interface:

~~~typescript
type Action =
  | "invoice.read"
  | "invoice.update"
  | "invoice.export"
  | "attachment.download";

type Principal = {
  subjectRef: string;
  tenantRef: string;
  authenticated: boolean;
};

type ResourceContext = {
  resourceRef: string;
  tenantRef: string;
  kind: "invoice" | "attachment";
  state: string;
};

type AuthorizationRequest = {
  principal: Principal;
  action: Action;
  resource: ResourceContext;
  policyDigest: string;
};

type AuthorizationDecision =
  | { effect: "allow"; reasonCode: string; decisionId: string }
  | { effect: "deny"; reasonCode: string; decisionId: string };

interface AuthorizationService {
  authorize(
    request: AuthorizationRequest
  ): Promise<AuthorizationDecision>;
}
~~~

This interface is an **illustrative contract**. Production systems must obtain `principal`, `resource`, and `policyDigest` from trusted components rather than raw client request bodies. Separate error and timeout handling must guarantee PEPs never convert exceptions into `allow`.

### 8.3. Preventing policy drift

When services re-implement similar rules independently, subtle drift emerges:

~~~text
Service A: allow if same_tenant AND has_read
Service B: allow if same_tenant OR  has_read
Service C: allow if has_read; skips tenant check
~~~

These three checks are not equivalent. Reduce drift via centrally maintained authorization libraries, immutable versioned policy artifacts, contract tests, shared schemas, and version audits—while still verifying **every call site**. Code reuse alone does not guarantee every route calls it.

## 9. Enforcement example: protecting an invoice read API

Suppose a Node/TypeScript service protects an invoice read endpoint by tenant, action, and state. The pseudocode below highlights **decision flow and trust boundaries**, not a full production framework implementation.

### 9.1. Anti-pattern: checking identity while ignoring object ownership

~~~typescript
// Unsafe: being logged in does not grant access to every invoice.
async function getInvoiceUnsafe(req: Request) {
  await requireAuthenticated(req);
  return invoices.findById(req.params.invoiceId);
}
~~~

An attacker simply swaps `invoiceId` to probe out-of-scope invoices. Nor should UUIDs or long paths be treated as authorization.

### 9.2. Flow with a service PEP

~~~typescript
type AuthenticatedPrincipal = {
  subjectRef: string;
  tenantRef: string;
};

async function getInvoice(
  req: Request
): Promise<InvoiceResponse> {
  // 1. Distrust claims not verified by server-side authn.
  const principal: AuthenticatedPrincipal =
    await trustedAuthenticationMiddleware.getPrincipal(req);

  const invoiceId = parseInvoiceId(req.params.invoiceId);

  // 2. Scope query by tenant immediately; ignore URL/header tenants.
  const invoice = await invoices.findByIdWithinTenant({
    invoiceId,
    tenantRef: principal.tenantRef
  });

  if (!invoice) {
    // Prevents disclosing existence of cross-tenant invoices.
    throw notFound();
  }

  // 3. Policy checks action and resource attributes.
  const decision = await authorizationService.authorize({
    principal: {
      subjectRef: principal.subjectRef,
      tenantRef: principal.tenantRef,
      authenticated: true
    },
    action: "invoice.read",
    resource: {
      resourceRef: invoice.id,
      tenantRef: invoice.tenantRef,
      kind: "invoice",
      state: invoice.state
    },
    policyDigest: await trustedReleaseController.activeDigest()
  });

  // 4. Only explicit allow proceeds.
  if (decision.effect !== "allow") {
    throw forbidden();
  }

  // 5. Return projected DTO rather than serializing the full entity.
  return {
    invoiceId: invoice.id,
    total: invoice.total,
    state: invoice.state
  };
}
~~~

This assumes `trustedAuthenticationMiddleware`, `invoices`, `authorizationService`, and `trustedReleaseController` exist. Real handlers must add PDP error/timeout handling, metrics, and auditing. **Never deploy illustrative pseudocode directly to production.**

This demonstrates **layered defense**: tenant-scoped queries narrow objects, policy validates operation permissions, and DTOs minimize returned fields. It does not eliminate every TOCTOU case if resources/roles mutate post-query; add transactions, versioning, or re-checks as operations require.

### 9.3. Binding conditions into writes

For updates, do not merely read a record and check permissions once. Illustrative conditional SQL:

~~~sql
-- PostgreSQL syntax illustration; action authorization
-- and trusted attributes must be designed separately.
UPDATE invoices
SET memo = :validated_memo
WHERE id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND state = 'draft'
RETURNING id, tenant_id, state;
~~~

If zero rows are updated, handle errors per contract without disclosing cross-tenant resources. Embedding tenant/state predicates reduces **race and cross-tenant update** risks, yet **does not replace** role/scope checks and other invariants. When policies span multiple data stores, design appropriate transactions or consistency mechanisms.

### 9.4. Database row-level security as an extra layer

Some databases enforce row-level rules preventing application roles from reading wrong tenants. This can act as a **defense-in-depth PEP**, with clear caveats:

- Session/tenant context must be set from a trusted principal, never arbitrary caller input.
- Connection pools must reset context so tenants never bleed across pooled connections.
- Application accounts must lack unapproved RLS-bypass privileges.
- Separately test views, stored procedures, bulk operations, replicas, and admin paths.
- Never assume RLS understands business actions like "export only with approval."

RLS does not relieve APIs from filtering returned fields, constraining actions, or securing caches and object storage.

## 10. Decision caching, permission lifecycles, and consistency

Calling a remote PDP on every request can degrade latency and reliability. Many architectures use **decision caches**, **local policy bundles**, or time-bounded tokens. This is valid only when **freshness** bounds and revocation semantics are explicitly specified.

### 10.1. Which caches can invalidate decisions?

| Cache | Contents | Possible failure |
| --- | --- | --- |
| Identity/session cache | Session state, identity | Locked/revoked session still accepted |
| Entitlement cache | Subject roles, scopes, groups | Recently revoked permission still honored |
| Resource cache | Tenant, owner, resource state | Subject allowed based on stale ownership |
| Policy cache | Rules or policy bundles | Node evaluates stale policy containing fixed flaw |
| Decision cache | `allow`/`deny` outcomes | Reusing decision across wrong action/resource/context |

**TTLs do not automatically deliver immediate revocation.** If permission is revoked at 10:00 while a cache remains valid until 10:10, the reference monitor must specify what guarantees no `allow` occurs past the promised revocation window.

### 10.2. Conditions for caching a decision

A cache key should incorporate every input the decision truly depends upon, e.g.:

~~~text
trusted_subject_ref
+ resource_ref
+ action
+ tenant_ref
+ policy_digest / epoch
+ entitlement_revision
+ relevant_resource_revision
+ context fields used by policy
~~~

This is a **conceptual schema**, not a universal key format. If policy depends on time, assurance, origin region, step-up auth, or resource state, cache keys must reflect those bounds. Never put raw tokens, emails, or sensitive fields into cache keys or metric labels.

For high-consequence actions like exporting sensitive data, approving payments, or emergency revocations, consider:

1. Online evaluation against authoritative stores with proper consistency guarantees.
2. Epoch/revocation versions or invalidation propagating within defined SLAs.
3. Short decision lifetimes with re-verification near execution.
4. Denying or restricting mode when required freshness cannot be verified.

Never assume a validly signed, unexpired JWT reflects current permissions when roles can be revoked independently.

### 10.3. Distinguishing policy caches from decision caches

A runtime can load an **immutable policy artifact** and evaluate every request locally. This still achieves complete mediation if:

- The policy is verified, authorized for use, and properly scoped.
- Every access actually executes the evaluator.
- Subject/resource attributes are sufficiently trustworthy and fresh.
- Revoked or expired policies are blocked on sensitive operations.

By contrast, caching pre-computed `allow` decisions for hours makes tracking changes to actions, resources, roles, or context hard. Policy caches and decision caches require distinct governance rules.

## 11. Reference monitors in distributed and asynchronous systems

A multi-service architecture does not necessarily have **a single authorization bottleneck**. Multiple PEPs can exist, provided all share the same invariants, policy sources, and approved scopes.

### 11.1. The API gateway cannot guard every point

~~~text
Internet -> Gateway PEP -> Order API PEP -> Order DB
                                     |
                                     +-- event --> Queue
                                                      |
                                                   Worker PEP
                                                      |
                                                   Export Store

Internal Admin -----------------------> Admin PEP ----+
~~~

The Gateway authenticates tokens, enforces rate limits, and blocks malformed traffic. Yet if a worker can write to the export store, the worker is also **an enforcement point**. "Checked at the gateway" is never perpetual authorization for all downstream steps.

### 11.2. Enqueue-time permissions differ from execution-time permissions

Example:

~~~text
09:00 User holds invoice.export permission; job is enqueued.
09:01 Admin revokes invoice.export permission.
09:05 Worker dequeues message and prepares export.
~~~

If the worker trusts `message.authorized = true` written at 09:00, revoked permissions still execute. Designs should:

- Authenticate message provenance and verify payload integrity.
- Bind action, tenant, subject/job principal, and resource to trusted stores.
- Evaluate **required execution-time permissions** per revocation contract.
- Reject messages attempting to pick stale policies or assert `isAdmin`.
- Handle retries/replays using current policies and idempotency.
- Bound delegation TTLs per job, resource scope, and export volume.

Some system tasks run under a **service identity** rather than an end user. Policies must specify who can trigger those jobs, what rights the service receives, and whether user rights must remain valid at execution. Never silently upgrade user permissions into unbounded service privileges.

### 11.3. Object storage and capability URLs

A pre-signed URL acts as a **capability**: anyone holding it within its validity period exercises its embedded permissions. This can be safe when designs:

- Check permissions **before issuing the URL**.
- Bind the URL to exact object, HTTP method, conditions, and short TTL.
- Prevent URL exposure in logs, referrers, analytics, chat, or browser history where feasible.
- Avoid using URLs when immediate revocation guarantees are promised.
- Support revoking objects, credentials, or capabilities when risk demands.

An unguessable URL is **not equivalent** to verifying tenant or owner. Once an overly broad capability URL is issued, the API's reference monitor can no longer stop unauthorized downloads.

### 11.4. Databases and data replicas

When data replicates into search indexes, caches, warehouses, or staging backups, treat those as **independent read paths** wherever APIs or users query them. Verify that replicas preserve the same tenant isolation, access permissions, and retention bounds.

Another risk is **overly broad shared database credentials across services**. If every service can read every table, service-level object authorization becomes a single point of failure; narrow connection roles, isolate schemas, and apply RLS or equivalent controls where appropriate.

## 12. Fail-secure error handling

A reference monitor requires explicit **error semantics**. Distinguish:

| State | Meaning | Appropriate handling for sensitive actions |
| --- | --- | --- |
| `ALLOW` | Verified authorization conditions satisfied | Execute within approved scope |
| `DENY` | Authorization conditions failed | Do not execute; return safe response |
| `INDETERMINATE` | Unable to evaluate due to error/missing attributes | Never convert to allow; deny or defer |
| `NOT_APPLICABLE` | No rule matched the request | Allow only if another explicit, valid policy permits |
| `STALE_POLICY` | Policy or permissions fail freshness requirements | Block/restrict per consistency contract |
| `UNTRUSTED_INPUT` | Principal/resource could not be verified | Reject prior to operation |

Status names are architectural examples; real products may use different labels. What matters is **never turning errors, timeouts, cache misses, or "missing policy" into permission grants**.

### 12.1. Classify failures to avoid needless full outages

Fail closed means **refusing privileged actions when trustworthy evidence is absent**. Systems can still serve public content or status pages governed by explicit public policies instead of taking every endpoint offline.

For example, when the PDP disconnects:

- `GET /public/status`: may continue if independent of sensitive rights and covered by an explicit public rule.
- `POST /transfers`: halt if transfer authorization cannot be verified.
- `GET /invoices/{id}`: deny or defer when tenant/permissions cannot be checked.
- `POST /exports`: do not enqueue a job with speculative authority hoping workers verify later unless explicitly designed for that contract.

Separate **availability impacts** from **confidentiality/integrity breaches**. Alerts should identify root cause, scope, and active protective behavior.

### 12.2. When security controls become a shared point of failure

A central PDP can become a critical dependency. To raise availability without dropping security:

1. Consider local evaluators running signed, time-bounded policies with vetted attributes.
2. Separate operations eligible for bounded caching/leases from operations requiring online checks.
3. Enforce strict timeouts, bounded retries, and **operational** circuit breakers without permitting open breakers to bypass checks.
4. Design independent policy distribution/revocation channels where needed.
5. Monitor evaluator health, propagation lag, cache age, and fail-closed denials.

During network partitions, a system cannot simultaneously promise instant global permission revocation and full offline write availability without compensating safeguards. Document trade-offs by risk tier.

## 13. Decision auditing and privacy

When an operation looks suspicious, responders must answer: **who requested what, on which resource, which policy allowed/denied it, at which enforcement point, and what decision evidence exists?**

### 13.1. Minimal decision record

Illustrative JSON example:

~~~json
{
  "decision_id": "dec-2026-00142",
  "trace_id": "trace-example-52",
  "timestamp": "2026-12-03T09:42:10Z",
  "service": "invoice-api",
  "enforcement_point": "invoice-read-handler",
  "environment": "production",
  "boundary_id": "api-to-invoice-store",
  "action": "invoice.read",
  "resource_type": "invoice",
  "policy_id": "billing.invoice.read",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "effect": "deny",
  "reason_code": "CROSS_TENANT_ACCESS",
  "attribute_freshness": "verified"
}
~~~

All IDs, timestamps, and digests here are fictional. Records omit tokens, cookies, request bodies, and sensitive profiles. When subject/resource correlation is needed, use **opaque references linked to a restricted-access evidence store** with explicit retention limits. Remember that even opaque IDs can still correlate to individuals; never assume they are strictly anonymous.

### 13.2. Measuring monitor health

Systems should track:

- Allow/deny/error rates by **action, service, environment, policy version**, and bounded scope.
- Coverage of routes/workers/entry points instrumented with PEPs vs. total paths requiring protection.
- Policy evaluation failures from missing inputs, schema mismatches, or engine errors.
- Active policy versions and revocation states across node groups.
- Events disabling rules, altering enforcement, toggling bypasses, or anomalous admin grants.
- Time to detect and close a bypass path post-deployment.
- Share of decisions audited with complete `policy_digest`, `reason_code`, and `decision_id`.

Avoid putting `user_id`, emails, tokens, or trace IDs into high-cardinality metric labels. Detailed investigative fields belong in RBAC-protected, retention-governed audit stores.

### 13.3. Alert on invariant breaches, not raw denial counts

Requests properly denied by policy are **not authorization breaches**. Conversely, even a single **invariant-violating allow** at a sensitive boundary can warrant top priority. Alerts should distinguish:

- Spikes in legitimate denials -> possible probing or attack; triage.
- Single cross-tenant allow -> suspected severe security incident.
- Missing decision logs -> possible audit outage or active bypass path.
- PDP outage causing safe PEP denials -> availability incident; verify protections held.
- New route skipping the reference monitor -> release-blocking architectural flaw.

Severity depends on impact, scope, and organizational incident policies rather than raw HTTP status codes or alert counts alone.

## 14. Case study: one invoice, three distinct access paths

### 14.1. Context

A SaaS platform supports reading and exporting invoices via these components:

~~~text
 [Customer / Tenant A]
          |
      [API Gateway]
          |
     [Invoice API] --------------------> [Invoice Database]
          |
          +---- attachment URL -------> [Object Storage]
          |
          +---- export request -------> [Queue] -> [Export Worker]
                                                  |
                                                  v
                                            [Export Bucket]
~~~

Business requirements:

1. Users read only their own tenant's invoices when holding `invoice:read`.
2. `invoice:export` is a separate, revocable permission.
3. Only users authorized for an invoice may download its attachments.
4. Support staff hold special access tied to approved tickets, never blanket visibility across all tenants.
5. Export jobs must not execute after export permission is revoked, per this example's security contract.

### 14.2. Three architectural flaws

| Point | Initial design | Possible exploit path |
| --- | --- | --- |
| Invoice API | Checks `invoice:read` yet queries record solely by ID | Tenant A user probes tenant B IDs |
| Attachments | Returns multi-hour storage URL unbound to invoice permissions | Anyone holding the URL downloads despite revoked rights or sharing |
| Export Worker | Trusts `authorized: true` flag written to queue message at enqueue | Revoked permission still executes under stale message decision |

Tests hitting only the invoice read API as a valid user will **miss** the latter two paths. Reference monitors must cover **the full access graph**, not one handler.

### 14.3. Revised architecture

**Invoice read path:**

~~~text
Authenticated request
    -> trusted principal
    -> load invoice within allowed tenant scope
    -> authorize invoice.read on actual invoice
    -> safe response DTO
~~~

**Attachment download path:**

~~~text
Authenticated request
    -> resolve attachment -> parent invoice
    -> authorize attachment.download + invoice relationship
    -> issue narrow, short-lived capability
    -> storage enforces capability scope
~~~

**Async export path:**

~~~text
Authenticated request
    -> authorize creation of export job
    -> enqueue message with trusted references (not permanent allow)
    -> worker authenticates message source
    -> worker resolves current resource/entitlement state
    -> authorize invoice.export at execution
    -> write only authorized export data
    -> restrict access to exported artifact
~~~

### 14.4. Invariants to preserve

| Invariant | Verification method |
| --- | --- |
| No cross-tenant invoice reads | Tenant-scoped API and queries; test cross-tenant IDs |
| No out-of-scope attachment downloads | Test attachments whose parent invoice belongs to another tenant, including old URLs |
| No exports using revoked permissions | Test revoking permission after enqueue but before worker execution |
| No arbitrary support bypasses | Test permission, ticket, TTL, tenant scope, and audit |
| No execution if PDP or PIP fails | Fault injection verifying no actual data gets exported |
| No unintended direct storage paths | Audit IAM, bucket policies, object ACLs, and capability expiry |

**Crucial point:** the service monitor may return `deny` properly while storage still grants access if accounts or object URLs are overly permissive. Verify *tamper resistance* and *complete mediation* at the infrastructure layer as well, not just application code.

### 14.5. Incident response playbook when a bypass is discovered

Suppose Security discovers an attachment object URL is accessible from another tenant:

1. **Scope:** identify affected objects, URL type, expiration, capability generator, and potential recipients.
2. **Contain:** revoke/adjust permissions or invalidate capabilities as supported; consider pausing new URL issuance.
3. **Preserve evidence:** object access logs, API decisions, policy/release versions, and potentially exposed data scope.
4. **Fix architecture:** enforce parent-invoice checks, tighten URLs and bucket permissions, shorten lifetimes.
5. **Regression test:** test old URLs, shared URLs, different object keys, cross-tenant attempts, and permission changes.
6. **Recover:** re-enable under explicit verification criteria; address downstream data impact.

Rolling back API code **does not automatically revoke** already-issued URLs or exports. Remediate exposure on real resources, not solely by reverting endpoints.

## 15. Testing the reference monitor and proving no bypasses exist

A module with 100% policy unit test coverage remains vulnerable if one route forgets to call it. Test both **decisions** and **enforcement across every path**.

### 15.1. Policy test matrix

| Subject | Action | Resource | Scenario | Expected outcome |
| --- | --- | --- | --- | --- |
| User A with read | `invoice.read` | Active Invoice A | Same tenant | Allow |
| User A without read | `invoice.read` | Active Invoice A | Missing scope | Deny |
| User A with read | `invoice.read` | Invoice B | Different tenant | Deny |
| User A with read | `invoice.export` | Invoice A | Lacks export scope | Deny |
| User A with recently revoked export | `invoice.export` | Invoice A | Worker runs post-revocation | Deny per contract |
| Unauthenticated subject | `invoice.read` | Invoice A | Missing principal | Deny |
| User A | `invoice.read` | Invoice A | Policy engine failure | Do not execute; failure logged |
| Valid support role | `invoice.read` | Invoice B | Unapproved ticket | Deny |
| Valid support role | `invoice.read` | Invoice B | Valid, unexpired scoped ticket | Allow if policy permits |
| User A | `attachment.download` | Invoice B's attachment | Knows attachment ID only | Deny |

### 15.2. Test every entry point, not only policy functions

Inventory all points capable of reaching resources:

- Read/write/delete/list/search/export APIs.
- Partner webhooks and callbacks.
- Workers, schedulers, consumers, and retry handlers.
- Storage endpoints, CDNs, pre-signed URLs, search indexes, and caches.
- Admin CLIs, support consoles, migrations, data pipelines, and reporting.
- Internal paths over service meshes or alternate gateways.

For each entry point, verify at least **one valid allow case and multiple deny cases**, covering cross-tenant access, missing privileges, spoofed inputs, policy failures, and freshly revoked rights.

### 15.3. Fault injection

| Simulated fault | What to observe | Safe outcome |
| --- | --- | --- |
| PDP timeout | How PEP handles timeout | Sensitive operations do not execute |
| PIP returns missing tenant | Does policy assign a default tenant? | Deny |
| Policy artifact digest mismatch | Does runtime activate it? | Rejected; error alerted |
| One node holds stale policy | Can requests route to stale node? | Cannot violate revocation/validity SLA |
| Queue receives replayed message | Does worker re-verify? | Never trusts stale allow flag |
| Storage ACL modified | Can callers bypass PEP? | Detected and blocked by infra guardrails |
| New feature flag enabled | Is the resulting route governed? | PEP, policy, and tests verified before launch |
| Audit collector down | Are blind spots detected? | Explicit alert; silence never treated as safe |

### 15.4. Property-based and negative tests

Express invariants in test pseudocode:

~~~text
For every request R to protected resource:
    if R.subject.tenant != R.resource.tenant:
        R.must_not_read_or_modify_resource

For every sensitive action A:
    if policy_or_attributes_unverified(A):
        A.must_not_execute

For every asynchronous execution J:
    authorization_is_evaluated_under_required_freshness_at_execution

For every protected entry point E:
    E has an effective enforcement path before its side effect
~~~

These are **test specifications**, not syntax for a specific tool. Combine property-based tests, integration tests, API tests, and data-flow reviews. Crucially, **inspect actual resource outcomes**: a `deny` log entry proves nothing if rows were mutated or files still downloaded.

### 15.5. Why line coverage alone falls short

Line coverage proves code ran during tests; it does not prove:

- Every new route invokes the monitor.
- All live services run the same policy version.
- Object storage lacks bypass URLs.
- Admin and service-account privileges are properly restricted.
- Cached permissions remain valid.
- Workers refuse jobs when permissions are revoked.

**Architectural and access-path reviews** are mandatory complements, never replaced by unit-test coverage metrics.

## 16. Anti-patterns and fixes

| Anti-pattern | Risk | Improvement |
| --- | --- | --- |
| Treating `isAuthenticated` as sufficient for all resources | BOLA/IDOR | Verify subject, action, object, and context |
| Checking permissions only when rendering UI buttons | Direct requests skip UI | Enforce on backend before execution |
| Placing PEPs only at the gateway | Workers or internal services bypass | Place PEPs near resources and async execution points |
| Using unguessable `resourceId` instead of authz | ID leaks expose data | Authorize against real objects rather than ID secrecy |
| `if (isAdmin) allow` scattered across handlers | Uncontrolled bypasses, hard to audit | Scoped, time-bounded, reviewed privilege policies |
| Allowing on PDP errors to protect uptime | Unauthorized access during outages | Define explicit fail-closed/restricted modes |
| Trusting client-supplied `X-Tenant-Id` headers | Cross-tenant spoofing | Derive tenant from trusted principal and resource sources |
| Worker trusts `authorized=true` flag in queue | Stale privileges persist across retries | Re-evaluate at execution; prevent replays |
| Returning raw entities after allowing one action | Unauthorized fields leak | Response DTOs and field-level controls |
| Caching allow decisions without policy/epoch bindings | Revoked rights keep working | Freshness contracts, invalidation, tight TTLs |
| RLS configured while service uses bypass role | Database defense neutralized | Restrict DB roles and test bypasses |
| Checking permissions then executing unbound writes | TOCTOU | Embed predicates in mutations, transactions, or version checks |
| Shared middleware without new-route testing | Newly added routes miss controls | Entry-point inventory and contract tests |
| Logging full tokens/PII for debugging | Secondary leakage channels | Minimal audits, strict access control, retention bounds |
| Counting denials as the sole security metric | Misses unauthorized allows | Track invariants, enforcement coverage, and audit health |

## 17. Pre-deployment architecture review checklist

### 17.1. Resource and access-path map

- [ ] Subjects, resource types, actions, and trust boundaries are listed.
- [ ] All HTTP, RPC, queue, batch, database, cache, search, object storage, and admin paths are mapped.
- [ ] Every path passes through a PEP or equivalent control **prior to side effects**.
- [ ] Direct URLs, object keys, secondary endpoints, and direct clients are tested for bypasses.
- [ ] Database/storage/service account privileges do not exceed functional needs.

### 17.2. Decision correctness

- [ ] Identity authentication is separated from object/action authorization.
- [ ] Tenant, role, resource, and security context derive from trusted sources.
- [ ] Core invariants and negative tests cover cross-tenant access, missing rights, and invalid states.
- [ ] Only **explicit allow** proceeds; errors and non-matching rules never turn into allow.
- [ ] TOCTOU, stale entitlements, policy revocation, and caching align with risk levels.
- [ ] Exceptions, admin paths, and break-glass access carry scope, owners, TTLs, and audits.

### 17.3. Tamper resistance and verifiability

- [ ] Policy, PEP, PDP, runtime, and CI/CD modification rights follow least privilege.
- [ ] Policy artifacts carry versions/digests and verified provenance.
- [ ] PEP–PDP and PIP channels are protected against context/result tampering.
- [ ] Tested against PDP failures, invalid policies, missing attributes, partitions, and stale nodes.
- [ ] Audits capture action, boundary, digest, effect, reason, and decision ID without logging unneeded secrets.
- [ ] Telemetry detects unprotected routes and silenced authorization checks.
- [ ] Rollback/containment plans exist without reopening previously blocked paths.
- [ ] All claims are verified against actual observed behavior at target resources.

## 18. Applied exercises

### Exercise A — Identifying bypass paths

A document management system exposes these paths:

~~~text
Browser -> API Gateway -> Document Service -> DB
                           |
                           +-> PDF Export Queue -> Worker -> Object Store
Browser -------------------------------> Public CDN
Support Tool --------------------------> DB
~~~

`Document Service` checks `document.read` before returning content. The CDN serves PDFs to anyone knowing the object key URL; the Worker generates exports based on queue messages carrying `authorized=true`; the Support Tool connects with a DB account holding `SELECT` across all tenants.

Identify:

1. At least three paths violating complete mediation.
2. Appropriate PEPs for each path and policies to enforce.
3. Relevant assets and trust boundaries.
4. How to narrow worker, CDN, and support account privileges.
5. A test suite proving cross-tenant documents cannot be read.

**Hint:** check URL issuance/redemption, worker execution-time rights, and support DB paths—not just the gateway.

### Exercise B — Designing a policy contract

A banking app lets users create wire transfers, yet only users with sufficient authentication assurance may approve transfers above a threshold. Specify:

- Subjects, `transfer.create` and `transfer.approve` actions, resources, and required attributes.
- Which attributes must come from trusted systems rather than request bodies.
- Allow/deny conditions for both actions.
- How to preserve invariants if limits or permissions change between check and commit.
- Audits and alerts required when the PDP fails or unauthorized approvals occur.

**Success criteria:** an allow decision for creating a transfer never becomes permission to approve it; sensitive operations never bypass controls on timeouts.

### Exercise C — Verifying caches and revocation

An employee receives a JWT with `invoice:export` valid for 30 minutes. The Gateway caches role status for 10 minutes; the export worker processes jobs roughly 5 minutes after enqueue. Export permission is revoked right after the message is queued.

Redesign the flow so **no data is exported once revocation takes effect**. Detail:

1. The source of truth for revocation and required consistency guarantees.
2. Checks at API and worker; why an unexpired JWT is insufficient.
3. Behavior when the worker suffers a network partition and cannot verify permissions.
4. How to record evidence proving an export was blocked before writing output.
5. Limits of TTLs, caches, and already-issued URLs.

### Exercise D — Reviewing a reference monitor design

A team proposes: "Put one shared AuthZ middleware on the gateway, treat all internal services as trusted, pass requests through during PDP timeouts to protect SLAs, and let admins bypass checks for incident fixes."

Write a brief review: pinpoint at least **six unsafe assumptions**, propose changes satisfying **complete mediation**, **tamper resistance**, and **small enough to verify**, and draft a test matrix covering API, worker, storage, and admin paths. Specify **which conditions must deny** and how to support availability without turning failures into privilege grants.

## 19. Summary

A **reference monitor** poses three essential design questions: **is every access mediated, is the control mechanism protected against tampering or bypass, and is it simple enough to verify?** An authorization model with spotless rules yet lacking a PEP along an export path, queue, or object store still leaves the system exposed.

In distributed architectures, a reference monitor is usually realized as **multiple enforcement points** coordinated with governed policies and attribute sources, rather than one "magic box" at the gateway. Secure design maps trust boundaries, minimizes privileges, enforces rights against real resources, ensures policy/permission freshness, and fails safely when conditions cannot be verified.

Before signing off on an architecture, step into the shoes of an unprivileged caller and ask: **"Can I use another endpoint, worker, download URL, data replica, or service account to achieve the same effect unguarded?"** Base your answer on access-path maps, adversarial tests, and real resource evidence—not merely the presence of authentication middleware.
