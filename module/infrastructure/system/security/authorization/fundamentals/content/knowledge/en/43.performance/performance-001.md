# PDP latency: measuring and optimizing authorization decision latency

In a multi-tenant application, a `GET /tenants/A/documents/doc-21` request may need to check roles, membership, owner, document status, ABAC policies, and object-level permissions. If every decision has to call a remote policy service, read multiple data sources, and evaluate a large rule set, latency can become a significant portion of the response time. However, **skipping the authorization step to go faster is not performance optimization**: it is creating an access vulnerability.

**PDP latency** is the time taken for a **Policy Decision Point (PDP)** to return an authorization decision from the required inputs and policy data. When optimizing, it is also necessary to consider the time for the **Policy Enforcement Point (PEP)** to prepare inputs, fetch attributes via the **Policy Information Point (PIP)**, call the PDP, enforce the result, and access the resource. These parts typically sit on the critical path of the API.

This lesson belongs to the **Performance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The examples combine the **subject–action–resource–context** model, RBAC/ABAC, object-level and tenant authorization, server-side enforcement, policies, auditing, and security testing during performance optimization.

## 1. PDP, PEP, PIP: which component's latency should be measured?

The three components have different responsibilities:

| Component | Responsibility | Example of time to measure |
|---|---|---|
| **PEP** (Policy Enforcement Point) | Receives the request, obtains the verified identity, calls the policy, blocks ALLOW/DENY, and executes the action | From the start of the permission check until the decision is completed |
| **PDP** (Policy Decision Point) | Evaluates the policy to determine ALLOW or DENY | From when the PDP receives complete input data until it returns the effect |
| **PIP** (Policy Information Point) | Provides attributes needed for rules: membership, ACL, owner, tenant, context | Latency of each membership/resource/group fetch |

The PDP can be deployed **in-process** (a library/engine within the same service) or **via RPC/HTTP** to a separate service. With a remote PDP, the time seen by the client is not just the CPU time to evaluate the policy, but also includes network, connection pool, serialization, queueing, and possibly remote attribute queries.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as API / PEP
    participant M as Membership / PIP
    participant P as PDP
    participant R as Repository

    U->>E: GET document
    E->>E: Authentication + parse action
    E->>M: Fetch verified membership/attributes
    M-->>E: Subject & tenant context
    E->>R: Resolve resource metadata by tenant
    R-->>E: Owner, status, version
    E->>P: Evaluate subject/action/resource/context
    P-->>E: ALLOW or DENY + policyVersion
    alt DENY or evaluation error
        E-->>U: Block access
    else ALLOW
        E->>R: Query with tenant/permission scope
        R-->>E: Permitted data
        E-->>U: Response
    end
~~~

In other systems, the PDP may call the PIP directly, or the policy may be enforced right inside SQL. **Draw the actual flow before measuring**, avoiding labeling the combined database and network time as "PDP latency" without understanding the spans.

### Two easily confused concepts

- **Policy evaluation latency:** the time to execute rules on a prepared input set, e.g., `eval(input, policy)`.
- **Authorization decision latency:** the time the PEP must wait to obtain a result, which may include fetching attributes, connecting, executing policy, and controlled retries.

Reports should clearly state which metric is being measured. A PDP with very low evaluation time can still make an API slow if the PIP has to query N times or RPCs queue up for a long time.

## 2. Decomposing latency on the critical path

Let:

- `T_authn`: authenticating/decoding the identity context.
- `T_attributes`: looking up membership, ACL, owner, tenant, and resource state.
- `T_transport`: serialization, queue, and network of policy calls.
- `T_policy`: evaluating the policy once input is ready.
- `T_enforce`: handling the decision and building scoped queries.
- `T_data`: accessing business data after being permitted.

For a **simple sequential** flow:

~~~text
T_request ≈ T_authn + T_attributes + T_transport
          + T_policy + T_enforce + T_data + T_other
~~~

This formula is a conceptual model, not an exact sum for every system: some operations run in parallel, a PIP may sit inside the PDP, and overlapping span measurements can double-count. The important time is the **actual measured critical path from the request**, not an arbitrary sum of numbers on a dashboard.

An **illustrative** latency budget example, not an industry standard:

| Part | Hypothetical budget for a single request |
|---|---:|
| Authentication and routing | 8 ms |
| PIP/attributes for decision | 20 ms |
| RPC to PDP and serialization | 12 ms |
| Policy evaluation | 5 ms |
| Enforcement and data query | 65 ms |
| Remainder/buffer | 40 ms |
| **Example total target** | **150 ms** |

These numbers should not be copied as a real-world SLO. Choose a budget based on product requirements, infrastructure capabilities, and measured data. In particular, **component p95/p99 values cannot be added together and claimed as the total request p95/p99**; percentiles must be computed from the corresponding end-to-end data.

### Questions to ask when requests are slow

1. Is it slow on cache misses or also on cache hits?
2. Is the remote PDP slow because of network/queue or the evaluation process itself?
3. Does the PIP suffer from N+1 queries per resource, group, or attribute?
4. Do decisions share the same `action`, `resource.type`, and `policyVersion`?
5. Is time lost during cold start/compilation or bundle reload?
6. Does a single request load hundreds of objects and check permissions sequentially?
7. Is the system retrying too much and amplifying latency while the policy service is failing?
8. Has a shift in the ALLOW/DENY ratio changed the execution path distribution compared to before?

## 3. Why p50 is not enough: p95, p99, throughput, and tail latency

**p50** is the median: about half of the measurements do not exceed that value. **p95** and **p99** describe the upper levels of the distribution; p99 is often sensitive to queues, GC pauses, network spikes, connection reuse, or an unusual data access branch. They cannot replace raw data on timeouts and request counts.

| Metric | Question answered |
|---|---|
| `p50` | What is the typical experience? |
| `p95`, `p99` | Is the tail of the distribution severely slow? |
| `request_rate` | How many evaluations per second does the PDP receive? |
| `in_flight`, queue depth | Is there contention due to concurrency or an undersized pool? |
| `timeout_rate` | How many requests fail to receive a decision on time? |
| `evaluation_error_rate` | How many requests cannot evaluate the policy? |
| `cache_hit_ratio` | Does it reduce evaluation counts, and within what scope? |
| `decision_distribution` | Is the ratio of ALLOW, DENY, and ERROR changing abnormally? |

A chart with a good p50 but a spiking p99 can cause critical tasks to time out frequently, especially when a single request needs **multiple** authorization checks. Conversely, optimizing p99 by skipping ACL checks is an unacceptable trade-off.

**SLOs must state their scope clearly:** for example, "99% of PDP evaluations in normal document-read flows complete within the chosen internal threshold, at design load, when dependencies are healthy," accompanied by SLOs for **decision availability** and end-to-end requests. Thresholds, load, observation windows, and error accounting must be published; this example does not impose a fixed threshold.

## 4. Common sources of slow PDP performance

| Cause | Symptom | Improvement and safety condition |
|---|---|---|
| **PIP N+1** | Each object or group triggers a DB/RPC call | Batch lookups, scoped and indexed queries; still check every returned object |
| **Remote PDP multiple hops** | Fast CPU evaluation, long client wait | Connection reuse, sensible network topology, consider in-process PDP |
| **Cold start / policy compile** | Spikes after rollout/restart | Precompile/load bundles before serving traffic, controlled warm-up |
| **Complex rules or scanning large datasets** | CPU/eval time grows with relationship count | Preprocess data, index, policy simplification, partial evaluation when appropriate |
| **Redundant attributes or large payloads** | Serialization and parsing take excessive time | Minimal input schema; avoid sending entire documents/tokens to the PDP |
| **Unindexed membership/ACL queries** | DB wait grows as data grows | Index by tenant/subject/resource; query plans and load tests |
| **Exhausted connection pool** | High queue and p99 under rising concurrency | Pool/bulkhead, capacity planning, and backpressure |
| **Retries on timeout** | PDP traffic rises while already failing | Shared deadline, very small retry budget, and idempotent where valid |
| **Wrong or stale cache** | High hit rate but wrong decisions | Redesign cache with full scope and revisions; prioritize safety |
| **Heavy synchronous logging** | Fast decision but high PEP latency | Controlled asynchronous structured logging, preserving mandatory audit |
| **Rules calling external functions** | Unstable latency | Reduce external dependencies, provide appropriate PIP snapshots |

No single technique fits every workload. If measurements show most of the time is spent in the PIP, optimizing the policy engine's CPU may barely change API latency.

## 5. N+1 authorization: the classic performance bug when reading lists

