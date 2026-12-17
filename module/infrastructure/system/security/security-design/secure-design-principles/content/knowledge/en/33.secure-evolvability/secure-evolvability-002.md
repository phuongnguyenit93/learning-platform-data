# Changing Systems Without Breaking Security Invariants

## Learning Objectives

After this lesson, learners will be able to:

- Explain what a **security invariant** is and why a system may change technologies, structures, and processes while still having to uphold core security properties.
- Translate **least privilege, fail-safe defaults, defense in depth, trust boundaries, and fail-secure error handling** into verifiable conditions.
- Identify changes prone to breaking invariants: splitting services, swapping auth libraries, altering schemas, adding caches, introducing async jobs, updating policies, rolling out feature flags, or migrating data across tenants.
- Design **migrations, tests, rollouts, observability, rollbacks, and release decisions** so no window opens where the system accepts policy-violating behavior.
- Analyze an architectural change case, build a risk matrix, and establish evidence-based acceptance criteria rather than relying solely on successful builds or passing business flows.

**Module context:** This topic belongs to the *Secure evolvability* chapter of the *Secure Design Principles* module. The module focuses on applying secure design principles, identifying trust boundaries, reducing attack surfaces, and evaluating architectural decisions before implementation. Secure evolvability means **the system is allowed to change how it works, while committed security guarantees are not lost along the way**.

## 1. What Is a Security Invariant?

### 1.1. Invariants Describe What Must Always Be True

A **security invariant** is a security property or constraint that a system must preserve across all states and actions within a defined scope. It must hold across software versions, infrastructure components, integration mechanisms, and transition phases.

Example:

> A user belonging to tenant A cannot read or modify tenant B's data without valid delegation, regardless of whether the request travels through a new API, legacy service, cache, worker, or batch pipeline.

Here, the invariant is **no unauthorized cross-tenant access**. The implementation may evolve: the first version uses tenant-filtered SQL queries, the next uses a separate service with a policy engine, and later adds row-level security. The invariant must remain true.

Another example:

> When authorization for a sensitive operation cannot be verified, the system must not automatically allow that operation.

This is a concrete expression of **fail securely**. For operations requiring no authorization, different rules may apply; define the scope explicitly rather than claiming every request must be denied on any error.

### 1.2. Invariants, Requirements, Mechanisms, and Tests Differ

| Concept | Example | Role |
| --- | --- | --- |
| **Invariant** | Never return another tenant's data to an unauthorized principal | Security outcome that must always hold |
| **Security requirement** | The API must verify the authenticated tenant and resource permission before reading data | Design condition derived from the invariant |
| **Mechanism** | Policy engine, query tenant filters, RLS, identity propagation | Implementation used to enforce the requirement |
| **Test** | Tenant A account attempts to read/modify tenant B resources across all endpoints | Evidence that a tested set of behaviors complies |
| **Monitoring signal** | `authz.denied`, cross-tenant access anomalies, policy engine errors | Operational evidence and risk alerting |

Avoid phrasing invariants in technology-dependent terms, such as "Every request passes through Library X." Library X can be legitimately replaced. The property to protect is "Every operation in scope is authorized properly using a trusted identity source."

### 1.3. A Good Invariant Is Verifiable

An invariant should specify clearly:

1. **Object:** which assets, data, or operations are protected.
2. **Subject:** which users, service accounts, jobs, administrators, or third parties perform the action.
3. **Scope and exceptions:** which environments, resource types, public operations, or special privileges apply.
4. **Condition:** when an action is permitted and what must happen if information is missing.
5. **Evidence:** which tests, code checks, policies, logs, or configurations prove compliance.

For instance, a vague statement like "Never leak data" is harder to evaluate than "The invoice export API returns only records belonging to the verified tenant, containing authorized fields; full account numbers never appear in responses, logs, or traces."

## 2. Typical Security Invariants

Below is a sample catalog. Each system must tailor scopes to its threat model and business requirements rather than copying it verbatim as a universal policy.

