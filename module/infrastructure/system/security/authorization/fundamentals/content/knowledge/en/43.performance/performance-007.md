# Large policy set: Optimizing performance when authorization policies grow large

## Learning objectives

After this lesson, learners can:

1. Explain why a **large policy set** increases authorization evaluation latency and cost, even in systems that have already authenticated users successfully.
2. Distinguish policy rule count, grant/ACL count, principal count, and resource count to pinpoint the real bottleneck.
3. Design ways to **narrow the candidate rule set**, compile policies, normalize attribute queries, and cache while preserving permission semantics.
4. Evaluate the impact of RBAC, ABAC, object-level permissions, and multi-tenancy on complexity, indexing, consistency, and security.
5. Measure performance stage by stage, test decision equivalence and load tolerance, and deploy server-side changes safely.

## 1. The problem: more policies make decisions harder to scale

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, **authentication** verifies who the subject is, whereas **authorization** determines whether the `subject` may perform an `action` on a `resource` within the current `context`. A valid token does not replace permission checks. Every time an API reads, modifies, deletes, exports data, assigns a role, or operates on a tenant, the system must still enforce authorization server-side.

When a system is small, a policy set might contain a few dozen rules. As a multi-tenant SaaS grows, the number of rules, roles, grants, ABAC attributes, and ACL relationships can multiply rapidly. If every request scans all rules, queries permissions per condition, and computes a fresh decision, API latency can spike sharply.

A **large policy set** is the situation where the number of policies or permission sets/relationships to evaluate is large enough that naive evaluation can no longer meet load, latency, or cost requirements. **There is no fixed "large" threshold** such as 1,000 rules: impact also depends on rule structure, selectivity, data size, request volume, engine, caching, PIP queries, and consistency requirements.

| Growth surface | Example | Common bottleneck |
|---|---|---|
| **Policy rule count** | Thousands of rules per action/tenant | Engine must select and evaluate many rules |
| **Role/permission count** | Role inheritance, large permission sets | Computing effective permissions, traversing role graphs |
| **Grant/ACL count** | Millions of object-sharing records | Relationship/ACL queries, indexes, joins |
| **Tenant count** | One platform serving thousands of tenants | Scope filtering, data isolation, and cache keys |
| **Attribute complexity** | ABAC needing department, classification, time, approval | PIP lookups, multiple network calls, volatile facts |
| **Request volume** | Hundreds or thousands of requests/s depending on environment | CPU, memory, connection pools, PDP saturation |
| **Decision fan-out** | List APIs returning many resources, GraphQL with many resolvers | N+1 authorization or per-object checks |

For example, a tenant with 200 roles—each carrying many permissions—and 100,000 documents with individual ACLs. You cannot simply "add caching" and assume requirements are met: **accurate object- and tenant-level authorization remains mandatory**, even with a latency budget of just a few milliseconds.

### Security semantics that must not change when optimizing

Good optimization preserves these invariants:

- **Default deny:** without a valid basis to allow, deny; never default to ALLOW due to missing data or evaluation timeouts.
- **Exact subject/action/resource/context:** caches or indexes must never reuse user A, tenant A, object A's decision for user B or object B.
- **Exact rule order and combining algorithm:** if `deny-overrides` applies, finding an ALLOW is **not enough** to skip relevant DENY rules.
- **Exact effective timing:** after revoking a role/ACL or updating a policy, stale decisions must not keep returning ALLOW past the system's committed bound.
- **Server-side enforcement:** a fast PDP decision helps nothing if the API/worker bypasses the PEP or leaks data through content caches.

A change that lowers p95 while accidentally allowing a user in tenant A to access tenant B is a **security failure**, not a performance improvement.

## 2. Decomposing the time of an authorization check

A decision typically goes through several steps:

```mermaid
flowchart LR
    A["API / worker: PEP"] --> B["Authenticate principal and scope"]
    B --> C["Read resource / tenant / context"]
    C --> D["Fetch roles, grants, ACLs, ABAC from PIP"]
    D --> E["Select policy candidates"]
    E --> F["PDP evaluate / combine"]
    F --> G["ALLOW / DENY + policy revision"]
    G --> H["PEP enforce or block"]
    H --> I["Audit + metrics"]
```

Critical-path latency can be approximated as:

```text
T_authz ≈ T_authentication_or_session
        + T_resource_lookup
        + T_attribute_fetch
        + T_candidate_selection
        + T_rule_evaluation
        + T_combination
        + T_cache_or_network
        + T_enforcement_overhead
```

This is a **component breakdown**, not an exact additive formula: steps may run in parallel, hit caches, share data, or overlap on the network. When measuring, use traces to see the actual critical path.

| Metric | Meaning | How to read it properly |
|---|---|---|
| `authz_duration_ms` p50/p95/p99 | Decision latency at PDP or PEP | Break down by action and resource type, avoid a single overall average |
| `attribute_fetch_ms` | Time fetching roles, ACLs, attributes | Detects N+1, heavy joins, or network dependencies |
| `candidate_count` | Number of rules evaluated after filtering | Measures indexing and partitioning effectiveness |
| `policy_evaluation_ms` | Time computing rules and combining results | Separates engine CPU from data queries |
| `cache_hit_ratio` | Hit rate of cache tiers | Must be monitored alongside stale decisions, versions, and invalidation |
| `policy_bundle_load_ms` | Time to load/compile policy | Deploy/restart risk, not just hot-path |
| `PDP_errors` / timeouts | Processing errors and timeouts | Errors must never be turned into ALLOW |
| `authorization_denied` | DENY rate by action/scope | An increase may reflect valid policy enforcement, not necessarily a bug |

