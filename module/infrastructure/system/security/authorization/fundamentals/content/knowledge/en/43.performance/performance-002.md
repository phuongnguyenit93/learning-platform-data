# Policy evaluation cost

> **Chapter:** Performance  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — master authorization foundations based on **subject, action, resource, and context**; distinguish authentication from authorization decisions; practice RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

Every request to a private API must undergo a permission check. However, as a service scales from tens to thousands of requests per second, fetching roles, reading ACLs, loading ABAC attributes, calling a Policy Decision Point (PDP), and writing audit logs can introduce substantial latency. **Policy evaluation cost** is the total resource and time cost required to obtain **a trustworthy authorization decision and enforce it in the right place**.

For example: the `GET /reports` endpoint retrieves 50 reports. If the application makes a separate network call to the PDP for each report, costing several milliseconds per call, latency can spike dramatically. A development team might be tempted to skip per-object checks to go faster, but doing so opens the door to BOLA/IDOR or cross-tenant leaks. The right optimization is to **change the evaluation and query strategy**, not to drop security boundaries.

This lesson presents the cost model, common bottlenecks, measurement techniques, and strategies to reduce cost while preserving the correctness of `allow`/`deny` decisions.

## 1. Learning objectives

After this lesson, learners can:

1. Decompose the cost of an authorization request into identity verification, attribute preparation, data loading, policy evaluation, network communication, and result enforcement.
2. Explain why even a simple policy can be slow due to ACL queries, attribute service calls, or N+1 authorization.
3. Compare an embedded in-process PDP with a remote PDP in terms of latency, scalability, and policy consistency requirements.
4. Apply batching, indexing, query filtering, memoization, and caching properly scoped to **subject–action–resource–context**.
5. Measure p50/p95/p99, throughput, PDP call count, cache hit rate, CPU, memory, and revocation propagation lag.
6. Test performance optimizations without bypassing roles, tenants, ACLs, ABAC, object permissions, audits, or the **fail-closed** principle.

## 2. Distinguishing policy evaluation cost from total API latency

In a typical architecture:

```text
Client
  -> API verifies token
  -> PEP prepares subject, action, resource, context
  -> Fetch required roles/ACLs/attributes
  -> PDP evaluates policy
  -> PEP applies decision (tenant, row/column scope, obligations)
  -> Database or object storage
  -> Return response and write audit
```

The **Policy Decision Point (PDP)** decides `allow`, `deny`, or an error/indeterminate result according to policy. The **Policy Enforcement Point (PEP)** blocks or permits the operation flow and enforces data scopes. The PDP may run inside the same application process or as a separate service.

Analytically, the time along the permission-checking path can be broken down as:

\[
T_{\text{authz}} \approx
T_{\text{principal}} +
T_{\text{attributes}} +
T_{\text{policy}} +
T_{\text{transport}} +
T_{\text{enforcement}}
\]

This is an approximate model for a **sequential path**. If components run in parallel, use caches, or are combined within a single query, times cannot be added mechanically. Overall request processing time also includes business queries, serialization, client network time, and other work.

| Component | Cost examples | Symptoms |
|---|---|---|
| **Principal / token** | JWT verification, introspection, loading membership | Slow token validation/identity lookup |
| **Policy input** | Fetching roles, ACLs, resource metadata, ABAC attributes | Many DB queries or attribute service calls |
| **Policy evaluation** | Rule matching, graph traversal, expression evaluation | Rising CPU or evaluation step counts |
| **Transport** | Calling PDP over network, TLS, serialization | p95 rises when PDP is distant or network is busy |
| **Enforcement** | Applying tenant filters, row/column scope, obligations | Hard-to-optimize queries, over-fetching data |
| **Audit/observability** | Writing events, traces, metrics | Synchronous logging blocks the request |

Do not optimize a `hasRole()` function running in microseconds when most of the time is spent in 20 sequential ACL queries.

### 2.1. Defining measurement scope

Before claiming "policy evaluation takes 8 ms," specify what that number measures:

- **Evaluation only:** the PDP evaluates expressions with input data already prepared.
- **Authorization decision end-to-end:** preparing input, reading attributes, calling the PDP, and receiving the decision.
- **Authorization enforcement end-to-end:** the entire decision and enforcement path (data filtering, obligations).
- **API response time:** the complete request, including business work.

