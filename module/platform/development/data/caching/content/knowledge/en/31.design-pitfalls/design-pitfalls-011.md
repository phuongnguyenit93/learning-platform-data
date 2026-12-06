# Caching Strictly Fresh Data Without a Verification Mechanism

## 1. Design Pitfall: Calling Data "Strictly Fresh" While Checking Only Cache Hits

A payment system uses Redis to cache product prices. The Product API updates a price from 120,000 to 100,000 VND. The database has committed the new price, yet the invalidation event sits queued. A checkout request reads Redis, receives 120,000, and creates the order.

```text
10:00:00.000  DB commits price=100,000, revision=42
10:00:00.010  Outbox event PriceChanged(42) still pending
10:00:00.020  Redis returns cached price=120,000, revision=41
10:00:00.025  Checkout finalizes order at revision=41
10:00:00.100  Consumer finally receives event and deletes key
```

Redis worked normally. The cache hit was fast. TTL had not expired. The consumer processed the event shortly after. Yet checkout used a stale version inside a window disallowed by the business.

This is the design pitfall of **caching strictly fresh data without a verification mechanism**: the system declares a read must return the latest data or at least an acknowledged revision, yet the read path checks only whether an entry exists in cache. It lacks trustworthy evidence to decide whether that candidate is permitted to be served.

In the **DATA_CACHING** module, caches reduce latency and source load while controlling correctness, freshness, and capacity. This lesson belongs to **Design Pitfalls** and focuses on a critical boundary: **mandatory freshness cannot be guaranteed solely by cache hits, TTLs, or asynchronous invalidation**.

After this lesson, you will be able to:

1. Write verifiable freshness contracts per business domain.
2. Distinguish snapshot age, source version, known revision floors, and authoritative latest.
3. Spot anti-patterns where stale data slips out while dashboards stay green.
4. Choose among direct authoritative reads, revision validation, watermarks, leases, and conditional requests.
5. Design Caffeine L1/Redis L2, replicas, CDNs, and invalidation without weakening consistency contracts.
6. Guard against TOCTOU, stale fills, out-of-order events, and read-your-writes gaps.
7. Set up metrics, tests, SLOs, and runbooks showing when data is verified, rejected, or unverifiable.

## 2. "Latest" Must Be Defined Against a Verifiable Reference Point

The word "fresh" is often used too loosely. A system must answer: fresh **relative to which source, at what instant, within what scope, and under what guarantee?**

| Contract | Meaning | Example |
| --- | --- | --- |
| **Bounded staleness** | Data may lag by at most an approved window | Catalog may lag up to 30 seconds |
| **Read-your-writes** | After a caller writes revision N, the caller's subsequent read sees at least N | Admin updates a price then views it |
| **Monotonic reads** | A caller never sees a lower revision than one already observed | Session reads revision 18 and never regresses to 17 |
| **Known-version minimum** | Read must meet a revision floor already known to the system | Request carries `minRevision=42` |
| **Authoritative read** | Value read from the authoritative source under a defined consistency level | Checkout fetches current quote |
| **Snapshot consistency** | A dataset is read from one consistent snapshot/transaction boundary | Multi-table report |

These contracts are not interchangeable. "No older than 5 seconds" is a time budget; "must see revision 42" is a version condition; "latest as of transaction commit" demands a concrete consistency boundary.

### 2.1. Ask "Latest as of When?"

Suppose an API reads revision 42 at 10:00:00.100 and the source commits revision 43 at 10:00:00.101. No read system can guarantee a returned value stays the latest forever after leaving the server.

Real contracts therefore take forms such as:

- **Linearizable read:** the read appears to occur at a single point between invocation and completion, per the chosen authority.
- **Read-your-writes:** no older than the token/revision returned by the preceding write.
- **Read at least revision N:** must satisfy a concrete lower bound.
- **Consistent transaction snapshot:** all values read consistently from one transaction snapshot.
- **Bounded staleness:** may lag, yet never past an explicit budget.

Never claim an SLO of "always latest" when your stack uses async invalidation events and a 60-second TTL.

### 2.2. Freshness Is a Contract Property of the Response

A cached entry with remaining TTL may be invalid for checkout; a snapshot hours old may still satisfy a static catalog; a snapshot loaded from a replica one second ago may trail primary. Evaluate the **final response** against domain rules and available evidence rather than calling entries "fresh" based on entry age alone.

## 3. Distinguish Age, Version, and Verifiability

| Concept | Definition | What It Does Not Prove |
| --- | --- | --- |
| Snapshot age | `servedAt - loadedAt` | That no newer source write happened |
| Source commit age | `servedAt - sourceCommittedAt` of the snapshot | That the snapshot equals the latest revision |
| Invalidation lag | Time from source commit until cache tier applies event | That all readers saw the event |
| Cached revision | Revision attached to cached payload | Current authoritative revision |
| Known revision floor | Lower bound already observed by the system | That no higher revision exists awaiting event delivery |
| Authoritative latest | Revision read from authority at consistency boundary | That no write occurred after the check |
| Verification coverage | Fraction of responses/candidates with checked references | That unchecked paths are also valid |

### 3.1. Young Age Yet Already Stale

```text
Primary DB:       revision=105
Read replica:     revision=104
Redis loadedAt:   10:00:00.000
Request at:       10:00:00.500
Snapshot age:     500 ms
Actual version:   behind primary by one revision
```

If a loader reads a replica, setting `loadedAt=now` says only when the snapshot was fetched—it does not turn revision 104 into 105.

### 3.2. Old Age Yet Still the Latest Version

A catalog untouched since yesterday may still match the latest revision. High snapshot age alone does not prove wrong data. Still, if policy mandates revalidation every 5 minutes, that entry violates policy. **Version accuracy** and **policy eligibility** are separate checks.

### 3.3. Not All Revisions Are Comparable

Compare revisions only within the same logical resource, tenant, variant, and epoch/generation. Tenant A's revision 90 is not "newer" than Tenant B's revision 80. After source migrations or sequence resets, compare epochs before revisions.

## 4. Why TTL Cannot Guarantee Strictly Fresh Data

TTL answers: "How long may a cache entry live before policy expiration?" It never answers: "Did the source change?"

```text
DB revision=17, Redis revision=17, TTL=30s
DB commits revision=18 one millisecond later
Redis TTL still has 29.999s
Reader returns revision=17
```

Here TTL worked precisely as configured while violating the freshness contract.

### 4.1. TTL Only Creates Relative Retention Bounds

When sources are static and snapshots start clean, TTL bounds cache lifetime. Yet it cannot detect writes right after cache population. If contracts accept up to 30 seconds of staleness, TTL forms part of the policy; if contracts forbid stale reads post-commit, even a 1-second TTL leaves a failure window.

### 4.2. Resetting TTL Can Hide Stale Data

A job copying cache v2 into v3 with a fresh 10-minute TTL does not make the payload newer. Never reset `sourceCommittedAt`, `loadedAt`, `freshUntil`, or `staleUntil` merely because an entry was migrated or re-wrapped.

### 4.3. TTL Does Not Replace Business Expiry

Promotional prices, access grants, quotes, and tokens expire on business clocks even while cache keys remain alive. Check `businessValidUntil`/hard deadlines against authoritative rules.

## 5. Why Asynchronous Invalidation Cannot Provide Instantaneous Guarantees

Typical cache-aside invalidation:

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant O as Outbox/Broker
    participant C as Cache
    participant R as Reader
    W->>DB: Commit revision N
    DB-->>W: Commit acknowledged
    DB->>O: Event becomes available
    Note over O,C: Delivery may lag, retry, or duplicate
    O->>C: Invalidate key / advance floor
    R->>C: GET while event pending
    C-->>R: May return revision N-1
