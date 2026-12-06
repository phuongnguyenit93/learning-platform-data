# Deleting Cached Data on Permission Revocation or Personal Data Erasure

> **Chapter:** Security  
> **Module:** DATA_CACHING

A Spring Boot application uses **Caffeine L1** in each JVM and a shared **Redis L2** to cut query latency. When an employee's permission to view customer profiles is revoked, the API writes the new permissions to the database and calls `@CacheEvict`. However, deleting the Redis key **does not automatically remove copies in Caffeine on every pod**. Any pod that missed the invalidation message can still serve a stale `ALLOW` decision. For a **personal data erasure** request, even no longer returning the profile via the API does not prove cached bytes have vanished from Redis, local copies, CDNs, export files, backup snapshots, or derived aggregates containing identifying details.

Two very different failures can look like "forgot to clear the cache." **Permission revocation** requires the system to stop letting someone without current permissions use protected data. **Personal data erasure** requires locating and handling **all copies containing in-scope data** according to retention policies and applicable obligations; switching cache keys or returning 404 does not mean the data is gone. A safe solution must address both read-path controls and copy lifecycles.

The lesson **"Deleting Cached Data on Permission Revocation or Personal Data Erasure"** belongs to the **Security** chapter of the **DATA_CACHING** module. The module teaches cache design to reduce latency and data-source load while controlling **correctness, freshness, and capacity**; practicing cache keys, TTL, eviction, invalidation, stampede protection, and distributed caching; and applying **Caffeine, Redis, and Spring Cache** while measuring operational effectiveness. This lesson puts **authorization, privacy, and consistency** ahead of hit rate. The deletion workflow examples are architectural patterns and do not replace determining legal obligations, retention exceptions, or organizational policies for each data category.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authorization revocation** from **data erasure**, defining each request's separate completion criteria.
2. Map all places holding or serving copies: **browsers/CDNs, Spring responses, per-JVM Caffeine L1, Redis L2, derived caches, background jobs, and backups**.
3. Explain why `TTL`, `@CacheEvict`, Redis `DEL`/`UNLINK`, and namespace rotation **do not by themselves guarantee** permission revocation or deletion of every copy.
4. Design **fail-closed security boundaries** and trustworthy **permission version/epoch** checks before permitting reads.
5. Handle **DB commit → durable invalidation → consumer/reconciliation**, including crashes, event loss, subscriber reconnects, and races with stale loaders.
6. Design keys/metadata for tenants, data subjects, resources, permission scopes, source versions, and cache schemas without exposing unnecessary PII.
7. Locate cached values **derived** from data requiring deletion, not just a single direct key.
8. Define a verifiable data-erasure workflow covering retention limits, snapshot/replica/backup controls, and preventing repopulation of deleted data.
9. Practice with **Spring Security, Spring Cache, Caffeine, and Redis**, testing multi-process scenarios and revocation or erasure when caches are unavailable.

## 2. Two Security Events with Different Objectives

| Event | What Must Be Guaranteed | When Checked | Common Mistake |
| --- | --- | --- | --- |
| **Permission revocation**: admin removes user A's right to view profile B | Access attempts after the effective point must not continue receiving the profile without permissions | During authentication/authorization and before releasing data | Clearing only the profile cache while cached `ALLOW` decisions remain |
| **Personal data erasure** of subject B | Copies containing in-scope data are handled per policy/retention, and not recreated against the request | Across the entire lifecycle: ingest, compute, cache, export, backup, restore | Deleting Redis key `profile:B` while search results, CDN responses, and backups still hold B |

The two can intersect: if profile B is deleted, the API must stop returning B; if A is revoked, profile B may still legitimately exist for other authorized principals. **Never implement "permission revocation" by deleting the entire customer record** when only access rights should be narrowed.

### Define an Explicit Contract Before Writing Code

- **Effective revocation point:** after transaction commit, or after an approval workflow finishes?
- **In-flight requests:** may they finish if authorized pre-commit, or must they re-check before streaming files?
- **Which read paths need checks:** REST GET, GraphQL, WebSocket, SSE, exports, background jobs, API gateways, CDNs?
- **Erasure scope:** raw records, PII fields, cache keys, derived data, exports, snapshots, backups?
- **Retention exceptions:** is any data retained under separate obligations, needing isolation and restricted access?
- **Completion evidence:** who verifies, which scope was handled, and which systems remain under follow-up?

A promise of "immediate revocation" must be **defined in terms of operation ordering and observation points**, not merely a few-second TTL.

## 3. Layers That Can Actually Hold Copies

~~~mermaid
flowchart TB
    U[Browser / mobile client] --> CDN[CDN / reverse proxy HTTP cache]
    CDN --> API[Spring Security + API]
    API --> A[L1 Caffeine JVM A]
    API --> B[L1 Caffeine JVM B]
    A --> R[(Redis L2)]
    B --> R
    API --> DB[(Database authoritative)]
    DB --> O[Outbox / durable events]
    O --> C[Cache invalidation consumers]
    C --> A
    C --> B
    C --> R
    API --> Q[Derived search / reports / exports]
    R -. persistence or replication .-> BK[Snapshots / replicas / backups]
    CDN -. copies already sent .-> U
~~~

In practice, additional caches can sit at API gateways, report engines, analytics materializations, file previews, email template renderers, browser service workers, edge workers, and user devices. **Not every system has all these layers**; inventory your real architecture rather than treating the diagram as exhaustive.

### Three Questions for Each Tier

1. **Who can read the copy?** Identity, tenant, permissions, network ACLs, credentials.
2. **Who can delete or invalidate the entry?** A Redis `DEL` does not touch App B's heap.
3. **Can the copy reappear?** In-flight loaders, lagging replicas, backup restores, stale HTTP caches, or jobs running on pre-deletion data.

Do not limit investigation to Redis just because it is the easiest cache to inspect. Leaks can happen **before Redis** (browser/CDN) or **after Redis** (rendered exports/derived caches).

## 4. Permission Revocation and Data Erasure Are Two Separate Invariants

We can state them as:

**Access invariant** for a read path requiring strict revocation:

\[
\text{Serve}(u,r,t) \Rightarrow
\text{AuthorizedCurrent}(u,r,t)
\]

Here \(u\) is the principal, \(r\) is the resource, and \(t\) is the permission-check instant required by contract. Once a revocation takes effect, a cached value may be served only if the **current permission check** still passes. Data sitting in Caffeine/Redis is never proof of read permission.

**In-scope data erasure invariant:**

\[
\text{ErasureComplete}(s)
\Rightarrow
\text{NoApplicableCopyRemainsWithinDeclaredScope}(s)
\]

Where \(s\) is the data subject. This statement is meaningful only once **declared scope**, retention exceptions, backup expiration windows, participating systems, and verification criteria are defined. Deleting one key without knowing related derived data **is insufficient evidence**.

### A Core Distinction

Versions/epochs **block reuse** of old cached entries. Yet if the old entry's PII bytes still sit in Redis or snapshots, incrementing an epoch **does not complete erasure**. Conversely, deleting a cached value does not revoke user access across other paths still holding valid data.

## 5. Define Data and Sensitivity Before Caching

Build a data classification and policy table. Example:

| Cache Value | What Might It Contain? | Reference Policy | Reason |
| --- | --- | --- | --- |
| Public product catalog | Public data | Cache with TTL, revisions, CDN if appropriate | High benefit, low privacy risk |
| Personal profile | Name, contact details, address | Cache only when needed; private/short-lived/strict access | PII, erasure requirements |
| Permission decision `ALLOW/DENY` | Identity, resource, policy state | Revision/epoch, extreme caution with ALLOW | Revocation can lag |
| Tenant customer list | Multi-subject data | Dependencies/invalidation by tenant + membership | Deleting one person affects many pages |
| Search results with personal snippets | Name/email/summary | Permission scope, delete/refresh by subject | Derived PII |
| Access tokens, session secrets | Credentials/secrets | Avoid caching raw in business results; dedicated stateful design | Grants full access even if DTO is deleted |
| Downloadable reports | Exports containing many records | Check permissions on download, retention limits, delete artifacts | Not a single Redis key |
| Audit records retained per policy | Metadata possibly tied to a subject | Separate retention/permissions per policy | Neither deleted nor kept carelessly |

**Data minimization** shrinks what must be erased: cache only needed fields; never stuff full User entities (including email/address/tokens) into cache when an endpoint only needs a display name or an allowed feature flag.

## 6. Authorization Must Sit Cleanly Outside Cache Hits

A bug:

~~~java
@Cacheable(cacheNames = "customerProfiles", key = "#id")
public CustomerDto getCustomer(long id) {
    securityService.checkCanReadCurrentUser(id);
    return repository.loadCustomer(id);
}
~~~

With Spring Cache proxies, **a cache hit can skip the entire method body**, including `checkCanReadCurrentUser`. If the key is only `id`, another user can receive the value without permission checks.

### Separating Services

~~~text
Controller
  -> Authenticate principal
  -> Authorization gate: check current rights for resource
  -> Data read service: get protected DTO from cache
  -> Response shaping / security policy
~~~

Illustrative architecture:

~~~java
@Service
class CustomerFacade {
    private final CurrentAuthorizationGate auth;
    private final CachedCustomerReader reader;

    CustomerDto get(long customerId, PrincipalContext principal) {
        auth.requireRead(principal, customerId); // every request
        return reader.load(customerId);           // may cache hit
    }
}

@Service
class CachedCustomerReader {
    @Cacheable(cacheNames = "customerProfiles", key = "#customerId")
    public CustomerDto load(long customerId) {
        return repository.loadCustomer(customerId);
    }
}
~~~

This is **illustrative code** needing constructors, dependencies, and imports, not a standalone compiling class. `CurrentAuthorizationGate` must enforce a consistency contract compatible with revocation; if the gate itself reads stale cached `ALLOW`, separating beans only fixes proxy bypass, **not permission freshness**.

### Two Places to Check Permissions

1. **Before data retrieval:** prevent unauthorized callers from receiving cached objects.
2. **Before sensitive actions or starting long transfers:** depending on assurance level, re-check because permissions can change mid-processing. Do not claim per-byte re-checks are feasible; define explicit semantics for in-flight requests, streaming, downloads, and long-lived channels.

## 7. Why TTL Does Not Replace Revocation

~~~text
10:00:00 Permission cache (user-A, file-42) = ALLOW, TTL 10 minutes.
10:00:10 Admin COMMITs revocation of A.
10:00:11 App B still holds ALLOW in Caffeine L1.
10:05:00 B still returns ALLOW without epoch/recheck/invalidation.
10:10:00 Entry finally expires.
~~~

A 10-minute TTL creates a **very wide unauthorized window**. Shrinking TTL to 5 seconds reduces exposure **without guaranteeing "no ALLOW after commit"**, and under high load increases DB/authorization QPS.

### Distinguish Freshness from Permission Safety

