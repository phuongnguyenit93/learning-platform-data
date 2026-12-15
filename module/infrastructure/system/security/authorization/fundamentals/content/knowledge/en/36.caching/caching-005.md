# Invalidate on Resource Change: Invalidating Authorization Decision Caches

## 1. The problem: access permissions can change even when the user does not change

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision is produced from **subject**, **action**, **resource**, and **context**. Permissions may rely on RBAC (roles), ABAC (attributes), per-object permissions, and tenant boundaries. To reduce policy engine calls or data queries, applications often cache `ALLOW`/`DENY` results or metadata used to compute permissions.

However, **a resource can change while the cache is still alive**. A document changes ownership, moves tenants legitimately through a controlled workflow, changes status from `DRAFT` to `CONFIDENTIAL`, or has its share list revoked. If a service continues taking a stale `ALLOW` from cache, it can permit unauthorized access. Therefore, **invalidation when a resource changes** is a security requirement of an authorization system, not just a performance optimization.

Example:

1. At 09:00, `user-A` owns document `doc-42`, belonging to `tenant-T`; policy allows `document:read`. The service caches `ALLOW` for 10 minutes.
2. At 09:02, the document owner changes to `user-B`; under current policy, `user-A` no longer has read permission.
3. At 09:03, `user-A` reads the document again. Using the `ALLOW` from 09:00 without checking the new resource version can leak data.

**Proper requirement:** every decision used after a change takes effect must evaluate against the new resource state at the consistency level committed by the system. For sensitive actions such as exporting data, approving payments, or moving tenants, prioritize guaranteeing permission revocation before serving subsequent operations.

## 2. Distinguishing what is being cached

Not every cache carries the same level of risk. Identify source data and all factors affecting the decision.

| Cache type | Example value | What must happen when the resource changes? |
|---|---|---|
| **Authorization decision cache** | `(user-A, document:read, doc-42) -> ALLOW` | Must not reuse decisions computed from the old resource state. |
| **Resource authorization metadata** | `owner_id`, `tenant_id`, `classification`, `status`, `acl_version` | Refresh metadata or use a version that is still valid. |
| **Effective permissions / ACL cache** | List of users/groups allowed to read `doc-42` | Update when sharing or permission inheritance changes. |
| **Resource response/data cache** | Document content or export artifact | Delete/update upon data changes **and** ensure permission checks before returning. |
| **Policy/role/subject cache** | Groups, roles, subject attributes, policy version | Needs its own refresh mechanism when permissions, groups, or policies change. |

Caching **permission decisions** differs from caching **business results**. Deleting a decision cache does not delete sensitive data already cached at a CDN, gateway, or application. Conversely, deleting a response cache does not fix an old `ALLOW` in a policy cache. Each layer must be managed along the same change chain.

## 3. Which changes invalidate an old decision?

Resource changes can directly or indirectly affect policies:

| Change | Example | Consequence for authorization cache |
|---|---|---|
| **Owner** | `owner_id: A -> B` | Revoke `ALLOW` based on old owner, potentially grant new permission to B. |
| **Tenant / organization** | Move `doc-42` from tenant T1 to T2 | Invalidate decisions in both old and new scopes; enforce cross-tenant checks. |
| **ACL / sharing** | Remove `user-A` from viewer list | All effective permissions based on old ACL must be re-evaluated. |
| **Business status** | `DRAFT -> APPROVED`, `PUBLIC -> PRIVATE` | Status-based ABAC rules may flip `ALLOW` to `DENY` or vice versa. |
| **Sensitivity classification** | `INTERNAL -> RESTRICTED` | Refresh decisions according to classification level and MFA/additional requirements. |
| **Parent/child relationship** | Move document to a folder with a different ACL | Inherited permissions change; handle affected descendant scopes. |
| **Deletion or deactivation** | Resource deleted/locked | Never serve old metadata records, `ALLOW`, or response caches for the object. |
| **Membership / group / policy change** | User leaves group, role revoked, new policy version | Even if the resource didn't change, decision cache can be wrong; invalidate by *subject* or *policy* accordingly. |