Suppose a list endpoint returns 100 documents, and the code calls the PDP sequentially once per record:

~~~typescript
// Inefficient: 1 list lookup + N remote PDP calls.
const documents = await repo.listByTenant(tenantId);

const visible = [];
for (const doc of documents) {
  const decision = await remotePdp.decide({
    actorId: principal.userId,
    action: "document.read",
    resourceId: doc.id
  });

  if (decision.effect === "ALLOW") visible.push(doc);
}
return visible;
~~~

The issue is not just latency. If `listByTenant` already returned 100 documents without authorization, unauthorized information may enter memory, caches, logs, or pagination. Furthermore, paginating first and filtering afterward produces empty or incomplete pages; counts can leak the total number of records in the tenant.

### Better approaches

- **Query pushdown:** push expressible tenant, membership, owner/ACL/ABAC conditions as predicates into the query.
- **Batch authorization:** when policy cannot be pushed down to SQL, evaluate a bounded batch of resources, but only do so when the engine supports equivalent semantics and does not expose unauthorized data.
- **Precompute relations/indexes:** for structured memberships or group hierarchies, normalize/index trusted relationships instead of rebuilding them per object.
- **Policy-aware pagination:** filter by permissions **before** pagination and counting; if impossible, design a safe pagination algorithm instead of faking counts.
- **Measure PDP call count too:** `authorization_evaluations_per_request` helps detect N+1 even if each call's latency is small.

An illustrative SQL query for a **read** policy: active tenant members can read documents they own, tenant-visible documents, or admins within the same tenant have read permission.

~~~sql
SELECT d.id, d.title, d.version
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = m.user_id
    OR d.visibility = 'tenant'
    OR m.role = 'admin'
  )
ORDER BY d.id
LIMIT $3;
~~~

**This is an example policy, not an automatic translation for all RBAC/ABAC.** If there are also group ACLs, classifications, or special policies, the query must accurately express those conditions. Tests must prove SQL and PDP decisions are consistent, including out-of-tenant cases, private documents, and users with revoked memberships.

For search/export/batch, you cannot apply a "performance boost" by skipping per-resource checks without equivalent enforcement at the query or policy layer.

## 6. Local PDP vs. remote PDP: practical trade-offs

| Criterion | In-process / sidecar PDP | Centralized remote PDP |
|---|---|---|
| **Path latency** | Usually avoids some network hops | Incurs network/RPC/queue overhead |
| **Version management** | Needs policy bundle sync across many instances | Easier to manage centrally, though rollout/versioning still applies |
| **Dynamic data** | Needs reliable PIP/revision mechanisms | Can integrate centralized PIP, still has query costs |
| **Fault isolation** | PDP error may affect the process or node | Policy service outage can affect many callers |
| **Scaling** | Scales with service replicas | Scales PDP independently, requires capacity planning |
| **Security** | Must protect permissions to modify bundle/engine in service | Must protect network, mTLS, audience, authz for evaluate API |
| **Observability** | Requires standardized traces/metrics across instances | Easier to measure shared service, but must link spans with PEP |

You cannot conclude that local or remote should always be used. If a policy uses continuously updated membership data, a fast local evaluator using a stale snapshot can be wrong; if a remote PDP has all trusted attributes and is well optimized, it can meet targets. The choice should be based on **end-to-end latency, permission consistency, operational cost, and fault tolerance**.

**Policy bundle version is not synonymous with permission-data version.** Changing a user's role can change the decision even though Rego/Cedar/policy source has not been redeployed. Do not treat caching the bundle in-process as sufficient to guarantee up-to-date authorization data.

## 7. Reducing PIP cost without losing decision correctness

An ideal authorization request carries **the fewest attributes needed yet enough to decide accurately**. Attributes should come from authoritative server-side sources.

| Attribute | Example source | Performance and safety notes |
|---|---|---|
| `subject.id` | Verified token/session | Do not trust client-asserted `userId` |
| `membership.status/role` | Membership table | Query/index by tenant + subject, check revocation |
| `resource.tenantId/ownerId` | Repository | Tenant-scoped lookup, do not take from body |
| `resource.status/version` | Current record | Supports TOCTOU protection and cache invalidation |
| `groups/ACL` | Group/sharing relations | Batch lookup within accessible scope |
| `policyVersion` | Controlled PDP/bundle | Record the actual version used |
| `stepUp/context` | Server-side assurance state | Do not reuse expired values long-term |