```

Outbox stops event loss between DB commit and publishing, yet does not synchronize delivery with concurrent read requests. Consumer lag, broker outages, offline pods, Redis failovers, and L1 local caches all stretch stale windows.

### 5.1. Redis DEL Does Not Clear Caffeine on Every Pod

Redis L2 is shared; Caffeine L1 is per-JVM state. A successful `DEL` confirms only that Redis dropped the key. Pod B can keep serving stale L1 entries if it missed the event or skips version checks.

### 5.2. Pub/Sub Does Not Buffer Events for Offline Subscribers

Standard Redis Pub/Sub lacks durable replay. Pods restarting mid-broadcast miss invalidations. If correctness hinges on events, add durable catch-up/reconciliation or independent read guards.

### 5.3. Consumer ACK Does Not Mean System-Wide Convergence

A consumer acknowledging an event does not prove Redis primaries, replicas, every pod's L1, and CDNs updated. Measure distinct milestones: received, applied, floor published, pod acknowledged, and response revision observed.

## 6. Anti-Pattern: Treating Cache Hits as Proof of Freshness

Misleading Spring code:

```java
@Cacheable(cacheNames = "prices", key = "#p0")
public PriceSnapshot getPrice(String sku) {
    // Method body runs only on cache miss.
    return repository.loadPrice(sku);
}
```

On cache hits, Spring Cache's interceptor returns the stored entry before entering the method body. Any revision or authorization check placed inside this method is skipped on every cache hit.

### 6.1. Dangerous Variants

| Anti-Pattern | Why It Is Insufficient |
| --- | --- |
| `cache.get(key) != null` | Proves only that an entry exists |
| `TTL > 0` | Proves only remaining storage time |
| Redis `PING` succeeds | Proves only that the endpoint responds |
| Event consumer healthy | Does not prove every reader updated |
| `loadedAt = now` | Does not prove the source snapshot is new |
| High cache hit rate | Does not measure stale responses |
| Replica query just completed | Replicas can lag |
| `@CacheEvict` invoked | Could fire pre-commit or target wrong key/region |
| Stale-while-revalidate | Intentionally serves stale during refreshes |
| Fallback to cache on error | Can return known-bad data on strict paths |

### 6.2. Never Place the Only Freshness Guard Inside the Loader

Loaders run only on misses. Guards must sit at the **read boundary before accepting any cached candidate**, or run uniformly for every response.

## 7. Pick Policies Matching Each Data Type

| Data Type | Is Staleness Acceptable? | Suitable Mechanism |
| --- | --- | --- |
| Public catalog | Within budget | TTL + invalidation + age budget |
| Displayed price | Contract-dependent | Version floor, `dataAsOf`, revalidation |
| Checkout commit price | Generally never known-bad | Authoritative quote/version + commit check |
| Inventory / reservation | Never cache-only | Atomic reservation at source |
| Permissions / ACLs | Strict revocation contract | Policy revision/lease + auth guard |
| Critical feature flags | Based on blast radius | Versioned config, bounded lease/refresh |
| Dashboards / reporting | Per snapshot | Explicit snapshot timestamp/version |
| Rate limits / idempotency | Never lose state arbitrarily | Durable/atomic store, not disposable cache |

No single TTL fits every domain. Match mechanisms to the impact of staleness, change rates, authoritative sources, and verifiability.

## 8. Choosing an Architecture When Freshness Is Mandatory

Pick mechanisms by contract and verification cost:

| Approach | Evidence Provided | Cost | Best Fit |
| --- | --- | --- | --- |
| Direct read from primary/authority | Current value at chosen consistency level | Higher than cache hits | Checkout, reservation, critical permissions |
| Cache + authoritative revision check | Candidate matches revision read from authority at check time | Extra metadata/read query | Large payloads with tiny revisions on strict endpoints |
| Cache + trusted minimum revision | Candidate meets token returned to writer/caller | Low if token/floor trusted | Read-your-writes, multi-step workflows |
| Cache + event-driven revision floor | Candidate meets highest watermark received so far | Low, yet lag-dependent | Bounded/eventual paths, hot traffic |
| Cache + bounded lease | Source grants conditional usage window | Lease/revocation management | Low-churn configs and metadata |
| Conditional validation (ETag/version) | Authority confirms representation unchanged at validation | Network/source round trip | HTTP/cache gateways, documents |
| Immutable snapshot / quote | Fixed versioned quote/snapshot per contract | Create/store versioned artifacts | Price quotes, reports, transactions |

### 8.1. Strict Paths May Skip Caching Entirely

If every checkout must confirm price and inventory at commit time, adding a Redis revision check may save little. Use caches for browsing previews, while **final commit decisions** read/validate at the source transaction or via versioned time-bounded quotes.

### 8.2. Do Not Cache When Verification Costs More Than It Saves

If every read must still hit the authority to verify revisions, caching payloads only trims network bytes or decoding CPU while keeping the main round trip. Weigh end-to-end latency, source load, and complexity—often direct reads are cleaner and safer.

### 8.3. Separate Preview Responses From Command Decisions

Checkout screens can preview a cached price, while the order-creation command carries a signed/server-validated `quoteToken` or price revision. UI previews and transaction commits follow distinct contracts; never treat a displayed price as proof it still holds.

## 9. Authoritative Sources: Check the Right Place at the Right Consistency Level

Revision checks work only when the reference comes from a trustworthy source.

```mermaid
flowchart TD
    A["Cached candidate rev=41"] --> B["Read reference"]
    B --> C{"Reference source?"}
    C -->|Primary/strong read| D["Authoritative at defined snapshot"]
    C -->|Read replica| E["May lag primary"]
    C -->|Event watermark| F["Only latest known delivered event"]
    C -->|TTL timestamp| G["No source revision evidence"]
    D --> H["Compare scope + epoch + revision"]
    E --> I["Compare only against replica guarantee"]
    F --> J["Compare against known lower bound"]
    G --> K["Cannot prove latest"]
```

### 9.1. Read Replicas Can Return Stale Data Despite Fresh Queries

A replica returns rows valid for the replica's own state. If replication lags behind primary, `SELECT revision` on a replica does not prove primary's latest revision. For strict paths:

- Read primary or use a strong consistency mode.
- Wait for the replica to reach the required watermark/LSN.
- Or reject/wait when the replica lags behind `minRevision`.

Not all replicas are automatically stale; many provide explicit consistency guarantees. **State and verify the real guarantee** instead of assuming it.

### 9.2. Separate Version and Payload Queries Can Drift

Anti-pattern:

```text
Query 1: SELECT revision FROM primary -> 42
Query 2: SELECT payload FROM replica -> revision 41
Envelope: {revision: 42, payload: old row}
```

Metadata and payload must come from **the same snapshot/consistency boundary**, or the payload must carry its own version to cross-check. Never stamp a newer revision onto an older body.

### 9.3. JPA `@Version` Is Not Automatically a Commit Timestamp

Optimistic version fields are counters/tokens—they do not indicate commit timestamps or form global cross-tenant/cross-entity sequences. For commit markers, LSNs, event sequences, or transaction snapshots, use mechanisms with explicit ordering semantics.

### 9.4. Even Authoritative Reads Have a Linearization Point

Right after a revision check passes, another writer can commit a higher revision. For standard read contracts, meeting the latest revision at check time suffices. When commands require data to stay unchanged between validation and commit, enforce transaction isolation, optimistic conditional updates, locks/fencing, or source-backed quotes.

## 10. Read-Your-Writes Using Revision Tokens

After committing, a writer can return revision 42:

```text
PUT /prices/SKU-42
  -> DB COMMIT revision=42
  <- response {revision: 42}

GET /prices/SKU-42
  -> caller sends minimum revision 42
  -> cache rev=41 is rejected
  -> read path waits/reloads until rev>=42 or returns bounded error