| ID | Invariant | Consequence If Broken | Minimum Evidence |
| --- | --- | --- | --- |
| **INV-01** | Protected operations succeed only after valid authentication and authorization | Unauthorized access | Tests with missing/expired tokens, insufficient roles, policy failures |
| **INV-02** | No unauthorized cross-tenant access across any read/write path | Exposure or modification of other customers' data | Tenant isolation tests across API, cache, job, export, search |
| **INV-03** | Effective permissions never exceed what the principal and task require | Privilege escalation | Token/service account permission reviews, out-of-scope action tests |
| **INV-04** | Secrets never appear in responses, logs, traces, or improper data exports | Token, key, or session exposure | Canary tests, telemetry inspections, secret handling configs |
| **INV-05** | When policy or authorization components lack a trusted decision, sensitive actions do not default to `allow` | Security bypass on failure | Fault injection for timeouts, cache invalidation, dropped connections |
| **INV-06** | Changes to critical permissions/rules are traceable with trustworthy evidence | Loss of forensic investigation capability | Audit events, mutation tests verifying proper log storage/access |
| **INV-07** | All inputs crossing a trust boundary are validated per policy before driving security decisions | Context spoofing | Tests with client-controlled headers, messages, metadata |
| **INV-08** | Integrity of deployed configs and code is protected by a defined process | Running wrong policies or tampered artifacts | Artifact provenance, config reviews, deployment checks |
| **INV-09** | High-impact operations execute within defined limits, approvals, and safety conditions | Destructive or abusive actions | Operation limits, authorization, confirmation, and rollback tests |

Avoid turning the catalog into slogans. For each row, identify **the owner, responsible system, potential failure modes, and enforcement locations**.

## 3. Expressing Invariants as Security Contracts

### 3.1. Logical Formulation

Suppose `r` is a private-resource read request, `actor(r)` is the authenticated principal, and `resource(r)` is the target resource.

An invariant can be expressed as:

```text
For every private-resource read request r:

allow(r) =>
    authenticated(actor(r))
    AND authorized(actor(r), "read", resource(r))
    AND tenantScopeVerified(actor(r), resource(r))
    AND policyDecisionIsValid(r)
```

This states **necessary conditions** for permitting access, not a formula guaranteeing that satisfying these four conditions always yields allow. A system may impose extra constraints: object state, data classification, geographic restrictions, validity periods, anti-fraud rules, or approval requirements.

Another invariant regarding secrets:

```text
For each secret s and public response or telemetry export e:
    if not explicitly authorizedToReceive(e.destination, s):
        containsSecret(e, s) == false
```

This statement must be concretized across specific data paths and sensitivity levels. Testing a single token format or endpoint does not prove full coverage.

### 3.2. Business Contracts and Security Contracts Must Coexist

An API may preserve the business contract "Return invoice by ID" across versions, while the security contract further requires:

- Identity and tenant used for authorization come from server-verified context.
- Reading another tenant's resource is forbidden even if a valid ID is known.
- Returned fields are restricted by permission and purpose.
- Caches never serve content belonging to another session or tenant.
- Error branches never disclose additional protected information.

If you only compare output JSON schemas or "200 OK" test suites, you may miss an API that still functions properly while no longer being secure.

### 3.3. Invariant-to-Enforcement Matrix

| Invariant | Primary Enforcement Point | Additional Controls | Testing or Detection |
| --- | --- | --- | --- |
| Tenant isolation | Service data access/policy layer | RLS where appropriate, cache partitioning | Negative tests, cross-tenant query checks |
| Fail-secure on error | Authorization middleware/policy engine | Timeouts, safe circuit breakers | Fault injection and integration tests |
| No secret leakage | SDK/app responses and telemetry schemas | Collector redaction, log RBAC | Canaries and export scans |
| Least privilege | IAM, workload identity | Role reviews, token audience scoping | Out-of-scope action tests |
| Change control | Build/deploy policies | Reviews, approvals, artifact integrity | Pre/post-deploy configuration checks |

Each invariant should have **multiple protective layers where appropriate**, while clearly designating where the final decision is made. Multiple layers only help if they do not share the same flawed assumption.

## 4. How Can Changes Break Invariants?

Change is not just editing code. Upgrading an SDK, tweaking proxy configs, adding a sidecar, altering cache keys, opening an admin endpoint, or moving a job to a queue all alter data paths and trust assumptions.

### 4.1. Common Risk-Inducing Changes

| Change Type | Typical Risk | Invariants Most Affected |
| --- | --- | --- |
| Splitting a monolith into microservices | New service trusts `user_id`/`tenant_id` headers from clients or unauthenticated internal calls | INV-01, INV-02, INV-07 |
| Adding a distributed cache | Cache key omits tenant, role, or data scope | INV-02, INV-03 |
| Replacing IAM / JWT library | Skips checking audience, issuer, algorithm, or expiration | INV-01 |
| Changing database schema | Tenant column allows nulls; new queries omit tenant filters | INV-02 |
| Adding workers/queues | Worker treats spoofed messages as already authorized | INV-01, INV-07 |
| Moving to a new API gateway | Internal routes bypass auth middleware; proxy exposes admin routes | INV-01, INV-03 |
| Adding observability/analytics | Logs tokens, cookies, or record contents into logs and traces | INV-04 |
| Changing retry/timeout logic | Policy errors become default allow results | INV-05 |
| Adding feature flags | Enables new branches missing authz checks, creates indefinite exceptions | INV-01, INV-02 |
| Migrating data stores or vendors | Overly privileged migration accounts, lost audit trails, or policy-violating data sharing | INV-03, INV-04, INV-06 |