Numbers must carry consistent labels. Comparing a local engine (with input already in memory) against a remote PDP (which must query a DB) without defining scope is unfair.

## 3. Factors determining cost

### 3.1. Number of requests and objects to check

A request reading a single object typically needs only one or a few decisions. A list request may require **hundreds of per-object decisions** if the system processes each row individually.

Hypothetical example: an API fetches 50 reports and makes 50 **sequential** PDP calls, each averaging 4 ms under ideal conditions. This step alone takes roughly `50 × 4 ms = 200 ms`. With a batch API handling everything in one round trip, latency can drop significantly, though it still depends on the number of rules and attributes to load.

Do not implicitly assume batching is safe: **each element must still receive its own decision**, and result handling must never extend element A's `allow` to element B.

### 3.2. Policy complexity

| Model | What can be expensive | Optimization direction |
|---|---|---|
| **RBAC** | Many roles/groups, role hierarchies, inherited permissions | Compile/normalize effective roles, index memberships |
| **ABAC** | Many attributes and conditions, attributes fetched from external services | Fetch only needed attributes, batch lookups, trusted snapshots |
| **ACL** | Large grant lists or per-object queries | Index by tenant/resource/subject/action, batch ACLs |
| **Relationship-based** | Traversing group graphs, inheritance, multi-hop relations | Index/bound traversals, graph-optimized queries |
| **Rule-based policy engine** | Scanning many rules, repeated expressions, large input payloads | Organize rules, precompute invariants, profile engine |
| **Context-sensitive** | MFA freshness, risk, time, network, approval | Fetch from trusted sources, avoid caching decisions past context expiry |

Expression complexity on paper does not fully describe cost. A rule with a simple comparison that requires a 30 ms remote service read can be slower than hundreds of comparisons over data already in memory.

### 3.3. Input size and resource scope

Passing an entire report JSON, lists of thousands of items, or a full customer profile into the PDP increases serialization, memory, network traffic, and data exposure surface. Typically the PDP only needs relevant metadata: tenant, owner, classification, ACL references, action, and context. Balance this with correctness: **never omit attributes that actually affect the decision** just to keep the input small.

### 3.4. Cold start, cache misses, and policy changes

A newly started service may not have loaded policies or warmed caches yet. When policies are updated, input/compiled-policy caches may be invalidated; traffic spikes right then drive up tail latency. Benchmarks measuring only warm-cache states do not reflect full operational behavior.

## 4. PEP/PDP architecture and communication cost

```mermaid
flowchart TD
    U[Client request] --> API[API + PEP]
    API --> A[Prepare principal, action, resource, context]
    A --> L{Where is PDP?}
    L -->|Embedded in-process| E[Local policy engine]
    L -->|Separate service| N[Network call to remote PDP]
    N --> R[Remote policy engine]
    E --> D{Decision}
    R --> D
    D -->|Deny or unknown error| X[Deny safely]
    D -->|Allow with data scope/obligations| Q[PEP applies filters and obligations]
    Q --> DB[Read/write permitted data]
```

### 4.1. Embedded (in-process) PDP

**Pros:** eliminates network round trips to the PDP; easily cuts latency for decisions called frequently; can use in-memory compiled policy caches.

**Trade-offs:** must distribute policies and versions to many processes; updates/revocations may arrive unevenly; increases application CPU/memory; must verify every instance uses a valid policy. If one instance has not updated a deny rule, local optimization becomes an unauthorized-access risk.

### 4.2. Remote (centralized) PDP

**Pros:** centralized policy governance; easier to enforce limits/monitoring and deploy uniformly by design; can provide a dedicated service, batch APIs, and shared attribute caches.

**Trade-offs:** adds network, serialization, retries/timeouts, and availability dependencies. Many concurrent requests can overload the PDP; a PDP outage can cause private operations to be safely denied.

### 4.3. Sidecar or library

A sidecar on the same host can reduce network latency compared to a remote-region service, yet still involves IPC/serialization and policy synchronization issues. A library reduces transport costs but may require updating application versions alongside policy bundles.