```

Tokens can be response fields, opaque consistency tokens, or session metadata. When callers pass tokens back, servers must bind them to tenant/resource/epoch and verify context—never letting client-supplied tokens bypass authorization.

### 10.1. Minimum Revision Does Not Mean "Latest"

If cached revision 42 satisfies `minRevision=42` even after the DB quietly committed 43 elsewhere, read-your-writes still holds. That satisfies the contract without proving global latest. Name metrics `meets_min_revision`, not `is_latest`.

### 10.2. Revision Floors Must Increase Monotonically Within an Epoch

If event 43 arrives before event 42, keep floor 43. Duplicate event 43 is a no-op. Across epoch switches, compare epochs first so sequence resets never drop floors.

### 10.3. Expired or Unsupported Tokens

If a token cannot be verified because floors/retention aged out, strict reads must never quietly ignore the token and serve arbitrary cache entries. Query the authority, return a transient consistency error, or ask the workflow to re-initialize per contract.

## 11. Known Revision Floors: Useful Yet Not Authoritative Latest

Outbox/event consumers can maintain a `knownRevisionFloor` per logical key:

```text
DB committed revision=42
Outbox event revision=42 delivered
Cache floor advanced to 42
Cached candidate revision=41
-> below floor; reject
```

This catches **known** stale copies. Yet if the DB committed 43 while event 43 is still in flight:

```text
DB primary revision=43
Event 43 pending
Known floor=42
Cached revision=42
Check 42 >= 42 -> pass
Actual primary latest=43
```

Crucial limitation: a floor is a **lower bound**, not an oracle for latest.

### 11.1. Proper Uses for Floors

- Enforcing monotonic/read-your-writes for acknowledged tokens/floors.
- Blocking stale loaders from rolling caches backward.
- Scaling read checks cheaply under heavy traffic.
- Supporting invalidation and reconciliation.

### 11.2. Never Treat Async Floors as Absolute Latest

When business rules ban any staleness post-commit, enforce synchronous write/read boundaries: authoritative checks, synchronous lease revocation, or commit tokens passed to readers. No metric naming trick turns an asynchronous watermark into a linearizable read.

### 11.3. Floors Need Safe Lifecycles

Floors can vanish via Redis evictions/failovers, short TTLs, key migrations, or stale snapshot restores. When a floor is missing, emit `verification_unknown`, reload/reconcile, or fail closed per domain—never treat missing floor `0` as "every version is fresh."

## 12. Leases: Conditional Permission to Use Data for a Bounded Window

A lease grants time-bounded permission from the authority:

```text
Authority issues:
  key = policy:tenant-A
  revision = 52
  leaseValidUntil = 10:00:30

Reader may use revision 52 before 10:00:30
provided the lease has not been revoked under the contract.
```

Leases work well when the authority either withholds conflicting writes until expiry or synchronously revokes/fences leases before writes take effect.

### 12.1. Lease TTL Alone Is Not Lease Correctness

If a writer commits edits right after issuing a 30-second lease without revoking/invalidating the lease synchronously, readers still use the old policy for 30 seconds. That is **30-second bounded staleness**, not strict freshness.

### 12.2. Clock Skew and Lease Deadlines

Timestamp-based leases must state clock authority, skew assumptions, safety margins, and behavior when time cannot be verified. Never subtract `System.nanoTime()` from Host A against Host B. Handle expired leases conservatively with zero undocumented grace periods.

### 12.3. Fail Closed When Leases Cannot Be Verified

For permissions or critical configs, if source/clock/network outages stop lease verification, never extend old usage rights indefinitely. Return degraded/error responses or require revalidation per approved business-impact policy.

## 13. Conditional Validation via ETag / Version

HTTP caches and APIs use validators:

```http
GET /catalog/SKU-42
If-None-Match: "price-rev-42"

HTTP/1.1 304 Not Modified
ETag: "price-rev-42"
```

`304` confirms the representation did not change per that validator at check time. It does not prove:

- The client still holds read permissions after an authz change.
- Tenant/currency/locale variants match.
- A business deadline has not lapsed.
- The source stayed unchanged after `304` was emitted.

### 13.1. ETags Must Represent Exact Variants

If responses vary by tenant, locale, currency, permissions, or content negotiation, validators must distinguish them. An ETag built solely from SKU risks sharing cross-context representations.

### 13.2. Conditional Validation Still Needs Authority

If an API validator checks a lagging replica, it can return `304` for stale content. ETags are never fresher than the source generating them. Strict paths must validate against an appropriate consistency boundary.

### 13.3. CDNs and Browsers Sit Outside Application Telemetry

CDNs can serve HITs without touching Spring. If contracts govern client-visible freshness, add edge logs/headers, synthetic probes, and explicit `Cache-Control` policies. Origin dashboards miss edge-served traffic.

## 14. Guards Must Execute on Every Response Path

Clean separation of lookup, validation, and response decision:

```mermaid
flowchart TD
    A["Request + identity + consistency token"] --> B["Authorize request"]
    B --> C["Read cache candidate"]
    C --> D{"Candidate usable under contract?"}
    D -->|Yes| E["Return verified/allowed snapshot"]
    D -->|No| F["Load/validate at authoritative source"]
    F --> G{"Source can meet required revision?"}
    G -->|Yes| H["Conditional cache publish"]
    H --> I["Return source snapshot"]
    G -->|No / timeout| J["Wait, bounded error or approved degrade"]
    J --> K["Record unknown / rejected outcome"]
```

### 14.1. Non-Skippable Steps

1. Authenticate principal and resource scope.
2. Read candidate from L1/L2.
3. Verify schema, tenant, logical key, variant, and epoch.
4. Verify revision per contract (min token, trusted floor, or authority).
5. Check hard validity and business deadlines.
6. Return candidate only when all mandatory checks pass.
7. Otherwise, load source within deadline/concurrency budgets or apply approved degradation.
8. Record `fresh`, `stale_allowed`, `rejected`, `unknown`, or `error` at the response boundary.

### 14.2. Keep Authorization Outside Cached Loaders

Never put the only `accessPolicy.assertCanRead(...)` inside a `@Cacheable` method body where cache hits bypass it. Run authorization on every request at the boundary, or use a dedicated security decision cache backed by tested revision/lease contracts.

### 14.3. Never Treat Null as Proof of Absence

Redis timeouts, decode failures, and source timeouts are unknown/error states. Cache negative results only on authority-confirmed `NOT_FOUND` with dedicated TTL/invalidation rules—otherwise transient errors masquerade as "resource does not exist."

## 15. Java Example: Strict Reads With Revision Authority

Using an explicit cache adapter prevents Spring Cache from returning hits before freshness checks run:

```java
import java.time.Instant;

record PriceKey(String tenantId, String sku, String currency) {}

record PriceSnapshot(
    long epoch,
    long revision,
    Instant freshUntil,
    Instant staleUntil,
    long amountMinor,
    String currency
) {}

record CacheEnvelope<T>(
    PriceKey key,
    T payload
) {}

record AuthoritativeVersion(long epoch, long revision) {}

interface PriceCache {
    CacheEnvelope<PriceSnapshot> get(PriceKey key);
    void invalidate(PriceKey key);
    void publishIfNotOlder(
        PriceKey key, CacheEnvelope<PriceSnapshot> candidate);
}

interface PriceAuthority {
    AuthoritativeVersion currentVersion(PriceKey key);
    PriceSnapshot loadAuthoritative(PriceKey key);
}
```

Illustrative reader:

```java
import java.time.Clock;
import java.util.Objects;

final class StrictPriceReader {
    private final PriceCache cache;
    private final PriceAuthority authority;
    private final Clock clock;

    StrictPriceReader(
            PriceCache cache,
            PriceAuthority authority,
            Clock clock) {
        this.cache = cache;
        this.authority = authority;
        this.clock = clock;
    }

    PriceSnapshot read(PriceKey key) {
        CacheEnvelope<PriceSnapshot> envelope = cache.get(key);
        if (envelope != null && usableAtCheck(key, envelope)) {
            return envelope.payload();
        }

        cache.invalidate(key);
        PriceSnapshot fresh = authority.loadAuthoritative(key);
        if (!fresh.currency().equals(key.currency())) {
            throw new IllegalStateException("Source variant mismatch");
        }
        cache.publishIfNotOlder(key, new CacheEnvelope<>(key, fresh));
        return fresh;
    }

