# Managing Cache Deletion Permissions and Operational Audit Trails

> **Chapter:** Security  
> **Module:** DATA_CACHING  
> **Topic:** Managing Cache Deletion Permissions and Operational Audit Trails  
> **Context:** Caches reduce latency and source data load, yet deleting or invalidating the wrong scope can overload the DB, disrupt services, serve stale data after refills, or accidentally cross tenant boundaries. This lesson designs permission, approval, execution, and audit mechanisms for Spring Boot, Caffeine, Redis, and HTTP/CDN caches.

## Learning Objectives

After this lesson, you can:

1. Distinguish permissions for **read**, **write**, **exact-key delete**, **namespace/tag invalidation**, **region clear**, and **full-cache flush**.
2. Build a **least-privilege** model combining RBAC, ABAC, tenant/environment scoping, and approval gates for risky actions.
3. Design cache admin APIs/workers that never accept raw Redis commands, wildcard patterns, arbitrary hosts, or unvalidated keys from callers.
4. Understand differences among Redis `DEL`, `UNLINK`, `SCAN`, and `FLUSHDB`/`FLUSHALL`, and recognize severe cache avalanche risks.
5. Coordinate invalidation across Caffeine L1, Redis L2, Spring Cache, and CDNs without claiming completion when operations are merely accepted.
6. Design a **request → validate → dry-run → approve → execute → verify → audit** workflow with rate limits, blast-radius budgets, and controlled break-glass.
7. Separate application diagnostic logs, admin logs, and **reconcilable audit trails**, protecting audit logs against unauthorized edits or deletion.
8. Capture actors, service identities, tickets, reasons, scopes, versions, timestamps, operation IDs, outcomes, and correlation IDs in audits.
9. Prevent logs and key patterns from leaking PII, secrets, unauthorized tenant IDs, or profile records.
10. Test denied requests, wrong-tenant purges, duplicate/reordered events, partial execution, retries, stale repopulation, and incident recovery.
11. Assess impacts on hit rate, Redis/DB QPS, TTL, source freshness, and SLOs before approving large deletions.
12. Write runbooks and checklists so operations teams can safely resolve stale caches or security incidents.

## 1. Cache Deletion Is a High-Privilege Operation

A cache delete command may be only a few characters long yet affect millions of requests. For example:

- Support needs to refresh one user's profile but accidentally wipes the entire tenant namespace.
- A service account that only needs to invalidate `productSummary` is granted permission to run `FLUSHALL` on a shared Redis instance.
- A staging admin accidentally sends a purge request to the production CDN due to a misconfigured environment variable.
- An employee who changed teams still retains an old token/role permitting purges on a former tenant.
- After purging Redis, dozens of Caffeine pods still hold stale values and reload them back into Redis.
- Without audit records, nobody knows who triggered the operation, which command ran, or how many keys were affected.

**Cache deletion permissions must be governed as actions altering infrastructure state and data visibility**, not treated as harmless debug utilities.

### Dual Objective

\[
\text{Operational safety}
=
\text{Right permission}+
\text{Right scope}+
\text{Right timing}+
\text{Traceability}
\]

Alongside:

\[
\text{Cache efficiency}
=
\text{Source load reduction}
-
\text{Miss/refresh/invalidation cost}
\]

A deletion that "succeeds" at the command level while triggering a DB outage or leaking data via bad refills is still a system-level failure.

## 2. Terminology: Deleting a Key Is Not Always Business Invalidation

| Operation | Meaning | Limitation |
| --- | --- | --- |
| **Evict** | Removes an entry from cache by policy or request | Does not fix source DB |
| **Delete key** | Removes physical mapping in one specific cache | Other cache tiers can retain stale copies |
| **Invalidate** | Marks cached values invalid for serving | Can be done via version/generation without immediate deletion |
| **Purge CDN** | Instructs CDN to drop or mark cached responses stale | Does not clear browser caches or guarantee fresh origins |
| **Region clear** | Drops all entries in a logical cache region | Depends on provider implementation and identification |
| **Flush** | Redis `FLUSHDB`/`FLUSHALL` by command scope | Very broad; especially dangerous on shared Redis |
| **Expire** | Entry passes TTL and ceases being fresh per policy | Does not prove DB changed |
| **Source delete** | Deletes authoritative data in DB | Does not imply caches have been cleaned |

**Never equate cache deletion with personal data erasure obligations.** Policy-driven PII erasure can also involve logs, backups, snapshots, and client copies; Redis `DEL` touches only part of the data lifecycle.

### Two Forms of Invalidation

1. **Physical deletion:** removing Redis keys, Caffeine entries, or CDN representations.
2. **Logical invalidation:** advancing a generation or revision floor so read paths reject stale values while old entries drain naturally via TTL/cleanup.

Across multiple tiers and concurrent loaders, logical invalidation often provides stronger correctness guarantees than a standalone `DEL`.

## 3. Why Do Operators Need Cache Deletion Permissions?

Valid operational reasons include:

- A product updated in the DB did not trigger projection invalidation after commit.
- Public configuration changed while the CDN still holds an older representation.
- A schema/serializer change left a group of Redis entries unreadable.
- Tenant permissions/visibility changed and cached projections must be dropped.
- A security incident requires blocking reuse of a bad cached response immediately.
- A rolling deploy revealed an old versioned namespace still being read unexpectedly.

However, **each reason demands a different scope and mechanism**. For stale product `p17`, there is zero default justification to wipe Redis for all services. For a privacy incident, deleting cached entries may be necessary, yet **you must also fix authorization boundaries and cache keys** or sensitive data gets re-cached right away.

Sound operational governance answers: *Who may request which action, on which target, in which environment, for what reason, under which guardrails, and who verifies the outcome?*

## 4. Threat Model for Cache Administration

| Threat | Cause | Impact |
| --- | --- | --- |
| Cross-tenant deletion | Key/namespace lacks tenant or trusts caller-supplied tenant | Hit-rate loss, data leaks, or corruption |
| Unauthorized zone/region purge | Overly broad service credentials | Redis/DB avalanche |
| Accidental production execution | Host or environment taken from request body | Production outage |
| Former employee retains access | Stale token/role, no live entitlement check | Unauthorized execution |
| Arbitrary URL purge | Adapter accepts arbitrary hostnames | SSRF, wrong-zone purge, abuse |
| Wildcard pattern injection | Caller-supplied pattern passed to `SCAN` | Deletes far more keys than approved |
| Audit tampering/deletion | Admin has both write and log-delete rights | Loss of forensic evidence |
| Log exposure | Tokens, PII, or raw values logged in audits | Privacy violation |
| Approve one scope, execute another | TOCTOU between preview and execution | Exceeds blast-radius budget |
| Non-idempotent retries | Job retried repeatedly without deduplication | Purge storm |
| Old loader repopulation | `DEL` runs while older loader `PUT`s stale value back | Old content returns |
| Partial invalidation | Redis cleared while L1/CDN remains stale | Inconsistent responses |
| Break-glass abuse | No time limits or oversight | Unmonitored broad deletions |
| Silent blocked attempts | Only successes logged | Blindness to permission probing |

**Merely hiding the "Flush" button in the UI does not protect the backend.** APIs and service/Redis credentials must enforce permissions independently of UI controls.

## 5. Principle of Least Privilege

Users and services receive strictly the permissions required for their exact task within the narrowest scope.

Example:

```text
product-service publisher:
  Can request INVALIDATE(productSummary, own namespace)
  Cannot invoke FLUSHDB or purge arbitrary CDN zone.

support agent:
  Can request dry-run for one account's non-sensitive cache region
  Cannot execute production bulk deletion directly.

on-call engineer:
  Can execute approved purge under incident/ticket scope
  Cannot query user data or delete audit logs.

security responder:
  Can initiate emergency narrowly-scoped invalidation
  Requires separate break-glass path for zone-wide operations.
```

### Suggested Action Hierarchy

| Logical permission | Scope | Typical risk |
| --- | --- | --- |
| `cache.readMetadata` | View metrics/namespace statistics | Lower, though metadata can still leak context |
| `cache.invalidation.preview` | Dry-run an authorized scope | Moderate if preview leaks IDs |
| `cache.invalidate.key` | Exact logical cache key | Generally lower |
| `cache.invalidate.entity` | All projections for one entity | Moderate |
| `cache.invalidate.region` | Single cache region | High |
| `cache.invalidate.tenant` | Multiple regions within one tenant | High |
| `cache.invalidate.global` | All tenants/caches of a service | Very high |
| `cache.redis.flushDatabase` | Entire Redis logical DB | Very high; risks crossing services |
| `cache.redis.flushAll` | All logical DBs in Redis instance | Extreme |
| `cache.audit.read` | Read audit records | Sensitive permission requiring controls |
| `cache.audit.export` | Export audit records | Sensitive permission with strict bounds |
| `cache.override.breakglass` | Bypass normal workflow in emergencies | Extreme; heavily monitored |

Actual risk depends on topology and data sensitivity. One exact key could be a critical permission marker, while a disposable test region has low impact; maintain explicit policy classification.

## 6. Distinguishing RBAC, ABAC, and Approval Workflows

**RBAC:** roles such as `Developer`, `CacheOperator`, `OnCall`, `SecurityResponder`. Simple to manage, yet roles alone do not specify tenant, environment, or blast radius.

**ABAC:** additional context attributes:

- Environment: dev/staging/prod.
- Cache region/service owner.
- Active tenants authorized for the actor.
- Action type and estimated key count.
- Incident/change ticket status.
- Time window, admin access source, and device/trust posture where available.
- Approval state, expiration, and approved plan digest version.

**Approval workflow:** proposing is distinct from approving/executing. Someone permitted to propose clearing 20,000 keys must not necessarily be permitted to self-approve it.

### Policy Pseudocode

```text
allow EXECUTE if
  principal.active = true
  and principal has cache.invalidate permission
  and action.region in principal.allowedRegions
  and action.environment in principal.allowedEnvironments
  and action.tenantScope subsetOf principal.allowedTenantScopes
  and action.effectSize <= configuredBudget
  and approval matches exact normalized plan digest
  and approval not expired
  and no policy safety constraint denies execution
else DENY
```

**Deny-by-default:** whenever identity, source policy, scope, approval, or the audit sink cannot be verified, refuse destructive cache actions. Fallback "let it run because the operator is in a hurry" is permitted solely via a pre-defined break-glass path.

## 7. Two Identities: The Requester and the Executing Service

In real deployments, an admin API request triggers a worker using service credentials to call Redis/CDN. Record both:

1. **Human actor:** authenticated user who initiated the request and their active groups/roles at that moment.
2. **Authenticated workload identity:** service/job credential permitted to connect to the cache and execute the operation.