**No change is "purely technical" if it touches data paths or security decision points.** A refactor can reorder permission checks so that a check that used to run before data retrieval now executes after loading sensitive data into cache.

### 4.2. Risks from Parallel Paths

During transitions, systems often maintain multiple processing paths:

```mermaid
flowchart LR
    U["Client"] --> G["Gateway"]
    G -->|Legacy route| O["Monolith API"]
    G -->|New route| N["New Service"]
    O --> P["Policy/Identity"]
    N --> P
    O --> D[("Shared Data")]
    N --> D
    N --> C[("New Cache")]
```

Even if `New Service` enforces sound policies, invariants can still be broken through a still-public legacy route or an unpartitioned `New Cache`. When a migration leaves two systems running side-by-side, verify **the union of all callable paths**, not just the intended new path.

### 4.3. Risks from Transient States

During rolling deployments, the following states can appear:

- Service A on the new version, service B on the old version.
- New schema with old code, or new code with old schema.
- New policy version while permission cache still holds old decisions.
- Sessions and tokens issued before permissions were revoked.
- Old messages retried after schema or permission changes.

A design that is correct in the end state can still be **unsafe during a 10-minute rollout window**. Therefore, verify invariants across all transient states permitted during deployment.

## 5. Invariant-Driven Change Analysis Process

### 5.1. Step 1: Document the Goal and Scope of Change

For example, a request: "Extract invoice export to `Billing Export Service` for scalability." Document:

- Affected endpoints, messages, databases, caches, and services.
- Calling actors: tenant users, support staff, service accounts, schedulers.
- Input/output data catalog and sensitive fields.
- Before/after states and possible transient migration states.
- Rollout toggle plan and tenant blast radius.

A change without a data-flow map easily misses new trust boundaries.

### 5.2. Step 2: List Affected Invariants

From each flow, trace back to the INV catalog:

| Change Point | Invariant | Mandatory Question |
| --- | --- | --- |
| Gateway route to new service | INV-01, INV-07 | Does the new service verify the identity source or trust self-asserted headers? |
| Worker generating export files | INV-02, INV-03 | Does the worker derive permissions from untrusted messages? |
| Object storage receiving files | INV-02, INV-04 | Can export files be read via overly broad or long-lived URLs? |
| New permission cache | INV-01, INV-05 | Does permission revocation invalidate valid caches? How are timeouts handled? |
| Audit pipeline | INV-06 | Does it capture who exported data, the scope, and the outcome? |

If an invariant cannot be verified in the new architecture, that is a **gap to resolve prior to deployment**, not something for operators to "monitor closely" post-release.

### 5.3. Step 3: Analyze Trust Assumptions

Explicitly document what **used to be true but may no longer hold**:

- The monolith previously used in-process sessions; the new service reads commands from a queue shared with other producers.
- The initial request was authorized, but the job runs 30 minutes later when the role may have been revoked.
- Old code always queried the logged-in tenant; new code takes a resource ID from a message.
- Caches previously lived inside one process, but are now shared across tenants.
- Logs previously stayed internal, and are now exported to an external vendor.

Replace these assumptions with **concrete guarantees**: workload authentication, execution-time reauthorization where needed, cache isolation, data policies, and telemetry controls.

### 5.4. Step 4: Choose Architecture and Define Evidence

For each decision:

1. **Primary enforcement point:** where enough context exists to make an accurate permission decision.
2. **Defense-in-depth layers:** where failures in one layer are detected or contained.
3. **Pre-deploy evidence:** specific tests or configuration reviews.
4. **In-deploy evidence:** metrics, logs, and rollout halt conditions.
5. **Recovery path:** how to disable the new path or deploy a fix without widening permissions.

Do not rely on a single unit test suite as sole proof for invariants spanning IAM, databases, caches, and queues.

## 6. Preserving Invariants at Authorization Enforcement Points

### 6.1. Authorizing Based on Verified Context