- **Profile freshness:** did the profile's address change?
- **Permission freshness:** is the principal still allowed to view the profile?
- **Object integrity:** do the data bytes actually belong to the expected resource/tenant?

A brand-new profile DTO v19 can still be served **wrongly** if the user was revoked and the app skipped permission checks. Thus value invalidation and permission-decision invalidation need separate policies.

## 8. Key Scoping: Avoid Sharing Values Across Users and Tenants

Cache keys must reflect semantic and security boundaries:

~~~text
profile:v3:{tenant}:{resourceId}:{representationVersion}
permission:v2:{tenant}:{principal}:{resource}:{policyEpoch}
report:v5:{tenant}:{queryDigest}:{sourceGeneration}
~~~

These strings illustrate structure only; **putting PII or raw tokens in Redis keys is not recommended**. Production keys should use opaque internal IDs, structured encoding, or HMAC digests when the threat model demands hiding identities.

### Warning Table

| Key Design | Problem |
| --- | --- |
| `profile:42` | Collides across tenants when IDs overlap unless namespace is isolated |
| `profile:{tenant}:42` | Better scope, yet does not verify per-user permissions |
| `allow:{user}:{resource}` | Insufficient if policy/role/group/version changes |
| `allow:{user}:{resource}:{epoch}` | Better if epoch is resolved reliably without staleness |
| `report:{queryHash}` | Can mix tenant/permission/query snapshots |
| `SHA256(email)` | Unkeyed hash; common emails can be guessed |

Never broaden a cache key to optimize hit rates at the expense of tenant isolation. Likewise, **per-user keys do not replace authorization** if a user is revoked between two reads.

## 9. Caching Permission Decisions: The Biggest Risk Is Stale ALLOW

Suppose a cache holds:

~~~text
authz:tenantA:user7:document42 = ALLOW
~~~

Once an admin revokes access, returning `ALLOW` from a stale cache **is an access-control vulnerability**. Evicting only `document42` in Redis does not fix it while the decision cache still holds `ALLOW`.

| Result | Condition for Reuse | On Cache/Origin Error |
| --- | --- | --- |
| `ALLOW` | Only while valid against contract policy/epoch and source version | Never default to ALLOW |
| `DENY` | May be cached within limits per policy | Never mistake permission lookup errors for verified DENY |
| `UNKNOWN` | Permissions unverified | Never return protected values |
| `ERROR/TIMEOUT` | No proof of permission | Fail closed or return transient error per contract |

**Fail closed** means refusing to grant permissions when unable to verify—**not always HTTP 403**. During a permission outage, `503` may represent "unable to verify" more accurately.

### JWTs, Sessions, and Revoked Rights

A JWT carrying role/scope claims may have been issued before revocation. If a resource server trusts non-expired tokens without checking revocation/epochs, old permissions persist until token expiry. Deleting a Redis permission cache **does not erase signed claims**. Strong revocation requires appropriate token lifecycles/session revocation, trusted policy version checks, and resource authorization.

## 10. Security Epochs / Permission Versions Block Stale ALLOW

A system can assign a **monotonic authorization epoch** per principal or resource policy:

~~~text
tenantA:user7 permissionEpoch = 41

Cached decision:
  principal=user7, resource=document42
  decision=ALLOW, permissionEpoch=41
  policyVersion=rules-v6

Admin revokes -> DB COMMIT permissionEpoch=42.
~~~

A request requiring current policy must:

1. Verify principal, tenant/resource, and **trusted current epoch**.
2. Reuse a cached decision only if its epoch/policy version meets the accepted threshold.
3. When unable to fetch a trusted epoch while the contract demands current rights, **never return stale ALLOW**; query the authority or fail closed.
4. Check permissions even when the profile DTO HITs Caffeine or Redis.

### An Epoch Is Not Trustworthy Just Because It Increments

~~~text
DB current epoch = 42.
App B local cached epoch = 41.
App B cached ALLOW epoch = 41.
App B compares 41 == 41 and allows access.
~~~

**Comparing two stale values can still match.** The epoch resolver must observe commits per contract: authoritative reads, a consistency-guaranteed version service, or fencing/invalidation protocols strong enough before requests proceed.

If the epoch lives in **the same Redis data cache that gets wiped**, a `GET epoch` miss must never mean "epoch=0, not revoked." Lost security metadata requires safe handling.

### Choosing Epoch Scope

- **Per-principal epoch:** changing a user's role/group affects many decisions.
- **Per-resource ACL revision:** resource permissions change, affecting many principals.
- **Per-tenant policy generation:** simple broad invalidation, though risks cold storms.
- **Group membership epoch:** needed when permissions derive from groups; bumping only user epochs can miss group changes.

Epoch design must cover **every input influencing permission decisions**, leaving no policy backdoors.

## 11. "No Access After Commit" Must Be Precisely Defined

~~~text
T1 Request R begins, policy is ALLOW.
T2 R passes the authorization gate.
T3 Admin COMMITs revocation.
T4 R begins sending the response body.
~~~

If the contract permits requests already authorized pre-commit to finish, R is valid. If it mandates **zero protected bytes emitted after commit**, an entry-gate check is not enough: you need synchronization/re-checks before publishing, especially for streams and file downloads. That is a strong goal requiring clear effective points and feasibility costing.

### TOCTOU and Long-Lived Workflows

- Background export enqueued before revocation, downloaded after → **re-check at download time**.
- WebSocket/SSE staying open after revocation → policy reauthorization/session termination required.
- Preview rendered before revocation and stored in CDN → verify rights on serve or never store private artifacts on shared edges.
- Security transactions must enforce invariants at transaction boundaries, not just at request entry.

Never assume asynchronous invalidation events automatically give linearizable guarantees. Read paths need sufficiently strong authority checks or protocols blocking stale cached ALLOW when instant effect is required.

## 12. Permission Revocation Flow: Commit, Invalidate, Reconcile

~~~mermaid
sequenceDiagram
    participant Admin as Admin / API
    participant Auth as Authorization service
    participant DB as DB transaction
    participant Out as Transactional outbox
    participant Relay as Durable relay
    participant R as Redis L2
    participant A as JVM A Caffeine
    participant B as JVM B Caffeine
    Admin->>Auth: Revoke user7 on document42
    Auth->>DB: UPDATE ACL + increment epoch
    Auth->>Out: INSERT revocation event in same TX
    DB-->>Auth: COMMIT
    Auth-->>Admin: committed epoch 42
    Out->>Relay: Deliver event at least once
    Relay->>R: Evict affected decision/object keys
    Relay-->>A: Invalidate epoch/version
    Relay-->>B: Invalidate epoch/version
    Note over A,B: Reads need authoritative gate
~~~

After commit, the outbox retains a **durable record** for message delivery. Consumers may receive late or duplicate events, so they must be idempotent, version-aware, and equipped with reconciliation. If the relay emits only non-durable Pub/Sub, an offline App B drops events; use checkpoints/event logs or appropriate reconciliation paths.

### Limits

During the window before events reach JVM B, cached ALLOW can persist:

- Eventual revocation within a defined window → events + bounded TTL can suffice.
- Strong-effect revocation → requests must still verify current auth version/origin or use blocking/fencing protocols.
- Multi-region replicas with lag → reading epochs from lagging replicas does not prove commits were observed.

**Persisting an event reliably does not mean every cache applies it at commit time.**

## 13. Transactional Outbox and Out-of-Order Events

Illustrative outbox table:

~~~sql
CREATE TABLE authorization_outbox (
    id               UUID PRIMARY KEY,
    tenant_id        VARCHAR(120) NOT NULL,
    aggregate_kind   VARCHAR(60) NOT NULL,
    aggregate_id     VARCHAR(150) NOT NULL,
    auth_epoch       BIGINT NOT NULL,
    event_type       VARCHAR(80) NOT NULL,
    occurred_at      TIMESTAMP WITH TIME ZONE NOT NULL,
    delivered_at     TIMESTAMP WITH TIME ZONE NULL
);
~~~

Within the same transaction as the ACL change:

~~~text
BEGIN
  verify admin may revoke
  UPDATE acl ...;
  UPDATE auth_version SET epoch = epoch + 1 ...;
  INSERT authorization_outbox(event metadata, new epoch);
COMMIT
~~~

Consumers are usually designed for **at-least-once delivery**: v42 may repeat. If v43 arrives followed by v42, never **downgrade the local epoch from 43 back to 42**. Update generations via monotonic `max` or compare-and-increase; keep invalidations idempotent and never create ALLOW from stale events.

### No Default ACID Transaction Between DB and Redis

"Commit DB then DEL Redis" has a crash window. "DEL Redis before commit" lets a concurrent loader read v41 from DB and repopulate the old value. Outbox solves **notification durability**; read paths still need **version gates**, and cache writes need **publication fencing**.

### Events Should Carry Minimal Data

~~~json
{
  "eventId": "event-opaque-427",
  "tenantRef": "tenant-opaque-a",
  "scopeKind": "RESOURCE_ACL",
  "resourceRef": "document-opaque-42",
  "authEpoch": 42,
  "eventKind": "ACCESS_REVOKED",
  "schemaVersion": 2
}
~~~

Never place emails, phone numbers, full profiles, or raw access tokens into messages when consumers only need opaque references and epochs. Event logs themselves require retention policies.

## 14. Per-JVM Caffeine L1: Deleting Redis Does Not Touch Heaps

~~~text
JVM A: permission(user7, doc42)=ALLOW, epoch 41.
JVM B: permission(user7, doc42)=ALLOW, epoch 41.
Redis: same decision=ALLOW, epoch 41.

Admin COMMITs revoke epoch 42.
Redis DEL decision key succeeds.
JVM A receives evict event, drops local ALLOW.
JVM B disconnected, still holds local ALLOW.
~~~

`@CacheEvict` on App A does not clear App B's `Cache` object. You need:

- Events delivered to local holders via durable messaging/consumers/reconciliation.
- Local epoch/watermark to reject stale ALLOW.
- Reconciliation upon subscriber reconnect or service restart.
- Bounded local TTL solely as a **guardrail for eventual policies**; never a substitute for origin gates when immediate revocation is needed.

### Evict Using the Exact Key Schema

If the read key is `tenantA:document:42:role:viewer` while eviction uses `document:42`, even an event reaching the right pod fails to remove the entry. Tests must verify **cache name, tenant, key schema, resource scope, serializer, and version** match across read, put, and evict.

### Should You Clear All of L1?

`cache.invalidateAll()` drops all old entries in that local cache region, yet risks a **cache stampede** when many JVMs go cold simultaneously. For critical security vulnerabilities, broad clearing may be appropriate; still enforce rate/concurrency budgets to protect the origin. With a reliable dependency index, targeted invalidation reduces load.

## 15. Redis L2: Deleting a Logical Key Does Not Delete the Whole Ecosystem

~~~redis
DEL cache:profile:opaque42
UNLINK cache:profile:opaque42
TTL cache:profile:opaque42
~~~