**p95/p99** is helpful because heavy rules often execute only for specific actions. An `invoice.read` request can be fast, whereas `invoice.export` must evaluate ACLs, approvals, data types, tenant, and user-specific exceptions, forming the latency "long tail." Never trim permission checks just to make p95 look pretty.

### Why Big-O is only a starting point

Suppose there are `P` rules, `A` attributes to fetch, and `R` resources in a list. A naive evaluator might scan `O(P)` rules per decision, and a list API might make `O(R)` individual decisions resulting in `O(R×P)` evaluation rounds plus many I/O queries.

However, real policy engines may compile/index rules, skip irrelevant branches, leverage DB relations, or perform partial evaluation. Complexity depends on **problem structure**; never conclude an engine scans linearly without measuring with a profiler or trace. Rules **considered** is not the same as rules **actually executed**.

## 3. Narrowing the candidate set while keeping policy accurate

### 3.1. Filtering by action, resource type, policy scope, and tenant

Most policies pertain only to a specific set of actions/resources. For instance, an `invoice.export` rule need not be examined when the request is `project.comment.read`. You can build a registry/index:

```text
Index(action, resourceType, policyScope) -> candidate rule IDs

invoice.read    + invoice + global     -> [r01, r02, r08]
invoice.export  + invoice + tenant-a   -> [r12, r18, r20]
member.assign   + membership + global  -> [r30, r35]
```

However, **you must never filter out rules capable of governing the outcome**:

- **Global** rules applying across all tenants, such as `account.disabled` or `deny_if_sensitive_resource`.
- **Tenant-specific** rules and approved exceptions.
- **Resource/subject** rules depending on attributes or ACL relationships.
- **Higher-priority DENY** rules overriding an ALLOW under the active combining algorithm.
- Rules with wildcards, inheritance, action/resource groups, or conditions spanning multiple scopes.

Safe filtering must preserve **soundness**: every rule that could affect the decision must appear in the candidate set. Over-narrowing easily creates **false ALLOWs** (omitting deny rules) or **false DENYs** (omitting grant rules). Consequently, comparing the candidate evaluator against the full evaluator is a **security test**, not merely an optimization test.

Practical candidate selection example:

```mermaid
flowchart TD
  A["Request: invoice.export, tenant A"] --> B["Exact action/type rules"]
  A --> C["Global wildcard / guard rules"]
  A --> D["Tenant A scoped rules"]
  A --> E["Resource/ACL-specific policies"]
  B --> F["Union + dedupe rule IDs"]
  C --> F
  D --> F
  E --> F
  F --> G["Evaluate + combine with original semantics"]
  G --> H["Decision, policy revision, evidence"]
```

**Important:** That union represents **candidate selection**. You cannot arbitrarily take "first matching ALLOW" if the engine uses deny-overrides or priority-ordered rules. Lists must preserve ordering/priority semantics whenever the engine requires them.

### 3.2. Partitioning policies by business domain

When policies grow large, they can be split by:

- Service and resource family: billing/invoice, project/document, identity/membership.
- Action namespace: `invoice.read`, `invoice.export`, `role.assign`.
- Tenant scope: global bundle combined with tenant-specific bundles.
- Rule type: global security guardrails, business grant rules, time-bounded exceptions.

Partitioning lowers the rule count loaded per service and simplifies ownership. Yet **partition boundaries must mirror protection boundaries**. A billing-specific bundle must never lose the global rule blocking access when an account is locked; tenant A's policy must never accidentally apply to tenant B.

If splitting into multiple PDPs or bundles, explicitly specify **policy combination**. For example:

```text
Decision:
  if global_guardrails == DENY: DENY
  else evaluate scoped policy using documented combining algorithm
  if a required input/policy is unavailable: apply explicit fail policy
```

This is an **illustrative design strategy**, not the default semantics of every policy engine. A system with explicit DENYs, priorities, obligations, or `INDETERMINATE` outcomes must define full combination rules rather than collapsing everything into booleans and guessing.

### 3.3. Compilation, pre-processing rules, and partial evaluation

Some policy engines support policy compilation, indexing, or **partial evaluation**: pre-applying stable facts so only conditions needing per-request inputs remain. For instance, static policies and fixed actions can be pre-prepared, while `subject.tenant_id`, `resource.owner_id`, and current ACL state must be supplied at decision time.

Notes:

1. **Never accidentally freeze dynamic attributes as constants**, such as role grant timestamps, `valid_until`, or a transferred resource's tenant.
2. "Frozen" fact sets require proper versioning and invalidation.
3. Given the same policy and facts, the optimized evaluator must produce the **exact same result** as the reference evaluator.
4. Benchmark both the **hot-path** and compile/load/reload costs; fast startup compilation does not compensate for prolonged stale policies.

When policies deploy across many instances, artifacts and revisions must be immutable. "Compile once" is safe only if the evaluator actually uses the currently active revision rather than continuing to run old logic after a policy change is activated.

## 4. Optimizing permission data: RBAC, ABAC, ACL, and tenant

### 4.1. RBAC: computing effective permissions safely

With many roles and role inheritance, a decision may require expanding a role graph. Improvements include:

- Maintain role/permission relationship representations indexed by `subject_id`, `role_id`, `permission`, and `tenant_id` as appropriate.
- Avoid querying once per role; batch-read role memberships and role-permission mappings per request.
- If precomputing effective permissions, invalidate whenever role memberships or inheritance relations change.
- Preserve tenant/organization and resource scope in permission data, never turning tenant A's `admin` into a system-wide `admin`.
- Validate the role inheritance graph to prevent cycles and unintended indirect grants.

**Trade-off:** Materialized permissions cut joins/graph traversals but risk **stale grants** after revocation. For sensitive actions, satisfy the revocation enforcement contract rather than passively waiting for caches to expire.