Consider refactoring report-reading logic out of a monolith into a new service.

**Error-prone pattern:**

```typescript
// Anti-pattern: caller can spoof tenantId.
async function getReportUnsafe(request: Request) {
  const tenantId = request.headers["x-tenant-id"];
  return db.findReportById(request.params.reportId, tenantId);
}
```

This assumes the header is trustworthy. Even if the gateway normally sets `x-tenant-id`, a secondary route, an accidentally exposed internal path, or a queue may pass values controlled by the caller.

**Safer pattern:**

```typescript
type VerifiedPrincipal = {
  actorId: string;
  tenantId: string;
  permissions: ReadonlySet<string>;
};

// These values must be constructed by a trusted authentication layer.
async function getReport(
  principal: VerifiedPrincipal,
  reportId: string
) {
  const canRead = principal.permissions.has("report:read");
  if (!canRead) throw new PublicNotFoundError();

  // Tenant scope is part of the authoritative query.
  const report = await db.findReportWithinTenant({
    reportId,
    tenantId: principal.tenantId
  });
  if (!report) throw new PublicNotFoundError();

  // For resources needing additional checks, invoke policy here.
  return approvedReportFields(report);
}
```

This example illustrates only permission and tenant checks. In production, `VerifiedPrincipal` must never be built from unverified client headers; `permissions` must reflect effective authorization data with an appropriate revocation strategy. For high-privilege actions, check fine-grained policies immediately prior to execution and filter returned fields by authorization.

### 6.2. Do Not Conflate Propagation with Authorization

When moving to microservices or async jobs, `trace_id`, `tenant_id`, `role`, or `purpose` fields in HTTP headers or messages are not inherently authoritative. They are data requiring validation. Distinguish:

- **Correlation context:** links traces/logs across hops; never used to grant permissions.
- **Authentication context:** identity from verified tokens/sessions or workload attestation.
- **Authorization context:** permissions tied to resources, tenants, actions, and current conditions.
- **Execution context:** job ID, timestamp, idempotency key, and request version; not necessarily still valid to proceed.

If a worker is asked to delete data hours later, one option is re-evaluating permissions at execution time; another is using a tightly scoped, signed, time-bound delegation. The exact design depends on business needs, but you must prove the job does not run with unbounded privilege just because it is in the queue.

## 7. Maintaining Invariants Across Database, Schema, and Cache Changes

### 7.1. Expand–Migrate–Contract Schema Changes

Suppose the `documents` table previously lacked a mandatory `tenant_id`, and a new version requires tenant isolation. Altering the schema immediately can crash old code or cause records to be written without a tenant.

A controlled rollout sequence includes:

1. **Expand:** add compatible structures while keeping existing permission checks; prepare code to write tenant from verified context.
2. **Migrate/backfill:** assign tenants to legacy records from an authoritative source, inspect unclassifiable records; never assign arbitrary tenants to ambiguous data.
3. **Enforce:** introduce new permission checks and data constraints on read/write paths; verify old and new code both satisfy invariants when coexisting.
4. **Contract:** remove legacy columns/paths only after no active version requires them, backlogs are resolved, and rollbacks are verified.

At every step, evaluate transient states. If a record lacks a tenant assignment, sensitive APIs should **deny/hide that record** or route it to a controlled triage queue rather than returning it to a "default" tenant without justification.

### 7.2. The Database Is an Additional Defensive Layer

Where appropriate, use row-level security, tenant-inclusive foreign key constraints, or repository APIs that accept only verified context. Keep in mind:

- If a service account bypasses RLS or has overly broad connection privileges, that layer may fail to protect as expected.
- If the application sets tenant session variables from client-asserted data, the database will likewise make wrong decisions.
- Migration jobs and admin tools typically hold high privileges and need separate scoping and auditing.
- Database-level controls do not automatically protect responses cached elsewhere.

Never treat "we already have RLS" as an excuse to skip action- or field-level policy checks in the application tier.

### 7.3. Caches Belong Inside the Security Decision Boundary

Caches frequently break invariants during refactors. For example:

```text
UNSAFE cache key:
  report:{reportId}

SAFER cache scope:
  report:{tenantId}:{reportId}:{policyRelevantScope}
```

Including the tenant in the key is necessary in many cases, yet often insufficient: permissions may vary by actor, role, purpose, or over time. For personal or sensitive data, specify who may view cached responses, invalidation mechanisms upon revocation, TTLs, policy versions, and read-path checks.

One way to reduce risk is caching **strictly partitioned base data** and applying authorization checks before assembling the response, rather than caching a personalized response for everyone in the same tenant.

