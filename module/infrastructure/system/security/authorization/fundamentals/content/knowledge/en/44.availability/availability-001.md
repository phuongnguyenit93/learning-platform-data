# Authorization service HA: maintaining correct authorization when the system fails

A multi-tenant system has a healthy API Gateway and running business services, yet the Policy Decision Point (PDP) stops responding. A user with a valid token tries to edit a document. If the API chooses "bypass when the PDP fails to preserve uptime," the user can modify documents they do not own or that belong to another tenant. Conversely, if every request depends on a single PDP instance, a single failure can render the entire application unusable.

**Authorization service HA (High Availability)** is the design that keeps the capability to **evaluate and enforce authorization decisions** operational when a component or infrastructure zone fails, **without turning a failure into unauthorized access**.

This lesson belongs to the **Availability** chapter in the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Learners will combine the **subject–action–resource–context** model, RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and testing bypass paths. The focus of HA is not merely adding more replicas, but also handling failures properly when the PDP, PIP, policy bundle, network, cache, or identity source becomes unavailable.

## 1. What does authorization service availability really mean?

A request must be authenticated, have its action and resource identified, have sufficient trustworthy attributes, be evaluated by the PDP, and be enforced by the PEP at the data access point.

| Component | Responsibility | Example failure affecting HA |
|---|---|---|
| **PEP** (Policy Enforcement Point) | Intercepts/enforces decisions at APIs, services, workers, or repositories | Service skips checks when the PDP times out |
| **PDP** (Policy Decision Point) | Computes ALLOW or DENY decisions from policies and inputs | A PDP instance crashes, overloads, or loses network connectivity |
| **PIP** (Policy Information Point) | Supplies membership, roles, ACLs, owner, tenant, and state | Membership database cannot be read |
| **PAP / policy distribution** | Manages, approves, and publishes policies | Corrupt bundle, invalid signature, or uneven distribution |
| **Identity provider / session layer** | Authenticates identities and supplies trustworthy assertions | Verification keys/JWKS, introspection, or session store unavailable |
| **Audit / telemetry** | Reconstructs decisions, errors, and permission changes | Lost events or logs recording the wrong outcome |

**Authentication** answers "who is calling?", whereas **authorization** answers "what can that subject do to which object in this context?". A functioning PDP does not mean the user logged in properly; a valid token does not mean permission across all objects.

### Distinguishing availability, correctness, and enforcement

- **Decision availability:** can a valid authorization check request receive a trustworthy result on time?
- **Decision correctness:** does the result align with the permitted policy, attributes, and authorization state?
- **Enforcement correctness:** do services and repositories actually block DENY, including on cache hits, internal RPCs, and background jobs?
- **End-to-end availability:** can the user complete an authorized operation within the expected latency bound?

A PDP that returns ALLOW instantaneously for every request can achieve a 100% response rate, yet **it is not a truly available authorization system**. A fast decision with the wrong tenant or ownership is also a security failure.

## 2. Decision model: do not conflate errors with ALLOW or DENY

A PDP contract should explicitly express these states:

~~~text
ALLOW         Policy evaluated with sufficient inputs and permits.
DENY          Policy evaluated with sufficient inputs and denies.
INDETERMINATE Cannot conclude reliably: timeout, PIP failure, corrupt bundle,
              missing required input attributes, or internal error.
~~~

The name `INDETERMINATE` is an **illustrative concept**: some systems represent it via exceptions, HTTP 5xx, or an `ERROR` result. The essence is **there is no valid ALLOW decision**.

Safe rule for the PEP:

~~~text
if decision == ALLOW and resource/tenant/update preconditions still hold:
    execute authorized operation
else:
    do not execute the protected operation

DENY          -> 403 or 404 per policy/API contract
INDETERMINATE -> appropriate service error, e.g., 503/504; block side effects
Invalid auth  -> 401 per authentication mechanism
~~~

**Fail closed** means not executing the protected operation when trustworthy authorization evidence is missing. It **does not require** lying that the user "lacks permission" with HTTP 403 when the authorization service itself is actually down. The operation can be blocked and 503 returned so operations teams can distinguish an infrastructure outage from a genuine DENY decision.

## 3. Common failure points that break authorization availability

