# Defining Authority and Procedures for Cache Deletion Operations

> **Chapter:** Operations  
> **Module:** DATA_CACHING  
> **Topic:** Defining Authority and Procedures for Cache Deletion Operations  
> **Purpose:** Organize decision rights, accountability, and control steps when invalidating or deleting caches in systems with Caffeine, Redis, Spring Cache, and HTTP/CDN. Caches reduce latency and origin load, yet improper operations can destroy effectiveness, overload the origin, or serve incorrect data.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **requester**, **business accountable owner**, **risk approver**, **technical executor**, and **result verifier**.
2. Build a **RACI** matrix and operational permissions by environment, service, cache region, tenant, data class, and impact level.
3. Choose when to invalidate a key, entity, tag, region, tenant, switch generation, or purge CDN—and when **not** to delete.
4. Establish the workflow **detect → classify → plan → approve → execute → reconcile → close**.
5. Assess risk level, key counts, cache misses, and origin load before authorizing an operation.
6. Contrast Redis `DEL`, `UNLINK`, `SCAN`, `FLUSHDB`, `FLUSHALL`, and their behavior on Redis Cluster.
7. Coordinate multi-JVM Caffeine L1, Redis L2, Spring Cache, and CDN.
8. Protect the DB using origin budgets, bulkheads, single-flight, TTL jitter, and bounded warm-up.
9. Design operation IDs, tickets, approvals, audits, retries/idempotency, and `PARTIAL`/`UNKNOWN` outcomes.
10. Apply break-glass procedures, rollback/containment, incident reviews, and testable runbooks.
11. Verify results using API SLOs, DB QPS, origin revisions, access controls, and concrete evidence.

## 1. Cache Deletion Is a Risk-Bearing Operational Action

A small `DEL` command on one key may cause a single subsequent cache miss. Yet wiping a region with millions of hot keys can push every request straight back to the DB. Both are "cache deletion," yet their approval requirements and safeguards differ completely.

Examples:

- Product `p17` changed its title; invalidate the `p17` projection and dependent representations.
- A serializer bug left 40,000 cached objects unreadable; fix the codec/switch namespace or clean the affected region.
- User permissions were revoked; stale cached authorization/private projections become a security/correctness defect.
- Redis just failed over and is cold; running `FLUSHALL` on top makes origin load far worse.
- CDN still returns HITs with stale pages after Redis was cleared; single-tier action fails end-to-end.

**A cache deletion operation is only valid when properly authorized, accurately scoped, and paired with consequence controls.**

## 2. Separate Business Decisions from Technical Execution

Two independent questions:

**Should the cache be invalidated?** Based on origin updates, freshness contracts, privacy/authz, user impact, cost, and deadlines.

**By what mechanism should it be executed?** Based on Redis topology, key schema, providers, TTLs, revisions, origin rate limits, observability, and verification.

A DBA capable of operating Redis does not automatically hold authority to purge any product's business data. A product owner can request a catalog refresh, yet should not automatically hold Redis admin credentials.

Three control layers:

1. **Business authorization:** resource, tenant, region, intent, and authoritative truth.
2. **Operational approval:** severity/risk, blast radius, change window, accountable owner.
3. **Technical enforcement:** scoped API/worker, narrow credentials, hard limits, revision fencing, audit.

Skipping a layer can produce syntactically valid execution for the wrong objective.

## 3. Distinct Actions Should Not Share One Generic `clearCache` Name

| Action | Effect | Risk Profile |
| --- | --- | --- |
| Invalidate exact key | Drop mapping for one codec-exact key | Usually low unless security/hot key |
| Invalidate entity | Drop all projections/variants of an entity | Requires dependency registry |
| Invalidate tag | Drop tag-grouped item set | Can be very large |
| Clear region | Drop an entire cache region | Cache avalanche |
| Purge tenant | Drop permitted tenant cache set | Cross-tenant, memory/QPS impact |
| Switch generation | Change namespace/epoch so old keys stop being read | Cold start, memory overlap |
| Purge CDN | Evict specific edge representations | Propagation delay, variants/ETags |
| Shorten TTL | Accelerate expiration | Does not prove origin is fresh |
| Redis flush | Wipe keyspace by Redis scope | Easily impacts unrelated services |
| Bypass cache | Read directly from origin | Can overload origin |
| Prewarm | Preload hot set | Origin QPS, race conditions |

**Operation names must reflect scope and impact**, not just Redis command names.

## 4. When Should You Not Delete?

Challenge a request saying "cache is wrong, wipe everything" when:

- The origin DB still returns bad data; the cache will simply refill bad values.
- Caffeine L1 still holds stale entries and only Redis is deleted.
- Read replicas lag; origin reads keep populating old revisions.
- Authorization/key composition is broken; purging does not fix permission boundaries.
- The cache is already cold from a deploy/outage; extra deletion slashes hit rates further.
- Redis is slow due to network/connection timeouts; deleting keys does not fix connectivity.
- A request needs read-your-writes; a revision floor fits better than a global purge.
- Stale data still complies with policy; wide deletion causes unjustified origin overload.
- The goal is complete PII erasure; Redis `DEL` does not erase copies in backups, clients, or logs.

**Verify root cause and origin readiness before choosing deletion.**

## 5. RACI: Who Requests, Who Is Accountable, Who Executes?

RACI:

- **R (Responsible):** Executes the action.
- **A (Accountable):** Holds ultimate accountability.
- **C (Consulted):** Provides input prior to action.
- **I (Informed):** Kept updated on outcomes.

Illustrative production matrix:

| Activity | Service Owner | Domain/Data Owner | On-Call/SRE | Security | DB/Platform |
| --- | --- | --- | --- | --- | --- |
| Scope the incident | A | C | R | C if sensitive | I |
| Confirm source revision | C | A/R | I | C if security | I |
| Estimate keys and origin impact | A | C | R | I | C |
| Decide exact-key purge | A | C | R | I | I |
| Approve region/tenant purge | A | C | R | C | C |
| Security emergency purge | C | C | R | A | C |
| Execute scoped worker | A | I | R | I | C |
| Monitor DB/origin budget | C | I | A/R | I | C |
| Verify business freshness/permissions | C | A/R | R | A if security incident | I |
| Close ticket and postmortem | A | C | R | C | C |

This matrix is an example; organizations must define explicit decision rights. **The Accountable approver for a decision may hold no execution credentials; a worker authorized to execute must never self-approve plans.**

## 6. Tiering by Impact Level

| Level | Scope | Suggested Authority |
| --- | --- | --- |
| L0 | Metrics/preview/dry-run | Principal with metadata read permission |
| L1 | Exact key/entity, noncritical own service | On-call via scoped tooling |
| L2 | Multiple entities or one tag | Service owner review + runtime guards |
| L3 | Production region or tenant | Two-person approval + origin capacity review |
| L4 | Cross-service/cross-tenant/wide CDN zone | Incident/change commander + affected owners |
| L5 | Redis DB/instance flush or guard bypass | Highly restricted emergency path or prohibited |

Do not count keys blindly: deleting one cached permission or rate-limit marker can carry higher risk than many immutable public assets.

Illustrative policy:

```text
allow if:
  principal.active
  AND action is allowlisted
  AND environment/service/region in principal grants
  AND tenant scope subset of grants
  AND plan.estimatedImpact within approved risk
  AND required approvals match planDigest
  AND plan not expired
else DENY
```

Never allow requesters to supply their own role or `skipApproval=true` to bypass policy.

## 7. Isolate Environments and Tenants

A developer authorized to clear a staging region does not implicitly hold production rights. Environments must be separated via credentials, endpoints, ACLs, and network controls; key prefixes are defense-in-depth, insufficient alone.

Example:

```text
cache:prod:catalog:t42:productSummary:p17:v3
cache:staging:catalog:t42:productSummary:p17:v3
```

Workers must never accept a Redis hostname/port or CDN purge token from a request body. Tenant IDs in request bodies must be checked against principal grants rather than trusting self-asserted claims.

## 8. Map Stakeholders and Cache Tiers

```mermaid
flowchart TD
    O["Operator / Incident lead"] --> A["Authenticated control API"]
    A --> W["Scoped invalidation worker"]
    W --> R[("Redis L2 / Cluster")]
    W --> E["L1 invalidation event"]
    E --> P1["Pod A / Caffeine"]
    E --> P2["Pod B / Caffeine"]
    W --> C["CDN purge"]
    P1 --> D[("DB/source")]
    P2 --> D
    R --> D
    W --> J["Durable operation + audit"]
```

Before acting, identify service writers/readers, key codecs, L1 instances, Redis topology, CDN variants, origin authority, outbox/invalidation pipelines, DB headroom, owners, and the audit sink.

**One Redis `DEL` does not mean every L1/CDN tier has been invalidated.**

## 9. Normal Change vs. Incident Emergency

| Topic | Normal Change | Incident |
| --- | --- | --- |
| Objective | Planned adjustment | Containment / restore SLO / correctness |
| Ticket | Change | Incident |
| Scope | Carefully previewed and bounded | Smallest sufficient to resolve incident |
| Approval | Per risk matrix | Incident commander / break-glass policy |
| Dry-run | Full | Abbreviated, never skipping authorization/hard caps |
| Rate budget | Per tested origin capacity | Tighter origin protection if needed |
| Audit | Intent/attempt/outcome | Mandatory with emergency justification |
| Verification | Per acceptance criteria | Prioritize correctness/user impact |
| Follow-up | Change review | Incident postmortem/action items |

**An emergency is never license for arbitrary deletion; tenant boundaries, access controls, and capacity budgets remain mandatory.**

## 10. Seven-Stage Standard Procedure

```mermaid
flowchart TD
    D["1. Detect and classify"] --> S["2. Verify source and scope"]
    S --> P["3. Plan / dry-run / load estimate"]
    P --> A{"4. Permissions & approval valid?"}
    A -->|No| X["DENIED / revise plan / request approval"]
    A -->|Yes| E["5. Bounded execution with audit"]
    E --> V["6. Verify tiers, revision, SLO"]
    V --> C{"Acceptance criteria met?"}
    C -->|Yes| F["7. Close ticket / postmortem"]
    C -->|Partial| R["PAUSED/PARTIAL/reconcile"]
    R --> P
```

