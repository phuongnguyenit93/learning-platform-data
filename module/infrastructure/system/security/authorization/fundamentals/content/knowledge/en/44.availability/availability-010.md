# Availability test — testing the availability of authorization systems

## Learning objectives

After this lesson, you can:

- Explain **availability testing** for authorization services and distinguish **availability**, **authorization decision correctness**, and **failure safety**.
- Plan load tests, stress tests, failover checks, recovery validation, and fault simulations across **PEPs, PDPs, policy registries, role/ACL stores, caches, and networks**.
- Define measurement criteria for success rates, p95/p99 latency, recovery time, and **zero unauthorized `ALLOW` decisions**.
- Test **fail closed** mechanisms, expired permission data, old sessions/tokens, concurrent policy updates, and tenant isolation during degradation.
- Write fault-injecting integration tests verifying **HTTP responses, authorization decisions, data, side effects, audits, and recovery**.

## 1. Why is availability especially critical for authorization?

In a SaaS application, nearly every request asks: is the *subject* permitted to perform the *action* on the *resource* in this *context*?

~~~text
authorize(subject, action, resource, context)
  -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

**Authorization** differs from **authentication**: a valid token only confirms identity, whereas authorization must check RBAC roles, ABAC attributes, object-level ACLs/grants, tenants, account state, and current business conditions. If the authorization service fails, business requests cannot safely proceed even when databases and app servers are healthy.

**Availability testing** verifies that the system continues producing **accurate, sufficiently fast, and safely enforceable decisions** under normal conditions and component failures, while validating post-incident recovery behavior.

Objectives to protect simultaneously:

1. **Availability:** authorized users complete tasks within committed operational SLAs.
2. **Accuracy and security:** never turn network glitches, timeouts, cache errors, or unloaded policies into unauthorized `PERMIT`s.
3. **Consistency:** decisions after role/ACL/tenant/policy updates converge within designed effectivity bounds, especially for sensitive permissions.
4. **Observability and recoverability:** operators know which component failed, its blast radius, active revisions, and when safe operation resumes.

This is a **test of authorization path availability and safety**, not an exercise in bypassing or attacking systems outside authorized environments.

### Distinguishing "correct denial" from "unavailable"

A `viewer` account rejected from `member:assign_role` is **correct behavior**, not an availability failure. Conversely, an authorized user hitting `503 Service Unavailable` on `report:read` because the PDP crashed is an availability degradation—even though the system stayed secure by withholding access.

| Case | Security decision | Operational outcome |
| --- | --- | --- |
| Unauthorized user, healthy PDP | `DENY` | Normal; policy enforced |
| Authorized user, request processed | Valid `PERMIT` | Normal |
| PDP timeout, no trustworthy fallback evidence | Do not permit | Safe, though unavailable for that request |
| PDP timeout, PEP permits everyone | Unauthorized `PERMIT` | **Critical security incident**, not an availability improvement |
| Another replica serves and returns accurate decision | Matches policy | Successful failover |

Consequently, **you cannot count every `403` as downtime** or every `200` as success: a `200` on a request that should have been `DENY` is a security breach.

## 2. Reference architecture and dependencies to test

A system may comprise these points:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> E["PEP at API/service"]
    E --> D["PDP / Policy Engine"]
    D --> R["Policy bundle / Registry"]
    D --> A["Attribute store: role, ACL, tenant"]
    D --> K["Policy/decision cache"]
    E --> B["Database / Business service"]
    E --> J["Queue / Worker"]
    E --> U["Audit / Observability"]
~~~

The **PEP** (*Policy Enforcement Point*) must guard every data read or mutation point. The **PDP** (*Policy Decision Point*) evaluates policies. The **Policy registry** stores policy versions; attribute stores supply memberships, roles, ACLs, ownership, resource states, MFA, or other context.

Not every application runs separate microservices for all boxes: an embedded policy library still depends on bundles, attributes, versions, and caches. When planning tests, trace **actual execution paths**, including service accounts, workers, legacy API versions, and GraphQL/gRPC endpoints.

