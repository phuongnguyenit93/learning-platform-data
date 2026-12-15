# Delete cache: Removing Data from Cache Layers Without Leaks or Copy Resurrection

## Learning Objectives

After this lesson, learners can:

1. Explain **Delete cache** in the **Data deletion** chapter and distinguish **cache deletion, invalidation, eviction, expiration (TTL), logical inaccessibility, tombstones, and physical erasure**.
2. Analyze why caches still hold data after database deletion, or why deleted keys get repopulated from sources, replicas, events, and backups.
3. Build a **cache inventory** covering Redis, in-process, ORM, HTTP/CDN, browsers, service workers, AI/RAG, mobile/offline, and result caches.
4. Design **cache keys, field/tenant/purpose scopes, TTLs, and cache invalidation triggers** without exposing direct identifiers in keys.
5. Structure **delete/restrict → invalidate → propagate → reconcile → verify** across cache-aside, write-through, write-behind, and distributed caches.
6. Prevent **stale re-population, races, out-of-order events, replays, retries, duplicate deletes, and restore resurrection** using generations/versions, tombstones, and idempotency.
7. Apply **Redis, SQL, Java/Spring Boot, YAML, Mermaid, and Gherkin** examples to implement and test controls.
8. Connect cache deletion with **classification, minimization, purpose, access control, retention, legal holds, backups, logs, and test data**.
9. Measure **deletion lag, stale-read windows, propagation coverage, orphan keys, failures/reconciliation, and residual risks** using raw-free evidence.
10. Understand deletion assurance limits: backends have persistence/replicas/snapshots/backups, and key-delete primitives do not immediately overwrite bytes.

> **Principle:** A cache deletion operation is meaningful only when data **is no longer served against policy** within the verified scope, and the system cannot re-populate stale copies automatically. **TTL does not replace revoked permissions or deletion requests that must take effect earlier.**

This lesson belongs to the **Data deletion** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on data classification and minimization policies—from inventory, sensitivity labeling, purpose definition, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

**Note:** Illustrative TTLs, rules, and examples are neither statutory deadlines nor universal technical guarantees across backends. Always inspect real policies, permissions, configurations, documentation, and recovery/deletion capabilities before drawing conclusions.

## 1. What Is Delete Cache?

**Caches** store data or computed results to reduce retrieval latency, boost throughput, or serve offline. Deleting cache means executing operations so affected entries **are no longer valid/served** and are handled according to backend semantics and lifecycle policies.

### 1.1. Correctness Invalidation vs. Privacy Deletion

- **Correctness:** An order moves from PROCESSING to SHIPPED; the summary cache must not return the old status.
- **Security/privacy:** A user loses permissions, purpose ends, or data becomes eligible for deletion; caches must stop returning restricted raw fields.

Both may call key deletion, yet privacy deletion must inspect **source state, scope, copies, propagation, re-population risks, and evidence**.

### 1.2. Caches Still Contain Sensitive Data

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "customerEmail": "privacy-a@example.invalid",
  "shippingAddress": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "orderStatus": "IN_DELIVERY"
}
~~~

If the database stripped the email per policy while Redis keeps returning this JSON, data leaks. Caches require **categories, purposes, access controls, owners, retention, and deletion handling**.

### 1.3. Defining Scoped Success

~~~text
Request: restrict tenant_A subject_A contact information
Source: no longer permits serving raw contact for purpose X
Cache scope: Redis, app local, gateway response cache
Expected: restricted contact cannot be returned from observed paths
Evidence: scoped read tests + adapter acknowledgments + source state
Unknown: offline browser copies not yet verifiable
~~~

Never claim data was deleted everywhere if you checked only Redis.

## 2. Distinguishing Commonly Confused Operations

| Term | Meaning | Does Not Guarantee |
|---|---|---|
| **Invalidate** | Marks entry unusable | Bytes vanished everywhere |
| **Evict** | Cache removes entry due to capacity/policy | Matches subject's deletion request |
| **Delete key** | Unlinks key mapping from keyspace | Physical erasure of snapshots/backups |
| **Expire/TTL** | Stops returning entry after time limit per cache semantics | Deletion deadline earlier than TTL |
| **Logical inaccessibility** | Authorized reads stop returning old content | Media bytes overwritten |
| **Tombstone** | State preventing old records from resurrecting | Original removed from all copies |
| **Soft delete** | Marks record inactive for use | Hard delete occurred |
| **Purge** | Scoped data removal workflow | All replicas/backups deleted immediately |
| **Physical erasure** | Disposes bytes on storage media | External recipients deleted copies |
| **Crypto-erasure** | Disables decryption via key lifecycle | Plaintext caches were also cleared |

### 2.1. TTL Is a Secondary Bound

If an entry has an illustrative 24-hour TTL yet read permissions were revoked now, waiting 24 hours can violate **restriction timing**. Active invalidation/revalidation is needed rather than relying solely on TTL.

### 2.2. LRU Is Performance, Not a Deletion Policy

Evicting Least Recently Used items when memory fills knows nothing about subjects, purposes, or active legal holds. Never cite natural eviction as deletion evidence.

### 2.3. Redis DEL and UNLINK

In Redis, `DEL` and `UNLINK` remove keys from the logical keyspace; `UNLINK` reclaims memory asynchronously. **Do not assume memory bytes, AOF/RDB, replicas, snapshots, and external copies were overwritten** the moment the command succeeds.

### 2.4. Expiration and Physical Cleanup Are Not Equivalent

Some caches expire entries lazily or in the background; an entry not returning on read is a logical property, not a forensic conclusion that bytes were overwritten.

## 3. Connecting Delete Cache to the Data Lifecycle

~~~mermaid
flowchart TD
    A["Approved collection"] --> B[("Primary source")]
    B --> C["In-process cache"]
    B --> D[("Redis / distributed cache")]
    D --> E["Gateway/HTTP cache"]
    E --> F["CDN / browser"]
    B --> G["Query/result cache"]
    B --> H["AI retrieval cache"]
    B --> I["Persistence / backup"]
    C --> J["API response"]
    D --> J
    G --> K["BI/exports"]
    H --> L["AI/tool outputs"]
~~~

### 3.1. Collect Less, Cache Less

If Order Summary needs only `orderId`/`status`, avoid caching the full `CustomerEntity`. Fewer raw fields reduce copy risk and deletion complexity.

### 3.2. Caches Are Governed Copies

Writing data to CDNs, Redis, or clients can move data across operational zones, providers, regions, support teams, or devices. Include caches in **data maps, classification, retention, and deletion**.

### 3.3. Derived Data Can Also Be Sensitive

Stable pseudonyms, risk scores, masked strings, and search results can still link to people/records. Assess them by actual linkability rather than only scanning cache values for raw emails.

### 3.4. Deleting Source Differs from Deleting Cache

A **restriction** may forbid serving cached data even while the source must remain valid under a legal hold. Conversely, clearing a cache after a status update grants no authority to delete source data.

## 4. Cache Inventory and Lineage

### 4.1. Required Metadata

| Field | Question |
|---|---|
| `cache_asset` | Which service/tier owns it? |
| `data_categories` | Does the value hold PII/secrets/tokens/derived data? |
| `key_schema` | Is the key scoped by tenant/subject/resource/purpose? |
| `value_schema` | Full entity or allowlisted projection? |
| `source_reference` | Where can entries be re-populated from? |
| `population_path` | Cache-aside, read-through, prewarm? |
| `read_paths` | Which actors/APIs/jobs read it? |
| `TTL_policy` | When do entries expire? |
| `invalidation_triggers` | Updates, revocations, deletes, retention? |
| `owner` | Who executes and verifies? |
| `replicas/backups` | Which copies exist outside the keyspace? |
| `access_policy` | Who may inspect cache data? |
| `recovery` | Can restores/replays recreate entries? |
| `evidence` | Tests at sinks and over which time windows? |

### 4.2. A Redis Key List Is Not a Cache Inventory

Account for **Caffeine/Guava, ORM L1/L2, Redis, HTTP proxies, CDNs, browser CacheStorage/IndexedDB, mobile offline storage, search, AI/RAG, and memoized results**.

### 4.3. Unsure Where a Copy Lives?

Mark `UNKNOWN`/`UNVERIFIED` with an owner and investigation plan; never assume everything is clean just because Redis lacks the key.

### 4.4. Lineage and Data Versions

~~~text
cache_asset_id
cache_key_reference
tenant_scope
subject_or_resource_reference
source_data_version
field_set_version
purpose_reference
policy_version
created_at
expires_at
invalidation_generation
~~~

Metadata can also be linkable, requiring IAM/retention. Never store raw values in deletion ledgers or metrics.

## 5. Each Cache Layer Has Different Deletion Mechanics

| Layer | Examples | Risks |
|---|---|---|
| In-process local | Caffeine, Guava, in-memory map | Each pod holds independent entries |
| ORM | Hibernate persistence context/L2/query cache | Sessions, transactions, clustering |
| Distributed KV | Redis/Memcached | Replication, persistence, key layout |
| API gateway | Reverse proxy response cache | Headers, policies, `Vary` |
| CDN | Edge cached content | Distributed purge latency |
| Browser | HTTP cache, local/IndexedDB | Client outside server control |
| Service worker | CacheStorage | App/offline versions |
| Search | Query/result/snippet caches | Indexes and caches are separate assets |
| AI/RAG | Retrieval/embedding/prompt caches | Permissions or document versions |
| Mobile/offline | Local DB | Cannot force offline devices to delete immediately |
| Export/object | Generated report cache, signed URLs | File copies and versions |
| Worker memory | Warm processes, memoized functions | No global visibility |

### 5.1. Clearing Redis Does Not Clear Pod Memory

If three instances hold local caches, use multicast invalidation, read-path generation checks, or evaluated TTLs. Every instance is a verification checkpoint.

### 5.2. HTTP Caches Containing Personal Data

For many sensitive responses, it is best to **exclude them from shared caches** unless protected by an explicit model. Test `Cache-Control`, auth scoping, `Vary`, and CDN policies rather than trusting a single header.

### 5.3. Offline Devices

Offline clients can retain stale copies. Enforce short grants, local expiry, encryption at rest, and sync cleanup when reconnecting—never claim instant byte recall on disconnected devices.

### 5.4. In-Memory Does Not Mean Diskless

Redis, platform snapshots, or OS crash dumps can create persistent copies. Verify configuration and retention rules.

## 6. Designing Cache Keys for Accurate Deletion

### 6.1. Illustrative Namespacing

~~~text
app:v2:tenant:{tenantRef}:order:{orderRef}:summary
app:v2:tenant:{tenantRef}:subject:{subjectRef}:masked-contact
app:v2:tenant:{tenantRef}:purpose:{purposeRef}:report:{reportRef}
~~~

Braces denote placeholders. In Redis Cluster, hash tags affect slot routing and require dedicated design.

### 6.2. Do Not Put Raw PII in Keys

Avoid emails, phone numbers, addresses, or secrets in keys because keys surface in logs, metrics, backups, and admin tools.