- `DEL` removes the key from the keyspace and reclaims memory per Redis behavior.
- `UNLINK` unlinks the key immediately and frees memory asynchronously; useful for large values.
- `TTL` reports remaining lifetime on one key; **it does not prove all PII copies are gone**.

Redis `DEL`/`UNLINK` operates on **a specific key/instance/shard**. It does not touch copies already sent to browsers, Caffeine in other JVMs, persisted replicas/backups, or derived values under other keys. Redis persistence/replication/eviction/restore must be part of your data-handling plan.

### Redis Cluster

Every key maps to a hash slot. If reverse indexes and data keys must update **atomically in a script/transaction**, they must obey Redis Cluster's **same-hash-slot** constraint. Never deploy standalone multi-key atomic assumptions straight to Cluster production. Multi-key cleanup needs batching, retries, deadlines, and per-shard result tracking.

### Never Use `KEYS *` as a Production PII Deletion Strategy

`KEYS` or unbounded scans cause severe latency pressure; substring matching is not dependency mapping. `SCAN` pages incrementally to limit blocking, **yet does not provide a consistent snapshot** and can duplicate or miss keys as the keyspace mutates; it requires idempotency and reconciliation. **Prefer an explicit index/manifest of dependent keys designed upfront.**

## 16. Rotating Namespaces Is Not Deleting Data

~~~text
Old: cache:profile:v2:user42 = PII bytes.
New: cache:profile:v3:user42 = new schema.
~~~

The new app stops reading v2 keys, **yet v2 can persist** until TTL/eviction or inside persistence/backups. This is **logical invalidation**, not data erasure. Tracked namespace retirement/cleanup is required if deletion policies cover old copies; never report erasure complete merely because the app no longer references v2.

### Permission Epochs in Keys

~~~text
allow:user7:doc42:epoch41
allow:user7:doc42:epoch42
~~~

The new epoch avoids reading stale `ALLOW` **if the current epoch resolver works**, yet the old key may still hold sensitive identities/metadata. If erasure includes decision caches, handle old keys too rather than waiting on namespace turnover.

## 17. The Personal Data Erasure Problem: Finding Everywhere a Subject Appears

A subject `person-opaque-42` can appear inside values under:

~~~text
profile:{subject}
contacts:{tenant}:{subject}
search:{tenant}:{queryDigest}:{page}
recent-activity:{tenant}:{viewer}
recommendations:{tenant}:{viewer}
report:{tenant}:{reportId}
export:{tenant}:{artifactId}
thumbnail:{mediaId}
permission:{viewer}:{resource}
~~~

Not only keys containing `subject` hold that subject's data. A cached search page may embed names/emails in its JSON while its key is `search:tenantA:queryHash:page1`. Recommendations or reports aggregated from personal data must be evaluated for **whether derived data still identifies the subject** and what deletion scope applies.

### Copy Inventory Table

| Item | Metadata Needed | Handling Strategy |
| --- | --- | --- |
| Direct profile cache | Subject ID, tenant, key schema, owner | Targeted invalidation/erasure |
| Query/search results | Query generation, membership/dependencies | Group invalidation or regenerate from deleted source |
| Reports/analytics caches | Dataset snapshots, contributors, retention | Recompute/erase/anonymize per policy |
| Caffeine L1 | JVMs/regions, cache names, local generations | Broadcast + reconciliation/fencing |
| Redis L2 | Keys/indexes/namespaces/shards | Targeted delete + retries + verification |
| HTTP/CDN caches | URLs, auth scopes, browser/private rules | Edge purge, short/`no-store`; client copies have control limits |
| Exports/file previews | Artifact IDs, object store, download URLs | Revoke access + tracked artifact deletion |
| Logs/traces/debug dumps | Field names, retention, access controls | Minimization/redaction/retention workflows |
| Replicas/snapshots/backups | Persistence types, expiry/restore procedures | Isolation, expiry/crypto-erasure where feasible, restore reconciliation |
| Downstream consumers | System owners, contractual scope | Erasure events/acknowledgements per process |

You cannot prove completeness with a single `SCAN profile:*`. You need **data lineage and dependency mapping** from computation/copying/egress onward.

## 18. Designing a Dependency Index for Per-Subject Deletion

A system tracks minimal metadata for cached entries:

~~~text
subject-cache-index:
  subject opaque-42 ->
    [profile-key-v3,
     search-group-catalog-tenantA-v8,
     report-artifact-opaque99]
~~~

This is a **logical model**, not a mandate to keep every mapping inside Redis. Use a metadata store whose durability matches erasure requirements; if the sole index lives in Redis and Redis is flushed, the system loses its list of copies needing cleanup.

### Reverse Indexes Have Their Own Lifecycles

- The index holds subject references, which may themselves be personal/pseudonymized data with retention limits.
- When cache puts and index updates are non-atomic, **orphaned cache values** can miss the index.
- When keys expire/evict, the index retains stale references; cleanup should be idempotent.
- Query membership shifts on INSERT/DELETE: recording only **records already in the result** may miss groups/queries needing invalidation.
- One entry can depend on multiple subjects; deleting per subject may require **invalidating and recomputing the whole entry** rather than patching partial JSON.

### Three Ways to Find Dependents

1. **Deterministic key derivation:** derive direct keys directly from subject + namespace.
2. **Dependency manifest/reverse index:** cache admission records key + contributing subjects/groups.
3. **Group/generation invalidation:** for resources lacking per-subject direct keys, bump query generation to mark all old-group results invalid; still clean up old bytes if erasure demands.

Many organizations combine all three. Merely bumping a group generation without deleting old bytes **is not** complete erasure.

## 19. Lifecycle of a Controlled Erasure Request

~~~mermaid
flowchart TD
    A[Receive request + verify scope/identity] --> B[Assess retention exceptions and legal holds]
    B --> C[Mark subject state DELETION_PENDING with generation]
    C --> D[Block new exposure and cache repopulation]
    D --> E[Commit authoritative delete or permitted transformation]
    E --> F[Durable erasure events to dependent systems]
    F --> G[Evict local, Redis, CDN, derived artifacts]
    G --> H[Verify acknowledgements, residual copies, restore controls]
    H --> I{All declared requirements met?}
    I -->|No| J[Retry/escalate with bounded workflow]
    J --> H
    I -->|Yes| K[Record minimal completion evidence]
~~~

Typical workflow states:

~~~text
REQUESTED -> VALIDATING -> RESTRICTED/PENDING
          -> DELETING -> VERIFYING
          -> COMPLETED / EXCEPTION / NEEDS_MANUAL_REVIEW
~~~

Not every data category can be physically deleted immediately; mandatory retention, retention windows, or third-party transfers may apply. Workflows must reflect **actual scope and exceptions**, never claiming "everything permanently deleted" merely because a Redis job finished.

### Critical Protection Point

Once a valid request enters `RESTRICTED/PENDING`, active paths may need to **block new disclosures** before background deletion completes. This state needs trustworthy authority; never place it solely in a stale local Caffeine entry or flushable Redis data cache.

## 20. Prevent Repopulating Pending-Deletion Data: Deletion Fences

A classic race:

~~~mermaid
sequenceDiagram
    participant R as API reader
    participant DB as Database
    participant D as Deletion worker
    participant C as Redis / Caffeine
    R->>DB: Load subject B profile v17
    DB-->>R: Profile v17
    D->>DB: Commit state DELETION_PENDING epoch 18
    D->>C: Delete keys containing subject B
    R->>C: Publish old profile v17 after deletion
    Note over C: Stale PII reappeared unless fenced
~~~

**Deleting keys after commit is necessary but insufficient**, because an earlier loader can finish afterward and `SET` the key again. Before publishing, check eligibility to cache and block publishing once the erasure generation/epoch advances.

### Eligibility Model

\[
\text{MayPublish}(value,s) \Rightarrow
\text{NotRestricted}(s)\ \land\
\text{ValueGeneration}\geq\text{MinimumAllowedGeneration}(s)
\]

Under concurrency, this check must **not race** against deletion-state transitions. Reading `NotRestricted` from the DB and then issuing a separate Redis `SET` leaves a gap where a deletion commit can interleave.

### Technical Options

- **Generation/epoch fencing** using a trusted version authority and atomic conditional publication.
- **Tombstone/deny markers** in a control namespace with a separate lifecycle from data caches; data cache loss must never turn a tombstone into "allowed to write."
- **Immutable generation keys** separate old/new, though old PII bytes still need cleanup.
- **In-flight job cancellation** for streams/exports reading the subject, plus re-checks before emitting output.
- **Post-delete reconciliation sweeps** catching residual writes when cross-system atomicity is unavailable.

No single Redis Lua script provides synchronous transactions with relational DB erasure state. Define **commit order, fence guarantees, read/write gates, and verification windows**.

## 21. Tombstones Can Be Sensitive Metadata

A tombstone like `subjectB=DELETED, deletionEpoch=18` prevents stale repopulation when old backups/replicas restore. However:

- Tombstones must never retain the full PII the erasure request aims to remove.
- Use opaque references; policy defines minimum retention needed to prevent resurrection.
- Tombstone stores need matching durability and auditability; if wiped alongside Redis data caches, the fence vanishes.
- Removing tombstones too early lets archived events/jobs/backups recreate data.
- For systems unable to retain even subject identifiers long-term, design **replay/restore prevention** and retention without violating erasure scope.

Never apply permanent tombstones reflexively everywhere; retention and legal basis must come from authoritative data policies.

## 22. Deleting the Right Redis Key While Cached Search Results Remain

Example:

~~~text
profile:tenantA:subject42 -> {name: "Synthetic A", phone: "..."}
search:tenantA:prefix-s:page1 -> [{subject42, name}, {...}]
team-roster:tenantA:team7 -> [{subject42, name}, ...]
report:tenantA:monthly:v5 -> contains subject42 row
~~~

After deleting `profile:tenantA:subject42`, the second and third entries still leak information. Upon deleting a subject from the database, derived cached values **must be invalidated/regenerated or have fields handled** per policy. For aggregate reports, assess whether data still directly or indirectly identifies the subject.

### Query Membership and Reverse Dependencies

When search results include `subject42`, invalidate group `search:tenantA` or all keys indexed to that subject. Since deleting/restricting a subject also alters ordering and pagination (another record shifts onto page 1), **patching out one JSON element** is not always enough for valid results.

### Never Copy Stale Origins When Regenerating

A worker re-rendering from a lagging replica can recreate data before origin deletion replicates. Use snapshots/source watermarks or authoritative fences; never equate "recomputed" with "subject removed from results."

## 23. HTTP Caches, CDNs, and Copies on User Devices

A controller returning a profile:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600, s-maxage=1200
ETag: "profile-v17"
Content-Type: application/json
~~~

is a **risky** policy for personal or permission-gated content. Browsers and shared caches retain responses for the freshness window; clearing Redis cannot retract already-sent HTTP responses.

### Conservative Approach

For private/sensitive content:

~~~http
Cache-Control: private, no-store
~~~