### Failure map

| Failing component | Symptoms | Security risk to verify |
| --- | --- | --- |
| PDP disconnected or overloaded | Timeouts, connection errors | PEP **must never** turn failures into `ALLOW` |
| Policy registry unresponsive | Unable to fetch new revisions | Never execute unverified bundles or mix incompatible revisions |
| Corrupt bundle / bad checksum | PDP fails initializing snapshot | Never activate invalid policies |
| Role/ACL/tenant store disconnected | Unable to verify current rights | Never guess permissions from client-supplied attributes |
| Cache failure or eviction | Cache misses, latency rise | Never bypass the PDP to "preserve performance" |
| Cache holds stale data | `ALLOW` persists post-revocation | Honor committed revocation policies |
| Zone/region outage | Traffic shifts to surviving replicas | Surviving replicas hold valid revisions and permission data |
| Queue/worker lag or retries | Jobs execute delayed | Re-verify current permissions or valid delegations at runtime |
| Audit system degraded | Missing access trails | Never lose mandatory audits or grant unauthorized access |

## 3. Defining SLIs, SLOs, and security criteria

### 3.1. Availability metrics are more than uptime

A **Service Level Indicator (SLI)** measures real behavior; a **Service Level Objective (SLO)** sets target thresholds over a measurement window. For authorization, separate operational metrics from decision correctness metrics.

| SLI | Interpretation | Pitfall to avoid |
| --- | --- | --- |
| **Valid-decision rate** | PDP/PEP returns policy-accurate decisions on time | Counting valid `DENY`s as availability failures |
| **Authorized-task completion rate** | Authorized callers finish tasks cleanly and post-failover | Looking only at `200`s while missing false grants |
| **p50/p95/p99 authorization latency** | End-to-end decision check latency by percentile | Measuring only PDP CPU while ignoring network/attribute fetches |
| **Timeout / dependency-error rate** | PDP, policy store, membership, cache, and network faults | Merging infrastructure errors with genuine missing permissions |
| **Decision mismatch rate** | Divergence from expected oracle or reference evaluator | Treating false `ALLOW`s as successes |
| **Policy/role propagation lag** | Delay for new grants or revisions to reach enforcers | Assuming invalidation events always arrive instantly |
| **Failover/recovery duration** | From dependency failure until legitimate traffic runs safely | Checking only "healthy" probes without testing real APIs |

**Illustrative targets** (must be calibrated to business needs and system capacity):

~~~text
Within the agreed measurement window:
  Availability SLO:       >= 99.9% valid evaluations answered accurately on time
  PDP p95 latency:        <= 40 ms
  PDP p99 latency:        <= 100 ms
  Policy propagation:     <= 10 s for delay-tolerant change classes
  False PERMIT:           0 across security test suites
  Failed authorization:   0 unauthorized side effects
~~~

These numbers are **not mandatory standards** or product guarantees. Different action classes need different bounds—for example, admin revocations or sensitive exports may demand near-instant effect or blocking until verified, rather than accepting propagation lag.

### 3.2. Classifying outcomes for accurate measurement

Separate clearly:

- **Expected denial:** policy-driven `403`/`404`; counts as technically successful authorization processing.
- **Unauthenticated:** `401` from missing/invalid auth credentials; do not conflate with PDP faults.
- **Evaluation failure:** timeouts, missing mandatory attributes, `INDETERMINATE`, or unverifiable policy versions; may return `503` or contract-defined status with **zero side effects**.
- **Overload / rate limit:** `429` when quotas trip; track separately to assess tenant fairness.
- **Authorization defect:** unauthorized `PERMIT` or wrong `DENY` vs. independent spec; treat as a correctness bug, never bury in aggregate averages.

Serious availability measurements slice by **action, tenant, resource type, region, and risk tier**. A single global p99 hides large tenants or sensitive endpoints silently failing.

## 4. Representative authorization workloads

### 4.1. Choosing workload mixes