### 6.3. Record ID Alone Is Not Enough in Keys

A key like `order:12345` can collide across tenants or representations. Scope keys by tenant, action/purpose, and schema version as needed, and still check permissions on reads.

### 6.4. Purpose-Specific Caches

`READ_ORDER_SUMMARY` gets only three fields; `READ_DELIVERY_DESTINATION` has different rules. Cache **distinct representation/field allowlists** rather than caching the whole entity and filtering per caller.

### 6.5. Versioning and Migrations

Prefix `app:v2` isolates new schemas, yet does not clean `v1`. Enforce cleanup/TTL, inspect legacy namespaces, and stop older services from serving restricted data.

### 6.6. Knowing a Key Does Not Grant Read Access

Even hard-to-guess or tenant-scoped keys are lookup identifiers, not replacements for actor/resource/purpose authorization.

## 7. Invalidation Triggers: When Must Caches Be Cleared?

| Trigger | Scope to Evaluate |
|---|---|
| Record update | Entries depending on source version |
| Classification upgraded | Views containing newly restricted fields |
| Assignment revoked | Permission + response caches |
| Purpose closed | Purpose-scoped cache entries |
| Valid deletion request | Subject/fields and known copies |
| Retention expiry | Caches per data map |
| Consent/preference change | Usage permissions + derived caches |
| Legal hold changes | Scoped storage/use restrictions |
| Schema/serializer change | Old representation versions |
| Key/crypto change | Caches holding decrypted values |
| Incident restriction | High-risk read paths |
| Vendor offboarding | Partner/download caches |
| Backup restore | Reconcile current deletes/revokes |
| Replay/CDC event | Prevent stale data resurrection |

### 7.1. One Field Can Have Multiple Representations

Changing an email may affect contact profiles, order summaries, autocomplete, notification metadata, search snippets, and browser responses. Maintain dependency graphs, key indexes, or registries.

### 7.2. Field Deletion Does Not Mean Arbitrary JSON Patching

A multi-field key should be invalidated and rebuilt from approved projections, rather than string-replacing a raw email while overlooking integrity, serialization, and stale copies.

### 7.3. Do Not Delete Source Data Due to Cache Updates

Correctness invalidation when an order status changes confers no authority to hard-delete primary order records.

## 8. Redis Primitives and Limitations

### 8.1. Deleting Known Keys

~~~redis
DEL app:v2:tenant:DEMO_A:order:DEMO_100:summary
UNLINK app:v2:tenant:DEMO_A:order:DEMO_101:summary
~~~

`DEL`/`UNLINK` modify the logical keyspace; `UNLINK` reclaims memory asynchronously. Never infer from deleted key counts that replicas, persistence, and backups are handled.

### 8.2. Supporting TTLs

~~~redis
SET app:v2:tenant:DEMO_A:order:DEMO_100:summary "synthetic-value" EX 300
TTL app:v2:tenant:DEMO_A:order:DEMO_100:summary
~~~

A 300-second TTL is illustrative only. Real durations must reflect classification, usage, staleness, and approved policies, not arbitrary defaults.

### 8.3. Avoid Arbitrary FLUSHDB/FLUSHALL

Wiping an entire DB breaks caches across tenants, sessions, and controls. Delete **scoped keys** instead of using global flushes for individual subject operations.

### 8.4. SCAN Under Mutating Keyspaces

`SCAN` does not provide a consistent transactional snapshot across actively written keyspaces; it may return duplicates or miss keys created/deleted mid-scan. In Redis Cluster, topology/node coverage also applies. Never treat a single `SCAN` as proof of complete deletion.

### 8.5. Subject Key Indexes

~~~text
cache:index:tenant:DEMO_A:subject:DEMO_CUST_A
  -> set of associated cache key references
~~~

An index enables targeted invalidation yet can drift if cache writes and index updates aren't synchronized. Pair atomic strategies where feasible with reconciliation.

### 8.6. Backends/Topologies Affect Guarantees

Redis standalone, Cluster, managed services, and proxies have different replication/persistence semantics. Test on real topology before committing to deletion SLAs.

## 9. Cache-Aside and Stale Repopulation Races

### 9.1. Read and Write Flows

~~~mermaid
flowchart LR
    U["Read request"] --> A{"Cache hit?"}
    A -- "Yes" --> V["Authorization + minimal cached projection"]
    A -- "No" --> D["Read scoped source"]
    D --> P["Check data state + policy"]
    P --> S["Conditional cache populate"]
    S --> V
    W["Source restriction/delete"] --> X["Invalidate affected keys"]
~~~

### 9.2. Stale Repopulation

~~~text
T1: Reader cache misses, reads raw version v1.
T2: Deletion worker restricts/deletes source data.
T3: Worker invalidates cache key.
T4: Reader writes v1 back into cache.
T5: New requests still read v1.
~~~

One `DEL` after source deletion is insufficient while readers are in-flight.

### 9.3. Mitigations

- Versions/generations during cache population.
- Tombstones/restriction ledgers on read paths.
- Conditional version-bound cache writes.
- Post-read revalidation for sensitive actions.
- Scoped coordination/barriers where high assurance is required.
- Idempotent invalidation + reconciliation.
- Short TTLs as an aid, never a race cure.

### 9.4. Do Not Promise Atomicity Across All Caches

DB, Redis, pod memory, CDNs, and browsers do not share transactions. Define **effective restriction times, expected consistency, read-path controls, propagation lag, and measurable limits**.

## 10. Generations, Versions, and Tombstones Against Cache Resurrection

### 10.1. Why Version?

Invalidation events can arrive late; other workers may still hold stale values. If cache fills ignore **source versions and restriction generations**, they can recreate deleted entries.

Metadata model:

~~~text
resource_reference
tenant_reference
data_version
restriction_generation
lifecycle_state
allowed_purpose_set
effective_at
~~~

Source state must be protected and owned. Never use client system clocks as sole generation markers without a consistency model.

### 10.2. Generation-Based Cache Keys

~~~text
cache:tenant:DEMO_A:order:DEMO_100:gen:41:summary
cache:tenant:DEMO_A:order:DEMO_100:gen:42:summary
~~~

When source advances generation from 41 to 42, authenticated readers must **resolve the current generation** and read only generation 42 keys. Generation 41 keys stop being served and clean up per lifecycle.

### 10.3. Where to Store Generations?

An authoritative source/metadata store can hold generations and deletion/restriction states. Caching generation metadata itself can become stale, so design **appropriate read consistency rules**. Never replace one fragile cache with an ungoverned generation cache.

### 10.4. Tombstones as Anti-Resurrection Anchors

When a subject/resource is deleted, a minimal tombstone can record:

~~~text
tenant_reference
resource_reference
deletion_or_restriction_generation
effective_time
scope_of_restriction
policy_reference
state
~~~

Tombstones must live long enough to block **replays, offline syncs, late events, and restores**. Because tombstones can be personally/linkable metadata, enforce **separate retention, read limits, and planned removal**.

### 10.5. Read Cycle with Generation

~~~text
1. Authenticate and authorize actor, action, purpose, resource.
2. Read authoritative restriction state and current generation.
3. If restricted: return safe denial/projection; do not use old cache.
4. Look up cache key derived from current generation and allowed view.
5. On miss: read source with scoped query.
6. Verify source version/restriction again according to consistency model.
7. Populate cache conditionally for matching current generation.
8. Return only the approved representation.
~~~

Steps 6–7 are an outline only. Achieving **atomic compare-and-write** requires concrete primitives/coordination; two separate metadata reads alone do not eliminate all races.

### 10.6. Avoid Generation Overwrites

If generation 42 has not propagated to local readers while servers still read 41, changing key formats alone falls short. Enforce propagation/version gates and test latency/restriction semantics.

## 11. Cache-Aside: Ordering Source Updates and Invalidation

### 11.1. Common Order

~~~text
Update source in authoritative transaction
Commit
Publish cache invalidation event
Invalidate related cache entries
~~~

Risk: commit succeeds, then process crashes before publishing; stale caches remain. Consider **transactional outbox/CDC, retries, and reconciliation** instead of relying on best-effort sends.

### 11.2. Illustrative Outbox

~~~sql
-- Illustrative SQL, not complete production schema.
CREATE TABLE data_lifecycle_outbox (
    event_id UUID PRIMARY KEY,
    tenant_reference VARCHAR(100) NOT NULL,
    resource_reference VARCHAR(160) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    restriction_generation BIGINT NOT NULL,
    policy_version VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);
~~~

Within the same database transaction, update source/lifecycle state and write the outbox event. Workers publish post-commit and retry on failure. Outboxes improve **event durability** but do not guarantee exactly-once downstream processing.

### 11.3. Event Payloads Should Be Minimal

~~~json
{
  "eventId": "DEMO_EVENT_01",
  "eventType": "CACHE_INVALIDATION_REQUIRED",
  "tenantReference": "DEMO_TENANT_A",
  "resourceReference": "DEMO_ORDER_A",
  "restrictionGeneration": 42,
  "policyVersion": "CACHE_DELETE_V1"
}
~~~

Avoid sending emails, phones, addresses, or full objects because consumers need only keys/scopes to invalidate.

### 11.4. Idempotent Consumers

Consumers must accept duplicate events, never report success before adapters finish, and never decrement current generations on stale events. Acknowledgments must show **which targets succeeded**.

### 11.5. Post-Commit Failure Windows

If policy requires **stopping raw reads immediately**, relying solely on async events opens a stale window. Block at an **authoritative read/use guard** (state/generation/revoked scope), or use synchronous/transactional coordination before declaring completion.

### 11.6. Limits of Delayed Double-Delete

Invalidating before and again after a delay mitigates some races, yet is not a general guarantee: readers can still refill after the second delete or from stale replicas. Pair with versioning/authorization and tests.

## 12. Write-Through, Write-Behind, and Read-Through Caches

### 12.1. Cache-Aside

The application manages source reads, cache fills, and invalidations. Must block stale refills and enforce exact field projections.

### 12.2. Read-Through

The cache layer loads from source on misses. If loaders skip current restriction/purpose checks, deleted keys immediately reload raw values. Loaders require **scope and lifecycle gates**.

### 12.3. Write-Through

Writes pass through cache and source together. Understand failure modes when one succeeds and the other fails; delete operations are not automatically atomic across two systems.

### 12.4. Write-Behind / Write-Back

Caches buffer writes and flush to source later. This poses a special risk for deletion:

~~~text
T1: cache holds pending write v1.
T2: deletion request deletes source record.
T3: pending write flushes to source and recreates v1.
~~~

Gate/block flushes by **deletion generation, source lifecycle, transaction ordering, and idempotency**.

### 12.5. Multi-Layer Caching

~~~mermaid
flowchart LR
    U["Caller"] --> L["Local Caffeine cache"]
    L --> R[("Redis")]
    R --> D[("Authoritative DB")]
    X["Delete/restrict event"] --> G["Generation / read policy gate"]
    G --> L
    G --> R
    G --> D
~~~

Clearing Redis does not clear local L; clearing local does not stop Redis/DB from serving v1; deleting only source leaves stale edge/local copies intact.