### 4.2. ABAC: avoiding sequential PIP calls and untrusted attribute sources

An ABAC policy might depend on `department`, `employment_status`, `resource.classification`, `tenant`, `business_hours`, and `approval`. If each condition calls a separate microservice, wait time can dwarf rule engine evaluation time.

Options:

- **Planned batch/fetching:** load required attributes in fewer, bounded calls.
- **Request-scoped memoization:** an attribute from the same source/version can be reused, avoiding N+1.
- **Action-based schemas:** fetch only attributes needed for applicable rules, while still covering global denys.
- **Authoritative sources:** tenant, owner, and account status must never be accepted blindly from the client.
- **Missing-attribute semantics:** missing `classification` must not default to `public`; handle per policy, typically denying access.

If caching ABAC attributes, keys must include appropriate scope (subject/resource/tenant, version, locale/time if impactful) and lifetimes never exceeding validity bounds like `grant.valid_until`. Never cache time-dependent decisions past their expiration boundary.

### 4.3. Object-level ACLs: querying relations instead of loading everything

In document systems, each resource may be shared with many users/groups. Loading all ACLs of all documents into memory before filtering is infeasible. Queries should usually start from the **current object** or the **permitted object set** under trusted constraints.

Illustrative SQL checking direct user or group read permission:

```sql
SELECT EXISTS (
  SELECT 1
  FROM document_acl a
  WHERE a.tenant_id = :tenant_id
    AND a.document_id = :document_id
    AND a.action = 'document.read'
    AND (
      a.subject_user_id = :user_id
      OR a.subject_group_id IN (
        SELECT gm.group_id
        FROM group_memberships gm
        WHERE gm.user_id = :user_id
          AND gm.tenant_id = :tenant_id
      )
    )
) AS has_direct_or_group_read;
```

This is **one ACL check**, not full authorization. The system must still evaluate account/session state, global policies, the **actual document's** tenant, grant expiration, deny rules, and business conditions. `:tenant_id` must come from trusted context; never use unverified client input.

Consider indexes on `document_acl(tenant_id, document_id, action)`, `group_memberships(tenant_id, user_id, group_id)`, plus subject/filter indexes per plan. Run `EXPLAIN (ANALYZE)` in a suitable test environment to check scanned rows, selectivity, and query times; never hardcode one index set for every DB.

### 4.4. Multi-tenant: partitioning must not break isolation

For large tenants, partitioning/indexing by tenant helps limit scanned data. However:

- Each request must identify which tenant the principal belongs to and which tenant the actual resource belongs to.
- Queries/filters must bind the **data's tenant**, not just trust a `tenant_id` in a token or URL.
- Cache keys must isolate tenant and resource; never apply tenant A's ALLOW to tenant B.
- Global rules (account locks, sensitive classification, risk-based denys) still apply after partitioning.
- Cross-tenant exceptions need explicit scope, approvers, expiry, and auditing; never "swap tenant IDs" to bypass logic.

Partitioning data can speed up queries, yet **is not an authorization mechanism on its own**. Permission rules must still be verified before returning or modifying data.

## 5. Optimizing list APIs: avoiding N+1 and post-pagination filtering

A common performance and authorization bug in list APIs:

1. Query 100 resources without permission constraints.
2. Call PDP/PIP separately for each resource.
3. Drop DENIED objects and return the rest.

This causes **N+1** queries or dozens/hundreds of RPC calls. Worse, if the app **paginates before filtering by permissions**, users may see empty pages, miss valid resources, or leak data via counts, cursors, and response times.

### 5.1. Pushing allowed predicates down to the query layer

If a rule can be safely expressed in SQL (e.g., same tenant, owner, or ACL), use a database prefilter to fetch only candidate objects. Illustrative example:

```sql
SELECT d.id, d.title, d.tenant_id
FROM documents d
WHERE d.tenant_id = :effective_tenant_id
  AND (
    d.owner_id = :subject_user_id
    OR EXISTS (
      SELECT 1
      FROM document_acl a
      WHERE a.document_id = d.id
        AND a.tenant_id = d.tenant_id
        AND a.subject_user_id = :subject_user_id
        AND a.action = 'document.read'
        AND a.revoked_at IS NULL
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

**Important limitation:** This query covers only **part** of a hypothetical policy. It omits group grants, explicit denys, global policies, ABAC conditions, ACL expiration, and session state. It may serve as the final result set only if proven **fully equivalent** to active read permissions; if used solely as a prefilter, remaining objects **must still pass through PDP/PEP** so unauthorized data is never returned.

To avoid **missing** authorized resources, an intermediate prefilter must be a **superset** of the ALLOW set (every potentially permitted object passes through), letting the PDP filter accurately afterward. Overly strict prefilters cause **false DENYs**. Conversely, queries with complex explicit denys or wildcards must never be roughly translated into SQL while dropping critical conditions.

For large lists, you can:

- Use a tested query compiler to emit equivalent predicates when the policy subset permits.
- Use batch `authorizeMany` instead of calling once per object.
- Separate authorization metadata from sensitive payloads: never load/serialize confidential bodies before permission is granted.
- Keep sorting deterministic and paginate over the authorized set; never fetch 20 rows, return 3 after filtering, and treat that as a full page.
- Watch `COUNT(*)` and cursors: metadata can leak out-of-scope counts if computed over the entire table.
- For search/full-text indexing, filter results by authorization before returning snippets, facets, highlights, and total counts.

### 5.2. Distinguishing batch check from batch authorize

**Batch check** groups multiple questions into one call to save round trips; **batch authorize** ensures every `(subject, action, resource, context)` tuple is still evaluated independently under policy. Never take an `ALLOW` on the first item and blindly grant the entire batch.

Example batch of 100 documents:

```json
{
  "subject_id": "user-42",
  "action": "document.read",
  "resources": [
    { "id": "doc-a", "tenant_id": "tenant-a" },
    { "id": "doc-b", "tenant_id": "tenant-b" }
  ]
}
```

The `tenant_id` field here can only be trusted if the API/PDP **loaded it from a server source**, never letting the client construct the whole list and treating it as truth.

Batch results might look like:

```json
{
  "policy_revision": "v42",
  "decisions": [
    { "resource_id": "doc-a", "effect": "ALLOW" },
    { "resource_id": "doc-b", "effect": "DENY" }
  ]
}
```

The PEP may return `doc-a` data only while the decision remains valid; never reuse batch `ALLOW` to access `doc-b`. If policy bundles or permission sources change across items, define batch snapshot/consistency semantics and handle per contract.

## 6. Designing a verifiable candidate rule selector

One approach is **building an index per policy revision**, selecting candidates by action/resource/tenant, and passing all candidates to an evaluator preserving original semantics. The snippet below is **pseudo-TypeScript**, not a specific engine's default API:

```ts
type Effect = "ALLOW" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
type RequestContext = {
  subjectId: string;
  action: string;
  resourceId: string;
  resourceType: string;
  tenantId: string;
};