The last point highlights the limit of `resource_version` alone: an unchanged resource **does not guarantee** an authorization decision remains valid. Cache keys or version validation flows must cover **every policy dependency**: subject, role/group membership, resource, tenant, policy, and mutable context attributes.

## 4. Cache key and versioning design principles

A dangerous cache key is:

```text
authz:document:read:doc-42
```

That key omits subject and tenant. User B could reuse user A's result. Another key `authz:user-A:doc-42` still omits action, resource version, and policy-affecting variables.

A more complete model:

```text
authz:{schemaVersion}:{policyVersion}:{tenantId}:{subjectId}:{subjectEntitlementVersion}:{action}:{resourceType}:{resourceId}:{resourceAuthzVersion}:{contextFingerprint}
```

Where:

- `resourceAuthzVersion` increments when **any permission-affecting resource attribute** changes, such as owner, tenant, ACL, classification, status, or inheritance relationship.
- `subjectEntitlementVersion` increments when the subject's roles, group memberships, or direct permissions change. If policy also depends on tenant permissions, include the corresponding version.
- `policyVersion` represents the active rule version, preventing reuse of decisions from old policies.
- `contextFingerprint` is meaningful only if systematically built from **relevant context attributes**; e.g., MFA status may change between requests. Context that changes too rapidly should skip caching or use very short caching.

**Mandatory condition:** versions placed in the key must come from a source that is **sufficiently fresh and trustworthy**. If `resourceAuthzVersion` is itself read from a stale metadata cache, putting it in the key fails to fix the bug. When version freshness cannot be proven, check the authoritative source or avoid reusing `ALLOW` decisions.

With a **versioned key** design, old-version decisions are no longer accessed once the new version is confirmed. Old entries expire via TTL or are cleaned up asynchronously. This reduces the need for prefix-based deletions in Redis, which can be expensive and prone to missing keys.

## 5. Version- and event-driven invalidation flow

A practical strategy combines **versioning**, **domain events**, and a **transactional outbox**. The writer updates the resource and increments `authz_version` in the same database transaction; writes an outbox event in that transaction; a post-commit worker publishes the event so cache nodes proactively evict related entries.

```mermaid
sequenceDiagram
  participant W as Resource write service
  participant DB as Database + outbox
  participant P as Event publisher
  participant C as Cache subscribers
  participant R as Authorization PEP

  W->>DB: BEGIN; update owner / ACL / status
  W->>DB: Increment authz_version + write outbox event
  DB-->>W: COMMIT succeeds
  P->>DB: Read unpublished outbox
  P->>C: ResourceAuthorizationChanged(id, version)
  C->>C: Evict old entries / update version marker
  R->>DB: Fetch current authorization snapshot
  DB-->>R: new version + attributes
  R->>R: Use key with new version or re-evaluate
```

The event might look like:

```json
{
  "event_id": "9e62fc03-7465-4e6e-b5fa-e16f9a188c90",
  "type": "ResourceAuthorizationChanged",
  "occurred_at": "2026-11-28T10:45:12Z",
  "resource_type": "document",
  "resource_id": "doc-42",
  "previous_authz_version": 7,
  "authz_version": 8,
  "changed_fields": ["owner_id", "acl"],
  "tenant_scope": "tenant-T",
  "trace_id": "trace-a91f"
}
```

Events serve to **trigger refreshes or accelerate invalidation**, not necessarily as the final source of truth. In particular, an asynchronous queue can lag or deliver duplicates: if the model requires revocation immediately after commit, an added read-path version check or guaranteed synchronous mechanism is needed. If users are permitted to move resources across tenants, the event needs both old and new scopes per a dedicated design, avoiding leaving the old tenant's cache alive and reusable.

### Consistency boundaries must be explicitly defined

**Eventual consistency:** accepts a short window where cache nodes have not yet received the event. This can be a performance trade-off for low-sensitivity data, provided the maximum acceptable revocation lag is documented and measured. A 5-minute TTL **does not meet** near-immediate revocation requirements.