Reasonable optimization practices:

1. Only look up attributes that the rules for the **current action** actually need.
2. When multiple memberships/groups are needed, use batch queries instead of one request per relation.
3. Avoid querying the entire org chart if only the target tenant's membership is needed.
4. Use indexes with a tenant prefix matching common queries; evaluate query plans as load grows.
5. For data that does not change within a single request, avoid repeated fetches, but do not extend a policy-violating snapshot across multiple requests.
6. When the PIP is unavailable, return an **evaluation error** and block the operation; do not substitute client-sent attributes or untrusted ALLOW caches.

**Do not trade off by dropping tenant checks:** a membership query by `user_id` without `tenant_id` can pick up a role from another tenant—both a security bug and misleading in profiling because the query looks "fast".

## 8. Decision caching: reducing latency while preserving permission boundaries

Caching can reduce the number of PDP evaluations, but it can also prolong a **revoked** permission. Distinguish between:

- **Policy bundle cache:** holds verified, versioned policy code/rules.
- **PIP data cache:** holds membership/ACL/owner with a clear revision/invalidation strategy.
- **Decision cache:** holds `ALLOW` or `DENY` for the corresponding input.
- **Resource/result cache:** holds returned business data; carries leak risk even if the decision is right.

### Dimensions to consider when designing a decision cache key

~~~text
Cache key concept:
  verifiedSubjectId
  + verifiedTenantId
  + action
  + resourceType/resourceId
  + policyVersion
  + membership/ACL/resource revisions
  + security-relevant context
~~~

Avoid raw string concatenation prone to collisions; use canonical encoding. Do not include raw access tokens, cookies, or secrets in keys or logs. Fields such as client IP, time, device assurance, and policy conditions should only be included in the key when the system has matching semantics and consistency; if they are too volatile, **not caching the decision** is the better option.

Example risk:

~~~text
T0: Binh is granted read access to doc-21.
T1: PDP returns ALLOW; service caches for 10 minutes.
T2: Admin revokes Binh's permission.
T3: Binh requests doc-21 again.
T4: If the stale ALLOW cache is trusted unconditionally, data is exposed.
~~~

A 10-minute TTL is an illustrative assumption; **a shorter TTL only shrinks the stale window**, it does not provide immediate revocation guarantees. For systems requiring immediate permission revocation, the PEP must check the current revision/source of truth or choose not to cache ALLOW for that action.

**Negative caching (DENY/403/404)** also needs scoping: a `DENY` for user A must not apply to user B; a 404 before permission was granted must not block someone newly granted access. Never let a cache hit bypass authentication or ownership/tenant guards.

### When should you not cache?

- Decisions for high-risk actions: granting admin, transferring ownership, deleting a tenant, financial approvals.
- Policies depending on rapidly changing conditions or requiring execution-time guarantees.
- No reliable invalidation/revision mechanism exists for memberships and resources.
- Subject/action/resource/context cannot be fully represented in the key without exposing sensitive data.
- Shared CDN/proxy caches without proper user and tenant isolation mechanisms.

**Cache hit ratio is not a security metric.** Optimize hit ratio only after proving every hit still corresponds to a valid decision in the current context.

## 9. Deadlines, timeouts, and fail closed

A request must not wait on the PDP indefinitely. Yet a timeout must also never be turned into ALLOW to "avoid annoying the user."

Example status interpretation:

| PDP Result | Meaning | PEP Handling |
|---|---|---|
| `ALLOW` | Policy confirmed permission for the specific input/version | Proceed with repository guards |
| `DENY` | Policy confirmed permission is not granted | Block: 403 or 404 per API contract |
| **Timeout / unavailable / malformed response** | No trustworthy decision available | **Fail closed**, return appropriate service error; record evaluation error |
| Input missing required attributes | Insufficient basis to decide | Do not ALLOW; deny or evaluation error per policy contract |
| Missing authentication | No valid principal | 401 per authn contract, do not pretend it is a policy DENY |

A system may choose 503 for PDP unavailable, but must distinguish infrastructure errors from policy DENYs in audit/telemetry; do not pretend every PDP failure means "the user lacks permission."

### Shared deadline instead of unbounded retries

Suppose the PEP allocates a certain budget for authorization. If an RPC to the PDP has already consumed most of the budget, retrying the entire PIP and PDP chain can make the response slower, increase load while the system is already failing, and cause a **retry storm**.