| Failure mode | Symptoms | Risk if handled improperly |
|---|---|---|
| A PDP replica crashes | Partial request timeouts | Infinite retries, overwhelming remaining replicas |
| Loss of an availability zone (AZ) | Multiple pods/network endpoints vanish | All PEPs point to the same AZ, causing total outage |
| PDP overload | Queue depth, p99, and timeouts rise | Code takes the "skip authorization" branch |
| DNS/service discovery failure | Cannot resolve endpoints, connection timeouts | Trusting client-supplied headers/roles as fallback |
| PIP membership DB failure | Unknown whether user is still a tenant member | Trusting stale roles or broad scopes |
| ACL/ownership replica sync lag | Actor's permission was revoked, but snapshot still returns ALLOW | Access after revocation or ownership transfer |
| Incompatible policy bundle | PDP cannot load/parse new policy | Falling back to an empty policy that defaults to ALLOW |
| Replicas running mismatched policy versions | Same input yields both ALLOW and DENY | Inconsistent results, hard to investigate |
| Internal cert/token expired | PDP rejects service-to-service calls | Disabling internal authentication to recover |
| Regional failover | Standby region has stale policies and permissions | Opening access to wrong tenants/roles in the new region |
| Cache layer failure | System-wide cache misses, PDP load spikes | Serving stale cache entries without version checks |
| Audit sink slow or down | Decision path blocked or events lost | Recording false success, skipping mandatory auditing |

Do not rush to buy more servers when the primary bottleneck is a **single PIP attribute source**. A PDP with 10 replicas all waiting on one broken membership database is still not HA on the decision path.

## 4. HA architecture: prevent any single replica, zone, or dependency from becoming a single point of failure

A reference architecture may include multiple PEP services, PDP replicas spread across AZs, a versioned policy artifact system, and attribute sources with their own HA mechanisms.

~~~mermaid
flowchart TD
    U[Client] --> G[Gateway: authentication + coarse checks]
    G --> S1[Business Service / PEP AZ-1]
    G --> S2[Business Service / PEP AZ-2]
    S1 --> L[Service discovery / internal LB]
    S2 --> L
    L --> P1[PDP replica AZ-1]
    L --> P2[PDP replica AZ-2]
    L --> P3[PDP replica AZ-3]
    P1 --> M[PIP: Authoritative Membership / ACL source]
    P2 --> M
    P3 --> M
    B[Verified versioned policy bundles] --> P1
    B --> P2
    B --> P3
    S1 --> R[(Scoped repository / DB)]
    S2 --> R
    P1 --> O[Metrics + traces + audit]
    P2 --> O
    P3 --> O
~~~

The diagram illustrates the **multi-replica/multi-AZ** concept; merely drawing more arrows does not prove HA exists. Verify:

1. **Stateless PDPs where possible:** policy/attribute state is explicitly managed; requests do not depend on a fixed pod.
2. **Replicas across distinct fault domains:** different nodes, AZs, and network paths—not just different pod names.
3. **Effective load balancing:** remove endpoints failing readiness; avoid routing all traffic into a failing replica.
4. **Separate HA plan for the PIP:** database replication, staleness bounds, and sufficiently trustworthy permission sources during failover.
5. **Reliable policy distribution:** immutable bundles, checksums/signatures, verification before activation, and controlled last-known-good handling.
6. **mTLS/workload identity:** PEPs must authenticate PDPs and vice versa per contract; never expose an evaluate endpoint publicly at will.
7. **Capacity headroom:** when one AZ fails, the remaining capacity must be able to handle the required load.
8. **Defined network partition behavior:** two partitions must not independently issue ALLOW from conflicting permission snapshots when policy requires strong consistency.
9. **Version observability:** traces and decision logs record policy versions and critical PIP/data revisions where applicable.

**Spreading across multiple AZs does not guarantee survival of a region loss.** Cross-region HA requires a dedicated plan for latency, key rotation, data residency, policy/permission replication, failover, and stale-data detection.

## 5. Local PDP, sidecar, or centralized PDP service?

| Model | HA advantages | Risks that must be solved |
|---|---|---|
| **In-process PDP** | No remote PDP RPC dependency per request | Every service must receive new bundles, track versions, and fetch current permission data |
| **Sidecar PDP** | Short network hop; PDP failures partially isolated from main process | Sidecar crash/unready; rolling out many instances and policy drift |
| **Central remote PDP** | Easier to manage a dedicated service and scale independently | Network/pool/queue/PDP cluster becomes a dependency for many services |
| **Hybrid** | Evaluates rules locally using verified artifacts while fetching dynamic data from trusted sources | Must clearly define what can run locally, freshness bounds, and semantics when remote fails |

No single model is automatically safer than another. For systems with frequently changing ACLs and memberships, a local PDP is fast **but using stale permission data** can be worse than a remote PDP. Conversely, a multi-AZ remote cluster backed by a trustworthy PIP can satisfy both performance and availability.

Do not conflate two distinct operations:

- **Using a last-known-good policy bundle:** using **policy code** that has been verified, has not been revoked, and remains valid under the distribution process.
- **Using a last-known-ALLOW decision:** reusing a conclusion computed for a subject/action/resource/context *in the past*.

The former can be a well-engineered HA strategy. The latter is dangerous if roles, ACLs, tenant memberships, resource owners, or contexts have changed.