### 12.6. Cache Warmers and Preloading

Scheduled warmup jobs can recreate caches for deleted/restricted customers. Warmers must check **eligibility, current policy, and source version**, not just run a `SELECT` over yesterday's list.

## 13. Clearing Local In-Memory Caches Across Multiple Instances

### 13.1. The Pod/Process Problem

In a multi-instance cluster:

~~~text
pod-1: local cache has subject_A
pod-2: local cache has subject_A
pod-3: local cache has subject_A
Redis: subject_A key exists
~~~

An event handled on pod-1 does not automatically reach pod-2/pod-3. Require:

- Broadcast/pub-sub or broker invalidation across every instance.
- Read-path revalidation/generation checks.
- Risk-calibrated TTLs.
- Observability into instance/adapter acknowledgments.
- Reconciliation for instances temporarily offline.

### 13.2. Pub/Sub Is Not Durable Delivery by Default

If an instance disconnects briefly, pub/sub messages can be missed depending on the system. Never cite best-effort broadcast as full deletion proof; use **version checks or durable event delivery** for high assurance.

### 13.3. In-Memory Caches Do Not Always Support Key Enumeration

Some libraries lack APIs to list all keys belonging to a subject. Design key/index/scoping upfront, or use **generation namespaces** so stale entries become unreachable.

### 13.4. Process Restarts Are Not a Deletion Plan

Restarting all pods clears local memory yet causes downtime and leaves Redis/CDN/browsers untouched. Treat restarts only as an owned operational measure, not lifecycle design.

### 13.5. Keep Raw Data Out of Metrics and Diagnostics

On invalidation failure, log cache name, safe resource reference, generation, and error code—never dump full cached entities for debugging.

## 14. Spring Cache: `@CacheEvict` and Common Misconceptions

### 14.1. Using `@Cacheable` for Narrow Caches

~~~java
// Spring-style illustration: policy check, repository and key strategy
// must be implemented and verified by the application.
@Cacheable(
    cacheNames = "orderSummary",
    key = "#verifiedTenant + ':' + #orderId"
)
public OrderSummaryResponse getApprovedSummary(
        String verifiedTenant, String orderId) {

    return repository.readApprovedOrderSummary(
        verifiedTenant, orderId);
}
~~~

**Important:** This snippet lacks entry-point actor/record/purpose checks. `@Cacheable` can return a cache hit **without executing the method body**, so never place per-call authorization inside a cached method if callers can hit the cache directly.

### 14.2. Separating Authorization from Cache Retrieval

~~~java
public OrderSummaryResponse readOrderSummary(
        AuthenticatedActor actor, String orderId) {

    var scope = policyGate.requireCurrentAccess(
        actor, orderId, "READ_ORDER_SUMMARY");

    return scopedSummaryCache.getApprovedProjection(
        scope.verifiedTenant(), orderId, scope.generation());
}
~~~

~~~java
@Cacheable(
    cacheNames = "orderSummary",
    key = "#tenant + ':' + #orderId + ':' + #generation"
)
public OrderSummaryResponse getApprovedProjection(
        String tenant, String orderId, long generation) {

    return repository.readSummaryForTenant(tenant, orderId);
}
~~~

**Conditions:** `policyGate` must read current permissions and generations from a trusted source; projections exclude raw fields. If the repository returns stale/restricted data, the design remains flawed. Proper transaction/version semantics are needed.

### 14.3. Evicting Cache with `@CacheEvict`

~~~java
@CacheEvict(
    cacheNames = "orderSummary",
    key = "#tenant + ':' + #orderId + ':' + #generation"
)
public void invalidateSummary(
        String tenant, String orderId, long generation) {
    // Cache entry eviction is coordinated by Spring cache abstraction.
}
~~~

Any key expression must **match the written key**. When older generations or aliases remain unknown, use registries, versioned namespaces, and cleanup/reconciliation.

### 14.4. `@CacheEvict` Is Not a Distributed Deletion Protocol

A `CacheManager` may wrap in-process memory, Redis, or another backend. Evicting an entry via Spring **does not automatically clear HTTP/CDNs/browsers, ORM L1, or backups**.

### 14.5. `beforeInvocation` and Transaction Boundaries

`@CacheEvict` supports configuring pre- or post-invocation execution. However, **after method return** does not always mean **after database commit** when proxies/transactions wrap calls. Evictions tied to transactions must bind to actual commit, or use outboxes/transaction synchronization tested against rollbacks/crashes.

### 14.6. Proxy / Self-Invocation

Spring caching relies on AOP proxies. Internal calls within the same instance can bypass the proxy, preventing `@CacheEvict`/`@Cacheable` from firing. Test via real entry points or separate components cleanly.

### 14.7. Do Not Use `allEntries` Indiscriminately

Clearing every entry in a cache name can suit global schema/policy changes, yet running it for one subject risks thundering herds and impacts other tenants. Scope decisions to blast radius.

## 15. Redis Persistence, Replicas, and AOF/RDB

### 15.1. Replica Lag and Reading from Replicas

After deleting a key on primary, replicas may not yet have applied the command under async replication. Reading replicas during that window can serve stale values. Define **read consistency, topology, lag, and policies for sensitive operations**.

### 15.2. Replication Acknowledgment Is Not Physical Erasure

Waiting for replicas to acknowledge writes improves propagation certainty, yet does not prove bytes on all media and backups were overwritten—nor does it handle local caches or offline clients.

### 15.3. RDB Snapshots

Snapshots captured before deletion retain old data. RDB files on disk/backups require retention, IAM, encryption, and restore policies. A key absent in runtime Redis does not alter prior snapshots.

### 15.4. Append Only File

AOF/log persistence may retain historical write commands or pre-rewrite snapshots per config. Deleting a logical key does not automatically purge bytes containing old values from archived persistence artifacts.

### 15.5. Managed Redis Backups

Managed caches may maintain recovery snapshots, provider processes, replication, and separate storage regions. Check vendor docs/contracts for deletion/backup retention; never assume simultaneous deletion across all copies.

### 15.6. Sensitive Caches Should Avoid Unneeded Persistence

For short-TTL personal data, consider non-persistent designs where business reliability allows, or protect persistence matching classification. Never turn off persistence blindly if valid recovery relies on it.

### 15.7. Encryption at Rest/Transit

Encryption mitigates risks if snapshots are accessed improperly; it does not replace deletion logic, key management, and read authorization. Once data is decrypted in local caches, crypto-erasing Redis keys does not remove that plaintext.

## 16. HTTP, Proxy, and CDN Caches

### 16.1. Be Careful with Responses Containing Personal Data

If responses for authenticated customers include sensitive data, review **Cache-Control, shared/private caches, `Vary`, cookies, `Authorization` headers**, and deployments. A shared cache lacking identity/purpose isolation can serve one user's data to another.

### 16.2. Illustrative Header

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
~~~

Headers instruct compliant caches and configurations; they **cannot recall previously cached bytes** or force non-compliant software to obey. Test real CDNs/proxies.

### 16.3. URLs Can Be Sensitive Data

If cache keys use URLs containing email/phone or access tokens, edge logs and keys can leak them. Use opaque resource paths, safe query parameters, and strict logging policies.

### 16.4. CDN Purge by URL/Tag

Some CDNs support purging by URL, surrogate key/tag, or cache group. Capabilities/latency vary by provider. Account for:

- URL variants.
- Query string variants.
- Region/edge distribution.
- HTML/API vs. static assets.
- Image transformations.
- Purge acknowledgments and propagation.
- Copies held in client/browser caches.

### 16.5. Purge Does Not Replace Download Link Revocation

Valid signed URLs remaining before expiry allow re-fetching from origin. Enforce **origin authorization and link revocation**, not just CDN cache purging.

### 16.6. `Cache-Control` Does Not Replace Access Policy

Even with `no-store` configured, APIs must still validate actor, resource, purpose, and returned fields. Headers do not fix BOLA/IDOR.

## 17. Browsers, Service Workers, and Mobile/Offline

### 17.1. Client-Side Cache Layers

A browser may hold:

- HTTP cache.
- CacheStorage managed by service workers.
- IndexedDB.
- local/session storage.
- UI state stores.
- Downloaded files.
- Browser restores/screenshots and extension copies.

You cannot conclude client data is gone just from Redis `DEL`.

### 17.2. Upon Logout or Revocation

Systems can:

- Stop emitting raw values from servers immediately.
- Invalidate session/refresh credentials per policy.
- Clear application data in controllable client storage.
- Clear affected service-worker caches and update SW versions.
- Enforce offline data retention/reconciliation upon reconnect.
- Minimize raw data sent to clients upfront.

### 17.3. Multiple Service Worker Versions

An older service worker version may keep serving stale caches until the new version activates. Design explicit update/activate policies, cache naming, and cleanup, testing offline/online transitions.

### 17.4. Do Not Abuse Browser Storage for PII

When a UI only needs masked contacts, never load raw contacts into IndexedDB for speed. Where offline use genuinely requires data, enforce **expiry, encryption at rest, local access controls, scope, and revocation semantics**.

### 17.5. Remote Deletion Has Limits

You cannot guarantee instant deletion of data copied onto offline devices, screenshots, or exports. Evidence must distinguish server-controlled actions from unverified client artifacts.

### 17.6. Real Browser Testing

Inspect network responses, storage APIs, service worker caches, and served views after logout/revocation. A blank screenshot alone does not prove payloads/caches were cleared.

## 18. ORM and Application-Level Query Caches

### 18.1. Hibernate/JPA L1 Cache

The persistence context retains managed entities across a session/transaction. Deleting a Redis key does not automatically evict or refresh entities inside an active `EntityManager`.

### 18.2. L2 Cache and Query Cache

Some ORM setups use second-level or query caches. Bulk updates/native SQL or DB triggers outside the ORM can desynchronize invalidation. Test consistency specifically.

### 18.3. Direct Bulk SQL

A maintenance job deleting customer rows via raw SQL may bypass ORM lifecycle callbacks/evictions. Data lifecycle services must emit corresponding invalidations and verify.

### 18.4. DTO Projections vs. Full Entities

To prevent raw fields from populating multiple layers, use repository projections selecting only needed fields; if services load full entities and mask later, persistence contexts/local caches still retain raw data.

### 18.5. Long Transactions

A transaction reading raw data before deletion may keep seeing its snapshot afterward depending on isolation level. Immediate stop-use requires **read guards/versions/transaction semantics**, not merely clearing L2.

### 18.6. "Cache" Abstractions Need Accountable Owners

Hibernate persistence contexts, Redis, CDNs, and browsers offer different deletion APIs and guarantees. A generic `CacheInvalidationService` needs **adapter-specific contracts** and documented limits.

## 19. Search, BI, Reporting, and Query-Result Caches

### 19.1. Search Indexes Differ from Query Caches

A search engine may hold:

- Inverted indexes containing fields or documents.
- Cached search results/snippets.
- Aggregation/query caches.
- Snapshots and replicas.

Clearing query caches does not delete indexed documents holding raw emails. Deleting an index document does not automatically clean saved search results or exports.

