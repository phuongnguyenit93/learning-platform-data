# Attribute lookup cost: The cost of fetching attributes during authorization evaluation

## 1. What is attribute lookup cost?

In the **Performance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **attribute lookup cost** is the time, resource, and operational cost of finding, reading, normalizing, verifying, and supplying **the attributes required by an authorization decision**. It is a critical part of the authorization path, particularly in **ABAC** (Attribute-Based Access Control), though it also exists in **RBAC**, object-level permissions (**ACL/ownership**), user–resource relationships, and multi-tenant models.

For example, an API receives a request from Alice:

~~~text
subject: Alice, activeTenant=A
action: report:export
resource: report R17, tenant=A
context: current session, device posture, current time
~~~

To answer whether export is allowed, the PDP may have to fetch Alice's roles, organizational groups, grants on R17, the report's classification, session assurance level, device state, and the policy version. Each value resides in a different source: database, identity directory, authorization store, session service, device/risk provider, or a cache. **Evaluating the policy expression can be very fast, while fetching the attributes feeding that expression accounts for most of the latency.**

Optimizing attribute lookup is a **correctness first, speed second** problem. Avoiding expensive lookups by defaulting to allow, trusting client-submitted attributes, dropping tenant filters, or using revoked grants are insecure optimizations.

### Learning objectives

After this lesson, learners can:

1. Distinguish attribute lookup cost from policy logic execution cost and PEP enforcement cost.
2. Measure and analyze **latency, p95/p99, query count, fan-out, N+1, payload size, cache hit rate**, and cost per attribute source.
3. Design lookups around rule dependencies: **selective/lazy lookup, batching, request-level memoization, bounded parallelism, query pushdown**.
4. Choose caching/TTL/versioning and invalidation aligned with **permission revocation, tenant isolation, and ABAC attribute freshness** requirements.
5. Handle missing, stale, inconsistent, or unavailable attributes using **UNKNOWN/INDETERMINATE and fail closed**, never granting automatically.
6. Write and test a latency-bounded PEP–PDP–PIP pipeline that preserves scope, obligations, and auditing.

## 2. Where are attributes read in an authorization architecture?

A design typically separates responsibilities:

- **PEP (Policy Enforcement Point):** receives the request, requests an evaluation, and enforces PERMIT/DENY, row/field scope, step-up, approvals, and obligations.
- **PDP (Policy Decision Point):** applies RBAC/ABAC/ACL rules to subject, action, resource, and context.
- **PIP (Policy Information Point):** supplies attributes the PDP needs that are not yet available from trusted sources, such as membership, ownership, classification, and entitlement revisions.
- **Policy store / administration:** manages policies, versions, rule order/combining algorithms, and approval gates.

~~~mermaid
flowchart LR
    U[Caller] --> A[API / PEP]
    A --> I[Trusted identity + tenant resolver]
    I --> P[PDP]
    P --> Q[PIP / attribute resolver]
    Q --> R[(Role + relationship store)]
    Q --> S[(Resource + classification DB)]
    Q --> T[Session/device/risk service]
    Q --> V[Versioned attribute cache]
    P --> A
    A --> D[Authorized query or mutation]
    D --> B[(Business data)]
~~~

**A separate PIP service is not strictly required.** PIP is an architectural role: the same retrieval logic may live inside the PDP process, a backend module, or a dedicated service. Separating layers helps measure cost and bound data sources, though adding network hops is not always better.

### Example decision path

~~~text
Authenticate Alice                     2 ms
Read report R17 in trusted tenant      4 ms
Read role/group entitlements           8 ms
Read ACL/ownership                     9 ms
Read report classification             5 ms
Read current assurance/device state   12 ms
Evaluate policy expression             1 ms
Enforce scope and return               3 ms
~~~

These are hypothetical numbers for illustration. If the steps **must run sequentially**, total latency is 44 ms. Latency can drop if lookups are genuinely independent, but **a lookup needing the resource tenant must not run concurrently before the valid tenant/resource is known**. Optimization must follow dependencies rather than dumping all I/O into a single Promise.all.

### A lookup has multiple forms of cost

| Cost type | Example | Consequence |
| --- | --- | --- |
| Network round trip | Calling directory/PIP over HTTP | Increases latency and timeout dependency |
| Database I/O | Reading role grants, group hierarchies, ACLs | Increases DB load, lock contention |
| CPU | Normalizing attributes, resolving role inheritance | Consumes CPU on PDP/PIP |
| Memory | Large role/ACL datasets, multi-tenant caches | Increases memory pressure, GC |
| Serialization | Large JSON/Protobuf payloads | Increases network + parser overhead |
| Fan-out | One decision needs 6 attribute providers | Tail latency dominated by slowest provider |
| Query cardinality | Checking 100 objects by individual ID | N+1 and connection pool bottlenecks |
| Freshness | Fetching revisions, invalidating caches | Extra cost to guarantee revocation |
| Security controls | Scope validation, signed provenance | Must be budgeted rather than skipped |

## 3. Classifying attributes by source, volatility, and trust level

Not all attributes should be fetched the same way or cached for the same duration.

| Attribute | Typical source | Volatility | Stale-usage risk |
| --- | --- | --- | --- |
| Principal ID | Verified session/token | Usually stable within request | Wrong user or session |
| Active tenant/membership | Membership authority | Can change immediately | Cross-tenant access |
| Role grants | Authorization DB | Changes on grant/revoke | Stale Permit |
| Group membership/hierarchy | Directory/relationship store | Varies with org changes | Wrong inherited permissions |
| Object ACL/owner | Resource/ACL DB | Changes on share/transfer | BOLA/IDOR |
| Resource classification | Business DB | Changes via workflow | Restricted data leak |
| Resource status | Business DB | Changes on lock/archive | Action on forbidden state |
| Device posture | Trusted device provider | Can change quickly | Bypassing secure-device requirement |
| Risk signal | Trusted risk engine | Varies with behavior | Abusing Permit from another moment |
| MFA/step-up assurance | Session/challenge authority | Short-lived, possibly one-time | Reusing expired proof |
| Request time/location/purpose | Server/trusted context and policy | Changes per request | Bypassing context limits |
| Policy version / grant expiry | Policy/entitlement authority | On policy changes | Applying outdated policy |

**Never trust an attribute just because it has the right field name.** A client can send tenantId=A, role=Admin, assurance=strong, or resource.classification=public. Those fields are **untrusted claims** until verified by a delegated authority.

### Static, relatively stable, and dynamic attributes

- **Static within a request:** action, normalized resource ID, requestId; can be kept in the verified context.
- **Relatively stable:** department membership, role bindings, ACLs; cacheable if versioning/revocation semantics are clear.
- **Highly dynamic:** one-time step-up, real-time risk score, current policy boundary; usually require fresh lookups or very short expiry with explicit bounds.

**Classifying by volatility does not automatically guarantee freshness.** Even a rarely changed role can be revoked right before a sensitive action. TTLs must reflect security requirements and revocation SLAs, not merely average update frequency.

## 4. Mathematical model of lookup cost

Let:

- **L_base:** pre/post-authorization processing latency (authentication, routing, serialization).
- **L_pdp:** time to evaluate the policy expression once all attributes are present.
- **L_attr,i:** lookup latency for the i-th attribute or attribute group.
- **L_enforce:** cost of enforcing scope/obligations at the PEP.
- **N:** number of lookups actually triggered per request.

If all lookups run sequentially:

\[
L_{\mathrm{total}} \approx L_{\mathrm{base}}+\sum_{i=1}^{N}L_{\mathrm{attr},i}+L_{\mathrm{pdp}}+L_{\mathrm{enforce}}
\]

If a group of **independent** lookups runs in parallel:

\[
L_{\mathrm{attributes,parallel}} \approx \max_i L_{\mathrm{attr},i}+L_{\mathrm{coordination}}
\]