**There is no universally best choice.** Measure with real traffic volume, rule counts, attribute sources, revocation requirements, and operation types. Switching from remote to local at the cost of timely enforcement of new policies is not a valid optimization.

## 5. Bottleneck analysis via traces and attribute lookup costs

Suppose a trace for a request looks like:

```text
GET /reports/report_57
  verify_token             1.2 ms
  load_membership          3.5 ms
  load_resource_metadata   2.4 ms
  load_acl                 9.6 ms
  remote_pdp               5.8 ms
  database_read           12.5 ms
  response_serialization   1.1 ms
```

These numbers are **illustrative data only**, not a standard benchmark. From the trace, `load_acl` and `database_read` are the places to profile deeply before tuning the number of policy expressions.

### 5.1. N+1 authorization

Expensive pattern:

```ts
// PSEUDOCODE: N objects => N ACL reads and N PDP calls.
for (const report of reports) {
  const acl = await aclStore.getForReport(report.id);
  const decision = await pdp.check({
    subject, action: "reports:read", resource: report, acl
  });
  if (decision.allow) visible.push(report);
}
```

For large lists, better solutions are usually **database scope filtering**, **batch ACL lookups**, **batch PDP evaluation**, or a combination. However, never fetch data across all tenants and filter on the client or filter only after pagination; counts, facets, and cursors can leak information.

### 5.2. Indexes and cardinality

Indexes must match actual query patterns. For example, with per-resource ACLs:

```sql
-- Example hypothetical schema order_read_grants(tenant_id, order_id, user_id, can_read)
CREATE INDEX idx_order_grants_subject
ON order_read_grants (tenant_id, user_id, order_id);
```

Indexes speed up finding a subject's grants within a tenant, but also carry update and storage costs. Final design must depend on query plans, cardinality, database type, and specific query conditions; no single index is always optimal.

Measure queries per authorization, cache hit ratio, duration per attribute source, and repeated queries for the same key. Note that `role`, `ACL`, `tenantMembership`, and `policyVersion` may come from sources with different consistency levels.

## 6. Pushing permission conditions down into data queries

If a policy can be safely translated into query conditions, the database can filter **before** pagination and aggregation, reducing per-row PDP load.

Business example: analyst A can view reports in tenant A belonging to assigned regions, plus specific ACLs. Illustrative query:

```sql
SELECT r.id, r.title, r.classification
FROM reports AS r
WHERE r.tenant_id = $1
  AND (
    r.owner_id = $2
    OR r.region_id = ANY($3::text[])
    OR EXISTS (
      SELECT 1
      FROM report_read_grants AS g
      WHERE g.tenant_id = r.tenant_id
        AND g.report_id = r.id
        AND g.user_id = $2
        AND g.can_read = TRUE
    )
  )
ORDER BY r.created_at DESC, r.id DESC
LIMIT $4;
```

**Important limitation:** the query above is only correct if the policy actually treats owner, region, or grant as sufficient conditions after checking other mandatory requirements such as subject status, `reports:read` scope, data classification, and MFA. If rules also depend on `restricted` context, the query must include that condition or perform additional checks **before returning data**.

Do not "optimize" by omitting conditions that are hard to express in SQL. If the full policy cannot be safely expressed, a query prefilter can narrow candidates and the PDP can check the rest; this approach requires accurate pagination and count design so total counts/metadata of denied objects are not leaked.

### 6.1. Count, pagination, and scope

Mistake:

```text
SELECT all tenant reports LIMIT 50
  -> PDP checks each report
  -> keep 12 reports
  -> return total=5000
```

This result can expose the total count of out-of-scope reports and create empty or sparse pages. For lists with per-object authorization, you should:

1. Define **authorized query scope** by tenant, action, ACL, ABAC, and context.
2. Apply scope in the query or index **before** counting, sorting, and pagination.
3. When policies cannot be pushed down to the query, use a redesigned pagination solution that neither leaks nor promises unfounded counts.
4. Test with users in the same tenant having different ACLs, as well as different tenants.

Evaluating permissions on a set of IDs in a batch request can be helpful for **batch get/update**; it does not automatically solve authorized query pagination.

## 7. Batching and parallelizing decisions

### 7.1. Batch evaluation