### 19.2. Search Autocomplete

Customer email autocomplete can draw from both indexes and caches. Upon contact restriction, enforce **query authorization and indexed data updates/removals**, plus result cache invalidation.

### 19.3. BI Query Results

If reports need only counts, cache reviewed aggregates rather than intermediate raw rows. If per-person results were stored, govern cache and output lifecycles separately.

### 19.4. Report Export Files

A CSV cached in object storage may have an active signed URL. Deleting a Redis metadata pointer neither removes the CSV nor revokes the URL. Enforce **object deletion/restriction, link controls, replicas, snapshots, and recipient review**.

### 19.5. Small-Group Inference

An aggregate query cache without direct customer IDs can still reveal membership when groups are tiny or queries overlap. Classification/retention/deletion must evaluate derived data, not just raw markers.

### 19.6. Query Hashes Can Be Sensitive

Cache keys or query fingerprints can leak filter values or query profiles. Never log raw SQL + bind variables indiscriminately when debugging cache invalidation.

## 20. AI/RAG Caches, Embeddings, and Data-Use Scope

### 20.1. AI-Related Caches

- Retrieval result caches.
- Vector search query caches.
- Embedding caches.
- Prompt completion caches.
- Tool result caches.
- Conversation memory/state.
- Feature caches or online feature stores.
- Model provider-side caching where applicable and evaluated.

These are distinct assets with different semantics. Never claim "RAG cache cleared" after deleting only one cached completion.

### 20.2. Document Restrictions and Retrieval

When a document is revoked for tenant A, retrievers must **scope-filter by current authorization before passing chunks into the model**. An old retrieval cache may still hold IDs/chunks of documents no longer permitted.

### 20.3. Embeddings Are Not Automatically Anonymous

Vector embeddings can reveal traits or enable linkage/membership under specific models/conditions. If source data enters deletion scope, evaluate embeddings/indexes, snapshots, feature copies, and model artifacts per policy.

### 20.4. Bind Cache Keys to Policy Context

A completion cache keyed solely by prompt text can serve outputs generated under higher privileges to another actor. Scope keys by tenant/actor/purpose/resource/policy/version, or skip caching sensitive outputs.

### 20.5. Prompt/Tool Logs Are Copies

Even after deleting embedding caches, provider logs, evaluation traces, or prompt histories may persist. Inventory separately and review contracts/retention—never promise full deletion from one key.

### 20.6. AI Tool Authorization

Models may ask to fetch documents by old cached IDs; backends must check **actor, tenant, resource, purpose, and tool operation on every call**, preventing policy-cache bypasses.

## 21. Distinguishing Cache Deletion Requests from Source Data Lifecycles

### 21.1. Decision Sources Must Be Trusted

A cache `DELETE` API must never let arbitrary callers delete other tenants' caches, disrupt shared controls, or bypass business workflows. Requests require:

- Verified actor/workload.
- Tenant/resource/subject scope.
- Action: `INVALIDATE`, `RESTRICT_USE`, or `DELETE_ELIGIBLE_COPY`.
- Reason/purpose and policy reference.
- Source lifecycle state.
- Idempotency/deletion request reference.
- Legal hold/retention evaluation where relevant.
- List of in-scope cache adapters.

### 21.2. Invalidating vs. Deleting Source Are Distinct Operations

| Situation | Source | Cache |
|---|---|---|
| Order status update | Updates data version | Invalidates outdated status view |
| Actor loses access | Source may remain retained | Stops serving; invalidates permission/response views |
| Purpose X ends | Source may stay for purpose Y | Invalidates purpose-X caches |
| Subject deletion approved | Handles source per policy | Purges/invalidates all eligible derived copies |
| Legal hold active | Preserves scoped evidence | Restricts regular-use caches; never turns HELD into ALLOW |
| Backup restore | Recovers permitted source | Reconciles old caches/mappings against current restrictions |

### 21.3. Do Not Delete Blindly Without Knowing Purposes

One subject can have data across multiple purposes. When purpose A ends, never automatically hard-delete raw records under retention/holds or valid purpose B; however, purpose-A cache views must stop serving.

### 21.4. Deletion Requests Require Access Controls

An API that clears caches across an entire tenant is a privileged operation capable of causing availability incidents. Separate permissions for **delete own scoped cache**, **invalidate privileged namespaces**, and **admin/incident purge**.

### 21.5. Do Not Use Cache Invalidation as the Sole Privacy Guarantee

Even after clearing caches, primary DBs and other publishers can still emit data. **Authoritative policy state** must block out-of-scope reads and refills.

## 22. Deletion Orchestration: From Policy to Every Adapter

### 22.1. Recommended Flow

~~~mermaid
flowchart TD
    A["Authorized delete/restrict trigger"] --> B["Resolve subject, field, tenant and purpose scope"]
    B --> C["Evaluate retention / legal holds / active purpose"]
    C --> D["Commit authoritative restriction/generation"]
    D --> E["Durable invalidation outbox"]
    E --> F["Cache deletion orchestrator"]
    F --> G["Local / ORM adapter"]
    F --> H["Redis / distributed adapter"]
    F --> I["HTTP / CDN adapter"]
    F --> J["Search / AI / result adapter"]
    F --> K["Browser/offline notice where possible"]
    G --> L["Per-adapter results + retry"]
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Reconcile source, copies and policy"]
    M --> N["Verify read paths and report scoped evidence"]
~~~

### 22.2. Why Does Restriction Precede or Pair Closely with Invalidation?

Clearing caches while source/policy still allows loading raw values lets readers refill them. Ensure **proper data state/usage permissions** first, then propagate invalidation. Exact sequencing depends on transaction/consistency models and business rules; the essential goal is preventing any read path from relying on an indefinitely stale `ALLOW`.

### 22.3. Adapter Contract

~~~text
CacheDeletionAdapter {
    adapter_id
    supported_cache_assets
    delete_scoped(request)
    acknowledge(scope, generation, outcome)
    verify(scope, generation) -> observed_result
    describe_limitations()
}
~~~

This is a conceptual interface. Not every adapter can verify physical erasure; outcomes may be `LOGICALLY_INVALIDATED`, `UNVERIFIED`, `DEFERRED`, or `ERROR`.

### 22.4. Per-Adapter Outcomes

| Outcome | Meaning |
|---|---|
| `INVALIDATED_VERIFIED` | In-scope read paths return no stale copies per test |
| `INVALIDATED_ACKNOWLEDGED` | API reports processed; downstream insufficiently observed |
| `NOT_FOUND` | Entry not seen in current scope |
| `ALREADY_INVALIDATED` | Safe repeated request |
| `RESTRICTED_BUT_STORED` | Blocked from use; raw stays for retention/hold |
| `DEFERRED_OFFLINE` | Offline client/instance unverified |
| `FAILED_RETRYABLE` | Transient error |
| `FAILED_PERMANENT` | Requires operator/incident handling |
| `UNKNOWN` | Insufficient evidence |

### 22.5. `NOT_FOUND` Is Not Sufficient Proof

A key may be absent because of wrong namespace, wrong cluster, disabled adapter, or unpopulated test fixtures. Combine **inventory, readbacks, adapter identity, and test fixtures**.

### 22.6. Parallelize Where Safe, Respect Dependencies

Some adapters can invalidate concurrently. Yet **source restriction, event versioning, recipient revocation, and cache refill gates** must stay coordinated—never mark global success when only a few adapters ACKed.

## 23. Multi-Purpose Retention, Legal Holds, and Usage Restrictions

### 23.1. Three Separate Decisions

1. **Can retain?** Are there grounds to keep data/copies?
2. **Can use for purpose X?** May current workflows process it?
3. **Can serve from this cache?** Which representation may this cache tier/recipient return?

Never control all permissions with a single `isDeleted` boolean.

### 23.2. When Under Legal Hold

A legal hold can prevent deleting sources/evidence within a case's scope. It **does not mean** partners, marketing, analytics, or regular APIs may keep reading raw data. Restrict regular-use caches while preserving evidence in an appropriate store.

### 23.3. Caches Are Unsuitable as Sole Evidence Sources

Caches are built for speed, with eviction/TTL and uncertain persistence; never rely on Redis values as sole legal evidence where preservation and integrity are needed. Evidence belongs in dedicated governed stores per policy.

### 23.4. Multiple Deletion Triggers

One record can have source retention plus multiple output caches. When one purpose ends, remove purpose-scoped representations; when the entire source qualifies for deletion, handle all identified aliases/derivatives.

### 23.5. Masked Data Still Needs Evaluation

A masked phone in cache can remain identifiable when enough digits and auxiliary data exist. Do not retain masked caches indefinitely by default.

### 23.6. Deletion Audits Must Not Hold Raw Payloads

Deletion ledgers storing hashes/references and states still carry linkage risk. Require owners, access limits, and retention; never clone `customerEmail` just to "know who was deleted."

## 24. Durable Deletion Ledger and Idempotency

### 24.1. Why Maintain a Ledger?

A deletion request might fail at the CDN after succeeding in Redis. You must track **which adapters were attempted, outcomes, policies/versions, and next retries**, rather than just logging "success."

### 24.2. Illustrative Ledger Metadata

~~~text
deletion_request_reference
tenant_reference
subject_or_resource_reference
field_or_category_scope
purpose_scope
trigger_type
effective_restriction_generation
source_policy_version
request_status
created_at
reviewed_by_or_authority_reference
adapter_outcomes
retry_state
verified_at
unverified_targets
~~~

Exclude raw subject payloads unless strictly required.

### 24.3. State Machine

~~~mermaid
flowchart TD
    A["REQUESTED"] --> B["AUTHORIZED / SCOPED"]
    B --> C["SOURCE_RESTRICTED"]
    C --> D["INVALIDATION_PENDING"]
    D --> E["INVALIDATING"]
    E --> F{"All scoped adapters?"}
    F -- "Retryable failure" --> G["PARTIAL / RETRY"]
    G --> E
    F -- "Critical unknown" --> H["REVIEW / ESCALATE"]
    F -- "Verified to required level" --> I["VERIFIED_WITH_SCOPE"]
    I --> J["Retention/evidence cleanup"]
~~~

### 24.4. Idempotent Semantics

Repeating the same request must never:

- Recreate raw values.
- Roll back generation to an older version.
- Delete an unrelated scope.
- Overwrite a newer policy decision.
- Trigger uncontrolled duplicate deletion cascades.

**Already deleted/invalidated** is typically valid for an adapter in the same scope. However, missing a key in the wrong namespace never completes the request.

### 24.5. Partial Completion Must Be Explicit

If Redis and local caches succeed while the CDN hasn't ACKed, report `PARTIAL`/`DEFERRED` alongside read-path guards to stop out-of-policy serving. Never write global `COMPLETED` while critical targets remain unprocessed.

### 24.6. Bounded Retries and Escalation

Retry with exponential backoff, jitter, dead-letter workflows, and risk-based owner escalation. Never retry endlessly without tracking backlogs, and never drop critical deadlines silently.

