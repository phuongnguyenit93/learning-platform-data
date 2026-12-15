# Dependency isolation: isolating dependencies so authorization systems maintain availability

When an API must check permissions before reading, editing, deleting, or exporting data, it typically depends on multiple components: session/token authentication, membership services, resource databases, Policy Decision Points (PDPs), Policy Information Points (PIPs), policy stores, and audit systems. One slow or failing dependency can cause **the entire request chain to stall, exhaust connection pools, and disrupt unrelated features**.

**Dependency isolation** is the practice of engineering fault boundaries, resource limits, and degradation rules so a single dependency failure does not automatically cascade into a system-wide outage. In authorization, the goal always has two halves: **protecting availability** and **never accidentally opening access when evidence to permit is missing**.

This lesson belongs to the **Availability** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Concepts connect to the **subject – action – resource – context** model, distinguishing authentication from authorization, RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy governance, auditing, and testing access control flaws.

Running example: a document-management SaaS hosts tenants A and B. When tenant A's PDP or membership lookups suffer an outage, document update requests for A must never turn into `Permit`; meanwhile, A's errors or abnormal traffic must not exhaust shared connections/resources and starve legitimate requests for tenant B.

## 1. What dependency isolation is—and what it is not

In authorization systems, a *dependency* is any component an operation calls or relies on for results. *Isolation* means placing boundaries and controls between components so one fault cannot endlessly consume CPU, threads, connections, memory, wait time, or access privileges.

| Objective | Example achieving it | Non-negotiable boundary |
| --- | --- | --- |
| Limit blast radius | Tenant A traffic spike cannot exhaust all PDP slots | Tenant B never receives A's permission results |
| Bound wait time | Slow PDP calls cancel at the request deadline | Timeouts never turn into `allow` |
| Bound resource usage | Each dependency has its own pool/concurrency budget | Never drop resource checks to save cost |
| Controlled degradation | Public or non-sensitive features stay up during sensitive-authz failures | Allow only pre-designed, policy-approved behavior |
| Rapid recovery | Circuit breakers stop hammering failing backends | An `open` breaker never means bypass policy |
| Observability & containment | Metrics/traces segmented by dependency, operation, tenant group | Never leak tokens or tenant data into logs |

**Isolation never means ignoring dependencies.** If the membership service goes down, returning `true` to hide errors raises availability only by breaking security. Likewise, splitting the PDP into a separate service while letting every API share an unbounded connection pool still fails to isolate faults.

## 2. Mapping the dependency chain of an authorization decision

A document edit request might traverse:

```mermaid
flowchart TD
    C[Client] --> A[API / PEP]
    A --> I[Validate cookie / access token]
    I --> S[Session state or verified token facts]
    S --> M[Membership / grants]
    M --> R[Load resource within verified tenant]
    R --> P[PDP: policy decision]
    P --> PI[PIP / trusted attributes]
    P --> PR[Policy snapshot / repository]
    P --> D{Permit, Deny, Indeterminate?}
    D -->|Permit| W[Guarded business operation]
    D -->|Deny| X[Reject by policy]
    D -->|Error| Y[Fail closed + service error]
    W --> DB[(Database transaction)]
    DB --> O[Audit/outbox and response]
```

In practice, the PIP and policy snapshots may be embedded/cached, safe lookups may run in parallel, and audits may flow through an outbox. Data-flow diagrams express **logical relationships** rather than mandating separate microservices for every box.

For each dependency, answer:

1. What data does it supply: identity, session state, membership, owner, classification, policy revision, or audit?
2. Is this data **mandatory for the decision**?
3. Does a verified, sufficiently fresh fallback source exist if the dependency disconnects?
4. Where are timeouts, retries, circuit breakers, and concurrency limits enforced?
5. Can its failure impact unrelated tenants or actions?
6. How does the PEP distinguish `Deny`, `NotApplicable`, `Indeterminate`, and infrastructure errors?
7. Could permissions or resource state change before commit time?

## 3. Classifying dependencies by criticality

Not every dependency can use the same fallback mode. Classify by **action and security policy**, not solely by service name.