Instead of sending 50 requests to the PDP, the API can send one request containing a list of resources along with the verified action and context:

```json
{
  "subjectId": "user_42",
  "tenantId": "tenant_A",
  "action": "reports:read",
  "resourceIds": ["r_1", "r_2", "r_3"]
}
```

The PDP returns results **per resource**:

```json
{
  "decisions": [
    {"resourceId": "r_1", "allow": true},
    {"resourceId": "r_2", "allow": false},
    {"resourceId": "r_3", "allow": true}
  ]
}
```

This is an illustrative contract, not a standard API for every PDP. Upon receiving results, the PEP must map by the **unique requested resource ID**, verify completeness, ensure no duplicate/unknown IDs exist, and not rely on array order unless the protocol guarantees ordering.

### 7.2. Risks and limits of batching

- **Each resource has its own policy:** never use `allow=true` for the first item to authorize the entire array.
- **Batch updates:** define all-or-nothing or per-item results; denied elements must incur no side effects.
- **Batch size:** overly large batches increase memory, payload size, tail latency, and overload risk. Enforce size limits and backpressure.
- **Different contexts:** never merge decisions depending on different MFA, tenant, user, or action values into a shared cache/decision.
- **Partial failure:** if a decision is missing for any resource, that resource must not default to `allow`.
- **Permissions after batching:** if ACLs change before updating data, versioning/transactions/revalidation may be needed to prevent TOCTOU.

### 7.3. Parallelization

Parallelizing attribute service or PDP calls can reduce wait time when calls are independent, but **increases concurrency** and pressure on backend services. Use appropriate concurrency limits, timeouts, circuit breakers, and load shedding.

The `N × T` approximation for sequential processing no longer holds when running concurrently: latency can approach the slowest call in a wave plus overhead, yet resource load and p99 can spike sharply without call limits.

## 8. Caching policies, attributes, and decisions

Caching is often a very effective way to cut cost, but **caching `allow` decisions can preserve stale permissions after an ACL or role is revoked**.

| Cache type | Benefit | Risks and requirements |
|---|---|---|
| **Policy bundle/compiled policy** | Reduces repeated parsing/compilation | Must update versions and distribute new rules |
| **Membership/role/attribute** | Reduces queries to identity/attribute providers | Stale attributes cause the PDP to compute wrong permissions |
| **ACL/relationship lookup** | Reduces per-object queries | Wrong tenant/object/grant or revoked permissions |
| **Authorization decision** | Avoids re-evaluating identical requests | `allow` cached with wrong key or overly long lifetime |
| **Response/data cache** | Reduces DB and serialization work | Cache hit bypasses PEP, leaks between users/tenants |

### 8.1. Designing the decision cache key

A cache key might include these components:

```text
authz:
  tenant_A:user_42:reports.read:report_57:
  policy_v8:entitlement_v23:acl_v11:context_bucket
```

Depending on the policy, keys must distinguish **subject, action, resource, tenant, contextual attributes affecting the decision, and policy/ACL/role versions**. A decision for `reports:read` must not be reused for `reports:export`; a decision for report A must not be used for report B.

Do not store raw tokens, secrets, or unnecessary PII in keys. If contextual factors such as MFA, risk, or time change rapidly, you may choose **not to cache decisions** and instead cache only policy bundles or less sensitive data.

### 8.2. TTL and permission revocation

Suppose `allow` has a 60-second TTL, but a role is revoked after 1 second; if the API relies solely on cache, the user may retain access for nearly 59 seconds. If a role cache has a 5-minute TTL and a decision cache has a 60-second TTL, revocation delay can exceed 60 seconds due to layered stale data.

Measures often need to be combined:

1. Trustworthy policy/ACL/entitlement versions or epochs.
2. Reliable event-driven invalidation, handling retries/duplicates/lost events.
3. Hard TTLs aligned with security requirements and remaining session/MFA/grant lifetime.
4. Revalidation on high-consequence actions.
5. Testing cache hits after permission revocation, including when the PDP or Redis fails.

A positive TTL **does not guarantee immediate revocation**. If policy requires new permissions to take effect immediately upon successful revocation, the version/permission verification path must have appropriate consistency.

### 8.3. Do not optimize with stale allow or fail-open