### 7.4. Database Rollbacks Must Not Resurrect Old Vulnerabilities

Suppose a new release restricts access to a sensitive column. Rolling back code to a version prior to that restriction can reopen the vulnerability; rolling back the schema can drop tenant constraints.

Distinguish therefore:

- **Feature rollback:** disable the new path while keeping upgraded security guardrails intact.
- **Code rollback:** permitted only when the older build still satisfies all current invariants.
- **Data migration reversal:** must verify integrity and zero cross-tenant data mixing.
- **Roll forward:** ship a compatible fix when reverting is unsafe.

Never assume "reverting to version N−1" is the safest option.

## 8. Configuration Changes, Feature Flags, and Progressive Delivery

### 8.1. Feature Flags Are Inputs to Decisions, Not Authorization Mechanisms

Feature flags help control new features by tenant, user, or traffic percentage. However:

- Clients may try tampering with flags or calling endpoints directly.
- A UI-only flag does not protect backend APIs.
- Flag configurations can go stale across replicas.
- Long-lived "legacy" branches may lack new security controls.

Every branch must still pass mandatory authentication, authorization, and data isolation checks.

```text
request
  -> authenticate
  -> authorize operation and resource
  -> choose implementation by validated feature flag
  -> execute with the same security contract
```

Exact ordering may vary by system, but **branch selection must never create a path that bypasses controls**.

### 8.2. Canaries and Progressive Rollouts

Rolling out to a small percentage or specific tenants reduces blast radius. However, a canary does not prove safety merely by showing zero 5xx errors. Verify:

- Do permission checks on the new path differ from the old path for the same actor/resource?
- Is there an unexpected spike in denials, data exports, or permission changes?
- Does sensitive data appear in new logs?
- Are there any cases where a cache serves another tenant's data?
- Do coexisting old and new code versions yield policy-divergent outcomes?

If evidence of an invariant violation appears, rollout stop conditions must take priority over conversion or performance targets.

### 8.3. Do Not Substitute Metrics for Active Controls

Observability detects anomalies, yet does not immediately block unauthorized actions. A single data leak event can still be severe. Enforce controls at decision points and use telemetry to verify, alert, and investigate.

## 9. Testing Invariants Instead of Just Happy Paths

### 9.1. Negative and Failure-State Test Matrix

For the tenant isolation invariant, minimum cases include:

| Case | Input | Expected Outcome |
| --- | --- | --- |
| Authorized | Tenant A actor, resource A, valid permission | Permitted within approved field scope |
| Wrong tenant | Actor A, resource B | Denied; no leakage of B's data or relationships |
| Missing identity | Missing or invalid credentials | Denied; never falls back to anonymous admin |
| Expired or revoked | Old token, revoked permission | Denied if no longer effectively authorized per policy |
| Policy timeout | No trusted authorization decision received | Never defaults to `allow` |
| Cached prior to revocation | Cache populated while actor had permission, then revoked | Stale cache never bypasses current decision |
| Stale async job | Message created before permission change | Enforces defined authorization/delegation policy |
| Multi-tenant concurrency | Same local resource ID, different tenants | No cross-tenant mixing of data or cached responses |
| Mixed versions | Old and new replicas running simultaneously | Both enforce the invariant |
| Context spoofing attempt | Self-asserted `x-tenant-id` header/message field | Untrusted values do not alter permissions |

These tests can run at unit, integration, and end-to-end levels depending on where permissions are verified. A mock that always returns `allow` is not evidence that a new route is safe when the real policy engine fails.

### 9.2. Property-Based and Metamorphic Testing

Some invariants can be tested as properties across many generated inputs rather than a few fixed examples.

Example property:

> Changing `tenantId` in a client request without changing the verified principal **must never** cause read results to switch to another tenant's data.

This is a **metamorphic relation**: vary an untrusted input variable and verify that an output security property remains unchanged.

Pseudocode example:

```typescript
for (const attackerTenant of generatedTenantIds) {
  const result = await api.getReport({
    auth: verifiedActorFromTenantA,
    reportId: reportOwnedByTenantB,
    headers: { "x-tenant-id": attackerTenant }
  });

  assert(result.status === 404 || result.status === 403);
  assert(!result.body.includes(reportSecretFromTenantB));
}
```

Choosing 403 or 404 depends on policy regarding resource existence disclosure; responses must remain consistent between unauthorized and nonexistent cases when concealing existence. Tests must also cover caches, exports, error responses, and scoped telemetry.