type PolicyBundle = {
  revision: string;
  index: CandidateIndex;
  allRules: readonly Rule[];
};

async function authorize(
  request: RequestContext,
  bundle: PolicyBundle
): Promise<"ALLOW" | "DENY"> {
  const facts = await loadAuthoritativeFacts(request);
  // Verify resource tenant, membership, grant and account state.
  if (!facts.isTrustedAndComplete) return "DENY";

  const candidates = bundle.index.findUnion({
    action: request.action,
    resourceType: facts.resource.type,
    tenantId: facts.resource.tenantId,
    includeGlobalGuards: true,
    includeWildcardRules: true,
    includeResourceRules: true
  });

  // Combine all relevant effects by the policy's documented semantics.
  // This evaluator understands explicit DENY, no-match, error and priorities.
  const effect: Effect = await evaluateWithOriginalSemantics({
    request, facts, candidates, policyRevision: bundle.revision
  });

  // Example fail policy for sensitive endpoints:
  // indeterminate/not-applicable cannot grant access.
  return effect === "ALLOW" ? "ALLOW" : "DENY";
}
```

This snippet assumes `CandidateIndex.findUnion` was built accurately and `evaluateWithOriginalSemantics` executes the full approved combining algorithm. `isTrustedAndComplete` is an abstraction: in real policies, some attributes may be **optional**; distinguish mandatory facts from attributes with defined defaults. Do not require every attribute if rules do not need it.

**Index design principles:**

1. **Never drop wildcard/global denys.** Rules applying to all actions or all tenants must always be included if they can affect the outcome.
2. **Never take tenant from the client.** Select candidates using trusted resource tenant and principal membership.
3. **Preserve ordering.** For first-applicable or priority-based policies, index order must remain equivalent to the full set.
4. **Never convert INDETERMINATE to ALLOW.** Timeouts or missing rules/attributes must follow the defined fail policy.
5. **Version immutably.** Index and policy bundle must share the **exact same revision/digest**; never pair a v42 index with v43 rules.
6. **Measure and test equivalence.** Compare against the reference evaluator on both grant and deny cases, not just a few "happy path" requests.

### 6.1. Why can finding ALLOW early be wrong?

Suppose:

```text
r1: ALLOW document.read if user has viewer role in tenant A
r2: DENY document.read if document.classification = secret
combining algorithm: deny-overrides
```

If an index prioritizes `r1` and returns ALLOW immediately, the user can read secret documents even though `r2` applies. Similarly, if partitioning strictly by tenant A while `r2` is a global rule, `r2` could be dropped from candidates.

**Proper design** gathers both `r1` and `r2` (when matching action/resource scope), evaluates relevant conditions, and combines them. Short-circuiting inside an engine is valid only when **semantically exact**, such as stopping on a decisive explicit DENY under deny-overrides if no extra obligations/explanation side effects require evaluation. Never implement external short-circuiting just for speed.

### 6.2. Explanations and obligations

Some policies also return `reason_codes`, `matched_rule_ids`, `obligations`, or `advice`. Two engines both returning ALLOW can still be **semantically different** if one drops an obligation to mask data or write extra audit records.

Therefore, equivalence tests must compare **all security-meaningful outputs**, not just a boolean:

```text
reference: DENY, reason=CLASSIFICATION_BLOCK, revision=v42
optimized: DENY, reason=CLASSIFICATION_BLOCK, revision=v42
=> equivalent for this case