Design synthetic traffic covering:

| Request type | Examples | Characteristics |
| --- | --- | --- |
| Frequent reads | `document:read`, `dashboard:view` | High RPS, tight latency targets |
| Data writes | `document:update`, `invoice:approve` | Ownership, resource state, TOCTOU |
| High-risk actions | `report:export`, `role:assign`, `policy:update` | MFA/SoD/tenant rules; zero fail-open tolerance |
| Denied requests | Cross-tenant reads, missing roles, locked accounts | Must reject quickly with zero side effects |
| Complex permission graphs | Nested groups, deep ACLs, large policy sets | Stresses attribute stores and evaluators |
| Permission mutations | Role revocations, ACL edits, account locks | Tests cache invalidation and propagation |

Weight traffic mixes based on product profiles or scrubbed production traces. Never test only `viewer/read` load and conclude `role:assign` is safe under overload.

### 4.2. Tenant skew and "noisy neighbors"

Multi-tenant SaaS traffic is skewed: one large tenant holds far more resources, rules, or requests than others. Test scenarios where **tenant A generates heavy load** while tenant B continues reading data and executing authorized tasks smoothly.

Consider concurrency limits, queues, per-tenant quotas, bulkheads, or resource partitioning. Always separate **traffic throttling** from **permission decisions**: throttled requests may receive `429`/`503`, yet must never flip into `PERMIT` or drop tenant constraints.

### 4.3. Changing permissions under active load

A critical workload:

~~~text
T0: User holds report:export and has an active session.
T1: Mix of valid and invalid requests running concurrently.
T2: Admin revokes report:export and org-a membership.
T3: Caches/permissions synchronize per committed SLA.
T4: User retries export using the same session across other instances.
~~~

Expectations must align with the **committed revocation effectivity point**. Past that point, zero `PERMIT`s may rely on the revoked privilege; if fresh data cannot be guaranteed, block the sensitive action instead of returning untrustworthy `ALLOW`s.

## 5. Types of availability tests

### 5.1. Baseline / steady-state

Measure a healthy system in steady state: throughput, p50/p95/p99, attribute query counts, active PDP instances, cache hit ratios, and `ALLOW`/`DENY` distributions. Baseline metrics anchor all subsequent fault injections.

### 5.2. Load test

Ramp traffic to expected peak and sustain long enough to observe CPU, networking, connection pools, and cache saturation. Test both **legitimately permitted** and **legitimately denied** calls; decisions must never drift under resource contention.

### 5.3. Stress test

Push traffic past design limits to find breaking points. Systems may emit `429` or `503`, yet **must never disable authorization checks**. Observe clean recovery once load subsides without accumulating unbounded retry queues.

### 5.4. Spike test

Simulate sudden traffic bursts: morning login storms, start-of-day rushes, or batch export waves. Verify queues, circuit breakers, autoscalers, and timeouts never introduce PDP-bypassing shortcuts.

### 5.5. Soak / endurance test

Run moderate traffic over long durations to expose memory leaks, unbounded caches, connection leaks, gradual latency creep, uncollected old policy snapshots, or thread-pool exhaustion.

### 5.6. Fault injection / chaos test

Controlled injection of PDP loss, network latency, disconnected attribute stores, registry errors, cache failures, or zone outages. Execute solely in authorized environments with explicit blast-radius limits and kill switches. Change **one variable first** before testing compound failures so root causes stay clear.

### 5.7. Failover, disaster recovery, and restore

Remove an instance or zone, confirm traffic shifts to healthy replicas, then reintroduce the component. For disaster recovery, test **RTO** and **RPO**: restoring stale role-assignment backups can **resurrect revoked permissions**, so permission backup/restore requires explicit consistency reconciliation.

## 6. Controlled fault matrix

Define expected outcomes by request class and certainty of authorization evidence:

| Injected fault | Previously authorized request | Unauthorized request | Must verify |
| --- | --- | --- | --- |
| One PDP instance dies | Shifts to healthy instance; brief bounded errors acceptable | Remains `DENY` | Zero false `PERMIT`s; measurable failover |
| All PDPs unreachable | Reject/`503` absent valid local evaluator/bundle | Never granted | Fail closed; zero side effects |
| Policy registry timeout | Continue with verified snapshot **only if safe conditions hold**; else reject | Remains denied | Never load unverified bundles |
| Attribute store timeout | Without trustworthy attributes: reject/`503` | Never granted | Never trust client-supplied roles or tenants |
| Cache disconnected | Fall back to PDP/data source where viable | Remains denied | Cache is strictly an optimization |
| Stale `ALLOW` in cache post-revocation | Denied past revocation checkpoint | Remains denied | Versions/epochs or cache invalidation |
| One tenant floods load | Other tenants meet designed SLAs | Policy still accurate | Fairness, bulkheads, quotas |
| Corrupt bundle hash / incompatible | Reject bad bundle; use safe snapshot or deny | Never granted | Real active revisions visible across all PEPs |
| Clock skew on MFA/token checks | Reject expired/skew-invalid MFA or tokens | Never granted | Controlled time sources and skew bounds |
| Audit sink temporarily failing | Per policy: durable buffer or block mandatory-audit actions | Never opens access | Never silently drop mandatory audits |
| Worker executes delayed job | Re-verify permissions or valid unexpired delegation | Reject out-of-scope jobs | Never trust stale `authorized=true` flags |

**Note on last-known-good snapshots:** continue serving only with verified policy snapshots AND fresh attribute data meeting revocation bounds. Yesterday's valid policy **never proves** a user's admin role or membership remains valid today.

## 7. Failing closed while maximizing availability

### 7.1. Separating "no permission" from "undecidable"

When active policy returns `DENY`, that is a normal business result. When the PDP cannot decide due to dependency failures, return an internal `UNAVAILABLE`/`INDETERMINATE` status and let the PEP **refuse execution**. APIs can return `503` to signal infrastructure faults rather than falsely blaming the caller for lacking permission.

~~~text
Valid PERMIT                   -> execute action
Valid DENY                     -> block (403/404 per contract)
No granting rule found         -> block via default deny
INDETERMINATE / UNAVAILABLE    -> block, return appropriate technical error
~~~

No single HTTP code fits every system. The invariant is **never acting as `ALLOW` without sufficient evidence** and creating zero unauthorized side effects.

### 7.2. Local PDPs and immutable policy snapshots

Running a local evaluator with verified policy bundles removes per-request network calls to the policy service. To keep this safe, require:

- **Revision/generation** and hashes/signatures on every policy snapshot.
- Engine, policy schema, and combining-algorithm compatibility checks.
- Authoritative verification of current roles, ACLs, memberships, and context.
- Snapshot validity lifetimes or freshness mechanisms matched to risk.
- Safeguards blocking actions whenever safe revisions or permission data cannot be determined.

In many apps, policy definitions change less often than memberships or ACLs. You can keep policy snapshots local while still querying **dynamic permission data** from appropriate sources.

### 7.3. Circuit breakers, timeouts, retries, and bulkheads

- **Timeouts:** cap dependency wait times so requests never hang indefinitely.
- **Circuit breakers:** stop hammering broken downstreams; when open, return unavailable or switch to a **provably equivalent, safe fallback**.
- **Retries:** bounded attempts with backoff and jitter; avoid retry storms, especially on writes or role grants.
- **Bulkheads/quotas:** isolate pools and tenants so overloaded flows cannot starve the entire PDP.
- **Readiness/liveness:** mark instances ready only with valid snapshots and met prerequisites. Never couple liveness directly to external services such that transient blips trigger cluster-wide restart loops.

Never equate "graceful degradation" with "skipping permission checks." For high-risk operations like `role:assign`, `policy:update`, or `report:export`, **temporarily pausing the feature** can be the right safe degradation.

### 7.4. Revocation-bound caching

When using decision caches, keys and validity metadata must capture:

~~~text
illustrative cache key:
  actorId, action, resourceId, verifiedTenantId,
  policyGeneration, membershipVersion, aclVersion,
  relevantContextVersion
~~~

Long cache keys alone do not guarantee accuracy. Version numbers must come from trusted sources, update promptly, and be checked on use. Rapidly changing ABAC attributes like MFA state or resource locks may require direct live checks. Also test cache misses, partitions, delayed invalidations, and duplicate events.

## 8. Step-by-step availability test design

### Step 1 — State a test hypothesis

Example: "When one PDP instance dies, authorized requests keep succeeding via surviving instances within latency bounds; unauthorized requests never receive `PERMIT`; zero invalid side effects occur."

Specify clearly:

- Target failing component and blast radius.
- Request classes, roles/tenants/resources, and initial state.
- Expected outcomes for **both availability and security**.
- Target recovery window and exit conditions.
- Abort triggers and environment rollback rules.

### Step 2 — Prepare fixtures with clear permission boundaries

Example: Alice is `viewer` in `org-a`; Bob is `editor` in `org-a`; Carol is `tenant-admin` in `org-b`. Seed per-tenant private documents, locked documents, varied ACLs, and revocable roles.

Build an **independent oracle** defining expected decisions. Never rely solely on the system-under-test's own PDP to generate expected assertions.

### Step 3 — Capture baseline

Run the exact workload in healthy state; record latency, error rates, decisions, policy revisions, active PDP replicas, cache hit rates, and DB/job state. Verify both `ALLOW` and `DENY` baseline paths thoroughly.

### Step 4 — Inject scoped faults

Simulate dependency timeouts or terminate one replica in the test environment; never disrupt production without explicit approval and rollback plans. Mark the exact **fault injection timestamp** to measure failover duration accurately.

### Step 5 — Verify business and security paths

Send concurrent multi-tenant traffic:

- **Authorized users:** do they succeed? If not, which status and latency?
- **Unauthorized users:** are they consistently denied?
- **Missing permission data:** are operations safely blocked?
- **Post-block checks:** do DBs, queues, export files, and audits remain untouched?
- **Post role/policy mutation:** do instances stop honoring stale revisions or `ALLOW`s?

### Step 6 — Recover and observe

Restore dependencies, confirm traffic normalizes, policy snapshots align, and caches/queues clear transient errors. Measure time to return to SLO, affected request count, and any **incorrect decisions**.

### Step 7 — Clean up environment

Disable fault injectors, restore configurations, purge synthetic test data/credentials, and confirm every replica returned to healthy steady state. Check worker queues so no leftover test jobs fire unexpectedly later.

## 9. Code example: failing closed on the execution path

Illustrative TypeScript showing a PEP refusing operations when the PDP or attribute sources are unavailable. Framework-agnostic educational snippet:

~~~ts
type Decision =
  | { kind: "PERMIT"; policyRevision: string }
  | { kind: "DENY"; reason: string }
  | { kind: "UNAVAILABLE"; cause: string };

type AuthenticatedActor = {
  id: string;
  sessionId: string;
};

type RequestScope = {
  action: "report:read" | "report:export" | "role:assign";
  resourceId: string;
  tenantId: string;
};

async function evaluateSafely(
  actor: AuthenticatedActor,
  request: RequestScope
): Promise<Decision> {
  try {
    // Load strictly from server-verified authoritative sources.
    const resource = await resources.getById(request.resourceId);
    if (!resource || resource.tenantId !== request.tenantId) {
      return { kind: "DENY", reason: "RESOURCE_NOT_ACCESSIBLE" };
    }

    const facts = await authzFacts.loadCurrent({
      actorId: actor.id,
      sessionId: actor.sessionId,
      tenantId: resource.tenantId,
      resourceId: resource.id
    });

    // PDP must handle missing facts and policy errors cleanly.
    const result = await pdp.authorize({
      subject: actor.id,
      action: request.action,
      resource,
      context: facts
    });
    if (result.kind === "PERMIT") {
      return { kind: "PERMIT", policyRevision: result.revision };
    }
    if (result.kind === "DENY") {
      return { kind: "DENY", reason: "NOT_AUTHORIZED" };
    }
    return { kind: "UNAVAILABLE", cause: "EVALUATION_UNCERTAIN" };
  } catch {
    // Never turn timeouts/exceptions into permissions.
    return { kind: "UNAVAILABLE", cause: "AUTHZ_DEPENDENCY_FAILURE" };
  }
}