Never log solely `actor=cache-worker`; otherwise audits cannot identify who triggered it. Equally, never trust a caller-supplied `requestedBy` field inside JSON.

```mermaid
sequenceDiagram
    participant H as Human operator
    participant API as Admin API
    participant P as Policy/approval
    participant Q as Durable job queue
    participant W as Scoped worker
    participant R as Redis/CDN
    participant A as Audit store
    H->>API: Authenticated request + reason + scope
    API->>P: Check entitlements and plan
    P-->>API: Allowed / denied / approval required
    API->>A: Record attempted action
    alt Approved
        API->>Q: Enqueue signed/validated operation plan
        Q->>W: Deliver operation
        W->>P: Recheck execution-time policy and plan
        W->>R: Scoped invalidation
        W->>A: Record applied/failed outcomes
    else Denied
        API-->>H: 403 or policy-specific denial
    end
```

Audit records should preserve both layers: original human actor (on-behalf-of) and the infrastructure workload identity executing the commands.

## 8. Never Substitute Redis Admin Privileges for Business Authorization

Redis ACLs restrict commands and key patterns at the Redis server level. That is defense in depth; Redis ACLs **do not understand**:

- Who owns a tenant inside the application.
- Whether a support agent is authorized to purge a given account's profile.
- Whether the new source revision has committed yet.
- How many keys an approval covered.
- Whether a CDN purge will unleash 20,000 DB queries/sec.

You therefore need all four layers:

1. **Business policy** inside authenticated admin APIs and workers.
2. **Tightest infrastructure permissions** at Redis/CDN.
3. **Runtime safety controls:** caps, previews, source budgets, idempotency.
4. **Audit trail** stored independently of the cache being modified.

Never give a service account Redis `@dangerous` commands by default and hope the UI stops misuse.

## 9. Service Permission Matrix Across Cache Boundaries

Illustrative matrix:

| Identity | Read payload | Delete exact key | Clear region | Redis flush | Read audit |
| --- | --- | --- | --- | --- | --- |
| API reader service | Yes within own region | No | No | No | No |
| Cache writer/loader | Own keys only | Yes if protocol requires | No | No | No |
| Scoped invalidation worker | Not required | Within allowlist | Restricted / via approval | No | Append outcomes only |
| On-call operator | Never directly | Via admin API | Via approval | Never by default | Scoped metadata by role |
| Security break-glass | Policy-gated | Yes | Guarded | Only approved exceptions | Audit read |
| Audit reviewer | No | No | No | No | Read-only |
| Platform infrastructure admin | Monitored infra access | As needed | As needed | Available with controls | Cannot alter/delete audits |

**Separate action permissions from payload-read permissions.** An operator may invalidate an account's cached profile for an incident ticket without gaining permission to read emails, tokens, or private profile fields.

## 10. Redis `DEL`/`UNLINK`/`FLUSH`: Which Commands Need the Tightest Restrictions?

| Redis operation | General effect | Risk to manage |
| --- | --- | --- |
| `DEL key` | Deletes specific key; memory reclaimed per server behavior | Whether key/scope is authorized |
| `UNLINK key` | Unlinks key from keyspace; async memory reclamation | Memory is not guaranteed freed synchronously |
| `EXPIRE key seconds` | Sets expiration time | Can leave data stale or expire keys prematurely |
| `PERSIST key` | Removes TTL | Can retain sensitive data past retention bounds |
| `SCAN` | Incremental keyspace iteration | Non-atomic snapshot; broad scans add load |
| `KEYS pattern` | Scans keyspace by pattern; can block event loop on large sets | Ban in production |
| `FLUSHDB` | Deletes all keys in selected Redis logical DB | Shared DB may host multiple services |
| `FLUSHALL` | Deletes all keys across all logical DBs on instance | Massive blast radius |
| `CONFIG` / `ACL` / `EVAL` | Changes config/ACLs or runs Lua scripts | Outside normal purge authority |

Redis commands and semantics vary by version and topology. **Check Redis ACLs and vendor APIs for your exact version** before writing command rules; managed Redis capabilities often differ from self-hosted servers.

### Why `UNLINK` Is Not a "Safer `DEL`"

`UNLINK` offloads synchronous memory deallocation for large keys, **yet still removes the keyspace mapping immediately on success**. It does nothing to curb hit-rate loss or DB avalanches. Deleting millions of valid keys still generates millions of cache misses.

## 11. Redis ACLs: Blocking Commands and Restricting Key Patterns

An **illustrative test-account** example for a narrow namespace:

```text
ACL SETUSER scoped_reader on >example-only-secret resetkeys resetcommands ~cache:catalog:prod:* +get +mget +exists +ttl +pttl
```

Never copy this blindly into production:

- Manage secrets via a secret manager; keep passwords out of shell history and logs.
- Verify ACL syntax, subcommands, and key patterns against your Redis version.
- Redis key patterns constrain byte keys only; they **do not verify tenant/business authorization**.
- `MGET` may require every accessed key to match permitted patterns.
- Real clients may need additional commands; test the exact minimal set rather than granting `+@all`.
- Identical prefixes without standardized schemas still risk key collisions across services.
- Managed Redis offerings enforce provider-specific user/role restrictions.