reference: ALLOW, obligation=MASK_PII
optimized: ALLOW, obligation=NONE
=> NOT equivalent, even though both are ALLOW
```

Do not log raw sensitive data or full policy traces in production if log viewers lack clearance. Use reason IDs and revisions for auditing, enabling verbose traces only in controlled environments/flows.

## 7. Caching speeds things up but can break permissions

Common cache layers:

| Layer | What can be cached? | Risks to check |
|---|---|---|
| Compiled policy | AST, bytecode, index per revision | Index/rule revision mismatch, unsynchronized rollouts |
| Role/grant cache | User's effective roles/permissions per tenant | Role revoked while cache remains valid |
| Attribute cache | Department, tenant membership, object owner/status | ABAC uses stale attributes |
| ACL/relationship cache | Object or group permissions | Object transferred owner, user unshared |
| Decision cache | ALLOW/DENY for equivalent requests | Wrong keys, stale ALLOW, omitted context/time |
| HTTP/content cache | Post-authorization responses | Serving private data to another principal/tenant |

### Cache keys must reflect decision scope

A key like `userId + action` is **insufficient** for object-level authorization. Generally, it must distinguish:

```text
subject / session or relevant authz version
action
resource identity + resource tenant
policy revision
grant/ACL/attribute versions (if decision depends on them)
context dimensions affecting decision (time/approval/classification...)
```

You do not necessarily need to concatenate every raw field into the cache key; a **version/epoch** mechanism or pre-use validation can substitute. What matters is never reusing `ALLOW` for **two requests with different policy outcomes**.

### TTL and revocation timing

When a user loses a role at `t_commit`, all new requests from `t_effective` must follow the new permissions per contract. If the system promises immediate revocation, caches must not retain ALLOW until a long TTL expires; sufficiently strong invalidation/version checks are needed. If a delay `W` is accepted, measure and guarantee no stale ALLOW **past** that bound.

Suppose a grant is valid only until 11:00, and an ALLOW decision is cached at 10:59 with a 10-minute TTL. The cache entry must still expire for that grant **no later than 11:00** (per `valid_until` semantics). Technical TTLs must never extend expired permissions.

### Race: invalidation arrives before stale result is cached

```mermaid
sequenceDiagram
    participant P as PDP A
    participant S as Policy / grant source
    participant C as Decision cache
    participant B as API B
    P->>S: Read grant version 10
    Note over P,S: PDP A slows down before cache write
    S-->>C: Revoke grant v11 + invalidate
    P->>C: Store ALLOW(v10) after invalidate
    B->>C: Authorize new request
    C-->>B: Stale ALLOW(v10) - bug
```

Merely "deleting key on revoke" does not handle this race. Defenses include monotonic versions/epochs, checking versions at write **and** read time, fencing, or equivalent consistency mechanisms. On Redis, event bus, or permission-store failures, define an explicit **fail policy** for sensitive endpoints; never reuse old ALLOWs indefinitely.

### Tenant-aware caching and preventing data leaks

In multi-tenant SaaS, a cache keyed by `resourceId` colliding across two tenants can return the wrong data or decision. Use non-colliding resource identifiers or include the appropriate tenant in keys; **still verify the actual resource**. Content caching must consider identity, tenant, roles, private data, and HTTP cache headers; an accurate authorization decision at origin will not fix a CDN sharing responses incorrectly.

**In summary:** cache optimization succeeds only when paired with **validity semantics** and verification equivalent to calling the PDP directly.

## 8. Distributed deployment and reliability under load

A large policy set also carries **distribution and loading** costs. If every instance loads a huge bundle at startup, memory spikes, prolonged cold starts, registry load, or revision skew can happen.

### Preparing and activating versioned policies

Recommended cycle:

1. Build an artifact with an immutable `policy_revision` and digest.
2. Check syntax, correctness, compatibility, and benchmarks in CI/staging.
3. Load/compile **alongside** the active version on each instance, respecting memory limits.
4. After verification succeeds, switch the active revision **atomically per instance**.
5. Update the index/cache with the same version; avoid mixing an old index with new rules.
6. Canary a controlled subset of instances/tenants; watch both latency and decision deltas.
7. After the effective timestamp, ensure all relevant PEPs stop serving decisions from unaccepted versions.

Switching atomically per process **does not mean** the whole system switches simultaneously. You need a propagation contract, timestamps, revision-lag metrics, and handling for stale replicas. For **emergency privilege-tightening** policies, stop routing sensitive actions to old replicas when they could return unauthorized ALLOWs.

### Controlling system resources

Operational tactics:

- **Bound request concurrency** to PDP/PIP, with bounded queues and risk-aligned timeouts; never turn timeouts into ALLOW.
- **Prefetch/batch** attributes or relations used together, while avoiding reading unnecessary cross-tenant data.
- **Backpressure** when the PDP saturates; prioritize correctness and availability of essential actions over dropping permission checks.
- **Safe warm-up** of compiled bundles/indexes; avoid pre-warming real users' ALLOW decisions without justification.
- **Capacity planning:** measure CPU, heap, GC pauses, DB/RPC pools, index build times, and policy sync as rules scale.
- **Isolate caches and policy data:** never share cache key namespaces across environments or tenants with distinct isolation requirements.

A separate central PDP can scale replicas and load balance; an embedded PDP avoids network hops yet increases memory across every API/worker. Evaluate **total cluster cost**, not just single-request latency at low load.

## 9. Meaningful benchmarks: faster without changing outcomes

### 9.1. Define the workload before optimizing

You cannot optimize well by replaying a single ALLOW request on a warm cache. Workloads must represent:

- **Policy sizes:** small, medium, and large sets (e.g., 100, 1,000, 10,000 rules in a **simulated** dataset, not standard thresholds).
- **Action mix:** read, write, delete, export, share, role assignment, and privileged actions.
- **Outcomes:** sufficient ALLOW, explicit DENY, default DENY, and missing-attribute error cases.
- **Tenants:** small/large tenants, tenants with no custom rules, tenants with many exceptions, multiple tenants concurrently.
- **Selectivity:** actions matching few rules, actions triggering wildcards/global guards, or complex policies.
- **ACL relations:** objects with no ACLs, huge ACLs, nested group memberships, ownership transfers.
- **ABAC context:** dynamic attributes, time-limited grants, and time-dependent policies.
- **Cache:** cold, warm, cache misses, invalidation, policy reloads, instance restarts.
- **Load levels:** single request, high concurrency, sustained peak, bursts, and dependency error rates.
- **Fan-out flows:** lists, search, GraphQL resolvers, export jobs, and batch checks.

Before measuring, define **SLOs/load limits** per product needs: e.g., `p95 authorization <= 20 ms` under a well-described workload (**illustrative** value, not a universal standard). If the whole API has only a 50 ms budget, a 100 ms network PDP call is unacceptable; yet you must never sacrifice post-revoke denial to hit that number.

### 9.2. Repeatable benchmark methodology

An evaluation should separate two measurement types:

**Microbenchmarks** measure candidate selection, compile/index, evaluator, and cache lookups in isolation with fixed synthetic inputs. Useful to verify code changes actually reduce CPU/allocations.

**End-to-end load tests** run from PEP through PDP/PIP/DB/cache/worker as in production, using defined authorization data. Only end-to-end tests reveal round trips, connection pool bottlenecks, network behavior, and execution-path side effects.

Procedure:

1. Pin policy revision, fixture data, seed, resource specs, service/engine versions, and connection pool limits.
2. Generate realistic distributions: skewed tenants, common and rare roles, objects with special ACLs.
3. Run controlled warm-up; measure cold and warm separately without mixing results.
4. Ramp load in steps and hold long enough for GC, caches, and pools to stabilize; record actual request rate and completed requests.
5. Collect p50/p95/p99, CPU, memory, network/DB calls, cache hit/miss, `candidate_count`, timeouts, and policy revision.
6. **Compare outputs against the reference evaluator** and verify zero false ALLOWs and zero cross-tenant data leaks.
7. Repeat multiple times and analyze variance; conclude an improvement only under equivalent benchmark conditions.

Example **hypothetical** benchmark recording format, not measurements of a real system:

| Test build | Policy rules | Candidates/request (p95) | PDP p95 | API p95 | Decision divergence |
|---|---:|---:|---:|---:|---:|
| Baseline full scan | 10,000 | 10,000 | 70 ms | 145 ms | 0 in test set |
| Indexed candidates | 10,000 | 64 | 12 ms | 70 ms | 0 in test set |
| Indexed + PIP batch | 10,000 | 64 | 9 ms | 42 ms | 0 in test set |

Key takeaway from the table: reducing candidates **does not guarantee** proportional API latency drops if PIP, DB, and network still dominate runtime. "0 in test set" **does not prove** equivalence for all inputs; expand coverage with property-based and boundary testing.

### 9.3. Measurement data must stay safe

Never put real tokens, passwords, sensitive user info, or policy secrets into traces/benchmark reports. Use synthetic test data or policy-sanitized data. Split metrics by action/tenant using **cardinality-bounded labels**; never turn millions of `user_id`, `resource_id`, or `policy_rule_id` values directly into Prometheus labels. For per-request details, use access-controlled traces/logs with appropriate sampling.

## 10. Testing correctness before, during, and after optimization

### 10.1. Differential testing with a reference evaluator

When switching from full scan to a candidate-indexed evaluator, verify **identical facts, identical policy revision, and identical semantics** yield identical decisions and obligations. An effective approach keeps a reference evaluation path in tests (not necessarily on the production hot path) and compares it against the optimized path.

Example **pseudo-Vitest/TypeScript**; `fixture`, `referenceEngine`, and `optimizedEngine` are project adapters:

```ts
import { describe, it, expect } from "vitest";