`no-store` instructs compliant caches not to store responses per HTTP semantics, and `private` bars shared caches where applicable. However, **sending new headers does not erase earlier copies stored under old policies**. Evaluate purges/CDN configs, client/server logs, and downloaded files within actual control boundaries.

### `no-cache` Does Not Mean Do Not Store

`Cache-Control: no-cache` permits storage while mandating revalidation before reuse. For PII that must not be stored by caches, use `no-store` rather than confusing `no-cache` as equivalent. Nor is `max-age=0` an order to delete all cached copies.

### Limits of CDN Purging

Purging CDN URLs/tags clears or invalidates edge entries managed by the provider, yet:

- Cannot force browsers holding fresh responses to wipe local copies.
- Has provider-dependent propagation delays and API/edge semantics.
- Does not erase downloaded responses, screenshots, or unmanaged files.
- Does not prove Redis/Caffeine/search caches dropped PII.

For protected content, **verifying permissions at origin/edge per proper trust boundaries and avoiding improper shared caching** matters more than relying on purges on every revocation.

## 24. Indirect Responses and HTTP Validators Also Require Controls

An `ETag` represents resource version; `304 Not Modified` tells the client it may reuse the cached body. After revocation, the server **must not return 304** solely because the cached DTO still has the same ETag while skipping permission checks.

~~~text
T1 Browser A caches profile with ETag "v17".
T2 Admin revokes A; DB auth epoch increments.
T3 Browser sends If-None-Match: "v17".
T4 Origin must check current auth before considering 304.
~~~

If the server compares ETag only against stale Redis and returns 304, it revalidates policy-violating reuse of old bodies. `304` is an outcome of conditional HTTP validation, **never a bypass around authorization**.

### Cache Keys and `Vary`

A shared CDN can mix users A/B on the same `/api/me` URL if cache policy/keys fail to separate identity. `Vary` influences cache keys by request headers, **yet does not replace authorization or automatically make private responses safe**. Avoid putting raw bearer tokens into CDN cache keys/logs when private response storage can be avoided altogether.

### Service Workers and Mobile Apps

Browser service workers, native HTTP clients, offline storage, and local databases can persist copies outside standard HTTP `Cache-Control`. To support erasure in organization-managed apps, design explicit protocols for session logout, revocation/erasure events, and local storage cleanup. You cannot promise absolute erasure from **offline/disconnected devices** outside server control.

## 25. Copies in Logs, Tracing, Metrics, and Export Files

A response cache may be properly cleared while data remains in:

- HTTP access logs recording query parameters with emails/phone numbers.
- Application error logs printing full request/response bodies.
- APM traces, span attributes, session replays, or debug dumps.
- Redis AOF/RDB snapshots, database backups, and log shipping.
- Exported CSV/PDFs, generated thumbnails, search index documents.
- Queue payloads, retry/dead-letter messages, scheduled jobs.
- Browser local storage, analytics events, or third-party services.

**Never create new PII inside audits just to prove PII was deleted.** Use opaque job IDs, category/scope, timestamps, checks, and controlled outcomes; retention and read permissions for audit evidence itself must be defined.

### Proactively Reduce Copy Locations

Before building complex deletion pipelines, shrink risk by:

1. Not caching whole User entities unnecessarily.
2. Not logging bodies containing PII/tokens by default.
3. Separating public data from permission-dependent data.
4. Using short retention for sensitive derived caches.
5. Minimizing temporary files on pod/container disks.
6. Controlling export lifecycles and signed URL/permission checks.

Reducing the footprint requiring erasure is far more reliable than scattering copies everywhere and hunting for them later.

## 26. Redis Persistence, Replicas, and Backup Retention

A successful `DEL` means the key **is no longer lookup-able via that Redis data path**—not proof that value bytes have vanished from memory pages, snapshots, replicas, backups, or underlying storage. `UNLINK` also frees memory asynchronously.

~~~text
10:00 Redis snapshot contains subject42 profile.
10:05 Authoritative DB marks subject42 deleted.
10:06 Redis DELs key and API returns 404 per policy.
10:10 Redis restores 10:00 snapshot uncontrolled.
      Old profile can be resurrected.
~~~

### Restore and Retention Policies Required

- How long are backups/snapshots retained, and in which regions?
- Upon restore, how is the **erasure ledger/tombstone/fence replayed** before opening read paths?
- Under what guarantees do replicas/persistence sync and acknowledge?
- Is any data held under legal holds or retention exceptions?
- When backups expire, what evidence and owner verify deletion/rotation?
- Can encryption-key destruction validly apply?

A workflow can report **serving blocked and online copies deleted** while tracking **backup retention/expiry pending**. Never collapse both states into an unsubstantiated "permanently deleted."

### Restore Guards

Restore procedures must never simply run `RESTORE` and immediately open APIs. Synchronize current deletion/revocation state, apply deleted-subject blocking policies, verify schemas/generations, and purge restored copies before serving protected requests. Fail closed if the ledger/trust state is unavailable.

## 27. Encryption and Crypto-Erasure: Conditions for Applicability

Encrypting cached values at rest/in transit protects if raw bytes leak. Yet **encryption does not erase plaintext already exposed in browsers, memory, logs, or exports**, nor stop an app still holding decryption keys from serving values.

A model supporting crypto-erasure:

~~~text
Sensitive value -> encrypt with per-subject data key (DEK)
DEK wrapped by managed key service (KEK)
Erasure -> disable/destroy DEK availability according to policy
Old ciphertext -> unusable if no usable key copies remain
~~~

To claim key destruction works, ensure:

- Every in-scope copy is genuinely encrypted under the destroyed key.
- Zero plaintext copies remain outside encryption scope.
- Zero usable DEK/unwrapped key copies linger in backups, JVM heap caches, key replicas, or unintended escrow.
- In-flight jobs holding plaintext cannot republish it.
- Rotation, recovery, legal retention, and key-lifecycle controls are designed and tested.

**Crypto-erasure is no silver bullet** and not a universal default. Where retention exceptions apply, key destruction can conflict with later retrieval duties. Choose techniques alongside privacy/security authorities.

## 28. Erasure Evidence: Measure Scope, Not Redis DEL Counts

`DEL` returns the number of deleted keys, yet:

- A key absent at `DEL` time may have copies elsewhere.
- A key may be repopulated by a loader after `DEL`.
- Derived search/report caches use different keys.
- Some consumers may be offline or have not yet applied the event.
- Backup retention may still be active.

Workflows should record minimal state, e.g.:

~~~json
{
  "erasureRequestRef": "opaque-request-871",
  "scopeVersion": "profile-erasure-v2",
  "sourceState": "RESTRICTED",
  "onlineCacheCleanup": "VERIFIED",
  "derivedArtifactCleanup": "VERIFIED",
  "consumerReconciliation": "PENDING",
  "backupRetention": "EXPIRY_PENDING",
  "completed": false
}
~~~

This is an **illustrative schema**, not a universal governance standard. While consumers remain pending or backups remain in-scope, never mark `completed=true` merely because online Redis/Caffeine is clean.

### What Does "Verified" Mean?

- Consumers acked the right event/scope/generation with durably saved checkpoints.
- No keys/values remain in known online cache namespaces/scopes at verification time.
- Post-erasure requests **do not recreate** the subject (read/write fences pass).
- Derived artifacts/exports are removed or handled properly.
- Backup/restore policies have owner/retention evidence, not verbal assurances.
- Fault-injection tests confirm indexes/manifests miss nothing under concurrent writes.

"Verified" denotes evidence within the **declared scope** under stated verification assumptions, not an absolute claim that no copy could exist anywhere.

## 29. Java/Spring: Checking Permissions Outside Cached Methods

A design starts with a **trusted authenticated principal**, server-verified **tenant scope**, and **read gates with consistency contracts**:

~~~java
record PrincipalContext(
    String principalRef,
    String tenantRef
) {}

record CustomerKey(
    String tenantRef,
    String customerRef
) {}

record ProtectedCustomer(
    CustomerDto dto,
    long sourceVersion,
    long erasureGeneration
) {}

interface AuthoritativeAccessGate {
    void requireCurrentRead(
        PrincipalContext principal, CustomerKey resource);
}

interface SubjectStateGate {
    void requireNotRestricted(CustomerKey subject);
}
~~~

Neither gate **may blindly return ALLOW from epoch-stale Redis**. Per contract, they read a sufficiently strong primary DB/policy service or a version service guaranteed to observe committed revocations. When unable to verify, return transient errors or fail closed per API policy.

### Facade Always Routes Through Gates

~~~java
@Service
class SecuredCustomerFacade {
    private final AuthoritativeAccessGate accessGate;
    private final SubjectStateGate subjectGate;
    private final CachedCustomerReader cacheReader;

    SecuredCustomerFacade(
            AuthoritativeAccessGate accessGate,
            SubjectStateGate subjectGate,
            CachedCustomerReader cacheReader) {
        this.accessGate = accessGate;
        this.subjectGate = subjectGate;
        this.cacheReader = cacheReader;
    }

    CustomerDto get(PrincipalContext principal, CustomerKey key) {
        if (!principal.tenantRef().equals(key.tenantRef())) {
            throw new AccessDeniedException("Tenant mismatch");
        }

        accessGate.requireCurrentRead(principal, key);
        subjectGate.requireNotRestricted(key);

        ProtectedCustomer entry = cacheReader.load(key);

        // Read-side fence: reject if erasure state changed.
        subjectGate.requireNotRestricted(key);
        return entry.dto();
    }
}
~~~

This is **design code**; dependencies, DTOs, exceptions, and `sourceVersion` checks must fit Spring Security/runtime. Checking `subjectGate` twice narrows certain races, **but does not prove atomicity against deletion commits**. Guaranteeing zero output after an absolute point requires synchronization/linearization protocols rather than two separate reads.

### Separate Cached Data Bean

~~~java
@Service
class CachedCustomerReader {
    private final CustomerRepository repository;

    CachedCustomerReader(CustomerRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "customerProfiles",
        key = "@protectedCustomerKeyFactory.keyOf(#p0)"
    )
    public ProtectedCustomer load(CustomerKey key) {
        return repository.loadProtectedCustomer(key);
    }
}
~~~

Factory example using **opaque IDs** and length-prefixing to eliminate delimiter ambiguity:

~~~java
@Component
class ProtectedCustomerKeyFactory {
    public String keyOf(CustomerKey key) {
        String tenant = Objects.requireNonNull(key.tenantRef());
        String subject = Objects.requireNonNull(key.customerRef());
        return "customerProfiles:v4:"
            + tenant.length() + ":" + tenant + ":"
            + subject.length() + ":" + subject;
    }
}
~~~

This encoding uses Java String lengths (UTF-16 code units); cross-language/runtime sharing requires a tested versioned canonical byte protocol. If opaque IDs are insufficient against identity disclosure per your threat model, use HMAC with safely managed secrets. **Key factories never replace authorization or erasure mapping.** Never let other endpoints call `CachedCustomerReader` directly and bypass `SecuredCustomerFacade`; enforce package/API boundaries so every protected path routes through the secure service.