## 6. Degradation policy: correctness first, functionality second

When a dependency fails, not every feature must stop. However, operations can continue only if we **can still prove the request is properly authorized**.

| Situation | Appropriate response |
|---|---|
| Remote PDP fails, but local evaluator has verified policy, current permission data, and equivalent design | May evaluate via local PDP under the failover contract |
| PDP fails and required membership/ACL/owner cannot be verified | Block protected request; 503/504 is appropriate, do not ALLOW |
| A genuinely public action, independent of identity, tenant, or failing policy | May continue under a verified **independent public policy** |
| Admin grants, ownership transfer, permission revocation, tenant deletion, money transfer | Require current permission source/transaction conditions; never use stale ALLOW |
| New policy bundle is corrupt; previous version allowed under rollout procedure | May retain verified bundle if policy permits and permission data remains accurate |
| PIP cache exceeds freshness limit with no authoritative source | Do not grant ALLOW for data requiring current checks |
| PDP returns a genuine DENY | Block per policy; do not fall back to hunt for an ALLOW |
| One AZ fails while other replicas remain healthy | Route to healthy replicas while preserving the same semantics and contract |

**Never use a "global fail-open"** for access to private data. A `skipAuthorizationOnError=true` checkbox does not create HA; it turns an infrastructure incident into a security incident.

### Can read-only functionality remain available?

Yes, **if** that functionality is genuinely permitted under policies that can still be evaluated—for example, public informational pages separated from tenant data. However, "read-only" **does not mean safe**: reading customer documents, exporting reports, listing items, or viewing search counts can all cause severe leaks.

If a temporary restricted-functionality mode is desired, explicitly define each allowed route/action, which authentication/policy sources remain active, the limited version, and how auditing is recorded. Do not default to "ALLOW GET, DENY POST."

## 7. Policy bundle HA cannot be separated from current permissions

Policy code can be released as immutable bundles:

~~~json
{
  "policySet": "tenant-documents",
  "version": "2026.11.28.1",
  "artifactDigest": "sha256:<verified-digest>",
  "inputSchemaVersion": 3,
  "decisionSchemaVersion": 1,
  "activationState": "active"
}
~~~

The digest is an illustrative placeholder. A safe workflow:

1. CI checks syntax, schema, RBAC/ABAC tests, and cross-tenant tests.
2. Artifact is built, tagged with version and integrity metadata, and signed where supported.
3. Each PDP instance downloads the new version, verifies integrity/signature, and attempts compilation.
4. Activate only when the policy is ready; avoid continuing to serve with a broken or unapproved bundle.
5. Observe the policy version on every replica during rollout/canary.
6. If rollout fails, roll back through an approved procedure with audit logging.
7. Retain the ability to retrieve the **last-known-good artifact** within defined policy bounds.

**Do not automatically retain an old policy indefinitely if the new policy contains an emergency patch revoking access.** Mechanisms such as a **minimum allowed policy version**, expiry/lease, or fencing may be needed so replicas running overly stale versions become unready for affected actions. Acceptable staleness limits must be decided by product/security owners, not left to an arbitrary cache TTL.

For example: policy v8 forbids the editor role from exporting sensitive data, but one AZ still runs v7. Without a rule blocking old versions, traffic routing can cause the same request to alternate between ALLOW and DENY. Controlled canarying is different from **unintended authorization disagreement**.

## 8. PIP and permission data: a harder problem than replicating the PDP

The PDP requires trustworthy attributes: `membership.status`, `role`, `resource.tenant_id`, `owner_id`, ACLs, groups, delegation policies, and temporal state. This data can change even when the **policy bundle does not change**.

~~~text
T0: Nam holds editor role in tenant A; PDP returns ALLOW for update doc-21.
T1: Admin revokes Nam's membership.
T2: PIP primary writes successfully; another region's replica has not synced yet.
T3: PDP reading the stale replica sees active membership.
T4: If the system treats the old ALLOW as current, Nam can still edit.
~~~

**Consistency requirements** must be defined by action and impact:

- If the product requires **revocation to take effect immediately** after commit, subsequent authorization uses must read a data source or revision whose consistency satisfies that requirement.
- If bounded revocation lag is acceptable for certain low-risk flows, that bound must be documented and tested. Never assume eventual consistency is safe by default.
- High-risk actions generally require **evaluation close to commit time** and data/version guards in the database.
- A revoked grant must not continue merely because a token or cache entry has not expired, unless the product intentionally defines a capability model with those bounds.

### Data requiring versioning or invalidation