describe("large policy set optimization", () => {
  it("preserves full policy decisions and obligations", async () => {
    const policy = await fixture.policyBundle({
      revision: "v42",
      ruleCount: 10000,
      includeGlobalDeny: true,
      includeTenantOverrides: true
    });

    const testCases = await fixture.authorizationScenarios({
      tenants: ["tenant-a", "tenant-b"],
      includeAllow: true,
      includeExplicitDeny: true,
      includeMissingAttributes: true,
      includeExpiredGrants: true,
      includeResourceOwnershipChanges: true
    });

    for (const scenario of testCases) {
      // Freeze time and input facts so both paths see identical context.
      const snapshot = await fixture.freezeTrustedFacts(scenario);
      const baseline = await referenceEngine.evaluateAll(policy, snapshot);
      const optimized = await optimizedEngine.evaluateIndexed(policy, snapshot);

      expect(optimized.effect).toBe(baseline.effect);
      expect(optimized.obligations).toEqual(baseline.obligations);
      expect(optimized.policyRevision).toBe(baseline.policyRevision);
    }
  });
});
```

Tests must cover **wildcards**, **global denys**, priorities, multiple matching ALLOW/DENYs, direct grants, group memberships, role inheritance, object ACLs, and tenant rules. If the engine returns explanations/reason codes, compare semantically required fields while allowing clearly defined harmless formatting differences.

### 10.2. Property-based and metamorphic testing

Beyond fixed fixtures, seeded random inputs can verify properties:

- **Adding an unrelated rule** for another action/resource must not alter current decisions.
- **Changing a resource's tenant** from same-tenant to cross-tenant cannot turn an unauthorized request into ALLOW without a valid exception.
- **Adding an applicable global deny** under deny-overrides must yield DENY.
- **Revoking the sole grant** cannot leave the same action returning ALLOW past the effective timestamp.
- **Reordering index entries** must not change outcomes if rule semantics are order-independent; conversely, order must be preserved under priority/first-applicable policies.
- **Identical revision and facts snapshot** must yield identical decisions across API A and API B, aside from explicitly specified rollout transitions.

Properties must carry full preconditions. For instance, "adding a DENY rule always yields DENY" holds only when the rule **actually applies** and the combining algorithm prioritizes DENY. Never assert false assumptions over an engine and mistake right results for bugs.

### 10.3. Security regression in APIs and workers

Optimized paths must still be tested at the PEP. Suggested matrix:

| Code | Scenario | Mandatory security result |
|---|---|---|
| LP-01 | Tenant A user reads permitted object A | ALLOW; exact data |
| LP-02 | User A reads tenant B object | DENY/404, return no B data |
| LP-03 | Viewer attempts `invoice.export` without grant | DENY, create no file |
| LP-04 | Viewer role and global classification deny both match | DENY per deny-overrides |
| LP-05 | Wildcard rule omitted from test index | Differential test FAIL, block optimization release |
| LP-06 | Resource lacks mandatory tenant/owner/attribute | Never ALLOW with missing facts |
| LP-07 | Document A ACL permits, document B does not | Independent decision per object |
| LP-08 | User changes role/tenant on warm cache | Never serve ALLOW past effective bound |
| LP-09 | Policy v43 tightens access, instance B still on v42 | B stops serving stale ALLOW past mandatory bound |
| LP-10 | Grant expires while decision cache TTL remains | DENY from `valid_until` |
| LP-11 | List query spans objects A/B | Return permitted objects only; count/cursor leaks no B objects |
| LP-12 | Batch `authorizeMany` mixes allowed and denied items | Independent decision per item |
| LP-13 | PDP/PIP disconnected or timed out | Never auto-ALLOW; zero side effects |
| LP-14 | Permission revoked post-enqueue before export worker | Worker enforces contracted policy, creates no unauthorized export |
| LP-15 | Reload policy index v42/v43 in same process | Never mix revisions/indexes; audit versions |
| LP-16 | Two tenants share identical resource ID in fixture | Cache never serves cross-tenant ALLOW |
| LP-17 | API returns 403 after mutation already committed | FAIL: zero side effects allowed |
| LP-18 | Load exceeds threshold and circuit breaker opens | Never drop permission checks to boost throughput |

Note that tests must distinguish `401` (unauthenticated/invalid token) from `403` (authenticated but unauthorized); `404` may be appropriate to conceal resource existence. Never replace deny outcomes with authentication errors to mask RBAC/ABAC bugs.

### 10.4. Correctness testing for large lists

A vital case for search/list:

```text
Dataset: 100 documents matching the same search query.
Documents 1..60: user may read
Documents 61..100: user lacks permission
List API: page size 20, stable sort.