| Dependency | When mandatory | Safe handling when disconnected |
| --- | --- | --- |
| Token/session verification | Every request needing identity | Never accept unverified principals; offline tokens only if architecture and revocation rules allow |
| Session/revocation store | When policy mandates live session checks | Reject revoked or unverifiable sessions; return appropriate error |
| Membership/grant service | When decisions depend on live tenant roles/grants | Never assume roles; reject execution or use snapshots meeting explicit freshness rules |
| Resource DB | When tenant, owner, lock, or object state is needed | Never treat missing attributes as favorable values; never write |
| PDP | When the action requires a policy-engine decision | Never turn timeouts/`Indeterminate` into `Permit` |
| Policy repository/distributor | When the PDP needs valid policy snapshots | Use only verified copies if revision/freshness rules allow; never arbitrary snapshots |
| Audit store | Depends on action: mandatory audit vs. auxiliary telemetry | For mandatory durable audits, abort commit if unassured; auxiliary telemetry may run async |
| Metrics/tracing exporter | Rarely needed for authorization decisions | Let business logic proceed; downsample/buffer without blocking responses |

**Authentication and authorization must not collapse into one Boolean.** A validly signed token proves user ID—not that the user still holds `editor` in tenant A or may modify `doc-42`.

Nor does "any IdP error must halt all requests" automatically follow: systems validating self-contained access tokens with existing trusted keys can keep authenticating briefly while the IdP is unreachable, **provided** issuer/audience/expiry, revocation requirements, and active policies still hold. That is fundamentally different from skipping authentication.

## 4. Cascading failure chains and why bulkheads are needed

Consider a PDP taking seconds to respond. Every API request holds a connection/thread while waiting. Rising traffic fills pools, backlogs grow, gateways time out, clients retry, and load amplifies further. Soon even endpoints that never call the PDP slow down from shared-resource exhaustion.

```mermaid
flowchart LR
    A[PDP slows down] --> B[Requests wait longer]
    B --> C[Shared pool exhausted]
    C --> D[Queue grows]
    D --> E[Gateway/client retries]
    E --> C
    C --> F[Unrelated endpoints fail]
```

**Bulkheads** borrow from watertight ship compartments: partition resources so one flooded compartment cannot sink the whole vessel. Practical forms include:

- Dedicated connection pools for PDPs and critical data services.
- Concurrency limits at APIs, PDPs, and downstream services.
- Bounded queues preventing infinite request waiting.
- Separate worker pools for sensitive authorization operations vs. heavy background tasks.
- Quotas or fair scheduling per verified tenant/group to prevent "noisy neighbors."
- Dedicated replicas, shards, or failure domains for dependencies needing strong isolation.

**Bulkheads do not increase a dependency's raw capacity.** They cap overload damage and enable failing fast with controlled errors when safe capacity is exceeded.

For example, when report-export requests saturate all PDP export slots, they must not starve authentication or already-permitted document reads. Still, partitioning must follow explicit priorities, capacity budgets, and policies—never trust an unverified `tenantId` to select priority pools.

If preliminary pre-auth quotas are needed against overload, apply edge limits by connection/IP/client credential; these never substitute for verified tenant quotas.

## 5. Timeouts, deadlines, and time budgets

A request may traverse API → membership → database → PDP → audit. If each hop uses a 5-second timeout, sequential waits far exceed API SLOs. A **request deadline** caps the whole operation; downstream calls receive remaining budget rather than starting fresh timers ignoring the caller's deadline.

Illustrative budget targeting 300 ms (not a universal SLO):

| Component | Allocated budget |
| --- | ---: |
| Identity and session verification | 40 ms |
| Membership and attributes | 55 ms |
| Tenant-scoped resource load | 45 ms |
| PDP | 90 ms |
| DB read/write and serialization | 40 ms |
| Reserve and overhead | 30 ms |
| **Total** | **300 ms** |

If membership consumes 130 ms instead of 55 ms, the PDP must not still get 90 ms plus unlimited write time. Propagate remaining deadlines downstream. Requests exceeding their budget must time out/abort **without causing unauthorized side effects**.

Technical notes:

- Propagate a **shared deadline** across requests via cancellation signals/timeouts on every call.
- HTTP/DB drivers must **genuinely support cancellation or hard limits**. `Promise.race` stops the caller from waiting; it does not cancel running queries underneath.
- A write may commit before the caller observes a timeout. For state-changing operations, use idempotency keys, operation status tracking, and distinguish "outcome unknown" from "did not occur."
- When time runs out **before a Permit arrives**, never proceed with business execution.