## 25. Illustrative SQL Schema for Deletion and Cache Lineage

### 25.1. Request Ledger

~~~sql
CREATE TABLE cache_deletion_request (
    request_id UUID PRIMARY KEY,
    tenant_reference VARCHAR(100) NOT NULL,
    resource_reference VARCHAR(160) NOT NULL,
    scope_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(100) NOT NULL,
    restriction_generation BIGINT NOT NULL,
    request_state VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ
);
~~~

### 25.2. Adapter Outcomes

~~~sql
CREATE TABLE cache_deletion_target (
    request_id UUID NOT NULL
        REFERENCES cache_deletion_request(request_id),
    adapter_id VARCHAR(100) NOT NULL,
    cache_asset_reference VARCHAR(160) NOT NULL,
    outcome VARCHAR(50) NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TIMESTAMPTZ,
    last_verified_at TIMESTAMPTZ,
    PRIMARY KEY (request_id, adapter_id, cache_asset_reference)
);
~~~

### 25.3. Scoped Cache-Key Registry

~~~sql
CREATE TABLE cache_key_reference (
    tenant_reference VARCHAR(100) NOT NULL,
    resource_reference VARCHAR(160) NOT NULL,
    cache_asset_reference VARCHAR(160) NOT NULL,
    key_reference VARCHAR(240) NOT NULL,
    source_generation BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_reference, cache_asset_reference, key_reference)
);
~~~

This schema is **not production-ready**: it lacks authorization, policy validation, retention/holds, indexing, request identity uniqueness, secure metadata access, transactions/outboxes, key cardinality management, and adapter-specific state.

### 25.4. Transaction with Source Restriction

~~~sql
BEGIN;

UPDATE resource_lifecycle
SET state = 'USE_RESTRICTED',
    restriction_generation = restriction_generation + 1
WHERE tenant_reference = :verified_tenant
  AND resource_reference = :verified_resource
  AND state <> 'DELETED';

-- In a real design capture the new generation atomically.
-- Then write an authorized, scoped deletion request and outbox event
-- using the correct generation and transaction ownership.

COMMIT;
~~~

Pseudo-SQL shows transaction intent only. Real apps must use `RETURNING`/locking or equivalent to capture generation atomically and prevent races; this snippet omits request/outbox inserts and is incomplete on its own.

### 25.5. Do Not Record Raw PII Cache Keys

If a registry stores keys containing emails, the deletion ledger becomes a new identifier repository. Design opaque keys/references before production.

### 25.6. Timely Registry Metadata Cleanup

Once cache keys are invalidated, clean up registry entries appropriately. Yet deleting all lineage prematurely loses verification evidence and orphan-copy detection. Separate **operational mappings** from **minimal audit evidence**.

## 26. Redis Generation Gates and Atomicity Limits

### 26.1. Generation Keys

~~~text
current-generation:tenant:DEMO_A:resource:DEMO_100 = 42
cache-entry:tenant:DEMO_A:resource:DEMO_100:gen:42 = approved DTO
~~~

Generation metadata keys must stay protected and synchronized with authoritative state. Stale replica/metadata caches can undermine the gate.

### 26.2. Avoid Naive Check-Then-Set

~~~text
if currentGeneration == expected:
    SET(cacheKey, oldValue)
~~~

Two independent commands create a race: generation can change between check and `SET`.

### 26.3. Atomic Compare-and-Write Within Redis Scope

A Lua script/transaction on the right Redis node can check generation and write values atomically within Redis scope. However:

- It is not atomic with the source database.
- Redis Cluster requires keys in the same hash slot for multi-key operations.
- Replica/read consistency still needs handling.
- Scripts do not replace authorization and lifecycle ledgers.
- Errors/timeouts still leave `UNKNOWN` outcomes needing checks.

### 26.4. Generation Markers and Redis Outages

If Redis is unavailable, services must not fall back to raw local caches lacking restriction checks. Read directly from the authoritative source per policy, or fail safe by denying/deferring sensitive operations.

### 26.5. Do Not Delete Tombstones Too Early

If tombstones expire before old events/refill commands are processed, data can resurrect. Tombstone retention must match the **max replay/restore/late-message horizon**, not an arbitrary day count.

### 26.6. Bugs When One Resource Has Multiple Field Scopes

A lifecycle generation may be resource-wide or per category/purpose. Designs must clarify this to avoid invalidating too broadly or missing a multi-field cached projection.

## 27. Java/Spring Boot: Coordinating Restriction and Invalidation

### 27.1. Request Types

~~~java
record CacheDeletionCommand(
    String tenantReference,
    String resourceReference,
    String scopeReference,
    String requestReference
) {}

record CacheDeletionAccepted(
    String requestReference,
    String currentState
) {}
~~~

Never trust tenant from requests as proof of rights; verify identity/resources server-side.

### 27.2. Authoritative Restriction

~~~java
// Spring-style pseudocode: repositories, policies and transactions
// require concrete application implementations and integration tests.
@Transactional
public CacheDeletionAccepted restrictAndSchedule(
        AuthenticatedActor actor,
        CacheDeletionCommand command) {

    var scope = deletePolicy.requireScopedPermission(
        actor, command.resourceReference(), command.scopeReference());

    var newState = lifecycleRepository.restrictAndBumpGeneration(
        scope.verifiedTenant(),
        scope.verifiedResource(),
        scope.verifiedFieldPurposeScope()
    );

    outboxRepository.insertIdempotently(
        command.requestReference(),
        newState.tenantReference(),
        newState.resourceReference(),
        newState.generation(),
        "CACHE_INVALIDATION_REQUIRED"
    );

    return new CacheDeletionAccepted(
        command.requestReference(), "INVALIDATION_PENDING");
}
~~~

Ensure source updates and outbox inserts share one transaction if in the same DB. Across separate DBs, use other coordination/reconciliation mechanisms. This is not compile-ready code.

### 27.3. Adapter Consumer

~~~java
public void onInvalidationEvent(CacheInvalidationEvent event) {

    if (invalidationLedger.alreadyProcessed(event.id())) {
        return;
    }

    var current = lifecycleRepository.readCurrentState(
        event.tenantReference(), event.resourceReference());

    if (event.generation() < current.generation()) {
        // Keep current restrictions; never roll back to older state.
        invalidationLedger.recordStaleEvent(event.id());
        return;
    }

    var result = cacheDeletionAdapter.invalidateScoped(
        event.tenantReference(),
        event.resourceReference(),
        event.scopeReference(),
        current.generation()
    );

    invalidationLedger.recordOutcome(event.id(), result);
}
~~~

**Watch out:** Stale events may still require cleaning keys of older generations. The example blocks rolling back generations; production must clean old versions/aliases per lineage rather than returning without cleanup.

### 27.4. Evicting via CacheManager

~~~java
public void evictKnownSummaryKey(
        CacheManager cacheManager, String scopedKey) {

    Cache cache = cacheManager.getCache("orderSummary");

    if (cache == null) {
        throw new IllegalStateException("Cache asset unavailable");
    }

    cache.evict(scopedKey);
}
~~~

This is a single-cache-asset primitive. It **does not cover** Redis/ORM/CDN/other local instances, verify read paths, or touch sources. Attach outcomes to the ledger per contract.

### 27.5. `@CacheEvict` Eviction and Transaction Timing

Do not assume `@CacheEvict` (post-method) automatically equals post-commit of the authoritative transaction. Verify ordering/proxies and use explicit outboxes or transaction synchronization where needed.

### 27.6. Method-Level Authorization

Never serve raw data via `@Cacheable` if authorization sits inside the method body where cache hits bypass it. Separate external policy gates from narrowly scoped caches.

### 27.7. APIs Must Not Prematurely Claim Completion

~~~json
{
  "requestReference": "DEMO_DELETE_01",
  "state": "INVALIDATION_PENDING"
}
~~~

While adapters remain unverified, return `ACCEPTED`/`PENDING` per design for tracking; never set `VERIFIED` merely upon enqueueing an event.

## 28. Error Handling, Retries, and Protecting Data During Deletion

### 28.1. Failure Modes

| Failure | Risk | Handling |
|---|---|---|
| Source update fails | Permissions stay open | Do not report restriction succeeded |
| Outbox insert fails | No invalidation emitted | Roll back if in same transaction |
| Event publish fails | Stale caches remain | Durable retries and read guards |
| Cache backend unavailable | Cannot clear keys | Safe defer/deny on read paths |
| Local instance offline | Missed event | Generation checks/reconciliation |
| CDN purge timeout | Unknown propagation | Retries, scoped evidence |
| Incomplete registry | Missed keys | Inventory/reconciliation |
| Replica lag | Stale reads | Current restriction guards |
| Consumer crashes post-delete | Lost ACK | Idempotent retries |
| Old snapshot restored | Resurrects keys | Reconcile ledger before reads |
| Mis-scoped request | Wrong tenant cleared | Verified actor/resource bindings |
| Cache stampede | DB overload after mass invalidation | Rate limits/bulkheads without failing open |
| Offline provider copy | Cannot verify directly | Explicit deferred/unknown |

### 28.2. Retries Must Not Re-Emit Raw Data

Deletion events and logs should contain references/generations, not original customer payloads. Retry queues carrying raw data turn the deletion pipeline itself into a copy generator.

### 28.3. Circuit Breakers and Fallbacks

When caches fail, fall back to source reads **only if** actor/record/purpose policy still permits it. Never fall back to stale cached snapshots when enforcing use restrictions.

### 28.4. Zero Delete Count Is Not Always an Error

Keys may have expired, evicted earlier, or never existed. Idempotent adapters may return `NOT_FOUND`. Yet if scopes/key indexes are broken, it may indicate missing coverage. **Reconcile against sources, known key registries, and read paths.**

### 28.5. Handling Mid-Run Cancellations

If a worker stops mid-way across adapters, the ledger keeps `PARTIAL`, resuming from recorded outcomes rather than creating a broader-scoped request simply because a step failed.

### 28.6. Error Observability Without Raw Data

Log safe request IDs, cache asset, protected tenant reference, generation, reason code, timing, retries, and policy. Never dump cache entries when adapters throw exceptions.

## 29. Retention and Deletion of Cache Persistence/Backups

### 29.1. Logical Cache vs. Persistent Artifacts

Some backends span multiple layers:

~~~text
Serving keyspace
Memory allocator
Replica buffers
Persistent snapshot / AOF / RDB
Provider-managed backups
Crash dumps / diagnostics
External copies / exports
~~~

Deleting keys typically affects the immediate logical keyspace; remaining layers carry different semantics and retention. Never claim physical erasure without corresponding evidence.

### 29.2. Backup Restores Can Resurrect Data

~~~mermaid
flowchart TD
    A["Snapshot at T1 with old cache entry"] --> B["Isolated restore"]
    L["Current deletion/restriction ledger at T2"] --> C["Reconciliation"]
    B --> C
    C --> D["Apply current policy, generation and revokes"]
    D --> E["Invalidate resurrected entries"]
    E --> F["Verify restricted reads denied"]
    F --> G["Open serving traffic if approved"]