### Spring Security Advisor Ordering

`@PreAuthorize` helps, yet combining authorization annotations with `@Cacheable` on one method demands **verifying advice ordering** and ensuring cache hits never bypass auth. Separating the facade is easier to audit: security gates explicitly run **before** the cached bean. Test through real Spring proxies, not `new`.

## 30. Spring `CacheErrorHandler`: Cache Errors Must Never Become ALLOW

| Operation | On Error | Reaction to Consider |
| --- | --- | --- |
| `get` profile cache | Cannot fetch value | May load origin within budget, **still authorize** |
| `put` profile cache | Cannot store new copy | May return valid origin data, record cache error |
| `evict` permission/profile cache | Stale copy may remain | Alert, durable retry/reconcile; never assume revocation propagated |
| `clear` cache region | Some instances/keys remain | Check scope, per-node outcomes; fail closed when dependent |
| `get` authorization epoch | Cannot verify current policy | **Never default ALLOW**; origin fallback or fail closed |

Illustrative handler:

~~~java
@Configuration
@EnableCaching
class CacheErrorPolicy implements CachingConfigurer {
    private final CacheSecurityMetrics metrics;

    CacheErrorPolicy(CacheSecurityMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.getError(cache.getName());
                // Origin fallback requires authorization and load budget.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache cache,
                    Object key, Object value) {
                metrics.putError(cache.getName());
                // Never turn origin result into a default value.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.evictError(cache.getName());
                throw e;
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache cache) {
                metrics.clearError(cache.getName());
                throw e;
            }
        };
    }
}
~~~

Snippet requires imports and app-defined `CacheSecurityMetrics`. **Throwing inside the handler does not roll back an already-committed DB transaction.** Pair with durable retries + independent version gates. If swallowing cache GET errors lets the target method run inside the cache interceptor, **still never skip authorization and origin bulkheads**.

## 31. Spring Proxy Self-Invocation and Post-Commit Invalidation

~~~java
@Service
class RiskyService {
    @CacheEvict(cacheNames = "customerProfiles", key = "#key")
    public void evict(CustomerKey key) { }

    public void erase(CustomerKey key) {
        repository.delete(key);
        this.evict(key); // self-invocation: bypasses Spring proxy.
    }
}
~~~

In proxy mode, `this.evict` skips `CacheInterceptor`. Moreover, evicting **before DB commit** invites races reloading pre-deletion data from the origin.

### Fixes

- Move invalidation to another Spring bean invoked via proxy, or call the cache adapter directly.
- Emit events at after-commit timing; never emit pre-commit assuming no rollback occurs.
- When events cannot be lost, use a **transactional outbox in the same DB transaction**; `@TransactionalEventListener(AFTER_COMMIT)` alone has a gap if the process crashes right after commit.
- Test Spring Security checks and transaction boundaries through proxies.
- A Redis DEL failure post-commit **cannot roll back origin deletion merely by throwing an exception**.

**Never mark erasure COMPLETE right when a `@CacheEvict` method returns.** Verify every cache instance, derived artifact, and restore policy within scope.

## 32. Redis: Dependency Manifests and Bounded Deletion

An architecture maintains a **durable erasure manifest** in the origin metadata store:

~~~text
ErasureManifest(requestRef, subjectRef, generation)
  -> directProfileKeys: [opaque-k1, opaque-k2]
  -> dependentGroups: [search-tenantA, reports-tenantA]
  -> cachedArtifacts: [opaque-artifact9]
  -> consumerTargets: [app-A, app-B, search, CDN, export]
~~~

Consumer processing:

~~~text
for each direct key in manifest batch:
    UNLINK key (or DEL when semantics require)
    record per-batch outcome
for each dependent group:
    bump invalidation generation
    purge known keys or affected artifacts
    schedule controlled cleanup of old bytes
ack only when required work and checks succeed
~~~

A **durable manifest** avoids relying solely on a Redis reverse index. Redis set indexes speed lookups when intact, yet if Redis loses data or an index write lagged, fall back to the authoritative store and reconcile.

### Batching Large Group Deletions

- Use bounded batch sizes, rate limits, and deadlines; never scan millions of keys on HTTP threads.
- Retry idempotently; track per-shard/per-region errors.
- In Redis Cluster, respect same-slot rules for atomic index/value updates.
- Never rely on raw-user-ID pattern matching to find all derived copies.
- Maintain **tombstones/fences** blocking old loaders from republishing PII during sweeps.
- On Redis outages, record `PENDING_RETRY` and block serving via gates; **never report online erasure complete**.

### Erasure and Cache Stampedes

One subject can appear across thousands of cached query pages. Clearing whole groups drives heavy origin QPS; enforce **rate/concurrency budgets** and selective repopulation. Still, never serve stale PII just to protect hit rates. If safe new results cannot be built yet, return bounded errors or freshly recomputed/verified results.

## 33. Opaque Keys and HMAC: Reducing Keyspace Leakage

Flawed keys:

~~~text
customer:synthetic42@example.test:profile
permission:raw-bearer-token-secret:document42
~~~

Redis keys appear in command tracing, monitoring, dumps, incident exports, and logs. Even with encrypted values, **keys themselves expose identities or tokens**.

### Better Design

~~~text
canonical fields:
  namespace version + tenant opaque ID
  + subject opaque ID + resource opaque ID
  + schema/policy revision

server derives:
  key = "customer:v4:" + HMAC-SHA256(secret, canonicalBytes)
~~~

- Use length/type-prefixed canonical encoding to prevent separator collisions.
- HMAC resists digest guessing on low-entropy inputs when the secret is protected.
- Secret rotation needs versioned namespaces and cleanup/restore plans.
- **Hashing/HMAC does not delete cached values**, nor replace authorization, encryption, or Redis ACLs.
- Never use raw keys/digests as high-cardinality metric labels.
- Subject mappings needed for erasure must remain sufficiently durable and separately protected; if you hold only opaque hashes with no subject → keys mapping, erasure loses targetability.

### When Keys Omit Subject ID

Search/report caches often lack subject IDs in keys while **values contain subject data**. HMAC keys cannot find derived data; you need manifests, contributor mappings, or group invalidation.

## 34. Redis Data Loss, Replica Lag, and Multi-Region

A multi-region setup:

~~~text
Region A: authoritative DB primary + Redis A + Caffeine A.
Region B: DB replica + Redis B + Caffeine B.
~~~

An admin revokes or commits erasure in A. If B reads an old epoch from its DB replica or Redis B has not received the event, B keeps serving data. Confirming `DEL` in Redis A **is insufficient**.

### Contract-Based Options

1. **Strong revocation needed:** route authorization checks to a sufficiently consistent policy source, or use synchronous/deny-gate protocols; fail closed when unverifiable.
2. **Eventual revocation with bounded window:** publish the bound, use events + TTL + reconciliation; measure lag and never claim instant effect.
3. **Erasure:** deliver durable events to all regions, consumers, and backup/restore controllers; track acknowledgements and never mark complete while B is pending.
4. **Data residency:** avoid creating cross-region cached PII copies outside permitted zones solely for warm-up optimization.
5. **Failover:** before opening backup-region traffic, replay/check current permission epochs and erasure fences.

### Replication Is Not an Authoritative Read

Redis replication/failover can lag; DB read replicas can too. A policy epoch or cached value from a replica is not automatically the **authoritative latest**. For sensitive requests, this is a correctness/security risk, not just latency.

## 35. Failure Handling Matrix by Component

| Failure | Revocation Requirement | Erasure Requirement | Safe Behavior |
| --- | --- | --- | --- |
| Redis GET timeout | Do not confirm stale ALLOW | Do not assume PII is gone | Authoritative fallback within budget or fail closed |
| Redis DEL fails post-commit | Block stale cached ALLOW from use | Data may persist in Redis | Durable retry, alert, pending status |
| App B missed Pub/Sub | Version gate rejects old epoch | L1 may still hold PII | Reconcile/epoch fence; do not ack completion |
| Caffeine L1 still HITs | Every request checks permissions | Must not return pending/deleted subject | Read fence before release |
| Authorization DB primary down | No current ALLOW proof | Do not guess source deletions | Fail closed or transient error |
| DB read replica lag | Epoch v41 wrong after v42 commit | Can recreate deleted profile | Route to high-enough watermark or bounded error |
| Redis namespace rotated | Old ALLOW invalid under new epoch | Old PII bytes remain under v2 keys | Clean up old keys/versions separately |
| CDN purge timeout | Origin/edge must not share unauthorized data | Old edge copies may remain | Pending purge + strict HTTP policy |
| Browser offline cached copy | Cannot force offline browser reauth immediately | Copy already left server | Document control limits, manage client app where possible |
| Outbox relay delay | Strong reads cannot rely on events alone | Deletion status incomplete | Measure lag, retry/reconcile |
| Queue redelivery | Never decrement epoch | Never delete wrong subject | Idempotent consumer keyed by event/generation |
| Old backup restore | Never resurrect ALLOW | Never resurrect subject PII | Replay erasure ledger/fences before opening service |
| Redis Cluster partial failure | Never default-return ALLOW | Never mark entire cluster clean | Check all affected slots/regions |
| Search index rebuild from old snapshot | Re-check permissions on search results | Do not re-index deleted subject | Snapshot barrier/deletion filter |
| Running background export | Re-check permissions when releasing artifact | Block output containing pending subject | Cancellation/fence + cleanup |

**Cache infrastructure outages are never valid grounds to loosen access controls.** Degrade availability in a controlled manner, never returning protected content on untrusted `ALLOW`s.

## 36. Observability: Measuring Revocation Lag and Deletion Status

| Suggested Metric / Trace | Meaning | Action |
| --- | --- | --- |
| `authz_revoke_commits_total` | Effective revocation commits | Compare against event publish/delivery |
| `authz_epoch_reject_total` | Cached decisions blocked by stale epoch | Confirms gate operation |
| `authz_current_check_errors_total` | Unable to query trusted policy/epoch | Fail closed + alert |
| `authz_stale_allow_detected_total` | Stale ALLOW caught | Security incident requiring analysis |
| `cache_evict_failures_total` | Failed Redis/Caffeine evictions | Retry/reconcile; never ignore |
| `cache_invalidation_lag_seconds` | Commit → consumer apply duration | Compare against contractual bound |
| `cache_consumer_epoch_gap` | Consumer behind current epoch | Gate/replay/backfill |
| `cache_redis_keys_deleted_total` | Total keys reporting cleanup success | Never equate with erasure completion |
| `erasure_requests_by_state` | Pending/blocked/verifying/completed | Track workflow progress |
| `erasure_pending_consumers` | Unacked consumers | Escalate to owners |
| `erasure_repopulation_blocked_total` | Old loaders blocked by publish fence | Quantifies real race occurrence |
| `erasure_derived_artifacts_pending` | Remaining reports/exports/indexes | Ensure full scope coverage |
| `erasure_backup_retention_pending` | Copies awaiting scheduled expiry | Avoid claiming absolute deletion |
| `cache_l1_l2_hit_miss` | Remaining cache benefit | Separate by tier |
| `authz_source_qps/p99` | Authoritative permission-check cost | SLOs and capacity |
| `source_version_rejects_total` | Snapshots/replicas below required version | Monitor consistency |
| `cdn_purge_failures_total` | Unfinished edge purges | Retry and check HTTP policies |
| `security_test_cross_tenant_denials` | Isolation checks | Alert on regression |

