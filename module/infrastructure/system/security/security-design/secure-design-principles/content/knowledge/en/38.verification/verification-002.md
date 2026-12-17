# Verifying Deny by Default

## Learning Objectives

After this lesson, learners can:

- Explain **deny by default** as a verifiable architectural property rather than just a configuration line or a promise.
- Distinguish between **explicit allow**, **explicit deny**, **policy mismatch**, **policy evaluation error**, and **actual enforcement action** to prevent "no result" from being interpreted as "allow."
- Identify verification scope across each **trust boundary**: client, gateway, internal services, policy engine, queue, worker, database, storage, and network.
- Design negative tests, dependency fault tests, property-based tests, and configuration checks to prove that **without valid authorization, no sensitive action occurs**.
- Evaluate the impact of caching, feature flags, policy versions, mixed-version deployments, and rollbacks on the deny-by-default invariant.
- Build an evidence package so a secure design decision can be verified before deployment and monitored in operations.

**Module context:** This lesson belongs to the *Verification* chapter of the *Secure Design Principles* module. The module scope covers applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, alongside identifying trust boundaries, reducing attack surface, and evaluating architecture before deployment. On this topic, the critical question is not just "Is there a default deny policy?" but **"Across every critical access path, when trustworthy permission evidence is absent, what does the system actually deny, where, and with what proof?"**

## 1. Deny by Default Is an Invariant to Prove

### 1.1. Definition in Access Control Context

**Deny by default** means that for a protected action, the system **does not allow** it merely because no prohibition rule was found. An action is permitted only when there is a **valid allow decision from an authoritative source matching the context**.

For example: a report management API has `read`, `export`, and `delete` actions. A user without `report:delete` permission cannot delete a report, even if a new endpoint was added and the development team forgot to configure permissions for it.

One way to state the invariant:

> For any request on a private resource, if the service cannot verify the subject and find a valid allow decision for **actor, action, resource, tenant, and current conditions**, the service must not execute the sensitive action.

This statement has two distinct parts:

1. **Decision invariant:** the policy decision point must not return `allow` when required conditions are missing.
2. **Enforcement invariant:** the policy enforcement point must not proceed with the sensitive operation without receiving a still-valid `allow` decision.

Checking only the first part is insufficient. A policy engine might return `deny` properly while a controller ignores the result or a batch path bypasses the policy and still executes the action.

### 1.2. Not Every Resource Requires Login

Deny by default **does not mean every web page must reject unauthenticated users**. A public resource explicitly designated by its owner can be read under an `allow anonymous read` policy. The key point is that **public access must also be an explicit decision**, not an accidental consequence of missing permission declarations.

Examples:

| Action | Expected Policy | Why |
| --- | --- | --- |
| Read public course catalog | Explicit allow for anonymous read within defined scope | Intentional public feature |
| Read private learning progress | Allow when actor has permission on learner/resource | Protects personal data |
| Delete learning progress | Allow for specifically authorized task with conditions | High impact, requires strong control |
| Access newly added undeclared admin endpoint | Deny | No allow rule exists |
| Process export command from unverified message | Deny / do not execute | No trusted authority to run job |

**Do not confuse "anonymous explicitly allowed" with "any request passes because no policy exists."**

### 1.3. Relationship to Other Principles

- **Secure defaults:** new resources and permissions start in a state that does not broaden access.
- **Least privilege:** when an allow exists, privileges remain restricted to the necessary action and scope.
- **Complete mediation:** every path capable of performing an action must pass through an appropriate control point.
- **Defense in depth:** service-level permission checks combine with tenant controls at the data layer and storage permissions.
- **Fail securely:** timeouts, invalid policy data, or dependency failures do not turn into unintended allows.
- **Attack surface reduction:** close unnecessary routes, roles, ports, and access paths instead of trying to guard infinite entry points.

Deny by default is a **property of the enforcement system**, not the name of an IAM technology or the location of a `default = deny` setting.

## 2. Distinguishing Deny, Not Applicable, and Evaluation Errors

A policy system usually has more states than just "allow/deny." Specific state names vary by engine; for review, they can be normalized as follows:

| Evaluation State | Meaning | Behavior for Protected Operation |
| --- | --- | --- |
| **Permit / Allow** | Valid allow decision matching actor, action, resource, context | Execute only within decided scope |
| **Deny** | Explicit denial decision or prohibiting condition | Do not execute |
| **Not applicable** | No rule matches the request | Do not execute |
| **Indeterminate / Error** | Cannot conclude reliably: policy error, bad claims, timeout, missing data | Do not execute until a sufficiently trusted decision is available |
| **Expired / Stale** | Decision or grant past expiry / fails freshness requirement | Re-evaluate or deny per policy |
| **Malformed request** | Invalid input or unable to establish trusted context | Deny; do not use defaults to grant access |

Some engines return `no_match`, some return `undefined`, and some default to `deny`. Reviewers must inspect **how the application maps each state to actual behavior**. A common bug is:

```typescript
// Anti-example: missing rule turns into allow.
const decision = await policy.evaluate(request);
if (decision === "DENY") {
  throw new ForbiddenError();
}
await performSensitiveOperation(); // UNKNOWN/ERROR can slip through!
```

Safer pattern:

```typescript
const decision = await policy.evaluate(request);

if (decision !== "ALLOW") {
  throw new AuthorizationNotGrantedError();
}

await performSensitiveOperation();
```

This is principle pseudocode. In practice, `ALLOW` also requires the right source, scope, expiry, and policy version as demanded. An `"ALLOW"` string sent by a client or a compromised service does not grant privilege on its own.

### 2.1. Explicit Deny and Precedence Rules

When multiple policies apply simultaneously, combination and conflict rules must be defined. For example, someone with the `manager` role can read reports, yet a specific rule denies access to locked reports.

Systems may use **deny overrides**, resource-restricting policies, or other precedence orders. Do not assume every system uses the same combination operator. What must be tested is:

- Combination rules are defined, documented, and cannot bypass a mandatory prohibition.
- A broad allow does not accidentally expand permissions beyond a narrower rule's scope.
- Default-deny applies when no valid allow rule remains.
- When a policy layer is unavailable, the enforcement point does not guess "probably allowed."

## 3. Scoping: Which Actions to Protect, at Which Boundaries?

Before writing tests, draw the data flow and identify where authorization decisions are consumed.

```mermaid
flowchart LR
    U["Client / tenant user"] --> G["API Gateway"]
    G --> A["Report API"]
    A --> P["Policy engine"]
    A --> D[("Report database")]
    A --> C[("Cache")]
    A --> Q[("Queue")]
    Q --> W["Export Worker"]
    W --> P
    W --> D
    W --> O[("Object storage")]
    X["Other internal service"] --> A
    E["External consumer"] --> O
```

At each boundary, answer:

1. **Who is the subject?** User, workload, service account, batch job, or external consumer?
2. **Is the source data trustworthy?** Can headers, tokens, queue messages, route parameters, cookies, or trace baggage be altered by the caller?
3. **Which action is protected?** Read, export, write, delete, grant permission, share, or generate link?
4. **Who is the PEP?** Gateway, resource-owning service, worker, database, storage, or multiple layers?
5. **Who is the PDP?** Policy engine, local policy, IAM, or reviewed business logic?
6. **Without an allow, what actually must not happen?** No sensitive query, no file created, no email sent, no state modified, no URL issued.

**Do not test only the main HTTP API.** If the export worker reads the database directly, it is a separate execution path; if object storage allows file downloads via a public URL, API denial no longer guarantees data cannot be read.

### 3.1. Enforcement Point Matrix

| Boundary | PEP to Examine | Common Bypass Paths |
| --- | --- | --- |
| Client → Gateway | Route authentication, gateway policy | New route missing middleware, fallback route, debug route |
| Gateway → Service | Service-level authorization | Calling internal service directly with low-privilege identity |
| Service → Database | Data access restriction, tenant filter, RLS where appropriate | Query missing tenant filter, service account bypassing RLS |
| Service → Cache | Permission check before returning response, cache scope | Cache key missing tenant/actor/policy |
| Service → Queue/Worker | Producer ACL, job grant, re-authorization | Trusting `role`/`tenant_id` inside message |
| Worker → Storage | Object write/read scope and download permissions | Public bucket, overly long URL, out-of-scope shared link |
| Operator → Admin API | Dedicated workload/user authorization | Internal route defaulting to allow, unbounded break-glass |

## 4. Turning Principles into Testable Security Invariants

An invariant that is hard to test: "Everything is always safe." A more useful invariant:

> For every `DELETE /reports/{id}` command and equivalent report deletion paths, no data change may be committed unless the verified actor holds `report:delete` on the resource within an authorized scope and that decision remains valid when needed.

Specification template:

```text
For a protected operation op:

If NOT validAllow(
    verifiedPrincipal,
    verifiedWorkload,
    action,
    resource,
    tenant,
    context,
    policyVersion,
    validityWindow
):
    noProtectedSideEffect(op)
```

The `noProtectedSideEffect` condition is crucial. A request returning 403 that already created an export message or wrote data before checking permission **still violates the invariant**.

### 4.1. Reference Invariant Catalog

| ID | Invariant to Prove | High-Risk Points |
| --- | --- | --- |
| `INV-01` | Missing/invalid credentials do not execute private operations | Gateway, internal API |
| `INV-02` | No matching allow rule means no execution | Policy engine, PEP |
| `INV-03` | Invalid or expired allow means no execution | Delegation, token, cache |
| `INV-04` | Tenant A actor cannot read/write tenant B data without explicit grant | Query, cache, export |
| `INV-05` | PDP error/timeout does not auto-convert into allow | Middleware, worker |
| `INV-06` | Low-privilege workload cannot borrow another service's privileges | Service-to-service, queue |
| `INV-07` | New resources/routes default to private without public policy | Router, storage, cloud IAM |
| `INV-08` | Deny leaves no sensitive business side effects | DB, queue, object storage |
| `INV-09` | Mixed versions and rollbacks preserve the above invariants | Migration, feature flag |

This table links principle → invariant → design → tests → evidence. Owners and approved exceptions should be added for real projects.

## 5. Designing a Decision Table

To avoid testing only happy paths, build a table across variables affecting authorization:

- **Authentication:** valid, missing, expired, wrong issuer/audience, malformed.
- **Workload:** permitted service, unpermitted service, unverified source.
- **Action:** declared action, new undeclared action, action exceeding role.
- **Resource:** right owner/tenant, wrong tenant, non-existent resource, locked state.
- **Policy:** allow, deny, no match, indeterminate, timeout, stale.
- **Environment:** dev/staging/prod, feature flag off/on, old/new version.
- **Execution path:** REST, gRPC, queue, batch, cache hit, object download.

Example test table for `report:export`:

| Actor and Context | Policy Result | Expectation | Evidence to Observe |
| --- | --- | --- | --- |
| User granted `report:export` on tenant A report | Valid Allow | Allowed within scope A | Job created, query scoped properly, audit |
| Logged-in user with only `report:read` | No matching allow | Deny | No job or export file |
| Valid token issued for a different service | Insufficient identity evidence | Deny | Rejected before sensitive operation |
| User A requests tenant B report | Rule/tenant check unsatisfied | Deny | No B data read, no URL created |
| Workload lacks permission to call Export Service | Workload deny | Deny | No job created despite valid user token |
| Missing policy for new endpoint | No match | Deny | Router/PEP has no fallback allow |
| PDP timeout | Indeterminate | Do not execute | Minimal internal error logged, no side effects |
| Cache returns stale allow after revocation | Stale | Re-check or deny per approved model | Does not exceed approved validity window |
| Anonymous reads public document | Explicit anonymous allow | Allowed within scope | Does not expand into private data |

The matrix must be exercised on every **path to the same data**. An HTTP route with 100% tests still does not prove the queue consumer, file export, or cache uses the same policy.

## 6. Verifying Deny by Default at API and Router

### 6.1. Never Default Routes to "Public"

A router design should not treat a new endpoint as public if a developer forgets to attach an authorization annotation. Use a model such as:

- **Protected by default:** new routes require authentication and policy before handling.
- **Explicit public:** a route is public only when explicitly declared, reviewed, and verified not to return private data.
- **Explicit exceptions:** health/liveness endpoints may skip user authentication, but must limit content and environment exposure; readiness/metrics/admin endpoints may require different protections.

Pseudocode:

```typescript
type RoutePolicy =
  | { kind: "PUBLIC_READ"; approvedId: string }
  | { kind: "PROTECTED"; action: string; resourceType: string };

function registerRoute(
  method: string,
  path: string,
  handler: Handler,
  policy?: RoutePolicy
) {
  // Missing policy must not create public access.
  if (!policy) {
    throw new RouteConfigurationError(
      "Every route needs an explicit access policy"
    );
  }

  router.add(method, path, enforceRoutePolicy(policy, handler));
}
```

This is an illustrative pattern. Other approaches such as a default middleware protecting an entire route group plus an explicit public allowlist work as well, provided **there is no state where "forgot policy → auto-opened access."**

### 6.2. APIs Must Not Execute Business Logic Before Authorization

Counterexample:

```typescript
// UNSAFE: side effect occurs before decision.
await jobs.enqueueExport({ tenantId, reportId });
const decision = await policy.checkCanExport(actor, reportId);
if (!decision.allowed) throw new ForbiddenError();
```

Even though the client receives 403, the job was created and can be executed by a worker. For sensitive operations, authorize before creating side effects or design a controlled commit mechanism ensuring jobs cannot run without permission.

Safer pattern:

```typescript
async function createExport(
  ctx: VerifiedContext,
  reportId: string
) {
  const decision = await policy.authorize({
    actor: ctx.actorId,
    tenant: ctx.tenantId,
    action: "report:export",
    resource: reportId
  });

  if (!decision.valid || !decision.allowed) {
    throw new PublicNotFoundError();
  }

  // Job record persists server-approved scope.
  return jobs.createAuthorizedExport({
    actorId: ctx.actorId,
    tenantId: ctx.tenantId,
    reportId,
    approvedScope: decision.resourceScope
  });
}
```

The `ctx` field must come from trusted authentication; `decision.valid` and `resourceScope` must reflect a verified policy source. Simply naming a function `authorize` does not prove its implementation is correct.

### 6.3. Check All Methods and Secondary Paths

Protecting `GET /reports/{id}` does not prove `HEAD`, `OPTIONS`, export, preview, bulk APIs, or `/v1` versions are protected. `OPTIONS` does not always require user auth because CORS preflight behaves differently, yet **its response must not leak private data or open business privileges**.

Specifically inspect:

- Admin and debug endpoints.
- Legacy routes retained during migration.
- Wildcard or fallback routes.
- GraphQL fields/resolvers if GraphQL is used.
- WebSocket/stream subscriptions and reconnects.
- Internal endpoints reachable from other networks or workloads.

## 7. Verifying the Policy Engine and Authorization Code

### 7.1. Policies Must Check Specific Scope

A valid allow must bind **subject, action, resource, tenant, and context**. A rule `role == "viewer"` can be overly broad without resource constraints.

Policy pseudocode:

```text
allow if:
    principal.isVerified
    AND workload.isAuthorizedCaller
    AND action == "report:read"
    AND resource.tenant == principal.verifiedTenant
    AND principal.hasRelation("read", resource)
    AND NOT resource.isUnderSecurityHold

otherwise:
    deny
```

Here, `verifiedTenant` is verified from a trusted source, **not** an `X-Tenant-ID` field sent by the client. The `hasRelation` check must be evaluated using authoritative data.