| Data | Critical change | Risk if replica/cache is stale |
|---|---|---|
| Membership | User removed/suspended/moved tenants | Cross-tenant access or continued activity after revocation |
| Role assignment | Admin/editor role downgraded | Privilege escalation via stale role |
| ACL/sharing | Document share revoked | Reading private documents after revocation |
| Ownership | Document transferred to someone else | Modifying an object no longer owned |
| Delegation | Grant expired or revoked | Unauthorized acting on behalf of another user |
| Policy/role definition | Permission set narrowed | Older PDP version wrongly returns ALLOW |
| Resource status | Archived/locked/legal hold | Action is no longer valid |

Cache keys must distinguish `verifiedTenantId`, subject, action, resource, policy, and impactful revisions/contexts. **TTL only bounds staleness**; it does not prove permissions remain valid immediately when policy requires real-time checks.

## 9. Preventing failure amplification: deadlines, retries, and circuit breakers

One slow PDP replica can trigger cascading failures: API requests wait, connection pools fill up, clients retry, and the PDP receives even more traffic and slows down further.

Apply:

- **End-to-end deadline:** the PEP knows how much time remains to query the PIP, call the PDP, and execute; do not reset the budget infinitely on each retry.
- **Per-hop timeouts:** connection acquisition, TLS, request, and total operation have bounded limits.
- **Budgeted retries:** retry only transient errors on idempotent evaluation calls, with bounded attempts and jitter/backoff.
- **Circuit breaker:** when the remote PDP repeatedly fails, stop sending traffic down the broken path; circuit-open means **authorization unavailable**, not ALLOW.
- **Bulkhead:** isolate resources/pools for critical endpoints or workloads so batch exports do not exhaust all PDP connections.
- **Backpressure/load shedding:** limit concurrency and return 503 when safe service capacity is exceeded.
- **Connection reuse/service discovery:** avoid DNS/connect churn and remove unready endpoints.
- **Failover capacity testing:** load-test replica/AZ loss; healthy-state replica counts do not prove survival during an incident.

Retries must never be used to "shop for a PDP that returns ALLOW" after one PDP returned DENY. **DENY is a valid decision**, not an error to retry against another instance.

### Distinguishing technical errors from policy decisions

| Return value | Should auto-retry? | Execute business logic? |
|---|---|---|
| Valid `ALLOW` | Not needed just to seek another result | Only if preconditions still hold |
| Valid `DENY` | No | No |
| Timeout/network error | May retry within deadline budget | No without a valid ALLOW |
| Bundle invalid/policy incompatibility | Do not hot-retry continuously; alert and recover version | Never use unverified policies |
| PIP missing/unknown | Block and handle per error contract | No |
| Too many requests/overload | Backpressure and controlled client retries | No while undecided |

Do not blindly apply a single retry policy across both **authorization evaluation** and **business mutations**. Retrying writes may require idempotency keys, transactions, and replay protection distinct from PDP calls.

## 10. TypeScript example: PEP failing safely when the PDP is unavailable

Suppose `PATCH /tenants/{tenantId}/documents/{documentId}` uses a remote PDP. Illustrative policy: the user must have an active membership in the tenant, hold the editor or admin role, and **may only edit drafts they own**.

The code below illustrates the structure using hypothetical interfaces. Token/session authentication has already been verified by middleware, and PIP results come from trusted sources. This is not a complete production implementation.

~~~typescript
type Principal = { userId: string };

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "locked";
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "reader" | "editor" | "admin";
  status: "active" | "suspended";
};

type Decision =
  | { effect: "ALLOW"; decisionId: string; policyVersion: string }
  | { effect: "DENY"; decisionId: string; policyVersion: string };

interface Pdp {
  evaluate(input: {
    subjectId: string;
    action: "document.update";
    tenantId: string;
    membership: Membership;
    resource: DocumentMeta;
  }, options: { signal: AbortSignal }): Promise<Decision>;
}