    private boolean usableAtCheck(
            PriceKey requested, CacheEnvelope<PriceSnapshot> envelope) {
        if (!requested.equals(envelope.key())) {
            return false;
        }
        PriceSnapshot candidate = envelope.payload();
        if (!requested.currency().equals(candidate.currency())) {
            return false;
        }
        if (!clock.instant().isBefore(candidate.freshUntil())) {
            return false;
        }
        AuthoritativeVersion current = authority.currentVersion(requested);
        return candidate.epoch() == current.epoch()
            && candidate.revision() == current.revision();
    }
}
```

### 15.1. Assumptions Behind This Example

- `currentVersion` must read from an authority matching the contract's consistency needs—never silently a lagging replica.
- Payload and revision must live together as one immutable snapshot; never pair a new revision with an old payload.
- `publishIfNotOlder` must perform an atomic compare-and-publish by key/epoch/revision; separate `GET` then `SET` races.
- `loadAuthoritative` must query the proper source/variant and check revisions per policy; this condensed example does not replace real database transaction logic.
- `freshUntil` bounds freshness; `staleUntil` supports bounded-stale paths. This strict reader refuses stale fallbacks.

### 15.2. TOCTOU Limits of Revision Checks

A reader validates revision 42, then a writer commits revision 43 before the response reaches the client. That read is valid as of check time under normal read contracts, yet cannot guarantee the revision stays latest indefinitely.

When reads drive **transactional commits**, never stop at checking `currentVersion()` beforehand and committing blindly later. Include expected versions inside the authority's transaction/conditional write, or use versioned quotes/leases with guaranteed semantics.

## 16. Critical Transactions: Verify Freshness at Commit Time

A safe pattern reads price/stock and writes the order inside one transaction boundary where supported by the source:

```sql
BEGIN;

SELECT price_minor, revision
FROM product_price
WHERE tenant_id = :tenant
  AND sku = :sku
  AND currency = :currency
FOR UPDATE;

-- Validate quote, quantity, policy and current revision.
INSERT INTO orders (..., price_revision, ...)
VALUES (..., :revision, ...);

COMMIT;
```

`FOR UPDATE` illustrates row-level locking where supported; exact isolation/locking follows your database engine and schema. Alternatively, use optimistic conditional writes:

```sql
UPDATE product_price
SET ...
WHERE tenant_id = :tenant
  AND sku = :sku
  AND currency = :currency
  AND revision = :expected_revision;
```

If 0 rows are affected, data changed or failed preconditions; reload and retry boundedly. Never trust a cached revision to omit commit-time conditions.

### 16.1. Cache Can Serve Previews

Redis/Caffeine can render previews, while order commands pass `quoteId`, `revision`, expiry, and server-signed/verified terms. At commit, the authority confirms quote validity and reserves/updates atomically.

### 16.2. Price and Inventory Need a Shared Business Boundary

Reading price from one snapshot and inventory from another time risks committing invalid combinations. When business rules bind price and stock together, enforce transactions, reservation protocols, or multi-source snapshot vectors; per-key cache freshness alone cannot guarantee cross-entity consistency.

### 16.3. Never Hold DB Transactions Open Waiting on Redis or Network

When locking rows, avoid slow Redis or broker calls inside the transaction. Keep DB transactions short, emit outbox rows, and retry/reconcile post-commit; for strict distributed invariants, design explicit protocols rather than holding DB locks open.

## 17. Transactional Outbox Helps Invalidation Without Replacing Read Guards

Outbox couples domain writes and events inside one transaction:

```mermaid
sequenceDiagram
    participant A as Application
    participant DB as Database
    participant D as Dispatcher
    participant C as Cache consumers
    A->>DB: Update source + insert outbox event
    DB-->>A: COMMIT both atomically
    D->>DB: Read pending outbox
    DB-->>D: Event revision N
    D->>C: Publish event
    C->>C: Advance floor / invalidate
    Note over C: Delivery remains asynchronous
```

Outbox guarantees event records survive app crashes between commit and publish (when properly built). It **does not guarantee** events reach every reader before the next read.

### 17.1. Consumers Must Be Idempotent and Non-Regressing

```text
receive event revision=43 -> floor=43
receive event revision=42 -> ignore older event
receive duplicate revision=43 -> no-op
```

Compare strictly within identical tenant/resource/variant/epoch. Older arrivals never lower floors. Epoch changes trigger dedicated generation transitions.

### 17.2. Applied Events and Response Freshness Are Separate Metrics

An applied event does not prove responses returned the new revision. A rejected stale candidate is not a served stale response. Track separate counters for events received/applied, candidates detected/rejected, responses served, and unknown verifications.

### 17.3. Reconciliation Closes Remaining Gaps

When pods go offline, consumers drop events, or Redis failovers roll floors back, run durable replay/reconciliation or authoritative checks. Waiting passively for TTL is unsuitable for strict paths.

## 18. Stale Fills: Proper Invalidation Can Still Be Overwritten by Old Loaders

A common race:

```mermaid
sequenceDiagram
    participant L as Old loader
    participant DB as Source
    participant W as Writer
    participant R as Redis
    L->>DB: Read revision 41
    DB-->>L: Payload 41
    W->>DB: Commit revision 42
    W->>R: Advance floor to 42
    L->>R: SET payload revision 41
    Note over R: Old data may reappear without fencing
```

Fix with version-aware conditional publishing:

- Atomically check epoch/revision against the floor at write time.
- Or write immutable versioned keys behind a controlled active-generation pointer.
- Or ensure invalidated loaders cannot publish stale candidates.
- Test deterministically with latches/barriers rather than relying on probability.

### 18.1. Two Round Trips (`GET` Then `SET`) Are Not Atomic

If a loader reads floor 41, a writer raises floor to 42, and the loader sends `SET` 41, the earlier check is stale. Redis Lua/CAS bundles compare-and-publish atomically server-side; in Redis Cluster, script keys must obey hash-slot constraints.

### 18.2. Version Floors Can Be Lost

If floors sit in Redis keys with short TTLs or get evicted, floors disappear before snapshots do. Strict readers must never treat missing floors as valid `floor=0`. Back floors with durable sources/replay or fall back to authoritative checks.

## 19. Multi-Level Caches: Every Tier Must Enforce the Same Contract

```mermaid
flowchart TD
    Q["Request + consistency requirement"] --> A["Authorization boundary"]
    A --> L1["Caffeine L1"]
    L1 --> V1{"Version + scope + hard age valid?"}
    V1 -->|Yes| R["Return permitted snapshot"]
    V1 -->|No / miss| L2["Redis L2"]
    L2 --> V2{"Version + scope + hard age valid?"}
    V2 -->|Yes| R
    V2 -->|No / miss| S["Authoritative source"]
    S --> P["Conditional publish L2/L1"]
    P --> R