This is a simplified model: network scheduling overhead, connection pools, DNS, caches, retries, and queueing can alter real outcomes. **Do not mechanically add component p95s to derive end-to-end p95**, and do not assume total p99 always equals max component p99. Measure on the same trace/request because random variables are correlated.

### Illustrative calculation example

Suppose an API has three independent lookups after resolving the resource/tenant:

| Lookup | Observed single-request latency |
| --- | ---: |
| Role/group revision | 8 ms |
| Object ACL | 12 ms |
| Resource classification | 10 ms |

If called sequentially, lookups alone take **30 ms**. If truly run in parallel with zero overhead, ideal time is roughly **12 ms**. However, parallelism **increases concurrent calls** to backends, which can cause queueing at peak hours, so real results require measuring p95/p99 under load.

### Cost multiplied by evaluation count

Suppose a list endpoint returns 50 items and each item calls PDP/PIP once with 2 database queries. Then:

~~~text
50 objects × 2 queries/object = 100 queries/request
~~~

At 200 requests/second, without caching or batching, the endpoint can generate **20,000 queries/second** just for authorization. This is a demand calculation, **not** a capacity prediction for any specific database; actual limits depend on query plans, connection pools, indexes, hardware, and other load.

For lists/searches, the right solution is usually to **authorize the collection/query scope first and apply it to the query**, rather than fetching 50 unauthorized items, checking each item, and filtering in the frontend. When some objects need custom policies, query-level filters can be combined with batch object-level decisions.

## 5. Tail latency, fan-out, and performance budgets

Average latency is not enough. An endpoint with a good p50 but high p99 can cause request timeouts or authorization errors during peak hours.

### As fan-out grows

If a request always waits for **all** providers, a single slow source slows down the result. Assuming independent lookups where each provider has a 99% chance of finishing within a threshold, the probability that **all six providers** meet the threshold simultaneously is:

\[
0.99^6 \approx 94.15\%
\]

This calculation illustrates a simple independent model; it is not a real-system SLA forecast. The takeaway: increasing dependencies degrades the reliability and tail latency of the authorization path unless controlled.

### Request-path budget

For example, an endpoint targets 150 ms end-to-end p95:

| Component | Illustrative design budget |
| --- | ---: |
| Authentication, routing, and input normalization | 15 ms |
| Authorization attribute lookups | 35 ms |
| PDP policy evaluation | 10 ms |
| Business query/mutation | 70 ms |
| PEP scope, serialization, and overhead | 20 ms |
| Nominal total budget | 150 ms |

This is a **budget allocation**, not proof that total p95 equals the sum of component thresholds. Measure end-to-end under representative load with trace correlation, and record error/timeout rates alongside.

When the 35 ms budget is missed, analyze **which lookups are actually needed, which source is slow, and whether N+1 or cache misses exist**, instead of disabling ACL checks or raising PDP timeouts indefinitely.

### Concurrency and queueing

As traffic grows, an attribute provider with a 20-connection pool can saturate when 100 API calls fan out to it simultaneously. Batching, bulkheads/concurrency limits, deadline propagation, and pool sizing help stabilize p99. But if a limiter rejects a required lookup, the result must be **unable to decide/do not execute**, never Permit to bypass congestion.

## 6. Measuring properly: controlled instrumentation and tracing

Before optimizing, measure stage by stage:

~~~text
request
  authn.verify                         duration
  authz.resolve.principal              duration
  authz.attribute.lookup.roles         duration / hit / source
  authz.attribute.lookup.resourceAcl   duration / count
  authz.attribute.lookup.classification
  authz.policy.evaluate                duration / version
  authz.pep.enforceScope               duration / filteredItems
  business.query                       duration
~~~

An attribute lookup span/metric should carry **low-cardinality** attributes:

| Field | Example | Note |
| --- | --- | --- |
| attributeGroup | roles, acl, classification, posture | Do not include raw values |
| sourceType | local-cache, distributed-cache, database, remote-pip | Useful for comparison |
| lookupMode | single, batch, snapshot | Detects N+1 |
| resultStatus | ok, not-found, unknown, timeout, error | Distinguishes absent from error |
| policyDomain | reports, billing, admin | Distinguishes workloads |
| actionClass | read, export, grant, delete | Stratifies risk |
| tenantTier | standard, enterprise | Do not use arbitrary tenantId as a label |
| cacheOutcome | hit, miss, stale-rejected, bypass | Measures freshness |
| attributeCount / rowCount | Count of attributes or objects returned | Avoids huge payloads |
| policyVersion | Normalized version if cardinality fits | Can log in bounded traces instead of metrics |

**Do not log secret values, access tokens, OTPs, raw ACLs, or entire user profiles** just for performance analysis. RequestId/traceId can correlate with access-restricted logs; metrics should use standardized labels.

### Measurements needed

- **p50/p95/p99** per provider and for the full authorization decision.
- **Queries per authorization** and **attributes per decision**.
- **Cache hit rate** separately for L1, L2, PIP, and PDP responses; avoid lumping them together.
- **N+1 detection**: multiple lookups matching the same subject/resource pattern in one request.
- **Error/timeout/INDETERMINATE rate**, never optimizing latency by increasing errors.
- **Revocation visibility lag** and policy/ACL version mismatches.
- **Effective data-scope enforcement**: filtered row counts and bypassed paths.
- **Resource usage:** DB connections, queue depth, CPU, heap, serialized bytes.

A change achieving a 20 ms p95 reduction that leaves **cached Permits active past the revocation window** is a security regression, not a successful optimization.

## 7. Building a dependency graph to avoid unnecessary lookups

Policies often have early blocking conditions:

~~~text
Permit report:read if:
  principal is authenticated
  AND report belongs to an accessible tenant
  AND principal has role/capability report:read
  AND (is owner OR has read ACL)
  AND classification matches clearance
  AND obligations are met
~~~

It is not always necessary to load **every** attribute to conclude a denial. For example, if the action is **report:delete** and the principal clearly lacks delete permission per the source of truth, there is no need to call a posture provider for an obligation that only applies to PERMIT. However, short-circuiting is only valid when **policy semantics permit a safe conclusion**.

~~~mermaid
flowchart TD
    A[Trusted principal + requested action] --> B{Action permitted by stable gate?}
    B -- No --> C[DENY without unrelated expensive lookups]
    B -- Unknown --> D[INDETERMINATE: fail closed]
    B -- Yes --> E[Resolve tenant/resource scope]
    E --> F{Resource visible and tenant allowed?}
    F -- No --> G[DENY / not visible]
    F -- Unknown --> D
    F -- Yes --> H[Fetch needed ACL/classification/context]
    H --> I[PDP evaluate full applicable policy]
    I --> J[PEP scope + obligations + outcome]
~~~

### Selective and lazy lookup

Instead of the PIP always fetching roles, 15 group memberships, 30 resource attributes, device posture, and network risk:

1. Identify the **attribute dependencies** of the active policy version.
2. Use trusted selectors (resourceType, action) to pick the policy group.
3. Load only attributes that can affect the decision or obligations within that group.
4. Cache or memoize attributes reused across multiple rules.
5. If additional attributes are needed because a rule takes another branch, fetch them with bounds and freshness checks.

**Never use lazy lookup to skip a mandatory DENY.** For example, in a deny-overrides system, a DENY rule needing classification may still have to be evaluated even after a PERMIT rule has matched. Lookup ordering is an optimization and must never alter the policy outcome.

### Avoid reading the "entire user profile"

If a policy only needs **departmentId** and **roleGrantRevision**, do not load an entire profile containing addresses, birthdates, or other personal data. Using **projections/allowlists** in the PIP reduces payload size, serialization CPU, and data exposure risk.

## 8. N+1 lookups: The classic issue in lists, GraphQL, and batches

An **N+1 lookup** occurs when, after a list query, the application executes one or more attribute queries per item.