async function updateOwnedDocument(
  principal: Principal,
  requestedTenantId: string,
  documentId: string,
  input: { title: string; expectedVersion: number },
  deps: {
    memberships: MembershipRepository;
    documents: DocumentRepository;
    pdp: Pdp;
    audit: AuditWriter;
  },
  requestId: string
) {
  validateRequest(input, requestedTenantId, documentId);

  // PIP: never trust client-asserted role/owner/tenant.
  // PIP lookup errors must be distinguished from a valid not-found.
  let membership: Membership | null;
  let document: DocumentMeta | null;
  try {
    membership = await deps.memberships.getVerified(
      requestedTenantId, principal.userId
    );
    document = await deps.documents.findMetadataInTenant(
      requestedTenantId, documentId
    );
  } catch (error) {
    await deps.audit.evaluationError({
      requestId,
      stage: "PIP",
      reasonCode: "ATTRIBUTES_UNAVAILABLE"
    });
    throw new AuthorizationUnavailableError(); // e.g., 503
  }

  if (!membership || membership.status !== "active" || !document) {
    throw new ResourceNotVisibleError(); // e.g., 404
  }

  let decision: Decision;
  try {
    // Per-PDP timeout, must stay within overall request deadline.
    const signal = AbortSignal.timeout(60); // 60 ms illustrative
    decision = await deps.pdp.evaluate({
      subjectId: principal.userId,
      action: "document.update",
      tenantId: requestedTenantId,
      membership,
      resource: document
    }, { signal });
  } catch (error) {
    await deps.audit.evaluationError({
      requestId,
      stage: "PDP",
      reasonCode: "EVALUATION_UNAVAILABLE"
    });
    // Circuit breaker, timeout, network/policy error:
    // NEVER bypass using role claims or cached stale ALLOW.
    throw new AuthorizationUnavailableError(); // e.g., 503
  }

  if (decision.effect !== "ALLOW") {
    await deps.audit.denied({
      requestId,
      decisionId: decision.decisionId,
      policyVersion: decision.policyVersion
    });
    throw new ResourceNotVisibleError();
  }

  // UPDATE must enforce owner, tenant, role, status, and version guards.
  // Never use WHERE id = documentId alone.
  const changed = await deps.documents.updateOwnedDraftIfAuthorized({
    tenantId: requestedTenantId,
    documentId,
    actorId: principal.userId,
    title: input.title,
    expectedVersion: input.expectedVersion
  });

  if (!changed) throw new ConflictOrNotVisibleError();
  return changed;
}
~~~

**Notes for reading the example properly:**

- `AbortSignal.timeout` requires runtime and RPC client support for cancellation propagation; a timeout **does not automatically stop** all underlying transports. Adapters must enforce real signals and deadlines.
- `MembershipRepository`, `DocumentRepository`, `AuditWriter`, and error classes are hypothetical contracts. Auditing must handle failures per business requirements; if an audit record must commit atomically with a mutation, use a transaction/outbox rather than just an external log call.
- `findMetadataInTenant` must be tenant-scoped and never leak data from other tenants. If the PIP returns membership from a stale cache, checking `status` here alone does not prove permissions were revoked on time.
- The example does not implement a local PDP fallback. **If** a system implements fallback, it must verify that the local evaluator uses an allowed policy, current inputs, and equivalent semantics; never hardcode an `ALLOW` fallback.
- Response status codes follow the API contract; when a private object is missing or unauthorized, 404 can conceal existence, but telemetry must distinguish it from PDP/PIP unavailability.
- For other actions, never reuse an `ALLOW` for `document.update` to authorize `document.delete` or `document.share`.

### SQL guard so permissions do not vanish between PDP and database

The PDP returns ALLOW at T1. Ownership or membership can change before the UPDATE at T2. Therefore, the repository should enforce preconditions at write time:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Parameter `$3` is the tenant verified in the PEP flow, `$4` is the authenticated actor, and `$5` is `expectedVersion`. This query reflects the **owner-only policy of the example**; when products have different ACL/ABAC rules, SQL guards must be extended equivalently and tested. **0 updated rows is not success**.

Database-level checks do not replace the PEP/PDP for complex actions, but they mitigate TOCTOU and prevent code paths from acting on stale decisions.

## 11. Readiness, liveness, and zero-downtime deployments

In orchestrated environments, **liveness** and **readiness** serve distinct purposes:

| Check | Question | Recommended behavior |
|---|---|---|
| **Liveness** | Is the process alive and able to make progress? | Restart only when genuinely hung; do not restart-loop because of a flaky PIP |
| **Readiness** | Can the replica serve requests under a safe contract? | Do not accept traffic until a valid policy is loaded and prerequisites are met |
| **Startup probe** | Has startup/bundle compilation finished? | Prevent crash loops during initial loading |
| **Dependency health** | How are the PIP, policy distribution, token validation, and storage doing? | Detailed metrics/alerts and appropriate degradation decisions |

**Do not define liveness as "PIP ping succeeded,"** causing all PDPs to restart simultaneously whenever the database slows down. Conversely, never mark readiness as true if an instance lacks a valid policy bundle yet defaults to returning ALLOW.

During rollout:

1. Provision new replicas with supported policy versions and schemas.
2. Load/validate bundles, verify the PDP contract, and run smoke test fixtures.
3. Add replicas to the load balancer only once ready.
4. Drain traffic, drain connections, and finish in-flight requests before terminating old replicas.
5. Monitor mixed policy versions and compatibility across PEP/PDP/PIP.
6. Maintain controlled rollback capability, especially if the new release changes revocation semantics.

Readiness across all instances can drop to false simultaneously if an overly sensitive dependency check is used. Design probes and health reporting to separate **replica serving capability** from **shared dependency outages**, avoiding restart storms and traffic oscillation.

## 12. Multi-region and disaster recovery: not just copying policies