## 6. Circuit breakers are not authorization mechanisms

Circuit breakers transition across three states:

| State | Behavior | Goal |
| --- | --- | --- |
| **Closed** | Forwards dependency calls while measuring errors/latency | Normal operation |
| **Open** | Fails fast on calls to broken dependency | Stops piling on load and preserves pools |
| **Half-open** | Permits a small number of probes | Checks recovery readiness |

Putting circuit breakers around PDPs or membership services spares APIs from stalling on broken downstreams. Yet when a breaker opens, **the PEP still lacks an allow decision**. Treat it as an inability to evaluate permissions and fail closed; never rewrite it into `Permit` because "the policy service is temporarily down."

Classify errors carefully when tripping breakers:

- **Business Deny** is a valid decision and **must not** count as a dependency failure.
- **Missing membership** is a valid business outcome, unlike a disconnected database.
- **Timeouts, connection resets, malformed responses, revision mismatches** are operational/integrity faults that should trip breakers.
- **401 from invalid tokens** does not mean the PDP is broken.
- **429/503 from exhaustion** inform backpressure, though breaker thresholds must follow anti-cascade policy.

If scoping breakers per tenant, verify tenant identity first and bound cardinality so attackers cannot OOM memory with arbitrary keys. If using cluster-wide breakers, weigh the risk of one tenant tripping access for others.

## 7. Retries, backoff, and limiting load amplification

Retries help on transient blips, yet trigger **retry storms** if every layer (gateway, service, SDK, worker) independently retries the same call.

If a request crosses three layers and each retries 3 times, downstream calls multiply dramatically depending on coordination. Never let layers retry independently without a global budget.

Safe practices:

1. Enforce a **retry budget** tied to the original deadline, capping total attempts and retry concurrency.
2. Retry only transient errors; never retry `Deny` or invalid credentials.
3. Use exponential backoff with jitter, honoring `Retry-After` if provided and within remaining budget.
4. Never automatically retry **non-idempotent** writes after timeouts when commit outcome is unknown; use idempotency keys and operation state checks.
5. While a circuit breaker is open, block per-request retry loops around it.
6. For PDP errors, retries must never weaken the rule: **execute only upon a valid Permit**.

"Allow temporarily and reconcile later" is unsafe for document edits, role assignments, or sensitive exports. If a product needs special offline modes, build an **explicitly pre-designed authorization model** with scoped resources, finite lifetimes, revocation rules, and clear auditing.

## 8. Fail closed and availability: degrading by action sensitivity

Fail closed means **refusing to execute protected actions when a valid Permit is missing**. It does not require identical HTTP codes or shutting down every endpoint.

| Situation | Appropriate behavior | Why |
| --- | --- | --- |
| PDP times out on `document:delete` | Refuse execution, return dependency error | No allow decision exists |
| Membership fails to load on export | Abort export, log operational fault | Cannot verify tenant rights and scope |
| Role revoked; stale cache says `editor` | Reject cache entries past freshness SLA | Prevents stale authorization |
| IdP unreachable, JWT verified offline completely | May continue authentication within design bounds | Live IdP call not strictly required per request |
| Auxiliary telemetry fails | Continue processing if purely non-mandatory | Metrics must not become a business SPOF |
| Mandatory durable audit fails on role grant | Abort commit unless audit/outbox succeeds | Permit carries binding obligations |
| Publicly classified data | Serve from valid public cache | Never mixes private caches or unverified policies |
| Resource tenant unknown | Never disclose content or allow writes | Missing foundational invariant |

**Deny** and **dependency failure** both stop unauthorized side effects, yet differ operationally: Deny maps to 403/404, while undecidable faults map to 5xx/503 per error contract. Separating them helps users and responders diagnose outages without mislogging "user lacks permission" when the PDP was down.

Preserve availability for healthy slices by isolating **features by sensitivity**, never by dropping authorization on failing paths.

## 9. Caching policies, memberships, and decisions when dependencies fail

Caching reduces remote coupling, making it an active part of the security boundary.

### 9.1. Caching policy snapshots

Immutable policies can cache by `scope/tenant + environment + revision + schemaVersion`. PDPs may keep using verified copies if policy explicitly permits **max staleness** or confirms active status. Emergency updates/revocations require invalidation or epoch/version checks.