Never skip origin verification when stale data is reported. If the DB has not updated yet, purging Redis/CDN will just refill the old copy.

## 11. Detect and Classify the Failure Mode Accurately

| Symptom | Possible Root Cause | Direction |
| --- | --- | --- |
| One product shows old revision | Delayed invalidation, stale L1 | Targeted invalidation |
| Redis GET timeouts | Network/client/Redis | Fix dependency, do not purge |
| Redis MISS after deploy | Cold cache/key version | Warm-up / origin budget |
| DB p99 spikes after TTL sync | Stampede/avalanche | Coalesce, origin admission |
| Stale CDN HTML | Edge cache or stale origin | Verify origin then purge exact variants |
| Revoked user still views profile | Authz/cache scope bug | Fail-closed + fix + scoped invalidate |
| Negative 404 after CREATE | Missing negative-cache invalidation | Invalidate exact resource |
| Mass deserialization exceptions | Schema/key mismatch | Fix producer/reader, targeted cleanup |
| Origin bypass also returns wrong data | Origin data bug | Fix origin first |

**First question: what is wrong with the response, which tier served it, and does the authoritative source already hold the right version?**

## 12. Verify the Authoritative Source

Record:

- Has the origin DB commit/event completed?
- Expected revision or policy generation?
- Read replica lag?
- Is data public, private, permission, or billing?
- Data freshness contract and stale allowance?
- Are old loaders/writers still running?
- Which tiers still hold stale versions?
- Has the root cause been fixed?
- Does a cache-bypass probe return the right result?

Example:

```text
DB authoritative: product rev105
Redis L2: rev104
Caffeine Pod A: rev104
Caffeine Pod B: rev105
CDN: rev104
```

Plans must align around revisions and dependent projections, not just raw keys. **5 minutes of remaining TTL does not prove freshness if the DB just committed rev105.**

## 13. Choose the Smallest Sufficient Scope

1. One wrong key: exact key / single entity.
2. One entity with locale/currency: resolve bounded variant/dependency set.
3. One broad tag: dry-run affected count and origin load.
4. Schema-breaking region: namespace/generation switch may be safer than scanning.
5. One impacted tenant: tenant-scoped approval and key codec.
6. Shared Redis: never run instance-wide flush for a service-specific issue.
7. Authz bug: fix policy/origin path first; do not treat purging as the sole remedy.
8. Low hit ratio alone while SLOs and origin are healthy: may not require deletion at all.

Illustrative plan:

```json
{
  "operationType": "INVALIDATE_ENTITY",
  "environment": "production",
  "service": "catalog-service",
  "region": "productSummary",
  "tenantRef": "t42",
  "entityId": "p17",
  "expectedMinimumRevision": 105,
  "requiredTiers": ["caffeine-l1", "redis-l2", "cdn"],
  "reasonCode": "STALE_AFTER_COMMIT"
}
```

This expresses **logical intent**; an adapter translates it into Redis keys/CDN tags only after authorization and dependency resolution.

## 14. Create Auditable, Approvable Plans

A production request should build an **immutable plan** rather than passing raw Redis commands directly. Required attributes:

| Attribute | Question |
| --- | --- |
| Operation ID | Which request is executing? |
| Environment/service/region | Exactly which system is impacted? |
| Tenant/entity/filter | Does it stay within authorized scope? |
| Action type | Exact evict, tag, region, generation, CDN? |
| Source revision floor | What minimum version must be observed? |
| Dependent tiers | Which L1, Redis, CDN, search projections are involved? |
| Risk level | How many requests can be affected? |
| Estimated key count | How many keys or representations? |
| Cost estimate | Expected origin QPS and warm-up duration? |
| Hard cap | Stop at how many keys/batches/seconds? |
| Precondition | Are origin commit and authz policy ready? |
| Change/incident ticket | Why does this request exist? |
| Approvals | Who confirmed scope and risk? |
| Plan digest/expiry | Was it altered post-approval or expired? |
| Rollback/containment | If partial, how is impact mitigated? |
| Verification criteria | What conditions qualify for `COMPLETED`? |

**Plans must not merely state "command to send to Redis"**; they must describe the valid state users and origins need to observe.

## 15. Dry-Run: Preview the Plan Before Touching Live Caches

A true dry run must **not mutate caches**—no deleting keys, no resetting TTLs, no accidentally advancing live source generations. Locate targets and quantify scale only:

```text
Operation: INVALIDATE_ENTITY
Scope: prod/catalog/productSummary/tenant=t42/entity=p17
Expected Redis keys: 3
Expected L1 regions: productSummary on 20 pods
Expected CDN tags: product:p17
Dependency source: Product DB rev105
Estimated additional DB read burst: low (hot key unknown)
Approvals: service on-call
Hard cap: 10 keys
Plan TTL: 10 minutes
Warnings: CDN purge propagation async
```

Dry runs must emit explicit uncertainties—e.g., key estimates via `SCAN` are non-atomic or an L1 pod is offline.

### Preview Visibility Is Also Scoped

Previews can expose tenant names, entity IDs, or key structures. Return role-appropriate metadata only; never expose Redis values containing PII, credentials, or sensitive raw HTTP headers.

## 16. Blast Radius: Do Not Just Count Keys

Operational risk spans at least five dimensions:

1. **Breadth:** keys, regions, tenants, Redis shards, CDN POPs, and pods.
2. **Hotness:** how many requests/s hit those keys?
3. **Origin cost:** how expensive is the DB query/recomputation?
4. **Consistency:** can stale versions or wrong permissions leak mid-transition?
5. **Recovery:** how much time, memory, and bandwidth does warm-up require?

For example, 1 ultra-hot product key may receive 5,000 requests/s, whereas a region of 10,000 cold keys gets only 200 requests/s total. Deleting the hot key can demand origin single-flight or prewarming; many cold keys may barely register.

### Reference Risk Matrix

| Risk | Signal | Guard |
| --- | --- | --- |
| Low | 1 noncritical key, ample origin headroom | Single operator + audit |
| Medium | 100 keys or one multi-URL CDN tag | Preview + service owner review |
| High | Production region/tenant, large hot set | Two-person approval + batch limits |
| Very High | Multi-service/global Redis, policy/security | Incident commander, DBA/security, break-glass |
| Unacceptable | Unclear origin/target, missing audit or permissions | `DENY` until verified |

Concrete thresholds must be calibrated by each organization against real workloads and SLOs; this table is not a universal fixed policy.

## 17. Estimate Origin Load Before Deletion

Suppose there are 20,000 eligible read requests/s:

- Caffeine L1 hit rate is 80% of total.
- Redis L2 hit rate is 90% of **L1 misses**.
- DB has a non-cache baseline of 400 queries/s.
- DB tested safe total capacity is 1,600 queries/s.

Normally:

\[
Q_{\mathrm{L2}}=20{,}000(1-0{,}80)=4{,}000/s
\]

\[
Q_{\mathrm{DB,cacheMiss}}
=4{,}000(1-0{,}90)=400/s
\]

\[
Q_{\mathrm{DB,total}}=400+400=800/s
\]

If Redis L2 is wiped cold while L1 retains its 80% hit rate, initial fallback demand is:

\[
Q_{\mathrm{DB,desired}}=400+4{,}000=4{,}400/s
\]

Exceeds 1,600/s. If L1 is also cleared fleet-wide and all requests fall through to the origin:

\[
Q_{\mathrm{DB,desired,allCold}}
=400+20{,}000=20{,}400/s
\]

**The DB cannot survive simply because Redis deletion returned OK.**

These calculations assume steady-state averages; actual load depends on hotness, unique keys, batching, single-flight, safe stale fallback, and admission rate. Measure origin demand/permitted/denied rather than actual DB QPS alone.

## 18. Distinguish Origin Demand from Actual Load Under a Limiter

If the DB permits at most:

\[
Q_{\mathrm{fallback,budget}}=1{,}600-400=1{,}200/s
\]

then even when post-L2-purge demand is 4,000/s, the limiter may allow only 1,200/s while 2,800/s are rejected, queued, or served safe fallbacks.

DB QPS may stay below threshold while users receive thousands of 503s per second. Approvals must therefore review:

- Desired origin fallback.
- Actual origin calls.
- Denied requests and SLA impact.
- Queue wait / bulkhead saturation.
- API error budget / latency.
- Whether business fallbacks permit bounded stale serving.

**"DB is not overloaded" does not mean the purge is safe for users** when a limiter is dropping heavy traffic.

## 19. Approval Rules and Separation of Duties

A normal production region purge should involve distinct responsibilities:

1. **Requester:** states objective and evidence.
2. **Service owner:** confirms region/origin/cache dependencies.
3. **Capacity owner (SRE/DBA):** confirms origin headroom, rates, and stop conditions.
4. **Approver:** approves the exact normalized plan/digest.
5. **Executor:** narrow-privilege worker/tool.
6. **Verifier:** validates data correctness and SLOs.
7. **Incident/change owner:** closes the ticket and owns outcomes.

Fewer individuals may cover roles for minor L1 actions. For bulk/high-risk operations, **requesters must never self-approve**, and approvers must not stretch broad approvals to cover different intents.

### Approvals Must Bind to Immutable Content

```text
Approval A-701:
  operation = op-205
  digest    = sha256(canonicalPlan)
  scope     = prod/catalog/t42/productSummary
  maxKeys   = 25,000
  mode      = GENERATION_SWITCH
  expires   = 2026-12-05T04:20:00Z
```

If an operator switches `t42` to `t77` or mode from generation switch to `FLUSH`, **the prior approval becomes invalid**.

## 20. Break-Glass Procedure

A permission-leak incident cannot wait for business hours to convene an approval meeting. Yet an emergency does not grant unlimited Redis admin rights to every on-call engineer.

Minimum break-glass controls:

- Strong user identity (MFA/step-up where available).
- Only designated roles can initiate emergency overrides.
- Mandatory incident/ticket + reason code.
- Minimal scope, hard-deny cross-environment/cross-tenant actions.
- Time-bound temporary entitlement with automatic expiration and revocation.
- Real-time alerts to security/incident commander.
- Durable audit intent before side effects, or a pre-approved independent emergency spool.
- Origin safety budgets and stop conditions remain active.
- Separate after-action review; actors cannot delete audit logs.
- Explicit handoff when authority transfers to the incident commander.

### When the Emergency Audit Sink Fails

You may need to fail closed or write to a **pre-designed, pre-approved durable fallback evidence store**. Never respond by disabling all logging and running `FLUSH`.

**Break-glass is a controlled procedure, not an invitation to run dangerous commands faster.**

## 21. Stage 4 — Execution-Time Authorization and Plan Lock

Before execution, the controller/worker must:

1. Authenticate both the human actor and the workload executor.
2. Verify active account status and tenant/environment/region permissions.
3. Enforce actor ≠ approver when policy requires separation.
4. Verify the ticket and immutable plan digest.
5. Check approval expiration, plan version, and environment mapping.
6. Re-check origin revision/policy generation and affected key estimates.
7. Verify per-operation count/rate budgets and global origin headroom.
8. Block execution if conflicting/concurrent plans target the same region.
9. Record `APPROVED` or `DENIED` with audit reason.
10. Allow execution only from trusted queues/workers, never raw caller commands.

Prior approval yesterday does not eliminate **execution-time rechecks** when permissions, ownership, capacity, or origin state may have changed.

## 22. Design a Control API Instead of Exposing a Redis Console

Example internal request:

```http
POST /internal/cache-invalidation/requests
Authorization: Bearer <operator-access-token>
Idempotency-Key: op-request-9a0
Content-Type: application/json

{
  "operationType": "INVALIDATE_ENTITY",
  "scope": {
    "environment": "production",
    "service": "catalog",
    "tenant": "t42",
    "region": "productSummary",
    "entityIds": ["p17"]
  },
  "expectedSourceRevision": 105,
  "reasonCode": "STALE_AFTER_COMMIT",
  "ticketRef": "INC-2026-0107",
  "dryRun": true
}
```

The response can return an operation ID, normalized scope, estimates, warnings, and approval status. **Never accept** Redis host, database index, arbitrary key patterns, executable scripts, or `skipApproval` in the body.

API safeguards:

- Authenticated principals with role/attribute scoping.
- CSRF protection if backed by cookie-authenticated web UIs.
- Rate limits across preview/submit/approve/execute.
- Idempotency ownership: prevent one user from reading/mutating another's job IDs.
- Request size, entity count caps, and strict schema validation.
- No raw cache values or secrets in preview/log responses.
- Audit denied requests and plan-digest mismatches as well.

## 23. Redis DEL and UNLINK: Choose by Value Structure and SLA

**DEL:** removes a key from the keyspace; memory reclamation can incur heavy synchronous cost for complex structures.

**UNLINK:** detaches the key from the keyspace so `GET` no longer finds it, offloading memory reclamation asynchronously where supported.

| Concern | DEL | UNLINK |
| --- | --- | --- |
| Exact key scope | Yes | Yes |
| Returns removed key count | Yes | Yes |
| Handles large keys | Yes, may cost latency | Usually reduces synchronous free work |
| Instant total memory drop | Do not assume | No |
| Prevents cache miss storms | No | No |
| Resolves stale L1/CDN | No | No |
| Protects new key from old loader | No | No |

Operationally, `UNLINK` can lower command latency on large values, **yet does not reduce the blast radius of lost hit rates**. Rate limits and origin budgets remain necessary for both.

## 24. Redis SCAN and the Non-Atomicity of Region Purges

A region is not always a single Redis key. Some providers scan a namespace and delete in batches. Redis `SCAN`:

- Iterates by cursor without taking an atomic snapshot.
- Can return duplicate keys; deletion must be idempotent.
- Treats `COUNT` as a hint, not an exact entries-per-call guarantee.
- Uses `MATCH` as a pattern filter, **not an authorization control**.
- Can diverge between preview and actual counts during concurrent keyspace mutations.
- Scanning one primary in Redis Cluster does not scan the entire cluster.
- Broad scans also consume CPU/network and erode latency headroom.

**Never use `KEYS *` in production runbooks** to traverse large keyspaces. When scanning is unavoidable, enforce a trusted prefix/region registry, max keys, batch sizes, cursor checkpoints, time budgets, and per-node outcomes.

### A Non-Negotiable Limit

If dry run projected 20,000 keys and execution hits 50,000 keys, the worker must **stop and require re-approval** per the cap. Never treat estimates as loose "hints" and wipe arbitrary key counts.

## 25. Redis Cluster, Sentinel, and Shared Redis

**Redis standalone:** physical endpoint scope is clearer, yet if one Redis DB is shared across services, `FLUSHDB` still exceeds a service region.

**Sentinel:** failover swaps primaries. A delete command can time out during primary election; retries need idempotency/connection rediscovery rather than treating failover as reason to wipe the cache.

**Redis Cluster:** multiple primaries, hash slots, `MOVED`/`ASK` redirects, and resharding. Scanning one node does not cover a logical namespace. Per-node counts, plan checkpoints, and cluster-aware clients matter.

### Protections

- Use service-specific namespaces/ACLs/endpoints wherever possible.
- Workers delete only canonical exact keys or allowlisted region/tenant scopes.
- Never grant `FLUSHALL`/`FLUSHDB` by default.
- Record per-node/shard outcomes when scanning large regions.
- Separate read optimization from reliable invalidation semantics.
- When failover leaves command state uncertain, record `UNKNOWN_OUTCOME` rather than guessing deleted vs. not deleted.

**A Redis ACK only proves the command was accepted within its execution scope**, not that every Caffeine pod, Redis primary, or CDN POP is synchronized.

## 26. Spring Cache: `@CacheEvict` Is Not a Runbook

Spring supports:

```java
@CacheEvict(cacheNames = "productSummary", key = "#tenantId + ':' + #productId")
public void evictProduct(String tenantId, String productId) {
    // Method body per app; Spring proxy can perform eviction.
}
```

Understand that:

- Annotations do not verify operator or owner permissions.
- AOP/proxy invocation order affects behavior; self-invocation can bypass advice.
- `beforeInvocation` defaults to `false`; if the method throws an exception, after-invocation eviction may not run per Spring Cache semantics.
- With `allEntries=true`, deletion scope can span the provider's entire region.
- With local Caffeine, eviction on one pod does not affect other pods.
- With `RedisCacheManager`, region clearing depends on the provider's prefix/batch strategy.
- Redis failure during eviction does not equal completion across all tiers.

Production admin flows must invoke an **authorized coordinator**, never exposing generic `CacheManager` APIs with caller-supplied region/key strings.

## 27. Multi-Tier Invalidation: Sequence by Correctness Contract

A product update:

```text
DB committed: rev105
Caffeine Pod A: rev104
Caffeine Pod B: rev104
Redis L2: rev104
CDN: representation rev104
```

A plan might:

1. Confirm authoritative DB/origin `rev105` is ready.
2. Publish a revision floor/generation event from a durable outbox.
3. Have L1 pods invalidate or enforce rejection of values below `rev105`.
4. Remove or conditionally update the old entry in Redis L2.
5. Verify origin serves `rev105` prior to CDN purge.
6. Purge affected CDN variants/tags and track the provider job.
7. Probe representative user routes/POPs to confirm revision ≥ 105.
8. Record per-tier state and any remaining lag.

This is a logical plan—not an atomic transaction across DB, Redis, and CDN. When stronger consistency is required, enforce read-time revision guards or authoritative origin verification rather than relying solely on purge order.

## 28. Prevent Stale Resurrection by Old Loaders

```mermaid
sequenceDiagram
    participant A as Request A (old loader)
    participant DB as Source DB
    participant W as Invalidation worker
    participant R as Redis L2
    A->>DB: Load rev104
    Note over A: Wait before cache put
    DB-->>W: Source COMMIT rev105
    W->>R: DEL product:p17
    R-->>W: ACK
    A->>R: SET rev104 (late)
    Note over R: Old value resurrected
```

An approved deletion plus a Redis ACK **still does not guarantee freshness**.

Mechanisms to verify:

- Monotonic `sourceRevision`, generation/epoch, or incarnation.
- Read path rejecting values below minimum required revision.
- Conditional publish (atomic version compare) or immutable versioned keys.
- Revision floors/tombstones preserved even when values are deleted.
- Idempotent event consumers handling out-of-order delivery.
- Guarding against source replica lag/rollback serving `rev104`.
- Post-operation correctness probes, not merely checking Redis key absence.

**Never use Redis `DEL` as a fencing primitive against concurrent writers.**

## 29. Stage 5 — Execute as a Controlled Job

Production operations should run through a **dedicated worker**, never holding HTTP controller requests open while scanning/deleting thousands of keys.

```mermaid
flowchart LR
    U["Authenticated operator"] --> API["Admin API + policy"]
    API --> DB[("Operation DB + audit intent")]
    DB --> O["Durable outbox / queue"]
    O --> W["Scoped worker"]
    W --> G{"Budget, permission, version guard"}
    G -->|Allow| CACHE["Redis/L1/CDN adapter"]
    G -->|Deny/Pause| DB
    CACHE --> R["Per-target outcomes + verification"]
    R --> DB
```

Principles:

- API stores intent and returns an operation ID; never claim deleted upon `202 Accepted`.
- Worker validates the approved plan and re-checks risk/permissions at execution time.
- Worker holds narrow credentials scoped to the service/region, with no default `FLUSHALL`.
- Batches are bounded, honoring operation deadlines and origin headroom.
- Per-target/per-tier outcomes are durably persisted.
- Remaining batches can be paused/resumed/cancelled; never claim deleted keys are rolled back.
- Enforce global concurrency/rate allocation across multiple workers or concurrent jobs.

**Audit intent must be persisted prior to side effects**, outcomes persisted after commands, and crash/timeout ambiguity captured in explicit states.