```

Not every system hits the authority on every L1/L2 lookup; tailor verification to contracts. Still, if any tier bypasses guards, the whole read path weakens to that tier's weakest link.

### 19.1. Short L1 TTL Does Not Guarantee Freshness Over L2

With L1 TTL 5s and L2 TTL 60s, L1 expires and immediately pulls a stale revision from L2; responses remain stale despite tiny L1 TTLs. Multi-tier TTLs manage retention independently and never replace revision checks.

### 19.2. Invalidating L2 Does Not Clear L1

Each pod keeps independent Caffeine state. Use event delivery/reconciliation, local revision floors, hard freshness policies, or per-pod guards. Cluster-wide averages must never hide a pod dropping invalidations.

### 19.3. CDN/Browser Is Yet Another Tier

When CDNs serve responses, Spring never sees the request. Where contracts span user-observed data, verify edge `Cache-Control`, ETags, `Age` headers, and synthetic probes. Redis metrics alone never prove end-to-end freshness.

### 19.4. Personalized/Authorized Responses Need Proper Keys and AuthZ

Sharing a public cache key for principal-, tenant-, or permission-dependent responses leaks data. Verify key scoping and authorization boundaries independently; fresh revisions never cure missing scopes.

## 20. Stale-While-Revalidate and Stale-if-Error: Use Only When Contracts Permit

These strategies protect availability:

- **Stale-while-revalidate:** return stale while refreshing asynchronously.
- **Stale-if-error:** return bounded stale values when sources fail.

They fit public catalogs, dashboards, and bounded-stale configs. They are **unsuitable** whenever business rules forbid serving known-stale values unless an independent guard proves contract compliance.

### 20.1. Hard Stale Deadlines Must Never Stretch

Once `staleUntil` passes, a failed refresh never licenses resetting `staleUntil` to keep serving. Subsequent requests must follow approved degraded or error paths.

### 20.2. Separate "Permitted Stale" From "Known-Bad"

A candidate past soft TTL with no newer revision known may be allowed by policy; candidate revision 41 when the caller demands `minRevision=42` is known-bad. Separate both states in metrics and branching.

### 20.3. Never Use One Global Fallback Across All Endpoints

A global `CacheErrorHandler` swallowing all Redis failures turns timeouts into stale fallbacks inside checkout and ACLs. Define fallback rules per domain/operation, never catch-all.

## 21. Query Caches Must Verify Result-Set Freshness Too

Entity caches and query-result caches store distinct truths:

```text
Query: active products ordered by updatedAt
Cached query result IDs = [1, 2]
Product 3 changes DRAFT -> ACTIVE
Entity L2 for Product 3 is current
Cached query result still omits Product 3
```

Entity L2 holds the newest Product 3, yet the cached query list still misses it. Query freshness governs membership, filters, ordering, pagination, and query dependencies.

### 21.1. Query-Space Invalidation

For Hibernate query caches or custom query caches, track dependent tables/query spaces. Native SQL or out-of-band writers bypassing the ORM skip ORM invalidation paths; test all real write paths.

### 21.2. Time-Dependent Queries

Queries referencing `CURRENT_TIMESTAMP`, promo expirations, or date windows change outputs without any DB write emitting an invalidation event. Enforce time-bounded validity/revalidation or limit caching on time-sensitive queries.

### 21.3. Pagination Requires Deterministic Ordering

Without deterministic tie-breakers in `ORDER BY`, pages drift even on static data. That is a query semantics bug—no TTL tuning or cache flush can cure it.

## 22. Commonly Overlooked Strict-Freshness Edge Cases

| Scenario | Why Caches Misbehave | Protection Mechanism |
| --- | --- | --- |
| Admin just updated price | Event has not reached reader | Read-your-writes token / `minRevision` |
| Permission just revoked | Cached `ALLOW` still within TTL | Policy revision/lease + auth boundary |
| Promo just expired | No DB write fired invalidation | Business hard deadlines |
| Replica lag | Loader fetched lagging snapshot | Primary reads / replica watermarks |
| Pod offline during event | L1 missed broadcast | Durable replay/reconcile + local guard |
| Redis failover | Floors or entries rolled back | Durable authority / revalidation |
| Late loader | Stale write post-invalidation | Atomic conditional publish |
| CDN hit | Origin app missed request | Edge validation / telemetry |
| Query result cache | New entity missing from cached IDs/order | Query-space / generation checks |
| Tenant/currency variants | Key omits scope | Canonical keys + authorization |
| Negative cache | Timeouts treated as `NOT_FOUND` | Separate confirmed absence from unknown |
| Backup restore | Old snapshots resurface | Reconcile revisions/floors post-restore |

## 23. When Unverifiable: Unknown Must Be a First-Class Outcome

Another design pitfall is forcing every lookup into `fresh` or `stale` even when references are unreachable. Support explicit outcomes:

```text
FRESH_VERIFIED
STALE_ALLOWED
STALE_REJECTED
VERSION_MISMATCH
UNKNOWN_REFERENCE
SOURCE_TIMEOUT
SERIALIZATION_ERROR
SCOPE_MISMATCH
BUSINESS_EXPIRED
```

`UNKNOWN_REFERENCE` does not assert data is wrong; it states the system **lacks sufficient evidence** to prove the candidate meets the freshness contract.

### 23.1. Fail-Open vs. Fail-Closed Depends on Impact

- Public catalogs may allow bounded stale within hard validity.
- Checkout/authorization must never use known-bad or unverifiable candidates when contracts demand strict freshness.
- Reports may return snapshots labeled with explicit `asOf` timestamps.

Never let one global exception handler pick the same fallback across all domains.

### 23.2. Unknown Must Stay Observable

If Redis floors drop, authorities time out, or verifiers get disabled, dashboards must show rising `verification_unknown_total`/`verification_error_total` and falling coverage. Otherwise losing verification looks identical to zero mismatches.

### 23.3. Never Overclaim Verification Strength

If you verified only against an async event floor, record `meets_known_floor`—never `authoritative_latest`. If checked against a replica, label the reference as replica. Metric names and API metadata must reflect actual evidence.

## 24. Design Fallbacks With Deadlines and Source Load Caps

Rejecting cached candidates sends traffic to the source. If thousands of requests fail freshness simultaneously, sources overload.

```mermaid
flowchart TD
    A["Candidate miss/rejected"] --> B["Single-flight by key"]
    B --> C["Global source bulkhead + deadline"]
    C --> D{"Source load completes?"}
    D -->|Yes and version meets contract| E["Conditional publish + return"]
    D -->|No| F{"Domain allows bounded stale?"}
    F -->|Yes and candidate within hard bound| G["Return stale_allowed + record age"]
    F -->|No| H["Fail closed / bounded retry / error"]