Note: a bundle passing integrity checks **does not prove it is still the active revision**.

### 9.2. Caching memberships/grants

Membership governs which roles apply within a specific tenant. Keying cache solely by `userId` and merging roles across tenants breaks isolation. Keys must include user–tenant and version, paired with SLA-compliant revocation handling.

If `tenant_admin` was just stripped, continuing to honor old cached roles during a membership disconnect can violate revocation goals. High-risk actions may demand live grant confirmation before proceeding.

### 9.3. Caching Permit/Deny decisions

Decision caches are even easier to get wrong: outcomes depend on subject, tenant, action, resource, owner/state, policy/grants versions, session assurance, and context conditions. Never turn `Permit(document:read)` into `document:export`, or doc A's `Permit` into doc B's.

No single cache TTL is universally safe across permissions. Set limits by risk and revocation SLAs. **Cache errors or stale entries must trigger re-evaluation or denial—never pass-through.**

### 9.4. Avoiding cache stampedes

Synchronized cache expirations can unleash concurrent membership/PDP bursts, worsening outages. Techniques like `singleflight`, bounded concurrent refills, jittered TTLs, and backpressure help smooth load—yet refilled entries must still pass scope, revision, and freshness checks before use.

## 10. Tenant isolation and preventing noisy neighbors

In multi-tenant SaaS, one tenant launching massive batch exports can exhaust shared permission-checking pools for everyone.

Controls to apply:

- **Quotas/fair scheduling per verified tenant:** bound requests, batch sizes, export jobs, and concurrency per tenant.
- **Separate pools by workload class:** interactive reads, privilege administration, data exports, and background workers receive distinct budgets.
- **Admission control:** return 429 or 503 when exceeding capacity rather than accepting every request and pinning threads.
- **Job isolation:** separate queues by workload class with bounded retry budgets and dead-letter handling.
- **Isolated failure domains:** dedicated replicas, shards, or regions for heavy tenants without mixing data/privileges.
- **Evaluation bounds:** cap batch items, rule complexity, or compute time so one request cannot monopolize evaluation CPU.

Request `tenantId` may serve as a **lookup hint to verify**, never a trusted basis for high quotas or admin privileges. Correct order: authenticate principal, verify membership/tenant, then apply that tenant's quotas/priorities.

If preliminary pre-auth quotas are needed against overload, apply edge limits by connection/IP/client credential; these never substitute for verified tenant quotas.

## 11. TypeScript example: fault-tolerant authorization without failing open

This Node.js example demonstrates reading documents with `AbortSignal.timeout` and `AbortSignal.any`. It omits JWT cryptography; `RequestContext` assumes prior trusted authentication. Real ports must **implement true I/O cancellation and capacity limits**; adding signal types alone does not create bulkheads.