## 30. Explicit State Machine, Never a Single Boolean `success`

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: Authorization fails
    REQUESTED --> PREVIEWED: Normalized plan
    PREVIEWED --> AWAITING_APPROVAL: High risk
    PREVIEWED --> APPROVED: Low risk policy
    AWAITING_APPROVAL --> APPROVED: Independent approval
    AWAITING_APPROVAL --> EXPIRED: Plan TTL
    APPROVED --> RUNNING: Execution-time recheck
    RUNNING --> PAUSED: Budget/health/scope breach
    RUNNING --> PARTIAL: Some targets failed
    RUNNING --> VERIFYING: All attempted
    PAUSED --> RUNNING: Resume authorized
    VERIFYING --> COMPLETED: Acceptance criteria met
    VERIFYING --> PARTIAL: Verification incomplete
    APPROVED --> CANCELLED: Cancel before start
```

Meanings:

| State | Provable Fact |
| --- | --- |
| REQUESTED | Requested by user, not yet authorized |
| DENIED | Policy rejected execution |
| PREVIEWED | Normalized and estimated, zero side effects |
| APPROVED | Plan approved, not yet started |
| RUNNING | Operation in progress |
| PAUSED | No new batches sent; prior batches retain effect |
| PARTIAL | Some targets/tiers failed or remain uncertain |
| VERIFYING | Commands completed on some tiers; verifying end-to-end |
| COMPLETED | All defined acceptance criteria met |
| CANCELLED | Unexecuted portion cancelled; deleted keys not restored |
| EXPIRED | Plan/approval expired |

If Redis deletion succeeds while CDN purge propagation is pending, the end-to-end operation must remain in verifying or `PARTIAL`, never automatically `COMPLETED`.

## 31. Idempotency, Retries, and `UNKNOWN_OUTCOME`

Networks can drop right after Redis processes a command. The client sees a timeout without knowing whether the command took effect.

```text
Worker -> Redis UNLINK key K
Redis removes K
Network reply lost
Worker receives timeout
```

**Never record "Redis did not delete" merely on timeout.** Instead:

- Store `UNKNOWN_OUTCOME`.
- Track operation ID + attempt ID + target ID.
- Reconcile against origin revision/key state.
- Retry with budgets, idempotency, and version guards.
- Never escalate failed retries into global scans/flushes.
- Prevent unbounded retries from triggering Redis/DB storms.

Repeating `DEL K` when `K` is already absent usually causes no further deletion; however, the **overall operation is not automatically exactly-once** if writers refill the key between attempts. Checkpoints/revision floors are needed, not just HTTP idempotency keys.

### When a Worker Crashes

If `ATTEMPT_STARTED` was recorded without an outcome, recovery jobs must resolve the unknown result. Never transition straight to `COMPLETED` or assume definite failure.

## 32. Runtime Quotas and Stop Conditions

Example approved plan:

```json
{
  "operationId": "op-20261205-008",
  "environment": "production",
  "scope": "catalog/productSummary/t42",
  "mode": "EXACT_ENTITY_BATCH",
  "maxAffectedKeys": 25000,
  "maxKeysPerBatch": 250,
  "maxBatchesPerMinute": 20,
  "maxRuntimeSeconds": 600,
  "stopIfSourceReadQpsAbove": 1400,
  "stopIfApiBadRequestRatioAbove": 0.02,
  "requiredMinimumRevision": 105
}
```

**These numbers are illustrative assumptions**, not production defaults. Real systems require tested capacity, baseline workloads, latency SLOs, fleet quotas, and data classes.

Workers should stop/`PAUSE` if:

- Actual affected count exceeds the approved hard cap.
- A key belongs to a tenant/region outside the normalized plan.
- Excessive Redis errors/timeouts occur or the origin saturates.
- Origin revision/policy preconditions cease to hold.
- Approver/reviewer roles are revoked or the plan expires under policy.
- The audit sink cannot persist durable intent/outcomes per the fail-safe contract.
- Another uncoordinated operation is mutating the same generation.
- A data-correctness/permission safety alarm fires.

**Already-deleted batches have no undo**; `PAUSED` only stops subsequent batches. Prewarming or traffic shedding may be required to dampen impact.

## 33. Global Origin Budgets Matter More Than Per-Worker Rates

Suppose DBAs confirm 900 reads/s of DB headroom across 18 Spring pods and 3 purge workers.

If each pod is allowed 100/s fallback:

\[
18 \times 100=1.800/s
\]

Not counting background jobs or uncached traffic, the DB can be overloaded 2x.

Requirements:

- A global origin QPS budget or conservative per-instance allocation grounded in fleet size and capacity.
- Dedicated concurrency bulkheads/semaphores on the origin.
- Bounded queues, request deadlines, and reject/load-shedding policies.
- Per-key single-flight to avoid hot-key stampedes.
- Tracking demand, permitted, denied, and actual DB QPS.
- Safeguards when the budget coordinator store is unavailable; never rely on the Redis being purged to default to unlimited fallback.
- Rate/traffic ramping as Redis transitions from cold back to warm.

If origin capacity is insufficient, approvers may shrink batch sizes, defer execution, or pick targeted generations/evictions. **Never remove the limiter just to watch API 503s drop for a few seconds and crash the DB.**

## 34. Prewarming: Can Belong in the Plan, Yet Is Never Free

After generation switching or region purging, a cold cache can push p99 upward. Bounded hot-set prewarming:

1. Identify hot keys from telemetry/allowlisted access patterns without extracting raw PII indiscriminately.
2. Confirm the origin DB holds the right revision.
3. Enforce separate read/write quotas and concurrency limits for prewarming.
4. Prioritize hot keys serving critical user flows.
5. Publish conditionally so source revisions never roll backward.
6. Monitor Caffeine/Redis memory, eviction, and connection pools.
7. Stop prewarming when DB/API origin pressure rises.
8. Never prewarm every tenant/long-tail entry just because a purge occurred.
9. Measure actual hit-ratio and user latency recovery.
10. Never restore private/stale cache dumps in violation of policy.

An alternative is **lazy refill** within budget alongside bounded 503s/throttling if contracts allow. The decision trades off availability, origin load, and consistency.

## 35. Audit Trail for Every Decision and Execution

Example audit event:

```json
{
  "eventId": "evt-5021",
  "operationId": "op-20261205-008",
  "attemptId": "attempt-003",
  "eventType": "CACHE_INVALIDATION_BATCH_APPLIED",
  "occurredAt": "2026-12-05T04:02:13.412Z",
  "actorRef": "operator-pseudonym-7",
  "executorRef": "catalog-cache-worker-prod",
  "decision": "ALLOW",
  "policyVersion": "policy-2026-12",
  "approvalRef": "approval-101",
  "planDigest": "sha256:illustrative",
  "scope": {
    "environment": "production",
    "service": "catalog",
    "region": "productSummary",
    "tenantRef": "t42"
  },
  "reasonCode": "STALE_AFTER_COMMIT",
  "ticketRef": "INC-2026-0107",
  "result": {
    "status": "APPLIED",
    "attemptedKeys": 250,
    "acknowledgedDeletedKeys": 249
  },
  "traceId": "trace-601"
}
```

Storing raw keys everywhere is unnecessary: if keys contain emails/tokens/user IDs, use opaque target references and restrict log access. Never log cached values, access tokens, Redis credentials, private records, or arbitrary secret-bearing stack traces.

### Events to Record

- `REQUESTED`/`PREVIEWED`.
- `AUTHORIZED` or `DENIED` (including cross-tenant attempts).
- `APPROVAL_GRANTED`/`REJECTED`/`EXPIRED`.
- `EXECUTION_STARTED`, `BATCH_STARTED`.
- `BATCH_APPLIED`/`FAILED`/`UNKNOWN`.
- `PAUSED`/`RESUMED`/`CANCELLED`.
- `VERIFICATION_STARTED`/`PARTIAL`/`COMPLETED`.
- `BREAK_GLASS_ACTIVATED`/`EXPIRED`.
- `AUDIT_WRITE_FAILURE` or durable spool indicator.

The audit store should be independent of the Redis cache, append-only, or tamper-protected. **Operators deleting caches must not hold permission to delete their own audit trail.**

## 36. When Does an Operation Qualify as `VERIFIED`?

Operations carry three outcome levels:

**Command-level:** Redis `DEL`/`UNLINK` ACKed removed key counts; a Caffeine instance received the event; CDN provider accepted the purge request.

**Tier-level:** Redis region under logical scope was processed; L1 consumers ACKed/caught up per contract; CDN propagation status was confirmed.

**User-visible correctness:** origin revision, access rights, HTTP representations, and latency meet targets on defined probes/routes.

Example:

```text
Redis: acknowledged 3/3 exact keys
L1: 19/20 pods ack, Pod 20 offline
CDN: purge accepted, propagation pending
Source: rev105
Origin probe: rev105
Edge probe: rev104
Status: VERIFYING / PARTIAL, not COMPLETED
```

When verification relies on sampling, document coverage: representative probes do not prove every user/POP sees the new revision instantaneously.

**Approvers must know the acceptance criteria up front** rather than letting executors declare "finished running = succeeded."

## 37. CDN Purge Accepted ≠ CDN Propagation

CDN providers support URL/tag/prefix/zone purges with varying semantics. An HTTP 202 or job ID only proves the request was accepted, not that all edge nodes have applied it.

Check:

- Service zone mappings and permissions.
- Cache-key variants from query params/headers/language/currency.
- `ETag`/`If-None-Match` and HTTP `Vary`.
- Edge/browser `max-age`/`stale` directives.
- Origin readiness to serve the new revision prior to purging.
- Provider job status, propagation lag, retry policies.
- Representative edge `GET` probes checking revision/response checksums.
- Private cache controls when dealing with permissions/PII.

Never accept arbitrary CDN API endpoints/secrets/URL patterns from callers. Wide CDN tags can affect hundreds of thousands of representations; require risk-appropriate approval.

## 38. Multi-JVM Caffeine L1 and Pods Missing Events

Caffeine L1 typically lives in-process per JVM. Evicting on one pod affects only that pod.

In a 20-pod application:

- Pod A receives the event immediately.
- Pod B has flaky networking and misses it.
- Pod C is restarting.
- Redis L2 deleted cleanly.
- Pod B still holds `rev104` and can serve or refill `rev104`.

With fire-and-forget Pub/Sub, messages lost during outages are never replayed. For tighter freshness contracts:

- Durable invalidation events/offset replay or version-floor/generation pulls.
- Explicit L1 expiry and hard stale deadlines.
- Read-time revision guards for critical data.
- Consumer ACK/catch-up metrics.
- Tenant/schema/visibility encoded properly in Caffeine keys.
- Never allow stale L1 `ALLOW` for permission revocation.

**Never declare "all pods cleared" simply after publishing one Pub/Sub message.** Distinguish published, consumed, applied, and verified.

## 39. Source Revision and DB Replica Lag

An authoritative update `rev105` may have committed on the primary while read replicas remain at `rev104`. Deleting Redis lets misses hit lagging replicas and refill `rev104`.

Countermeasures:

- Route origin reads requiring guaranteed freshness to the primary or replicas meeting the revision floor.
- Wrap cache payloads in envelopes carrying `sourceRevision`.
- Conditional puts preventing version regression.
- Reject revisions below floor on Caffeine/Redis read paths.
- Confirm replication lag before purging.
- For critical data, fail closed or perform authoritative checks when sources lag behind the floor.
- Never assume resetting a Redis TTL updates its revision.

**Deleting a cache only drops copies; whether the next load is correct depends on the origin and consistency protocol.**

## 40. Permissions and Monitoring Apply to TTL/Namespace Changes Too

Changes without `DEL` can still act like a "deletion":

- Changing key prefix/version abandons all old keys.
- Cutting TTL abruptly triggers avalanches.
- Running `EXPIRE key 1` forces near-immediate expiration.
- Running `PERSIST` drops TTLs and can retain stale/private data far too long.
- Altering Redis `maxmemory`/eviction policies causes waves of misses.
- Changing CDN cache rules or purging an entire zone.
- Switching Spring `CacheManager` providers/serializers leaves caches cold.

Such changes require change reviews, origin budgets, rollout/rollback plans, and audits. **Do not define authority around `DEL`/`UNLINK` command lists alone**—define it around effects on caches and users.

## 41. Operator UIs Should Reduce Operational Error Rates

A well-built admin UI should never feature a raw "Redis command" input box by default. Instead, provide:

1. Unambiguous environment selection resistant to mix-ups.
2. Service/cache region selection from a registry.
3. Permission-checked business entity/tenant ID inputs.
4. Preview of normalized scope and dependent tiers.
5. Explicit action choices: exact entity, tag, region, generation, CDN.
6. Dry-run execution showing projected origin QPS/risk.
7. Required approvals, justification/tickets.
8. Plan digest and hard-cap confirmation at execution.
9. Operation progress/partial failure monitoring.
10. `PAUSE`/`CANCEL` buttons **explicitly stating deleted keys cannot be rolled back**.

A simple "Are you sure?" dialog is insufficient if the UI accepts raw `*` wildcards while operators do not know the keyspace spans multiple tenants.

### UI Is Not an Authorization Boundary

Even if the UI hides global purge buttons, the backend must reject unauthorized direct API calls. Workers, Redis ACLs, and CDN tokens form the true enforcement boundaries.

## 42. Runbook A — Invalidate One Stale Public Entity

**Scenario:** Product `p17` changed its title at DB `rev105`; some users still see `rev104`. Small scope, yet full evidence is still required.

### Before Execution

1. Verify DB `rev105` committed.
2. Locate all `p17` cache projections: detail, listing, localization, CDN tags.
3. Identify region owner and on-call per RACI.
4. Verify operator holds `EXACT_ENTITY` permission on `production/t42`.
5. Create operation ID + incident/change ticket.
6. Dry-run key resolver, variants, and affected counts.
7. Assess hotness; prepare origin coalescing if `p17` is hot.
8. Set expected revision floor `105` and appropriate max affected keys.

### Execution

1. Record audit intent and approval (if required by policy).
2. Re-check authorization and revision floor.
3. Emit/replay L1 invalidation or advance generation per contract.
4. Redis exact-key `DEL`/`UNLINK`, recording ACKed counts.
5. Verify origin serves `rev105`.
6. Purge targeted CDN tag/URL if relevant.
7. Record outcomes separately per tier.

### Verification

- Direct origin `GET` confirms `rev105`.
- Active Caffeine instances stop serving `rev104` within contract deadline.
- Any refilled Redis value carries revision ≥ 105.
- Representative CDN variant probes return `rev105`.
- API p95/p99 and DB QPS remain healthy.
- Audit/ticket stores actor, plan, outcome, and evidence.

**Never flush all of Redis over a single stale product.**

## 43. Runbook B — Region Deletion During Schema Changes

**Scenario:** A deployment alters JSON serializers/value schemas, leaving tens of thousands of bytes unreadable in one region.

### Pre-Decisions

- Can a backward-compatible reader or versioned namespace avoid physical deletion?
- Are old readers/writers still running during rolling deploy/rollback windows?
- Does the region share Redis with security/private data?
- Do keys carry short enough TTLs for legacy entries to expire naturally?
- Can the DB absorb cold misses and dual-namespace memory overhead?
- Are origin revisions/conditional puts needed to block old writers?

### Preferred Steps

1. Stop incompatible shared-key overwrites between old and new writers.
2. Deploy compliant decoders/namespace versions.
3. Canary a subset of keys/traffic.
4. Run generation switching or budgeted targeted cleanup.
5. Prewarm hot sets under limits before ramping traffic.
6. Monitor schema decode errors, origin fallback, DB pool wait, and API SLOs.
7. Clean up old keys via TTL/plan once legacy writers retire.
8. Test rollback compatibility against remaining bytes.

### Approval

Because an entire region is affected, obtain independent risk-based sign-off from app and origin owners. Never "self-fix" with `FLUSHDB` and wipe caches for unrelated services.

**Region clearing is a capacity-costly release/migration operation**, not minor Redis housekeeping.

## 44. Runbook C — Permission Revocation or Privacy Incident

**Scenario:** A viewer's permissions were revoked, yet cached positive `ALLOW`/private projections still appear.

### Correct Priorities

1. Trigger the security incident workflow if exposure is confirmed.
2. Block unauthorized responses immediately: live authorization checks / fail closed.
3. Scope impacted assets: actor/tenant/region/HTTP cache variants.
4. Confirm committed source policy generation and revision.
5. Never fall back to stale `ALLOW` when Redis/Authz errors occur.
6. Request audited emergency/break-glass authority if scope is wide.
7. Run targeted invalidation for values/projections and multi-pod L1 propagation.
8. Purge CDN/browsers where provider-supported; note browser caches cannot be recalled by Redis `DEL`.
9. Probe with synthetic/revoked principals in controlled validation.
10. Record evidence/timelines without copying private payloads into logs.
11. Assess backup/log copies under data-handling incident procedures.
12. Never close the incident solely because Redis `DEL` returned `1`.

**Cache invalidation is only one containment layer.** Fixing authorization/key scoping and reconciling permissions remain primary security controls.

## 45. Runbook D — Redis Outage or Failover

**Scenario:** Redis `GET` timeouts, circuit breakers `OPEN`, DB fallback surging.

Appropriate actions:

- Inspect Redis network/topology/client pools/ACLs first.
- Preserve circuit breaker timeouts and retry budgets; never bypass infinitely.
- Watch L1 valid hits, fallback demand/permitted/denied, and DB QPS.
- Maintain origin rate caps/bulkheads, accepting contract-defined degraded behavior.
- Check Sentinel/Cluster redirects, failover state, and replica lag.
- After Redis recovers, **do not** flush caches by default.
- If Redis recovered cold, ramp/prewarm within the global origin budget.
- Reconcile outbox/invalidation backlogs before trusting old cached values.
- Monitor API SLOs and origin headroom during `HALF_OPEN` → `CLOSED` transition.
- Run postmortem checks to determine client pool vs. Redis CPU vs. network partition causes.

**Unreachable Redis is a dependency-resilience problem, not a justification to delete more keys.**

## 46. Runbook E — Halting a Purge as Origin Starts Overloading

A bulk purge is `RUNNING`:

```text
Approved cap: 50,000 keys
Deleted so far: 12,500 keys
DB read QPS: 1,350/s, increasing
Safe source cap: 1,400/s
DB pool pending: 150
API p99: 400ms vs target 200ms
```

Once a stop threshold trips:

1. Transition job to `PAUSING`/`PAUSED` per state contract.
2. Dispatch no new batches while acknowledging in-flight commands may have finished.
3. Persist audited counts/tiers/outcomes with timestamps and metrics.
4. Keep the DB origin limiter intact; do not raise permits just to finish the purge.
5. If caches are already cold, prewarm/recover hot keys within budget or serve targeted safe stale if policy allows.
6. Confirm remaining cached keys hold no critical stale data; if they do, prioritize correctness/fail-closed.
7. Reassess impact plan and approvals before any resume.
8. Never equate `PAUSED` with rollback.
9. Close secondary incidents once API/origin return to safe levels.
10. Resume only with updated budgets/approvals and working observability.

**Stop criteria must be defined before purging.** Asking who holds stop authority when the DB is about to collapse is already too late.

## 47. A Routine Deployment: Changing TTL Configuration

Suppose a team wants to lower `productSummary` Redis TTL from 30 minutes to 5 minutes to meet freshness goals.

Even without `DEL`, large batches of entries may expire close together and drive up DB origin loads. Governance should treat this as a **cache-impacting change**:

- Led by service/domain owner.
- Business freshness SLO defined.
- Origin load reviewed by SRE/DB.
- Small canary by region/tenant or pods.
- TTL jitter to avoid synchronized expiry.
- Origin budget/single-flight and warm-up ready.
- Metrics covering TTL expiry, Redis misses, DB QPS, API latency.
- Rollback plan restoring config, recognizing already-expired keys do not reappear automatically.
- Config change audits and incident links.

### Key Pitfall

A new TTL may affect only newly written keys post-deploy; existing Redis keys keep their prior expirations. Config changes do not retroactively update all live keyspace TTLs. **Test actual provider semantics** instead of assuming immediate fleet-wide TTL shifts.

## 48. Change Timing: When to Execute Is an Authority Decision

Even a properly scoped purge should likely wait during:

- Peak traffic or major promotional campaigns.
- Active DB migrations or batch reconciliations.
- Ongoing Redis failover or resharding.
- Concurrent incidents already consuming origin headroom.
- Degraded monitoring/alerting or audit sinks.
- Unstable new deploys or incomplete canaries.
- Insufficient on-call staffing for triage/rollback.
- Single critical origin endpoints already near saturation.

Safe change windows account for:

- Projected traffic and headroom.
- Presence of accountable owners.
- Healthy origin/Redis dashboards and alerts.
- Deadlines for pause/abort decisions.
- Ticket/calendar notifications to impacted teams.
- Admission/feature flags capable of shedding load if needed.

**Security incidents may bypass standard change windows**, provided the incident commander documents why containment takes priority and how availability risks are bounded.

## 49. Communication During and After Operations

Pre-execution notice should include:

```text
Change: op-205 / INC-2026-0107
Why: productSummary schema mismatch, source already fixed
Where: prod/catalog/productSummary, tenant t42
Mode: generation switch g41 -> g42
Expected: cold miss increase up to budget, no private data change
Risk: DB read spike; source permit cap active
Approvers: service owner + SRE
Executor: scoped worker
Start/stop: approved change window
Verification: origin/CDN revision + API SLO + DB pool
Rollback: restore writer flag; do not roll back revoked policy
```

Progress updates:

- `REQUESTED`/`APPROVED`: not yet started.
- `RUNNING`: batch count, affected keys, metrics, ETA **only if reliable telemetry exists**.
- `PAUSED`/`PARTIAL`: work done, stop reason, remaining unknowns.
- `COMPLETED`: verified acceptance criteria and measurement window.
- `POSTMORTEM`: root cause, owner, remediation, and prevention.

Never broadcast "completed" based merely on HTTP 202 or queue acceptance.

## 50. Mandatory SLOs/Metrics for Decisions and Monitoring

| Metric | Question |
| --- | --- |
| API good/bad request ratio | Are users seeing higher failure rates? |
| API p95/p99/slow request ratio | Is latency breaching SLOs? |
| Caffeine L1 conditional hit | Is L1 still shielding the origin? |
| Redis L2 conditional hit/MISS/ERROR | Is L2 cold or Redis failing? |
| Redis GET/SET/DEL latency & errors | Is cache infrastructure saturated? |
| Redis evicted keys/memory | Is capacity sufficient for dual namespaces? |
| Source read attempts & permitted/denied | How does desired fallback differ from actual load? |
| DB QPS/pool wait/CPU/slow queries | Does the origin retain headroom? |
| Single-flight collapse/waiters | Are hot keys causing duplicate loads? |
| Invalidation outbox oldest age | Is propagation stuck? |
| L1 consumer lag/ack | Are pods receiving invalidations? |
| Source revision mismatch/stale served | Is freshness meeting contract? |
| Authorization guard rejects | Are permissions still enforced? |
| CDN purge job and edge mismatch | Has edge propagation caught up? |
| Operation affected count/partial failures | What is the actual blast radius? |
| Audit ingestion lag/failures | Is audit evidence complete? |

Capture a pre-operation baseline, track live during execution, and compare afterward. Never place raw Redis keys, sensitive tenant IDs, product IDs, tokens, or emails into high-cardinality Prometheus labels.

### What Should Not Page on Its Own

A dip in Redis hit ratio while API SLOs and origin health remain solid may simply reflect workload shifts. Page primarily on user impact, correctness/security violations, or imminent origin exhaustion with clear mitigation steps.

## 51. Fault-Injection Drills

| Scenario | Test Objective |
| --- | --- |
| Exact key already absent | Returns `APPLIED_NO_MATCH`, not false failure |
| Redis timeout after DEL | `UNKNOWN_OUTCOME` + retry/reconcile |
| One shard down | `PARTIAL`, never marked cluster-wide `VERIFIED` |
| One Caffeine pod offline | Generation/replay/read guard blocks stale |
| Old loader PUT after DEL | Revision fencing |
| CDN purge accepted, not propagated | Never marked end-to-end `COMPLETED` |
| Dry-run 1,000 keys, actual 10,000 | Hard-cap stop/reapproval |
| Tenant `t42` operator requests `t77` purge | `DENY`, zero Redis calls |
| Expired approval / altered plan digest | `DENY` even for admin requester |
| Audit sink unavailable | Fail-closed or approved durable fallback |
| Origin DB near saturation | Job `PAUSED`, load shedding active |
| Cold Redis after restart | Prewarm/origin budget, no `FLUSH` |
| Permission revoke during Redis outage | Fail-closed, no stale `ALLOW` |
| Duplicate batch delivery | Idempotent operation + attempt audit |
| Worker crash between command and ACK | Partial/unknown state recovery |
| Caffeine-only clear | Prove other pods unaffected |
| Wrong CDN zone | Provider call blocked by allowlist |
| Versioned namespace switch | Correct generation, rollback/capacity verified |
| Missing monitoring series | Never treat missing metrics as healthy |
| Cancel mid-operation | Never claim deleted keys restored |

**Never test by running `FLUSHALL` on production Redis.** Use isolated Redis/Testcontainers, fake adapters, or controlled staging/canary environments per policy.

## 52. Resolving Disagreements Between Service Owner and Security Owner

Scenario:

- The service owner wants to keep stale catalog data for 30s to shield the DB.
- The security owner demands immediate permission revocation.
- Previously, one cache region mixed public profiles and permission decisions.

Resolution process:

1. Classify data by security/freshness contract instead of one-size-fits-all TTLs.
2. Split public projections from authz/permission state, or stop caching `ALLOW` where strictness is required.
3. For permission-critical flows, verify live authorization/fail-closed; never "approve stale `ALLOW`" to boost hit rates.
4. For public catalog data, bounded stale-on-error can remain acceptable.
5. When invalidating a critical region, validate origin capacity, block unauthorized reads, and execute targeted purges.
6. Final authority rests with the accountable owner under policy/security charters; record ticket and audit rationale.
7. Schedule architectural remediation to separate mixed data classes rather than relying on repeated purges.

**Authority resolves trade-offs with evidence**, never "whoever holds the Redis password decides."

## 53. Postmortem Accountability: Beyond "Who Pushed the Button"

When a bulk purge triggers 10 minutes of elevated 503s despite Redis commands succeeding, examine:

- Who approved, and on what QPS forecast?
- Did actual key count/hotness exceed estimates?
- Did origin budgets enforce limits properly?
- Were uncoordinated jobs running concurrently?
- Did TTL/key migrations shift scope implicitly?
- Were L1/CDN tiers skipped, or did old-loader races occur?
- Did alerts fire early enough to the right people?
- Could operators trigger `PAUSE` cleanly?
- Is the full `REQUESTED→APPROVED→EXECUTED→VERIFIED` audit intact?
- Which missing runbook steps prolonged the incident?
- Where should automated hard stops or approval gates be added?
- What action items carry owners, deadlines, and regression tests?

Postmortems must focus on systemic controls rather than blaming "operator error" while leaving APIs open to unguarded wildcards/global wipes.

## 54. Example Accountable Execution Decision

Evidence-backed decision statement:

> Origin product `rev105` is committed; stale `rev104` affects only public product `p17` in tenant `t42`. Chosen action: exact-entity invalidation and CDN tag `p17`; do not clear the region. Plan touches at most 6 Redis keys and two HTTP variants with revision guards, origin budget, and audit. Approved by service owner; executed by on-call via scoped worker; domain owner verifies `rev105` via origin and CDN. Pause/investigate if scope exceeds 6 keys, API SLO degrades, or DB pool wait rises. Do not use `FLUSHDB`.

This is a **grounded technical decision**, separating "approved intent" from "ad-hoc commands invented mid-incident."

Larger operations require deeper evidence: estimated keys, batch sizes, hotness, time windows, rollback limits, and second approvers.

## 55. One-Page Consolidated Runbook Template

```text
CACHE INVALIDATION CHANGE RUNBOOK