```

### 24.1. Single-Flight Cuts Only Same-Key Duplicates

Single-flight shares one source load among concurrent same-key callers. When 50,000 distinct keys miss after a namespace bump, single-flight cannot cap total QPS. Pair with global/per-dependency bulkheads, queue caps, rate limits, and load shedding.

### 24.2. Fit Retries Inside Total Request Deadlines

A 500 ms request deadline cannot afford a 300 ms Redis timeout, 300 ms retry, and 800 ms DB query. Allocate sub-deadlines from remaining budget with bounded attempts/backoff and real I/O cancellation.

### 24.3. Never Cache Source Failures as Valid Values

Timeouts and connection errors are never `NOT_FOUND`. Never store `null`, defaults, or empty objects as cached successes unless confirmed by domain logic. Negative caching needs its own TTL and invalidation contract.

## 25. Measurement: Detecting, Rejecting, and Serving Stale Are Three Distinct Events

One request can evaluate multiple candidates:

```text
GET L1 -> revision 40, floor 42 -> mismatch + reject
GET L2 -> revision 41, floor 42 -> mismatch + reject
Load authority -> revision 42
Return revision 42
```

Here two candidate mismatches were detected and rejected, with **zero stale responses served**. A single "stale count" metric blurs whether defenses caught stale entries cleanly or served bad data to users.

### 25.1. Metrics Scoped by Exact Units

```text
cache_version_check_total{tier,reference,outcome}
cache_version_mismatch_detected_total{tier,reason}
cache_version_mismatch_rejected_total{tier,reason}
cache_version_mismatch_served_total{domain}
cache_response_total{domain,result}
cache_verification_unknown_total{domain,reason}
cache_snapshot_age_seconds (histogram, served snapshots)
cache_invalidation_lag_seconds (histogram, applied events)
cache_oldest_pending_event_age_seconds (gauge)
```

These names illustrate custom metrics. Standardize names, units, and increment sites consistently across the codebase.

### 25.2. Match Numerators and Denominators

- Candidate mismatch rate: mismatched checks / comparable checks.
- Rejection rate: rejected candidates / detected mismatches.
- Stale served rate: stale responses / eligible final responses.
- Verification coverage: verified responses / in-scope responses.

Never divide candidate checks by HTTP responses and call it a response stale rate; a single request checks L1, L2, and source multiple times.

### 25.3. Zero Verification Coverage Requires Its Own Alert

If the authority times out, floors vanish, or verifiers shut off, mismatch counts drop to zero—not because caches healed, but because checks stopped. Track `verification_unknown_total`, attempt vs. success counts, last verified timestamp, and sample coverage.

### 25.4. Keep Raw Keys Out of Metric Labels

Use bounded labels (`domain`, `tier`, `reference_type`, `outcome`, `region`). Never attach SKUs, tenant IDs, user IDs, Redis keys, or tokens to Prometheus labels—high cardinality and privacy leaks follow rapidly.

## 26. Freshness SLIs/SLOs Must Reflect Business Contracts

Illustrative definitions:

| Domain | SLI | Illustrative Target |
| --- | --- | --- |
| Public catalog | Response age within hard budget | 99.9% within 60 seconds |
| Preview pricing | Meets known revision floor and displays data-as-of | 99.9% within policy |
| Checkout | Never commits wrong-version price or quote | Zero known-bad commits |
| Permissions | Never serves stale `ALLOW` past revocation contract | Zero forbidden stale `ALLOW` |
| Outbox | Event apply lag and oldest pending age | Per domain budget |

Figures illustrate SLO structure rather than defaults. A single cross-tenant leak or wrong checkout charge can constitute an incident even at tiny global percentages.

### 26.1. Never Collapse All Domains Into "99.99% Fresh"

Catalogs allow brief staleness; checkout demands authoritative quotes; ACLs fail closed. Global averages hide critical bugs in lower-volume endpoints.

### 26.2. Pair Invalidation Lag Histograms With Oldest Pending Age

Histograms track only applied events. When consumers stall completely, no new samples arrive and p99 disappears or freezes. Always pair with oldest pending event age, queue depth, consumer heartbeats, and liveness.

### 26.3. Never Claim "Latest" SLOs From Known Floors Alone

When evidence comes solely from event floors, phrase the SLI as "meets known floor." Claiming "latest" requires an authoritative reference at matching consistency or a synchronous write/read protocol.

## 27. Sample PromQL to Avoid Misleading Dashboards

Assume exported counters:

```text
cache_version_check_total{domain,tier,reference,outcome}
cache_response_total{domain,result}
cache_verification_attempt_total{domain}
cache_verification_success_total{domain}
```

### 27.1. Candidate Mismatch Rate

```promql
sum(rate(cache_version_check_total{
  outcome="below_floor"
}[5m]))
/
clamp_min(
  sum(rate(cache_version_check_total{
    outcome=~"meets_floor|below_floor"
  }[5m])),
  1e-9
)
```

Measures mismatch ratio across **floor-comparable checks**, not response stale rates and not newer revisions awaiting floor delivery.

### 27.2. Stale Response Rate

```promql
sum(rate(cache_response_total{
  domain="checkout",result="stale_allowed"
}[5m]))
/
clamp_min(
  sum(rate(cache_response_total{
    domain="checkout",
    result=~"fresh|stale_allowed|unknown|error"
  }[5m])),
  1e-9
)
```

Keep denominators consistent (attempts vs. successful responses). Including `error` measures something different from stale fraction among successful responses.

### 27.3. Verification Coverage

```promql
sum(rate(cache_verification_success_total[5m]))
/
clamp_min(
  sum(rate(cache_verification_attempt_total[5m])),
  1e-9
)
```

Measures verifier success rate per attempt, not fraction of total responses verified. Response-level coverage requires a response-level metric marking whether verification executed.

## 28. Tests Must Reproduce Stale Windows and Races

Seeding a cache and calling `GET` twice never tests mandatory freshness. Test scenarios where references advance ahead of cached candidates.

### 28.1. Policy Unit Tests

Cover at least:

- Candidate matching tenant/key/epoch and meeting `minRevision`.
- Candidate below `minRevision`.
- Candidate with mismatched epoch.
- Candidate with wrong tenant/variant/schema.
- Expired business freshness deadline.
- Unknown/timed-out reference.
- Known floor lagging behind authoritative latest.
- Stale allowed strictly inside permitted domain and hard bounds.

Use fake `Clock` instances for business time—never `Thread.sleep` for policy logic.

### 28.2. Delayed-Event Integration Test

```text
1. Seed DB revision=41 and Redis/Caffeine revision=41.
2. Commit DB revision=42, hold outbox consumer.
3. Issue strict read requiring current/at-least-42.
4. Assert cached revision=41 is rejected or read waits/fails per contract.
5. Release consumer and apply event=42.
6. Assert next read can use revision=42.
```

Waiting for the event to apply before calling `GET` skips testing the exact stale window you must guard.

### 28.3. Latch-Controlled Late Loader Test

```text
Loader A reads revision 41 and pauses before cache publish.
Writer commits revision 42 and advances floor.
Resume Loader A.
Assert publish of 41 is rejected atomically.
Assert final cache cannot regress below 42.
```

### 28.4. Commit-Time TOCTOU Test

```text
Checkout reads price revision=41.
Writer changes price and commits revision=42.
Checkout attempts to commit order with expected revision=41.
Expected:
  conditional DB write/transaction rejects stale revision;
  order is retried with valid quote or fails safely.
```

Proves protection at the **commit boundary**, not only at cache read time.

### 28.5. Replica Lag Test

Set primary at revision 42 and replica at 41. Verify:

- Replica references are never labeled authoritative latest.
- Strict reads wait, bypass the replica, or return bounded errors.
- No envelope stamps revision 42 onto replica payload 41.
- Metrics label reference sources and unknown/lag outcomes accurately.

### 28.6. Missed-Event Pod Test

Keep Pod B offline when revision 42 fires. On reconnect, verify replay/reconciliation or strict guards block stale reads—Redis Pub/Sub never replays missed broadcasts automatically.

### 28.7. Redis Failover / Restore Test

When floors can regress after failover or snapshot restore, verify strict readers detect untrusted references and revalidate or fail closed. Standalone tests never prove Sentinel/Cluster/replication semantics—test against your production topology.

## 29. Fault Matrix and Expected Behavior

| Injected Fault | Signal | Expected Behavior for Strict Data |
| --- | --- | --- |
| Outbox consumer lag | Oldest pending age climbs | Never label known floor as latest; verify or reject |
| Redis timeout | Cache state unknown | Never convert to `NOT_FOUND` |
| L1 pod missed event | One pod holds stale candidate | Local guard/reconcile; never serve known-bad |
| Read replica lag | Replica revision trails primary | Never treat as authority unless contract permits |
| Stale loader | Publishes old revision post-write | Atomic conditional publish rejects |
| Redis floor eviction | Reference gone | Unknown; revalidate or fail closed |
| CDN stale HIT | Origin sees no traffic | Edge validation / telemetry |
| Promo deadline lapsed | Version unchanged yet expired | Reject via hard business expiry |
| Permission revoked | Cached `ALLOW` remains | Authorization/policy guard rejects |
| Verifier disabled | Mismatch count drops | Coverage alert fires; never infer healthy |

## 30. Runbook When Mandatory Freshness Breaks

### 30.1. Scope Contract and Impact

1. Which endpoints/domains claim strict freshness?
2. Is "fresh" defined by revision, lease, source snapshot, or time budget?
3. What is the current reference: primary, replica, event floor, or TTL alone?
4. Were known-bad responses served, or were stale candidates rejected cleanly?
5. Are cross-tenant, authorization, checkout pricing, or inventory impacts involved?

### 30.2. Protect Users First

- Stop serving known-bad candidates on strict endpoints.
- When authority cannot be verified, fail closed or degrade/error per contract.
- For public displays, allow stale fallbacks strictly within approved hard bounds.
- Never reset `loadedAt`/`freshUntil` to conceal data age.
- Never wipe all of Redis without checking source capacity and non-disposable namespaces.

### 30.3. Pinpoint Where Evidence Broke

```text
source commit/revision
outbox oldest pending age and dispatcher health
broker delivery / consumer lag
revision floor epoch/value and persistence
Caffeine L1 state per pod
Redis L2 primary/replica/failover state
CDN/browser cache headers and edge logs
authoritative verifier success/coverage
```

### 30.4. Recover and Verify

1. Reconcile floors/events from durable sources.
2. Block stale fills via conditional publishing.
3. Bypass lagging replicas until watermarks catch up.
4. Re-read through live APIs with `minRevision`/authority checks.
5. Verify response version, tenant, hard age, and authorization.
6. Monitor source QPS/p99 and pace warm-ups.
7. Close incidents only once verification coverage and strict paths are evidenced green.

### 30.5. Post-Incident Evidence

Record committed revisions, candidate/served revisions, reference sources, event apply times, mismatch detected/rejected/served counts, coverage, request impact, fallback choices, and regression tests. Never rely solely on a post-recovery green dashboard screenshot.

## 31. Common Misconceptions

| Misconception | Accurate Reality |
| --- | --- |
| "Unexpired TTL means latest data." | TTL governs retention; newer writes may have committed |
| "Redis hit means source is unchanged." | Hit means only that a key exists |
| "Consumer received the event, so all pods invalidated." | Consumer ACK never proves L1/CDN updated |
| "Outbox makes invalidation synchronous." | Outbox adds durability; delivery remains async |
| "Revision floor equals latest." | Floors are known lower bounds |
| "Missing floor means revision 0." | Missing floors are unknown, never proof of freshness |
| "Just-queried replica is latest." | Replicas can lag |
| "Reading revision then payload separately is safe." | Two reads can span different snapshots |
| "JPA `@Version` is a commit timestamp." | Version counters are not commit clocks |
| "Recent `loadedAt` means fresh payload." | Loaders can fetch lagging snapshots |
| "Resetting TTL post-migration refreshes data." | New TTLs never alter source versions |
| "Cache miss post-invalidation is safe." | Late loaders can write back stale snapshots |
| "`GET` floor then `SET` value is atomic." | Two round trips have a race window |
| "Redis `DEL` clears Caffeine on every pod." | L1 is local to each JVM |
| "Pub/Sub replays missed events to offline pods." | Pub/Sub normally lacks durable replay |
| "Stale-while-revalidate fits every endpoint." | Safe only where business permits staleness |
| "Stale-if-error preserves availability so it's always good." | Risks serving known-bad data |
| "Checkout reading cached price then committing is enough." | Needs commit-time quote/version/transaction checks |
| "Pre-commit revision check avoids TOCTOU." | Concurrent writers can commit right after check |
| "ETag 304 proves permissions still hold." | Authorization and variant scope need separate checks |
| "CDN hits show up in controller metrics." | Edge hits bypass origin |
| "Fresh L2 entities mean fresh query lists." | Query membership/ordering has its own lifecycle |
| "Zero mismatch counts mean zero stale data." | Verifiers may be down or coverage lost |
| "Unknown can be treated as fresh to keep 200s." | Unknown means missing evidence |
| "One global `CacheErrorHandler` can fall back to stale." | Fallbacks must follow per-domain contracts |
| "Single-flight caps total source QPS." | It merges same-key requests only |
| "A 1-second TTL removes stale windows." | Write-to-expiry windows, clocks, and replica lag remain |
| "Checking latest once keeps it latest until commit." | Commit boundaries need transactions/conditional writes |
| "Low known-bad rate can be ignored." | One wrong checkout or ACL decision can be an incident |

## 32. Practice: Redesigning a Checkout Path Reading Cached Prices

### 32.1. Context

A service runs:

```text
Spring Boot API
Caffeine L1, TTL 5 seconds
Redis L2, TTL 60 seconds
Pricing DB primary + asynchronous read replica
Outbox PriceChanged events
Checkout endpoint uses @Cacheable price loader
```

Currently code returns cache hits immediately and only runs the loader on misses. Business requirements: **never commit orders at a known-wrong price revision; after an admin updates a price and receives revision N, the admin's subsequent read must observe at least N.**

### 32.2. Define the Contract

1. `minRevision` returned by writers enforces read-your-writes for admins.
2. Checkout commits validate prices at the authoritative transaction boundary.
3. Catalog previews may use bounded stale entries inside hard deadlines.
4. Read replicas must not serve strict checks below the required watermark.
5. Outbox aids propagation without replacing read guards.

### 32.3. Target Architecture

```mermaid
flowchart TD
    A["Admin update"] --> B["DB commit revision N"]
    B --> C["Return consistency token N"]
    B --> D["Transactional outbox"]
    D --> E["Advance floor + invalidate L1/L2"]
    U["Admin read with minRevision N"] --> F["Authorize + read cache candidate"]
    F --> G{"Candidate >= N and valid?"}
    G -->|Yes| H["Return verified for read-your-writes"]
    G -->|No| I["Read primary / wait for replica watermark"]
    I --> J["Conditional publish"]
    J --> H
    X["Checkout command"] --> K["Authoritative quote/transaction"]
    K --> L["Conditional commit using quote revision"]