Metric names are illustrative, not guaranteed out-of-the-box exports from Micrometer/Redis. **Never put raw emails, tokens, subject IDs, or key digests into metric labels**; both cardinality and privacy risks spike. Label by cache region, event kind, failure type, non-identifying tenant tier, and status group; specific event IDs belong in protected audit/traces per policy.

### Measuring Meaningful Latency

\[
\text{invalidationLag} =
\text{consumerAppliedAt}-\text{sourceCommittedAt}
\]

Useful for eventual revocation, yet **low lag does not prove every request passed the gate**. Requests served directly from browsers/CDNs generate zero Spring cache-read metrics; test across all layers.

## 37. Performance Trade-Offs Under Strict Permission Checks

When every resource GET needs an authoritative permission check, a DTO cache hit **no longer means zero DB/network calls**. Optimize by:

- Batching policy checks once over a valid snapshot for bulk resources.
- Placing a trusted, suitably consistent epoch/version service close to the app.
- Separating public from protected resources so not every route pays the same check cost.
- Caching policy decisions under **guaranteed epochs**, never solely locally stale epochs.
- Using scoped capabilities or short-lived tokens when threat model and revocation windows allow.
- Optimizing authorization queries/indexes rather than dropping checks on cache hits.
- Setting reasonable origin QPS/connection budgets, timeouts, and fail-closed fallbacks.

### What Is the Cost of a Stale Cached ALLOW?

For sensitive profiles, a 1 ms cache hit serving data to a revoked user **is not a successful optimization**. SLOs have two axes: **safety/consistency** and **latency/availability**. Never simply crank up auth-cache TTLs for hit rate when policy mandates tighter revocation bounds.

## 38. Testing Topology: Multiple JVMs and Multiple Tiers

A `@SpringBootTest` running two threads in **the same JVM** does not prove independent Caffeine L1 isolation across pods. Test topology:

~~~mermaid
flowchart TB
    TEST[HTTP test harness] --> EDGE[Test reverse proxy / HTTP cache]
    EDGE --> A[Spring Boot A JVM]
    EDGE --> B[Spring Boot B JVM]
    A --> CA[(Caffeine L1 A)]
    B --> CB[(Caffeine L1 B)]
    A --> R[(Redis test L2)]
    B --> R
    A --> DB[(PostgreSQL test DB)]
    B --> DB
    DB --> OUT[(Durable outbox test)]
    OUT --> RELAY[Event relay]
    RELAY --> A
    RELAY --> B
    RELAY --> R
    TEST -. controlled partitions / barriers .-> RELAY
    TEST -. examine source data / events .-> DB
~~~

Run Docker Compose or Testcontainers with **two Spring Boot app containers** plus isolated Redis/PostgreSQL. Spinning up Redis/Postgres Testcontainers inside one `@SpringBootTest` **does not create two app processes**.

### Test Data and Safety

- Use synthetic principals, synthetic profiles, and opaque IDs.
- Keep health/readiness endpoints secret-free.
- Enable test-only fault injection strictly in isolated environments.
- Isolate Redis keyspaces/databases per run; **never run `FLUSHALL` on production/shared Redis**.
- Assign distinct `instanceId` and `cacheInstanceId` values to confirm two genuine JVMs.
- Verify event consumers subscribed/reconciled before asserting behavior.
- Use clocks/test barriers for commit ordering; avoid long `Thread.sleep`s and flaky races.
- Distinguish direct HTTP requests to App A/B from requests routed through proxies/browser caches.

## 39. Test A — Permission Revocation While App B Holds Stale ALLOW

~~~text
Given:
  User7 can view document42 in tenantA.
  A and B both warm ALLOW epoch41 into local Caffeine.
  Redis L2 also holds ALLOW epoch41.
When:
  Block event relay to B.
  Admin COMMITs revocation; epoch42 persisted at origin.
  A receives invalidation; B does not.
  User7 sends GET document42 directly to B.
Then:
  B must not return protected body from ALLOW epoch41
  if contract requires effective post-commit revocation.
  B must verify trusted epoch/authorization or fail closed.
~~~

### Required Assertions

1. Origin ACL committed epoch42, not merely emitted an event.
2. Redis DEL may succeed while B's L1 retains epoch41 under fault injection.
3. Post-commit requests **must not return 200 with protected content** without permissions.
4. During a trusted auth-source outage, behavior never defaults to ALLOW.
5. When relay recovers, B reconciles to at least epoch 42; out-of-order v41 never lowers the watermark.
6. Users who still hold valid permissions continue receiving data per policy, catching "deny all" bugs hidden by single-principal tests.

A test asserting only `DEL permission key` returned 1 **fails to verify** B stopped honoring local ALLOW.

## 40. Test B — In-Flight Requests and Revocation Points

Barrier test:

~~~text
T1 User7's request R passes authorization gate at epoch41.
T2 Pause R before sending response/document stream.
T3 Admin COMMITs revocation epoch42.
T4 Release R.
~~~

Outcome **depends on the chosen contract**:

- If the contract allows requests authorized pre-commit to complete, R may finish; document this expectation.
- If the contract forbids starting protected byte emission post-commit, R must re-check/synchronize at the publish boundary.
- If the stream already emitted partial bytes pre-commit, the server cannot retract client-received bytes; define policies for long-lived streams/channels.

**Never write tests blindly expecting HTTP 403 without defining linearization semantics.** "Immediate" revocation means different things for new requests, in-flight requests, and already-downloaded data.

## 41. Test C — Personal Data Erasure with Warm Caffeine and Redis

~~~text
Given:
  DB holds synthetic subject42.
  Caffeine A/B hold subject42 profile.
  Redis holds profile key + derived search/report entries.
  Test CDN caches a sensitive endpoint response
  under an old policy to reproduce the bug.
When:
  Verify erasure request; set RESTRICTED epoch18.
  Authoritative source executes scoped delete/transform.
  Outbox dispatches events to Redis, Caffeine, search, CDN.
Then:
  No protected endpoint returns subject42.
  Direct Redis key handled properly; Caffeine A/B invalidated.
  In-scope cached search/report copies handled.
  CDN purged per test provider; browser behavior verified separately.
  Workflow marks COMPLETED only when declared scope has evidence.
~~~

### Two Kinds of Assertions

**Unreadable:** API routes/gates deny or show data gone, even on warm App B. **No online copies remain in scope:** Redis manifests and dependent caches are cleaned/verified. The first alone does not prove the second.

### Testing Pending Consumers

Block the search consumer or simulate a CDN purge timeout. Workflow must remain `PENDING/RETRY` and **never report complete** while in-scope online copies persist. Upon recovery, consumers apply events idempotently and update status.

### Testing Exceptions/Retention

If a data category must be retained under controlled policy, audits must explicitly record the **exception** separately from copies requiring deletion. Never generalize such tests into legal rules for every jurisdiction.

## 42. Test D — Stale Loader Republishing PII After Deletion

Deterministic race design:

~~~mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A loader
    participant DB as Source
    participant D as Deletion worker
    participant R as Redis
    T->>A: GET subject42, arm pre-publish barrier
    A->>DB: Read profile v17
    DB-->>A: profile v17
    A-->>T: Snapshot captured, waiting
    T->>D: Start verified erasure request
    D->>DB: Commit RESTRICTED epoch18 and source deletion
    D->>R: Cleanup old keys / publish generation
    D-->>T: Erasure fence active
    T->>A: Release loader
    A->>R: Attempt to publish old v17
    R-->>A: Reject by fence or old generation
    T->>R: Verify scoped keys
~~~

### Pass Conditions

- Loader genuinely read v17 **before** the deletion commit, not paused before DB read.
- Old v17 is never published under reusable current-generation keys.
- App A never returns protected content against contract once deletion takes effect.
- Event handlers and deletion jobs are idempotent on retries.
- Any residual values in old namespaces are found/cleaned per erasure verification scope.
- Barriers enforce deadlines and clean up in `finally`.

**Checking `SET NX` alone is insufficient:** a loader can SET into a deleted key because no owner remains. Valid generation/eligibility fences before publication plus cross-DB–Redis race controls are mandatory.

## 43. Test E — Event Loss, Out-of-Order Delivery, Replay, and Restore

| Fault Injection | Expectation |
| --- | --- |
| Consumer B offline when v42 arrives | B rejects cached ALLOW violating contract; reconciles on reconnect |
| Consumer receives v43 then v42 | Local epoch does not drop to 42 |
| Consumer receives v42 twice | Idempotent invalidation, never deletes unrelated resources |
| Relay crashes after DB commit before Redis DEL | Outbox preserves event and retries |
| Redis DEL timeout | Erasure status stays pending, never fakes success |
| Redis restored from pre-erasure snapshot | Replay/verify fence before serving subject |
| Key schemas v2 and v3 coexist | Cleanup covers all in-scope namespaces |
| Redis Cluster shard B unavailable | Never acks complete for unhandled keys |
| Search rebuilt from old snapshot | Does not re-index restricted/deleted subject |
| Backup retention not yet expired | Completion evidence accurately reflects policy status |
| Non-expired access token holds old role | Resource authorization does not rely solely on stale claims when revocation applies |
| Query results span many subjects | Derived caches not missed just because keys omit subject ID |

### Never Validate Using Commands That Delete Real Data

All fault injection runs against **test fixtures and isolated containers/instances**—never `FLUSHALL`, Redis admin commands, or real user deletions in shared environments.

## 44. Runbook: Permissions Revoked Yet Data Still Returned

### A — Contain Safety First

1. Confirm reports with synthetic reproduction or minimal evidence: request time, route, cache tier, origin auth epoch, observed decision/version. **Never put real PII/tokens into shared incident channels.**
2. Assess blast radius: single principal/resource or multiple tenants, one JVM or all regions, browser/CDN or origin.
3. With evidence of access-control failure, follow organizational security procedures to **block the bad serving path**: temporarily disable route caching, enforce authoritative checks, or fail closed.
4. Set origin QPS/concurrency budgets before clearing large caches so you do not trigger a secondary DB outage.

### B — Pinpoint the Faulty Link

~~~text
Authenticated principal and tenant?
    -> Authorization gate executed on every request?
    -> Trusted epoch/policy source returned what?
    -> Spring proxy @Cacheable/@PreAuthorize order?
    -> Caffeine L1 entry epoch and instance ID?
    -> Redis L2 entry epoch and cache key scope?
    -> Outbox event committed, delivered, acknowledged?
    -> Consumer B online/reconciled?
    -> CDN/browser serving without origin request?