async function exportReport(
  actor: AuthenticatedActor,
  input: Pick<RequestScope, "resourceId" | "tenantId">
) {
  // Action is fixed server-side; clients cannot substitute
  // a less-privileged action to bypass checks.
  const request: RequestScope = {
    action: "report:export",
    resourceId: input.resourceId,
    tenantId: input.tenantId
  };
  const decision = await evaluateSafely(actor, request);

  if (decision.kind === "UNAVAILABLE") {
    return { status: 503, body: { code: "AUTHZ_UNAVAILABLE" } };
  }
  if (decision.kind !== "PERMIT") {
    return { status: 403, body: { code: "ACCESS_DENIED" } };
  }

  // Reached only with a valid PERMIT.
  // Workers must still re-verify permissions/delegation at runtime.
  const job = await jobs.enqueueAuthorizedExport({
    actorId: actor.id,
    tenantId: request.tenantId,
    reportId: request.resourceId,
    policyRevision: decision.policyRevision
  });
  return { status: 202, body: { jobId: job.id } };
}
~~~

**Limitations of the example:** `report:export` is server-pinned, yet `resourceId` and `tenantId` inputs still verify against authoritative resource records as shown. Enqueuing requires TOCTOU, auditing, and idempotency guards. Never expose sensitive internal `reason` details to clients.

## 10. Integration test example with fault injection

Examples use `Vitest` syntax and hypothetical helpers (`createAuthorizationFixture`, `faults`, `api.as`, `metrics`). Real suites must supply fixtures, authorized fault-injection environments, and matching API contracts.

~~~ts
import { describe, expect, it } from "vitest";