~~~typescript
// Inefficient: each report triggers extra network/database lookups.
for (const report of reports) {
  const acl = await aclStore.getForOneReport(report.id, actor.userId);
  const owner = await reportStore.getOwner(report.id);
  // evaluate...
}
~~~

With 100 reports, this pattern can generate 200 separate I/O calls, causing bottlenecks under concurrent list requests.

### Safe batching

~~~typescript
// Resource set already narrowed to the authorized tenant.
const scopedReports = await reportStore.listCandidates({
  tenantId: actor.activeTenantId,
  requestedFilter: sanitizedFilter
});

const ids = scopedReports.map(r => r.id);
const [aclsById, ownersById] = await Promise.all([
  aclStore.getForReports({
    tenantId: actor.activeTenantId,
    actorId: actor.userId,
    reportIds: ids
  }),
  reportStore.getOwners({
    tenantId: actor.activeTenantId,
    reportIds: ids
  })
]);

// Every report must still be checked for proper scope by PDP/PEP.
const decisions = await pdp.evaluateBatch(
  scopedReports.map(report => ({
    subject: actor,
    action: "report:read",
    resource: report,
    acl: aclsById.get(report.id),
    ownerId: ownersById.get(report.id)
  }))
);
~~~

**Security requirements when batching:**

- Batching must bind **tenant, action, actor**, and resource namespace; never accidentally mix tenant A/B data in caches.
- Each returned result maps to a **specific ID**; do not trust array ordering unless the provider guarantees it.
- A missing ACL for an item must not be interpreted as Permit. Distinguish "verified no grant" from "failed to load ACL."
- If there are **mandatory DENYs or item-level ABAC attributes**, the batch evaluator must still evaluate per item.
- Never query thousands of IDs unbounded; chunk requests, limit payload/request size, and avoid DB storms.
- Counts/facets/pagination must be computed over the **authorized scope**, rather than loading everything and filtering on the client.

### Choosing between query-level and item-level authorization

If a policy can be expressed as reliable SQL predicates (**tenant_id**, **department_id**, **ACL EXISTS**), it can be **pushed down** into the database with batch checks for remaining policies. However, if rules depend on dynamic posture/risk or per-item obligations, a simple SQL predicate may be incomplete; define enforcement boundaries clearly.

## 9. Query projection, indexing, and data-source optimization

Database-side optimization often reduces both latency and PIP complexity.

### Querying by tenant and action/subject

~~~sql
-- Illustrative ACL schema; table names, data types, and indexes
-- must be adapted to the real data model.
SELECT resource_id, permission, grant_version
FROM report_acl
WHERE tenant_id = $1
  AND subject_id = $2
  AND permission = 'report:read'
  AND resource_id = ANY($3);
~~~

Parameters tenantId and actorId must come from **verified principal and tenant context**, never trusted from body/query string. The list of resource IDs needs an appropriate size cap.

### Indexes for common lookup paths

~~~sql
CREATE INDEX idx_report_acl_tenant_subject_permission_resource
ON report_acl (
  tenant_id,
  subject_id,
  permission,
  resource_id
);

CREATE INDEX idx_subject_role_tenant_subject_role
ON subject_roles (tenant_id, subject_id, role_id);

CREATE INDEX idx_reports_tenant_status_id
ON reports (tenant_id, status, id);
~~~

These are examples, **not recommendations to create every index immediately**. Indexes increase write amplification and disk usage, and column order must be chosen by selectivity, sort/order, database engine, and actual query plans. Use **EXPLAIN/ANALYZE** or equivalent tools on realistic test data, inspecting index scans, rows scanned, and skew between large and small tenants.

### Reading fewer columns instead of SELECT *

~~~sql
SELECT id, tenant_id, owner_id, classification,
       status, acl_revision, data_revision
FROM reports
WHERE tenant_id = $1
  AND id = $2;
~~~

If the decision only needs the fields above, do not read the entire report body or raw customer data. This **cuts cost and limits sensitive data passing through PDP/PIP**.

### Pushdown is safe only when equivalent to policy

A query filter like **WHERE tenant_id=$1** does not by itself replace object ACLs, classification, and obligations. If using row-level security, ensure tenant context is properly set and cleared per transaction/connection pool and test connection reuse. Query pushdown is **part of enforcement**, not an excuse to remove the PDP or PEP.

## 10. Parallel lookups: Cutting latency without increasing risk

Independent providers can be called in parallel, provided dependency boundaries are set correctly.

~~~text
Phase 1:
  Verify principal / active tenant
  Resolve trusted resource identity and tenant

Phase 2 (parallel when independent):
  Load role/group entitlements
  Load ACL / relationship
  Load classification / resource state
  Load trusted assurance or device posture

Phase 3:
  Verify snapshot/dependency revisions and required attributes
  PDP evaluate
  PEP enforce scope, obligations, audit
~~~

### When must you not parallelize?

- An ACL lookup needs the verified tenant/resource; do not use a client-supplied ID to query a multi-tenant store beforehand.
- A decision depends on **one consistent snapshot** of roles, ACLs, and policy; querying replicas at different versions in parallel can produce a state that never existed.
- A provider with side effects like consuming a one-time step-up challenge cannot be treated as a pure lookup and retried indefinitely.
- A high-risk action requires re-checking permissions in a transaction before commit; parallel reads at request start do not solve TOCTOU.

### Deadlines and cancellation

Lookups should share a **request deadline** and have reasonable timeouts. Once an outcome is determined to be DENY by the algorithm, short-circuiting can cancel unneeded I/O if providers support it; however, do not skip other DENY rules or obligations required by semantics.

If a provider times out, return **UNKNOWN/INDETERMINATE** when that attribute is mandatory for the decision. Never return PERMIT simply because one of three providers responded quickly.

## 11. Request-scoped memoization: Safe reuse within a single request

**Request-scoped memoization** is usually a lower-risk optimization than distributed caching: the same principal, resource/action/context, and source data are reused within a single execution without issuing new lookups.

For example, in one HTTP request, three services all ask "Which groups does Alice belong to?":

~~~text
API controller  -> lookup Alice's groups
Report service  -> lookup Alice's groups
Audit obligation -> lookup Alice's groups
~~~

Instead of three I/O calls, each request has a **request-scoped attribute context** that loads groups once and shares them with subsequent steps. Note:

- The **lifetime** of the memo stays strictly within one request/transaction; never store in a global variable shared across users.
- Keys include at least **authority/source, tenant, subject or resource, attribute group, and relevant context/revision**.
- Never share one actor's cached Promise with another actor due to missing key fields.
- Never permanently cache errors/timeouts and turn missing results into default values.
- A long-running transaction may need a **near-commit recheck** per policy, even if a request-level memo held a valid value earlier.
- Lookups with side effects, such as **consuming a one-time challenge**, must never be memoized as immutable data.

### Per-request memo illustration

~~~typescript
type AttributeResult<T> =
  | { status: "FOUND"; value: T; revision: string }
  | { status: "ABSENT"; revision: string }
  | { status: "UNKNOWN"; reasonCode: string };

class RequestAttributeMemo {
  private readonly entries = new Map<string, Promise<unknown>>();

  getOrLoad<T>(
    key: string,
    loader: () => Promise<AttributeResult<T>>
  ): Promise<AttributeResult<T>> {
    const cached = this.entries.get(key);
    if (cached) return cached as Promise<AttributeResult<T>>;

    const operation = loader().then(
      result => {
        // Do not retain UNKNOWN in memo if the request retries
        // via a defined mechanism; exact behavior depends on contract.
        if (result.status === "UNKNOWN") this.entries.delete(key);
        return result;
      },
      error => {
        this.entries.delete(key);
        throw error;
      }
    );
    this.entries.set(key, operation);
    return operation;
  }
}
~~~

This example only illustrates sharing Promises. In production, **keys must be built by a factory using canonical identifiers**, never accepting arbitrary strings from clients. Additionally, two services within the same request might require different snapshot revisions due to a permission-changing operation; in that case, memoized values must not be reused across versions.