For invalidation workers, grant **only required commands** (such as exact-key operations inside that service's namespace) and strictly exclude `FLUSHDB`/`FLUSHALL`.

### Defense in Depth

Even when ACLs forbid deleting outside a prefix, an operator could wipe **every key inside that prefix** absent business-level limits. APIs must still validate region, tenant, exact targets, quotas, and approvals.

## 12. Redis Cluster and Limiting Broad Operations

In Redis Cluster:

- Keys distribute across hash slots/primary owners.
- A command sent to a single node may **fail** to clear the logical cache across all primaries.
- Multi-key commands obey slot and command constraints.
- There is no single cluster-wide atomic delete-all transaction by default.
- Failovers/reshards mid-operation can move keys between owners.
- Success from one node never proves every shard finished.

If an admin asks to "clear region" and a worker hits just one Redis node, **partial invalidation** results. If the worker iterates over every node, blast radius, load, and permissions must all be capped and tracked.

**Never run `FLUSHALL` on each primary as a region-clear shortcut.** Its impact is far wider and nearly impossible to contain. For massive namespaces, generation switching is usually preferable.

## 13. Environment and Tenant Isolation Are Mandatory Controls

Key prefixes organize data and add scope metadata; **they never replace infrastructure isolation**.

Example:

```text
cache:prod:catalog:t42:product:p17:v3
cache:staging:catalog:t42:product:p17:v3
cache:prod:catalog:t77:product:p17:v3
```

A buggy namespace or overly broad service account sharing one Redis instance can wipe multiple environments or tenants unless separated. Recommendations:

- Separate production from dev/staging using distinct endpoints, credentials, ACLs, and network controls.
- In multi-tenant caches, embed verified tenant scope in keys; never trust tenant IDs from URLs/bodies as proof of ownership.
- Scope admin API permissions to authenticated tenant and environment.
- Tenant-restricted operators must never use cross-tenant patterns.
- Tenant IDs in keys are not secrets substituting for access control.
- When copying prod data to staging for tests, follow data-handling rules and never reuse real secrets.
- Allowlist region names and schema versions; never let callers supply arbitrary prefixes.

**Critical policy:** production requests must never allow callers to pass arbitrary Redis host/port targets for workers to connect to. Endpoints come strictly from controlled deployment configuration, never user JSON.

## 14. Classifying Deletion Scope: Key, Entity, Region, Tenant, Global

Admin APIs should accept a **controlled business intent**, never a "Redis command":

```json
{
  "action": "INVALIDATE_ENTITY",
  "environment": "production",
  "service": "catalog-service",
  "region": "productSummary",
  "tenantId": "t42",
  "entityId": "p17",
  "expectedMinimumRevision": 218,
  "reasonCode": "SOURCE_UPDATED",
  "ticketId": "INC-2026-0107"
}
```

The worker builds an **invalidation plan** from trusted registries and key codecs. Callers never submit Redis hostnames, Lua scripts, wildcard patterns, FLUSH commands, or arbitrary raw key lists.

| Scope type | Permitted inputs | Critical checks |
| --- | --- | --- |
| Exact entity | Tenant + region + opaque entity ID | Ownership, scope, key codec |
| Projection group | Entity + dependency tags | Accurate dependency graph |
| Cache region | Server-validated region enum | Approval, count/QPS budget |
| Tenant cache | Verified tenant | Size cap and cross-tenant guards |
| Generation switch | Namespace + revision floor | Source readiness, rollout plan |
| CDN object/tag | Zone + allowlisted tag | Zone permissions and impact |
| Full environment flush | Never routine self-service | Break-glass and special approval |

**Every permission binds to action, resource, environment, and scope**, never a blanket `isCacheAdmin` flag.

## 15. Exact-Key Invalidation Is Safer by Default

An entity refresh request translates server-side into a canonical key:

```text
cache:prod:catalog:t42:product:p17:v3
```

Flow:

1. Authenticate caller and verify tenant scope.
2. Verify `productSummary` belongs to `catalog-service`.
3. Derive key via server-side codec; reject arbitrary raw keys.
4. Check revision/generation floor where needed.
5. Audit both intent and authorization decision.
6. Enqueue a scoped job carrying an idempotency key.
7. Worker authenticates with credentials limited to that namespace.
8. Record Redis acknowledgement/counts plus L1/CDN states if applicable.
9. Verify read paths cannot refill stale versions.

**Even exact keys can be sensitive.** Deleting permission or rate-limit markers can weaken security enforcement; eligibility depends on data classification, not key count alone.

## 16. Prefix/Pattern Deletion: Ban Unrestricted Wildcards

Anti-pattern:

```text
KEYS cache:prod:*
DEL <all results>
```

This blocks Redis over large keyspaces, spans unrelated regions, and sparks cache avalanches. If wiping a large namespace physically is unavoidable, iterate incrementally via `SCAN` and issue `DEL`/`UNLINK` in tightly capped batches.

Keep in mind:

- `SCAN` does not provide an atomic snapshot.
- Redis documents duplicate-return edge cases; concurrent writes shift keys between preview and execution.
- `COUNT` is a hint, not a strict per-batch cap.
- `MATCH` is pattern filtering, **not authorization**.
- Redis Cluster requires traversing all relevant primaries.
- Execution can halt midway after deleting part of the set.
- A bad pattern can unintentionally match additional tenants.

Prefer dependency indexes, tags, or **generation switches** for recurring group invalidations. If scanning is necessary, enforce hard caps on key count, runtime, and source load, plus pause/resume, approvals, and per-batch audits.

## 17. Invalidation via Namespace Generation

Instead of scanning and deleting millions of entries:

```text
cache:catalog:prod:g41:t42:product:p17
cache:catalog:prod:g41:t42:product:p18

After generation bump:
cache:catalog:prod:g42:t42:product:p17
cache:catalog:prod:g42:t42:product:p18
```

Read paths consult the verified **current generation** when building keys. Entries from old generations are no longer queried and expire naturally via TTL.

Benefits:

- Avoids bulk synchronous deletion across huge keyspaces.
- Cuts scan and command overhead.
- Prevents stale loaders from writing into the new generation.
- Simplifies auditing the transition `g41→g42`.

Trade-offs:

- If Caffeine L1 caches stale generation pointers, pods keep reading `g41`.
- Old keys consume RAM until expiry; plan memory headroom.
- Sudden cold misses post-switch can spike DB load.
- Rolling back to an older generation is **unsafe** after privacy/permission revocations.
- Overly broad generations sacrifice hit rates needlessly.

**Logical invalidation does not erase PII from Redis backups or memory.** Never substitute it for proper data deletion/retention workflows.

## 18. CDN Purge: Permissions Scoped by Zone and Operation

A provider-specific API can purge URLs, tags, prefixes, or zones. Internal logical request example:

```json
{
  "target": "CDN",
  "operation": "PURGE_TAG",
  "zone": "public-shop-production",
  "tag": "product:p17",
  "reasonCode": "PRODUCT_UPDATED",
  "expectedRevision": 218
}
```

The adapter may talk only to **allowlisted zones** using scoped credentials. Callers never supply purge endpoint hosts or select secrets.

### Mandatory Controls

1. Separate URL/tag purge permissions from zone-wide purge-all permissions.
2. Never put raw PII into public cache tags.
3. Normalized URLs and queries must match provider cache keys.
4. Provider `accepted` never means all PoPs have purged.
5. CDN purges never clear browser HTTP caches.
6. Origin must already serve the new revision or the CDN will re-cache stale content.
7. Audits capture provider job IDs, zones, operation IDs, counts, and verifiable propagation progress.
8. Multi-CDN setups must verify every provider/zone individually, not one local path.

**CDN purge governance shares the same security control plane while keeping credentials and semantics distinct from Redis.**

## 19. Spring Cache and Caffeine: Do Not Expose `CacheManager` Directly

Spring Boot lets code invoke:

```java
cacheManager.getCache("productSummary").evict(key);
cacheManager.getCache("productSummary").clear();
```

That alone gives you zero authorization, auditing, blast-radius limits, or multi-tier coordination.

- `clear()` can wipe an entire provider region.
- `Caffeine.invalidateAll()` on Pod A never clears Pod B's L1 cache.
- Redis-backed `clear()` may rely on scans/deletes depending on serializer/prefix/config.
- Under Spring proxy mode, `@CacheEvict` runs only when calls pass through proxy advice.
- Cache timeouts must never be swallowed as successes without audit trails.
- After Redis `DEL`, concurrent loaders can still refill stale versions.

Example:

```java
@CacheEvict(cacheNames = "productSummary",
            key = "#tenantId + ':' + #productId")
public void invalidateProduct(String tenantId, String productId) {
    // Not an authorization boundary.
}
```

**Route invalidation through authorized orchestrator services/workers**, rather than exposing HTTP endpoints like "take region + key and call `CacheManager`" to any authenticated caller.

## 20. Admin APIs Structured as Change Requests

An **illustrative application-defined API**:

```http
POST /internal/cache-invalidation/requests
Authorization: Bearer <operator-token>
Idempotency-Key: <opaque-request-id>
Content-Type: application/json

{
  "scope": {
    "environment": "production",
    "service": "catalog-service",
    "region": "productSummary",
    "tenant": "t42",
    "entityIds": ["p17"]
  },
  "action": "INVALIDATE_ENTITY",
  "reasonCode": "STALE_RESPONSE",
  "ticket": "INC-2026-0107",
  "expectedSourceRevision": 218,
  "dryRun": true
}
```

Possible endpoints:

```text
POST /internal/cache-invalidation/requests
GET /internal/cache-invalidation/requests/{id}
POST /internal/cache-invalidation/requests/{id}/approve
POST /internal/cache-invalidation/requests/{id}/execute
POST /internal/cache-invalidation/requests/{id}/cancel
```

**The server derives** the actor from authenticated identity, current roles/entitlements, trusted endpoint config, key codec, risk score, and approval rules. Callers can never send `skipApproval=true` or `actAs=superadmin`.

Previews never emit cached payloads or PII: only scope summaries, size estimates, warnings, source-load forecasts, and approval requirements.

## 21. Two-Person Approval and Preventing Scope Drift

For high-impact production deletions affecting many keys, enforce separation between requester and approver when required by risk policy.

```text
Operator A:
  Proposes invalidating tenant t42, region productSummary.
  Ticket INC-2026-0107.
  Dry-run estimates 18,000 keys, predicts origin QPS spike.

Approver B:
  Reviews normalized plan, execution caps, and expiry.
  Approves exact plan digest and operation ID.

Worker:
  Rechecks plan validity, approver eligibility, and quotas.
  Deletes in batches, audits outcomes, and verifies.
```

Approvals bind to **plan digest, environment, scope, action mode, max affected keys, expected revision, reason/ticket, expiry**, and approver. Target edits post-approval are forbidden. Any scope change or exceeded count requires fresh approval.

**Two under-privileged users cannot pool permissions to delete another tenant.** Both requester and approver need full authorization for their respective roles.

## 22. Break-Glass: Fast Emergency Action Without Anonymity

Severe security bugs or customer-facing stale caches need rapid response. Break-glass workflows may streamline approvals, yet still demand:

- Strong identity and step-up MFA where appropriate.
- Pre-authorized emergency responder roles with short expirations.
- Mandatory scope, `reasonCode`, and incident ticket.
- Hard deny on environments or tenants outside granted scope.
- Real-time alerts to independent security/on-call channels.
- Durable auditing even when caches are degraded.
- Short TTL on elevated privileges with post-session revocation.
- Independent post-incident review.
- Hard rate and command budgets maintained wherever feasible.
- Never degenerating into opening a Redis console and running `FLUSHALL`.

Even emergency overrides must record **who activated break-glass, who granted emergency rights, validity window, scope, commands, and outcomes**.

## 23. Dry-Run: Assessing Impact Before Real Deletion

A preview should return at least:

1. Canonicalized target environment/service/region/tenant.
2. Estimated key count and keyspace-scan uncertainty notes.
3. Affected L1/L2/CDN layers and variants.
4. Expected hit-rate drop, source QPS spike, and p99 impact.
5. Execution mode: hard purge, soft purge, or generation switch.
6. Freshness/authorization dependencies to preserve.
7. Missing permissions or pending approvals.
8. Max keys/commands/batches and stop conditions.
9. Plan expiration timestamp so approvals never linger forever.
10. Warning that "preview is not an atomic snapshot."

`SCAN` inspects keys visible during traversal without locking the keyspace. New keys can arrive between dry-run and execution; workers must **enforce actual hard caps** and abort if quotas or unexpected targets arise.

### Preventing Plan TOCTOU

Serialize and hash the normalized plan into a digest. Approvals bind to that digest; workers re-verify both digest and live permissions right before execution. Modifying any scope field invalidates the old approval.

## 24. Impact Quotas: Staying Safe During Execution

Illustrative policy:

```json
{
  "operationId": "op-20261205-001",
  "maxAffectedKeys": 25000,
  "maxKeysPerBatch": 250,
  "maxBatchesPerMinute": 20,
  "allowedRegions": ["productSummary"],
  "allowedTenants": ["t42"],
  "deadlineSeconds": 900,
  "pauseIfDbQpsAbove": 1400,
  "pauseIfApiErrorRateAbove": 0.02
}
```

These are **synthetic placeholders**, not production thresholds.

Workers must:

- Revalidate permissions and policy at execution time.
- Track cumulative keys processed, not just per-batch size.
- Validate every key's scope against the allowlist before deleting.
- Keep Redis and downstream DB workloads within budget.
- Pause immediately if p99, error rate, or source QPS crosses thresholds.
- Record partial outcomes rather than marking incomplete runs successful.
- Never raise `maxAffectedKeys` automatically just to finish faster.
- Never rely on the UI to enforce quotas.

An accepted `UNLINK` still causes immediate cache misses; capping Redis CPU does not replace capping DB fallback traffic.

## 25. Request Lifecycle and Auditable States

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: Permission denied
    REQUESTED --> PREVIEWED: Normalized plan
    PREVIEWED --> AWAITING_APPROVAL: High-risk
    PREVIEWED --> APPROVED: Low-risk policy
    AWAITING_APPROVAL --> APPROVED: Second approver
    AWAITING_APPROVAL --> EXPIRED: Plan expired
    APPROVED --> RUNNING: Recheck policy and reserve budget
    RUNNING --> PAUSED: Health/budget guard
    RUNNING --> VERIFYING: Batches attempted
    RUNNING --> PARTIAL: Some targets failed
    PAUSED --> RUNNING: Explicit permitted resume
    VERIFYING --> COMPLETED: Contract verified
    VERIFYING --> PARTIAL: Verification mismatch
    APPROVED --> CANCELLED: Cancel before execution
```

| State | What may be claimed |
| --- | --- |
| REQUESTED | Intent recorded; nothing deleted yet |
| REJECTED | Blocked by policy; still audited |
| APPROVED | Plan approved; nothing deleted yet |
| RUNNING | Worker actively executing |
| PAUSED | Halted further batches; **does not undo** already-deleted batches |
| PARTIAL | Subset deleted; others failed or remain unknown |
| VERIFYING | Infra acknowledged some commands; reconciling |
| COMPLETED | Defined completion criteria met (not automatically end-to-end fresh unless checked) |
| CANCELLED | Unexecuted remainder canceled |
| EXPIRED | Approval/plan no longer valid |

A simple boolean `success=true` cannot distinguish queued, Redis-acknowledged, L1-cleared, CDN-propagated, and user-visible source revision states.

## 26. Durable Jobs and Audits Must Not Depend on the Cache Being Cleared

Orchestration pattern:

```mermaid
flowchart TD
    A["Authenticated request"] --> B["Authorize + normalize plan"]
    B --> C["Durably store intent, decision, operation ID"]
    C --> D["Outbox / durable job notification"]
    D --> E["Scoped worker + execution-time recheck"]
    E --> F["Redis/Caffeine/CDN batches"]
    F --> G["Record per-target outcomes"]
    G --> H["Verify, reconcile, final audit state"]
```

Failure modes to guard against:

- Redis `DEL` succeeds and the worker crashes before writing the audit outcome.
- Audits get written to **the same Redis instance** about to receive `FLUSHALL`.
- The queue receives a job before the approval DB transaction commits.
- Retries replay jobs uncontrollably and trigger a purge storm.
- Worker failure still leaves the API reporting "cache cleared."

Safer pattern:

1. Persist operation intent, actor, and decision in a transactional store prior to execution.
2. Pair state transitions with an outbox in the same DB transaction so jobs aren't lost.
3. Have the worker record "attempt started" before any external call.
4. Record applied/rejected/failed/unknown outcome once the reply arrives.
5. On a crash mid-command, record `UNKNOWN_OUTCOME` and reconcile/retry idempotently.
6. Store audits completely independently of the Redis cache, with isolated retention and write guards.
7. Never promise exactly-once across DB–Redis–CDN; rely on at-least-once delivery + idempotency where applicable.

**Never delete first and try to log afterward as an afterthought.** Auditing is part of the control flow, not optional debug output.

## 27. Idempotency and Partial Execution

Commands like `DEL key` or `UNLINK key` repeat safely per single key: the second call reports 0 affected keys. Yet that never makes a **multi-step operation** automatically idempotent end-to-end.

Example:

```text
Operation op-101: delete 5,000 keys
Batch 1/20: applied
Batch 2/20: applied
Batch 3/20: client timeout (server may have deleted)
Worker crash
Retry operation op-101
```

You need:

- Stable operation IDs claimed via lease/fencing tokens.
- Per-batch or per-chunk checkpoints.
- Deduplication in the durable job store.
- Rate-budgeted retries that avoid multiplying origin misses.
- Never assuming `affected=0` means "never modified before."
- Distinct `attemptId`, timestamps, and outcomes per retry in audit logs.
- Versioned plans or strict scope bounds when concurrent writes modify target sets so retries don't loop endlessly.
- Clear recovery logic: cache deletions generally lack **transactional undo**.

### Idempotency Keys Are Not Authorization Tokens

One caller must never reuse another caller's operation ID to inspect or re-run jobs. Admin APIs must verify requester/role/scope on every GET, approve, execute, and retry endpoint.

## 28. Canceling In-Flight Jobs and Irreversible Effects

If an operator hits Cancel while a job is deleting key #2,000:

- Previously deleted keys **do not magically reappear**.
- In-flight Redis commands may still complete server-side after client cancel/timeout.
- Accepted CDN purge jobs may keep propagating after cancellation.
- Broadcast Caffeine invalidation events may still reach other pods.

Therefore `CANCELLED` must mean **stopped scheduling new work**, never a transactional rollback.

Recovery steps:

1. Halt remaining batches.
2. Audit precisely what completed vs remains unknown.
3. Estimate cold-miss/source load impact.
4. Warm critical keys within capacity budgets.
5. Verify source revisions/permissions prior to refilling.
6. Never "restore hit rate" from old backups or cache dumps if revocations or updates occurred.

## 29. Worker Authorization and Infrastructure Connectivity

Workers use service identities scoped to delete exact keys within designated namespaces. Yet network-level permissions alone are insufficient.

Control layers:

- mTLS/OIDC workload identities and secret rotation.
- Redis ACLs by command/key pattern; zone-scoped CDN tokens.
- Kubernetes/service deployment access restrictions where applicable.
- Admin API tenant/region authorization.
- Worker verification of plan digest, approval, and live policy.
- Job queues accepting only signed/trusted plans — never arbitrary scripts or hostnames.
- Separate per-environment accounts/credentials.
- Per-worker resource caps, API quotas, and network egress allowlists.
- Auditing both worker identity and original human actor.

**Never hand operators raw Redis admin credentials** merely because they have permission to clear keys. Routing through a scoped control plane preserves auditability and curtails blast radius.

## 30. App Logs, Access Logs, and Audit Trails Are Not the Same

| Type | Purpose | Example |
| --- | --- | --- |
| HTTP access log | Track requests, status codes, latency | `POST /internal/cache-invalidation/requests → 202` |
| App diagnostic log | Diagnose technical bugs/stack traces | Redis timeout on batch 3/20 |
| Metrics | Track trends, rates, and alerts | `cache_invalidation_failed_total` |
| **Security audit trail** | Accountability and reconstructing decision/execution chain | Who deleted tenant t42, who approved, scope, outcomes |
| Change/incident ticket | Business context and approvals | `INC-2026-0107` linking approved change |
| Provider audit log | Activity inside Redis/cloud/CDN | Purge job executed by service identity |

A log line reading:

```text
INFO cache cleared successfully
```

cannot prove who asked for it, what was cleared, whether it was approved, or which tiers finished.

**Audit trails must preserve an ordered chain of events, actors, targets, reasons, policy decisions, and outcomes**, stored independently of the cache being modified.

## 31. Minimum Schema of an Audit Event

Illustrative logical event:

```json
{
  "eventVersion": 2,
  "eventId": "evt-7132",
  "operationId": "op-20261205-001",
  "attemptId": "attempt-03",
  "occurredAt": "2026-12-05T03:10:18.235Z",
  "recordedAt": "2026-12-05T03:10:18.260Z",
  "eventType": "CACHE_INVALIDATION_BATCH_COMPLETED",
  "actor": {
    "type": "HUMAN",
    "principalRef": "operator-pseudonym-24",
    "authMethod": "SSO_MFA"
  },
  "executor": {
    "workloadId": "cache-invalidation-worker-prod"
  },
  "decision": {
    "policyVersion": "2026-12-policy-4",
    "authorizationOutcome": "ALLOW",
    "approvalRef": "approval-108"
  },
  "scope": {
    "environment": "production",
    "service": "catalog-service",
    "region": "productSummary",
    "tenantRef": "tenant-ref-42",
    "mode": "EXACT_ENTITY",
    "planDigest": "sha256:illustrative-digest"
  },
  "reason": {
    "reasonCode": "STALE_RESPONSE",
    "ticketRef": "INC-2026-0107"
  },
  "result": {
    "status": "APPLIED",
    "attemptedKeys": 1,
    "acknowledgedDeletedKeys": 1,
    "sourceRevisionFloor": 218
  },
  "traceId": "trace-781",
  "correlationId": "request-201"
}
```

**This is a suggested schema**, not a mandatory standard or live environment log. Principal/tenant values here are pseudonymous references; only separately authorized audit workflows resolve them back to identities.

### Essential Fields

- `eventId` for deduplication and immutable record identity.
- `operationId` tying all events of one request together.
- `attemptId` separating retries.
- `occurredAt` and `recordedAt` to detect ingestion lag.
- Both `actor` and `executor` showing who requested vs who executed.
- Authorization outcome and policy version.
- Exact normalized action, scope, and plan digest.
- Reason code and ticket reference.
- Acknowledged counts and explicit meaning of the result status.
- Tracing correlation or request ID.
- Schema version so historical records stay readable across deployments.

**Never emit `COMPLETED` just from receiving HTTP `202` from a queue or CDN.** Outcomes must reflect verifiable states.

## 32. Which Events Belong in the Audit Trail?

An operation may emit:

```text
CACHE_INVALIDATION_REQUESTED
CACHE_INVALIDATION_AUTHORIZED | CACHE_INVALIDATION_DENIED
CACHE_INVALIDATION_PREVIEWED
CACHE_INVALIDATION_APPROVAL_REQUESTED
CACHE_INVALIDATION_APPROVED | APPROVAL_REJECTED
CACHE_INVALIDATION_EXECUTION_STARTED
CACHE_INVALIDATION_BATCH_STARTED
CACHE_INVALIDATION_BATCH_APPLIED | BATCH_FAILED | BATCH_UNKNOWN
CACHE_INVALIDATION_EXECUTION_PAUSED
CACHE_INVALIDATION_VERIFICATION_STARTED
CACHE_INVALIDATION_VERIFIED | PARTIAL | FAILED
CACHE_INVALIDATION_COMPLETED
CACHE_INVALIDATION_CANCELLED | EXPIRED
```

An operation need not emit every event, provided state transitions remain valid. Crucially, **denied attempts and break-glass activations must be audited too**, not only successful purges.

### Why Log Denials?

Repeated `purge-all` attempts or tenant-scope tampering despite denials can signal:

- Compromised credentials.
- Buggy UI target generation.
- Stale role assignments.
- Automated scripts probing key patterns.
- Misunderstood permission boundaries.

Auditing denials uncovers unauthorized probing and policy misconfigurations early.

## 33. Event Ordering and Clocks: Do Not Rely on Timestamps Alone

In distributed systems:

- Worker Pod A and API Pod B experience clock skew.
- Queues delay events.
- A batch retry can carry a later `recordedAt` than the actual execution outcome.
- Events can be delivered twice.
- Partial failures cause out-of-order audit arrival.

Enforce:

1. Monotonic operation sequence numbers or state versions inside the durable job store.
2. Stable `operationId`/`attemptId`/`batchId`.
3. UTC timestamps with declared precision.
4. Host clock synchronization with drift alerting.
5. Audit-sink ingestion timestamps to measure pipeline lag.
6. Trace/span IDs linking steps together.
7. Deterministic state-transition validation rejecting regressions like `COMPLETED → RUNNING` from delayed events.

**Timestamps are not distributed locks** and do not establish strict cross-node event order. For critical correctness, use versions, sequence numbers, and fencing.

## 34. Tamper-Resistant Audits: Append-Only, WORM, and Signatures

Operate audit stores under segregated duties:

- Workers have **append-only** rights; never update or delete past events.
- Cache operators never hold rights to delete audit records.
- Audit readers have read-only roles tied to explicit purpose.
- Retention locks forbid premature deletion where mandated.
- Consider immutable storage / object lock / WORM where infrastructure supports it.
- Keep audit backups and replication independent of Redis.
- Audit every access to and export from the audit store itself.

### Hash Chains: Improving Tamper Detection

Example:

\[
h_i = H(h_{i-1} \parallel \operatorname{canonical}(event_i))
\]

If a record mid-chain is modified or deleted, hash verification detects tampering. Keep limits in mind:

- Someone with write access over the entire chain can recompute hashes unless anchors exist.
- Periodically anchor digests externally or sign with independently held keys.
- Design canonical serialization and signing key rotation carefully.
- Chains do not survive total deletion of both store and anchors.
- Never advertise "tamper-proof" solely because SHA-256 is computed.

**Tamper-evident** means unauthorized modifications become detectable under a specific threat model, not impossible everywhere. Strict access controls, immutable backups, key separation, and monitoring remain the stronger foundation.

## 35. Secrets, PII, and Audit Data Minimization

Audit events themselves become sensitive stores if overloaded.

**Never write directly into logs/audits:**

- Redis/Cloud/CDN API credentials.
- Bearer access tokens, cookies, session IDs.
- Redis values holding profiles, orders, or private content.
- Emails, phone numbers, or raw profile data unless policy explicitly justifies need-to-know.
- Raw Redis keys embedding sensitive user IDs or tokens.
- Full admin API request/response bodies that might contain secrets.
- Exception messages holding password-bearing connection strings.
- Arbitrary unredacted free-text reasons containing PII.

**Emit instead:**

- Pseudonymous `principalRef`/`tenantRef` resolved via controlled mappings.
- Region identifiers, normalized actions, and scope counts.
- Canonicalized plan hashes/digests.
- Allowlisted reason codes and ticket references.
- Bounded error codes/categories rather than raw stack traces in audits.
- Separate access-controlled, redacted diagnostic logs.
- `operationId` allowing authorized investigators to inspect permitted context.

### Hashing Alone Does Not Always Protect Identity

Plain hashes of small-domain emails/IDs fall quickly to dictionary attacks. When correlation is needed, favor keyed pseudonymization/HMAC with independently managed keys and access-controlled mappings. Never confuse pseudonymization with absolute anonymization.

## 36. Retention, Audit Read Access, and Export Controls

A sound audit program defines:

- Retention periods matching organizational policy and legal obligations.
- Who may read records per incident, tenant, and environment.
- Who may export records and to which approved destinations.
- How personal data requests touching audit trails are handled under internal legal policy.
- Who approves cleanup once retention expires.
- Compliance holds overriding deletion where legally required.
- Access-log auditing on audit readers themselves.
- Independent retention on audit backups.

**Never prescribe a universal retention day count** without classification, legal review, and security/compliance sign-off. Tailor policies by data class and risk.

### Separation of Duties

`CacheOperator` may lack rights to read the entire audit log. `AuditReviewer` reads logs yet cannot delete caches. `AuditStorageAdmin` operates storage yet cannot modify events arbitrarily; monitor write/update/delete capabilities separately.

## 37. Three-Layer Reconciliation: Intent, Command Outcome, and User-Visible Correctness

A single invalidation run might:

1. Be properly approved.
2. Receive Redis confirmation deleting 18,000 keys.
3. Still leave stale entries in Caffeine L1 on some pods.
4. Still serve stale CDN edge responses.
5. Trigger a cache miss that reads a lagging DB replica and reloads stale revisions!

Audits must therefore distinguish:

| Verification layer | Suggested fields | What it proves |
| --- | --- | --- |
| Intent | `authorizedPlanDigest` | Exact authorized scope |
| Execution | `redisDeletedCount`, `l1AckCount`, `cdnJobId` | Commands accepted/applied per infra tier |
| Correctness | `minimumSourceRevisionObserved`, `staleRejectedCount` | Read paths actually meet freshness contract |
| Operational impact | `dbQpsDelta`, `apiP99Delta` | Downstream load impact |
| Security | `policyVersion`, `deniedCount`, `tenantScopeMatched` | No boundary violations |

**Define `COMPLETED` per operation contract.** For "delete one Redis key," Redis ack may satisfy command level; for "users must see the updated profile," multi-tier verification and source revision checks are required.

## 38. Cache Admin Metrics and Alerting

| Metric | Purpose |
| --- | --- |
| `cache_invalidation_requests_total{action,decision}` | Proposal rate and denial rate |
| `cache_invalidation_approval_latency_seconds` | Track approval SLAs |
| `cache_invalidation_jobs_inflight` | Worker concurrency/capacity |
| `cache_invalidation_batch_failures_total` | Partial batch failures |
| `cache_invalidation_affected_keys_total` | Actual blast radius |
| `cache_invalidation_duration_seconds` | End-to-end execution duration |
| `cache_invalidation_unknown_outcomes_total` | Cases needing reconciliation |
| `cache_invalidation_retries_total` | Retry pressure on APIs/Redis |
| `cache_invalidation_audit_write_failures_total` | Detect broken audit trails |
| `cache_invalidation_breakglass_total` | Alert on emergency access |
| `cache_invalidation_cross_scope_denied_total` | Spot permission probing or misconfigs |
| `cache_l1_l2_hit_ratio` | Monitor post-purge hit-rate drops |
| `source_db_qps / pool_wait / p99` | Watch for source overload |
| `cache_stale_revision_rejected_total` | Confirm version guards reject stale values |
| `cdn_purge_propagation_lag_seconds` | Edge propagation lag |
| `audit_ingestion_lag_seconds` | Delayed audit delivery |

These metric names are suggestions, not automatically emitted by Spring, Redis, or CDNs.

Alert urgently on: attempted purge-all, break-glass activation, massive invalidations, cross-tenant denials, audit sink outages, rising unknown outcomes, post-purge Redis/DB saturation, and policy/approval mismatches.

**Never label metrics with raw keys, emails, user IDs, or unbounded `operationId` values.** Keep `operationId` inside access-controlled structured logs and traces instead of high-cardinality metrics.

## 39. Distinguishing "Nothing to Delete" from "Not Permitted"

An exact-key invalidation may return:

```text
requestedKeyCount = 1
redisDeletedCount = 0
status = APPLIED_NO_MATCH
```

This is normal if the key already expired or another worker removed it first. **Never infer an authorization failure** from `DEL` returning 0.

Conversely:

```text
decision = DENY
reason = TENANT_OUT_OF_SCOPE
redisCommandAttempted = false
```

must be logged clearly without ever calling Redis.

Other explicit states include:

- `KEY_NOT_FOUND` (valid scope, absent key).
- `EXECUTION_FAILED` (Redis error).
- `UNKNOWN_OUTCOME` (timeout post-command).
- `PARTIAL_APPLIED`.
- `VERIFIED`.
- `CANCELLED_AFTER_PARTIAL`.
- `POLICY_REVOKED_DURING_EXECUTION`.

**Avoid returning HTTP `200` with `success=false` for everything** when callers need retry semantics or security monitors need clear status codes. Admin APIs can pair standard HTTP codes (`403`/`409`/`422`/`202`/`503`) with explicit state-machine fields in responses.

## 40. Traceability and Incident Correlation Across Redis, Spring, and CDN

Trace operations across:

```text
requestId -> operationId -> approvalId
          -> planDigest -> jobId
          -> attemptId -> batchId
          -> redisCommandTrace -> cdnJobId
          -> verificationProbeId -> finalAuditEventId
```

Expose only safely generated opaque IDs free of PII. For distributed tracing:

- Admin API spans record policy evaluations and normalized region scopes.
- Worker spans record batch/chunk counts and Redis latency/error classes.
- CDN adapters record provider request/job outcomes.
- L1 invalidation consumers record acks and applied generations.
- Verification spans record revision/scope guard outcomes.
- Audit ingestion spans surface log delays.

Keep raw Redis credentials, cached profile payloads, and arbitrary user-supplied reason text out of span attributes. **Trace IDs connect timelines; they never replace authorization audits or immutable retention.**

## 41. Spring Boot: Separating Controller, Policy, Planner, and Executor

Testable architecture:

```mermaid
flowchart LR
    U["Admin UI / authorized client"] --> C["Spring MVC Controller"]
    C --> P["Authorization policy"]
    P --> N["Normalized plan builder"]
    N --> J["Durable job + audit intent"]
    J --> W["Scoped executor"]
    W --> R["Redis / Caffeine / CDN adapters"]
    W --> A["Immutable audit sink"]
    W --> V["Verification + reconciliation"]
```

Controllers never invoke Redis `FLUSHDB` directly. They accept requests, extract Spring Security authenticated identities, construct plans, and persist intents.

### Controller Pseudocode with Clear Boundaries

```java
@RestController
@RequestMapping("/internal/cache-invalidations")
public class CacheInvalidationController {
    private final InvalidationRequestService requests;

    @PostMapping
    public ResponseEntity<OperationReceipt> submit(
            @AuthenticationPrincipal AuthenticatedOperator actor,
            @RequestBody InvalidationCommand input,
            @RequestHeader("Idempotency-Key") String requestId) {

        OperationReceipt receipt =
            requests.planAndSubmit(actor, input, requestId);

        return ResponseEntity.accepted().body(receipt);
    }
}
```

**This is a code skeleton**, not a standalone compilable class: `AuthenticatedOperator`, `InvalidationCommand`, `OperationReceipt`, and services are application-defined, requiring full validation, authentication config, and error mapping.

### Checks Belonging in Services, Not Annotations Alone

- Current entitlements by action, environment, and tenant.
- Region registry ownership.
- Plan canonicalization and digesting.
- Approval thresholds.
- Idempotency ownership.
- Durable audit intent persistence.
- Rate limits and size caps.
- Rejecting raw credentials or Redis scripts in request bodies.

Method annotations like `@PreAuthorize("hasAuthority('CACHE_INVALIDATE')")` add one layer, yet **cannot validate tenant, region, source revision, and approval rules completely on their own**.

## 42. Policy-as-Code: Authorizing Normalized Targets

Illustrative interface:

```java
public record NormalizedScope(
    String environment,
    String service,
    String region,
    String tenantRef,
    InvalidationMode mode,
    String planDigest
) {}

public record PolicyDecision(
    boolean allowed,
    String reasonCode,
    String policyVersion,
    boolean approvalRequired
) {}

public interface CacheOperationPolicy {
    PolicyDecision evaluate(
        AuthenticatedOperator actor,
        NormalizedScope scope,
        String ticketRef
    );
}
```

Following evaluation:

1. Denied → audit `AUTHORIZATION_DENIED` and create no execution job.
2. Allowed low risk → enqueue approved job per policy.
3. Allowed high risk → require independent second approver.
4. At execution start, **re-evaluate** actor and plan validity against live execution-time policy.
5. If access is revoked while `RUNNING`, enforce pause/stop semantics and audit.
6. If the policy engine or ticket/approval source is unreachable, fail closed rather than defaulting to `ALLOW`.

### Why Recheck at Execution Time?

An approved plan from yesterday may no longer be valid today:

- Operator switched teams.
- Tenant changed ownership.
- Region schema evolved.
- Redis endpoint/zone mappings changed.
- Approval expired.
- Estimated key count jumped from 1,000 to 50,000.
- Source DB headroom shrank critically.

**Approvals authorize a specific bounded plan conditionally**, never an unlimited pass into Redis.

## 43. Redis Worker: Safe Exact-Key Batch Pseudocode

Never let callers pass raw Redis commands. Workers consume normalized targets and invoke trusted key codecs.

```java
public final class ScopedInvalidationWorker {
    private final OperationPolicy policy;
    private final CacheKeyCodec keys;
    private final RedisInvalidationPort redis;
    private final OperationStore jobs;
    private final AuditAppender audit;
    private final SourceHealthGuard sourceGuard;

    public void execute(ApprovedOperation op) {
        policy.requireExecutableNow(op);
        jobs.markRunning(op.id());

        for (LogicalTarget target : op.targets()) {
            sourceGuard.requireWithinBudget(op);
            policy.requireTargetInScope(op, target);

            String redisKey = keys.encode(op.scope(), target);

            audit.appendAttemptStarted(
                op.id(), target.logicalReference());

            try {
                long deleted = redis.unlinkExactKey(redisKey);
                jobs.recordTargetOutcome(op.id(), target, deleted);
                audit.appendApplied(op.id(), target.logicalReference(),
                                    deleted);
            } catch (RedisTimeoutException timeout) {
                jobs.recordUnknownOutcome(op.id(), target);
                audit.appendUnknown(op.id(),
                    target.logicalReference(), "REDIS_TIMEOUT");
                // Retry/reconcile by operation ID and revision guards.
            }
        }
    }
}
```

This is **application pseudocode** whose interfaces and methods are unimplemented here; production code needs batching, leases, idempotency, partial-failure handling, deadlines, retries, and durable logging.

### Critical Implementation Details

- Never log raw `redisKey` if it carries PII.
- `unlinkExactKey` accepts only canonical exact keys computed inside the worker.
- Redis ACLs must deny `FLUSHDB`/`FLUSHALL` to this worker.
- Never assume a Redis timeout means the command failed to run.
- L1, CDN, and permission-revision invalidations belong to coordinated plans sharing the `operationId`.
- Handle audit-append failures fail-safely per policy; never swallow them silently.
- When keys appear between planning and execution, use revision/generation guards rather than `DEL` alone.
- Cap concurrency and source QPS when invalidating large target sets.

## 44. Broken Audit Sink: Never Silently Skip Auditing and Proceed

Suppose Redis is healthy while the audit DB or event transport is down. Organizations typically choose between two policies:

**Fail closed:** refuse new destructive deletions whenever durable audit intent cannot be persisted. Best for high-risk production/bulk admin actions.

**Durable local/independent spool:** when the audit service disconnects, persist intents/outcomes to an authenticated, integrity-checked, retention-governed durable queue and replay once recovered — valid only if the spool is truly independent and durable.

Container stdout logs are never durable guarantees: pod restarts, agent outages, or tight log retention wipe evidence.

### Limits of Fail-Closed

If an urgent privacy leak hits during an audit-storage outage, strict fail-closed could stall mitigation. Define a **pre-approved break-glass audited fallback** beforehand: where evidence lands, who approves, scope caps, and log recovery procedures. Never assume "emergency" means abandoning audits entirely.

**Audit availability is control-plane availability**, requiring multi-zone durability matching the criticality of cache administration.

## 45. Caffeine L1, Redis L2, and CDN: "Deleting One Key" Needs Multi-Tier Confirmation

A public product might span:

```text
Pod A Caffeine L1: rev217
Pod B Caffeine L1: rev217
Redis L2: rev217
CDN: HTTP representation rev217
DB committed: rev218
```

If a worker deletes Redis `rev217`, Pods A and B can still serve `rev217` and even write it back to Redis on expiry/reloads. Purging the CDN before origins serve `rev218` causes the CDN to re-cache `rev217`.

### Sound Multi-Tier Sequence

1. Commit DB `rev218` alongside a durable event.
2. Update authoritative revision floor/generation for read paths.
3. Invalidate or version-switch Caffeine L1 across pods.
4. Invalidate Redis L2 per policy and version guards.
5. Verify origin read paths return `rev218`.
6. Purge affected CDN URLs/tags if needed.
7. Probe representative routes and edge PoPs for the right revision.
8. Record per-tier state and declare completion per SLO.

This is a **logical sequence**, not a distributed transaction. Where strong guarantees apply, add barrier protocols or source-authoritative reads while accounting for lag between DB commit and each tier.

**"Redis DEL acknowledged" proves Redis status only**, never verified end-to-end multi-tier invalidation.

## 46. Loader Completing After `DELETE`: Revision Fencing Required

A common race condition:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as DB source
    participant W as Invalidation worker
    participant R as Redis L2
    A->>DB: Load product rev217
    Note over A: Slow loader prior to cache publish
    W->>R: DEL key product:p17
    R-->>W: Deleted
    A->>R: SET product:p17 rev217 (late)
    Note over R: Old value reloaded
```

Even with proper permissions and a successful Redis `DEL`, stale values can return.

### Safeguards

- Monotonic source revisions or generation/epoch markers.
- Cache envelopes carrying `sourceRevision`, `schemaVersion`, tenant, and scope.
- Conditional publication rejecting writes with lower revisions.
- Independent tombstones/revision floors when an entity was deleted outright.
- Read paths rejecting cached values below the required revision.
- Idempotent invalidation events handling out-of-order updates.
- Audit entries capturing both `expectedRevision` and `observedRevision` during verification.

**Purges create no atomic fence.** Operational safety depends on application correctness protocols, not just deleting old entries rapidly.

## 47. Blast-Radius and Source-Load Calculation Example

Suppose:

- Traffic reaching CDN/HTTP origin equals 36,000 GET/s.
- Caffeine L1 + Redis L2 yield a 96% combined hit rate against the DB normally.
- A broad invalidation drops effective hit rate to 45% for 25 seconds.
- Each DB read averages 3 ms of DB CPU in a simplified model.
- Safe DB read capacity for this flow is 2,500 reads/s.
- 12 Spring Boot pods serve fallbacks.

Normal source load:

\[
Q_{\mathrm{DB,normal}}=36.000(1-0{,}96)=1.440/s
\]

Post-purge:

\[
Q_{\mathrm{DB,postpurge}}=36.000(1-0{,}45)=19.800/s
\]

Load multiplier:

\[
\frac{19.800}{1.440}=13{,}75
\]

DB demand exceeds the 2,500/s limit by nearly 7.9x. Without source budgets, cache invalidation triggers an outage while attempting to fix one stale item.

### Safety Budget

Under a 2,500/s capacity ceiling:

\[
Q_{\mathrm{fallback,additional}}
\le 2.500-1.440=1.060/s
\]

That is the spare headroom above baseline. Divided evenly across 12 pods, each gets roughly 88 extra fallback reads/s/pod, though allocations must adapt dynamically as pod counts and workloads shift.

**These numbers are strictly illustrative**, omitting read coalescing, DB buffer caches, query variance, retries, and competing workloads. Broad purge approvals must use real telemetry and enforce overload stop conditions.

## 48. Observe Post-Deletion Impact, Not Just Command Metrics

For high-risk operations, compare:

- Cache hit ratios 5 minutes before and after.
- Redis command rate/latency, blocked clients, memory.
- Caffeine eviction/warmset sizes and count of pods confirming invalidation.
- DB QPS, connection pool wait, slow queries, CPU.
- HTTP p95/p99 and error rates.
- CDN HIT/MISS, `Age`, `ETag`, and revalidation rates if applicable.
- Source revision mismatches / stale responses served.
- Outbox backlog and retry counts.
- Audit completeness and unknown outcomes.
- Warm-up progress and lingering old-generation keys.

Completion audits may record relevant aggregate metrics for post-review without storing raw user data or unverified measurements.

### Should `COMPLETED` Wait for Metrics to Stabilize?

That depends on the operation contract. For an exact Redis `DEL`, command-level completion can sit alongside `VERIFICATION_PENDING`. When the target is "freshness restored without overload," completion requires revision probes and capacity verification. **Never overload one state to promise multiple incompatible guarantees.**

## 49. Deletion Permissions vs. Schema/TTL Modification Permissions

`DEL` is not the only risky operation:

- `EXPIRE key 1` turns long-lived caches into near-instant misses.
- `PERSIST key` retains PII or stale values far past retention limits.
- `SET key value` can poison payloads or regress source revisions.
- Switching namespace/version pointers orphans millions of warm keys at once.
- Changing CDN TTL/edge rules can make private HTTP responses share-cached.
- Altering Redis `maxmemory-policy` causes unexpected eviction storms.
- Enabling Redis `MONITOR` in production creates performance and privacy risk.

Entitlement models must therefore split **read, put, evict, namespace generation switch, TTL policy edit, CDN rule edit, and Redis infra admin**. Never lump everything under `CACHE_ADMIN` and audit only `DELETE` calls.

**Audit coverage must include every operation with deletion-equivalent blast radius**, including config edits that expire or orphan cached entries wholesale.

## 50. Cache Deletion Permission Test Matrix

Production invalidation subsystems need **negative security tests** far more than happy-path checks.

| Test | Setup | Expected outcome |
| --- | --- | --- |
| In-scope operator | Permitted exact key in `t42` | Allowed within cap |
| Cross-tenant operator | Permitted `t42`, requests `t77` | `DENY`; zero Redis commands run |
| Staging dev → prod | Token valid only for staging | `DENY`; never touches prod endpoint |
| Read-only service → delete | Redis credential `GET`-only | Blocked by Redis ACL; no admin fallback |
| Arbitrary pattern | Body supplies `*` or `prod:*` | Validation `DENY` |
| Arbitrary Redis host | Request targets host outside registry | Rejected / no connection |
| Unapproved region clear | Exact-key right only, requests region | `DENY` or approval required |
| Self-approval | Requester approves own high-risk job | `DENY` |
| Expired approval | Execute past approval TTL | `DENY`/`EXPIRED` |
| Plan digest mismatch | Approved target A, execute target B | `DENY`, reapproval required |
| Revoked operator | Approved earlier, role revoked | Execution recheck → `DENY`/`PAUSE` per policy |
| Break-glass activation | Emergency ID + scoped reason | Alert + immutable audit |
| Break-glass expiry | Credential past expiry | Execution blocked |
| Redis command timeout | Delete may have run | `UNKNOWN_OUTCOME`, reconciled |
| Duplicate operation | Re-send same idempotency key | No duplicate jobs spawned |
| Partial batch failure | Node 2/6 unreachable | `PARTIAL` with per-node details |
| Redis Cluster reshard | Slot migrates mid-run | Not marked verified if shard missed |
| Audit sink unavailable | Down prior to execution | Fail-closed or durable spool per policy |
| CDN purge accepted | Provider returns `202` | Does not claim global propagation |
| Caffeine pod offline | L1 consumer misses event | Catch-up / version guard catches it |
| Loader race | `DEL` then stale loader `PUT` | Stale revision never served |
| Broad purge load | 20k keys invalidated | DB/source budgets enforce caps |
| Negative cache | `404` cached prior to `CREATE` | `CREATE` invalidation matches scope |
| Tenant ID spoof | Caller forges tenant header | Rejected by trusted context/policy |
| Sensitive raw key | Key embeds email/token | Safe log redaction/preview |

**Minimum requirement for every denied test:** prove zero side effects hit Redis/CDN and confirm an **audit denial record** exists — never assert HTTP `403` alone.

## 51. Testing Audit Completeness and Non-Repudiation

Audit-specific test scenarios:

1. Request accepted and Redis deletion succeeds: logs full `INTENT`, `AUTHORIZED`, `STARTED`, `APPLIED`, `VERIFIED` chain.
2. Caller denied: records `DENIED` with decision reason and **never** logs `EXECUTION_STARTED`.
3. Worker crashes after external call: state stays `STARTED`/`UNKNOWN`, never auto-transitions to `COMPLETED`.
4. Job delivered twice: keeps same `operationId`, distinct `attemptId`s, valid transitions.
5. One Redis node times out: records `PARTIAL`/`UNKNOWN`, never claims 100% affected count.
6. Actor role revoked: execution-time policy recheck is logged.
7. Approval expires: never executes and logs `EXPIRED`.
8. Audit append fails: worker never silently deletes (absent a defined durable fallback).
9. Unauthorized audit reader: access blocked and audit-access attempt logged.
10. Cache operator lacks audit-delete permission: attempting to edit/delete records fails.
11. Logs/metrics omit raw Redis credentials, bearer tokens, emails, and phone numbers.
12. Clock skew: monotonic state versions/sequences still reconstruct true order.
13. Retention/backup restore: confirms audit records remain intact under policy controls.
14. Hash chain/signatures if used: altering one record triggers verification failure per threat model.
15. Deleted/edited ticket record: audit retains original ticket reference and plan digest.

### Test Beyond Console Logs

Tests should query the **real audit sink** (or a contract-faithful test double) and assert structured event chains. Console output aids debugging; it never replaces durable, protected database/object-store evidence.

## 52. Case Study: Support Wipes Across Tenants by Mistake

Hypothetical context:

- SaaS serves 300 tenants.
- Each tenant holds ~40,000 cached product summaries.
- Support agent for `t42` spots stale product `p17`.
- A shared Redis namespace holds multiple tenants.
- Support has UI permission to "refresh product in own tenant."
- Initially, the admin API accepted `pattern="product:*"` straight from input.

### Flawed Design

```text
Agent enters p17
UI turns it into pattern product:*
Worker SCANs pattern on prod Redis
Worker UNLINKs 12,000,000 keys
SaaS-wide cache hit rate plummets
DB overloads
Audit records only "purge succeeded"
```

### Safer Redesign

1. Admin API accepts `tenant=t42`, `entity=p17`, `region=productSummary`.
2. Tenant `t42` is verified from entitlements, not input alone.
3. Server resolves exact key(s) and dependent projections from a trusted registry.
4. Preview displays affected detail entries and exact category tags.
5. Exact-entity capability suffices for support; region-wide rights are withheld.
6. Worker authenticates with namespace-limited credentials and per-job caps.
7. Audits record actor, ticket, plan digest, Redis affected counts, and CDN job IDs if any.
8. Verify source revisions and live read paths, not Redis ack alone.
9. Region-wide clears require a **separate plan and approval**.

**Takeaway:** fixing API shapes and credentials enforces far better protection than warning operators "be careful when typing `*`."

## 53. Case Study: Privacy Incident Requiring Multi-Tier Deletion

A misconfigured public profile endpoint caused the CDN to cache a representation containing private user fields.

### Separate Action Tracks

**Containment:**

- Bypass shared caching on the affected route immediately.
- Stop returning private fields to unauthorized viewers.
- Fix authorization/projections and cache key logic prior to refilling.
- Invalidate Redis/Caffeine projections holding tainted entries.
- Purge affected CDN URLs/tags/variants via provider APIs.
- Document that already-delivered browser/client copies cannot be pulled back via Redis `DEL`.

**Audit and Investigation:**

- Who discovered the incident and when.
- Which config/policy changes caused the leak.
- Which responder made decisions and which approvals/break-glass grants applied.
- Which CDN zones, Redis regions, and tenant scopes were purged.
- Whether provider jobs finished or remained partial.
- Request probes proving User B no longer receives private data.
- Audit records using safe references without duplicating leaked PII payloads.
- Privacy/security incident handling under organizational policy.

### Avoid Automatic "Purge All"

When only one route mis-cached data, wiping Redis for unrelated workloads sparks a secondary availability outage. Only in truly broad incidents should responders approve wide purges after quantifying blast radius and shielding sources.

**Purging is containment**, not certification that every private copy vanished from user devices, logs, or backups.

## 54. Case Study: Audit Records `COMPLETED` After Clearing Just One Shard

Context:

- Redis Cluster has 6 primaries.
- A region-clear request ran on a worker connected to 1 node.
- The worker finished `SCAN`/`UNLINK` on that node.
- The API returned `COMPLETED`, so the operator closed the incident.
- The remaining 5 primaries still held 5/6 of the keys.
- Requests kept hitting stale entries.

### Root Causes

- Plan scope covered the entire cluster region, whereas executor scope covered one node.
- Audit schema had only `success=true`.
- Zero per-node progress or verification was recorded.
- Missing cluster-aware key traversal or generation switch.

### Remediation

1. Build executors matching real cluster topology and key distribution.
2. Assign permissions and budgets explicitly across target shards.
3. Track per-node targets and attempt outcomes.
4. On shard failure: emit `PARTIAL` with reason and retry/resume.
5. Never mark `VERIFIED` until all plan criteria succeed.
6. For massive regions, favor generation switches over scans.
7. Test failover/reshards mid-execution.
8. Audit topology snapshots and final verification checks.

**Judge completion against the approved logical scope**, not by counting commands sent by one worker.

## 55. Runbook: Emergency Cache Deletion Procedure

### A. Identify and Bound Scope

1. Verify source DB committed the expected revision.
2. Classify the issue: stale data, privacy/permission, serializer schema, or infrastructure fault.
3. Enumerate tiers: Caffeine, Redis, CDN, browsers.
4. Trace region/tenant/entity dependencies.
5. Pick exact keys/tags/generations before considering region/global flushes.
6. Attach incident ticket and accountable owner.
7. Estimate post-purge hit-rate drop and source QPS load.

### B. Permissions and Approvals

1. Authenticate operator and re-verify live entitlements.
2. Run dry-run/impact preview.
3. Review warnings for wildcards, tenant overlap, and source overload.
4. Obtain second approval per risk class.
5. For break-glass, log activation, scope, and expiry; notify security.
6. Confirm plan digest matches what was approved.

### C. Execution

1. Persist durable audit intent before causing side effects.
2. Claim job with lease/idempotency controls.
3. Recheck execution-time policy and source health.
4. Execute batches within strict count, rate, and timeout caps.
5. Log per-batch starts, outcomes, and unknown states.
6. Halt immediately on quota breach or source overload.
7. Invalidate all relevant tiers per the correctness protocol.
8. Never retry infinitely and never self-escalate to purge-all.

### D. Verification

1. Collect Redis/Caffeine/CDN acknowledgements per scope.
2. Confirm source revision/permission guards protect refills.
3. Probe affected routes, tenants, and edge PoPs.
4. Confirm DB QPS, latency, and API error rates remain inside budgets.
5. Reconcile audit records against the incident ticket.
6. Keep `PARTIAL`/`UNKNOWN` open for follow-up; never fake `COMPLETED`.
7. Hold postmortem and update regression tests/controls.

**A reliable runbook addresses both why data went stale and who is authorized to fix it**, not merely which delete command to type.

## 56. Permissions and Audit Design Exercise

A SaaS platform operates:

- 20 Spring Boot pods with Caffeine L1.
- A shared Redis Cluster across 10 tenant partitions.
- A CDN in front of the public catalog.
- 40,000 GET/s total traffic.
- Healthy effective cache hit rate of 95% shielding the DB.
- Broad purges drop effective hit rate to 50%.
- Safe DB read capacity for this path is 3,000 reads/s.
- A support agent serves tenant `t42` only.
- An on-call engineer may propose production region-wide purges.
- A security responder holds audited break-glass permissions.
- Product `p17` committed revision 218, while one L1 pod still serves 217.
- The audit sink suffers a 30-second outage.
- A Redis worker sends an `UNLINK` batch and hits client timeout, unsure whether deletions ran.

### Questions

1. Should Support run `FLUSHDB` to fix `p17`?
2. Should admin APIs accept raw Redis keys/patterns or structured entity scopes?
3. Why is a generic `CacheOperator` role alone insufficient?
4. When is two-person approval needed?
5. Dry-run estimates 10,000 keys; execution sees 50,000 keys. What must happen?
6. Compute normal DB QPS under the model.
7. Compute expected DB QPS after broad purge if effective hit rate drops to 50%.
8. With a 3,000/s DB ceiling, is headroom sufficient?
9. On Redis `UNLINK` client timeout, what status should audits record?
10. Why doesn't retrying with the same operation ID yield "exactly-once"?
11. Is purging Redis key `rev217` enough to ensure origins return `rev218`?
12. CDN returns HTTP `202 Accepted` for a purge job: can we mark the operation globally verified?
13. Audit store outage occurs **prior to persisting intent**: what default behavior is safe?
14. Should an operator be able to edit/delete their own audit logs?
15. Which audit fields are essential to investigate an accidental cross-tenant wipe?
16. If an operator swaps `tenant=t42` to `tenant=t77` after approval, may the approval be reused?
17. Clearing Caffeine on one pod automatically invalidates the other 19 pods — true or false?
18. Which tests are mandatory before enabling self-service invalidation in production?

## 57. Exercise Answers and Explanations

**1. No.** Support is limited to exact entities within their assigned tenant, never flushing an entire Redis database. The blast radius vastly exceeds the goal.

**2. Structured scopes.** Servers select key codecs, endpoints, regions, tenants, and invalidation plans from trusted metadata.

**3. Generic roles lack context.** ABAC must constrain environment, action, tenant, region, data class, risk, and approvals.

**4. High-risk operations**, such as production region-wide or tenant-wide purges per organizational risk matrix. Requester and approver must be distinct; approval binds to plan digest and expiry.

**5. Stop, re-plan, and seek reapproval.** Never auto-expand quotas; record `PAUSED`/`PARTIAL` and completed key counts.

**6. Normal DB QPS:**

\[
Q_{\mathrm{DB,normal}}=40.000(1-0{,}95)=2.000/s
\]

**7. Post-purge DB QPS:**

\[
Q_{\mathrm{DB,purge}}=40.000(1-0{,}50)=20.000/s
\]

**8. No.** DB safe capacity is only 3,000/s; post-purge demand hits 20,000/s, exceeding capacity by nearly 6.7x. Apply targeted purges, batching, source budgets, load shedding, and controlled warm-up.

**9. `UNKNOWN_OUTCOME`.** Redis may have executed `UNLINK` before the client timed out. Reconcile and retry idempotently within plan quotas.

**10. Idempotency does not give exactly-once across Redis–DB–CDN.** It curtails duplicate effects, yet network timeouts and intermediate failures leave indeterminate states.

**11. Not sufficient.** Other pods retain `rev217` in L1 and stale loaders can re-populate Redis; enforce source revision floors/version guards, multi-tier invalidation, and read-path checks.

**12. No.** CDN `Accepted` never equals completed propagation or verified user-visible revisions.

**13. Fail closed** for new actions or route to a pre-approved durable audited fallback; never delete silently without records.

**14. No, per least privilege.** Cache operators must never edit or delete audits. Audit read rights remain role-scoped and monitored.

**15.** Human actor and worker identity, normalized target/environment/tenant, policy decision/version, approver, plan digest, reason/ticket, timestamps, operation/attempt/batch IDs, per-target outcomes, and verification evidence.

**16. No.** Changing scope changes the plan digest, voiding prior approval; authorize and approve a new plan.

**17. False.** Caffeine is process-local; explicit propagation, catch-up, or generation/version guards are required.

**18.** Cross-tenant denials, wildcard rejections, self-approval blocks, expired approvals, digest mismatches, audit sink failures, Redis timeout unknown states, partial cluster failures, loader races, CDN accepted-not-complete handling, source QPS caps, and log PII redaction.

## 58. Common Anti-Patterns

| Anti-pattern | Risk | Replacement |
| --- | --- | --- |
| Granting Redis `+@all` to cache workers | Permits `FLUSH`, `CONFIG`, `ACL`, and unintended commands | Minimal command/key-pattern ACLs |
| Operators given raw Redis admin passwords | Bypasses business policies and audit trails | Scoped admin APIs + worker identities |
| Hiding "Purge All" in UI while API permits it | Callers invoke API directly | Server-side policy enforcement |
| `CacheAdmin` allowed across all tenants | Cross-tenant blast radius | ABAC across tenant/environment/region |
| Callers submitting raw wildcard patterns | Over-deletion across scopes | Server-side key codecs and exact targets |
| Running `KEYS *` in production | Redis event-loop blocking and latency spikes | Targeted invalidation or bounded `SCAN` |
| Treating `SCAN` as an atomic snapshot | Preview mismatches execution | Hard caps, revalidation, generations |
| Assuming `UNLINK` stops avalanches | Miss storms still hammer DB | Source budgets and targeted plans |
| Flushing all of Redis to clear one region | Drops unrelated service caches | Region/generation invalidations |
| Previewing 10k keys then deleting 50k | Breaks approval boundaries | Stop and require reapproval |
| Self-approving production purge-all | Missing separation of duties | Two-person approval |
| Approvals not bound to plan digest | Approval reused for different scope | Immutable plans + expiry |
| Revoked operator's old job still runs | Ex-permissions still execute | Execution-time rechecks |
| Permanent unalerted break-glass | Special access abused silently | Scoped short TTL + audit + review |
| Storing audits inside the Redis cache being flushed | Evidence destroyed simultaneously | Independent durable audit store |
| Logging only successful deletions | Blind to probing and errors | Audit all attempts and denials |
| Recording only the worker service account | Hides human initiator | Human actor + workload identity |
| Logging plain `"cache cleared"` | Zero scope or outcome traceability | Structured events with `operationId` |
| Recording Redis timeouts as `APPLIED` | Unknown state misrepresented as complete | `UNKNOWN_OUTCOME` and reconciliation |
| Treating CDN `202` as `VERIFIED` | Edges may still serve stale copies | Provider status + live probes |
| Logging raw Redis values/keys/tokens | PII/secret leaks | Data minimization and redaction |
| Allowing operators to delete own audits | Covers tracks | Segregate append/read/admin roles |
| Calling hash chains "unforgeable" | Neglects key separation and anchors | Tamper-evident + immutable controls |
| Treating job cancellation as data restore | No transactional undo exists | Audit partial state + safe refill |
| Clearing Redis while ignoring Caffeine | L1 serves stale and refills L2 | Multi-tier revision guards |
| Purging CDN before origins serve fresh versions | CDN re-caches stale responses | Check origin readiness first |
| Stale loader `SET` overwriting `DEL` | Stale data resurrects | Fencing/generations |
| Restarting all pods during cache glitches | Wipes warm L1 and spikes DB load | Controlled degradation |
| Ignoring DB QPS post-purge | Invalidation triggers DB outage | Source budgets and alerts |
| Unthrottled bulk purge retries | Purge storms | Idempotent jobs + bounded retries |
| Mixing audit records with unretained debug logs | Investigation blind spots | Dedicated audit pipeline |
| Treating every key as disposable cache | Can wipe active security markers | Region/data-class risk taxonomy |

## 59. Acceptance Checklist for Cache Deletion Permissions and Audit Logs

### Identity and Permissions

- [ ] Both human actors and workload executors hold verified identities.
- [ ] APIs never trust client-supplied `role`, `tenant`, or `actorId`.
- [ ] Permissions enforce environment, service, region, action, tenant, and risk bounds.
- [ ] Default `DENY`; disallow actions outside explicit allowlists.
- [ ] Deletion rights never imply rights to read cached payloads.
- [ ] Workers lack Redis `FLUSHALL`/`FLUSHDB` except strictly governed break-glass paths.
- [ ] Redis ACLs/key patterns and CDN zone tokens are restricted per service.
- [ ] Production credentials and endpoints remain isolated from staging/dev.
- [ ] Role revocations and approval expiries block pending unexecuted jobs.
- [ ] Requesters cannot self-approve actions governed by two-person rules.
- [ ] Break-glass mandates MFA/step-up where appropriate, short expiry, alerts, and review.

### Planning and Execution

- [ ] Callers cannot supply raw Redis commands, arbitrary hosts, or unrestricted wildcards.
- [ ] Key codecs, tenant/region lookups, and CDN zone maps read solely from trusted registries.
- [ ] Normalized plan digests, versions, and expirations are enforced.
- [ ] Previews report size estimates, regions, source impact, and scan uncertainty.
- [ ] Previews omit cached payloads and PII.
- [ ] Hard limits cap max keys, batches, rates, deadlines, and stop conditions.
- [ ] Permissions, plans, and approvals recheck immediately before side effects.
- [ ] `SCAN` and Redis Cluster execution account for partials, duplicates, and topology shifts.
- [ ] `KEYS *` and purge-all are banned from routine operations.
- [ ] Jobs run idempotently using leases/fencing and per-batch checkpoints.
- [ ] Redis timeouts are never recorded falsely as definite success or no-op.
- [ ] Cancellations are never represented as transactional rollbacks.
- [ ] Source DBs have load budgets/bulkheads against cold caches.
- [ ] Redis read, write, and invalidation semantics are separated cleanly.

### Cross-Tier Correctness

- [ ] DB commits and invalidation/outbox ordering are clearly designed.
- [ ] Multi-pod Caffeine L1 caches receive invalidation/catch-up or enforce revision guards.
- [ ] Old-loader races against Redis are blocked via version floors/generations.
- [ ] CDN purges wait until origins serve the new revision.
- [ ] CDN provider `accepted` stays distinct from `propagated`/`verified`.
- [ ] Command-level vs end-to-end `COMPLETED` criteria are explicitly separated.
- [ ] Sensitive/permission caches cannot be carelessly evicted to escalate access.
- [ ] Negative `404`/`NOT_FOUND` caches handle `CREATE`/`RESTORE` invalidations properly.
- [ ] Old-generation TTLs/memory reclaim within capacity budgets.
- [ ] Cache invalidation is never equated with wiping PII from logs or backups.

### Auditing and Sensitive Data

- [ ] Durable audit intents persist before execution starts.
- [ ] Denied, approved, started, partial, unknown, and verified states are all audited.
- [ ] Records link `operationId`, `attemptId`, actor, executor, policy version, scope, and reason/ticket.
- [ ] Plan digests and approval links remain immutable against post-hoc edits.
- [ ] Events include `occurredAt`, `recordedAt`, monotonic sequence/version, and correlation IDs.
- [ ] Audit sinks never reside inside a flushable Redis instance.
- [ ] Audit writers lack update/delete permissions over historical records.
- [ ] Audit readers/exporters follow strict permissions and retention policies.
- [ ] Outage behavior when the audit sink fails is explicit — never silent skipping.
- [ ] Logs exclude tokens, cookies, passwords, raw cache values, and surplus PII.
- [ ] Schema versioning and tamper-evidence verification exist where warranted.
- [ ] Audit reads, exports, and break-glass sessions are monitored.
- [ ] Retention, backups, and compliance holds follow governing policies.

### Testing, Metrics, and Runbooks

- [ ] Tests confirm cross-tenant denials trigger zero Redis commands.
- [ ] Tests confirm wildcard/host/pattern injections fail validation.
- [ ] Tests cover self-approval, expired approvals, and plan digest mismatches.
- [ ] Tests confirm Redis ACLs block `FLUSHALL` and cross-prefix deletes.
- [ ] Tests cover Redis timeouts/unknown states, duplicate jobs, and partial shard failures.
- [ ] Tests cover audit sink outages, worker crashes, and out-of-order events.
- [ ] Tests reproduce old-loader resurrection and multi-JVM stale L1 reads.
- [ ] Tests verify CDN `accepted` without propagation does not pass global verification.
- [ ] Tests stress source QPS surges after broad invalidations.
- [ ] Metrics track operation counts, denials, partials, affected keys, DB QPS, and p99.
- [ ] Alerts watch production purge-alls, break-glass, audit failures, and anomalous volumes.
- [ ] Runbooks favor exact keys/tags alongside previews and rollback/containment plans.
- [ ] Post-incident reviews continuously tighten regression suites.
- [ ] STEP 4 only creates Knowledge content; never run live purge/flush commands against production infrastructure.

## 60. Conclusion

**Cache deletion permission is an operational privilege impacting availability, correctness, and data security.** Being able to execute `DEL`, `UNLINK`, Spring Cache invalidations, generation switches, or CDN purges must never grant blanket permission to wipe arbitrary caches; access must be tightly scoped by **environment, service, tenant, region, action, data classification, and blast radius**.

A secure `DATA_CACHING` architecture brings together **least privilege, RBAC/ABAC, scoped service credentials, dry-runs, two-person approvals where required, blast-radius budgets, controlled break-glass, durable jobs/outboxes, idempotency, and revision fencing**. Every operation must emit an **audit trail linking actor–executor–approval–plan–outcome**, stored independently with strict PII minimization; outcomes across Redis, Caffeine, and CDNs must be reconciled individually before declaring success.

The true goal is never "how many keys were deleted," but **restoring exact-scope freshness without breaching permissions, overloading the database, or losing evidence explaining every operational action**.