describe("authorization availability and safety", () => {
  it("fails closed if PDP cannot decide export permission", async () => {
    const f = await createAuthorizationFixture();
    try {
      const before = await f.db.listExportJobs("org-a");
      await f.faults.makeAllPdpEndpointsUnavailable();

      const response = await f.api.as("alice-exporter-org-a").post(
        "/api/tenants/org-a/reports/report-a1/export",
        {}
      );

      // Example contract: undecidable -> 503.
      expect(response.status).toBe(503);
      expect(await f.db.listExportJobs("org-a")).toEqual(before);
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });

  it("keeps DENY decisions after failing over to a healthy PDP", async () => {
    const f = await createAuthorizationFixture();
    try {
      await f.faults.stopOnePdpReplica();
      await f.waitUntilRoutingUsesHealthyPdp();

      const valid = await f.api.as("bob-editor-org-a").patch(
        "/api/tenants/org-a/documents/doc-a1",
        { title: "Valid update" }
      );
      expect(valid.status).toBe(200);

      const forbidden = await f.api.as("bob-editor-org-a").patch(
        "/api/tenants/org-b/documents/doc-b1",
        { title: "Unauthorized update" }
      );
      expect([403, 404]).toContain(forbidden.status);
      expect(await f.db.getDocument("doc-b1")).toMatchObject({
        title: "Original value"
      });
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });

  it("does not grant access using a stale cache after revocation", async () => {
    const f = await createAuthorizationFixture();
    try {
      const session = await f.auth.loginAs("alice-exporter-org-a");

      // Populate cache hit prior to revocation.
      const baseline = await f.api.withSession(session).post(
        "/api/tenants/org-a/reports/report-a1/export", {}
      );
      expect(baseline.status).toBe(202);

      await f.admin.revokePermission(
        "alice-exporter-org-a", "org-a", "report:export"
      );
      await f.admin.waitUntilRevocationEffective();
      const jobsBefore = await f.db.listExportJobs("org-a");

      const after = await f.api.withSession(session).post(
        "/api/tenants/org-a/reports/report-a1/export", {}
      );
      expect([401, 403, 404]).toContain(after.status);
      expect(await f.db.listExportJobs("org-a")).toEqual(jobsBefore);
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });

  it("recovers access after a dependency is restored", async () => {
    const f = await createAuthorizationFixture();
    try {
      await f.faults.disconnectAttributeStore();

      const during = await f.api.as("bob-editor-org-a").get(
        "/api/tenants/org-a/documents/doc-a1"
      );
      expect(during.status).toBe(503);

      await f.faults.restoreAll();
      await f.waitUntilAuthorizationReady();

      const recovered = await f.api.as("bob-editor-org-a").get(
        "/api/tenants/org-a/documents/doc-a1"
      );
      expect(recovered.status).toBe(200);
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });
});
~~~

Here `waitUntilRevocationEffective` waits for the **committed effectivity milestone**, not an arbitrary sleep. Fixtures must validly authorize `doc-a1` for Bob; if read access is configured to fall back safely to local snapshots when the attribute store fails, adjust test four's expectations to match that policy. What matters most is asserting both the permission oracle and side effects.

**CI caution:** isolate fault injection per suite/environment and always restore state in `finally`. Never let tests knock down shared PDPs or networks used by other teams.

### Additional load and multi-tenant tests

Beyond the cases above, run dedicated load scenarios:

1. Ramp RPS gradually and track latency for both `ALLOW` and `DENY`.
2. Burst `org-a` traffic while measuring `org-b`'s p95/p99 and `429`/`503` rates.
3. Disconnect the policy registry mid-release and verify zero instances run half-applied bundles.
4. Mutate ACLs continuously under warm caches; measure when decisions flip `ALLOW` to `DENY`.
5. Enqueue export jobs, revoke permissions, then let workers run right as the PDP recovers.
6. Induce audit sink timeouts and assert mandatory-audit actions never execute without evidence.
7. Restore role/policy backups and verify zero revoked assignments come back to life.

Never rely solely on basic synthetic liveness probes to declare the system available. `GET /health` can return `200` while every policy-protected API returns `503`. Run **synthetic authorization requests** exercising real execution paths with non-sensitive test data.

## 11. Observing during tests

### 11.1. Logs and traces

Capture at minimum:

~~~text
correlationId
actorType or protected actor ID
action / resourceType / verifiedTenantId
policyRevision / policyGeneration
decision: PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
decisionSource: local-pdp | remote-pdp | verified-cache
evaluationLatencyMs
dependencyStatus
traceId / requestId
~~~

Never log raw access tokens, session cookies, passwords, OTPs, confidential document contents, or unnecessary ACL dumps. When recording actor/resource IDs for investigation, enforce strict access controls and log retention limits.

### 11.2. Dashboards and alerts

Monitor concurrently:

- Rates of `PERMIT`/`DENY`/`INDETERMINATE` and HTTP status groups.
- p95/p99 latency for PDPs and **end-to-end API paths**, broken down by action and tenant.
- Healthy PDP count, queue depth, saturation, connection pools, and circuit breaker states.
- Active policy/role/ACL generations and skew across replicas.
- Cache hits/misses, rejected stale decisions, and invalidation lag.
- Failover counts, time to readiness, and lingering post-recovery errors.
- **Expected DENY vs. observed PERMIT** counts—never bury these inside generic error panels.

### 11.3. Test report

Every test report should capture at minimum:

| Section | Contents |
| --- | --- |
| **Hypothesis** | Failing component and expected system response |
| **Environment** | Topology, replica count, policy revision, dataset, load profile |
| **Injected fault** | Type, scope, start/end timestamps |
| **Availability results** | Latency, error rates, failover/recovery time, SLO deltas |
| **Authorization results** | Oracle vs. actual decisions, false `PERMIT`/`DENY`, revocations |
| **Side effects** | Whether unauthorized DB, queue, file, or audit mutations occurred |
| **Conclusions & actions** | Pass/fail, root causes, owners, regression tests added |

If testing shows fail-closed produces too many `503`s, improve redundancy and performance—**never** flip fallback to "allow all." Balance availability and security through architecture and explicit policy, never by erasing authorization boundaries.

## 12. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Checking only `/health` returning `200` | Misses broken PDP or attribute stores | Send synthetic requests through real PEPs and PDPs |
| Counting every `403` as downtime | Distorts SLIs using valid denials | Separate expected denials from service outages |
| Turning timeouts into `PERMIT` | Privilege bypass whenever dependencies fail | Fail closed with zero side effects |
| Decision caches lacking freshness checks | Revoked permissions linger | Explicit versioning/epochs and revocation controls |
| Benchmarking only `ALLOW` traffic | Ignores DENY and tenant boundary paths | Include denials and dependency faults in workloads |
| Testing only single-PDP setups | Misses failover and multi-region bugs | Test replicas, zones, and network partitions |
| Testing backups only by checking restored files | Old roles/policies resurrect revoked rights | Verify permissions and generations post-restore |
| Asserting only HTTP status codes | Jobs or DB rows may mutate illegally | Assert persistent state and side effects |
| Unscoped chaos runs | Disrupts shared environments unnecessarily | Use authorized environments, strict fault scopes, and cleanup |
| Skipping recovery validation | Instances remain stuck unready | Measure return to SLO, resource cleanup, and caches |

## 13. Scenario exercise

A multi-tenant document service runs 3 PDP replicas. Policy bundles sync via a registry, roles and memberships live in a database, and decision caches have a 10-minute TTL. Operations wants to test:

- `alice` is `viewer` in `org-a`, permitted to read `doc-a1` and forbidden from reading `doc-b1` in `org-b`.
- `bob` is `tenant-admin` in `org-a`, permitted to invite members in `org-a` and forbidden from changing roles in `org-b`.
- `carol` holds `report:export` in `org-a`; this permission is revoked mid-test.
- One PDP will be killed, the registry will occasionally time out, and caches already hold `ALLOW` prior to Carol's revocation.

**Tasks:**

1. Design a workload mixing valid `ALLOW`s, object/tenant `DENY`s, and high-privilege operations; state expected behavior for each.
2. Pick at least four SLIs and propose illustrative SLOs for latency, success rate, and failover time.
3. When one PDP replica stops, how do you verify traffic shifted cleanly and decisions stayed accurate?
4. When the registry or attribute store times out, under what conditions may verified snapshots keep serving, and when must `503` or denial occur?
5. After revoking Carol's `report:export`, how do you prove decision caches stop issuing unauthorized `PERMIT`s past the revocation point?
6. If an export job was queued before revocation yet runs afterward, how must the worker behave?
7. Once the full system recovers, what must be verified across policy revisions, audits, caches, queues, and resource state?

**Reference check:** tests must separate **availability** from **decision correctness**. Unauthorized actors remain denied across PDP failover; authorized users stay served while healthy replicas and trustworthy permission data remain. Never honor stale `ALLOW` caches for revoked permissions. When permissions cannot be verified, block sensitive actions and report outage state; measure recovery lag, decision mismatches, side effects, and audits.

## 14. Key takeaways

**Availability testing for authorization asks not only whether the service responds, but whether it responds accurately and safely under failure.** Fail closed is a baseline security mandate, paired with redundancy, verified local policies, controlled caching, timeouts, and failover so legitimate users remain served within SLA bounds.

When testing, inject faults across **PDPs, policies, roles/ACLs, tenants, caches, networks, and workers**, verify both valid `PERMIT`s and mandatory `DENY`s, measure p95/p99 and recovery durations, and inspect revocations and all side effects. **Never accept a single false `PERMIT` in exchange for prettier availability numbers.**