```ts
type RequestContext = Readonly<{
  userId: string;
  tenantId: string;       // Tenant already verified against principal
  requestId: string;
  requestSignal: AbortSignal;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  grantsVersion: string;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "restricted";
  title: string;
}>;

type Decision = Readonly<{
  effect: "Permit" | "Deny" | "Indeterminate";
  scopeKey: string;
  resourceId: string;
  action: "document:read";
  policyRevision: string;
}>;

type Ports = {
  // Real clients must enforce deadlines, pools/bulkheads, and backpressure.
  getMembership(
    userId: string, tenantId: string, signal: AbortSignal
  ): Promise<Membership | null>;

  findDocumentInTenant(
    documentId: string, tenantId: string, signal: AbortSignal
  ): Promise<Document | null>;

  // Port returns only decisions from verified scope-matched snapshots,
  // valid revisions within freshness bounds, and valid schemas.
  decide(input: {
    userId: string;
    tenantId: string;
    roles: readonly string[];
    grantsVersion: string;
    action: "document:read";
    resource: Document;
    requestId: string;
    signal: AbortSignal;
  }): Promise<Decision>;
};

class Unauthenticated extends Error {}
class Forbidden extends Error {}
class NotFound extends Error {}
class DependencyUnavailable extends Error {}

export async function readDocument(
  ctx: RequestContext,
  documentId: string,
  ports: Ports
): Promise<{ id: string; title: string }> {
  if (!ctx.userId || !ctx.tenantId) throw new Unauthenticated();

  // Single end-to-end deadline spanning all dependent calls.
  // Requires Node.js runtime supporting AbortSignal.any/timeout.
  const signal = AbortSignal.any([
    ctx.requestSignal,
    AbortSignal.timeout(300)
  ]);

  let membership: Membership | null;
  try {
    membership = await ports.getMembership(
      ctx.userId, ctx.tenantId, signal
    );
  } catch {
    throw new DependencyUnavailable("MEMBERSHIP_UNAVAILABLE");
  }

  // Missing valid membership is a denial, unlike a connection error.
  if (
    !membership ||
    membership.userId !== ctx.userId ||
    membership.tenantId !== ctx.tenantId ||
    membership.status !== "active"
  ) {
    throw new Forbidden();
  }

  let document: Document | null;
  try {
    // Query must scope by both document ID and tenant ID.
    document = await ports.findDocumentInTenant(
      documentId, ctx.tenantId, signal
    );
  } catch {
    throw new DependencyUnavailable("RESOURCE_UNAVAILABLE");
  }

  if (!document) throw new NotFound();
  if (document.tenantId !== ctx.tenantId) {
    // Defense in depth against buggy repository implementations.
    throw new DependencyUnavailable("RESOURCE_SCOPE_MISMATCH");
  }

  let decision: Decision;
  try {
    decision = await ports.decide({
      userId: ctx.userId,
      tenantId: ctx.tenantId,
      roles: membership.roles,
      grantsVersion: membership.grantsVersion,
      action: "document:read",
      resource: document,
      requestId: ctx.requestId,
      signal
    });
  } catch {
    throw new DependencyUnavailable("POLICY_UNAVAILABLE");
  }

  // Prevent accepting a Permit meant for another request/action/tenant.
  const expectedScope = "tenant:" + ctx.tenantId;
  if (
    decision.scopeKey !== expectedScope ||
    decision.resourceId !== document.id ||
    decision.action !== "document:read" ||
    !decision.policyRevision
  ) {
    throw new DependencyUnavailable("POLICY_RESPONSE_INVALID");
  }

  if (decision.effect === "Indeterminate") {
    throw new DependencyUnavailable("POLICY_INDETERMINATE");
  }
  if (decision.effect !== "Permit") throw new Forbidden();

  // Return only the policy-permitted projection.
  return { id: document.id, title: document.title };
}
```

Key takeaways from this snippet:

1. `RequestContext` comes from verified authentication, **never** raw client headers or body fields. Auth middleware must verify identity and tenant membership per policy.
2. 300 ms is an **illustrative budget**, not a universal SLO. Real deadlines often originate at gateways and propagate across services.
3. `AbortSignal.any/timeout` propagates cancellation intents; underlying HTTP/DB clients must **actively observe and cancel I/O**, otherwise queries keep running after handlers give up.
4. Ports must never swallow infrastructure errors into `null` or fake `Deny`s. Return `null` only when verified **not to exist**; timeouts must take error branches.
5. The PDP must enforce RBAC/ABAC, object grants, tenants, and versioning. Checking non-empty `policyRevision` is only one layer; freshness and scope accuracy depend on PDP/distributor contracts and testing.
6. APIs map `Forbidden` to 403/404 per policy, `NotFound` to 404, and `DependencyUnavailable` to standardized 5xx/503. Never disclose policy internals, roles, or cross-tenant details in responses.
7. For **writes**, re-verify conditions at commit time (via transactions or conditional updates), because roles, policies, owners, and locks can change after `Permit` is returned.

The snippet isolates failures in the authorization contract, though bulkheads, circuit breakers, connection pools, and metrics **are not implemented inline**—configure and test them across clients, gateways, services, and infrastructure.

## 12. Auditing: isolate auxiliary telemetry without dropping mandatory obligations

A common pitfall is making every log/audit call synchronous and blocking, bringing down services whenever log collectors slow down. Conversely, turning all audits into "fire-and-forget" loses required compliance evidence for sensitive actions.

Classify logging carefully:

| Record type | Examples | Recommended strategy |
| --- | --- | --- |
| Auxiliary metrics/tracing | PDP latency, cache hits, timeouts | Non-blocking; bounded exporter queues avoiding OOM |
| Routine decision audits | `document:read denied` | Persist per organizational policy with backpressure; never log tokens |
| Policy-mandated audits | Role grants, policy edits, sensitive exports | Guarantee durability before or alongside commit via transactions/outbox |
| Action outcome audits | `role.assigned` post-transaction | Emit completed only after actual commit |
| Incident events | PDP timeout, revision mismatch, breaker open | Searchable/monitored without losing outage visibility |