**Read-path version check:** reads snapshot/epoch from an authoritative source before using a cached decision. Upon seeing the new version, old keys immediately stop matching. This ensures updates are visible according to the read source's consistency, at the cost of an extra query or consistent lookup.

**Synchronous blocking/versioning mechanism:** for ultra-sensitive operations, synchronize version validation or query policies within the same transaction/instant of use. If consistency requirements cannot be met, skip caching for that operation.

`TTL` remains useful to bound lingering entries and act as a safety net; **TTL alone is not a guaranteed invalidation mechanism**.

## 6. Server-side version check implementation example

Assume an example policy: a document owner can read if the document belongs to the current tenant and has status `ACTIVE`. The example intentionally narrows to ownership to illustrate resource dependencies; if real policies include `admin` roles, groups, MFA, or sharing permissions, those must also enter evaluation and corresponding versions.

```ts
type ResourceSnapshot = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "ACTIVE" | "SUSPENDED";
  authzVersion: number;
};

type RequestPrincipal = {
  userId: string;        // server-authenticated
  activeTenantId: string; // server-verified tenant
};

type Decision = "ALLOW" | "DENY";

async function readDocument(
  principal: RequestPrincipal,
  documentId: string
) {
  // Read current snapshot from a source meeting required consistency.
  // Never trust client-sent ownerId / tenantId.
  const resource: ResourceSnapshot | null =
    await resourceRepository.readAuthorizationSnapshot(documentId);

  if (!resource) throw new NotFoundError();

  const policyVersion = "document-read-v3";
  const cacheKey = [
    "authz", "v1", policyVersion,
    principal.activeTenantId,
    principal.userId,
    "document:read", documentId,
    resource.authzVersion
  ].join(":");

  let decision: Decision | null = await decisionCache.get(cacheKey);
  if (decision === null) {
    decision =
      resource.tenantId === principal.activeTenantId &&
      resource.ownerId === principal.userId &&
      resource.status === "ACTIVE"
        ? "ALLOW"
        : "DENY";
    await decisionCache.put(cacheKey, decision, { ttlSeconds: 30 });
  }

  if (decision !== "ALLOW") throw new ForbiddenError();

  // Mandatory protection at data-use time: owner/tenant/status/version
  // may have changed after reading the snapshot (TOCTOU).
  const document = await documentRepository.readWithPredicates({
    id: documentId,
    tenantId: principal.activeTenantId,
    ownerId: principal.userId,
    status: "ACTIVE",
    authzVersion: resource.authzVersion
  });

  if (!document) throw new ForbiddenError();
  return document;
}
```

The `readWithPredicates` layer can be implemented using a query constraining all authorization conditions simultaneously:

```sql
SELECT id, title, body
FROM documents
WHERE id = :document_id
  AND tenant_id = :active_tenant_id
  AND owner_id = :user_id
  AND status = 'ACTIVE'
  AND authz_version = :checked_authz_version;
```

This illustrates a **second enforcement layer**: if ownership changed from A to B after cache returned `ALLOW` but before the query, the SQL returns no rows for A. If the policy has multiple permission branches, predicates or transactions must reflect **all actually granted branches**. Never simplify a complex policy into an inaccurate owner-only condition.

In the example, each request still reads a snapshot because the goal is guaranteeing no stale metadata is used. For high-throughput systems, a strongly consistent authorization epoch store can be used, provided update timing, cache partitions, replica lag, and store unavailability are carefully evaluated. Faster speed only matters if revocation guarantees hold.

### Resource update operation example

When changing a document owner, update metadata and increment the version **in the same transaction**, while writing an outbox record so instances learn of the change:

```sql
BEGIN;

UPDATE documents
SET owner_id = :new_owner_id,
    authz_version = authz_version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id;

-- Application must verify exact updated row count and obtain the new authz_version.
INSERT INTO outbox_events(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'ResourceAuthorizationChanged', :document_id, :event_json);

COMMIT;
```