### 9.3. Inter-Service Contract Tests

When splitting services, define contracts not only for data schemas, but also for:

- Which identity is propagated, who verifies it, and when it expires.
- Which service makes permission decisions and the policy source.
- Rules for missing or unparseable context.
- Behavior when tokens are revoked or the policy engine fails.
- Sensitive data protection in responses, logs, and messages.
- Audit responsibilities for privileged actions.

Contract tests must verify both **new consumer with old producer** and **old consumer with new producer** within supported mixed-deployment configurations.

### 9.4. Controlled Fault Injection and Chaos Testing

Simulate faults in test environments:

- Slow, timing-out, or invalid-response policy engine.
- Unavailable IAM/identity service, tokens expiring mid-processing.
- Duplicate, delayed, or out-of-order messages.
- New replicas deployed while caches remain uninvalidated.
- Failing collectors or broken audit pipelines.
- Lagging database read replicas where new policies have not synchronized.

For each fault, verify **security behavior**, not just latency or system errors. For example, a collector failure must never turn authorization into allow; for actions requiring durable audit, the design must explicitly stop/deny when audit logging fails.

## 10. Detailed Example: Extracting Invoice Export to an Async Worker

### 10.1. Before the Change

Initially, the monolith has `POST /invoices/export`:

1. Gateway authenticates the user.
2. Monolith checks whether the actor has export permission in the current tenant.
3. Invoice queries filter by tenant.
4. File is generated and returned directly with proper permissions.
5. Export action is audited.

Desired invariants: no cross-tenant exports; only authorized actors may export; downloads are restricted to valid recipients; audits suffice for investigation; tokens and sensitive data never leak into logs.

### 10.2. New Design and Potential Vulnerabilities

The engineering team moves exporting to a queue to reduce wait times:

```mermaid
flowchart LR
    U["Actor"] --> G["Gateway"]
    G --> A["Export API"]
    A --> Q[("Queue")]
    Q --> W["Export Worker"]
    W --> D[("Invoice DB")]
    W --> S[("Object Storage")]
    A --> L["Audit"]
    W --> L
```

The initial proposal lets the API send a message:

```json
{
  "tenant_id": "tenant_A",
  "actor_id": "user_42",
  "all_invoices": true,
  "result_path": "exports/tenant_A/all.csv"
}
```

The worker simply reads these fields and runs with a DB account able to view all tenants. If another producer posts a message or a message is tampered with, the worker could export unauthorized data. Even if the original API checked permissions, **the new queue path introduces a trust boundary** requiring dedicated controls.

### 10.3. Redesigning to Preserve Invariants

A stronger design can:

1. Authenticate producers and restrict topics/queues via workload identity and ACLs.
2. Generate an internal `job_id`, storing the job record in a trusted store bound to the approved tenant and export scope.
3. Send only the `job_id` reference in the message; message fields grant no authority.
4. Have the worker load the job record from an appropriately scoped store, verifying status, scope, expiry, and the chosen authorization policy.
5. If business rules require current permissions, have the worker re-evaluate authorization at export time; if using snapshot delegation, bind an explicit approved scope and lifetime.
6. Restrict DB queries to the authorized tenant and invoices; the worker never defaults to exporting "all" based on a client-provided flag.
7. Write files to tightly scoped storage; issue short-lived download links bound to the recipient or gated by backend authorization checks.
8. Emit structured audit logs from both API and worker without putting invoice contents into telemetry.
9. Handle duplicate or replayed messages via idempotency/job state; prevent generating extra out-of-scope exports.
10. Delete temporary files per retention policy, and test rollback and failure paths.

Illustrative worker pseudocode:

```typescript
async function handleExportMessage(message: QueueMessage) {
  const trustedJobId = validateOpaqueJobId(message.job_id);

  // Authenticate message origin at the queue layer; the job record
  // is the authoritative source for tenant and data scope.
  const job = await jobs.loadAuthorizedJob(trustedJobId);
  if (!job || job.status !== "QUEUED") return;

  const authorized = await exportPolicy.validateExecution({
    approvedActor: job.actorId,
    tenantId: job.tenantId,
    resourceScope: job.approvedScope,
    approvalVersion: job.approvalVersion
  });
  if (!authorized) {
    await jobs.markDenied(job.id);
    return;
  }

  const rows = await invoices.queryWithinTenantAndScope({
    tenantId: job.tenantId,
    scope: job.approvedScope
  });
  const artifact = await protectedStorage.writeScopedExport(rows, job);
  await audit.recordExportCompleted(job.id, artifact.safeReference);
  await jobs.markCompleted(job.id, artifact.safeReference);
}
```