```

### 32.4. Test Cases to Write

- Cache at revision `N-1`, request carries `minRevision=N`: cache rejected.
- Outbox event `N` delayed: read-your-writes still succeeds via token/authority.
- Replica stuck at `N-1`: strict read refuses to treat replica as latest.
- Loader `N-1` pauses, writer commits `N`, loader resumes: `N-1` publish rejected.
- Checkout reads quote `N`, writer commits `N+1` pre-commit: conditional commit rejects/re-quotes.
- Redis timeout: never turned into `NOT_FOUND`, checkout never commits stale.
- Pod B misses event: floor/reconcile or `minRevision` guard still protects reads.
- Admin A and Tenant B share SKU: keys/scopes never collide.
- Permission revoked while Redis HITs: authorization still blocks.

### 32.5. Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Read-your-writes | Requests with `minRevision=N` never return `N-1` |
| Checkout correctness | Order commits verify quote/revision at source boundary |
| Replica safety | Lagging replicas never labeled authoritative |
| Stale-fill protection | Conditional publishing prevents version regression |
| Event resilience | Duplicate, out-of-order, and missed events never corrupt floors |
| Error semantics | Timeouts/unknowns separated from `NOT_FOUND` |
| Authorization | Cache hits still enforce permissions |
| Observability | Detected, rejected, served, unknown, and coverage tracked separately |
| Capacity | Source load stays bounded under simultaneous misses/rejections |

## 33. Self-Check Questions

**Q1.** Why does an unexpired TTL fail to prove a cached value is latest?

**Q2.** Can an entry freshly loaded from a read replica 200 ms ago still be stale? Why?

**Q3.** Distinguish snapshot age, source commit age, and invalidation lag.

**Q4.** Which dimensions define "latest" cleanly?

**Q5.** How does bounded staleness differ from read-your-writes?

**Q6.** Why is a known revision floor not the authoritative latest?

**Q7.** Event revision 43 arrives before revision 42. What floor must the consumer keep?

**Q8.** If a Redis floor gets evicted, can we default to `floor=0` and keep going?

**Q9.** Why can `@Cacheable` skip a freshness check placed inside the method body?

**Q10.** Why must authorization not live solely inside a cached loader?

**Q11.** What does an outbox guarantee, and what does it not guarantee?

**Q12.** Why is Redis Pub/Sub insufficient to guarantee offline pods invalidate L1?

**Q13.** What bug arises from reading revision from primary and payload from a replica?

**Q14.** Is JPA `@Version` automatically a commit timestamp or global sequence?

**Q15.** A revision check passes right before a writer commits. How is that TOCTOU?

**Q16.** Why must checkout verify quotes/revisions at the commit boundary?

**Q17.** Does `ETag`/`304` prove a user still holds read permission?

**Q18.** Why can CDN freshness not be observed via Spring controller metrics alone?

**Q19.** Do a 5-second L1 TTL and 60-second L2 TTL guarantee non-stale responses?

**Q20.** Why does Redis `DEL` not clear Caffeine entries everywhere?

**Q21.** A loader reads revision 41 pre-write 42 and calls `SET` post-invalidation. What stops that stale fill?

**Q22.** Why is `GET floor` followed by `SET value` not atomic conditional publishing?

**Q23.** Does stale-while-revalidate fit checkout endpoints requiring strict latest?

**Q24.** On source timeout, may we cache `NOT_FOUND` to shed load?

**Q25.** Distinguish mismatch detected, mismatch rejected, and stale response served.

**Q26.** If mismatch counts drop to 0 at the same time verification coverage drops to 0, what do you conclude?

**Q27.** Why must invalidation lag histograms be paired with oldest pending event age?

**Q28.** One request fails checks on L1 and L2 before DB returns fresh data. How many stale responses were served?

**Q29.** Does per-key single-flight cap total QPS when thousands of distinct keys miss together?

**Q30.** If a policy lease expires while the authority is unreachable, what should permission endpoints do?

**Q31.** If L2 entities are current while cached query IDs are old, can listings still be wrong?

**Q32.** How can a response go business-stale even though its data revision did not change?

**Q33.** Should one global exception handler fall back to cache across all domains?

**Q34.** When may caches serve previews while commands must hit the source?

**Q35.** Why does resetting `loadedAt=now` during cache migration not refresh payload content?

**Q36.** Can a single known-bad checkout response constitute an incident despite tiny global volume?

**Q37.** Which test proves TOCTOU protection at commit time?

**Q38.** Why does waiting for an event to apply before calling `GET` miss the invalidation lag window?

**Q39.** How should `UNKNOWN_REFERENCE` be recorded?

**Q40.** Is a "99.99% latest" SLO valid when backed solely by async event floors?

### Suggested Answers

1. Newer writes can commit right after cache population; TTL controls retention only.
2. Yes; replicas can lag behind primary even for freshly fetched snapshots.
3. Snapshot age measures from `loadedAt`; source commit age from snapshot commit time; invalidation lag from new revision commit until cache application.
4. Authoritative source, timestamp/consistency boundary, logical scope, version/epoch, and permitted staleness.
5. Bounded staleness allows lagging up to a time window; read-your-writes requires seeing at least the revision the caller just wrote.
6. Floors track only known lower bounds; newer events may still be pending.
7. Keep 43; never roll the floor back to 42.
8. No; a missing floor is `unknown`, requiring revalidation/reconciliation or fail-closed handling.
9. Cache interceptors return cached values without running the method body.
10. Cache hits bypass the method body; enforce authorization at a per-request boundary.
11. Outbox commits event records atomically with DB writes; consumer delivery remains asynchronous.
12. Pub/Sub neither buffers nor replays events for offline subscribers.
13. An envelope can stamp a newer revision onto a stale payload.
14. No; `@Version` is a per-entity version counter, not a commit clock or global sequence.
15. Revision checks hold only at check time; writers can commit before the final response or commit completes.
16. To ensure commits never rely on prices or inventory that changed after reading.
17. No; authorization and variant scope must be verified independently.
18. CDN HITs serve edges without invoking origin controllers.
19. No; L1 misses can load stale L2 values.
20. Caffeine holds per-JVM local state.
21. Atomic conditional publishing/fencing by epoch, revision, and floor.
22. Writers can advance the floor between the two round trips.
23. Not when contracts forbid stale data; use only where bounded staleness is approved.
24. No; timeouts are unknown, never confirmed absence.
25. Detected means finding a bad candidate; rejected means refusing to serve it; served means the final response delivered stale data.
26. Never assume healthy caches; the system lost verification visibility.
27. Histograms record applied events only; stalled backlogs emit zero samples.
28. Zero stale responses, since the source returned valid fresh data.
29. No; pair with global/per-dependency bulkheads and rate limits.
30. Follow security/revocation contracts—typically fail closed or return degraded/error rather than extending `ALLOW` forever.
31. Yes; cached query membership and ordering remain stale.
32. Promo windows, quotes, or business deadlines can expire without any data revision bump.
33. No; fallbacks must match per-domain/operation contracts.
34. When previews accept bounded staleness while commands require authoritative quotes/transactions.
35. Load timestamps never alter when the source committed or which payload version was captured.
36. Yes; financial or security impact can be severe regardless of percentage.
37. Inject a writer commit between read and order commit, asserting conditional updates reject the old revision.
38. Checking only after events arrive skips the entire pending-event window.
39. Increment dedicated metrics, lower verification coverage, and apply domain fallback policy—never mark it a match.
40. No; async floors cannot guarantee latest while events can lag.

## 34. Checklist Before Claiming Strict Cache Freshness

### 34.1. Contracts and Authority

- [ ] Defined per domain whether contract is bounded staleness, read-your-writes, `minRevision`, monotonic read, or authoritative read.
- [ ] Defined "latest" against an explicit consistency boundary.
- [ ] Identified source of truth and read consistency level; never assumed replicas match primary.
- [ ] Scoped revisions by tenant/resource/variant/epoch, keeping payload and metadata in the same snapshot.
- [ ] Checked business hard expiries independently of Redis TTL.
- [ ] Verified commit-critical freshness at commit boundaries or via equivalent versioned quotes/leases.

### 34.2. Read Paths and Cache Tiers

- [ ] Freshness guards execute on every response path, including L1/L2 hits.
- [ ] Authorization sits at a boundary never skipped by cache interceptors.
- [ ] Accounted for Caffeine L1, Redis L2, HTTP/CDN, and browsers if present in the path.
- [ ] TTL restricted to bounded-stale policies, never treated as proof of latest.
- [ ] Stale-while-revalidate / stale-if-error restricted to allowed domains with hard bounds.
- [ ] Negative caches separate confirmed `NOT_FOUND` from timeouts/unknowns.
- [ ] Keys include tenant, locale, currency, price list, resource variant, and schema generation.

### 34.3. Versions, Events, and Concurrency

- [ ] `minRevision`, known floors, or authoritative checks match the contract.
- [ ] Dashboards and APIs distinguish known floors from authoritative latest.
- [ ] Outbox/event pipelines support retries, replay, and reconciliation, while read paths still guard against lag.
- [ ] Duplicate and out-of-order events never lower revision floors.
- [ ] Missing or regressed floors post-Redis failover/eviction handled as unknown.
- [ ] Atomic conditional publishing stops stale loaders from overwriting newer versions.
- [ ] Multi-pod L1s never rely solely on Redis `DEL` or best-effort Pub/Sub.
- [ ] Leases define explicit authority, revocation, deadlines, and clock assumptions.
- [ ] TOCTOU between validation and commit closed via DB transactions or conditional writes.

### 34.4. Observability and Operations

- [ ] Separate counters track detected, rejected, served, unknown, and final response outcomes.
- [ ] Verification coverage and last successful verification tracked.
- [ ] Snapshot age, invalidation lag, oldest pending event age, and source/replica lag measured separately.
- [ ] SLOs defined per domain and impact rather than one global hit ratio.
- [ ] Raw SKUs, tenants, users, and cache keys kept out of metric labels.
- [ ] Fallbacks enforce deadlines, single-flight, global bulkheads, rate limits, and load shedding.
- [ ] Runbooks distinguish known-bad served from cleanly rejected stale candidates.
- [ ] Tests cover delayed events, replica lag, missed pod events, late loaders, failovers, and TOCTOU.
- [ ] Tests verify authorization after cache HIT/revocation and tenant/variant isolation.
- [ ] Unverifiable candidates return unknown/degraded/error per policy rather than masquerading as fresh.

## 35. Conclusion: Mandatory Freshness Requires Proof, Not Just Caching

```mermaid
flowchart TD
    A["Request + freshness contract"] --> B["Authorize + scope"]
    B --> C["Read cache candidate"]
    C --> D["Check schema, epoch, revision, hard validity"]
    D --> E{"Evidence sufficient?"}
    E -->|Yes| F["Return only if contract is met"]
    E -->|No| G["Authoritative validation / minRevision wait"]
    G --> H{"Can meet contract within budget?"}
    H -->|Yes| I["Conditional publish and return"]
    H -->|No| J["Approved bounded stale or fail closed"]
    F --> K["Record final response outcome"]
    I --> K
    J --> K