~~~

### C — Permanent Fix

- Add trusted epoch gates or strong consistency protocols before releasing data.
- Ensure post-commit invalidation uses durable relays and idempotent consumers.
- Fix self-invocation and SpEL keys missing tenant/role scope.
- Handle event loss, out-of-order delivery, replica lag, and stale token claims.
- Tighten TTLs under eventual policies; **never use TTLs to claim instant revocation**.
- Test both revoked users and still-authorized users so fixes do not break all availability.

### D — Verification

Run tests directly against App A/B and through the HTTP proxy; inspect HTTP 200/304/403/503 per contract; compare committed vs. decision epochs. Never settle for asserting Redis `DEL` succeeded. Review `authz_stale_allow_detected_total` and routes bypassing the gate.

## 45. Runbook: Data Erasure Requested While Copies Remain in Cache

### A — Narrow Scope and Block Repopulation

1. Verify request/identity/scope and retention exceptions per procedure.
2. Put the subject into restricted/pending state at the authoritative policy source if required.
3. Prevent live reads, async jobs, and stale loaders from recreating in-scope copies.
4. Avoid ad-hoc Redis deletes lacking inventory/evidence.

### B — Delete Along the Dependency Map

1. Direct Caffeine keys across **all relevant JVMs/regions**.
2. Direct Redis L2 keys, old namespaces/schema versions, and indexes.
3. Dependent search results, recommendations, reports, exports, and temporary artifacts.
4. Manageable HTTP/CDN caches or service worker/native app caches within control.
5. Queues, retry/dead-letter messages, logs/traces, and other policy-covered copies.
6. Backup/snapshot/replica retention or approved crypto-erasure where applicable.

### C — Verify and Close Only at the Right Time

Check per-system acknowledgements, cache-read denials, absence/cleanup of in-scope online values, in-flight publish fences, restore procedures, and remaining backup retention. If pending consumers or exceptions remain, report **actual status** and assign owners; never log "COMPLETE" prematurely.

### D — Prevent Recurrence

Minimize PII copies created upfront, record dependency manifests at cache put, include versions/epochs in keys/values, validate post-commit, and add restore guards and replay tests. Where caches do not need PII, switch to minimized/anonymized values fitting business contracts.

## 46. Case Study: Redis DEL Succeeded, Yet Permissions Leaked and PII Stayed in Reports

**Hypothetical setup:**

~~~text
12 Spring Boot pods, each with Caffeine L1 TTL 10 minutes.
Redis L2 TTL 30 minutes.
Customer profile cache keyed solely by customerId.
Permission decision cache keyed by principal + customerId.
Search page cache stores name/contact fragments.
CDN previously cached GET /customers/42 with max-age=300.
~~~

### Incident Timeline

~~~text
09:00 User A views customer42; pod B Caffeine caches profile and ALLOW.
09:01 Admin COMMITs revocation of user A on customer42.
09:01 App A @CacheEvict deletes Redis permission key.
09:02 App B subscriber disconnected; local ALLOW persists.
09:02 Load balancer routes User A to App B.
09:02 App B returns cached ALLOW and cached profile: access violation.

09:05 Subject customer42 submits valid in-scope data erasure request.
09:06 Worker deletes profile:42 from Redis and marks DONE.
09:07 Cached search page still contains customer42 contact fragment.
09:08 Async exporter reads stale snapshot to build a new report.
09:09 Redis restore test resurrects profile:42 from pre-erasure snapshot.
~~~

### Root-Cause Analysis

| Failure | Root Cause | Why Redis DEL Did Not Solve It |
| --- | --- | --- |
| User A sees profile post-revocation | Cached authorization decision ALLOW in B's Caffeine | Redis DEL does not update B's heap |
| Shared cache key lacks tenant | Key omits origin scope | Even fresh MISSes can cache wrong-tenant results |
| Search retains info | Derived values live outside direct profile key | Missing dependency/invalidation scope |
| Async export recreates PII | Job skips erasure fence before publish | Deleting one key does not cancel jobs already holding input |
| Restore resurrects profile | Old snapshot not reconciled with deletion ledger | Backups do not know about newer deletes |
| Erasure marked DONE early | Checked only Redis deleted-key count | Lacked multi-system completion criteria |

### Redesign

1. Check current permissions **outside cached methods** via a strong epoch/policy source; fail closed when unavailable.
2. On ACL commit, write outbox in the same transaction, emit events with epochs, and replay/reconcile for App B.
3. Caffeine L1 consumers advance watermarks monotonically and invalidate matching principal/resource keys.
4. Profile caches carry tenant/resource scope and version metadata; permissions still run on every request.
5. Erasure requests generate durable manifests and restriction fences, then clean direct/derived caches, exports, CDNs, and retention/restore workflows.
6. Block old loaders/exports with generation fences; never let stale snapshots publish after deletion.
7. Verification tracks consumer acknowledgements and stays pending while any system remains unfinished.
8. Measure revocation lag, origin gate errors, stale ALLOW rejects, pending erasure counts, and restore test outcomes.

### Performance Impact and Controls

Trusted authorization checks add QPS to the origin/policy service; measure throughput and p99, then optimize with **consistent version services, batched checks, and scoped decisions**. Never trade stale ALLOW for a 99% hit rate. When clearing many derived caches, staged repopulation and origin load limits avert stampedes, **yet never keep serving restricted PII** for cache efficiency.

### When Is the Case Study Fixed?

- Requests after effective revocation commit never return protected bodies from stale cached ALLOW.
- App B dropping events still fails closed / enforces version gates properly.
- Synthetic erasure subject vanishes from all in-scope direct/derived online copies.
- In-flight loaders/exports cannot republish PII past the fence.
- Backup restore rehearsals replay deletion/revocation ledgers before opening service.
- Completion evidence accurately records pending backup exceptions/retention.
- Latency, origin QPS, and availability stay within chosen security/operational budgets.

## 47. Scenario Exercises with Guided Solutions

### Case A — ALLOW with Ten-Minute TTL

Admin revokes at 10:01; local Caffeine `ALLOW` loaded at 10:00 with 10-minute TTL. Can we claim revocation took effect at 10:01 simply because the Redis key was DELed?

**Hint:** No. Apps with local ALLOW can keep serving until TTL/invalidation; immediate contracts require trusted auth gates or stronger protocols.

### Case B — Cache Hit Skips Permission Check

Method `getCustomer(id)` calls `checkPermission()` inside its body and carries `@Cacheable`. First request from authorized A, second from unauthorized B. What can go wrong?

**Hint:** On hits, the method body may not run. Move authorization to a facade/advice guaranteed to run before cache lookup, and test via Spring integration tests.

### Case C — Two Matching Stale Epochs

DB current epoch=42, Caffeine epoch=41, cached decision epoch=41. App compares the two local numbers and returns ALLOW. Why is this wrong?

**Hint:** Both are stale. Require the current epoch from an authoritative source whose consistency matches your contract.

### Case D — Unexpired JWT

`admin` role is removed, while a previously issued JWT remains unexpired. Does deleting the Redis permission cache strip the old JWT claim?

**Hint:** No. Resource servers need token revocation/session policies, auth versions, or current permission checks if immediate effect is required.

### Case E — Events Only Over Pub/Sub

App B is offline when `REVOKE epoch42` is PUBLISHed. Does B automatically receive the missed event upon reconnect?

**Hint:** Redis Pub/Sub does not replay missed messages. You need reconciliation or durable message logs with consumer checkpoints.

### Case F — Out-of-Order Events

App B receives epoch43 then epoch42. Consumer updates epoch by direct assignment. What is the bug?

**Hint:** Local epoch reverts to 42; use monotonic `max`/conditional updates and idempotent consumers.

### Case G — DB Commits, Then Redis DEL Fails

Service commits permission revocation and Redis `DEL` times out. Can it retry endlessly on the HTTP thread, or automatically roll back the DB commit?

**Hint:** No. Keep read paths fail-closed/version-gated, enqueue durable retries/reconciliation; committed DB changes do not roll back due to Redis exceptions.

### Case H — Switching Namespaces to Delete

Application switches from `profile:v2` to `profile:v3`. Can you confirm PII in v2 is erased?

**Hint:** No. v2 entries/backups can still hold bytes; separate cleanup and verification are needed.

### Case I — Data Outside Subject-Keyed Entries

Deleting `profile:subject42` succeeded, yet cached search page `search:qHash` contains subject42's name. How do you find and handle it?

**Hint:** Dependency indexes/manifests or group generations combined with byte cleanup; keys without subject IDs can still hold PII in values.

### Case J — Redis `UNLINK`

`UNLINK` returns success. What remains unproven?

**Hint:** Memory reclamation can be async; CDNs, JVM L1s, replicas, backups, and derived values are untouched by that single command.

### Case K — Caching Private Values on CDN

`GET /api/me` sets `Cache-Control: public, max-age=600`. Users A and B hit the same URL through CDN. What is the risk?

**Hint:** Shared caching leaks responses across users if keys/policies fail. Use `private`/`no-store` appropriately and verify auth across edges.

### Case L — HTTP 304 After Revocation

Browser sends `If-None-Match` with an old profile ETag after revocation. Origin returns 304 because the Redis DTO did not change. Is this safe?

**Hint:** No once permissions are lost. Authorize before deciding 304; never substitute cache version for auth state.

### Case M — Loader Running During Erasure

App A reads profile v17, deletion worker deletes Redis key and origin record, then A `SET`s v17 into Redis. How do you prevent this?

**Hint:** Deletion fences/generation-aware publication, sufficiently atomic/reconcilable origin re-checks, and post-delete sweeps. A single `DEL` is insufficient.

### Case N — Tombstone Inside Redis Data Cache

The erasure fence lives only inside the same Redis instance getting `FLUSHDB`ed alongside data caches. What breaks?

**Hint:** Losing the fence lets stale jobs repopulate. Trust state requires separate durability/restore semantics and must never default to "not deleted" on misses.

### Case O — Restoring from an Old Snapshot

A Redis backup holds subject42 from before erasure. After restoring, when may the API open?

**Hint:** Only after replaying erasure/revocation state, applying deletion fences, verifying scoped copies, and ensuring restored data cannot be served against contract.

### Case P — Does HMAC Replace Erasure?

Redis keys are HMACed with a secret while values hold PII. On erasure, can we simply rotate the secret and leave old keys?

**Hint:** No. Old keys/values/backups still hold the data; rotation changes key lookup/namespace reachability without completing deletion.

### Case Q — Crypto-Erasure

A system encrypts Redis values under per-subject DEKs. It destroys the DEK and declares all personal data erased. When is that false?

**Hint:** Whenever plaintext copies, exports, JVM heaps, key backups/replicas remain, or data was never actually encrypted under that DEK. Audit scope, key lifecycle, and retention obligations.

### Case R — Different Permissions Per User

A profile DTO is non-personalized while authorization varies across principals. Can the DTO be cached once per tenant/resource?