1. IDENTIFY
   Incident/change ID; actor; owner; target service/environment/tenant
   Business symptom; source revision; tier ownership

2. CLASSIFY
   Exact key / entity / tag / region / tenant / generation / CDN
   Data class; privacy/permission risk; impact/hotness

3. PREVIEW
   Normalize plan; dry-run; estimate keys, QPS, p99, memory
   Source ready? L1/Redis/CDN? Active writers? Rollback window?

4. APPROVE
   RBAC/ABAC; plan digest; risk-based approvers; expiry
   Emergency break-glass only via audited procedure

5. PROTECT
   Source limiter/bulkhead; single-flight; TTL/age guards
   Batch/key/time caps; pause and abort thresholds

6. EXECUTE
   Durable intent then scoped worker
   Each batch: validate target -> attempt -> record result
   Never arbitrary host, wildcard, FLUSHALL

7. VERIFY
   Redis ack != end-to-end completion
   L1 propagation, source revision, CDN, API SLO, DB QPS
   PARTIAL/UNKNOWN remain open until reconcile

8. CLOSE
   Operator timeline, final audit, owner signoff, postmortem
   Follow-ups for schema, TTL, invalidation and capacity
```

Runbooks must be version-controlled, reviewed, and rehearsed prior to production use. **Never leave a 2 a.m. on-call responder inventing authority rules during an outage.**

## 56. Spring Boot Example: Separating Policy from the Redis Executor

A layered design:

```text
CacheOperationsController
  -> CacheChangeRequestService
     -> AuthorizationPolicy
     -> ScopeResolver
     -> ImpactEstimator
     -> ApprovalStore
     -> OperationStore/Outbox
  -> ScopedCacheInvalidationWorker
     -> RedisDeletePort
     -> L1InvalidationPublisher
     -> CdnPurgePort
     -> VerificationService
     -> AuditAppender