For region-loss resilience, evaluate:

- **Policy source:** does the standby region have verified and sufficiently fresh artifacts?
- **Permission data source:** are memberships/ACLs/revocations replicated within the accepted RPO?
- **Consistency:** if region A commits a permission revocation not yet replicated to B, is B allowed by policy to return ALLOW?
- **Signing keys/identity:** do JWKS, certificates, and service account/secret rotation work in the new region?
- **Network path:** can PEPs authenticate new PDPs with valid issuer/audience/mTLS?
- **Tenant residency:** do regulations governing where data and attributes are processed permit cross-region failover?
- **Operation replay:** post-failover action retries must have idempotency, guards, and accurate auditing.
- **Rollback safety:** are policies and schema migrations in the new region compatible?

**RTO** is the recovery time objective; **RPO** is the acceptable data loss window during recovery. For permission data, an RPO of "losing a few minutes of permission changes" may be unacceptable because **revocations** get lost. Do not assume data warehouse/analytics RPOs are sufficient for authorization.

Standby models can separate **policy code** (versioned published artifacts) from **dynamic permission data** (membership, ACLs, owners), applying different freshness rules. If permission correctness cannot be guaranteed in the standby region, the safe course is to block affected actions rather than open access.

## 13. SLIs, SLOs, and operational metrics

An HA system needs metrics that avoid "false uptime":

| Metric | Meaning |
|---|---|
| **Decision success rate** | Share of valid evaluations returning trustworthy ALLOW or DENY within deadline |
| **Evaluation error / timeout rate** | Unable to decide due to technical, PIP, bundle, or network errors |
| **Authorization latency p50/p95/p99** | Tail latency under normal load and failover |
| **PEP error/blocked operations** | How many business actions were blocked due to unavailable dependencies |
| **PDP replica readiness / in-flight / queue** | Remaining capacity to absorb load |
| **Policy version skew** | Number of instances running overly old/incompatible versions |
| **PIP freshness/revision lag** | Lag in propagating permission-relevant membership/ACL updates |
| **Revocation propagation lag** | Delay from revocation commit until the system blocks the revoked permission |
| **Authorization evaluations per request** | Detects N+1 patterns overloading the PDP |
| **Fallback invocation rate** | When, why, and on which decision source the system fails over |
| **Audit delivery backlog / integrity** | Whether audit trails are dropped or mandatory events delayed |

### Defining a clear SLI

Illustrative example:

~~~text
decision_availability =
  number of valid authorization evaluation requests
  with a trustworthy ALLOW or DENY within deadline
  -------------------------------------------------
  number of valid authorization evaluation requests received
~~~

A **correct DENY** counts as a successful decision, not an availability incident. A fast timeout returning HTTP 503 does not count as a successful PDP decision. However, 503 can be **safe enforcement behavior** when failing closed is required.

Teams must agree on how to count invalid input, authentication failures, client cancellations, overload, policy compilation errors, and requests rejected before the PEP. API HTTP 2xx rate also cannot substitute for decision availability. Never treat high throughput as proof of proper tenant protection.

A sample SLO might state: "Within the defined measurement window, at least 99.9% of valid evaluations return a trustworthy result within the latency threshold selected by the product team." **99.9% is illustrative only**, not a default standard or guarantee for this module. Proper SLOs depend on business criticality, real traffic, infrastructure capacity, error budgets, and security policy.

### Metrics must not leak sensitive data

- Prefer low-cardinality labels: action family, resource type, PDP mode, error class, policy cohort, AZ/region.
- Never attach high-cardinality raw `userId`, tokens, document IDs, or tenant IDs to histogram labels.
- Traces/audits can use `requestId`, `decisionId`, `policyVersion`, and minimal reference IDs in access-controlled stores.
- Never write raw JWTs, session cookies, OTPs, secrets, document bodies, or sensitive ABAC attributes to general logs.

## 14. Fault injection scenarios and HA testing

Test in authorized environments with synthetic data. Do not merely check "API still returns 200" after killing a PDP: verify **ALLOW/DENY, tenant/owner correctness, and side effects**.