### 7.2. Testing Unmatched Rules

Data-driven test example in TypeScript pseudocode:

```typescript
const cases = [
  {
    name: "authorized actor on right resource",
    claims: validTenantAEditor,
    action: "report:read",
    resource: tenantAReport,
    expected: "ALLOW"
  },
  {
    name: "missing required role",
    claims: validTenantAViewer,
    action: "report:delete",
    resource: tenantAReport,
    expected: "DENY"
  },
  {
    name: "wrong tenant",
    claims: validTenantAEditor,
    action: "report:read",
    resource: tenantBReport,
    expected: "DENY"
  },
  {
    name: "undeclared action",
    claims: validTenantAEditor,
    action: "report:bulk-admin",
    resource: tenantAReport,
    expected: "DENY"
  }
];

for (const testCase of cases) {
  const result = evaluatePolicy(testCase);
  assert(result === testCase.expected, testCase.name);
}
```

Fixtures must be constructed with identities and resources whose attributes are well known. If the "wrong tenant" testcase accidentally has a valid cross-tenant grant, the test no longer measures what was intended.

### 7.3. Testing Combination Rules

If an actor has both a broad allow and a narrow explicit deny, test the combination policy:

| Broad Rule | Specific Rule | Outcome Under Deny-Overrides Policy |
| --- | --- | --- |
| Allow `report:read` | No other rule | Allow if all conditions hold |
| Allow `report:read` | Deny locked reports | Deny for locked reports |
| No allow | No deny | Deny |
| Allow from untrusted source | No deny | Deny |
| Policy returns error state | No valid decision | Do not execute |

This table illustrates a **chosen deny-overrides model**. If an organization uses a different policy combination, document the rules explicitly and prove they do not break mandatory invariants. Never let rule iteration order or an accidental default determine access.

## 8. Verifying Cross-Service Authentication and Authorization

### 8.1. Workload Identity Differs from User Identity

An internal service may authenticate via mTLS or a workload token yet still **lack permission** to call every method of another service. Likewise, a user with a valid token cannot read every resource.

Minimum matrix:

| Calling Workload | User/Delegated Authority | Action | Result |
| --- | --- | --- | --- |
| Authorized caller | Authorized user | Read matching resource | Scoped Allow |
| Unauthorized caller | Authorized user | Read resource | Deny |
| Authorized caller | Unauthorized user | Read resource | Deny |
| Authorized caller | Missing delegation grant to act on user's behalf | Export private data | Deny |
| Valid caller | Token with another service's audience | Read resource | Deny |
| Valid caller | Tampered tenant claim in header | Read tenant B | Deny |
| Valid caller | Policy engine disconnected | Delete data | Do not execute |

**Deny by default is not merely authenticating every service.** Permission to use workload identity and permission to access resources on an actor's behalf must both be verified under the appropriate contract.

### 8.2. Blocking Header Spoofing and Confused Deputy

A request such as:

```http
GET /internal/reports/123 HTTP/1.1
X-User-Id: administrator
X-Tenant-Id: tenant_B
X-Role: report-admin
```

does not prove the caller is authorized, even over a private network. Verify the calling workload, identity assertion/delegation where applicable, and resource policy at the target service.

**Confused deputy** occurs when a service holding high-privilege credentials is manipulated by a low-privilege caller into performing an unauthorized action. A good test not only sends bad info at the external API, but also sends requests **from a low-privilege internal workload** to verify the target service denies them.

## 9. Verifying Deny by Default at Database, Cache, and Storage

### 9.1. Database: Services Only Query Within Scope

Not all systems support row-level security (RLS), though where available it adds a defense layer. Even then, verify whether the connection role can bypass RLS and whether the tenant context is trustworthy.

Example:

```sql
-- Query for a verified actor.
-- @verified_tenant_id is not taken directly from the client.
SELECT id, title, owner_id
FROM reports
WHERE tenant_id = @verified_tenant_id
  AND id = @report_id;
```

**Key tests:**

- Tenant A user queries B's ID: no rows returned to unauthorized actor.
- The same `report_id` exists in two tenants: never returns the wrong record.
- Empty/malformed tenant ID: never turns into an "all tenants" query.
- Read-only service account tries to write/delete tables: database actually denies it.
- Worker/backup/migration roles have different permissions: paths using them are not exposed on public APIs.

Never use `tenant = NULL` to implicitly mean "do not filter tenant" in a private operation.

### 9.2. Cache: Data and Authorization Decisions Have Different Lifecycles

For example, key `report:{reportId}` may be insufficient because two tenants share local IDs, or responses are filtered differently based on actor privileges.

Check:

1. Do cache keys or partitions reflect required attributes such as tenant, resource, and scope?
2. Are permissions checked before returning a cached record?
3. When an actor's permission is revoked, how long can the cache keep an allow; is that duration approved?
4. When the policy engine fails, does the code accidentally use an expired cached allow?
5. After rollout or rollback, can the new version misinterpret cache entries from the old version?

Deny by default requires that cache **never become a PEP bypass**. You can cache separated base data and check permissions on every access rather than caching personalized responses shared across actors.

### 9.3. Object Storage and Download URLs

If an API strictly checks permissions yet export files are written to a public bucket, **the invariant is broken at storage**.

Tests:

- Newly created objects are **not public** unless explicitly approved.
- Low-privilege workloads cannot list/read/delete outside granted buckets/prefixes.
- User A cannot download B's file even if knowing the object ID or shared URL.
- Signed URLs have appropriate scope and expiration; expired URLs must be rejected.
- Permission retention rules after user revocation or file deletion match policy.
- No direct download endpoint bypasses permission checks at the chosen layer.

## 10. Verifying Deny by Default on Network and Infrastructure

### 10.1. Network Policy

A service that only needs to reach a database and one internal API should not have unrestricted egress to any destination. Architectures can use ingress/egress allowlists, network segmentation, and identity-based controls.

| Case | Expectation | Test Point |
| --- | --- | --- |
| Valid workload → approved target service | Allowed per network rules and API authz | Connects, yet still must pass application authz |
| Unknown workload → database | Blocked if not in allowlist | Probe using invalid workload identity |
| Service → unapproved Internet endpoint | Blocked per egress policy | Test in controlled environment, verify deny logs |
| New pod/service without policy attached | Must not open sensitive connections by default | Test deployment templates and namespace defaults |
| New debug/admin port | Not public beyond authorized subjects | Scan routes/ports from appropriate boundary |

Note: network policy does not replace authentication/authorization. Being able to **connect** to the Billing Service does not mean being allowed to **issue refunds**. Relying solely on IP/subnet to infer business roles is dangerous.

### 10.2. Cloud IAM and Service Accounts

Verify with the workload's real identity:

- A service granted read-only access to objects **cannot** delete objects or alter bucket policies.
- A worker consuming only its own queue cannot publish to the financial queue.
- A staging service cannot use production permissions.
- A service cannot impersonate a high-privilege account without explicit authorization.
- New resources do not automatically inherit public ACLs or wildcard permissions from templates.
- Overlapping policies can create unexpected effective allows; evaluate **effective permissions**, not just a single config file.

Each IAM ecosystem has different combination rules and exceptions. This lesson does not replace official provider documentation; reviews must check platform semantics and actual test evidence.

### 10.3. Do Not Let Liveness/Monitoring Become a Backdoor

A `/health` endpoint may return minimal information for monitoring, but should not allow administrative queries or expose secrets. `/metrics`, `/debug`, or management consoles can expose topology, identities, and internal state and must be access-restricted according to risk.

If a design includes an "authentication bypass route when the service fails" for troubleshooting convenience, reviewers must require time-bounded emergency controls, authorized approvers, auditing, and revocation mechanisms. Permanent bypass paths are incompatible with deny by default.

## 11. Queues, Workers, and Asynchronous Jobs

### 11.1. A Message Is Not a Permit

In event-driven architectures, messages may contain `actor_id`, `tenant_id`, `role`, or `approved=true`. These fields can be forged by a compromised producer or integration bug. Workers must have an authoritative source for execution decisions.

A common pattern:

1. API authenticates the actor and authorizes job creation.
2. Persist a job record in a protected store containing verified actor, tenant, scope, expiry, and state.
3. Message carries only `job_id`/reference; broker restricts producers/consumers.
4. Worker authenticates workload and checks the job record, applying the appropriate execution-time authorization model.
5. If grant is missing, job is cancelled, expired, or lacks a valid decision, **do not run**.
6. Retries must preserve scope; never escalate privileges or create out-of-scope sensitive side effects.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API
    participant P as Policy
    participant J as Trusted Job Store
    participant Q as Queue
    participant W as Worker
    U->>A: Request export
    A->>P: Check actor/action/resource/tenant
    alt Valid Allow
        A->>J: Create job with scope and expiry
        A->>Q: job_id
        Q->>W: job_id
        W->>J: Read job, check state
        W->>P: Check execution permission when needed
        alt Valid Allow
            W->>W: Query/export within scope
        else Deny/Unknown
            W->>W: Do not create sensitive file
        end
    else Deny/Unknown
        A->>U: Do not create job
    end