This is a conceptual model, not complete production code. In practice, handle transactions, idempotency, retries, expiry, and audit/storage failures according to risk classification. **Never** treat a well-named function like `loadAuthorizedJob` as sufficient proof: test whether the job store is protected from tampering and whether the worker's permissions are genuinely restricted.

### 10.4. Pre-Rollout Testing

| Test | Required Guarantee |
| --- | --- |
| User A requests tenant B export | API denies and creates no valid job |
| Unauthorized producer sends message | Queue blocks or worker rejects |
| Message tampers with `tenant_id` | Worker does not alter export scope |
| Actor's permissions revoked between queue and run | System enforces published authorization model; never allows accidentally |
| Worker receives duplicate/replayed message | No out-of-scope exports and no corrupt job state |
| Shared object URL | Unauthorized parties cannot access; expires on schedule |
| Audit or policy service outage | Fails securely per policy with explicit error state |
| Old and new coexisting | No bypass endpoints; all paths satisfy invariants |
| Rollback drill | Reverting to old path does not widen permissions or drop new constraints |

## 11. Observing Invariant Correctness Post-Release

Pre-deployment testing cannot simulate all production data and real-world interactions. Signals are needed to detect violations or weakened controls.

### 11.1. Signals to Monitor

- Denied request counts by policy version and operation type; sudden shifts may indicate altered policy behavior.
- Service skips or timeouts during permission checks; alert on any unintended default-allow paths.
- Queries or jobs accessing multiple tenants outside normal scope.
- New permission grants, role changes, bypass modes, and policy updates.
- Export file counts, sizes, and data scopes by tenant/actor/job.
- Telemetry payload size/field counts and signals of tokens or sensitive data appearing.
- Collector and pipeline events when auditing stops, drops events, or lags.

Use aggregated metrics for trends, structured audit events for investigations, and selective tracing for cross-service correlation. Never place tokens, personal data, or high-cardinality IDs into unnecessary metric labels.

### 11.2. Alerts Need Actionable Paths

An alert is only useful when accompanied by: which rule triggered, timestamp, code/policy version, controlled actor and tenant references, impact type, evidence correlation ID, and runbook. On-call engineers must know how to pause a rollout, lock a route, or mitigate an incident while keeping auth and audit active.

**Do not equate "no alerts fired" with "invariants proven."** Verify telemetry coverage and test that detection rules actually catch the targeted violations.

## 12. Rollback Decisions and Safe Failure States

### 12.1. Rollout Stop Conditions

Indicators to halt or pause rollout expansion:

- Evidence that a policy-denied operation succeeds on the new path.
- Tenant A receives tenant B's data.
- A token/secret appears in responses or telemetry.
- The new service executes a sensitive action without a valid permission decision.
- A legacy route or debug endpoint widens public exposure.
- Mandatory audit logs are lost without an acceptable design fallback.

Technical metrics like latency, error rate, or cache hit rate also need SLOs, but never use SLOs to justify security violations.

### 12.2. Incident Runbook Upon Violation Detection

1. **Verify the signal:** identify endpoint, actor, tenant, version, scope, and evidence.
2. **Contain impact:** restrict access, disable the new path, or stop jobs per approved playbook.
3. **Maintain invariants during state transitions:** never re-enable an unguarded legacy path just to restore service.
4. **Preserve evidence:** retain logs/audits under proper access control and retention for investigation; never paste secrets into public channels.
5. **Remediate:** fix policy/code/config, retest both old/new paths and check affected data.
6. **Resume conditionally:** only after release criteria and operational checks are satisfied.
7. **Learn:** update threat models, invariant registers, tests, and ADRs to prevent recurrence.

Rollbacks must be prepared in advance, yet may not be safe in every scenario. A change strengthening unauthorized-access protections should not be reverted if the old build reopens the vulnerability. In such cases, **roll forward** or reduce functionality in a fail-secure state.

## 13. Recording Architectural Decisions for Future Changes

Secure evolvability relies on institutional memory: why a security guardrail exists, which invariant it protects, and which assumptions hold.

A sample **Architecture Decision Record (ADR)** might contain:

```markdown
# ADR: Move invoice export to asynchronous worker

- Status: Proposed
- Context: Synchronous export times out; queue processing needed
- Invariants: INV-01, INV-02, INV-03, INV-04, INV-06
- New boundaries: API -> queue -> worker -> DB -> storage
- Decision:
  - Internal job record stores approved scope
  - Worker authenticates producer, loads job, and verifies execution permissions
  - Queries and object storage both enforce tenant scoping
  - Audit recorded at API and worker
- Alternatives: keep export in monolith with size limits
- Residual risk: tokens/jobs created prior to permission revocation
- Evidence:
  - Tenant isolation tests
  - Replay, permission revocation, and policy timeout tests
  - Mixed-version rollback drill
- Rollout criteria: zero invariant violations detected;
  canary verified with complete telemetry and audit
- Owners: Billing and Security
```

An ADR should not merely state "Use a queue to optimize performance." It must document the **preserved security contracts**, new assumptions, and how future upgrades will verify them.

## 14. Practice Exercise: Adding Caching to a Multi-Tenant System

A SaaS platform exposes:

```text
GET /api/reports/{reportId}
```

Current version:

- Authenticates the actor via token and resolves tenant from a trusted server source.
- Queries the report by `report_id` and `tenant_id`.
- Returns fields matching permissions.
- Does not cache responses.

The development team proposes adding Redis:

```typescript
// Unsafe proposal:
const cacheKey = "report:" + reportId;
const cached = await redis.get(cacheKey);
if (cached) return JSON.parse(cached);

const report = await db.getById(reportId);
await redis.set(cacheKey, JSON.stringify(report));
return report;
```

**Tasks:**

1. Identify at least three ways tenant, permission, and data invariants can be broken.
2. Propose where permission checks belong before/after caching and define a cache key policy.
3. Explain expected behavior when an actor's permission is revoked before the cache TTL expires.
4. Design tests when the same `reportId` exists in two tenants and when actors in the same tenant have different permissions.
5. Define rollback criteria if a canary returns out-of-scope responses.

### 14.1. Solution Guidance

- The proposed code drops the tenant predicate from the query, returns the entire object, and uses an unscoped cache key. One processed request can cause a subsequent request to receive someone else's data.
- Restore identity/permission checks from verified sources before returning data. Queries must restrict by tenant, and output DTOs must contain only allowed fields. Cache keys should include tenant, resource, and necessary policy factors; if per-actor permissions change often, cache strictly partitioned base data and evaluate policy on each read.
- Upon revocation, the system needs invalidation/versioning or runtime permission checks before serving cached entries; relying on TTL alone leaves an exposure window.
- Test actors A/B, reports with identical local IDs, old tokens, cache hits/misses, role changes, stale caches, and concurrent multi-replica runs. Inspect responses, logs, and telemetry.
- If a cross-tenant leak is detected, disable the new cache path and restore the authorized read path; **do not** simply flush keys and continue rolling out without identifying root causes and affected data scope.

## 15. Pre-Release Change Review Checklist

- [ ] Relevant security invariants are listed as verifiable statements, with owners and scopes.
- [ ] Data-flow diagrams, trust boundaries, and all old/new transition paths are documented.
- [ ] Identity, permission, tenant, and purpose checks exist on every allowed execution path, including caches, batches, and queues.
- [ ] Sensitive decisions rely on verified sources; self-asserted caller headers, messages, or trace contexts are never trusted.
- [ ] Schema migrations and mixed deployments create no unconstrained data states or implicit privilege grants.
- [ ] Changes to IAM, tokens, policies, feature flags, service accounts, and secrets are reviewed for least privilege.
- [ ] Negative tests, integration/contract tests, and fault injection cover critical invariants.
- [ ] Responses, logs, traces, audits, and exports leak no secrets or cross-tenant data.
- [ ] When security dependencies fail, the system never falls back to allow; mandatory-audit actions behave per policy.
- [ ] Canary gates, violation detection signals, on-call owners, and runbooks are defined.
- [ ] Rollback/roll-forward plans are tested against current permissions and data without resurrecting old vulnerabilities.
- [ ] ADRs, invariant registers, and evidence are updated so future maintainers understand past decisions.

## 16. Conclusion

**Changing systems without breaking security invariants** is the discipline of upholding safety guarantees throughout system evolution, from a single-line refactor to data migrations and architectural splits. What matters is stating clearly which properties must always hold, which trust boundaries shift, and what evidence proves every execution path still complies.

By turning least privilege, fail-safe defaults, defense in depth, attack surface reduction, and fail-secure error handling into **verifiable contracts**, engineering teams can refactor, upgrade, progressively deliver, and recover while protecting user data and permissions. Releases should proceed only when invariants hold in the **final state, transient states, and recovery paths**.