`event_json` must contain the version retrieved from the update transaction; the producer must not guess it. The SQL illustrates the write flow and does not yet include permission check logic **for the ownership-change operation itself**. Every owner/ACL/tenant change must be authorized before updating and audited as required. If an update fails or rolls back, an event describing an unoccurred change must never be published.

## 7. Concurrency, delayed events, and multi-instance systems

In production, invalidation often does not happen exactly once and in order. Proactively handle the following scenarios.

### 7.1. Out-of-order events

A resource increments version `7 -> 8 -> 9`, yet a consumer may receive event version `9` before version `8`. If the consumer blindly stores `currentVersion = event.version`, the later-arriving event `8` will **downgrade the version** and may resurrect old caches. Use monotonic updates `max(storedVersion, event.version)` via atomic/compare-and-set operations, and remain accurate on duplicate events. Deleted records need a status/tombstone or higher version to avoid resurrecting deleted data.

### 7.2. Multi-level and multi-region caches

A system may have local in-memory caches per pod, shared Redis caches, policy engine caches, and gateway/CDN response caches. Clearing Redis **does not automatically clear** local caches. Maintain a clear map of cache layers holding relevant data/decisions, update signaling mechanisms to each layer, and fallbacks when a node loses connectivity.

### 7.3. Gap between commit and event

A transactional outbox prevents losing events if the app crashes between commit and publish, yet publisher/consumer latency still exists. If old decisions are only deleted when consumers receive events, a stale `ALLOW` can slip through during that lag. Sensitive systems must use an **authoritative version source on the read path**, predicates on data queries, or synchronous mechanisms with matching consistency.

### 7.4. Cache stampede and dependency failures

After invalidation, many requests re-evaluating policies simultaneously can cause overload. Single-flight, request coalescing, reasonable randomized TTLs, and load shedding can be used; however, never serve stale `ALLOW` to ride out a policy engine outage. For security requirements, snapshot/version retrieval failures need to **fail closed** or fall back to a reliable uncached check path. Separate system error codes from genuine `DENY` for observability.

### 7.5. ABA and overwriting updates

Ownership can change `A -> B -> A`. If a key only holds the value `owner_id=A`, the old entry still looks valid even though the resource underwent two updates and other ACLs/statuses may have changed. **Monotonically increasing versions** distinguish change history. With concurrent writers, use optimistic locking or version-conditioned transactions to avoid lost updates.

## 8. Invalidation scope: single key, subsets, and inheritance trees

Documents can inherit permissions from folders, projects, or organizations. When a folder's ACL changes, child documents are affected even if `document.authz_version` itself did not change. Several approaches exist:

1. **Dependency versions:** cache keys include `folder_acl_version`, `project_policy_version`, or `tenant_membership_version` from a trusted source. When an ancestor changes, any key depending on old versions is no longer looked up.
2. **Subset versioning:** increment effective versions of affected descendants via durable transactions/queues, with mechanisms blocking stale windows.
3. **Dependency-index invalidation:** store mappings `folder -> dependent cache keys` and emit delete events. Must handle partial failures, large key counts, and event propagation windows.
4. **Do not cache high-risk branches:** policies relying on many dynamic relationships or near-immediate revocation may be unsuitable for decision caching.

Avoid using `KEYS authz:*` to scan and delete across Redis on the request path. It is resource-intensive, risks impacting other tenants, and still misses in-memory caches. Namespaces, versioning, and explicit dependency tracking help bound scope.

## 9. Auditing and observing invalidation effectiveness

When a resource changes, record a **permission change audit event** containing actor, action, resource, before/after versions, relevant tenant/scope, change reason, and correlation ID; minimize sensitive data. Audit events serve investigation, while outbox events serve cache synchronization; the two may share metadata but have different purposes and retention periods.

Metrics worth tracking:

| Metric | Meaning |
|---|---|
| `authz_cache_hit_ratio` | Whether caching reduces load; break down by action/policy if needed. |
| `authz_invalidation_lag_ms` | Latency from commit to consumer applying invalidation. |
| `authz_stale_decision_detected` | Number of times version/predicate checks caught stale decisions. |
| `outbox_backlog`, `consumer_error_count` | Whether events have failed to reach all cache nodes. |
| `authz_policy_evaluation_error` | Rate of engine/metadata source errors after cache miss. |
| `authz_denied_after_change` | Denial rate after owner/ACL/tenant changes; used to investigate anomalies. |