```

**Never inject generic `RedisTemplate` or `CacheManager` into a controller accepting arbitrary keys/regions from callers.** Controllers accept business intent and return operation receipts; workers receive only normalized approved plans.

### Java: Typed Request/Plan Shapes

```java
public enum InvalidationMode {
    EXACT_ENTITY, TAG, REGION, GENERATION_SWITCH, CDN_TAG
}

public record CacheTarget(
    String environment,
    String service,
    String region,
    String tenantRef,
    String entityRef
) {}

public record InvalidationRequest(
    InvalidationMode mode,
    CacheTarget target,
    long expectedMinimumRevision,
    String reasonCode,
    String ticketRef
) {}

public record ApprovedPlan(
    String operationId,
    InvalidationMode mode,
    CacheTarget target,
    long sourceRevisionFloor,
    long maxAffectedKeys,
    String digest,
    String approvalRef
) {}
```

These records are **illustrative data shapes**, lacking full validation. If `entityRef` is null for region-wide modes, validate field presence per mode. Never allow callers to submit `ApprovedPlan` directly; only the policy/approval service creates it after normalization.

### Java: Service Layer with Clear Control Order

```java
public final class CacheChangeRequestService {
    private final ChangePolicy policy;
    private final ScopeResolver resolver;
    private final ImpactEstimator impact;
    private final OperationRepository operations;
    private final AuditAppender audit;