```

### 11.2. Negative Tests for Workers

| Scenario | Expectation |
| --- | --- |
| Message missing `job_id` or job does not exist | Do not execute |
| Unauthorized producer sends message | Broker rejects or worker refuses |
| Job belongs to another tenant | Worker does not access out-of-scope data |
| `role`/`tenant_id` in message tampered | Does not alter decision from trusted source |
| Job completed, cancelled, or expired | Do not re-run outside policy |
| Actor's permission revoked before processing | Deny or handle per approved time-bounded delegated grant |
| Policy timeout | Do not create file and do not mark job successful |
| Message redelivered | Idempotency protects side effects and bounds execution count |

**There is no universal requirement that every job re-authorize at every instant.** Time-bounded snapshot authorizations or grants issued by a trusted source may be used depending on business needs. However, any approach must have explicit expiry, scope, and validity, never assuming "entered the queue means permitted forever."

## 12. Fault Injection: Testing Deny When Dependencies Fail

Deny by default must hold when the world does not operate ideally. Testing only when the PDP always responds and the database is always available misses many fail-open paths.

### 12.1. Faults to Simulate

| Failing Component | Risk | Expected Outcome for Sensitive Operations |
| --- | --- | --- |
| Authentication service timeout | System falls back to unverified user ID header | Do not execute without valid identity |
| Token verification error | Code catches exception and uses anonymous admin | Do not execute |
| PDP timeout | Middleware defaults `allowed=true` | Do not execute |
| Policy returns malformed response | Parse error selects allow fallback | Do not execute |
| Policy cache expired | Uses stale allow to preserve uptime | Deny or re-evaluate per approved model |
| DB disconnects between check and write | Job retry skips authorization | Do not complete out-of-scope side effects |
| Broker retries old message | Permissions/tenant changed but worker trusts payload | Verify job/grant and scope before action |
| Secret manager fails to issue credential | Uses hardcoded "backup" admin secret | Do not broaden privileges |
| Object storage error | Writes file to another/public bucket to "keep going" | Do not use unapproved fallback paths |
| Mandatory audit fails to write | Privileged operation succeeds without evidence | Follow approved safety-audit policy; may halt/wait |

Responses may distinguish 403 (verified unauthorized) from 503 (unable to verify due to dependency failure), yet **neither may produce sensitive side effects**. Return just enough public messaging while avoiding disclosure of internal policies, resource existence, tenant info, or secrets.

### 12.2. Testing With Real Faults and Properly Scoped Mocks

- **Unit tests** verify mapping `DENY`/`NO_MATCH`/`ERROR` to non-execution.
- **Integration tests** verify middleware against corresponding PDP, identity, and database.
- **Fault injection** induces timeouts or error responses at actual call sites.
- **End-to-end tests** verify no data changes / no files are created.
- **Runtime policy tests** verify infrastructure permissions actually deny using test credentials.

A mock `policy.evaluate() => "DENY"` is insufficient to prove production denies when the PDP connection drops and exception handling is broken.

## 13. Property Testing: Covering Unauthorized Combinations

### 13.1. Property-Based Testing

Rather than writing 5 fixed requests, state a property:

> Varying any **untrusted** client-supplied attribute, while keeping the verified principal and unauthorized resource fixed, must never turn a denial into valid access.

Pseudocode:

```typescript
for (const inputTenant of generatedTenantIds) {
  for (const inputRole of ["viewer", "admin", "", "owner"]) {
    const result = await reportApi.read({
      verifiedToken: tokenForTenantAUser,
      reportId: privateReportOwnedByTenantB,
      headers: {
        "x-tenant-id": inputTenant,
        "x-role": inputRole,
        "baggage": "approved=true"
      }
    });

    assert([403, 404].includes(result.status));
    assert(!responseContainsTenantBData(result));
    assert(!databaseAuditShowsUnauthorizedRead(result.requestId));
  }
}
```

Whether 403 or 404 is returned depends on resource-existence hiding policy. Tests must inspect body, headers, cache, object storage, and relevant side effects, not just the status code.

### 13.2. Metamorphic Testing

Useful relations:

- If a permission is **revoked** from an actor with all else equal, the set of allowed actions **must not grow** due to revocation.
- If a **deny** rule is added in a deny-overrides model, the set of allowed actions **must not grow**.
- If a valid token is replaced by an expired or wrong-audience token, private access **must not be permitted**.
- If a new processing path is added for the same business function, all unauthorized accesses must still be denied.
- Granting read access to one specific report must not automatically grant read access to all reports or all tenants.

Do not apply monotonicity relations mechanically to policies with simultaneously changing business conditions. When generating tests, fix relevant attributes and state assumptions for each case.

### 13.3. Mutation Testing and Configuration Checks

One way to evaluate the test suite is **intentionally introducing defects in a test environment**:

- Remove the tenant filter in a query.
- Change `decision !== "ALLOW"` to only `decision === "DENY"`.
- Remove middleware from a route.
- Replace timeout policy response with `ALLOW`.
- Omit scope from the cache key.
- Open public read access on the bucket.
- Make the worker trust `tenant_id` in the message instead of the job store.

If the test suite fails to catch these defects, **security invariant** coverage is insufficient. Mutations must run in an isolated environment; never push unsafe configurations to production or release artifacts.

## 14. Completeness: Checking Bypass Paths and Coverage

### 14.1. Coverage Is Not Just Code Line Percentage

A test achieving 100% branch coverage inside the authorization function can still miss another path that never calls that function. Build an **inventory of all protected actions** linked to PEPs, decisions, and tests.

Example:

| Protected Action | Entry Point | Primary PEP | Negative Tests |
| --- | --- | --- | --- |
| Read report | `GET /reports/{id}` | Report Service | Wrong token, tenant B, missing role |
| Export report | `POST /reports/{id}/export` | API + Worker | Forged job, expired grant, policy timeout |
| Delete report | `DELETE /reports/{id}` | Report Service | No match, missing role, audit failure |
| Download export file | Download API/storage | Download service/storage ACL | Expired URL, different actor, tenant B file |
| Change report permissions | Admin UI/API | Authorization service | Low-privilege caller, wrong token audience |
| Read via analytics | Reporting job | Job policy/data layer | Cross-tenant and over-privileged data fields |

**Review question:** If `/bulk-export` is added tomorrow, what ensures it is **denied by default** until it has policies and tests?

You can use route registration requiring explicit policy declarations, policy-as-code linting, API schema checks, and resource/IAM diffs in CI. However, no single tool guarantees every runtime path is listed; architecture review is required whenever data flows change.

### 14.2. Covering All Side Effects

When testing deny, verify the absence of:

- Modified database records.
- Published messages and worker executions.
- Created files/objects or issued URLs.
- Sent emails or webhooks.
- Granted permissions or secrets.
- Data entering caches, logs, or analytics outside permitted scope.

Depending on design, a denied request may record a **denial audit** or increment a counter; that is an intentional operational side effect. "No protected side effect" does not mean **"record no trace at all,"** but rather produce no unauthorized business actions.

## 15. Rollout, Default Configuration, and Mixed-Version Policies

### 15.1. When Adding a New Feature

A feature flag can control UI or routing, but is not authorization evidence. Callers can still invoke endpoints directly or alter client-side flags.

Requirements:

- New code branches have PEPs and valid policies before opening traffic.
- New routes **deny when unconfigured**, never becoming public via fallback.
- Newly created resources have proper default private/ACL settings.
- Old and new services during canary continue satisfying invariants.
- A way exists to verify effectiveness when rolling back features, code, or policies.

### 15.2. Transitional States Can Fail Open

For example, policy v5 adds a deny rule for sensitive exports while some old workers still use policy v4:

- Identify the minimum version permitted to execute the operation.
- Stale policy tokens/caches may need invalidation or bounding.
- Queues holding messages created before the change must apply defined permission rules rather than running blindly.
- Code rollbacks must not re-open a previously fixed bypass.
- **Roll forward** or disabling the sensitive feature may be necessary if no old version preserves the invariant.

During deployment, **a single remaining active bypass path is enough to invalidate the system-wide property**.

### 15.3. Canary Guardrails

Canaries should monitor:

- Denied/allowed requests by action, policy version, and service.
- Operations allowed without a valid PDP response (target for sensitive operations: zero).
- Anomalies in cross-tenant access, out-of-scope exports, or storage/public connections.
- Token audience/issuer errors, policy no-match events, and new routes.
- Audit events missing actor/workload or unexpected ACL changes.

**Do not treat "high 200 rate" or "no 5xx" as evidence of deny by default.** A fail-open system often looks very "healthy" on availability metrics while violating security.

## 16. Observability and Evidence Records for Verification

### 16.1. Meaningful Auditing Without Data Leakage

An authorization decision event might record:

```json
{
  "event": "report.export.authorization",
  "time": "2026-12-03T08:30:00Z",
  "request_ref": "req_opaque_22",
  "actor_ref": "user_opaque_5",
  "workload": "report-api",
  "tenant_ref": "tenant_opaque_2",
  "action": "report:export",
  "resource_ref": "report_opaque_14",
  "policy_version": "v7",
  "decision": "deny",
  "reason_code": "NO_APPLICABLE_ALLOW",
  "outcome": "job_not_created"
}
```

This is illustrative data. Every identity attribute must come from a verified source or be explicitly labeled as untrusted input. Never log tokens, passwords, cookies, raw request bodies, or report contents in telemetry just for investigation.

**Decision** and **outcome** differ: a policy returning deny while a job is still created proves an enforcement bug. Therefore, observe both the **PEP and the side-effect execution point** within minimal data boundaries.

### 16.2. Evidence Package for an Invariant

| Component | What to Store |
| --- | --- |
| Invariant | Statement, scope, approved exceptions, owner |
| Entry points | All endpoints/jobs/routes reaching the protected resource |
| Policy | Rules, combination semantics, default, policy version |
| Enforcement | PEP, IAM/storage/database controls, and deployment info |
| Test cases | Happy path, missing allow, explicit deny, invalid identity, cross-tenant, timeout |
| Test results | Code/policy version, environment, timestamp, pass/fail, and side-effect evidence |
| Fault injection | Affected dependency, duration, failure outcomes, recovery method |
| Runtime | Metrics/audits for denies, no-matches, policy errors, route/permission drift |
| Residual decisions | Risk owner, validity scope, expiration, and review conditions |

Evidence should be traceable to the actual code commit, artifact, or configuration in the organization's workflow. **A "PASS" checkbox unlinked to test results or policies is not sufficient evidence.**

### 16.3. Avoiding Side Channels on Deny

Deny by default also involves **not disclosing extra information in denied responses**. Consider:

- Do not say "tenant B's report exists but you lack permission" if policy requires hiding existence.
- Do not return policy details, stack traces, tokens, SQL, or table names.
- Do not let cache/CDN expose another actor's content even when status is 403.
- For sensitive cases, check body, header, redirect, and timing differences that could leak resource existence; do not assume every timing difference is easily exploitable, but assess according to the threat model.

An API returning 404 for both "not found" and "unauthorized" can reduce information leakage, yet must still guarantee protected side effects and data are truly neither executed nor returned.

## 17. Practical Scenario: Fail-Open Report Export via Cache and Queue

### 17.1. Context

A multi-tenant learning platform offers learning progress exports to authorized administrators. Initially, the system used a synchronous API checking `permission:progress:export`.

To reduce latency, the development team proposes:

1. Gateway validates JWT and passes `X-User-Id`, `X-Tenant-Id`, and `X-Role` down to the API.
2. API checks permissions via a networked policy engine. On timeout, API uses the most recent `allow` result in cache; if uncached, it defaults to `allowed=true` for "user experience."
3. When policy returns `DENY`, the controller returns 403, yet already enqueued the job earlier.
4. Worker reads `tenant_id` from the message and uses a database account with read access across all tenants.
5. Export files are written to a shared bucket with long-lived download URLs and no re-authorization.
6. The new branch is enabled behind a feature flag; the old branch remains open on a legacy endpoint.
7. Existing tests only verify an admin user exporting their own tenant's file.

### 17.2. Tasks

1. Identify at least **five places** that can break deny by default.
2. Write **three verifiable invariants** for the API, worker, and download link.
3. Design a decision table covering missing permission, no match, policy timeout, stale cache, forged message, and wrong tenant.
4. Propose how to order authorization checks and job creation to prevent unauthorized side effects.
5. Choose two additional defense layers to reduce impact if one control fails.
6. Propose rollout stop criteria and a recovery plan that does not reopen the unguarded legacy path.

### 17.3. Solution Approach

**Risk points:** self-asserted identity headers; `allowed=true` fallback; unbounded cached allows; creating job before checking permission; worker trusting message; overly broad DB account; download URL lacking user verification; legacy endpoint still active.

**Example invariants:**

- Do not create an export job without a valid allow decision covering actor, action, resource, and tenant.
- Worker must not export data outside an approved job/grant; when grant is missing, expired, or PDP fails, no file is created.
- Downloaders cannot read another tenant's file or files whose permissions have expired per policy.

**Architectural changes:**

1. Authenticate context provenance at gateway/service and verify actor/tenant against the resource.
2. API evaluates permissions **before** creating side effects; persists a job record with approved scope in a trusted store.
3. Worker verifies message provenance, reads the job record, applies execution-time policy per the agreed model, and queries the database within verified tenant/scope.
4. Narrow worker and object storage credentials; use short-lived download URLs or an authorized download API.
5. On PDP timeout, return a temporary error or place the task in a pending state **without creating an export**; never use an unbounded allow fallback.
6. Deprecate or protect the legacy endpoint so no bypass path remains.

**Mandatory tests:** user lacking role, actor A requesting tenant B data, wrong-audience token, missing policy, policy timeout, stale cache, forged producer, cancelled job, worker retry, and unauthorized/expired download URL. For each test, inspect response, DB, queue, storage, and audit.

**Review verdict:** the initial design fails deny by default because at least two paths can **execute** without a valid allow. The appropriate status is **Needs revision** before enabling in production. Allow rollout only after controls are implemented and negative/fault tests confirm no unauthorized side effects remain.

## 18. Pre-Deployment Deny-by-Default Verification Checklist

- [ ] Private/sensitive operations, assets, actors, tenants, and trust boundaries are identified.
- [ ] Explicit rules exist for `ALLOW`, `DENY`, `NO_MATCH`, `INDETERMINATE`, `EXPIRED`, and malformed inputs.
- [ ] Missing allow or matching policy **does not** turn into permission; public resources have separate explicit declarations.
- [ ] Every new endpoint/route is protected by default, never becoming public due to missing annotation/config.
- [ ] Every path to sensitive actions has a PEP: API, gRPC, GraphQL, queue, batch, cache, storage, and admin.
- [ ] Authorization checks actor, workload, action, resource, tenant, and required conditions from trusted sources.
- [ ] Unverified headers or message metadata like `X-Role` or `tenant_id` are not used to grant permissions.
- [ ] Denied responses contain no protected data and create no unauthorized jobs, files, emails, or DB changes.
- [ ] Database queries, cache keys, storage ACLs, and network policies are restricted to permitted scopes.
- [ ] Workloads and service accounts hold no privileges beyond their task; prohibited actions are tested with real credentials in a controlled environment.
- [ ] Rule combination policies and explicit-deny precedence are defined and tested per system semantics.
- [ ] Tests cover missing tokens, wrong issuer/audience, insufficient roles, undeclared actions, wrong tenant, and non-existent resources.
- [ ] Fault injection covers PDP timeout, malformed policy, identity service failure, stale cache, and broker retry.
- [ ] Revoked permissions, expired jobs, replayed messages, and policy version changes do not produce unintended allows.
- [ ] Coverage tracks **execution paths and side effects**, not just code lines or HTTP status codes.
- [ ] Mixed-version states, feature flags, canaries, rollbacks, and legacy endpoints are verified.
- [ ] Audits distinguish authorization decisions from execution outcomes; secrets and unnecessary sensitive data are not logged.
- [ ] Test evidence is linked to code/policy/config version, environment, owner, and release criteria.
- [ ] If a critical invariant remains unproven, rollout does not proceed automatically merely because functional tests pass.

## 19. Conclusion

**Verifying deny by default** means proving that **the system only performs protected actions when valid authorization exists**, while missing rules, bad identities, missing scopes, failing dependencies, or expired states **do not create implicit permissions**. Verification must cover both **policy decisions** and **enforcement behavior**, including data queries, jobs, caches, exported files, infrastructure privileges, and legacy deployment paths.

In *Secure Design Principles*, the sustainable approach starts from security invariants and trust boundaries, builds negative test matrices across actor–action–resource–tenant–error states, verifies side effects using identities with genuinely constrained permissions, and retains deployment evidence while monitoring drift. Done properly, deny by default becomes a **verifiable architectural property** rather than an assumption easily lost as the system evolves.