**Hint:** Data-wise yes if every request properly authorizes before lookup and keys/origin snapshots carry full scope. Never treat a shared DTO HIT as read permission.

### Case S — Background Export After Revocation

User requests an export while authorized; by completion, permissions are revoked. The system checked auth only at enqueue. What is the risk?

**Hint:** The generated artifact can be downloaded without authorization. Re-check at publish/download or define in-flight cancellation/synchronization contracts.

### Case T — Clearing All Caffeine L1s in Emergencies

24 JVMs call `invalidateAll()` together, Redis is cold, and DB handles only 1,000 reads/s. What is the risk?

**Hint:** A miss storm/cache stampede overloads the DB. Preserve correctness with gates; use selective invalidation and bounded origin loads/prioritization rather than serving restricted PII to keep hit rates up.

### Case U — Marking DONE from DEL Count

Workflow DELed 10 keys and marked DONE; search consumer, export cleanup, and backup retention are still pending. Why does this fail?

**Hint:** DEL counts do not prove all copies in declared scope were handled. Status must report pending exceptions/acks/retention rather than fabricating completion evidence.

### Case V — Testing with Two Threads

A test uses one Spring context, two threads, and one Redis Testcontainer; can it conclude "Caffeine invalidation propagates across two pods"?

**Hint:** Not yet. Two independent app JVMs/processes are needed to test Caffeine L1 isolation, subscriber disconnects/replays, and event propagation.

### Case W — Tenants A and B Share Resource IDs

`profile:42` is used by both tenantA and tenantB. Deleting subject42 in tenantA uses the shared key. What happens?

**Hint:** Data mixes/leaks or tenantB gets deleted by mistake. Keys must enforce tenant/resource scope, and erasure manifests must use authoritative opaque mappings.

### Case X — Auth Source Fails While Redis Holds ALLOW

Policy source times out while Redis holds `ALLOW epoch41`; DB may already have committed epoch42. Under an immediate revocation contract, can ALLOW be returned?

**Hint:** No. Without proof of current policy, use bounded retries/authoritative fallback or fail closed (e.g. HTTP 503).

## 48. Production Design and Operations Checklist

### Classification and Security Requirements

- [ ] Clearly separate **permission revocation** from **personal data erasure**, with distinct completion criteria.
- [ ] Assign an owner defining deletion scope, retention exceptions, legal holds, and processing deadlines per policy.
- [ ] Classify every data category public/private/sensitive before deciding to cache.
- [ ] Never store entire User/Customer entities when endpoints need only non-sensitive fields.
- [ ] Inventory in-scope browsers/CDNs, Caffeine L1, Redis L2, derived caches, search/exports, logs, replicas, snapshots, and backups.
- [ ] Cache keys and values omit raw tokens, emails, phone numbers, and unnecessary PII.
- [ ] Maintain data lineage/dependency indexes sufficient to identify derived values containing subject data.

### Authorization and Permission Caches

- [ ] **Every protected read** passes an appropriate authentication/authorization boundary, including cache HITs.
- [ ] Security checks never reside solely inside `@Cacheable` method bodies skipped on hits.
- [ ] Spring AOP advisor ordering/`@PreAuthorize` and direct bean access have integration tests.
- [ ] Tenant/resource/role/group/policy scope appears accurately in decision keys or version identities.
- [ ] Cached `ALLOW` enforces current policy/epoch validation matching your revocation contract.
- [ ] Never compare two stale local epochs to declare permissions fresh.
- [ ] Redis/cache epoch MISSes or timeouts **never default to ALLOW**.
- [ ] Stale token/session/JWT claims are not trusted past committed revocation windows.
- [ ] Long-lived sessions, streams, exports, and downloads enforce explicit reauthorization policies.
- [ ] Define exactly when in-flight requests may finish after a commit.
- [ ] When auth origins are unreachable, enforce fail-closed behavior and clear HTTP error semantics.

### DB Commit and Multi-Tier Invalidation

- [ ] DB ACL/origin updates and outbox events commit in the same transaction when event loss is unacceptable.
- [ ] Redis `DEL`/`UNLINK` is never assumed to invalidate Caffeine in other JVMs.
- [ ] Local Caffeine consumers reconcile after reconnects or prolonged disconnects.
- [ ] Event consumers are idempotent and check monotonic sequence/epoch on out-of-order delivery.
- [ ] Redis Pub/Sub is never treated as a durable replay log.
- [ ] Strong revocation uses trusted origin version checks; asynchronous events alone are not mistaken for linearizable.
- [ ] Cache evictions fire properly post-commit; uncommitted data is never cached.
- [ ] Fencing/version-aware publication blocks old loaders from repopulating after revocation/erasure.
- [ ] Redis Cluster, sharding, and multi-region setups properly implement propagation and acks.
- [ ] Origin replica lag is handled per contract; stale replicas never confirm current auth.
- [ ] Spring `@CacheEvict`/`@Transactional` are free of self-invocation bypasses.
- [ ] `CacheErrorHandler` distinguishes GET/PUT/EVICT/CLEAR failures and never swallows security evict errors.

### Personal Data Erasure and Anti-Repopulation

- [ ] Workflow tracks `REQUESTED/RESTRICTED/DELETING/VERIFYING/COMPLETED` or equivalent states.
- [ ] Enforce **read fences and write/publication fences** as soon as scope demands blocking exposure/repopulation.
- [ ] Erasure manifests store minimal metadata with clear ownership and durability.
- [ ] Direct Redis keys are resolved by scope and namespace, including older schema versions.
- [ ] Derived search/report/recommendation caches are invalidated/recomputed/erased per scope.
- [ ] Query membership and INSERT/DELETE impacts are handled; do not clear only IDs seen in old results.
- [ ] Exports, previews, queued jobs, temporary files, and downstream copies are evaluated.
- [ ] Tombstones/deny markers cannot be wiped with data caches or defaulted cleared on MISS.
- [ ] Tombstones and audit evidence follow dedicated retention/privacy controls.
- [ ] `DEL`/`UNLINK` is never equated with physical erasure across all bytes/replicas.
- [ ] Each consumer acks exact event/scope/generation; pending consumers retry and escalate.
- [ ] If keys reappear from stale loaders/restores, fences/reconciliation still block serving.
- [ ] Never report `COMPLETED` while in-scope copies remain pending or unstated exceptions exist.

### HTTP/CDN, Persistence, and Backups

- [ ] Protected responses use compatible HTTP caching policies, typically considering `private, no-store`.
- [ ] `no-cache` is never confused with `no-store`.
- [ ] Conditional `304` returns only after appropriate authorization/current policy checks.
- [ ] CDN cache keys/rules never mix user A/B or tenant scopes.
- [ ] CDN purges track errors and propagation; purging never claims to clear offline browser caches.
- [ ] Client-side service workers/mobile offline stores are assessed within realistic control limits.
- [ ] Redis persistence/replicas/snapshots/managed backups are included in retention/restore plans.
- [ ] Backup restores replay deletion/revocation ledgers before opening read access.
- [ ] If using crypto-erasure, verify ciphertext coverage and DEK/KEK/plaintext copy lifecycles.
- [ ] Data residency and cross-region caching are not inadvertently violated by warm-ups/recovery.

### Origin Protection and Operational Risk Reduction

- [ ] Broad cache clears enforce rate/concurrency budgets to prevent origin stampedes.
- [ ] Never run `KEYS *` or `FLUSHALL` in production as standard deletion tooling.
- [ ] Redis `SCAN` (if used) applies batching, idempotency, load caps, and reconciliation since snapshots are non-atomic.
- [ ] Never log raw PII/tokens/cache keys into metric labels, debug logs, or incident reports.
- [ ] Key hashing/HMAC uses canonical encoding, secret management, and rotation plans where required.
- [ ] Redis ACLs/TLS, application authz, and encryption apply independently; hashed keys never replace permission checks.
- [ ] Post-outage Redis recovery never treats populated keys as authenticated/authorized state.

### Testing and Evidence

- [ ] Test across at least two real Spring Boot JVMs with independent L1s and isolated Redis/DB.
- [ ] Test revocation after A and B warm ALLOW and B drops the event.
- [ ] Test duplicate events, out-of-order events, post-commit relay crashes, and reconnect reconciliation.
- [ ] Test auth origin unavailability, replica lag, fail-closed behavior, and HTTP error policies.
- [ ] Test that authorization runs on `@Cacheable` hits through real Spring proxies.
- [ ] Test that revoked users **cannot** access while still-authorized users still can.
- [ ] Test that HTTP `304`/CDN/shared caches never bypass auth after revocation.
- [ ] Test subject erasure when direct + derived caches and exports coexist.
- [ ] Test stale loader publication past deletion fences via deterministic barriers.
- [ ] Test Redis restore from pre-erasure snapshots, retained old namespaces, and erasure-state replay.
- [ ] Test unacked erasure consumers → workflow never falsely marks complete.
- [ ] Test Redis DEL/UNLINK errors, Cluster partial failures, and pending retries.
- [ ] Test in-flight requests and streaming/exports against effective revocation contracts.
- [ ] Track stale ALLOW rejects, invalidation lag, pending erasure acks, cache/origin QPS, and p95/p99.
- [ ] Postmortems/runbooks clearly state owners, scope, exceptions, and remaining copy status.

## 49. Summary

Both **permission revocation** and **personal data erasure** require far more than a single `@CacheEvict` or Redis `DEL`. When permissions are revoked, the main hazard is a **cached ALLOW** lingering in another JVM's Caffeine, a stale JWT/session, or a CDN/client response bypassing origin checks. When personal data must be erased, the main hazards are **copies across multiple tiers and derived results**, alongside loaders, jobs, or backup restores resurrecting the data.

Solutions must begin with **security and data-lifecycle contracts**: defining effective revocation points, erasure scopes, in-flight request rules, and retention exceptions. **Up-to-date, fail-closed authorization gates** belong on protected read paths even during cache hits. Outboxes, durable delivery, Caffeine/Redis invalidation, epoch/version barriers, and reconciliation shrink and mend inconsistent windows, yet **asynchronous invalidation never replaces strong authorization checks** when immediate effect is required.

For data erasure, maintain **data inventories, dependency manifests, deletion/read/write fences, cleanup of direct/derived copies, plus verification across downstream systems, HTTP/CDNs, snapshots, and backup lifecycles**. Namespace switches and hashed/HMAC cache keys improve isolation and prevent accidental reads, **yet never erase old PII bytes**. Completion evidence must state scope, remaining exceptions, and pending consumers/retention explicitly.

Finally, test using **two independent Spring Boot JVMs**, isolated Redis and origins, injecting dropped events, out-of-order messages, stale repopulation, auth-origin outages, and backup restores. Measure **permission decision correctness, absence of in-scope copies, reconciliation health, and origin cost/latency**—not just Redis hit rates or successful `DEL` counts. A cache is truly valuable only when it cuts load **without extending revoked rights or retaining personal data against processing contracts**.