When the PDP is unavailable:

- If another **trustworthy** authorization source exists, the API can re-evaluate via the designed fallback.
- If permissions cannot be determined, deny safely or return an error per contract.
- **Never** use an expired `allow` decision as a fallback if doing so violates policy.
- Never skip ACL/tenant checks to keep latency low.
- Caching `deny` can reduce load, yet also delays newly granted permissions; requires separate TTL/invalidation.

## 9. TypeScript example: batch evaluation with tenant and per-object boundaries

The example below illustrates an endpoint **fetching multiple reports by a list of IDs** (distinct from paginated list queries). Tokens and memberships must be verified server-side before calling; repository/PDP interfaces must have real implementations. Objects from other tenants must never leak sensitive data into the response.

```ts
type Principal = {
  id: string;
  tenantId: string;
  active: boolean;
  scopes: ReadonlySet<string>;
};

type ReportMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "internal" | "restricted";
};

type Decision = {
  resourceId: string;
  allow: boolean;
  fields: readonly ("id" | "title")[];
};

type ReportView = {
  id: string;
  title: string;
};

async function getReportsByIds(
  token: string,
  resourceIds: string[]
): Promise<ReportView[]> {
  const principal = await verifyTokenAndLoadCurrentPrincipal(token);
  if (!principal || !principal.active) throw new HttpError(401, "Unauthorized");
  if (!principal.scopes.has("reports:read")) {
    throw new HttpError(403, "Insufficient scope");
  }

  const uniqueIds = [...new Set(resourceIds)];
  if (uniqueIds.length > 100) throw new HttpError(400, "Too many IDs");

  // Do not load reports outside the verified tenant.
  const reports: ReportMeta[] = await repository.loadMetadataInTenant(
    principal.tenantId,
    uniqueIds
  );
  const byId = new Map(reports.map(r => [r.id, r]));

  // PDP must receive exact principal, action, each resource, and trusted context.
  const raw: Decision[] = await pdp.authorizeBatch({
    principal,
    action: "reports:read",
    resources: reports,
    context: await buildTrustedContext(principal)
  });

  // Fail-closed if PDP returns missing, duplicate, or unlisted IDs.
  const decisions = new Map<string, Decision>();
  for (const item of raw) {
    if (!byId.has(item.resourceId) || decisions.has(item.resourceId)) {
      throw new HttpError(503, "Invalid authorization response");
    }
    decisions.set(item.resourceId, item);
  }
  if (decisions.size !== reports.length) {
    throw new HttpError(503, "Incomplete authorization response");
  }

  const allowedIds = reports
    .filter(r => decisions.get(r.id)?.allow === true)
    .map(r => r.id);

  // Application data may only be loaded within the tenant and approved IDs.
  const rows: ReportView[] = await repository.loadViewsInTenant(
    principal.tenantId,
    allowedIds
  );

  // Pseudocode only supports common id,title projection. In complex policies,
  // actual per-decision fields must be enforced when building the response.
  for (const id of allowedIds) {
    const allowedFields = decisions.get(id)?.fields ?? [];
    if (!allowedFields.includes("id") || !allowedFields.includes("title")) {
      throw new HttpError(403, "Field scope insufficient");
    }
  }
  return rows.filter(row => allowedIds.includes(row.id));
}
```

### 9.1. Why is this batch still safe within the stated scope?

- `principal.tenantId` is verified, not taken directly from body/headers.
- Metadata is loaded **within the tenant**, so other tenants' resource contents are not unnecessarily passed to the PDP.
- The PDP decides per ID; missing, duplicate, or unknown results are handled fail-closed.
- Only `allow`ed IDs reach content loading, and projection must match the actual field scope.
- Batch size is bounded to prevent uncontrolled payloads and load.

**Limitations of the example:** `loadMetadataInTenant` and `loadViewsInTenant` must query consistently along tenant boundaries. If resources/ACLs can change between check and data load, transactions, version preconditions, or re-authorization are needed based on risk level. The application must also define the contract for unauthorized IDs (omit, return `404`, or per-item status) without revealing object existence.

### 9.2. For lists/pagination, use authorized queries