Example of detecting access after ownership change: find `ResourceAuthorizationChanged(doc-42, version=8)`, determine commit timestamp, then find all authorization decisions/requests reading `doc-42` after that mark. Seeing an `ALLOW` decision based on version `7` executed after the change took effect indicates **stale authorization** requiring investigation; cross-check data read logs to determine whether an actual leak occurred.

## 10. Testing resource-change cases

Test **decision**, **HTTP response**, **data retrieval result**, and **invalidation event** together. Testing only cache miss/hit is insufficient to prove secure authorization.

| Scenario | Expectation |
|---|---|
| `ALLOW` cached, owner changes A to B | A is blocked once change takes effect per consistency SLA; B receives fresh evaluation. |
| ACL revokes user or group | Old permissions are not reused; ACL-dependent descendants also change. |
| Resource moves tenant T1 to T2 | T1 loses access; T2 accesses only per new policy; no cross-tenant cache leakage. |
| Status changes `ACTIVE -> SUSPENDED` | Decision based on old status is discarded; repository returns no data under invalid new status. |
| Resource deleted while cache holds `ALLOW` | Result is not found/forbidden; stale cached response is not returned. |
| Policy or subject role changes, resource unchanged | Cache refreshes via policy/entitlement version or is bypassed. |
| Events arrive out of order: version 9 then 8 | Consumer does not downgrade `currentVersion` to 8. |
| Publisher lags, one pod misses event | Security design preserves revocation guarantee; backlog/alert and catch-up exist. |
| Cache disconnects or policy engine fails | Does not use old `ALLOW` against policy; fails closed or takes safe uncached path. |
| Two concurrent requests: one changes owner, one reads | No data read under revoked permission after committed consistency point; test TOCTOU. |
| Resource changes A -> B -> A | Versioned key does not accidentally reuse the first snapshot. |

### Practice exercise: find flaws in a cache key

A service uses:

```ts
const key = `canRead:${userId}:${documentId}`;
const cached = await cache.get(key);
if (cached === true) return repository.getDocument(documentId);
```

During testing, read access was revoked when the document's `owner_id` changed, yet the old user could still fetch content for 5 minutes.

**Identify at least four issues** and how to fix them.

**Suggested answer:** the key lacks tenant, action, resource authorization version, and policy/entitlement versions (if policy depends on them); the decision is reused without checking fresh metadata; `repository.getDocument` does not enforce tenant/owner; relying purely on TTL leaves a stale `ALLOW` window. Increment `authz_version` in the same transaction when changing owner/ACL/status, emit outbox events, verify trusted versions before reading cached decisions, use predicate-protected queries at read time, and monitor invalidation lag. If sufficient freshness cannot be verified, do not cache `ALLOW` for sensitive flows.

## 11. Implementation checklist

1. **List dependencies:** every resource, subject, tenant, role, ACL, policy, and context field an authorization decision depends on.
2. **Versionize:** increment resource authorization version when permission-affecting attributes change; include dependent versions in cache keys and read them from appropriate sources.
3. **Synchronize events:** update data and outbox in a transaction; handle retries, delayed, duplicate, and out-of-order events.
4. **Consistency commitments:** define when revoked permissions take effect; if immediate, validate versions or enforce at the data access point.
5. **Defense in depth:** invalidation covers decision caches, metadata/ACL caches, and content caches; always enforce permissions on the server and in sensitive queries.
6. **Test and monitor:** test owner transfer, ACL, tenant, status, deletion, role/policy updates, and races; monitor lag, stale decisions, cache errors, and audit events.

**Invalidate on resource change** is essential to speed up permission checks while preserving security boundaries. An `ALLOW` decision may only be reused when all underlying data and versions remain valid; when that cannot be proven, the server must re-evaluate or deny the operation rather than relying on stale cache.