| Scenario | Expected availability outcome | Mandatory security guarantee |
|---|---|---|
| One PDP replica dies | LB routes to healthy replicas | Decisions do not change |
| Loss of one PDP AZ | Other AZs serve within capacity plan | PEP is not disabled during failover |
| PDP times out | Request blocked with appropriate service error | No UPDATE or business-success event emitted |
| PIP membership unavailable | Block membership-dependent actions without trusted source | Do not trust body roles or stale ALLOW |
| PIP replica sync lag after revocation | Follows chosen consistency policy | No ALLOW beyond permitted revocation window |
| New policy bundle fails compilation | Keep valid bundle per procedure or mark unready | Never activate corrupt/default-ALLOW bundle |
| Policy versions v7/v8 produce different results | Controlled canary/rollout per contract | No unplanned permission expansion |
| Revocation patch requires minimum version | Stale replicas isolated | Old versions cannot ALLOW newly forbidden actions |
| Connection lost between PEP and remote PDP | May fail over locally if contract-compliant | Never fall back to hardcoded ALLOW |
| Local PDP active, but ACL store unreadable | Block ACL-dependent actions | Never use unapproved stale snapshots |
| Circuit breaker opens | Fail fast, reduce load on broken backend | Never turn into an ALLOW decision |
| Retry storm under high load | Backpressure/bounded retries | Never drop authorization due to overload |
| Cached decision hit after role downgrade | Hit only if revision still matches | Never continue honoring revoked privileges |
| Tenant A cached result queried in tenant B | Never return cross-tenant data | Tenant boundary verified even on cache hits |
| Document owner changes after PDP ALLOW | Guarded UPDATE rejects mismatch | Never update an object no longer owned |
| Export job runs while PDP is failing | Bounded queue/retry per business rules | Never export data without verified authorization |
| PDP mTLS certificate expires | Invalid connections rejected, alert fired | Never disable service auth to recover |
| Region failover with unreplicated ACLs | Block actions whose permissions cannot be proved | Never use out-of-policy stale permission data |
| Audit sink times out on high-risk change | Transaction/outbox per contract | Never report committed if mandatory audit rolls back |
| Tenants A/B share locally overlapping userId patterns | Exact tenant scoping | Never apply B's role when processing A |
| Read-only public endpoint during PDP outage | May continue if genuinely public | Never accidentally expose private reads/searches/counts |
| Recovery after outage | Replicas load correct version, queues drain | Never replay invalid mutations or double-commit |

### Testing in a clear sequence

1. **Baseline:** verify Alice can edit her own draft in tenant A, and cannot edit Bob's document or tenant B's documents.
2. **Warm/cache:** populate valid ALLOW decisions into caches under legitimate conditions.
3. **Inject:** kill a PDP replica, block RPCs, induce PIP timeouts, inject an invalid policy, or simulate ACL replication lag.
4. **Assert:** permitted requests succeed only where a valid HA path exists; unverifiable requests are blocked; zero cross-tenant or owner bypasses.
5. **State check:** inspect database/outbox to prove DENY/ERROR produced zero business commits.
6. **Observe:** compare decision availability, p95/p99, errors, version skew, queues, and fallback rates.
7. **Recover:** restore replicas/connections and verify load balancing, policy activation, and backlog drainage.
8. **Regression:** keep tests in CI/staging or scoped chaos suites with rollback procedures.

Verifying only that "after killing a pod, the health endpoint still returns 200" **does not prove authorization decision HA**.

## 15. Runbook for authorization service outages

A runbook must clarify responsibilities and actions so operators are never forced under pressure to improvise opening up permissions.

**Detection and triage**

1. Check decision availability SLI, timeout/error rates, p99, and health of PDP replicas and the PIP.
2. Distinguish authentication failures (401), policy DENYs (403/404 per contract), and authorization unavailable (e.g., 503).
3. Inspect recently rolled-out policy bundles/versions, ACL/membership changes, certificates, networking, DNS, and pools.
4. Determine whether the fault is isolated to one AZ, the entire PDP cluster, or a shared PIP dependency.

**Containment and recovery**

1. Keep PEPs **failing closed**; never add `allowOnError` or strip owner/tenant guards.
2. Remove unready replicas and check remaining capacity; avoid creating retry storms via unbounded scaling/restarts.
3. If a new policy caused the outage, roll back to a valid artifact **only if policy permits** and it does not resurrect revoked permissions.
4. If shifting regions, verify permission-data freshness, policy versions, identities, and tenant residency constraints.
5. Monitor traffic recovery, deadline errors, queues/backlogs, and ALLOW/DENY consistency.

**Post-incident**

1. Reconcile audit events, `decisionId`/`requestId`, and business outcomes during the outage window.
2. Hunt for anomalous ALLOWs, PEP bypasses, stale caches, or actions committed post-revocation.
3. Add fault-injection tests and alerts for the observed failure mode.
4. Review SLOs, bottlenecks, RTO/RPO, and update operational documentation.

### Is break-glass the solution?

**Break-glass** is a **separately designed and approved** emergency access flow—not an "authorization off" switch. If genuinely needed by the business, it requires verified identity, least privilege, specific purpose, short duration, policy-mandated approval/step-up, strict tenant/resource scoping, and non-bypassable auditing. Without a pre-controlled emergency flow, **never improvise a bypass during an incident**.

## 16. Common HA mistakes