Do not use the batch example above as a direct solution for `GET /reports?page=3` when full candidates have not been permission-filtered. Picking IDs by page first and filtering permissions afterward can leak counts or break pagination. List endpoints need an authorized query/filter strategy as in Section 6.

## 10. Measurement: metrics, tracing, logging, and benchmarks

Metrics should be tagged by route, action type, cold/warm mode, and cache status. Collect:

| Metric | Meaning | Analysis hint |
|---|---|---|
| `authz_latency_ms` | Time from starting decision preparation until PEP gets result | p50, p95, p99 by action/route |
| `pdp_eval_ms` | Engine rule evaluation time once input is ready | Separate policy CPU from network/DB |
| `attribute_fetch_ms` | Time to load roles, ACLs, metadata, context | Find slow sources and N+1 |
| `pdp_requests_per_api_request` | Number of PDP calls per API call | Verify batching |
| `authorization_db_queries` | Number of permission/ACL queries | Detect repeated queries |
| `decision_cache_hit_ratio` | Decision cache hit rate | Measure alongside revocation lag |
| `authz_error_rate` | PDP/attribute provider errors, timeouts | Never mask errors as allow |
| `authz_denied_rate` | Deny rate by route/policy | Detect abnormal shifts |
| `policy_bundle_version` | Version currently used by PDP/PEP | Detect version drift across instances |
| `revoke_propagation_ms` | Delay before new permissions take effect across access paths | Check against security SLA |

### 10.1. p95/p99 matters more than averages

If most requests are fast yet 1% must read ACLs from a slow service, averages can look good while user experience and stability at high load suffer. For example, a p99 of 150 ms means **roughly 99% of samples completed in at most 150 ms** in the measured distribution; the remainder may take longer. Sufficient sample size, measurement duration, and route breakdown are required for meaningful numbers.

**Note:** component span p95s **cannot be summed** into total request p95. Measure end-to-end requests; component percentiles do not preserve additivity.

### 10.2. Meaningful traces without leaking data

Traces can record:

```json
{
  "route": "GET /reports/:id",
  "action": "reports:read",
  "decision": "deny",
  "reasonCode": "object_acl_denied",
  "policyVersion": "reports-policy-v8",
  "authzMs": 12.8,
  "attributeFetchMs": 8.6,
  "pdpEvalMs": 0.9,
  "cacheHit": false
}
```

Do not attach access tokens, session cookies, full JSON policy inputs, PII, signed URLs, or report contents to traces/metrics. Be cautious with **high-cardinality labels** like userId/resourceId: never use them as standard statistical metric labels as they can cause overload and leak information.

### 10.3. Proper benchmark plan

1. **Preserve security invariants:** use the exact same policy set and permission data when comparing old/new versions.
2. **Measure the real path:** token verification, attribute fetching, PDP, enforcement, and business queries, not just unit microbenchmarks.
3. **Simulate request distribution:** read/write/export, authorized/unauthorized resources, multiple tenants, varied roles/ACLs.
4. **Measure cold and warm:** fresh startup, post-policy-change, cache miss/hit, and during permission revocation.
5. **Vary load:** ramp concurrency and throughput; record p50/p95/p99, errors, CPU, memory, and DB/PDP QPS.
6. **Inject faults:** slow PDP, network drop, attribute provider timeout, Redis failure; verify fail-closed.
7. **Verify correctness:** run the allow/deny and data-scope matrix before/after every optimization.
8. **Conclude against real budgets:** reduce latency without exceeding revocation limits, security error bounds, or operational costs.

## 11. Example comparison of optimization approaches

The following table is **entirely hypothetical** for a list/report system with identical dataset and load; the purpose is to illustrate how to read results, not a performance guarantee.

| Approach | API p95 | PDP calls/request | ACL queries/request | Points to verify |
|---|---:|---:|---:|---|
| Baseline: per-row individual calls | 280 ms | 40 | 40 | Has N+1; per-object protection still holds |
| Batch ACL + PDP | 110 ms | 1 batch | 1 batch | Each row gets an independent decision |
| Authorized query + PDP for exceptions | 75 ms | 1–3 | 1–2 | Query does not leak count/pagination |
| Add policy bundle cache | 67 ms | 1–3 | 1–2 | Version/revocation not stale |