    public OperationReceipt submit(
            AuthenticatedActor actor, InvalidationRequest request,
            String idempotencyKey) {
        // Validate names/mode/tenant/environment using allowlists.
        NormalizedPlan plan = resolver.normalize(request);
        PolicyDecision decision = policy.evaluate(actor, plan);

        if (!decision.allowed()) {
            audit.recordDenied(actor, plan, decision);
            throw new AccessDeniedException("not authorized");
        }

        ImpactEstimate estimate = impact.estimate(plan);
        plan = plan.withImpactAndHardCaps(estimate);

        // This repository operation must durably record the intent,
        // plan version, actor, decision and outbox notification
        // according to the chosen transaction contract.
        return operations.createOrGetForActor(
            actor, idempotencyKey, plan, decision);
    }
}
```

This is **architectural pseudocode**: other types/methods are omitted, and transaction/outbox plus authn config remain implementation-specific. In production, `audit.recordDenied` also needs a fail-safe policy when the audit store is unavailable—never silently allow the action.

### Java: Worker Using Only Exact Resolved Keys

```java
public final class ScopedInvalidationWorker {
    private final ExecutionPolicy policy;
    private final CacheKeyCodec keyCodec;
    private final RedisDeletePort redis;
    private final SourceBudgetGuard budget;
    private final OperationRepository jobs;
    private final AuditAppender audit;

    public void deleteOne(ApprovedPlan plan, LogicalEntity entity) {
        policy.requireExecutableNow(plan);
        policy.requireTargetInScope(plan, entity);
        budget.requireSafeToProceed(plan);
        String key = keyCodec.encode(plan.target(), entity);

        String attemptId = jobs.beginAttempt(
            plan.operationId(), entity.opaqueReference());
        audit.recordAttemptStarted(plan.operationId(), attemptId);

        try {
            long removed = redis.unlinkExact(key);
            jobs.recordApplied(plan.operationId(), attemptId, removed);
            audit.recordApplied(plan.operationId(), attemptId, removed);
        } catch (RedisTimeoutException timeout) {
            jobs.recordUnknownOutcome(plan.operationId(), attemptId);
            audit.recordUnknown(plan.operationId(), attemptId,
                                "REDIS_TIMEOUT");
        }
    }
}
```

**Skeleton code**, not independently compilable; it omits durable outcome atomicity, leases/fencing, global quotas, per-tier ACKs, partial retries, timeouts, and failure policies. Its purpose is to highlight where permissions are enforced and audits recorded.

## 57. Policy Configured as Data, Yet Locked Against Caller Edits

An **illustrative** policy file:

```yaml
cacheOperations:
  production:
    defaultDecision: DENY
    exactEntity:
      allowedRoles: [SERVICE_ONCALL]
      requireSourceRevision: true
      requireTicket: true
      requireAuditIntent: true
      maxTargets: 20
    region:
      allowedRoles: [SERVICE_OWNER]
      requireIndependentApproval: true
      requireSourceCapacityReview: true
      maxBatchKeys: 250
      maxRuntimeSeconds: 600
      pauseOnSourcePressure: true
    tenantWide:
      requireIndependentApproval: true
      requireIncidentOrChangeTicket: true
      requireDryRun: true
    redisInstanceFlush:
      enabled: false
    breakGlass:
      temporaryRole: SECURITY_INCIDENT_RESPONDER
      requireReasonAndIncident: true
      notifySecurityImmediately: true
      requireAfterActionReview: true