| Mistake | Why it is dangerous |
|---|---|
| Returning ALLOW on PDP timeout | Infrastructure outage turns into privilege bypass |
| Scaling PDPs while PIP remains a single point of failure | Decision availability does not improve when PIP dies |
| Trusting any valid JWT to modify any object | Missing owner, tenant, ACL, and ABAC checks |
| Treating last-known-ALLOW like a last-known-good policy | Revoked permissions stay effective |
| Retaining old policy bundles forever despite revocation patches | Stale replicas continue ALLOWing forbidden actions |
| Tying liveness to a flaky PIP | Mass simultaneous restarts worsen outages |
| Reporting readiness=true despite policy load failure | Instances accept traffic unable to evaluate safely |
| Retrying DENY across other PDPs | Shopping for an ALLOW wastes load and breaks semantics |
| Ignoring capacity under AZ loss | Multiple replicas still fail under failover load |
| Failing over regions without checking ACL freshness | Unauthorized access after revocations or ownership transfers |
| Keying cache by `userId` without tenant/resource/action | Cross-object and cross-tenant permission confusion |
| Treating all GETs as public during PDP failure | Leaks documents, searches, counts, or exports |
| SLOs measuring only HTTP 200/health | Masks evaluation errors, timeouts, or wrong decisions |
| Logging timeouts as policy DENY | Misleads investigations and hides broken dependencies |
| Auditing business success before transaction commit | Creates false evidence and complicates recovery |
| Testing HA only by killing a pod without checking permissions | Misses BOLA/ABAC bypasses during failover |

## 17. Authorization service HA design checklist

- [ ] Separately define **ALLOW**, **DENY**, and **cannot evaluate**; PEP never executes without a trustworthy ALLOW.
- [ ] Identify high-risk actions and required revocation/consistency guarantees for membership/ACL/resource state.
- [ ] Every entrypoint (HTTP, RPC, worker, batch, export, cache) enforces a tenant/object-scoped PEP.
- [ ] PDP replicas span real fault domains; load balancing, readiness, and N-1/AZ-loss capacity are tested.
- [ ] PIP, policy distribution, and identity verification have separate HA plans with no hidden SPOFs.
- [ ] Policy bundles are immutable, versioned, and verified; canary, rollback, and minimum-version fencing exist where needed.
- [ ] Never use last-known-ALLOW to ride out outages; caches bind full scope, revisions, and invalidation.
- [ ] Timeouts, retry budgets, circuit breakers, bulkheads, and backpressure are configured; errors always fail closed.
- [ ] Local PDP/fallback runs only with contract-equivalent semantics, approved policies, and trustworthy attributes.
- [ ] Mutations include SQL/repository guards for tenant, owner/ACL, status, and version against TOCTOU.
- [ ] Liveness and readiness are separated; avoid coordinated restarts caused by flaky dependencies.
- [ ] SLIs/SLOs track decision availability, latency, errors, freshness, revocation propagation, and version skew.
- [ ] Audits accurately record decisions and outcomes without leaking tokens/PII or conflating ERROR with DENY.
- [ ] PDP/PIP outages, AZ loss, invalid policies, region failover, stale caches, and revocation races are tested with multi-tenant fixtures.
- [ ] Runbooks prohibit uncontrolled fail-open; any break-glass flow is independently designed, approved, and audited.

### Self-check questions

1. Why is scaling PDPs from one to three replicas insufficient for authorization HA if all three share one failing PIP?
2. How does a PDP returning DENY differ from a timeout in terms of HTTP response, logging, and retries?
3. If the remote PDP fails while a local PDP holds a valid bundle, yet membership cannot be refreshed, may the system ALLOW a high-risk operation?
4. How does a last-known-good **policy bundle** differ from a last-known-ALLOW **decision**?
5. Why can publishing policy v8 while one replica still runs v7 become a security risk rather than purely an availability issue?
6. When a role is revoked and a standby region's PIP replica still holds stale data, what requirements must be defined before failover?
7. Can an open circuit breaker be treated as an authorization ALLOW? Why or why not?
8. Why should liveness not directly depend on an external dependency subject to transient failures?
9. How do you test that a PDP timeout does not allow someone else's document to be modified even after the Gateway validates a token?
10. Why cannot a private-document read-only endpoint be freely enabled in degraded mode?
11. What conditions must a safe break-glass procedure satisfy so it does not turn into `skipAuthorization`?
12. Should an HA SLO treat a correct policy DENY as a "successful decision" or "downtime"? Why?

**Key takeaway:** **Authorization service HA** is not "always return ALLOW," but **preserving the ability to make and enforce correct decisions even when components fail**. Protect **subject–action–resource–context** and tenant boundaries at every PEP, build resilient PDP/PIP/policy distribution plans, manage consistency for revoked permissions, bound timeouts and retries, **fail closed** when evidence is missing, and test both availability and authorization correctness.