```

In the **DATA_CACHING** module, caches cut latency and source load. Yet whenever a business path demands strictly fresh data, the system needs **verifiable proof** that a candidate meets its contract. Unexpired TTLs, Redis hits, consumer ACKs, recent `loadedAt` timestamps, and async revision floors each provide only partial signals.

Principles to uphold:

1. **Define freshness in business terms:** bounded staleness, read-your-writes, `minRevision`, and authoritative reads are distinct contracts.
2. **Verify at the read boundary:** guards run even on cache hits; authorization never lives solely inside cached loaders.
3. **Consult the right authority:** replicas, async floors, and TTLs never prove primary latest on their own.
4. **Protect the commit boundary:** for transactions, verify versions/quotes inside transactions or conditional writes, not solely at earlier cache reads.
5. **Block stale fills and missed invalidations:** use version-fenced publishing, durable replay/reconciliation, and guards on every L1/L2 tier.
6. **Never hide unknowns:** missing references are a distinct outcome—never relabel them as fresh just to emit HTTP 200.
7. **Measure real user outcomes:** track detected, rejected, stale served, verification coverage, and business impact independently.

**Core takeaway:** Caching strictly fresh data without a verification mechanism turns a cache hit into proof of a stored copy, not proof that the copy is legal to serve. Choose verifiable freshness contracts, check the right authority at the right time, protect both read and commit boundaries, and measure what users actually receive. Whenever proof is lacking, return unknown or degraded per policy instead of claiming data is fresh.