```

This is a **design example**, not a built-in Spring Cache, Redis ACL, or plugin config. Values must be validated, signed/access-controlled against tampering, and deployed safely.

### Two Permission Layers

- App-level policies restrict actions/tenants/regions/approvals.
- Redis/CDN credentials restrict commands/key patterns/zones.

If an app policy bug permits a region purge, namespace-scoped Redis ACLs can still block cross-service deletion. However, ACLs do not understand tenant business semantics unless prefixes are enforced consistently; application checks are always mandatory.

## 58. Case Study Exercise: Who Holds Authority and How Should It Run?

A SaaS commerce platform has:

- 24 Spring Boot pods with Caffeine L1.
- Redis Cluster L2 with 6 primaries shared among catalog, profile, and checkout.
- CDN caching public catalog pages.
- DB product committed at revision 205.
- Redis catalog at `rev204`; some Caffeine pods still hold `rev204`.
- CDN at several POPs serving `rev204`.
- Catalog on-call holds exact-entity rights, not tenant/region purge rights.
- Service owner can propose region purges, needing a second approver in production.
- DBA owns DB capacity/Redis topology, not product business correctness.
- Security incident responder holds bounded, audited emergency authority.
- Catalog origin traffic is 32,000 reads/s.
- Caffeine hit rate is 75%; Redis L2 conditional hit rate is 90%.
- DB background baseline is 450 reads/s.
- DB safe total capacity is 1,650 reads/s.
- A proposed tenant purge would turn all L2 misses in the region into DB loads; clearing L1 simultaneously drops hit ratio temporarily to zero.
- During execution, Redis node 5 times out after a batch.
- An old loader may put product `rev204` after Redis `DEL`.
- The audit sink is a durable DB/service independent of Redis.
- Support agents are forbidden from reading cached private profiles.

### Questions

1. May a support agent obtain the Redis password and run `DEL` on a product key?
2. May catalog on-call propose and run an exact-entity purge for `rev205`? What must be checked?
3. May the service owner self-approve a production region purge?
4. What information should the DBA be consulted on before a bulk purge?
5. Identify all tiers requiring handling for end-to-end catalog responses to serve `rev205`.
6. Does Redis `UNLINK` reduce origin-overload risk compared to `DEL`?
7. Is running `SCAN` on one Redis primary sufficient for a cluster-wide region?
8. When Redis node 5 times out, what state should the job record?
9. After Redis `DEL`, an old loader puts `rev204`: how do you block it?
10. If origin replicas are still at `rev204`, should you purge CDN immediately?
11. Calculate steady-state Redis L2 lookups/s.
12. Calculate DB loads/s from double misses and normal DB total.
13. If L2 is cold while L1 keeps 75% hits, what is desired DB total QPS?
14. If both L1 and L2 are cold, what is desired DB QPS?
15. How much DB fallback headroom remains above the background baseline?
16. If an origin limiter permits only 1,200 additional DB reads/s, how much fallback is denied/s in the L2-cold scenario?
17. If dry run reported 10,000 keys and execution encounters 80,000, what must the worker do?
18. If the CDN provider returns `202 Accepted`, can the operation be marked end-to-end `COMPLETED`?
19. If the audit sink is unavailable before recording intent, what should the default behavior be?
20. For a confirmed permission leak in private profiles, should you wait for a normal change window?
21. Why is evicting Caffeine on Pod A alone insufficient?
22. After purging, DB QPS stays under cap yet API 503s spike; can the ticket be closed?
23. Who verifies final business revision, and who confirms DB/origin capacity?
24. Name at least six audit events and four stop conditions.

## 59. Exercise Answers and Rationale

**1. No.** Support is never handed Redis admin credentials just because a refresh is requested. Use an authenticated scoped API; when authorized, the worker runs under its workload identity.

**2. Yes, within granted scope.** Verify DB `rev205` committed, tenant/entity ownership, variants, L1/CDN dependencies, hotness, revision floor, audit/ticket, and hard cap. Additional approval depends on risk.

**3. No, when policy requires independent approval.** Requesters/service owners must not self-approve production region-wide plans; require a designated approver and never reuse stale approvals after plan edits.

**4. Consult DBA on** Redis topology/shards/key counts, origin DB QPS/pools/slow queries, tested headroom, projected cold misses, batch rates, stop thresholds, worker concurrency, rollback limits, and monitoring.

**5. Handle** read-time revision floors/origin correctness, multi-pod Caffeine L1, Redis L2, and CDN representation variants. Confirm origin `rev205` prior to CDN purge, then verify representative probes.

**6. No.** `UNLINK` lowers synchronous memory-free cost compared to `DEL`, yet removes key lookup immediately, so miss rates and DB load surge identically.

**7. No.** Cluster spreads across multiple primaries; scanning one node misses other slots. Use cluster-aware plans or generation switching, per-node outcomes, and partial retries.

**8. `PARTIAL` or `UNKNOWN_OUTCOME` for that batch/node**, depending on whether an ACK was received; never mark the whole operation `VERIFIED`. Save attempt ID and reconcile.

**9.** Origin revision fencing/generation/tombstones, conditional cache puts, and read-time revision guards; `DEL` alone never blocks late writers.

**10. Do not.** If the origin can still emit `rev204`, CDN will re-cache stale content. Confirm origin reads reach `rev205` before issuing targeted CDN purges.

**11. Redis lookups:**

\[
Q_{L2}=32.000(1-0{,}75)=8.000/s
\]

**12. Origin loads from double misses:**

\[
Q_{DB,\mathrm{miss}}=8.000(1-0{,}90)=800/s
\]

Normal DB total:

\[
Q_{DB,\mathrm{normal}}=450+800=1.250/s
\]

**13. L2 cold with L1 still hitting 75%:**

\[
Q_{DB,\mathrm{desired}}=450+8.000=8.450/s
\]

**14. Both L1 and L2 cold:**

\[
Q_{DB,\mathrm{desired}}=450+32.000=32.450/s
\]

**15. DB fallback headroom above background baseline:**

\[
1.650-450=1.200/s
\]

Note that normal traffic already consumes 800/s handling cache misses, so **incremental headroom above normal load** is only 400/s. Budgets must explicitly distinguish "1,200/s total cache fallback" from "1,200/s incremental load."

**16. With 1,200/s total origin budget for cache fallback and 8,000/s L2-cold demand**, roughly 6,800/s are denied or require safe alternatives; max DB total stays ~1,650/s under the model. Do not assume every denied call returns 503 if some receive safe stale or wait in bounded queues.

**17. Stop and replan/re-approve.** Never treat dry-run counts as permission to wipe past the hard cap. Persist progress and enter `PAUSED`/`PARTIAL`.

**18. Not yet.** CDN accepted ≠ propagated. Inspect provider status/edge probes and origin revision.

**19. Fail closed or write to a pre-approved durable emergency audit spool**—never silently wipe first and log later.

**20. Security incidents require policy-backed containment**, optionally via time-bounded audited break-glass; never fall back to stale `ALLOW`. Never bypass tenant/environment guards.

**21. Caffeine L1 is process-local; other pods keep stale objects.** Use durable replay/events/version guards or bounded L1 expiry per consistency contracts.

**22. No.** An origin limiter may protect the DB while inflicting user errors. Track good/bad ratios, p99, denied fallbacks, and freshness.

**23. Domain/data owner verifies revision/semantics**, service owner holds RACI accountability; SRE/DBA validate origin budgets and capacity alongside on-call execution.

**24. Audit:** `REQUESTED`, `AUTHORIZED`/`DENIED`, `APPROVED`, `ATTEMPT_STARTED`, `BATCH_APPLIED`/`FAILED`/`UNKNOWN`, `PAUSED`, `VERIFIED`, `COMPLETED`, `BREAK_GLASS`. **Stop:** scope/hard-count breach, DB/origin saturation, SLO degradation, audit unavailable, policy expiry/revocation, or stale security violations.

### Lesson from the Numbers

Even when a combined hit ratio of 97.5% looks comforting:

\[
1-(1-0{,}75)(1-0{,}90)=97{,}5\%
\]

a Redis L2 outage or region purge can multiply desired origin QPS many times over. **Approvals cannot ask only "are we deleting the right key?"—they must examine how much follow-on load the origin can absorb.**

## 60. Common Operational Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Anyone holding the Redis password decides purges | No business authority | Scoped control plane / RACI |
| Service owner self-approves bulk production | No independent check | Risk-based two-person approval |
| Every action named `clearCache` | Ambiguous scope | Typed operations |
| Allowing `FLUSHALL`/raw wildcards from users | Cross-service/tenant wipe | Server-side key codec/allowlist |
| Shared Redis admin ACL for all workers | Massive blast radius | Least-privilege commands/key patterns |
| Relying on confirmation dialogs | Misclicks or API bypasses | Server-side authz/hard caps |
| Skipping source revision check | Refills stale data | Origin readiness / revision floor |
| Clearing Redis while ignoring Caffeine L1 | Pods return or refill stale | Multi-tier invalidation |
| Purging CDN before origin is fresh | CDN caches stale content again | Origin revision probe first |
| Unreviewed TTL or key-prefix changes | Hidden bulk invalidation | Treat config as cache-impacting change |
| Unbounded `KEYS` or uncapped `SCAN` | Load spikes/partial/overscope | Bounded scan/plan |
| Dry run 10k, execute 80k | Breaches approval | Hard stop / re-approval |
| Assuming `UNLINK` avoids miss storms | DB overload still occurs | Origin budget / coalescing |
| Flushing Redis to cure timeouts | Dependency stays broken, cache goes cold | Diagnose network/client/Redis |
| Clearing an entire region for one stale key | Unnecessary origin load | Exact entity / dependencies |
| Not budgeting DB QPS | Cache avalanche | Miss amplification math |
| Dropping origin limiters to curb 503s | Can crash the DB | Controlled degraded behavior |
| Per-pod quotas ignoring fleet size | Aggregate QPS exceeds cap | Global or conservative allocation |
| Infinite job retries | Redis/DB storms | Idempotency / bounded retries |
| Treating timeouts as definite failures | Hides side effects | `UNKNOWN_OUTCOME` / reconcile |
| Thinking `CANCEL` means undo | Deleted keys do not return | Pause / controlled refill |
| Calling Redis ACK `COMPLETED` | L1/CDN remain stale | Tier / end-to-end verification |
| Treating Pub/Sub publish as L1 applied | Offline pods drop events | Durable replay / version guards |
| Old loader writes stale version after `DEL` | Stale resurrection | Fencing / versioned keys |
| Open-ended break-glass rights | Loss of governance | Scoped temporary privileges / audit |
| Storing audit logs inside the Redis being flushed | Evidence destroyed | Independent durable audit |
| Logging full keys/values/tokens | PII/secrets leaks | Redaction / opaque refs |
| Omitting denied attempts from audit | Misses abuse attempts | Log all authorization decisions |
| Purging during deploys/peak campaigns | Origin saturation | Change windows / rate plans |
| Closing incidents when Redis `PING` turns green | Cold cache or stale data remains | SLO/origin/revision verification |
| Never rehearsing runbooks | Bugs discovered during live incidents | Staging / controlled game days |
| Postmortems blaming only whoever clicked | Systemic gaps stay open | Root-cause + safety controls |

## 61. Standard Checklist: Before, During, and After Operations

### Before Operation: Authority & Diagnosis

- [ ] Clear accountable owner and designated executor.
- [ ] Ticket/incident, reason code, and expected outcome defined.
- [ ] Source-of-truth revision and data classification verified.
- [ ] Caching bug, origin bug, or Redis outage accurately classified.
- [ ] Service/region/tenant/entity/variants resolved from registry.
- [ ] Operator holds exact action/environment/tenant permissions.
- [ ] Arbitrary Redis hosts/commands/patterns/secrets rejected.
- [ ] Impact estimated: key count, hotness, memory, DB QPS.
- [ ] Origin capacity/bulkhead and per-job count caps defined.
- [ ] Dry run completed with warnings (`SCAN` non-snapshot, CDN propagation).
- [ ] Immutable plan digest, expiry, and risk-matched approvals obtained.
- [ ] Requester distinct from approver when two-person policy applies.
- [ ] Break-glass carries incident ref, temporary scope, and dedicated audit/alerts.
- [ ] Smallest sufficient action chosen; never default to `FLUSH`.
- [ ] Acknowledged that rollback/cancel cannot restore physically deleted keys.

### During Operation: Enforcement & Safety

- [ ] Durable audit intent written before side effects.
- [ ] Worker re-checks permissions/approvals/origin readiness at runtime.
- [ ] Least-privilege Redis/CDN credentials used, never default admin.
- [ ] Per-key/region scope validated on every batch.
- [ ] Global origin QPS budget and concurrency guards active.
- [ ] Request deadlines, bounded retries, and single-flight enabled.
- [ ] Actual vs. estimated key counts tracked without breaching hard caps.
- [ ] Per-tier ACK/unknown/failure outcomes tracked.
- [ ] Redis Cluster partial/failover states handled safely.
- [ ] Multi-pod L1 and CDN propagation/verification active.
- [ ] Old loaders blocked from writing lower source revisions.
- [ ] Clear pause authority and stop triggers wired to bad metrics.
- [ ] Denied/partial/timeout/break-glass paths all write audit records.
- [ ] Logs/metrics leak no PII keys, raw payloads, or tokens.

### After Operation: Verification & Closure

- [ ] Source revision/policy floor still holds.
- [ ] Origin responds accurately through authz checks.
- [ ] Any refilled Redis values did not regress revisions.
- [ ] Caffeine pods caught up or enforce read-time guards.
- [ ] CDN provider status/probes meet defined verification thresholds.
- [ ] API error rates/p95/p99 meet SLOs and user journeys work.
- [ ] DB QPS/pool wait and denied fallback leave safe headroom.
- [ ] Audit record captures actor/approver/plan/executor/outcomes.
- [ ] `UNKNOWN`/`PARTIAL` never falsely marked `COMPLETED`.
- [ ] Ticket contains evidence, acceptance criteria, and owner sign-off.
- [ ] If purge caused an outage, postmortem and safety items scheduled.
- [ ] Post-generation-switch retention/cleanup of old keys verified.
- [ ] Runbooks and permissions updated from operational lessons.
- [ ] No unrequested STEP 5 execution or STEP 6 refactoring executed during Knowledge authoring.

## 62. Conclusion

**Defining authority and procedures for cache deletion protects data freshness, user experience, and origin resilience alike.** Someone managing the Redis server does not own business decisions; someone requesting a catalog refresh must not run production purge-alls unilaterally. Authority must bind tightly to **action, scope, environment, service, tenant, data classification, impact tier, and explicit accountability**.

In DATA_CACHING, follow **origin diagnosis → plan/dry-run → authorization and approval → hard-capped execution → reconciliation across Caffeine/Redis/CDN/origin revisions → audit and postmortem**. Protect the DB through **QPS/concurrency budgets, single-flight, and controlled warm-up**; protect correctness through **revision/generation fencing, authoritative origin checks, and fail-closed handling for private permissions**. Redis command success is only one layer of proof.

A reliably completed operation is never measured merely by deleted key counts—it is measured by **the right owner deciding, the right scope executing, the origin remaining unharmed, users receiving freshness and authorization guarantees, and every step remaining fully traceable**.