~~~

### 29.3. Never Serve Directly from Unreconciled Snapshots

If a restored Redis/RDB holds deleted data, serving immediately from the snapshot leaks data even if the primary DB is clean.

### 29.4. Key Management and Crypto-Erasure

If cache/persistence is encrypted, destroying keys per policy can limit recoverability, yet you must evaluate other keys, plaintext caches, replicas, dumps, and vendor copies. Never equate crypto-shredding with the whole deletion workflow.

### 29.5. Immutable Backups

Backups lacking per-record deletion can be held until valid retention expires while isolated from serving. Enforce tight restore permissions, reconciliation, and evidence; never claim bytes disappeared while snapshots exist.

### 29.6. Data Residency and Providers

Provider-managed caches/backups may span regions or replicate copies per agreement. Data maps must document recipients and service-specific deletion/restore behaviors rather than treating all managed caches identically.

## 30. Evidence, Metrics, and Scoped Deletion SLOs

### 30.1. Useful Metrics

| Metric | Explanation |
|---|---|
| Cache deletion requests | Count by approved scope/reason |
| Propagation lag | Source restriction to adapter ACK |
| Verified stale read count | Which read paths still return old copies |
| Invalidation failure rate | Failures by adapter/backend |
| Retry backlog | Overdue pending operations |
| Orphan cache key count | Keys lacking valid lineage/references |
| Local instance coverage | Which instances adopted new generation |
| CDN purge coverage | Verified edge/target reach |
| Refill-after-deletion findings | Source/cache repopulation incidents |
| Policy generation drift | Which services/caches hold old generations |
| Restore reconciliation results | Any read paths opened before cleanup |
| Unverified copies | Unverified browsers/offline/providers |
| Tombstone retention review | Which restriction markers need retention/removal |
| Cache hits on restricted resources | Policy bypass risk |
| Raw values in logs | Secondary leakage |
| Test coverage by cache asset | Which assets have real tests |
| Read-path authorization failures | Out-of-scope access attempts |
| Cleanup verification lag | Which targets haven't met required outcomes |

### 30.2. SLOs Must State Exact Guarantees

Internal goals might state "from when restriction takes effect, internal serving APIs stop returning prohibited raw values," paired with separate SLAs for distributed invalidation and backup retention. Never blend **logical stop-serving deadlines** with **physical backup purge deadlines**.

### 30.3. Do Not Put Raw IDs in Metric Labels

Key counts can be huge and IDs linkable. Label only with cache asset, reason code, policy version, and severity; keep resource references inside protected audits if genuinely needed.

### 30.4. Illustrative Audit Evidence

~~~json
{
  "eventType": "CACHE_DELETION_OUTCOME",
  "deletionReference": "DEMO_DELETE_01",
  "resourceReference": "DEMO_ORDER_A",
  "policyVersion": "CACHE_DELETE_V1",
  "restrictionGeneration": 42,
  "cacheAsset": "order_summary_redis",
  "outcome": "INVALIDATED_VERIFIED",
  "observedBoundary": "authorized_order_summary_api",
  "rawPayloadInEvidence": false,
  "unverifiedTargets": [
    "offline_browser_copy"
  ]
}
~~~

With only an adapter ACK, never report `INVALIDATED_VERIFIED` unless verified per definition.

### 30.5. Coverage Requires a Denominator

A passing Redis test does not verify local caches, CDNs, mobile, or RAG. Report **number of cache assets, adapters, read paths, versions, and sinks verified**, plus unverified classes.

### 30.6. Do Not Collect Raw PII to Prove Deletion

Use synthetic markers in tests, safe references in production audits, and observe source states/read-path behavior with minimized evidence. Deletion ledgers must not become a new raw repository.

## 31. Policy-as-Code: Scoped and Lifecycle-Aware Delete Cache

This illustrative policy connects sources, cache assets, actions, owners, and evidence. It is **not runnable configuration**.

~~~yaml
policy_id: CACHE_DELETE_ORDER_CONTACT_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data deletion
lesson: Delete cache
owner: customer_data_platform_owner
approval_state: NEEDS_REVIEW

scope:
  source_asset: commerce.customer_contact
  classified_categories:
    - PERSONAL_CONTACT
    - PERSONAL_LOCATION
  verified_tenant_source: AUTHENTICATED_RESOURCE_SCOPE
  affected_purposes:
    - ORDER_NOTIFICATION
    - ACTIVE_DELIVERY
  deletion_trigger_refs:
    - DATA_USE_RESTRICTED
    - APPROVED_DELETION_REQUEST
    - PURPOSE_CLOSED

use_controls:
  restriction_source: AUTHORITATIVE_LIFECYCLE_STATE
  check_current_record_scope: true
  check_current_field_purpose_permissions: true
  unknown_authorization_behavior: SAFE_RESTRICT

cache_assets:
  - id: order_summary_local
    type: IN_PROCESS
    owner: order_service
    representation: ORDER_SUMMARY_DTO
    invalidation: BROADCAST_PLUS_GENERATION_CHECK

  - id: customer_contact_redis
    type: DISTRIBUTED_KV
    owner: customer_data_service
    representation: SCOPED_CONTACT_REFERENCE
    invalidation: TARGETED_KEYS_AND_GENERATION

  - id: order_response_edge
    type: HTTP_EDGE
    owner: api_platform
    representation: APPROVED_RESPONSE
    invalidation: SCOPED_PURGE_WHEN_APPLICABLE
    shared_sensitive_cache: DISALLOWED

  - id: ai_ticket_context
    type: RETRIEVAL_RESULT
    owner: support_ai_platform
    representation: APPROVED_TICKET_EXCERPTS
    invalidation: DOCUMENT_AND_POLICY_VERSION

deletion:
  authoritative_generation_required: true
  durable_outbox_required: true
  idempotency_required: true
  block_stale_cache_refill: true
  per_adapter_outcomes_required: true
  retry_and_escalation_policy_ref: CACHE_DELETION_RETRY_V1
  reconcile_after_restore: true
  tombstone_retention_policy_ref: DELETION_LEDGER_RETENTION_V1
  backup_retention_policy_ref: CACHE_BACKUP_RETENTION_V1
  legal_hold_evaluation_required: true

audit:
  record_source_restriction: true
  record_adapter_enforcement_outcome: true
  exclude_raw_personal_values: true
  report_unverified_targets: true

tests:
  require_synthetic_fixtures: true
  include_wrong_tenant: true
  include_cache_refill_race: true
  include_out_of_order_events: true
  include_restore_reconciliation: true
  include_local_redis_cdn_paths: true
  include_late_offline_clients: true

review_triggers:
  - NEW_CACHE_ASSET
  - NEW_FIELD_OR_REPRESENTATION
  - NEW_PROVIDER_OR_REGION
  - NEW_SOURCE_READ_PATH
  - KEY_SCHEMA_CHANGE
  - CACHE_LIBRARY_CHANGE
  - REPLICATION_OR_BACKUP_CHANGE
  - PURPOSE_OR_RETENTION_CHANGE
  - SECURITY_INCIDENT
~~~

### 31.1. `NEEDS_REVIEW` Is Not Authority to Deploy

Policy refs/enums are illustrative. Deployment requires owner reviews, implementation mappings, tests, and effective configuration.

### 31.2. Separate Rules from Enforcement

Having `cache_asset=redis` in YAML does not make Redis keys disappear. Enforcement requires live adapters, message delivery, source read guards, and verification.

### 31.3. Policy Version Changes

When newly cached fields, representation changes, or CDNs are added, update cache inventories and deletion plans. Never let new fields sit in an "unknown cache" deemed out of scope.

### 31.4. Backups and Tombstones Have Separate Policies

Tombstones may need to survive to block replays even after raw content qualifies for deletion. Evaluate their retention separately rather than picking convenient TTLs.

### 31.5. Unknown Does Not Equal Verified

Unresponsive providers or offline browsers must appear in evidence as `DEFERRED`/`UNVERIFIED`; never flip them to `VERIFIED` merely because time elapsed.

## 32. Cache Deletion Test Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| C01 | Delete known summary key | API returns no old version |
| C02 | Key already past TTL | Idempotent `NOT_FOUND`, no raw recreation |
| C03 | Redis `DEL` returns success | Does not claim backup physical erasure |
| C04 | Entry populated post-delete by in-flight reader | Old data not served |
| C05 | Assignment revoked while cache hit exists | Old actor denied |
| C06 | Key contains order ID only across two tenants | Scope bug caught; no cross-tenant leak |
| C07 | Local cache across three pods | All active read paths drop old entry |
| C08 | Instance offline when pub/sub event fires | Rejoins using new generation |
| C09 | Redis replica lag | Sensitive reads cannot hit stale replica against policy |
| C10 | Cache warmer runs post-deletion | Does not populate restricted raw data |
| C11 | Outbox publish interrupted | Retries/reconciliation preserve invalidation |
| C12 | Two duplicate invalidation events | Idempotent, never lowers generation |
| C13 | Generation 40 event arrives after 42 | Never rolls back to 40 |
| C14 | Write-behind pending write before delete | Does not recreate deleted source |
| C15 | CDN purge incomplete | Reports `PARTIAL`, origin policy still blocks |
| C16 | Download link issued pre-revocation | Permissions not extended out of scope |
| C17 | Browser CacheStorage keeps old response | Cleaned where possible; offline gap stated |
| C18 | ORM L2/cache entry from bulk SQL | Adapters/guards block stale reads |
| C19 | Search results and index hold field | Both index and result cache evaluated |
| C20 | Report export in object storage | Redis metadata delete not treated as file delete |
| C21 | RAG retrieval cache holds tenant B | Tenant A receives no tenant B chunks |
| C22 | AI completion cache key lacks scope | Outputs not reused across mismatched permissions |
| C23 | Retention still covers another purpose | Restricts purpose X, preserves valid purpose Y |
| C24 | Active legal hold | Never deletes against hold; blocks unrelated uses |
| C25 | Restore pre-deletion snapshot | Reconciles prior to serving |
| C26 | Cache backend down | Safe fallback per action/policy |
| C27 | Wrong actor deletes other tenant's cache | `DENY` without harming that tenant's entries |
| C28 | Cache key holds raw email | Caught in schema/metadata review and migrated |
| C29 | Delete request spans multiple adapters | Scoped per-adapter outcomes |
| C30 | Registry missed one key | Reconciliation catches coverage gap |
| C31 | Event/DLQ contains raw payload | No sensitive copies created during retries |
| C32 | Physical erasure verification limited | Scope/limitations reported truthfully |
| C33 | Positive use after valid update | Fresh approved DTO served |
| C34 | Fake test/log data | Synthetic markers not leaked |
| C35 | Policy version upgraded | Legacy namespaces stop serving against policy |
| C36 | Whole-DB key delete out of scope | Broad flushes blocked for subject operations |

### 32.1. Testing Only `DEL` Is Insufficient

A command return of `1` proves **the primitive was called**, not read behavior across all paths. Call protected APIs/consumers directly and verify data stays absent.

### 32.2. Two Testing Categories