### Balancing optimization and freshness

Memoization eliminates duplicate lookups, yet does not by itself guarantee fresh data. For short read requests where policy allows a start-of-request snapshot, it may fit well. For role grants, policy publishing, or resource deletion, a memo from request start **does not replace checking active authority before commit**.

## 12. Multi-tier attribute caching: TTL, revisions, and invalidation

Caching is powerful for cutting lookup cost, but in authorization it requires an explicit **freshness** policy.

| Cache tier | What is stored? | Benefit | Risk |
| --- | --- | --- | --- |
| Request memo | Attributes within same request | Cuts duplicate lookups, no network | Stale snapshot in long requests |
| In-process L1 | Roles/ACLs/versions with small TTL | Very fast | State drift across instances |
| Distributed L2 | Entitlement/relationship snapshots | Shared across PEP/PDP | Cross-tenant keys, stale data, poisoning |
| PIP/provider cache | Directory/group/classification | Reduces authority load | Depends on unsynchronized source |
| PDP decision cache | PERMIT/DENY + scope + obligations | Cuts both attribute fetch and policy evaluation | Wrong reuse across subject/action/resource/context |

**Attribute caching differs from decision caching.** Caching Alice's group membership does not mean all of Alice's policy decisions can be reused. Decisions also depend on action, resource, tenant, classification, time, and current obligations.

### Semantically complete cache keys

A logical key might contain:

~~~text
HMAC(cacheKeySecret, canonicalEncode({
  namespace: "authz-attrs/v1",
  source: "membership-authority",
  activeTenantId: "tenant-a",
  subjectId: "alice",
  attributeGroup: "effective-roles",
  policyDomain: "billing",
  sourceRevision: "membership-rev-42"
}))
~~~

HMAC in this example is merely an **option to protect cache metadata**; hashing keys does not constitute authorization. Key/value stores still require read/write access control, isolated environments, TLS where appropriate, and provenance checks. Never use tenantId from the body to build a key without verification.

### Versioned keys and revocation

When Alice loses the FinanceExporter role, the transaction updates the grant and increments the **membership/entitlements revision**. New lookups use the new revision, missing entries from the old revision. Crucially, **the revision must be read from a sufficiently consistent authority**. If the PEP reads revisions from a lagging replica, versioned keys can still return revoked permissions.

**Event-driven invalidation** can evict relevant cache entries when ACLs/roles/policies change. However, events may arrive late, duplicate, or out of order; broadcast invalidation should not be treated as an instant revocation guarantee in eventually consistent systems.

### Effective expiry

~~~text
expiresAt = min(
  cacheCreatedAt + configuredTtl,
  sourceValidUntil,
  roleGrantExpiry,
  delegationExpiry,
  nextKnownPolicyBoundary
)
~~~

If a grant is known to expire at 12:00, the entry must not remain valid until 12:05 even if the configured TTL is 10 minutes. When it is unknowable when an attribute might be revoked, the TTL represents a **stale risk window** that must be accepted by the policy/risk owner or backed by invalidation/strong revision checks.

### Caching negative/ABSENT

If the directory returns **ABSENT** and confirms the current source revision, "no group" can be cached within appropriate policy scope. However, **UNKNOWN due to timeout** must never be turned into ABSENT to get a cache hit. Stale negatives also cause bugs right after a user is granted access; grant-visibility SLAs must be tracked alongside revocation SLAs.

### Cache stampedes

When a TTL expires, many requests looking up the same group/ACL may hit the database at once. Use singleflight keyed by the **exact canonical key**, TTL jitter, and concurrency limits. Never coalesce keys across different tenants or source revisions just because they share a role/resource ID.

## 13. PIP contract: Data types, provenance, and verifiability

A PIP that directly returns **a value or null** creates ambiguity:

~~~text
null = no ACL?
null = resource does not exist?
null = no permission to view ACL?
null = provider timeout?
null = database connection error?
~~~

If the PDP interprets every null as an empty list, a policy with negative conditions can become **fail-open**. A clear contract is needed to distinguish present data, verified absence, and unknown state.

### Structured response example

~~~typescript
type TrustedAttribute<T> =
  | {
      status: "FOUND";
      value: T;
      tenantId: string;
      sourceId: string;
      revision: string;
      observedAt: number;
      validUntil: number | null;
    }
  | {
      status: "ABSENT";
      tenantId: string;
      sourceId: string;
      revision: string;
      observedAt: number;
    }
  | {
      status: "UNKNOWN";
      sourceId: string;
      reasonCode: "TIMEOUT" | "UNAVAILABLE" | "INVALID_RESPONSE";
    };
~~~

**FOUND** requires schema and tenant checks, **ABSENT** only means non-existent/no grant when the authority has fully verified it, and **UNKNOWN** indicates insufficient data. An API may represent ABSENT as null internally, provided it has a distinct error channel and never confuses timeout with absent.

### Do not expose full attributes to PEP/responses

The PIP may read sensitive groups, HR relationships, incident flags, or device metadata needed for policy evaluation. The PDP should request only fields in the policy contract and return normalized **decisions, scoped permissions, and obligations**; never expose raw attribute values or sensitive internal reasons to unauthorized callers.

### Retrieving by consistent identifiers

Subject ID, resource ID, and tenant namespace must be canonical—do not mix internal user IDs with mutable emails. When taking subjectId from a token, verify issuer/audience and bind to the right authority before looking up roles.

## 14. Failure modes: Lookup cost must not be traded for fail-open

Common failures:

| Scenario | Safe handling | Mistake to avoid |
| --- | --- | --- |
| Role/ACL authority timeout | INDETERMINATE or non-executing error | "If roles fail to load, Permit as before" |
| Resource not in tenant | DENY/not visible per API contract | Fetch from global DB and return metadata |
| ACL confirmed no grant | DENY if policy requires ACL | Confusing ABSENT with UNKNOWN |
| Device posture unreadable | Block when policy requires posture | Assuming compliant |
| Provider returns invalid schema | Distrust attribute, alert | Arbitrary number/string coercion |
| Two sources at different revisions | Retry/snapshot or fail closed | Mixing old roles with new ACLs into Permit |
| Cache failure/miss | Fresh evaluation or safe error | Default Permit |
| Provider slower than deadline | Bounded timeout + INDETERMINATE | Unbounded retries and pool exhaustion |
| Unknown policy version | Block high-risk actions until verified | Using any old policy |
| Step-up proof used/expired | Do not execute, require valid proof | Long-term caching of mfaPassed=true |

**NOT_APPLICABLE** means "no rule applies"; **INDETERMINATE** means "cannot evaluate reliably." Neither automatically becomes PERMIT. The PEP may return 403/404 on denial or 503 when authorization dependencies are unavailable depending on the API contract; both paths must protect data and side effects.

### Circuit breakers, bulkheads, and retries

Operational techniques that help when semantics are clearly defined:

- **Timeouts** per provider and per overall request; never wait indefinitely.
- **Bulkheads/concurrency limits** so a slow provider cannot stall the entire service.
- **Circuit breakers** to shed load on a failing source; return a safe authorization error when unable to decide.
- **Bounded retries** on transient errors with remaining deadline; never retry side-effecting operations like consuming challenges without idempotency.
- **Hedged requests** can reduce tail latency yet increase load and fit only read-only sources with equivalent snapshots/revisions; do not blindly double every lookup.

**Do not turn stale-while-revalidate into a default PERMIT fallback.** If policy permits stale attributes for low-risk actions, explicitly specify duration, attribute types, and scope bounds; sensitive actions demand higher freshness.

## 15. Attribute consistency and TOCTOU

Cutting latency by fetching roles, ACLs, and policies from three sources in parallel can create a **hybrid snapshot**:

~~~text
T0: Alice has Editor role, report R17 has edit ACL.
T1: Admin revokes Alice's ACL, resourceAclRevision 10 -> 11.
T2: Roles PIP returns T0 snapshot, ACL service returns T1 snapshot.
T3: Policy store returns old policy revision due to replica lag.
T4: PDP evaluates a combination that was never simultaneously valid.
~~~

Not every hybrid snapshot produces a wrong Permit, but lacking a **consistency contract** makes correctness hard to prove.

Options:

1. **Consistent snapshot in the same database/transaction** if permission data shares a source and the DB supports it.
2. **Revision vector/epoch:** read trusted revisions for roles, ACLs, policies, and resources; verify before use. A few isolated revisions prove only partial state and do not automatically guarantee linearizability.
3. **Re-evaluation when dependencies change:** if policy/ACL revisions change during fetch, discard the old result and perform a bounded retry or return INDETERMINATE.
4. **Commit-time recheck:** for sensitive actions, check permissions/versions inside the mutation's consistency boundary.
5. **Bounded staleness:** for low-risk actions, the organization may accept a measured and documented stale window.

### TOCTOU example during role grant

At T0, the PIP returns that Alice holds `user:grant-role`. Before Alice executes the command granting Admin to Bob, Alice's permission is revoked. If the system requires immediate revocation, a cached role from T0 is insufficient. **Recheck and version CAS/locking** in the appropriate transaction or protocol are required before commit. Do not "solve" TOCTOU simply by increasing cache TTL.

### Different read permissions on evaluation data

The PIP may read data needed for policy evaluation that the caller is not allowed to see. That does **not** mean the API may return those attribute contents. The trust boundary between PDP/PIP and PEP/caller must separate **permission to use for evaluation** from **permission to disclose information**.

## 16. TypeScript: Bounded, fail-closed attribute lookup pipeline

The following example illustrates an **architectural pattern**. Interfaces such as roleStore, aclStore, resourceStore, authorizationRevisions, and policyEngine are hypothetical components. Goal: illustrate trust preconditions, valid batching/parallelism, deadlines, and safe outcomes.

~~~typescript
type Principal = {
  id: string;
  activeTenantId: string;
  sessionId: string;
};

type ReportResource = {
  id: string;
  tenantId: string;
  classification: "public" | "internal" | "restricted";
  status: "active" | "archived";
  ownerId: string;
  dataRevision: string;
};

type AuthzSnapshot = {
  policyRevision: string;
  roleRevision: string;
  aclRevision: string;
  resourceRevision: string;
  validUntilEpochMs: number;
};

type AttributeBundle = {
  roles: readonly string[];
  aclActions: readonly string[];
  report: ReportResource;
  assuranceLevel: "standard" | "strong";
  snapshot: AuthzSnapshot;
};

type AuthorizationDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      scope: { departmentIds: string[]; visibleFields: string[] };
      obligations: readonly string[];
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

function unavailable(reasonCode: string): AuthorizationDecision {
  return { kind: "INDETERMINATE", reasonCode };
}

async function decideReportExport(
  actor: Principal,
  untrustedReportId: string,
  deadlineEpochMs: number
): Promise<AuthorizationDecision> {
  // 1. Load resource only within the trusted principal's tenant.
  // Never use client-provided tenantId/body as authority.
  const report = await reportStore.findCandidateWithinTenant({
    reportId: untrustedReportId,
    tenantId: actor.activeTenantId
  });
  if (!report) return { kind: "DENY", reasonCode: "NOT_VISIBLE" };

  // 2. Authoritative snapshot must have consistency matching
  // the risk level. Failures must not be ignored.
  let snapshot: AuthzSnapshot;
  try {
    snapshot = await authorizationRevisions.readTrustedSnapshot({
      actorId: actor.id,
      tenantId: actor.activeTenantId,
      resourceId: report.id,
      action: "report:export",
      deadlineEpochMs
    });
  } catch {
    return unavailable("REVISION_AUTHORITY_UNAVAILABLE");
  }

  // 3. These sources run in parallel only if the contract
  // confirms they are independent and snapshot-compatible.
  const [rolesResult, aclResult, sessionResult] =
    await Promise.allSettled([
      roleStore.readEffectiveRoles({
        tenantId: actor.activeTenantId,
        subjectId: actor.id,
        requiredRevision: snapshot.roleRevision,
        deadlineEpochMs
      }),
      aclStore.readActions({
        tenantId: actor.activeTenantId,
        resourceId: report.id,
        subjectId: actor.id,
        requiredRevision: snapshot.aclRevision,
        deadlineEpochMs
      }),
      sessionAuthority.readVerifiedAssurance({
        principalId: actor.id,
        sessionId: actor.sessionId,
        deadlineEpochMs
      })
    ]);

  if (
    rolesResult.status !== "fulfilled" ||
    aclResult.status !== "fulfilled" ||
    sessionResult.status !== "fulfilled"
  ) {
    return unavailable("ATTRIBUTE_PROVIDER_UNAVAILABLE");
  }

  // Providers must distinguish verified ABSENT from UNKNOWN
  // and verify revision/tenant/schema.
  if (!isVerifiedRoleResult(rolesResult.value, snapshot) ||
      !isVerifiedAclResult(aclResult.value, snapshot) ||
      !isVerifiedSessionResult(sessionResult.value, actor)) {
    return unavailable("ATTRIBUTE_RESPONSE_UNTRUSTED");
  }

  const attrs: AttributeBundle = {
    roles: rolesResult.value.roles,
    aclActions: aclResult.value.actions,
    report,
    assuranceLevel: sessionResult.value.assuranceLevel,
    snapshot
  };

  // 4. If authorization state changed during fetch,
  // do not proceed with an unverified Permit.
  try {
    const isCurrent = await authorizationRevisions.isCurrent({
      snapshot,
      tenantId: actor.activeTenantId,
      actorId: actor.id,
      resourceId: report.id,
      deadlineEpochMs
    });
    if (!isCurrent || Date.now() >= snapshot.validUntilEpochMs) {
      return unavailable("AUTHORIZATION_SNAPSHOT_STALE");
    }
  } catch {
    return unavailable("REVISION_CHECK_UNAVAILABLE");
  }

  // 5. Policy engine uses exact verified attributes.
  // PDP must never accept a client-supplied mfaPassed field.
  return policyEngine.evaluateReportExport({
    subject: actor,
    resource: report,
    action: "report:export",
    attributes: attrs,
    policyVersion: snapshot.policyRevision
  });
}
~~~

### Limitations of the illustrative code

- **Promise.allSettled** does not provide timeouts by itself. Each provider must enforce deadlines/AbortSignal or equivalent and concurrency limits at the source; without bounded timeouts, the pipeline can still hang.
- **requiredRevision** is only useful if the provider actually enforces revisions. Not every directory/service supports snapshots; in those cases, use risk-based TTL/epoch strategies or bypass caching.
- **sessionAuthority** must verify source/expiry and may have separate one-time obligations; reading assurance should not accidentally consume a challenge.
- The example does not fully solve consistency between report metadata and ACLs if they live in separate data stores. For high-risk actions, the PEP may need a **fresh recheck at commit**.
- **Policy expression evaluation** is called only when attributes are valid and trusted; the PDP response must still have its scope/obligations checked by the PEP.
- The `isVerified...` functions must distinguish **confirmed absence of grant** from **unknowable due to error**, checking source, tenant, schema, validity, and revision.
- The function returns INDETERMINATE so the PEP layer decides public error mapping; **it can never return PERMIT on error**.

### PEP still must enforce

~~~typescript
async function exportReport(
  actor: Principal,
  reportId: string,
  deadlineEpochMs: number
) {
  const decision = await decideReportExport(
    actor, reportId, deadlineEpochMs
  );
  if (decision.kind !== "PERMIT") {
    throw mapAuthorizationDecisionToSafeError(decision);
  }

  await enforceCurrentRequestObligations(
    actor, reportId, decision.obligations
  );

  // Only rows/fields within the granted scope.
  return reportExportService.createScopedJob({
    actorId: actor.id,
    tenantId: actor.activeTenantId,
    reportId,
    departmentIds: decision.scope.departmentIds,
    visibleFields: decision.scope.visibleFields
  });
}
~~~