Prefer:

1. Propagate the remaining deadline across PIP/PDP calls.
2. Set timeouts for network, connection acquire, and the overall operation.
3. Retry only when safely justified, within a small retry budget, with appropriate backoff/jitter.
4. Use connection pooling, bulkheads, and backpressure to prevent unbounded queueing.
5. If expired or an error prevents safe evaluation, **do not execute the business action**.
6. Measure timeouts, cancellations, dependency errors, and DENYs separately.

**Illustrative TypeScript pseudocode** for a PEP calling a remote PDP. Interfaces and error classes are provided by the application; this is not a complete production program:

~~~typescript
type Principal = { userId: string }; // From trusted authentication
type Resource = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: string;
  version: number;
};

type Decision =
  | { effect: "ALLOW"; policyVersion: string; decisionId: string }
  | { effect: "DENY"; policyVersion: string; decisionId: string };

interface PdpClient {
  evaluate(input: {
    principalId: string;
    action: "document.update";
    verifiedTenantId: string;
    resource: Resource;
    membershipRole: string;
    membershipStatus: string;
  }, options: { signal: AbortSignal }): Promise<Decision>;
}

async function updateDocumentWithAuthorization(
  actor: Principal,
  requestedTenantId: string,
  documentId: string,
  payload: { title: string; expectedVersion: number },
  deps: {
    repo: ScopedDocumentRepository;
    membership: MembershipStore;
    pdp: PdpClient;
    metrics: AuthorizationMetrics;
  }
) {
  const membership = await deps.membership.get(
    requestedTenantId, actor.userId
  );
  if (!membership || membership.status !== "active") {
    throw new ResourceNotVisibleError();
  }

  const document = await deps.repo.getMetadataInTenant(
    requestedTenantId, documentId
  );
  if (!document) throw new ResourceNotVisibleError();

  // Example runtime has AbortSignal.timeout; real systems
  // must compute a shared deadline, not reset the budget per step.
  const signal = AbortSignal.timeout(40); // 40 ms for illustration only
  const started = performance.now();
  let decision: Decision;

  try {
    decision = await deps.pdp.evaluate({
      principalId: actor.userId,
      action: "document.update",
      verifiedTenantId: requestedTenantId,
      resource: document,
      membershipRole: membership.role,
      membershipStatus: membership.status
    }, { signal });

    deps.metrics.observeDecisionDuration(
      performance.now() - started,
      decision.effect
    );
  } catch (err) {
    deps.metrics.observeEvaluationFailure(
      performance.now() - started
    );
    // Timeout/network/PDP error is not a policy DENY.
    // Do not proceed with UPDATE or use a stale ALLOW.
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "ALLOW") {
    throw new ResourceNotVisibleError();
  }

  // This UPDATE must still check tenant, actor, role,
  // owner, status, and expectedVersion in the database.
  const updated = await deps.repo.updateOwnedDraftIfAuthorized({
    tenantId: requestedTenantId,
    documentId,
    actorId: actor.userId,
    expectedVersion: payload.expectedVersion,
    title: payload.title
  });
  if (!updated) throw new ConflictOrNotVisibleError();

  return { id: updated.id, version: updated.version };
}
~~~

**Limitations to note:** `AbortSignal.timeout` requires runtime support, and an aborted signal **does not guarantee every client/transport has stopped**; adapters must pass the signal into RPCs and handle late-arriving results safely. The code does not yet illustrate full input validation, transactions, tracing, or caller-side cancellation. In production, use the **remaining end-to-end deadline**, rather than simply granting a fresh 40 ms after PIP steps have already spent time.

If a decision cache exists, the PEP must still apply all key, revision, invalidation, and update constraint rules. Caches must never become a policy bypass path on the timeout branch.

## 10. Data changing during evaluation: TOCTOU is also a latency issue

A flawed optimization reduces checks by reading metadata once and then allowing an operation long afterward without verifying current conditions.

~~~text
T0: An is the owner of doc-21, active membership.
T1: PEP calls PDP -> ALLOW.
T2: An admin transfers ownership of doc-21 to Binh.
T3: An UPDATEs doc-21 with WHERE id = ...
T4: The system allows the update even though permissions changed.
~~~