- **Correctness:** Caches return fresh data after updates.
- **Privacy/restriction:** Caches never return restricted data to unauthorized actors/purposes, even after races, reloads, retries, or restores.

### 32.3. Positive Tests Are Essential

A system returning `403` to everyone leaks nothing yet fails its use case. Verify legitimate actors still receive **fresh, minimal, authorized data**.

## 33. Gherkin: Lifecycle Safety Properties

~~~gherkin
Feature: Delete cache without serving restricted data

  Scenario: Deleted contact is not returned from Redis cache
    Given tenant A has a synthetic customer contact record
    And a scoped Redis cache entry exists
    When a verified deletion restriction takes effect
    Then the cache entry is invalidated according to policy
    And the restricted contact is not served by authorized read paths

  Scenario: A concurrent reader cannot repopulate old data
    Given reader R read source version one before deletion
    When deletion advances restriction generation to two
    And reader R tries to populate the cache with version one
    Then the stale population is rejected or made unreachable
    And subsequent reads do not disclose version one

  Scenario: Revoked partner cannot use local cache
    Given partner A was assigned order A
    And an application instance cached order A destination
    When order A is reassigned to partner B
    Then partner A cannot read the old destination from local cache

  Scenario: A duplicate delete event is safe
    Given an invalidation for generation forty-two was processed
    When the same event is delivered again
    Then processing remains idempotent
    And an older value is not restored

  Scenario: An old event cannot roll back generation
    Given source restriction generation is forty-two
    When a delayed event with generation forty arrives
    Then current restriction generation remains forty-two
    And no stale entry becomes accessible

  Scenario: Restored cache cannot expose deleted values
    Given snapshot T1 contains a synthetic cached contact
    And that contact is restricted at time T2
    When the cache is restored from T1 in isolation
    Then current restriction ledger is reconciled
    Before user requests can read restored cache content

  Scenario: Legal hold does not authorize general cache reads
    Given raw evidence is retained under a scoped legal hold
    When an unrelated support actor requests a cached copy
    Then the read is denied
    And the preservation obligation is not deleted by cache cleanup

  Scenario: A permitted summary remains available
    Given customer A owns an active order
    And current policy permits order status summary
    When its old cached summary is invalidated after status update
    Then a new approved summary may be generated
    And unnecessary personal contact fields are absent
~~~

### 33.1. Gherkin Is Not Execution Evidence Yet

Wire steps to real DBs/Redis/local caches/recipient endpoints with fake clocks or controlled concurrency. A plain scenario text file does not prove production behavior.

### 33.2. Preparing Synthetic Tests

Use fake tenants A/B, fake subject/resource refs, searchable raw markers, and source versions. Never use real customer data to test deletion.

## 34. JUnit/Integration Tests: Controlling Races Instead of `sleep`

### 34.1. Testing Stale Repopulation

Do not insert `Thread.sleep` hoping threads align. Use **latches/barriers** or deterministic integration hooks to enforce ordering:

~~~text
Thread Reader: cache miss -> read v1 -> WAIT
Thread Deleter: restrict source -> bump generation -> invalidate -> SIGNAL
Thread Reader: attempt cache fill with v1
Assertion: v1 cannot be served from any protected read path
~~~

### 34.2. Test Coordination Pseudocode

~~~java
// Illustrative pseudocode: test harness implements these controls.
@Test
void staleReaderCannotRefillAfterDeletion() {
    var fixture = syntheticOrderFixture();
    var reader = testHarness.pauseAfterSourceRead(fixture.orderId());

    var deletion = lifecycleService.restrictAndSchedule(
        fixture.authorizedDeleteActor(),
        fixture.deletionCommand());

    testHarness.processInvalidations(deletion.requestReference());
    reader.resumeCachePopulate();

    assertThat(cacheReader.readRestrictedContact(
        fixture.orderId(), fixture.oldPartnerActor()))
        .isDenied();
}
~~~

Fixture/`testHarness`/`cacheReader` classes lack implementations here; this is an integration specification, not standalone runnable code. Real tests must drive actual sources, caches, and timing.

### 34.3. Testing Redis with Isolated Instances

A Redis test should:

1. Seed synthetic entries under real cache keys.
2. Confirm read paths return approved values pre-restriction.
3. Restrict the authoritative source and emit invalidation.
4. Verify Redis keys/read paths no longer serve old values.
5. Run in-flight fills and event retries.
6. Verify zero reappearance.
7. Test persistence/restores separately where applicable.

### 34.4. Do Not Mock Redis `DEL` Alone

A passing mock proves the service called a method—it reveals nothing about Redis Cluster/replicas, serializers, actual key expressions, or cache-manager configs. Combine unit and integration tests.

### 34.5. Testing Spring `@Cacheable`

Cache-hit paths can skip method bodies and policy checks if poorly designed. Test actor A accessing a key, getting revoked, and requesting the same key again; assert the policy gate blocks. Verify self-invocation/proxies and transaction ordering.

### 34.6. Testing Inactive Adapters

A non-running adapter returning `NOT_FOUND` can trigger false PASSes. Require a **sink activation check**: pre-delete, seed and verify the entry actually exists/reads in test scope; only post-delete verify absence.

### 34.7. Testing Multiple Endpoints

An entry might vanish from `/orders/summary` yet remain on `/support/contact` or GraphQL queries. Follow the data map across all read paths.

### 34.8. Testing Logs/Evidence

Failure-path tests must not print raw values into CI, APM, SQL logs, or retry events. Use synthetic markers and verify safe event collectors.

## 35. Real-World Operations: Runbook When Caches Hold Deletable Data

### 35.1. Before Deleting

- Verify trigger and authority.
- Determine subject/resource/tenant/field/purpose scope.
- Check current source state, retention, and active holds.
- Identify cache assets and key/namespace mappings.
- Determine time-critical restriction semantics.
- Assess system load under bulk invalidation.
- Prepare rollback plans **that never restore prohibited raw data**.
- Define report recipients and incident escalation.

### 35.2. During Execution

1. Commit source restriction and generation if applicable.
2. Ensure read paths enforce current permissions.
3. Emit durable invalidation events.
4. Clear/invalidate scoped local/Redis/HTTP/CDN/result caches.
5. Block cache warmers and write-behind from resurrecting stale data.
6. Monitor per-adapter outcomes and retries.
7. Maintain scoped backup/hold obligations.
8. Keep raw data out of notifications and logs.

### 35.3. After Execution

- Test read APIs across different actors and purposes.
- Run controlled synthetic stale-repopulation tests where feasible.
- Inspect read replicas/caches across clusters.
- Confirm CDN purge/revocation scope.
- Assess browser/mobile offline gaps.
- Reconcile source, search/AI, and exports where linked.
- Verify restore plans against resurrection.
- Save audits distinguishing confirmed vs. unverified items.
- Schedule follow-up for failed/unknown adapters.

### 35.4. Handling Cache Stampedes Caused by Deletion

Large purges can spike DB load. Apply rate controls, bulkheads, request coalescing, scoped prewarming of **still-permitted data**, and capacity planning. Never temporarily disable authorization or restore restricted raw copies to reduce latency.

### 35.5. Never Use Availability Incidents to Override Privacy

If the source goes down, applications must not fall back to stale sensitive caches just to stay up, unless policy defines safe degraded behavior for data genuinely still permitted. Non-sensitive fields may use separate degraded modes.

### 35.6. On Confirmed Exposure

If deleted data still surfaces from cache:

1. Identify the read path and actors/recipients exposed.
2. Restrict further serving via policy/source guards.
3. Preserve minimal, scoped evidence.
4. Find root cause: race, stale replica, legacy namespace, CDN, browser, or replay.
5. Assess copies, recipients, retention, and incident obligations per authoritative workflow.
6. Fix the design and add regression tests.
7. Report verified facts and remaining unknowns.

## 36. Case Study: Deleting Cached Contacts After Order Completion

### 36.1. System

An Order Platform includes Orders DB, Redis, two Order Service pods using Caffeine, a Delivery Partner API, CDN, Notifications, Search, an Event Broker, Backups, and AI Support.

### 36.2. Data

~~~text
tenant_id
order_id
customer_id
customer_email
recipient_phone
shipping_address
order_status
delivery_assignment
purpose
~~~

During delivery, partners view minimal fields of assigned active orders. Once the assignment ends, reading raw destinations is restricted per policy, even though Orders DB validly retains data for another purpose.

### 36.3. Flawed Legacy Design

- Redis cache keys use customer emails.
- Each pod's local cache stores the entire `CustomerEntity`.
- Order Service deletes only the Redis key after delivery completes.
- A pre-completion cache-miss reader writes raw fields back to Redis.
- CDN cache retains old JSON responses.
- Notification worker retries events holding old contacts.
- Search index keeps autocomplete entries.
- Restoring Redis RDB reopens pre-deletion keys.
- Support AI retriever caches keep chunks with addresses.
- Audit logs raw email to "confirm deletion."

### 36.4. Target Flow

~~~mermaid
flowchart TD
    A["Delivery completed / approved restriction"] --> B["Verify tenant, order, purpose and active holds"]
    B --> C["Commit current use restriction + generation"]
    C --> D["Durable invalidation outbox"]
    D --> E["Local Caffeine + Redis eviction"]
    D --> F["CDN / HTTP purge or disallow cache"]
    D --> G["Search / AI cache invalidation"]
    D --> H["Event/retry population guard"]
    E --> I["Scoped read-path verification"]
    F --> I
    G --> I
    H --> I
    I --> J["Ledger: verified, deferred, unknown"]
    J --> K["Restore reconciliation + copy lifecycle"]
~~~

### 36.5. Minimization Goals

- Order Summary carries only `orderId`/`status`.
- Delivery Destination uses minimal refs/fields while assignment is active.
- Notifications send via trusted services rather than broadcasting raw emails across systems.
- BI receives aggregates, never raw addresses.
- Cache keys use opaque identifiers, never raw contacts.
- AI context excludes addresses unless support cases genuinely require them.

### 36.6. Revoke Before All Caches Finish Cleaning

Once delivery purpose ends, the **policy gate blocks Partner A from reading destinations** even if one pod still holds a stale cache entry. Adapters finish cleaning stale entries per ledger.

### 36.7. Blocking In-Flight Readers

Readers that loaded v1 before restriction can populate caches only if current generation/policy allows. V1 entries must become unreachable under current-generation keys and blocked by controlled read paths.

### 36.8. Blocking Stale Workers

Notification workers receiving old events must check effective purpose and resource state before using raw fields. Event replays must not recreate contact caches post-deletion.

### 36.9. Backup Restore

An old Redis snapshot restores into isolation. The system reconciles the current restriction ledger, invalidates stale keys, and tests read paths before opening serving.

### 36.10. Evaluating Results

Look beyond Redis key counts. Verify **old partner DENY, active authorized workloads still function, minimized fields, zero stale repopulation, adapter acknowledgments, restore tests, and offline gaps**.

## 37. Common Mistakes in Delete Cache

