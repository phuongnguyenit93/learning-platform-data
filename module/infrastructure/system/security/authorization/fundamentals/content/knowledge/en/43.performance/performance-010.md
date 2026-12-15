# Performance without weakening policy

An API may need to check permissions before thousands of requests per second. If every permission check queries the database, calls a policy service, and loads full resources, latency can climb steeply. However, **improving performance must never turn a request that ought to be denied into an allowed one**.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, authorization is decided from **subject, action, resource, and context**. RBAC defines permissions by role, ABAC evaluates attributes, object-level permissions check individual records, and tenant checks prevent cross-customer access. Performance optimization must preserve these server-side boundaries, even when cutting data reads, reusing results, or pushing logic down to the database.

This lesson asks the practical question: **How can permission checks run faster while every Allow/Deny decision remains accurate, revocable, and auditable?**

## 1. Define security invariants before optimizing

Before measuring timing, write down what **must never change** regardless of caching, batching, or query optimization.

| Invariant | Operational meaning |
| --- | --- |
| **Complete mediation** | Every path executing a protected operation must pass through a Policy Enforcement Point (PEP), including APIs, background jobs, exports, and bulk operations. |
| **Default deny** | Without a matching Allow policy, or when essential data is missing or permissions cannot be evaluated, the action must not execute. |
| **Trusted identity** | Principals come from verified credentials/sessions. Client-asserted headers/bodies must never replace authentication. |
| **Exact subject – action – resource – context** | `document:read` does not imply `document:delete`; permission on document A does not transfer to B. |
| **Tenant isolation** | Roles and memberships must stay tenant-scoped; tenant constraints apply to queries, updates, and aggregations alike. |
| **Revocation rules** | When roles, ACLs, account statuses, or policies change, the window during which stale permissions remain usable must be defined and enforced. |
| **Respect policy combining algorithms** | For example, if the system uses `deny-overrides`, a matching Deny policy still beats Allow policies; never return Allow merely upon finding an early match. |
| **Verification evidence** | Optimization changes require correctness tests and privilege-escalation tests, not just timing benchmarks. |

Crucially, **decision semantics must be specified first**. If policy mandates immediate effect upon revocation, an Allow cache living for 60 seconds is wrong regardless of how high the cache hit rate is. If policy accepts a defined maximum revocation delay, caching is valid only when it truly obeys that limit and supporting safeguards.

Distinguish clearly: **authentication** verifies identity/credentials; **authorization** checks permission for actions and resources. Caching authentication results never grants a free pass to skip current authorization evaluation.

## 2. Where does authorization performance usually slow down?

An authorization decision can involve multiple stages:

~~~mermaid
flowchart LR
    A["Request"] --> B["Server-side PEP"]
    B --> C["Verify credential"]
    C --> D["Load membership,<br/>roles, policies"]
    D --> E["Load resource,<br/>ACL, context"]
    E --> F["PDP evaluates policy"]
    F --> G{"Allow?"}
    G -->|Yes| H["Execute operation<br/>within allowed scope"]
    G -->|No| I["Deny"]
~~~

Costs commonly stem from these causes:

1. **N+1 queries:** A list of 100 documents triggers 100 membership checks and 100 ACL reads instead of set-based queries.
2. **Remote PDP latency:** Every call to the policy decision service pays network, TLS, serialization, timeout, and queue overhead.
3. **Repeated policy evaluation:** Policy DSLs are parsed/compiled per request; role inheritance or action groups are resolved repeatedly.
4. **Missing indexes:** Membership/ACL lookups by `(tenant_id, subject_id, resource_id)` end up scanning many rows.
5. **Checking after over-fetching data:** APIs fetch all records and filter in the application layer; wasting resources and risking leaked counts, pagination, or transient data.
6. **I/O and logging:** Synchronous logging on every rule match, loading oversized claims/attributes, or calling multiple services when attributes could be fetched together.

Do not assume the policy engine is the bottleneck. Before making changes, separately measure authentication, membership queries, resource queries, policy evaluation, network round trips, and business operations. The right optimization path depends on which piece dominates p95/p99.

## 3. How to prioritize optimizations while preserving policy

A generally safe sequence is:

1. **Keep checks server-side**, using the same canonical action set and policy semantics across all endpoints.
2. **Cut unnecessary I/O:** fetch only attributes needed for decisions; add appropriate indexes; batch membership and ACL queries.
3. **Reuse trusted data within a single request:** avoid loading the same role/policy twice when data cannot change mid-request.
4. **Compile/structure policies once per version:** parse DSLs, normalize action groups, and index by role/action/resource type at policy publish time.
5. **Apply set-based and database-level checks:** filter records by tenant and permission conditions proven equivalent to policy.
6. **Cache across requests only after defining correctness, freshness, invalidation, and uncacheable cases.**
7. **Re-measure both performance and Allow/Deny outcomes** under concurrent permission changes, infrastructure failures, and heavy load.

Never start by skipping authorization on read endpoints, feeding frontend `isAdmin` flags into decisions, or caching Allows indefinitely. Those alter security behavior rather than merely cutting execution time.

## 4. Batch authorization and set-based checks

### 4.1. Avoiding N+1 when listing records

Suppose a user calls `GET /tenants/t1/documents` and the system finds 200 documents. Naive, costly approach:

~~~ts
// Anti-pattern illustration: each document queries permissions individually.
const documents = await documentRepository.listAllByTenant(tenantId);

const visible = [];
for (const document of documents) {
  const membership = await membershipRepository.find(
    principal.id,
    tenantId
  );
  const canRead = await authorizationService.canRead(
    principal,
    membership,
    document
  );
  if (canRead) visible.push(document);
}
~~~

The same membership is fetched 200 times; per-object evaluation can generate hundreds of database round trips. You can improve this by loading membership once and batching PDP inputs:

~~~ts
const membership = await membershipRepository.findActive({
  subjectId: principal.id,
  tenantId,
});

if (!membership) return []; // No membership means no data.

// Resources remain tenant-bound right at query time.
const candidates = await documentRepository.listByTenant(tenantId);

const decisions = await authorizationService.evaluateBatch(
  candidates.map((document) => ({
    principal,
    membership,
    action: "document:read",
    resource: document,
    context: { tenantId },
  }))
);

// Each result must bind to its exact resource, never misaligned by order.
const visible = candidates.filter(
  (document) => decisions.byResourceId[document.id] === "allow"
);
~~~

`evaluateBatch` is an illustrative API: one call can return multiple decisions, yet **must never check one decision and apply it to the whole batch** unless all resources are proven identical across every policy-relevant attribute. Record A owned by the user does not prove the user may read record B.

For large lists, loading all candidates and filtering in the application can still consume excessive memory, leak metadata, or break pagination. Usually a better approach pushes applicable permission conditions down to the database query.

### 4.2. Authorization predicates at the query layer

If the system's policy is "active tenant members may read tenant documents when unrestricted or when the user is the owner," part of this can be expressed in the query:

~~~sql
-- Illustrative example: bind params strictly, never concatenate client strings.
SELECT d.id, d.title, d.owner_id
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND (
    d.visibility = 'tenant'
    OR d.owner_id = :subject_id
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
~~~

Before executing this SQL, the system must still authenticate the principal, verify current membership of `subject_id` in `tenant_id`, and check any extra policy conditions. If memberships vary by scope, roles govern per-document readability, or explicit denys exist, predicates must express those conditions **completely and equivalently**. Sample SQL is not a universal policy for every application.

Principles when pushing authorization down:

- Put `tenant_id` into **WHERE/JOIN and UPDATE/DELETE conditions**; do not merely filter results after fetching.
- Use bind parameters; server extracts principal identity from verified sessions/tokens.
- Push down only ABAC/ACL conditions accurately expressible; if equivalence cannot be proven, retain PDP checks or build tested equivalent predicates.
- Compute `COUNT`, aggregates, pagination, and cursors over the **authorized visible set**, avoiding leaking other-tenant counts or producing sparse pages.
- In multi-table joins, every JOIN edge must preserve tenant/owner/ACL keys; one JOIN missing a tenant predicate can leak rows despite the main WHERE having tenant.
- Inspect search, reporting, export, and bulk-processing APIs separately. These paths often run different queries from detail endpoints.

### 4.3. Indexes supporting permission checks

Useful indexes must match real queries, for example:

~~~sql
-- Example; syntax may require adjustment per DBMS.
CREATE INDEX idx_memberships_tenant_subject_status
  ON memberships (tenant_id, subject_id, status);

CREATE INDEX idx_documents_tenant_owner
  ON documents (tenant_id, owner_id);

CREATE INDEX idx_acl_tenant_resource_subject
  ON resource_acl (tenant_id, resource_id, subject_id);
~~~

Indexes speed up predicate reads at the cost of write amplification and storage. Check execution plans, selectivity, cardinality, and measure on representative data before adding them. Indexes never make a predicate missing a tenant condition safe.

## 5. Decision caching: right keys, right expiry, right invalidation

Distinguish at least two kinds of authorization caches:

- **Policy/attribute data cache:** stores parsed policy versions, role definitions, action groups, or resource metadata. Each decision still applies the full policy to the current request.
- **Decision outcome cache:** stores `Allow/Deny` for a subject/action/resource/context tuple. Saves more work, yet is harder to keep accurate when permissions change.

### 5.1. Never build overly broad cache keys

**Wrong:**

~~~ts
// Wrong: one outcome reused across all resources and tenants.
const key = principal.id + ":" + action;
~~~

If a user gets `document:read` on a tenant A document, this key could reuse Allow on a tenant B document. Even within one tenant, document read access can depend on owner, status, sensitivity label, or object ACLs.

Factors that **can** affect cache keys and validity:

| Component | Question to answer |
| --- | --- |
| Identity | Is `issuer + subject` needed to prevent `sub` collisions across issuers? |
| Tenant | Which tenant do the membership and resource belong to? |
| Action | Are `read`, `export`, `approve`, and `delete` separated? |
| Resource | Which ID, resource type, ACL, owner, and state can change? |
| Policy | Which policy/role/action-group version is currently active? |
| Membership | How are changes to roles, memberships, or account statuses detected? |
| Context | Which time, device, network, MFA, workflow, IP, or dynamic attributes drive policy? |
| Credential/session | Do logout, revocation, and session assurance affect decisions? |

**A complete cache key does not automatically guarantee cache accuracy** without version verification or staleness limits. For instance, if a key contains `policyVersion` while the service keeps reading an old version from cache, recently revoked permissions can stay accepted.

### 5.2. Categorizing what may be cached

| Result/data | Handling guidance |
| --- | --- |
| Compiled policy structures, action registries | Cache by version, immutable while that version remains active |
| Rarely changing memberships/roles | Cache with TTL + versions or invalidation events matching revocation requirements |
| Stable resource read permissions | Can memoize per request, or cross-request with resource/policy/membership versions and bounded staleness |
| Permissions depending on time, IP, MFA, risk score, workflow state | Never cache blanket outcomes; or bind all dynamic attributes and time-based expiry cleanly with explicit bounds |
| Sensitive writes/deletes/approvals | Usually check near operation time, binding conditions inside the transaction |
| Revoked permissions, locked users, suspended tenants | Never reuse stale Allows when policy demands immediate blocking |

Caching Denys needs a policy too: stale Denys can keep newly granted users locked out. This typically harms availability/functionality rather than causing privilege escalation, yet still needs TTL/invalidation so legitimate access is not unexpectedly blocked.

### 5.3. Safer example: memoization within a single read request

The following example reuses decisions only within **one request**, using server-verified inputs and a snapshot of policy-affecting attributes. `check` is the real PDP; the memoization layer **never grants permissions in place of the PDP**:

~~~ts
type Principal = { issuer: string; subject: string };
type Membership = {
  tenantId: string;
  active: boolean;
  version: number;
  roles: readonly string[];
};
type Document = {
  id: string;
  tenantId: string;
  policyRelevantVersion: number;
  ownerId: string;
  classification: string;
};

type DecisionRequest = {
  principal: Principal;
  membership: Membership;
  action: "document:read";
  resource: Document;
  policyVersion: string;
  tenantId: string;
};

type PolicyDecisionPoint = {
  check(request: DecisionRequest): Promise<boolean>;
};

function makeRequestScopedAuthorization(pdp: PolicyDecisionPoint) {
  // Must instantiate a fresh Map for each independent HTTP request / job step.
  const memo = new Map<string, boolean>();

  return async function canRead(input: DecisionRequest): Promise<boolean> {
    const { principal, membership, resource, tenantId } = input;

    if (!membership.active || membership.tenantId !== tenantId) {
      return false;
    }
    if (resource.tenantId !== tenantId) return false;

    // Invariant required: every policy-affecting field updates
    // policyRelevantVersion; membership.version and policyVersion
    // accurately reflect the chosen request snapshot.
    const key = JSON.stringify([
      principal.issuer,
      principal.subject,
      tenantId,
      input.action,
      resource.id,
      resource.policyRelevantVersion,
      membership.version,
      input.policyVersion,
    ]);

    const hit = memo.get(key);
    if (hit !== undefined) return hit; // False results are also cached.

    const allowed = await pdp.check(input);
    memo.set(key, allowed);
    return allowed;
  };
}
~~~

**Important limitations:** This pattern is valid only if inputs sharing a key are genuinely equivalent across the entire policy, including versions and relevant state. `membership.version` must change whenever permission-affecting roles/memberships change; `policyRelevantVersion` must change whenever owner/classification/ACL/policy-relevant resource attributes change. If policies also rely on `MFA`, IP, timestamp, or session state omitted from the key, include them or skip memoization for those policies. Never use request-scoped memoization to omit permission checks right before sensitive writes when data can change.

In multi-instance environments, Redis or distributed caches require additional consistency guarantees and invalidation mechanisms. **Cache misses, cache errors, or undetermined versions must fall back to authoritative evaluation when possible; if unable to evaluate, deny or return a temporary error—never default to Allow.**

### 5.4. Permission revocation and staleness bounds

A concrete scenario:

~~~text
12:00:00  user-42 holds editor role; cache stores Allow for document:update.
12:00:05  administrator revokes editor role.
12:00:06  user-42 sends PATCH document.
~~~

If the system specifies that role revocation takes effect immediately, relying on a cached Allow with remaining TTL violates policy. Options include:

- Read current membership or a trusted revision before sensitive operations.
- Increment `membershipVersion`/`policyVersion` in the update transaction, invalidate all affected decisions, and ensure requests never use stale revisions past committed semantics.
- Include versions in keys backed by a sufficiently fresh version source, with short TTLs as defense in depth.
- For lower-sensitivity permissions, explicitly state maximum revocation lag bounds and test that the system stays within them; never apply such bounds to actions requiring immediate blocking.

Avoid a false sense of security from "a 30-second TTL." A TTL only caps one form of cache staleness when implemented right; it neither guarantees blocking permissions requiring immediate revocation nor protects when caches or version sources keep serving stale data.

## 6. Optimizing ABAC conditions without breaking semantics

ABAC conditions can depend on subject, object, and environment attributes:

~~~text
allow document:publish
  if role == "publisher"
  and membership.tenant_id == document.tenant_id
  and document.state == "approved"
  and subject.id != document.approved_by
  and session.mfa_level >= required_level
~~~

If the system only caches `role == publisher` and concludes Allow, all remaining conditions are bypassed. Techniques to improve performance:

**Compile policies:** Parse/validate expressions at policy publish time, storing safe ASTs or bytecode by `policyVersion`. Runtime merely loads and evaluates, avoiding per-request parsing. Validate attribute types and semantics per version.

**Fetch only needed attributes:** If the policy needs only `document.state` and `approved_by`, project those two fields from the same trusted record while ensuring all other decision-critical attributes remain available. Never fetch attributes from clients when spoofable.

**Order pure, side-effect-free conditions:** Checking tenant mismatch or resource type first can skip expensive lookups. However, never alter policy combination; with explicit Deny, you cannot return Allow early before evaluating applicable Denys. Maintain consistent snapshots across interdependent attributes.

**Layer caching by tier:** Nearly immutable attributes (e.g., versioned action groups) can cache longer than rapidly changing ones (document state, session assurance, recent auth checks). Never apply static-data TTLs to every attribute.

**Prefer atomic operations:** For `document:publish`, checking `state='approved'` inside the same transaction/UPDATE ensures state did not change between decision and write. Also consider membership/policy attributes that might change concurrently; consistency must fit revocation rules.

## 7. Resource and tenant permissions: optimizations must not widen scope

A dangerous "optimization" checks roles at the top of an endpoint and then queries any document by ID:

~~~ts
// WRONG: an editor role in one tenant does not grant editing every document.
if (principal.roles.includes("editor")) {
  return database.documents.update({
    where: { id: documentId },
    data: changes,
  });
}
~~~

Flaws include: role is untied to tenant, current membership is unverified, update query omits tenant, and document ACL/status is unchecked.

Practical enforcement binds permissions into the write query—for example, if policy truly states "active tenant editors may edit unlocked documents":

~~~sql
-- Example only when membership/role is already verified for the right tenant;
-- if other ACL/ABAC conditions apply, add equivalent predicates.
UPDATE documents
SET content = :new_content
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND status <> 'locked'
RETURNING id;
~~~

If 0 rows return, never assume the update succeeded. Some systems return `403`, others `404` to avoid disclosing resource existence; choose consistently per API contract. The SQL statement enforces resource/tenant and state constraints; **it does not authenticate users, replace role checks, or encompass every application policy**.

For background jobs or exports, checking permissions at job creation is not always enough. If a job runs minutes later and data/permissions change, define clearly which permissions are captured at creation versus rechecked at execution and result retrieval. Optimizing by "checking once and trusting forever" can allow exporting data after membership was revoked.

## 8. Failing safely when systems encounter errors

Performance optimization is not just the fast path. Define behavior when required data is unavailable:

| Scenario | Safe handling |
| --- | --- |
| Decision cache miss | Call PDP/authoritative permission source; never auto-grant |
| Redis cache unreachable | Bypass cache to PDP when possible; if unable to evaluate, deny/error safely |
| Policy store disconnected | Use a policy snapshot permitted by committed semantics/freshness, or fail closed |
| Unable to load required membership status | Never assume membership is active; deny or temporary error |
| Policy version undetermined | Never use cached Allows whose validity cannot be proven |
| PDP timeout | Bounded timeouts, sensible circuit breakers; never default to Allow |
| Cache entry unreadable/undecryptable | Treat as miss or error; never turn errors into Allow |
| Mandatory audit log write fails for sensitive action | Per audit policy, may need to deny; never silently drop traces |

In HTTP, typically **401** means unauthenticated/invalid credentials; **403** means authenticated yet insufficient permissions; **404** may conceal resource existence; **503** or an appropriate infrastructure error indicates inability to evaluate permissions. Regardless of status code, never execute side effects without a valid Allow.

If using circuit breakers, the goal is shedding load and recovering cleanly. A circuit breaker on the PDP does not mean bypassing the PDP while open. A "fallback allow" turns a performance incident into an access vulnerability.

## 9. Measuring performance tied to permission correctness

Metrics should cleanly separate speed and accuracy:

| Group | Suggested metrics | Meaning |
| --- | --- | --- |
| Latency | p50/p95/p99 PDP time, membership query, resource query, total API latency | Finds bottlenecks and distribution tails under load |
| Throughput | Decisions/second, requests/second, batch size | Measures real processing capacity |
| Cache | Hit/miss rate by policy type, invalidation count, entry age, stale events | Reveals cache effectiveness and staleness bounds |
| Database | Queries/request, scans, index usage, rows examined, rows returned | Identifies N+1 and poor data filtering |
| Remote policy | Timeout/error rate, retries, queue depth, circuit-breaker transitions | Ensures safe availability handling |
| Security | Deny/Allow by action, tenant, reason code; decision divergence in shadow comparisons | Detects optimizations altering policy behavior |
| Revocation | Delay from confirmed revoke until all in-scope requests are blocked | Verifies compliance with revoked-permission rules |

Meaningful measurements need datasets representing tenant distributions, ACL sizes, role counts, role inheritance depth, Allow/Deny ratios, both cache hit and miss requests, and permission churn under load. Never measure solely after caches are warmed. Never use average latency to ignore p99 when one customer group has huge policies.

### Example benchmark with outcome verification

Suppose before optimization, an endpoint listing 100 documents had p95 = 180 ms; after batching membership and filtering via indexed queries, p95 dropped to 65 ms. These illustrative numbers **only** have value if:

1. Returned documents before/after satisfy policy for the exact same data and permission version.
2. Zero cross-tenant documents, denied records, or unauthorized metadata are leaked.
3. Counts, pagination, search, exports, and writes retain unchanged semantics.
4. When roles/ACLs/policies change concurrently, results still satisfy defined freshness rules.
5. When PDP/cache fails, zero previously denied requests flip to Allow.

You can run *shadow evaluation* in test environments: the new pipeline and reference pipeline evaluate the same request/policy/attribute snapshot and compare decisions. Inputs must share the exact version; otherwise differences may stem from permissions changing between runs. Shadow evaluation logs discrepancies and never uses secondary results to grant unverified access.

## 10. Regression testing after every optimization

| Case | Expected |
| --- | --- |
| Tenant A editor updates permitted tenant A document | Allow |
| Tenant A editor updates tenant B document | Deny, even if cache previously Allowed tenant A |
| User reads document A without read access to B | Cache/batch does not carry permissions from A to B |
| Action `read` changes to `export` or `delete` on same resource | Evaluated independently and denied if policy forbids |
| Membership or role revoked | Blocked per committed revocation semantics |
| Resource owner, ACL, or status changes between calls | Outcome reflects accurate version/attributes |
| Both an Allow policy and a Deny policy match | Deny if configured algorithm is deny-overrides |
| No policy exists yet for a new action | Default deny, never auto-opened via wildcards/caches |
| Cache error, PDP down, or policy unreadable | Does not fail open, zero unauthorized side effects |
| List, search, count, pagination, or export APIs | No data or metadata leaked beyond permissions |
| Job queued then membership revoked | Enforced per published re-authorization/snapshot rules |
| Permission change and document update run concurrently | Satisfies policy consistency/revocation requirements |

Beyond matcher/PDP unit tests, run integration tests across real PEPs (REST, GraphQL, workers, exports), cross-tenant access tests (IDOR/BOLA), concurrency tests, and cache/policy-store failure tests. A benchmark confirming only "faster" is not enough evidence for safe deployment.

## 11. Practice scenario: optimizing a report export service

A SaaS system has thousands of tenants. API `POST /tenants/{tenantId}/reports/{reportId}/export` uses action `report:export`. Policy requires:

- Subject is authenticated and holds active membership in the requested tenant.
- Subject holds effective `report:export` permission in that tenant.
- Report belongs to that exact tenant and export is not locked.
- For sensitive reports, the session meets the required MFA level.
- Some tenants require audit completion before exporting.

Initially the service queries membership and policy on every page of data processed, generating heavy I/O. The development team proposes storing `canExport = true` by `userId` in Redis for 10 minutes, after which all export jobs trust that value.

**Analysis:** The proposal drops tenant, report, context, membership/policy revisions, and MFA conditions. An Allow for tenant A could be reused on tenant B; users who lost permissions or locked reports could still export.

**Better approach:** Verify entitlement/tenant/report/MFA at request entry. Optimize by loading membership once per tenant, compiling policies by version, and querying data pages with proper tenant/resource predicates. For long-running jobs, define explicit checkpoints requiring re-evaluation—e.g., before starting export and before delivering the output file, depending on revocation obligations. Versioned policy structures may be cached and decisions memoized within a stable phase. Never cache blanket Allows by user. Audits need correlation IDs linking request, job, policy version, and outcome.

### Self-check questions

1. Why is cache key `userId + action` insufficient for multi-tenant apps with object-level permissions?
2. Why does batching 200 documents into one PDP call not allow taking the first decision and applying it to all 200 documents?
3. When a document switches to `locked` right after an update permission check, what technique prevents policy-violating writes?
4. If Redis fails while the PDP is also unreachable, may the system default to Allow to avoid timeouts?
5. When improving p99 latency, what additional metrics must be checked to prove permission revocations stay accurate?

**Answer hints:** (1) It omits tenant, resource, policy/role/context, and versions, allowing Allow reuse out of scope. (2) Each object has distinct owner, ACL, and state; batching cuts call overhead without removing per-object checks. (3) Check required conditions inside a transaction or atomic conditional update and ensure consistency of relevant permission attributes. (4) No; deny or return a temporary error when a valid Allow cannot be established. (5) Measure revoke/invalidation lag, compare decisions, and test concurrent updates alongside cache staleness metrics.

## 12. Checklist before deploying performance changes

- [ ] Are policy semantics, default deny, deny/allow precedence, and revocation requirements documented?
- [ ] Are principals taken from verified sessions/tokens and actions determined server-side?
- [ ] Do all queries, JOINs, UPDATEs, and data sources include required tenant/resource bindings?
- [ ] Do batching, memoization, or cache keys include all policy-decision attributes, scopes, and versions?
- [ ] Are freshness, invalidation, cache errors, PDP errors, and sensitive operations configured to fail closed?
- [ ] Do lists, searches, exports, counts, pagination, and background jobs still pass through permission checks?
- [ ] Are dynamic ABAC conditions, resource states, and TOCTOU handled?
- [ ] Are p95/p99 benchmarks paired with cross-tenant tests, Allow/Deny regressions, and concurrent revoke tests?
- [ ] Do audits retain full subject, action, resource, tenant, policy version, and decision reason details without leaking tokens?

**Closing principle:** Optimizing authorization means cutting the cost **to reach the right decision**, not cutting the number of conditions required by policy. Queries can be batched, indexes added, policies compiled, and caching carefully bounded; yet along every execution path, **subject – action – resource – tenant – context** must still be verified against the active policy at request time.