Even if PDP time is only a few milliseconds, concurrent changes can still happen. For mutations, re-bind the guard conditions in the **write statement or appropriate transaction**:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.version = $5
  AND d.deleted_at IS NULL
  AND m.user_id = $4
  AND m.tenant_id = d.tenant_id
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Example policy: editors/admins may only edit drafts they own within the tenant. This is a sample query, not an equivalent expression for every RBAC/ABAC policy. When ACLs or other object-level permissions exist, DB conditions must remain consistent with the policy; integration test to prevent **policy drift**.

**Never optimize by dropping WHERE tenant/owner/status/version or skipping affected-row checks.** A fast UPDATE that exceeds authorization is a security failure.

## 11. Instrumentation: seeing where the PDP is slow

Telemetry spans can be structured as:

~~~text
HTTP PATCH /documents/{id}
  ├─ authn.verify
  ├─ authz.resolve_membership
  ├─ authz.resolve_resource
  ├─ authz.pdp.request
  │    ├─ rpc.connect_or_pool_wait
  │    ├─ rpc.transport
  │    └─ pdp.evaluate
  ├─ document.update_scoped
  └─ audit.write
~~~

Labels/attributes should use **low-cardinality** values and contain no PII:

| Telemetry | Should store | Avoid |
|---|---|---|
| Decision latency histogram | action family, resource type, PDP mode, outcome | `userId`, `resourceId`, raw `tenantId` as labels |
| Evaluation error counter | failure class, service, PDP version cohort | Tokens, raw exceptions containing payloads |
| Cache hit/miss | cache kind, action family, result | Verbatim cache keys containing IDs/tokens |
| Trace | correlation ID, span latency, policy version when appropriate | Entire authorization input containing secrets |
| Authorized audit event | minimal subject/action/resource/tenant refs, decisionId, policyVersion | Raw cookies, OTPs, JWTs, document contents |

Example structured log from an evaluation:

~~~json
{
  "eventType": "authorization.evaluation",
  "requestId": "req-91",
  "decisionId": "dec-207",
  "service": "document-service",
  "action": "document.update",
  "resourceType": "document",
  "pdpMode": "remote",
  "policyVersion": "documents-v7",
  "effect": "DENY",
  "durationMs": 19.4,
  "pipDurationMs": 8.1,
  "result": "completed"
}
~~~

This is illustrative data; `durationMs` does not necessarily equal the sum of child spans when there is parallelism or overlap. On timeout, use an event or fields `result=evaluation_error` and `failureClass=deadline_exceeded`; **do not log a fake `effect=DENY`** if the PDP has not returned a decision. Even if `effect=ALLOW`, that does not confirm the business mutation committed: a separate outcome event is needed.

**Sampling:** do not drop all slow traces due to an overly low default sampling rate; use tail sampling or metric histograms to avoid losing the latency distribution. However, mandatory auditing of sensitive permission changes must not sacrifice reliability just to improve latency; use an outbox/queue and persistence strategy suited to requirements.

## 12. Optimizing policy evaluation without breaking semantics

Feasible techniques depending on the engine:

- **Reduce unnecessary rule branches:** dispatch by action/resource type instead of evaluating every rule on every request.
- **Index relationships:** query groups/ACLs/resource ancestry using tenant-scoped keys.
- **Normalize input:** avoid sending large unnecessary structures, validate schema before evaluation.
- **Precompile or compile cache:** load/verify policy bundles once at deployment, rather than parsing on every request.
- **Partial evaluation or policy specialization:** if the engine supports it, precompute policy parts independent of runtime data. Must preserve equivalent semantics and handle policy versions.
- **Batch membership/ACL lookups:** group requests when there are genuinely multiple resources under the same trusted context.
- **Reduce network hops:** co-locate deployments, reuse connections, consider a local PDP if appropriate.

Every optimization change must be accompanied by **ALLOW/DENY decision regression tests**, especially when policies have priority DENY conditions, owner permissions, groups, tenants, time constraints, and missing data. "Rule simplification" transformations must be proven not to widen permissions.

An important question: if a new policy is faster because it **skips some ABAC attributes**, is that an optimization or a bug? It is a bug unless there was a reviewed and tested decision to change permissions.

## 13. Load testing the PDP: measuring performance and security together

Measuring a PDP with always-ALLOW inputs from one dummy user is insufficient. Real-world load has many request types including DENYs, and uneven distributions across tenants, actions, resources, and ACL relationship sizes.