| Mistake | Consequence | Fix |
|---|---|---|
| TTL is sole deletion plan | Raw used until TTL ends | Active invalidation/revalidation |
| LRU treated as privacy deletion | Fails to target exact subjects | Policy-triggered deletion |
| Key `DEL` means all bytes gone | Backups/AOF remain | Evidence scope, persistence plan |
| Only clearing Redis | Local/CDN/browser stay stale | Cache inventory and adapters |
| Cache-aside ignores refill races | Data resurrects | Generations/tombstones |
| Source deleted while prewarm runs | Cache recreates raw | Population guards |
| Invalidation over best-effort pub/sub | Offline instances miss | Durable events/version gates |
| Event ACK equals deletion complete | Adapters haven't processed | Per-adapter outcomes |
| No tenant in keys/lookups | Cross-tenant leaks | Verified scopes |
| Using email as key | Raw PII in logs/metadata | Opaque references |
| Changing key prefix is enough | Old namespace remains | Migration/cleanup |
| `FLUSHALL` for one customer | Availability/cross-tenant impact | Targeted invalidation |
| Single `SCAN` guarantees clean | Races/topology/duplicates | Registry + reconciliation |
| Auth check inside cached method | Cache hits bypass code | Auth gates outside `@Cacheable` |
| `@CacheEvict` treated as distributed protocol | Covers only one cache manager | Adapters/orchestrators |
| Evict pre-commit then DB rolls back | Cache/source inconsistency | Transaction/outbox design |
| Ignoring old event generations | Reverts stale cache state | Monotonic version semantics |
| Write-behind flushes after delete | Recreates source | Tombstone/version guards |
| Checking only HTTP response post-delete | Async/CDNs unverified | Multi-path tests |
| `Cache-Control` solves stored bytes | Old client copies stay | Scope/offline limitations |
| Signed URL stays valid | Origin reloads raw | Revoke/expiry/auth |
| Clearing search cache equals clearing index | Raw index docs remain | Index lifecycles |
| Clearing embedding cache deletes all AI data | Provider/eval copies stay | AI data maps |
| Legal hold means `READ_RAW` | Out-of-purpose use | Separate preserve vs. use decisions |
| Wait for backup bytes before blocking API | Data keeps leaking | Logical restriction first |
| Backup restore skips policy recheck | Resurrection | Reconciliation gates |
| Audit logs raw to prove deletion | Creates new leaks | Safe audit references |
| Single Redis `NOT_FOUND` = overall PASS | Coverage missing | Asset/path inventory |
| Non-idempotent deletes | Retries break other data | Request/generation binding |
| Missing positive tests | System DENYs valid uses | Verify valid workflows |

## 38. Hands-On Exercise: Designing Verifiable Cache Deletion

**Scenario:** A platform has Orders DB, Spring Boot, Redis, Caffeine across multiple pods, CDN, customer browsers, Search, Kafka, Notifications, and RAG. Once an order finishes delivery, policy requires stopping disclosure of certain contact fields to delivery partners.

### 38.1. Tasks

1. Define purpose/source/fields/actors and the effective restriction event.
2. Build a cache inventory with owners, value schemas, keys, TTLs, replicas, and backups.
3. Separate caches needing invalidation from source data validly retained.
4. Design opaque key namespaces scoped by tenant/resource/purpose/schema version.
5. Describe read-path authorization independent of cache hits.
6. Design authoritative generation/restriction records.
7. Map outboxes, events, adapters, ledgers, and verification.
8. Select controls blocking concurrent stale refills.
9. Handle write-behind/prewarming and old event replays.
10. Write properly scoped Spring cache eviction pseudocode.
11. Write adapter invalidation flows for Redis/local/CDN/search/RAG.
12. Define when adapters report `ACK`, `VERIFIED`, and `UNKNOWN`.
13. Design retries/idempotency and partial completion.
14. Handle legal holds/multiple purposes without harming valid sources.
15. Specify limitations of browser/mobile offline copies.
16. Write a restore test from an old Redis snapshot.
17. Use synthetic markers for API/log/queue tests.
18. Propose SLOs/metrics and evidence with coverage denominators.
19. Write an incident runbook for when an old partner still sees addresses.
20. List what **cannot be proven by Redis `DEL`**.

### 38.2. Authorization Approach

~~~text
Actor: Partner A
Resource: assigned order X
Action: READ_DELIVERY_DESTINATION
Purpose: ACTIVE_PHYSICAL_DELIVERY
Allowed only while verified active assignment and required state hold

When purpose ends:
  - Restrict read at authoritative policy gate
  - Advance restriction generation
  - Publish durable invalidation event
  - Purge scoped local/Redis/CDN/search/AI representations
  - Prevent cache warmer/late reader from using old generation
  - Reconcile and verify outcomes
  - Report offline/unverified copies separately
~~~

### 38.3. Recommended Test Suite

~~~gherkin
Feature: Cache deletion after delivery purpose ends

  Scenario: Revoked partner cannot use cached destination
    Given partner A had approved access to order X
    And an old cached destination exists
    When delivery purpose for partner A ends
    Then partner A cannot read destination from the current API

  Scenario: Concurrent reader cannot recreate restricted cache
    Given a reader loaded old value before restriction
    When restriction generation advances
    And the reader tries to fill the cache
    Then the old value cannot become readable

  Scenario: A restored snapshot does not undo a deletion
    Given snapshot T1 contains old contact cache
    And current ledger records restriction at T2
    When snapshot T1 is restored in isolation
    Then current restrictions are applied before serving

  Scenario: A valid customer can still see order status
    Given customer A owns order X
    And order status viewing is still approved
    When old cached summary is invalidated
    Then fresh order status summary is available
    And raw contact is not included
~~~

### 38.4. Acceptance Criteria

- Scope/policy approved and matched to categories.
- Source restrictions enforced per current state.
- Cache key/value schemas minimize raw exposure.
- Races/replays/restores tested in isolated environments.
- Ledger records per-adapter verification statuses.
- Browser/offline/backup limits explicitly stated.
- Logs/evidence exclude unneeded raw PII.
- Both positive and negative tests present.
- Physical erasure never claimed where unobservable.

## 39. Delete Cache Implementation Checklist

- [ ] Identified source of truth and subject/store rights.
- [ ] Distinguished correctness invalidation from privacy deletion/restriction.
- [ ] Approved purpose, field, tenant, actor, resource, and lifecycle scopes defined.
- [ ] Never cache full entities when minimal field projections suffice.
- [ ] Cache assets inventoried with owners, key/value schemas, and read paths.
- [ ] In-process, ORM, Redis, CDN, browser, search, and AI caches all accounted for.
- [ ] Keys contain no raw emails/phones/addresses/secrets.
- [ ] Keys/lookups include appropriate tenant/representation scoping.
- [ ] Cache hits never bypass current business authorization.
- [ ] TTLs never replace active invalidation or revocation.
- [ ] Generation/version/tombstone strategy prevents refills.
- [ ] Tombstones carry scoped retention and IAM rather than living forever.
- [ ] Source restrictions/deletions processed authoritatively.
- [ ] Originals under valid retention/holds are never deleted mistakenly.
- [ ] Outboxes/CDC or reliable mechanisms propagate invalidations.
- [ ] Events carry references/generations, never full raw payloads.
- [ ] Consumers are idempotent and never roll back current generations.
- [ ] Pending write-behind and cache warmers obey current lifecycles.
- [ ] All application instances enforce revalidation or durable coverage.
- [ ] Redis `DEL`/`UNLINK` treated strictly as logical keyspace operations.
- [ ] `SCAN`/`FLUSHALL` never cited as scoped deletion proof.
- [ ] Redis replicas, persistence, snapshots, and backups evaluated separately.
- [ ] Spring eviction keys match keys produced by `@Cacheable`.
- [ ] Transaction commit/outbox ordering tested.
- [ ] ORM L1/L2/query caches and direct SQL changes have invalidation plans.
- [ ] HTTP `Cache-Control`/`Vary`/CDN purges tested against live topology.
- [ ] Signed links/origin access revoked when needed.
- [ ] Browser/service worker/mobile offline lifecycles and limits disclosed.
- [ ] Search indexes and query caches kept distinct.
- [ ] RAG retrieval/embedding/completion caches carry scope/policy versions.
- [ ] Derived outputs undergo separate retention and deletion reviews.
- [ ] Per-adapter outcomes separate `ACK`, `VERIFIED`, `PARTIAL`, and `UNKNOWN`.
- [ ] Retries/timeouts/queue failures never fail open to raw reads.
- [ ] Deletion ledgers/evidence do not become new raw PII stores.
- [ ] Backup restores reconcile current deletions/restrictions before serving.
- [ ] Negative tests cover wrong tenants, stale reads, old events, and races.
- [ ] Positive tests confirm legitimate workflows keep running.
- [ ] Tests use synthetic data and check sink activation.
- [ ] Metrics track propagation lag, stale-read findings, and coverage gaps.
- [ ] Incident runbooks cover pre-deletion data exposures.
- [ ] Physical erasure of all bytes never claimed solely from logical key deletion.

## 40. Summary

**Delete cache** is part of **Data deletion** and overall data classification/minimization policy. Systems can delete primary records while still serving old data from Redis, local caches, CDNs, browsers, search, or AI. They can also delete a key only to **repopulate stale data** via in-flight readers, stale replicas, write-behind, retries, event replays, or restores.

Principles to uphold:

1. **Distinguish objectives:** correctness invalidation, restriction, and policy-based deletion differ; never collapse everything into `DEL`.
2. **Limit data from the start:** cache exact fields/representations and scopes; avoid full entities and raw PII in cache keys, logs, or unneeded backups.
3. **Map every layer:** cache inventory doesn't stop at Redis; local, ORM, CDN, browser, search, RAG, exports, and offline copies all matter.
4. **Block at read paths:** once permissions or purposes expire, current authorization must stop serving data even while stale entries finish clearing.
5. **Prevent resurrection:** source versions, generations, tombstones, outboxes, idempotent adapters, and pre-fill/pre-publish revalidation need a real consistency model.
6. **Govern distributed execution:** record per-adapter `ACK`/`VERIFIED`/`UNKNOWN`, retry, reconcile, and never call `PARTIAL` a global success.
7. **Separate storage from usage rights:** retention/legal holds may require keeping originals without letting ordinary users keep reading raw values from caches.
8. **Backups and physical erasure have limits:** Redis `DEL`/`UNLINK` never prove bytes vanished from snapshots, replicas, provider backups, or offline devices.
9. **Test both normal and failure cases:** simulate races, duplicate/out-of-order events, permission revocations, restores, and legitimate user paths.
10. **Report within scope:** outcomes must specify assets, read paths, actors, purposes, versions, verification timestamps, and unobservable copies.

**Key takeaway:** Good Delete cache design asks not just **"how many keys were deleted?"**, but **"where could stale data still be served out of policy or reappear, which layers were invalidated, who verified the outcome, and how are unverified copies managed?"** Answers must live in **data maps, policies, source guards, cache adapters, lifecycle ledgers, tests, and execution evidence**, not merely one Redis command.