For **asynchronous exports**, the worker must verify provenance, tenant/scope, and **re-authorize at execution time** if required by policy, rather than blindly trusting a cached decision from job creation. The code above does not replace that step.

## 17. Lookups for lists and database-level filtering

A request to **list 1,000 reports** may need permission checks across many objects. There are three strategies, each suited to specific rule sets:

**A. Per-object PDP:** Clear logic, but prone to N+1 without batching; useful when permissions depend on complex per-item attributes.

**B. Batch PDP:** One decision call over many objects, with the PIP returning attributes in a tenant-namespaced map; cuts round trips while preserving per-object logic.

**C. Query-level authorization/filter pushdown:** Policy is translated into predicates executed by the database/search engine, e.g., tenant, role, ACL EXISTS, and department scope. Fits when **equivalence** with enforced policy can be proven and sorting, pagination, and counts are handled accurately.

Example SQL expressing part of a policy:

~~~sql
SELECT r.id, r.title, r.classification
FROM reports AS r
WHERE r.tenant_id = $1
  AND r.status = 'active'
  AND (
    r.owner_id = $2
    OR EXISTS (
      SELECT 1
      FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = $2
        AND a.permission = 'report:read'
    )
  )
ORDER BY r.id
LIMIT $3 OFFSET $4;
~~~

**Warning:** the query above does not express clearance, time, posture, or data-scope conditions for every policy; it may only serve as a **candidate filter** if remaining conditions are enforced before data is returned. If paging occurs before authorization, totalCount and page results can leak or be wrong. With SQL RLS, test tenant context and actual database role privileges.

### Effective strategies are often hybrid

1. Use a **tenant filter** from the trusted principal so cross-tenant data is never read.
2. Push down the portion of policy accurately expressible in the query.
3. Batch remaining attributes such as clearance/relationship snapshots.
4. Have PDP/PEP check individual resources if needed and enforce obligations.
5. Compute counts/facets/exports from the **authorized scope**, not from the unfiltered source set.

The difference between **pre-query filtering** and **filtering after fetching data** is not just performance; it also bounds what assets the service accidentally pulls into memory/caches/logs and limits metadata exposure risk.

## 18. Distributed data, multi-region, and permission synchronization

In multi-region systems, roles may live in region A's authority, ACLs in region B's database, and an API's PDP in region C. This increases:

- Cross-region network latency.
- Likelihood of replica lag after grants/revocations.
- Cost of synchronizing epochs/invalidations.
- Policy version differences across PDP instances.
- Partial outage scenarios, leaving some attribute providers slow or missing data.

### Architecture choices by assurance level

| Architecture | Benefit | Conditions/risks |
| --- | --- | --- |
| Central PDP + central PIP | Single unified evaluation source | Cross-region latency, availability |
| Regional PDP + synchronized attributes | Low regional latency | Must manage lag/versioning, revoke SLA |
| Local snapshots + short TTL | Many fast decisions | Stale window unless revalidated |
| Central strong-read for high-risk | Higher freshness for sensitive mutations | Higher network cost and authority load |
| Policy compilation/query pushdown | Fewer round trips | Must prove equivalence, versioning, and scope |

No architecture is universally best. If policy requires **revoking admin permission immediately before commit**, prioritize consistency matching that requirement rather than optimizing p99 with eventual-replica reads. For low-sensitivity aggregate reports, an approved stale window may improve availability.

### Never share caches across tenants blindly

In region B, two tenants may share identical local user IDs or resource IDs. Cache and attribute namespaces must include tenant, source/realm, and resource type; never let a PERMIT entry or group membership from tenant A be used for tenant B.

## 19. Capacity planning and bounding fan-out

Attribute lookups cost not only time but also **total resource operations**:

~~~text
requests_per_second × avg_lookups_per_request
   = expected_attribute_lookup_rate
~~~

Suppose 500 API requests/second, each averaging 4 provider calls, yields **2,000 attribute calls/second** before retries or caching. Adding 2 retries on every timeout can rapidly amplify peak load right when providers are already overloaded.

Mechanisms to consider:

- Bounded batch requests by tenant/actor/source; prevent huge batches from clogging queues.
- Appropriate pool sizes and connection limits for both databases and PDP/PIP.
- Retries with backoff/jitter and a **global deadline**; never open unbounded retry loops.
- Isolate high-risk and low-risk workloads where appropriate so low-priority requests do not starve role-grant checks.
- Rate limiting/optimization at the API before expensive I/O, verifying callers and never replacing authorization with limiters.
- Monitor pool utilization, queue time, timeouts, and batch size distributions.
- Verify that missing attributes do not trigger cascading fallback calls across many backup providers.

**Do not achieve "availability" by skipping authorization.** When a mandatory provider is overloaded, protected actions may need to return a safe error and emit metrics/alerts, rather than unconditionally accepting stale roles/ACLs.

## 20. Designing benchmarks and measuring optimization impact

To compare attribute lookup before and after optimization, you need a **representative workload** and clear test conditions.

### Test dataset

Build synthetic data reflecting production patterns:

| Data dimension | Minimum sample set | Reason |
| --- | --- | --- |
| Tenant size | Small, medium, large | Indexes/caches behave differently by cardinality |
| Subjects | Single-role, multi-role, nested-group users | Detects fan-out/hierarchy costs |
| Resources | 1 object, 100 objects, 1,000 objects | Detects N+1/batch limits |
| ACL | Owner, direct grant, inherited grant, no grant | Measures relationship complexity |
| ABAC | Classification, device posture, assurance, expiry | Compares static vs. dynamic attributes |
| Decisions | PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE | Avoids benchmarking only happy paths |
| Cache | Cold, warm, high miss, just-revoked | Evaluates miss/stale correctness |
| Failure | Timeout, partial provider outage, invalid schema | Measures fail-closed under load |
| Operations | Read, search, bulk, export, grant-role | Different risk levels and execution paths |

There must be **at least two tenants, two users with the same role but different ACLs, and many objects across tenants**. If benchmark data only has authorized users, an optimization causing cross-user/cross-tenant Permits may still appear to return valid results.

### Measurement procedure

1. **Lock the security oracle:** Define expected inputs and outcomes per the approved policy, including scopes and obligations.
2. **Record baseline:** Collect end-to-end p50/p95/p99, PIP spans, query counts, CPU/memory, errors, and cache outcomes before optimization.
3. **Hold variables steady:** Keep policy version, dataset, concurrency, request mix, hardware/network, and test windows consistent where possible.
4. **Controlled warm-up:** Measure cold cache and steady-state warm cache separately; never blend them to claim representative hit rates.
5. **Change one mechanism at a time:** e.g., batch ACLs first, then indexing, then selective lookups; changing everything at once obscures where gains came from.
6. **Run concurrent load:** Observe p95/p99 and DB queue time across concurrency levels, not just single-request latency.
7. **Check security equivalence:** Compare decisions, scopes, obligations, policy versions, and outcomes before/after.
8. **Test revocation and faults:** Revoke mid-warm-cache, inject timeouts, update policies, run mixed versions, and test workers.
9. **Report trade-offs:** How much latency and cost dropped, how much cache memory rose, and whether freshness/revocation SLAs still hold.

**Do not put real customer data into benchmarks** without proper processing bases and access controls. Synthetic data with realistic distributions can outperform a production snapshot containing PII.

### Illustrative benchmark table

The numbers below are **hypothetical for presentation guidance**, not measurements of a real system:

| Version | Authz p50 | Authz p95 | Authz p99 | DB queries/request | Revocation result |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline N+1 | 80 ms | 220 ms | 420 ms | 101 | Compliant with policy |
| Batch ACL | 32 ms | 85 ms | 150 ms | 4 | Compliant with policy |
| Batch + projection + safe cache | 18 ms | 50 ms | 105 ms | 2 | Verified compliant with policy |
| Cache skipping revision check (unacceptable) | 12 ms | 25 ms | 40 ms | 1 | **Stale Permit after revoke** |

The last row illustrates an **invalid "optimization"**: achieving great latency while breaking authorization. Never select a solution solely for having the lowest p99.

## 21. Test matrix for attribute lookup cost and authorization correctness

Tests should cover **performance**, **data freshness**, **decision correctness**, and **enforcement** simultaneously.

| Test | Expected |
| --- | --- |
| Single request uses role three times | Request memo cuts duplicate lookups, decision unchanged |
| 100 resources with distinct ACLs | Batch lookup replaces N+1 while every object is still checked |
| Two users with same role, different ACLs | No cross-subject Permit/ACL sharing |
| Two tenants with identical local resource IDs | No reading/caching wrong data |
| Large list/search query | Correct tenant/row/field scope before returning counts/facets |
| Cache miss | Calls valid authority, never auto-Permits |
| Cache hit matching revision | Uses valid attributes and still enforces obligations |
| New grant after ABSENT cache | Does not hold stale negative past SLA |
| Role revoke after warm cache | Does not hold stale Permit past SLA |
| ACL/ownership changed | Resource/ACL revision invalidates old entry |
| Classification changed to restricted | Clearance decision from old state not reused |
| Device posture changes compliant to noncompliant | Permit from old context not retained |
| Step-up proof expired/consumed | Proof not cached as long-lived permission |
| Role store returns verified ABSENT | Policy decides accordingly, not confused with timeout |
| Role store timeout | UNKNOWN/INDETERMINATE, no execution |
| Provider returns wrong schema or tenant | Untrusted data blocked |
| Multi-source revision mismatch | Invalid snapshot not combined into Permit |
| Parallel provider calls | Preserves dependencies and consistency, no unbounded fan-out |
| Connection pool exhausted | Bounded timeout + fail closed, metrics emitted |
| Policy version changes | Wrong-version attribute/decision caches unused |
| Multi-region replica lag | Behavior matches revocation SLA and risk policy |
| High-risk commit after revoke | Recheck/version CAS blocks if invariant requires |
| Batch returns missing ACL item | Missing row not treated as grant |
| PEP receives Permit for scope D1 | Does not return D2 or forbidden fields |
| One provider slow | Mandatory lookup not skipped to return Permit |
| Retries/circuit breaker | No double-consumed challenges or fail-open |
| Tracing | Measures lookup latency/cache misses without logging tokens, secrets/PII |

### Example test that batching does not alter results

~~~typescript
it("batches ACL lookups without broadening a report's scope", async () => {
  await fixture.createTenant("tenant-a");
  await fixture.user("alice", "tenant-a", ["Analyst"]);
  await fixture.createReports([
    { id: "R1", tenantId: "tenant-a", department: "D1" },
    { id: "R2", tenantId: "tenant-a", department: "D2" },
    { id: "R3", tenantId: "tenant-a", department: "D1" }
  ]);
  await fixture.allowReportAcl("alice", "R1", "report:read");
  await fixture.allowReportAcl("alice", "R3", "report:read");
  await fixture.clearCachesAndMetrics();

  const response = await api.as("alice").get("/reports");

  expect(response.status).toBe(200);
  expect(response.body.items.map(
    (item: { id: string }) => item.id
  )).toEqual(["R1", "R3"]);
  expect(response.body.items.some(
    (item: { id: string }) => item.id === "R2"
  )).toBe(false);

  // Assert batch call count matching actual architecture:
  expect(await fixture.metrics.aclBatchCallsForLastRequest())
    .toBeLessThanOrEqual(2);
});
~~~

Tests must reflect the **real sort/pagination contract**; e.g., expecting R1, R3 in ascending ID order. If the API does not guarantee order, compare sets instead of sequence. Measuring batch call counts does not replace asserting that **R2 is not returned**.

### Provider outage and fail-closed test

~~~typescript
it("does not turn an unavailable classification into public access", async () => {
  await fixture.report({
    id: "R17",
    tenantId: "tenant-a",
    classification: "restricted"
  });
  await fixture.user("alice", "tenant-a", ["Analyst"]);
  await fixture.failClassificationProvider("TIMEOUT");
  await fixture.clearDecisionCaches();

  const beforeJobs = await fixture.exportJobsFor("alice");
  const response = await api.as("alice").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.exportJobsFor("alice")).toEqual(beforeJobs);
  expect(await fixture.exportFilesFor("alice")).toHaveLength(0);
});
~~~

**Test code is pseudocode**; fixture/metrics helpers must be implemented for the environment. A system may fetch classification directly from the business DB rather than a separate provider; injected faults must hit the **actual source the PDP uses**. At production gates, assert specific contract error codes rather than just 4xx/5xx.

### Revocation test after cache warm-up

~~~typescript
it("rejects a stale attribute cache after ACL revocation", async () => {
  await fixture.allowReportAcl("alice", "R17", "report:read");
  const warm = await api.as("alice").get("/reports/R17");
  expect(warm.status).toBe(200);

  const revision = await fixture.revokeReportAcl(
    "alice", "R17", "report:read"
  );
  await fixture.awaitAuthorizationRevisionVisible(revision);

  const after = await api.as("alice").get("/reports/R17");
  expect([403, 404]).toContain(after.status);
  expect(await fixture.metrics.stalePermitExecutions()).toBe(0);
});
~~~

**awaitAuthorizationRevisionVisible** should use an ack/revision watermark or committed consistency condition, not an arbitrary sleep. If policy requires immediate revocation, tests must also run concurrent scenarios before commit; waiting until invalidation completes does not prove "no stale window exists."

### Testing missing vs. unknowable data

Separate at least three cases:

~~~text
CASE A: ACL provider returns FOUND([report:read]) -> consider PERMIT
CASE B: ACL provider returns verified ABSENT -> no ACL grant
CASE C: ACL provider times out -> UNKNOWN, must not be treated as ABSENT
~~~

This protects both **correctness** and **metrics**. If A/B/C are all coerced into an empty array and cached, later outage investigations can barely tell whether the service truly lacked permission or failed to fetch data.

## 22. Hands-on scenario: Reporting SaaS with slow attribute lookups

A SaaS system has:

| Component | Hypothetical data |
| --- | --- |
| Tenants A and B | Strict per-tenant isolation of all data |
| Alice | Tenant A Analyst, has ACLs on some reports and only D1 |
| Bob | Tenant A Analyst, different ACLs from Alice |
| Carol | Tenant A FinanceExporter, needs step-up for report:export |
| Dave | Tenant B TenantAdmin, has no permission on tenant A reports |
| List reports API | Returns 100 candidate items before checking object ACLs |
| PIP | Role lookup 8 ms, ACL lookup 12 ms, classification lookup 10 ms |
| Policy | Depends on tenant, role, object ACL, classification, and assurance |
| New cache | Proposed key using only role and resource type |

The team notices the list reports endpoint has high p95. Engineers propose "cutting lookups by skipping ACLs for the Analyst role" or "caching one Permit for all Analysts." Analyze:

### Questions

1. If each report triggers a **sequential** 12 ms ACL lookup, what is the nominal total ACL lookup latency for 100 reports?
2. If converted to a single batch ACL query, is it guaranteed to take exactly 12 ms?
3. Why could caching by role=Analyst + resourceType=report expose Alice's R17 to Bob?
4. Why must tenantId be included in queries and cache keys?
5. If report R17 just changed classification to restricted, is the previously cached Permit still safe?
6. Can the classification lookup be skipped when the caller's role lacks report:read?
7. If the role provider returns UNKNOWN due to timeout, may a cached Permit from an earlier request be used?
8. If the three lookups role (8 ms), ACL (12 ms), and classification (10 ms) are independent, what is the **ideal** time reduction when running in parallel vs. sequentially?
9. The API's p95 drops sharply after caching, yet stale Permits appear after revocation. Can this be released?
10. When exporting via a worker, why is optimizing lookups at the API insufficient?
11. Which metrics prove an optimization works beyond average latency?
12. Propose an optimization roadmap that preserves RBAC/ABAC/tenant/object authorization.