If an "optimization" yields p95 = 10 ms by **skipping ACL checks**, it is not a valid improvement. Low latency has value only when previously denied requests remain denied and returned data stays within scope.

### 11.1. Performance budget

A team might set a hypothetical internal budget:

```text
GET /reports/:id:
  p95 total API        <= 120 ms
  p95 authz end-to-end <=  25 ms
  PDP error rate       < 0.1%   (operational target)
  cross-tenant allow   = 0      (security invariant)
```

These numbers are exercise examples only; real targets must reflect the application's SLOs, sensitivity level, measured data, and permission consistency commitments. Never use "cross-tenant allow < 0.1%" — **a single unauthorized cross-tenant grant outside policy is already a bug**.

## 12. When the PDP or attribute service is slow or failing

### 12.1. Timeouts and fail-closed

When a mandatory authorization condition cannot be verified, never default to `allow` to save latency. Instead:

- Return a service error or deny according to the appropriate protocol.
- Try a **trustworthy** secondary permission source if the design allows it.
- Apply timeouts, retry limits, and circuit breakers to avoid holding resources indefinitely.
- Record `indeterminate`/timeouts and audit sufficient details without exposing sensitive data.

Distinguish **data cache** from **decision cache**: you may keep serving low-sensitivity data already permitted under policy, but never treat an expired `allow` as a fresh decision when the permission source fails.

### 12.2. Avoiding retry storms

If 1,000 API requests time out on the PDP simultaneously and each retries 3 times, the system can overwhelm the PDP even worse. Use backoff, jitter, total retry caps, shared deadlines, concurrency limits, and bulkheads suited to system scale. For permission-changing or payment actions, retries must remain idempotent and ensure no side effects occur while permissions are undetermined.

### 12.3. Consistency and tail latency

Using a slow-replicating ACL replica can improve throughput yet yield wrong decisions when roles/grants have been revoked. Define consistency requirements by action risk. Committed revocation propagation time is also **a performance-security metric**, not just PDP execution time.

In particular, checking permissions and updating data in two steps can suffer from **TOCTOU**. For high-consequence actions, use transactions, version preconditions, or appropriate revalidation; caching and parallelization do not replace consistency requirements.

## 13. "Optimizations" that weaken authorization

| Anti-pattern | Risk | Appropriate solution |
|---|---|---|
| Skipping ACL check on cache hit | Serves data to unauthorized users | PEP remains mandatory, proper cache scope/version |
| Checking one item's permission and applying to whole batch | Mass BOLA | Per-resource independent decisions |
| Querying whole tenant then filtering on client | Leaks rows, counts, and metadata | Authorized queries or server-side filtering |
| Caching `allow` indefinitely | Revoked permissions stay active | TTL, versioning/invalidation, revalidation |
| Cache key containing only role/action | Mixes tenants, users, resources, contexts | Key reflecting full policy conditions |
| Using `stale allow` on PDP timeout | Fail-open | Fail-closed |
| Trusting client-supplied roles/context to skip DB | Privilege escalation | Attributes from trusted sources |
| Disabling audit for sensitive actions | Loss of traceability | Reliable async/batched audit when appropriate |
| Skipping ACL lookup because UUIDs are hard to guess | IDOR/BOLA | Object-level check |
| Reusing `read` result for `export` | Exceeds action scope | Separate permissions per action |
| Not checking permissions when workers run | Jobs use revoked grants | Re-authorize or scoped job grants |
| Optimizing only averages | Hides tail latency and connection failures | Measure p95/p99, failure cases, concurrency |

## 14. Performance optimization test matrix

Every authorization optimization should keep the security test suite as its acceptance criterion.