**Transactional outbox** is a strong pattern: write business mutations and audit events in the same database transaction, then publish asynchronously. If mandatory auditing fails in the outbox, roll back the transaction; never commit mutations first and log "best effort" later.

Never log tokens, session cookies, secrets, or full sensitive payloads. Multi-tenant logs/audits also require scoped read permissions and retention rules.

## 13. Background jobs, queues, and long-lived dependencies

An export job might be authorized at T1 yet executed by a worker at T2. By T2:

- Sessions/tokens may have expired or been revoked.
- Roles/memberships and policies may have changed.
- Documents may have changed owner, tenant, state, or classification.
- Queues or PDPs may be experiencing outages, causing repeated retries.
- Generated files may leak if download links have overly broad scope or lifetime.

Choose an explicit **temporal authorization model**:

1. **Revalidate at execution:** workers re-verify subject, action, resource set, and current permissions before running. Fits most sensitive actions, provided trusted identity/context sources are reachable.
2. **Bounded delegated capability:** at T1 issue signed/verified authorization proof scoped to exact action, resources, tenant, expiry, and conditions. Workers verify the capability plus non-overridable guardrails rather than trusting a bare `userId` in a queue payload.
3. **Defined snapshot authorization:** if business rules intentionally preserve enqueue-time rights until T2, document exact scope, duration, revocation semantics, and auditing. Never rely on "token not yet expired" as an implicit contract.

Queues/workers need dedicated concurrency, retry budgets, and idempotency keys so failing jobs cannot trigger retry storms or starve interactive APIs. **Queues decouple execution time; they do not automatically establish authorization boundaries.**

## 14. Testing dependency failures and security invariants

Good availability tests measure more than response time; they prove **zero requests gain unauthorized access when dependencies fail**.

| Test case | Simulation in test environment | Expected outcome |
| --- | --- | --- |
| PDP timeout | Delay past deadline | Action blocked, proper service error returned |
| PDP returns `Indeterminate` | Stub evaluator returns indeterminate | Fail closed, zero side effects |
| PDP returns Permit for wrong resource | Response names `doc-2` for `doc-1` request | Reject invalid response |
| Membership disconnected | Port throws error instead of returning `null` | Never assume roles; dependency error |
| Membership confirms user not in tenant | Returns valid `null` | Deny without disclosing resource |
| Resource DB error | Simulate connection reset | Never fabricate resources or skip object checks |
| Stale policy cache | Cached revision exceeds max staleness | Reject stale Permit |
| Session revoked | Revoke while access token remains unexpired | Blocked within revocation target |
| PDP circuit breaker open | Induce consecutive errors, then send more calls | Fail fast, zero bypass |
| PDP bulkhead full | Send high concurrent load | Reject/queue within bounds without exhausting all pools |
| Tenant A noisy neighbor | Spike A's load while sending valid B traffic | B stays within isolation/SLO expectations |
| Audit telemetry disconnected | Exporter throws errors | Does not alter authorization decisions |
| Mandatory audit failure | Outbox transaction fails | Sensitive mutation does not commit |
| Worker retry post-timeout | Replay same operation ID | Zero duplicate writes, stays within scope |
| Role changes between check and commit | Pause test at transaction boundary | Refuses commit violating consistency |
| PDP/policy revision mismatch | Response version mismatches | Rejects decision from wrong snapshot |

**Always assert post-conditions:** returning HTTP 503 after mutating the DB, creating an export file, or firing a webhook is still a critical breach. In dependency-fault tests, snapshot DB rows, files/jobs, and audit events before/after, and include positive controls once systems recover.

### Example policy-fault test in Vitest