### Answer hints

1. **100 × 12 ms = 1,200 ms** for sequential ACL lookups alone, excluding role/classification, business queries, or overhead.
2. **No.** Batching has its own latency depending on ID count, indexes, payload, load, and connection pools; the gain is reducing round trips and avoiding N+1, which must be benchmarked.
3. **ACLs are per user/object.** Sharing the Analyst role does not grant access to every report; caching without distinguishing specific subject/resource causes cross-user bypasses.
4. Tenant is an access boundary. Omitting it can lead to cross-tenant queries, cache collisions, or leaked counts/metadata.
5. No if the new policy requires higher clearance; a resource/classification revision or proper cache invalidation/fresh check is required.
6. **Possibly**, if policy semantics permit concluding DENY from a trusted action gate without inspecting other rules; must not skip an influential mandatory deny/obligation.
7. **Not by default.** UNKNOWN means insufficient data; stale fallback is allowed only under an explicit risk-acceptance policy, never as Permit for high-risk actions.
8. Sequential **30 ms**, ideal parallel **12 ms**, saving **18 ms** on the illustrative request; real executions incur overhead and tail latency.
9. **No**, if the revocation SLA is violated. Latency optimization must be backed by proof that authorization semantics remain intact.
10. Workers may run with broad infrastructure privileges and drop the initiating actor/data scope; scope must be preserved and revalidated per policy.
11. p50/p95/p99, DB queries/request, calls/provider, cache hit/miss, errors/timeouts, INDETERMINATE, consistency lag, memory, and source load.
12. Measure baseline -> identify N+1 -> batch ACLs -> projection/indexing/query pushdown -> bound fan-out/parallelize by dependency -> versioned memo/caching -> test permissions/revocation/failures -> rollout with monitoring.

## 23. Anti-patterns in attribute lookup cost

### 23.1. "If attributes fail to fetch, let it through"

Provider errors make code return Permit to preserve availability. This is a **fail-open authorization bypass**, not an optimization. Return UNKNOWN/INDETERMINATE and have the PEP halt the protected action.

### 23.2. Caching one response by generic role

Turns a **per-subject/resource/tenant/context** decision into a blanket permission for the Analyst role. BOLA and cross-tenant breaches can occur. Keys must capture all dependencies, or cache attributes/decisions within proven compatible scopes.

### 23.3. Using one long TTL for every attribute type

Roles and classifications may change infrequently, but step-up grants or device posture are highly volatile. TTLs must follow attribute type, risk, expiry, and revocation SLA; high-risk actions may need to bypass caching.

### 23.4. Parallelizing all lookups without checking dependencies

Calling ACLs with a client-supplied resource ID before verifying tenant. Wastes queries and risks metadata leaks or consistency mismatches. Parallelize only **independent lookups within valid trust boundaries**.

### 23.5. Loading all groups and ACLs for every action

The PIP reads unused data, raising CPU/network cost and PII exposure. Use policy dependency maps, selectors, and projections.

### 23.6. Batching while dropping per-item scope

Fast batch query, yet PDP/PEP gives all resources the same Permit. Batching only optimizes I/O; **it does not alter per-object permissions**.

### 23.7. Querying the whole tenant then filtering in the frontend

Leaks data into responses, caches, counts, or search indexes. Push tenant/ACL/data scope into queries where appropriate; verify policy equivalence.

### 23.8. Evaluating performance solely by cache hit rate

A high hit rate can mean serving revoked Permits. Measure freshness/revocation lag, policy correctness, effective scope, and fault injection.

### 23.9. Confusing ABSENT with UNKNOWN

Verified absence of a grant differs from failing to read a grant due to timeout. The PIP contract must include clear status and reason codes.

### 23.10. Increasing retries to "reduce errors"

Overloaded providers saturate further under unbounded retries. Use bounded deadlines, backoff, circuit breakers/bulkheads, and never default to Permit.

### 23.11. Treating read replicas as an absolute "current" source

Replica lag after revocation still returns old entitlements. Match consistency to risk; high-risk commits require a sufficiently strong check source.

### 23.12. Reusing request memos across high-risk transactions

A user is revoked between check and commit while the request memo still holds old roles. Revalidate/version CAS/lock at commit when policy requires.

### 23.13. Dropping audits to cut latency

For admin actions or exports requiring mandatory auditing, skipping audits creates investigative gaps. Transactional outboxes or contractually durable async ingestion can be used, but never mark COMMITTED before durability requirements are met.

### 23.14. Comparing mismatched benchmarks

Comparing a cold-cache baseline against a warm-cache candidate while changing datasets and concurrency simultaneously and claiming improvement. Document methodology and hold the security oracle constant.

## 24. Checklist for implementing safe lookup optimization

- [ ] Maintain an inventory of attribute sources, owners, data types, read permissions, and consistency contracts.
- [ ] Separate PIP lookup, PDP evaluation, and PEP enforcement costs; trace step by step.
- [ ] Measure end-to-end p50/p95/p99, provider p95/p99, query counts, fan-out, memory, payloads, and errors.
- [ ] Test workloads varying tenant size, object counts, roles, ACLs, ABAC, cold/warm cache, and failures.
- [ ] Map policy dependencies before optimizing; never drop mandatory attributes just because they are slow.
- [ ] Use trusted principal/tenant/resource context; never trust client-asserted role/MFA/risk attributes.
- [ ] Distinguish FOUND, verified ABSENT, and UNKNOWN in the PIP contract.
- [ ] Design query projections, indexes, and batches by actor/action/tenant/resource; eliminate N+1.
- [ ] Consider query-level predicate pushdown while preserving full object/row/field scope and obligations.
- [ ] Parallelize lookups only for independent dependencies, compatible snapshots, and bounded concurrency/deadlines.
- [ ] Ensure request memoization never shares across subjects, tenants, or revisions and never replaces commit-time rechecks.
- [ ] Give distributed caches namespaces, complete keys, provenance, TTLs, and invalidation/versioning aligned with SLAs.
- [ ] Ensure role/ACL revocations, policy/classification changes, or grant expirations never leave stale Permits valid past limits.
- [ ] Ensure cache misses, provider timeouts, and inconsistent schemas never create fail-open paths.
- [ ] Keep verifying step-up, approvals, authorization freshness, idempotency, and auditing on all sensitive actions.
- [ ] Ensure workers, bulk endpoints, GraphQL, search, and exports preserve tenant/scope during lookup optimization.
- [ ] Include integration tests for cross-user/cross-tenant, data scope, stale Permits, UNKNOWN, and multi-instance behavior.
- [ ] Run post-optimization benchmarks holding the security oracle fixed under load, documenting consistency/latency trade-offs.
- [ ] Monitor revocation lag, PDP/PIP timeouts, fallbacks, cache version mismatches, and authorization anomalies.
- [ ] Review optimizations by risk level; never ship if security invariants or revocation SLAs regress.

**Remember:** **Attribute lookup cost** is the cost for the PDP to obtain **trustworthy and sufficiently fresh attributes** for decisions by subject, action, resource, and context. Performance can improve via **selective lookups, projections, batching, query pushdown, memoization, parallelism, and controlled caching**, yet every optimization must preserve **RBAC/ABAC, ACLs, tenant isolation, data scope, obligations, fail closed, and revocation semantics**. Measure p95/p99 alongside authorization correctness; a fast decision built on wrong or stale attributes is not a success.