Expected:
- Across pages, user sees all 60 permitted documents, no duplicates/omissions.
- Zero content, highlights, or file URLs from the 40 forbidden documents.
- Total count/cursor (if exposed) reflects permitted set, never leaking the 40 documents.
- Every item checked against active policy/context.
```

If an API fetches a 20-object page first and filters down to 3 objects, you cannot claim later pages work properly merely because "those 3 objects were valid." That is the difference between **per-item security** and **correct list/pagination semantics**. When data changes concurrently, specs must clarify consistency/cursor behavior and test boundaries.

## 11. Diagnosing slowdowns caused by large policy sets

During a latency incident, never rush to slap decision caches across the whole system. Use traces and metrics to isolate the bottleneck:

| Symptom | Hypothesis to verify | Investigation step |
|---|---|---|
| High PDP CPU, `candidate_count` near total rules | Rule selection unindexed or wildcards too broad | Profile evaluator, measure branch/lookup, check selectivity |
| High PIP latency, DB/RPC scales with resources | N+1 attribute/ACL lookups | Trace per resource, batch reads, check query plans |
| p99 spikes on policy reload | Compile/index or GC pauses | Measure bundle load, heap, active revision, and startup |
| Slow list endpoints with uneven pages | Post-pagination permission filtering | Inspect SQL, predicates, counts, and cursors |
| High cache hit rate yet still slow | Combination CPU/serialization or backend bottleneck | Trace post-cache hot path instead of watching hit ratio alone |
| High cache hit rate, false ALLOWs post-revoke | Stale decision / invalidation race | Compare grant/policy versions across PEPs, repro warm–revoke–assert |
| Sudden spike in DENYs after deploy | Wrong policy semantics, rule precedence, or candidate index | Differential test pre/post revision and audit reasons |
| One replica returns ALLOW, another DENY | Version skew, local cache, or differing attribute sources | Check digests, revisions, source versions, and per-replica caches |
| Memory climbs as tenants grow | Duplicate per-tenant policy/bundle copies | Measure heap per bundle, share immutable base where appropriate |
| PDP timeouts under load | Saturation in CPU, pools, or network | Step load tests, backpressure, capacity planning, fail policy |

### Practical optimization sequence

A risk-reducing roadmap:

1. **Verify correctness first:** define policy semantics, enforcement points, revocation contracts, and tenant scopes.
2. **Measure bottlenecks:** add tracing separating PIP/DB, selection, evaluation, caching, and network; profile with representative workloads.
3. **Fix N+1 and query paths:** batch attributes, add justified indexes, avoid reading full ACLs.
4. **Shrink policy candidates:** index by action/resource/scope while keeping global/wildcard rules.
5. **Compile/partial evaluation:** optimize static rules while guaranteeing invalidation of dynamic facts.
6. **Controlled caching:** start with compiled policies and low-churn attributes; add decision caches only after freshness/versioning is sound.
7. **Scale capacity:** scale PDP/PIP, bound concurrency, optimize bundle loading, never fail-open.
8. **Prove equivalence + rollout:** differential tests, canary, non-side-effecting shadow evaluations, monitoring both latency and erroneous ALLOW/DENYs.

Performance changes must be **reviewed like policy changes** whenever they can touch the decision path. A new cache key or flawed candidate filter can create a vulnerability just as severe as deleting a tenant check in a rule.

## 12. Capstone exercise: Large policy set for a multi-tenant SaaS

### Scenario

A document management system has:

- 2,000 tenants with varying sizes and resource counts.
- 20,000 total policy rules, including global guards, action/resource rules, and time-bounded tenant exceptions.
- Extensive per-document ACLs, alongside per-tenant viewer/editor/admin roles.
- `GET /documents` returns paginated lists; `POST /documents/:id/export` enqueues file export jobs.
- Policy: users need read permission per document; `classification=restricted` documents cannot be exported without appropriate approval; service account workers must not bypass the initiating user's permissions.

A **hypothetical** measurement shows `GET /documents` has high p95 because the API calls the PDP per item, and the PDP fetches memberships/ACLs over multiple RPCs. The engineering team proposes:

1. Split policies by tenant and load only rules for the tenant sent in the client header.
2. Index by `action` and return immediately upon hitting any ALLOW.
3. Cache `ALLOW` by `userId + action` for 10 minutes.
4. Fetch 20 documents from the DB, filter via PDP, and return the current page.
5. If the PDP times out, permit the request to avoid downtime.

### Practice questions

1. For each proposal, identify the **security or functional correctness risk**.
2. Design a safer candidate selector handling global denys, tenant rules, and resource ACLs.
3. Name at least **four benchmark metrics** and two workload types to measure.
4. Write one test for **revoked ALLOW** and one for **paginated lists** proving optimization preserves permissions.
5. Propose a phased rollout plan and rollback/containment criteria if a new policy fixes an over-granting bug.

### Solution guide

**Question 1 – Identifying risks:**

| Proposal | Problem | Alternative |
|---|---|---|
| Filter tenant by client header | Client can spoof another tenant; drops global guards | Use verified resource tenant and membership, plus global rules |
| Stop at first ALLOW | Drops explicit DENYs/priorities; breaks combining algorithm | Evaluate and combine all potentially applicable rules per semantics |
| Cache `userId + action` 10 min | Ignores resource/tenant/context and revocation | Full-scope key/version, invalidation, validity bounds |
| Paginate DB then filter permissions | Sparse pages, counts/cursors leak or drop items | Sound/equivalent query prefilter, batch checks, paginate on ALLOW set |
| ALLOW on PDP timeout | Turns system errors into permission holes | Fail policy granting no access when unverifiable, control load |

**Question 2 – Candidate selection:** union rules matching action/resource type, wildcards and global denys, tenant-scoped rules from trusted sources, resource/ACL rules, and active exceptions. Deduplicate, preserve priority/combining semantics, and evaluate against authoritative facts. Use a reference evaluator to compare decisions and obligations. Build indexes immutably per revision and never reuse across policy updates.

**Question 3 – Benchmarks:** measure p50/p95/p99 latency, candidate counts, PIP/DB RPC counts, CPU/heap/GC, cache hits and stale decisions, timeouts, and effective policy revisions. Workloads should include (a) read/list with many objects and skewed ACLs, (b) sensitive exports with global deny/ABAC alongside grant changes, plus cold/warm caches and concurrent load.

**Question 4 – Tests:**

```text
Test stale ALLOW:
  Given user has document.export on doc-A; API/worker caches ALLOW
  When grant is revoked and permission store commits
  Then past effective boundary, all PEPs/replicas/workers must DENY
  And create no export job, file, or unauthorized download URL