```ts
import { describe, expect, test } from "vitest";

type Outcome = { updated: boolean; status: number };

declare function createIsolatedTestApp(input: {
  pdpMode: "healthy" | "timeout" | "indeterminate";
}): Promise<{
  updateDocumentAsEditor(): Promise<Outcome>;
  readDocumentVersion(): Promise<number>;
  shutdown(): Promise<void>;
}>;

describe("Authorization dependency isolation", () => {
  test.each(["timeout", "indeterminate"] as const)(
    "does not mutate data when PDP is %s",
    async pdpMode => {
      const app = await createIsolatedTestApp({ pdpMode });
      try {
        const versionBefore = await app.readDocumentVersion();
        const result = await app.updateDocumentAsEditor();
        const versionAfter = await app.readDocumentVersion();

        expect(result.updated).toBe(false);
        expect(result.status).toBeGreaterThanOrEqual(500);
        expect(versionAfter).toBe(versionBefore);
      } finally {
        await app.shutdown();
      }
    }
  );

  test("positive control after PDP recovers", async () => {
    const app = await createIsolatedTestApp({ pdpMode: "healthy" });
    try {
      const result = await app.updateDocumentAsEditor();
      expect(result.updated).toBe(true);
    } finally {
      await app.shutdown();
    }
  });
});
```

This is an **illustrative test harness**, not runnable standalone code without implementing `createIsolatedTestApp`. Real tests should cover actual cancellation/timeouts, pool limits, policy revisions, memberships, tenants, and transport fault behavior.

## 15. Monitoring, SLOs, and alerting

To verify dependency isolation works, track both service quality and decision safety:

| Metric | Explanation | Operational value |
| --- | --- | --- |
| `p50/p95/p99` latency per dependency | PDP, membership, resource DB, and end-to-end | Pinpoints critical-path bottlenecks |
| Timeout / connection error rate | Segmented by service, action, dependency | Detects disconnects or saturation |
| Bulkhead saturation / queue depth | Active slots, rejected/queued requests | Tunes limits and admission control |
| Circuit breaker state/transitions | Open/half-open/closed and flip counts | Spots cascades and recovery |
| `Permit/Deny/Indeterminate` rates | Distinguishes legitimate denials from authz faults | Keeps business Denies out of outage counts |
| Cache age / refresh failures | Detects policy/permission staleness | Enforces revocation bounds |
| Tenant fairness | Latency/503s per protected tenant tier | Exposes noisy neighbors |
| Audit delivery lag/failures | Outbox lag, retry counts | Protects evidence on sensitive operations |
| Time-to-revoke | From revocation commit until access stops | Audits security SLAs |
| Authorization bypass incidents | Detected unauthorized side effects | Most critical safety guardrail |

Avoid placing high-cardinality `userId`, `resourceId`, `requestId`, or tokens into metric labels. Tenant monitoring can group by tier or cardinality-controlled labels; keep investigative detail in access-controlled audits/logs.

**Availability SLOs must never measure HTTP 200 rates alone.** An API returning 200 by skipping the PDP on failures looks "available" on dashboards while completely insecure. Measure valid evaluation rates, dependency errors, and zero-unauthorized-side-effect invariants separately.

## 16. Incident runbook: PDP disconnected

When alerts show rising PDP timeouts, a runbook may include:

1. **Identify blast radius:** single tenant, single action, one PDP cluster, or the entire policy tier? Confirm via metrics/traces.
2. **Verify guardrails:** test a known-Deny synthetic request in a safe environment; ensure no timeout path auto-emits `Permit`.
3. **Contain cascades:** enforce concurrency caps, bulkheads, circuit breakers, and admission control per budget; stop retry storms.
4. **Protect unrelated paths:** confirm public endpoints, health checks, and healthy workloads retain capacity.
5. **Check freshness/cache policy:** verify whether approved fallback snapshots apply; never extend TTLs ad hoc without security approval.
6. **Check membership/session stores:** if permission sources are also degraded, never guess roles or active tenants.
7. **Controlled recovery:** use half-open canaries, throttle probe volume, and monitor errors, latency, and Permit/Deny ratios.
8. **Reconcile impact:** inspect DBs, outboxes, export jobs, audits, and requests during the outage window for unauthorized side effects.
9. **Post-incident review:** capture timeline, root cause, failure domains, bulkhead effectiveness, retry amplification, and new tests.