| Scenario | How to test | Expected |
|---|---|---|
| **Positive control** | User reads granted resource | Allow and return exact scope |
| **Same-tenant BOLA** | User with same role but no ACL reads another resource | Deny |
| **Cross-tenant** | Token A uses resource ID B | Deny, return no metadata of B |
| **Different action** | Has `read` but lacks `export` | Deny export |
| **Batch mixed** | Batch has allowed and denied IDs | No denied ID is returned/written |
| **Batch missing result** | PDP omits a resource in response | Fail-closed for missing resource or entire request |
| **Policy update** | Change rule while cache holds data | Uses new version per commitment |
| **Role/ACL revoke** | Revoke grant after warm cache | Old `allow` not used past commitment |
| **MFA expiration** | MFA context expires before cache TTL | Expired MFA decision not used |
| **PDP failure** | Remote PDP unresponsive | No default grant |
| **Attribute provider timeout** | Unable to load mandatory ACL/role | Fail-closed |
| **Pagination/count** | Many unauthorized objects exist | No leaked count/cursor/data |
| **Row/column scope** | Report export restricted by region and columns | Nothing exported outside scope |
| **Concurrent membership change** | Revoke while batch is running | Behavior matches consistency model |
| **Multi-tenant user** | Two requests for different tenants concurrently | No role or cache mixing |
| **Performance regression** | Baseline-equivalent load, measure latency/CPU/QPS | Meets budget while keeping security invariants |

### 14.1. Property-based testing

Invariants verifiable via generated inputs:

- Replacing A's permitted resource with B's unpermitted resource must never flip the decision to allow.
- Adding 100 unauthorized objects must not increase the user's counts/aggregates.
- Changing action `read` to `delete` or `export` must not reuse a cached `read=allow`.
- Changing batch order or running concurrently must not alter per-resource permissions.
- Changing cache warm-up order across users/tenants must not alter permitted datasets.
- Increasing cache hit rate must not increase erroneous `allow`s after revocation.

The key is comparing **effective decisions and scopes**, not just speed and success response counts.

## 15. Hands-on exercise: optimizing the PDP for a reporting SaaS

**Scenario:** `GET /reports` displays 30 reports per page. The API performs 30 ACL loads and 30 remote PDP calls; each report has tenant, owner, region, classification, and ACL. Some `restricted` reports require recent MFA. The system is multi-tenant and users hold different roles per tenant.

### Requirements

1. Diagram the processing path from token verification, PEP, ACL store, PDP, and DB to response and audit; mark every round trip.
2. Define metrics to measure: p50/p95/p99, PDP call count, attribute fetch duration, DB queries, CPU/memory, cache hit, deny, and revoke propagation.
3. Build test fixtures with at least two tenants, two analysts in the same tenant with different ACLs, one admin, `restricted` reports, and revocable roles/grants.
4. Propose two designs: (a) batch ACL/PDP, (b) authorized query combined with PDP for conditions not pushable to the DB.
5. Compare hypothetical costs and identify risks of each design regarding pagination, total counts, field scope, and MFA conditions.
6. If using caching, describe keys by subject/action/resource/tenant/context, versioning, TTL, invalidation, and behavior on PDP failure.
7. Write positive/negative tests for mixed batches, same-tenant BOLA, cross-tenant, wrong action, expired context, revocation on cache hit, and concurrent requests.
8. Benchmark across multiple load levels, both cold/warm and post-policy update; verify not only latency but also allow/deny decision distributions.
9. Select an approach based on budget and risk: reject any optimization that leaks data counts, misses ACLs, or grants permissions post-revoke past commitment.

**Completion criteria:** call count/latency drops via set-based processing or efficient queries, yet the API still accurately enforces subject–action–resource–context, object-level and tenant permissions, ABAC conditions, revocation mechanisms, and fail-closed behavior.

## 16. Key principles to remember

1. **Policy evaluation cost is not just policy expression runtime.** Loading principals, roles, ACLs, metadata, PDP network hops, and enforcement usually form the bulk of the cost.
2. **Measure the right scope**, especially p95/p99 and dependency access counts; do not rely solely on policy engine microbenchmarks.
3. **N+1 authorization** is a common bottleneck; batching and authorized queries help cut round trips.
4. **Optimizations must preserve subject–action–resource–context boundaries**, along with tenant, ACL, RBAC/ABAC, row/column scope, and audit obligations.
5. **Caches and local PDPs lower latency but require versioning, invalidation, and revocation control.**
6. **PDP/attribute provider failures must never become allows**; timeouts, concurrency limits, and circuit breakers must combine with fail-closed behavior.
7. **Performance evaluation is incomplete without security regression tests**, covering BOLA, cross-tenant, revocation, cache hits, pagination, and race conditions.