A realistic benchmark plan:

1. Define a representative workload: read object, update object, list/search, admin actions, background jobs.
2. Create fixtures with at least **two tenants**, users with the same role but different owners, suspended users, shared/private objects, and complex groups/ACLs.
3. Distinguish **warm cache / cold cache** and policy bundles before/after reload.
4. Run at increasing load levels; measure p50/p95/p99 and timeouts/errors, not just average throughput.
5. Add tracing to separate PIP, network/queue, evaluation, repository, and audit.
6. Measure **authorizations per request**; detect N+1 on lists or batches.
7. Simulate a slow/failing dependency to verify deadlines, backpressure, and fail closed behavior.
8. Mutate roles, owners, tenant scope, and ACLs while load is running to test invalidation and consistency.
9. Compare the optimized version against baseline on the **same data and load conditions**.
10. Count an improvement as successful only when error rates and permission decisions remain accurate.

### Benchmark and safety matrix

| Scenario | What to measure | Safety guarantee not to violate |
|---|---|---|
| 1 user, 1 object, ALLOW | Baseline latency | Only exact actor/action/resource/tenant |
| Valid user but wrong owner | DENY latency | No body returned, no update |
| Tenant A admin accesses tenant B object | DENY latency | No cross-tenant access even if policy CPU is fast |
| Suspended user | Deny latency | No stale ALLOW role used |
| List/search 100 objects with mixed ACLs | Number of PIP/PDP calls, request p99 | Results, count, and pagination properly scoped |
| Policy bundle reload | Cold-start spike | No unvalidated policy used |
| Remote PDP timeout | Error/timeout rate | No fallback to ALLOW |
| Membership PIP timeout | Error/queue latency | No taking role from body/client |
| Revocation while cache is warm | Hit ratio and response latency | Revoked permission not used beyond contract |
| Owner changes between evaluate and UPDATE | Time/lock contention | UPDATE has proper permission conditions |
| High concurrency | Queue depth, p99, saturation | Do not bypass PEP under heavy load |
| Retry burst during incident | Traffic amplification | Enforced budget and backpressure |
| Document with large ACL/groups | PIP query time, CPU | No misapplied group/tenant permissions |
| Two policy versions rolling out | Latency by version | Decisions bound to real version; no drift |
| Async worker changing permissions via queue | Queue age and authorization time | Valid permission at policy-defined time |

### What must benchmark results contain?

A useful report minimally includes:

- PDP model (local/remote), instance count, pool configuration, tenant count, and test ACL data.
- Policy version, run duration, load/concurrency, and action/ALLOW/DENY ratios.
- End-to-end and authorization decision p50/p95/p99 latency, timeout/evaluation error rates.
- PIP/PDP calls per request, cache hit/miss, cold/warm, queue depth.
- Changes made, consistency risks, and security regression results.
- Measurement limitations: staging differs from production, smaller dataset than real-world, network faults or rollouts not yet simulated.

**Do not compare two versions solely by p99 if request volumes or cache warm-ups differ.** Choose reproducible benchmark conditions and state uncertainties.

## 14. Decision table: where to prioritize optimization?

| If you measure... | Try solution... | Must re-verify... |
|---|---|---|
| High `pdp.evaluate` CPU | Simplify/compile/index policies | Equivalent ALLOW/DENY results |
| `pip.lookup` dominates | Batch, index, reduce queries | Attributes accurate per tenant, revocation |
| High RPC/queue | Local PDP, connection reuse, pooling | Policy version, workload identity, error handling |
| N+1 on lists | Query pushdown or batch authorization | Filter before pagination/count/export |
| Error spike after rollout | Preload/warm policy bundle, canary | Only activate verified bundles |
| Many cache misses | Cache policy/attributes with revision or valid decisions | Full-scope key, invalidation, no stale ALLOW |
| Timeouts rise when PDP fails | Deadlines, bulkheads, backpressure | Fail closed, no retry storm |
| Fast DB update on wrong object | **Fix authorization first**, do not treat as optimization | WHERE tenant/owner/version, no side effects |
| Synchronous log/audit causes slowdown | Durable outbox/buffer if appropriate | No lost mandatory audits, no false success |

Prioritize optimizations grounded in traces and benchmarks; **do not change architecture before knowing the bottleneck**. Some latency-reducing solutions can increase security complexity, so evaluate performance gains alongside provable correctness.