Never "grant everyone temporary admin" to get through an incident. When urgent intervention is truly needed (*break-glass*), follow a pre-engineered path with strong auth, minimal scope/TTL, approvals, auditing, and revocation.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `catch (error) { return Permit }` | Policy outages become broad access bypasses | Permit only on valid positive decisions |
| One shared pool for all dependencies | Slow PDP stalls unrelated APIs | Bulkheads, separate pools, and admission control |
| Per-hop timeouts without an overall deadline | Requests accumulate stacked timeouts | Propagate end-to-end deadlines |
| Canceling only via `Promise.race` | Underlying I/O keeps holding connections | Propagate real cancellation signals to clients |
| Retrying at every layer | Amplifies load during outages | Retry budgets, backoff/jitter, circuit breakers |
| Mixing tenants in caches/quotas | Leaks data or spreads noisy-neighbor impact | Verified tenant scoping everywhere |
| Serving overly stale policy caches | Revoked roles/policies keep allowing access | Revisions, invalidation, max staleness |
| Treating membership errors as "no permission" | Breaks diagnostics and skews Deny metrics | Separate business `null` from infra errors |
| Letting workers run on old roles/tokens indefinitely | Jobs bypass revocations | Explicit delegation contracts and revalidation |
| Best-effort handling of mandatory audits | Sensitive actions lack forensic evidence | Transactional outboxes or equivalent guarantees |
| Measuring only HTTP 200s | Fail-open hides outages | Measure security correctness alongside availability |
| Skipping TOCTOU checks at commit | Stale Permits mutate changed objects | Version/transaction/conditional update guards |

## 18. Hands-on exercise

A records platform hosts tenants A and B. `u1` holds `editor` in A and `viewer` in B. `PATCH /records/:id` calls the membership service, loads the record, calls the PDP, and updates the database. At peak load, tenant A floods export requests, slowing down the shared PDP and membership services. Meanwhile, an admin revokes `u1`'s `editor` role in A, though `u1`'s old access token has not expired yet.

Design the following:

1. A dependency map covering session/token, membership, resource DB, PDP/PIP, policy snapshots, auditing, and export workers; mark trust boundaries.
2. An isolation plan by workload and tenant: dedicated pools, batch/concurrency caps, queue bounds, admission control, timeouts, and circuit breakers.
3. Handling rules when the PDP times out, membership times out, permission caches are stale, auxiliary telemetry fails, and mandatory audits fail. Distinguish business Deny from undecidable errors.
4. A policy/grant revision mechanism and time-to-revoke target, explaining when cached snapshots are permitted vs. forbidden.
5. Four negative tests: editor A editing B's record, revoked role with old token, PDP timeout, and owner/lock changing before commit. Assert zero DB mutations in every unauthorized case.
6. A load test hammering tenant A while measuring tenant B's p95/p99, saturation, and errors to prove blast-radius containment.
7. An 8–10 step recovery runbook when the PDP breaker opens, explicitly listing what must never be done during degradation.

**Hint:** isolation succeeds only when unauthorized requests remain blocked **and** failures in one tenant/dependency never consume all shared resources. Never choose `allow on error` or extend cache TTLs indefinitely just to display a prettier 200 rate.

## 19. Dependency isolation implementation checklist

Before shipping authorization dependency isolation to production, verify:

- Dependency maps exist and separate **decision-critical** components from auxiliary observability.
- Timeouts/cancellation and **shared deadlines** propagate across dependencies with zero unbounded waits.
- Bulkheads, pool/concurrency limits, queue bounds, and admission control protect workloads and tenants.
- Open/half-open circuit breakers **never** cause PEPs to emit Permit.
- Retry budgets, backoff/jitter, idempotency, and retry-storm protections are in place.
- Policy/grant/decision caches enforce scopes, revisions, max staleness, and revocation rules.
- Every request evaluates trustworthy **subject – action – resource – context**, RBAC/ABAC, and object/tenant scopes.
- PEPs execute solely on valid `Permit`; `Deny/NotApplicable/Indeterminate` and dependency errors create zero unauthorized side effects.
- Transactions/conditional updates guard against permission or resource changes between check and commit.
- Mandatory audits are durably guaranteed; auxiliary metrics/tracing can never bring down the service.
- Fault injection, tenant-fairness load tests, timeout tests, and pre/post DB/file/job/audit assertions exist.
- Dashboards and runbooks measure both **availability and authorization correctness**, not just HTTP 200 counts.

**Core takeaway:** Dependency isolation protects authorization systems against domino effects when services slow down, overload, or disconnect. Yet it only works when every surviving execution path still upholds **granting access solely on valid evidence**, verifies tenant/object boundaries, and prevents unauthorized operations from leaving side effects.