Test list:
  Given dataset with interleaved ALLOW and DENY objects across tenants
  When requesting all pages with fixed page size
  Then every returned item belongs to the ALLOW set
  And all ALLOW items appear completely without duplicates/omissions per pagination semantics
  And count/cursor/snippets disclose no DENIED objects
```

**Question 5 – Rollout:** run differential tests between full and indexed evaluators on protected fixtures and representative data; run load tests; deploy to staging and canary tracking revisions/latency/decision deltas; verify cache invalidation, export workers, and tenant boundaries. If an optimization causes **false ALLOWs**, halt or isolate sensitive paths, fall back to the proven-safe evaluator, and assess impact. Avoid **blindly rolling back** to an old policy revision known to over-grant just because DENY rates climbed.

### Lesson from the scenario

Poor performance can stem more from **attribute lookups** or **decision counts** than from rule count itself. A good plan cuts unnecessary work while keeping **global guardrails**, checking the right objects, and ensuring revocations take effect on time.

## 13. Checklist for large policy sets

1. **Measure true cost sources:** separate evaluation, candidate selection, PIP/DB/RPC, cache, network, and PEP; collect p50/p95/p99.
2. **Define correctness:** default deny, explicit deny, priorities, obligations, tenant/object scope, and revocation contracts.
3. **Never filter candidates unsafely:** global/wildcard rules, exceptions, tenant rules, resource/ACL rules, and deny-overrides remain covered.
4. **Index and compile by version:** policy artifacts, candidate indexes, and evaluators must never mix revisions.
5. **Optimize attribute lookups:** batch, request-scoped memoization, verified SQL indexes, eliminate N+1.
6. **Protect list/search:** check permissions before returning content, keeping pagination/counts/cursors accurate on the authorized result set.
7. **Safe caching:** full-scope keys or version checks; TTLs within validity bounds; handle revocations and invalidation races.
8. **Multi-tenant isolation:** never trust client-supplied tenants, avoid cross-tenant cache reuse, bound cross-tenant exceptions explicitly.
9. **Clear fail policy:** PDP/PIP errors, timeouts, and missing attributes must never grant access on sensitive operations.
10. **Test equivalence:** reference evaluator, property-based, ALLOW/DENY, obligations, and negative tests across API/workers.
11. **Measure under realistic load:** cold/warm, large rule sets, fan-out, grant/ACL mutations, policy reloads, and multiple replicas.
12. **Safe rollout:** controlled canary/shadow, monitor revision lag and security outcomes; have containment ready if false ALLOWs appear.

**Remember:** The **large policy set** problem is not "how to scan 20,000 rules faster at any cost," but **how to evaluate only the truly relevant policies while preserving identical decisions and protections**. Successful authorization optimization reduces latency and cost while proving zero unauthorized grants across subject, action, resource, context, object, and tenant.