## 15. Common mistakes

| Mistake | Consequence |
|---|---|
| Looking only at `eval()` time while ignoring network/PIP | Fails to explain real PEP latency |
| Measuring only p50 or average | Hides p99/timeouts and saturation |
| Summing p99 of multiple spans as exact end-to-end number | Misinterprets percentiles |
| Skipping object-level checks because gateway verified token | BOLA/IDOR, cross-tenant bypass |
| Caching ALLOW solely by role or userId | Misapplied across action, resource, or tenant |
| Using policyVersion instead of membership/ACL revision | Fails to block revoked permissions |
| Unbounded PDP retries on timeout | Retry storm, higher p99, cascading failures |
| Timeout/PDP unavailable -> ALLOW | Fails open into an access vulnerability |
| Turning evaluation errors into indistinguishable audit DENYs | Misleading incident investigation/error metrics |
| Using userId/resourceId as metric labels | High cardinality, sensitive data leak |
| Loading all objects then filtering in API | N+1, broken pagination, data exposure risk |
| Batch optimization allowing out-of-scope partial objects | Data leak despite higher throughput |
| Cutting mandatory audits to reduce latency without durable replacement | Loss of evidence for permission changes |
| Dropping owner/tenant conditions in UPDATE after ALLOW | Race/TOCTOU creates unauthorized updates |
| Testing performance without testing DENY/cross-tenant | Looks "fast" while authorization is broken |

## 16. Implementation and operations checklist

- [ ] Clearly define **policy evaluation**, **authorization decision**, and end-to-end request latencies.
- [ ] Trace authn, PIP, PDP queue/network/eval, PEP/repository, and audit steps.
- [ ] Track p50, p95, p99, timeouts, evaluation errors, saturation, and calls/request.
- [ ] Set SLOs/budgets grounded in workload and load, without treating example numbers as standards.
- [ ] Ensure PDP inputs come from verified principal, tenant, resource, role, and context.
- [ ] Eliminate N+1 and redundant queries; list/search/count/export filter by permissions before returning.
- [ ] Evaluate local vs. remote PDP based on latency, data freshness, rollout, and failure domain.
- [ ] Caches include full action/resource/tenant/context/revision; never use TTL as an instant revocation guarantee.
- [ ] Timeouts and dependency errors **fail closed**, with deadlines, backpressure, and accurate error auditing.
- [ ] Mutations keep database tenant/owner/status/version guards against TOCTOU.
- [ ] When optimizing policies, run regressions for ALLOW/DENY, RBAC/ABAC, owner, and tenant.
- [ ] Benchmark warm/cold, concurrency, outages, revocation, and mixed policy versions.
- [ ] Metrics contain no tokens/PII or high-cardinality IDs; sensitive audits remain reliable.
- [ ] Recognize an optimization only when performance improves **and authorization guarantees do not degrade**.

### Self-check

1. How does policy evaluation latency differ from authorization decision latency when the PDP is a remote service?
2. Why does a low p50 fail to prove an endpoint has a stable experience when requests must check multiple objects?
3. Why cannot you sum the p99 of PIP, PDP, and DB and conclude that is the request p99?
4. A list endpoint has 100 objects and calls the PDP 100 times sequentially. What optimizations are both safe and avoid N+1?
5. Which authorization decision dimensions are missing from an `ALLOW` cache keyed by `userId + role`?
6. When an admin revokes membership without changing the policy bundle, why is `policyVersion` insufficient for cache invalidation?
7. Should a PDP timeout be logged as a policy `DENY` or an `evaluation_error`? May the PEP proceed with the UPDATE?
8. Why can a local PDP be faster yet not necessarily safer than a remote PDP if permission attributes are stale?
9. When document ownership changes between PDP evaluation and SQL UPDATE, what conditions are needed to protect permissions?
10. How do you design a benchmark to prove an optimized build is faster while still blocking BOLA, ABAC bypasses, and cross-tenant access?

**Remember:** Optimizing **PDP latency** means reducing decision-making cost **without changing the set of permitted actions**. Measure the real critical path, watch tail latency, locate the PIP/N+1/network/queue causes actually slowing things down, use bounded caching and batching, enforce deadlines and **fail closed**, and verify with both performance tests and object- and tenant-level authorization tests.
