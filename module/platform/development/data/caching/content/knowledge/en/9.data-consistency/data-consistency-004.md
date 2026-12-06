# Requiring Reads Not to Revert to an Older Version

## Learning Objectives

After this lesson, you can:

- Accurately explain **monotonic reads**: within a defined read session, after observing a newer version of an object, subsequent reads must not return an older version.
- Distinguish this guarantee from **read-your-writes**, **eventual consistency**, **bounded staleness**, **linearizability**, and consistency of a multi-object snapshot.
- Identify a **reliable ordered version source** and design a **watermark/minimum version** maintained across requests and instances.
- Analyze paths that cause version regression: Caffeine L1, Redis L2, database replica lag, failovers, stale refreshes, delayed invalidation, and concurrent requests.
- Implement version checks in a Spring/Java read path, handle cases where the source has not reached the minimum version, and manage TTL, eviction, and access permissions.
- Design tests and metrics to measure monotonic read violations without confusing them with a "always read the latest version" requirement.

## 1. Real-World Problem: User Sees New Data, Refreshes Page, Sees Old Data

In the **DATA_CACHING** module, caches reduce latency and data source load, yet copies may live in multiple places: **Caffeine** in each Java process, shared **Redis**, and database read replicas. Each copy updates at a different speed.

Suppose a customer tracks an order status:

| Time | Serving location | Result | Source version |
| --- | --- | --- | --- |
| T1 | API instance A, fresh cache | "Out for delivery" | `version=12` |
| T2 | API instance B, un-invalidated cache | "Processing" | `version=10` |
| T3 | API instance A, fresh cache | "Out for delivery" | `version=12` |

The user already saw the order "Out for delivery," yet on reload saw "Processing." Even though the system may **eventually converge**, that experience violates the expectation of **non-regressing reads**.

**Monotonic reads** is the guarantee: *after a read session observes version v of an entity, every subsequent read within that session's scope must observe a version no smaller than v*. It does not inherently require **all clients** to see the newest version at all times.

```text
Acceptable progression:
  session S, order 42: v10 -> v10 -> v12 -> v13

Violating progression:
  session S, order 42: v10 -> v12 -> v11 -> v13
                                  ^^^
                            reverted to older version
```

In this example, we assume `version` **increases monotonically with each committed change to the same order**. If the application has no truly ordered version field, do not grab timestamps or arbitrary labels and compare them numerically.

## 2. "Session" and "Version" Must Be Defined First

### 2.1. Scope of the Guarantee

A system can promise monotonic reads across different scopes:

- **Within one connection or one instance:** easy to implement, yet meaningless if the next request is routed by a load balancer to another instance.
- **Within an application session:** a user logs in and sends multiple HTTP requests, even across instances; version info must travel with the session.
- **Within one device/browser:** can use a client-maintained token; switching devices does not automatically carry over seen history.
- **Across devices of the same account:** requires a shared watermark store or session-state synchronization across devices.
- **System-wide:** stronger than per-session monotonic reads; may approach latest-read/linearizable requirements depending on the contract.

When stating an SLO, specify: **what constitutes a session, which objects are version-compared, which requests belong to the session, state behavior on logout or session expiry, and how concurrent requests are handled**.

### 2.2. Versions Must Share One Ordering System

Example with record `orderId=42`:

```text
Order 42:
  v10 = CREATED
  v11 = PACKED
  v12 = SHIPPED
  v13 = DELIVERED
```

Valid versions can be a counter incremented in the source transaction, an offset/sequence assigned by an ordered event stream, or an equivalent commit token **within the exact object scope**. Notes:

- **Do not directly compare timestamps across multiple machines** without clock/ordering guarantees: clocks can drift or lack resolution.
- **Do not treat ETags as sequence numbers**: ETags are typically opaque identifiers for equality comparison, carrying no default greater-than/less-than relation.
- **Do not use random IDs or hashes as ordered versions**: lexicographically larger values do not mean newer states.
- **Do not compare independent versions of two objects** as if they shared one timeline. Version 80 of order A is not "newer" than version 50 of order B in business terms.
- **Do not reuse old versions** on restore, delete-and-recreate. You may need `entityGeneration`/epoch alongside `revision` to avoid ABA problems.

For data aggregated from multiple sources, a single integer is useful only if it represents a **well-defined snapshot/commit order**. Component versions, snapshot tokens, or another transactional mechanism may be required.

## 3. How Monotonic Reads Differ from Commonly Confused Guarantees

| Guarantee | What must be seen | What it **does not automatically guarantee** |
| --- | --- | --- |
| **Eventual consistency** | Copies eventually converge if updates stop and sync keeps working | Readers may see v12 then v10 while converging |
| **Monotonic reads** | Within the same session/scope, having seen v12 means future reads will not return below v12 | Does not necessarily see v13 right when v13 commits |
| **Read-your-writes** | A user who just wrote successfully must read back their own change or newer | A read-only user can still regress without monotonic reads |
| **Bounded staleness** | Copies must not lag the source beyond a contract threshold | Does not by itself stop version regression between two reads within the bound |
| **Linearizability** | Operations on an object appear ordered consistent with real time; reads after completed writes see that state or newer | Stronger requirement, typically higher coordination cost; does not mean multi-object operations form one transaction |
| **Consistent snapshot** | Multiple objects/fields together reflect one valid snapshot | Per-key monotonicity does not ensure a multi-key response is mutually consistent |

Suppose the source is at v15 while a session repeatedly receives v12:

```text
source = v15
session S: v12 -> v12 -> v12
```

This sequence **does not violate monotonic reads** because there is no step down in version. However, it may violate a **maximum freshness requirement**. To protect both, also define freshness SLOs, invalidation lag, or read-your-writes if writes occur.

Another example: a user writes v13 after previously only reading v10. A read path returning v11 does not regress relative to v10, yet **violates read-your-writes**. Thus if a client both reads and writes, the watermark must also advance from **acknowledged writes** when required by contract.

## 4. Causes of Caches Returning Older Versions

### 4.1. Out-of-Sync Caffeine Across Instances

The application runs two instances A and B:

```mermaid
sequenceDiagram
    participant U as Client S
    participant A as API A + Caffeine
    participant B as API B + Caffeine
    participant R as Redis
    U->>A: GET order 42
    A-->>U: v12
    U->>B: GET order 42
    B-->>U: v10 (stale L1)
    Note over U,B: Violates monotonic reads without minVersion check
```

Redis may already hold v12, yet B hits Caffeine v10 and never asks Redis. Deleting the key in Redis alone does not clear every instance's local copy. Sticky sessions sometimes reduce instance switching, yet **are not a guarantee**: failovers, autoscaling, and route shifts can still land the user on B.

### 4.2. Database Replica Lag and Failover

One request reads the primary or an up-to-date replica at v12. The next request routes to a lagging replica at v11, and populates v11 into the cache. A cache miss does not mean the latest source is read; **the refill source** must also be considered.

After a failover, if an environment can lose previously acknowledged writes due to replication/durability policies, merely "attaching a watermark" cannot make it a durable guarantee. Ensure failovers do not lose versions the client already saw; if the required version no longer exists in the source system, the API should report inability to satisfy the contract rather than pretending it read a valid version.

### 4.3. Race Between Loading and Invalidation

```text
R: cache miss -> read source v11 ------------> PUT v11
W:                    COMMIT v12 -> EVICT key
T: ------------------------------------------------->
```

Reader R starts loading v11 before the writer commits v12, yet writes v11 **after** the writer evicted. The cache can end up holding the stale value again. Short TTLs only bound how long the stale copy survives, without eliminating this race.

### 4.4. Cache Writes from Out-of-Order Events

Event `OrderChanged(v12)` arrives before `OrderChanged(v11)` due to retries or networking. If the consumer writes the event value into Redis via an unchecked `SET`, v11 can overwrite v12. Delete-only invalidation is often safer than write-value-before-check here, though concurrent refills still need management.

### 4.5. Pagination, Browser Storage, and HTTP Caches

Not only Redis/Caffeine: a response stored in a CDN, browser, or client state can also show an old version after the UI already showed a newer one. Therefore an **end-to-end** guarantee must explicitly cover intermediate layers: CDN, HTTP `Cache-Control`, browser cache, offline mobile storage, and UI state. Checking versions solely on the API server is insufficient if the client renders stale data from local storage without hitting the API.

## 5. Design Principle: Sessions Keep a "Minimum Observed Milestone"

One way to implement monotonic reads is storing a **watermark** or **minimum acceptable version** per session and per object:

```text
watermark(session=S, order=42) = 12
```

Read rules:

1. Retrieve `minVersion` required by session S for order 42.
2. Read the cache (Caffeine/Redis) and check `entry.version >= minVersion`.
3. If the cache has no entry **or** its version is lower, do not return it as success; fall back to a source capable of supplying the required version.
4. Upon receiving qualifying data, update the watermark via `max(old, returnedVersion)`.
5. If no source returns a qualifying version within the timeout budget, return an explicit error or "not ready" status; **do not lower minVersion** just to return something.

```mermaid
flowchart TD
    A[Request S, order 42] --> B[Read session minVersion]
    B --> C[Read Caffeine/Redis]
    C --> D{Value exists and version >= minVersion?}
    D -->|Yes| E[Update watermark = max old, new]
    D -->|No| F[Read fresh-enough source / route by minVersion]
    F --> G{Source meets minVersion?}
    G -->|Yes| H[Cache per policy, guard against regression]
    H --> E
    G -->|No| I[Bounded wait, switch to primary, or return error]
    E --> J[Return value and version to session]
```

A watermark is the **lowest permitted milestone**, not "the exact value that must be returned." If minVersion=12, v12, v13, and v14 are all valid for monotonic reads. If the source is currently at v15 while cache holds v12, returning v12 can still satisfy monotonic reads for floor=12, though other freshness contracts must be checked.

### Choosing Watermark Storage

| Storage option | Pros | Limitations |
| --- | --- | --- |
| In request chain on one thread | Simple within a short execution flow | Does not follow user across HTTP requests or instances |
| Client-held HTTP cookie / session token | Avoids per-request server storage if token holds enough info | Token can grow large; client must update properly, prevent tampering, handle parallel requests |
| Centralized session store | Works across instances | Requires atomic updates, session TTL, and fault tolerance |
| Redis storing watermarks | Fast access, shared | Redis failover/eviction can lose milestones without a recovery source; needs clear durability/error policy |
| Durable DB / session service | Persists across restarts within design scope | Adds latency/source load if read and written on every request |

You do not always need to store watermarks for **every key** a user ever viewed. You can scope the guarantee to a critical subset (orders actively tracked) or use a shared snapshot token if the source provides an appropriate global ordering. Scope wisely to avoid excessive cardinality and session state cost.

## 6. Java Example: Version Check in the Read Path

The following example expresses a **per-order per-session** algorithm. Assume:

- `OrderSnapshot` carries `orderId`, `tenantId`, `version`, and committed data.
- `OrderCache` reads a copy, returning `null` on miss.
- `OrderSource.readAtLeastVersion` knows how to read a sufficiently fresh source (possibly reading primary or waiting with timeout for a replica to reach the milestone) and **never** returns success if the version is unmet.
- `SessionVersionStore` provides atomic `raiseMinVersion` via `max`; session/key are already authenticated and authorized.

```java
record OrderSnapshot(
    String tenantId, long orderId, long version, String status
) {}

interface OrderCache {
    OrderSnapshot get(String tenantId, long orderId);
    void putIfNotOlder(OrderSnapshot value);
}

interface OrderSource {
    // Throws or times out if unable to prove version reached minVersion.
    OrderSnapshot readAtLeastVersion(
        String tenantId, long orderId, long minVersion);
}

interface SessionVersionStore {
    long minVersion(String sessionId, String tenantId, long orderId);
    long raiseMinVersion(
        String sessionId, String tenantId, long orderId, long observed);
}

final class MonotonicOrderReader {
    private final OrderCache cache;
    private final OrderSource source;
    private final SessionVersionStore sessions;

    MonotonicOrderReader(
            OrderCache cache, OrderSource source, SessionVersionStore sessions) {
        this.cache = cache;
        this.source = source;
        this.sessions = sessions;
    }

    OrderSnapshot read(
            String sessionId, String tenantId, long orderId) {
        // Authorization must be checked before retrieving values.
        long floor = sessions.minVersion(sessionId, tenantId, orderId);
        OrderSnapshot candidate = cache.get(tenantId, orderId);

        if (candidate == null || candidate.version() < floor) {
            candidate = source.readAtLeastVersion(tenantId, orderId, floor);
            cache.putIfNotOlder(candidate);
        }

        // Mandatory re-check: another concurrent request in the session
        // may have just raised the watermark.
        long latestFloor = sessions.raiseMinVersion(
            sessionId, tenantId, orderId, candidate.version());
        if (candidate.version() < latestFloor) {
            candidate = source.readAtLeastVersion(
                tenantId, orderId, latestFloor);
            cache.putIfNotOlder(candidate);
            sessions.raiseMinVersion(
                sessionId, tenantId, orderId, candidate.version());
        }
        return candidate;
    }
}
```

This **illustrates responsibility boundaries**, not a complete production implementation. Specifically:

1. `putIfNotOlder` must compare and write **atomically in the cache store**, not `GET version; if older then SET` which races across workers. With Redis, use Lua or suitable conditional operations on the same key; with Caffeine, use the provider's atomic update mechanism.
2. `raiseMinVersion` must execute `watermark = max(watermark, observed)` **atomically** and return the updated watermark. Blind `SET` or addition in Redis does not guarantee this.
3. If **concurrent requests in the same session** require guarantees by **response completion order**, re-checking once as in this example **is insufficient to eliminate every race**: the watermark can still rise right after the check. Define overlapping requests in the contract, and where strict completion-order is needed, serialize reads/responses per session–object or use stronger coordination.
4. `OrderSource` must choose the right source. If a replica returns v11 when the session requires v12, wait with bounded time, read the authoritative primary, or report an error; never downgrade the watermark to 11.
5. When the session store is unavailable, if the guarantee is mandatory, do not default `floor=0` and return stale data. Fall back to an authoritative source or return an explicit error.
6. `OrderSnapshot` can belong to another tenant/user if keys are misdesigned; **version checking does not replace authorization**.

The example also does not address multiple objects in one snapshot, forged tokens, order deletions/tombstones, or version partitioning. Define those in the contract before implementation.

## 7. Carrying Minimum Version Across HTTP and Multiple Instances

One way to keep state client-side is sending an **authenticated session token** holding scoped minimum versions, or some systems use illustrative headers:

```http
GET /orders/42 HTTP/1.1
X-Session-Min-Version: 12
```

Response:

```http
HTTP/1.1 200 OK
X-Resource-Version: 13
Content-Type: application/json

{"orderId":42,"status":"DELIVERED","version":13}
```

**These headers are custom examples, not standard HTTP headers understood automatically by every cache.** If `X-Session-Min-Version` is supplied by the client without validation, callers could demand absurd versions, inducing waits and heavy load. If tokens affect access rules or exposed data, bind them to session/tenant/resource and enforce authentication, size limits, expiration, and tamper protection.

A session token might contain:

```json
{
  "session": "S-opaque",
  "minimumVersions": {
    "tenant-9/order/42": 13
  },
  "issuedAt": "2026-12-01T10:00:00Z"
}
```

This JSON is a **payload illustration**, not a signed security token. In implementation:

- Do not use predictable sessionIds or expose sensitive details in unprotected tokens.
- If a client-held token backs the contract, the server must validate integrity, scope, and valid minVersion increments.
- Clients receiving parallel responses must **merge via max**, never overwriting a v13 token with a late-arriving v12 response.
- Specify whether milestones are shared when users open other tabs/devices. Single-tab `localStorage` does not sync everywhere automatically.
- Do not stuff versions of arbitrary numbers of resources into huge cookies; header sizes, privacy, and cardinality require budgets.

With a server-side store, an opaque sessionId maps to watermarks maintained server-side; responses just return the version for optional client or gateway verification. When a session expires per contract, the system may start a new guarantee scope, yet **must not silently reset mid-active-session** if monotonic reads were promised.

## 8. Caffeine + Redis + Spring Cache: Check Before Returning

Consider the read path:

```text
HTTP Request
   |
   v
Caffeine L1 -> Redis L2 -> Database / read replica / primary
```

If the session requires `minVersion=12`, the read path must check version at **every point that could return data**:

| Layer | Data | Action |
| --- | --- | --- |
| Caffeine L1 | v10 | Do not return; try next layer |
| Redis L2 | v11 | Do not return; try fresh-enough source |
| Database replica A | v11 | Replica not caught up; bounded wait or switch source |
| Primary or caught-up replica | v12 | May return and cache under control |

An entry whose TTL hasn't expired is **not automatically acceptable** if `version < minVersion`. On the other hand, if Redis has v12 while the source already committed v13, returning v12 still satisfies monotonic reads for floor=12; discovering v13 belongs to separate freshness/invalidation requirements.

### Spring Cache Does Not Automatically Create Monotonic Read Guarantees

Example:

```java
@Cacheable(
    cacheNames = "orderById",
    key = "#tenantId + ':' + #id"
)
public OrderSnapshot loadOrder(String tenantId, long id) {
    return repository.loadOrder(tenantId, id);
}
```

If this method returns v10 directly from cache when the session has already seen v12, `@Cacheable` has no awareness of the session's "floor." You need a **version-checking layer** around cache lookup or appropriate key/loader semantics; a plain `@Cacheable` call does not coordinate across sessions.

Do not simply append `minVersion` to the cache key to create a new key every time a session advances its milestone, e.g., `order:42:min12`, and consider consistency solved. That explodes cardinality and still loads v11 into that key if the source returns stale data. Better to cache by object identity and check the **value's version** before accepting it.

### When Deciding to Delete Invalid Keys

If a request sees L1 v10 yet needs v12, it can **bypass L1** and go to Redis/source; it can also conditionally delete stale L1. Be careful: an unchecked `evict(key)` can delete a v13 entry just written by another worker after the reader read v10. That doesn't necessarily corrupt data, yet causes extra misses and origin load. For conditional cleanup, use compare-and-delete by version/generation or equivalent control.

## 9. When the Source Has Not Reached Minimum Version

This is the main trade-off of monotonic reads. Suppose the session already saw v15, yet only replica v13 is available and the primary is unreachable:

| Option | Behavior | Preserves monotonic reads? |
| --- | --- | --- |
| Return replica v13 for fast response | User reverts to older version | **No** |
| Wait for replica to catch up to v15 with timeout | May increase latency | Yes, if returning only upon reaching v15 |
| Switch to primary / source with v15+ | Higher origin load | Yes, if primary genuinely supplies a qualifying version |
| Return `503`/`409` per contract suggesting retry | Temporarily no value to show | Does not emit a regressed successful read |
| Return v15 safely held in session | May satisfy contract for some screens | Yes if still permitted, permissions and business validity still hold |

**Do not keep old v15 on the client at all costs.** Some data has its own validity period or has been deleted / had access revoked. Monotonic reads must sit subordinate to security and business constraints. If read access was revoked, returning a saved copy can be a security bug; stop returning the value and follow access policy instead of using "already seen before" to skip permission checks.

HTTP status codes when the floor cannot be met must follow your API contract; no single code fits every system. For example, `503 Service Unavailable` may fit when the source is temporarily unable, paired with a backoff retry policy. Avoid infinite retry loops or storming the same key and worsening a cache stampede.

## 10. Object Deletion, Tombstones, and Epoch Changes

An object can be deleted or reset:

```text
order 42: v10 -> v11 -> DELETED(v12)
```

If the source returns "not found" without a version, how do you distinguish a state newer than v11 from a lagging replica that doesn't see the record? Thus, for strong monotonic read requirements, you sometimes need a **versioned tombstone**: a deletion marker carrying version v12, read and ordered like any other state.

Notes:

- A valid delete does not mean "returning the old object is fine because it has a high version"; the app must respect DELETED semantics.
- If `orderId=42` is recreated after deletion, avoid reusing `version=1` and erroneously comparing it below v12. Use an increasing **epoch/entity-generation** or non-reused IDs.
- Negative caching must distinguish **confirmed non-existence** from **timeouts/replica lag**. Do not store source failures as NOT_FOUND.
- For permission-gated data, tombstones and revocation events must follow security policy rather than waiting on TTL when delay is unacceptable.

## 11. Multiple Keys in One Response: Per-Key Monotonicity Is Not Enough

Suppose an API returns together:

```json
{
  "order": {"id": 42, "version": 12, "total": 900000},
  "payment": {"orderId": 42, "version": 8, "paidAmount": 700000}
}
```

The two `version` fields belong to **two different aggregates**; you cannot compare 12 against 8 to conclude payment is staler. Furthermore, each individual object can meet the session's minimum version while the **combination** is still not a valid snapshot: the order total changed while payment has not yet updated correspondingly.

If the response needs a unified snapshot, you may need:

- Snapshot/transaction isolation at the authoritative source.
- A **shared commit watermark** if the source genuinely provides a common transaction order.
- Event processing checkpoints or materialized views built at a consistent data version.
- Explicit intermediate states in the API, e.g., payment processing, instead of claiming the two figures are synchronized.

**Per-key monotonic reads do not replace multi-key transactions** and do not guarantee business transactions like order placement or money transfers are correct. Critical decisions must use the source and appropriate transaction rules.

## 12. Session Watermarks and Operational Costs

If a system has 100,000 active sessions tracking an average of 20 orders needing floors:

\[
100{,}000 \times 20 = 2{,}000{,}000\ \text{session–object milestones}
\]

Assuming each milestone carries an **estimated** 80 bytes total including key, value, and metadata:

\[
2{,}000{,}000 \times 80 = 160{,}000{,}000\ \text{bytes}
\approx 152.6\ \text{MiB}
\]

That is only illustrative watermark sizing, excluding replication, fragmentation, system overhead, skew, or headroom. If the session store runs on Redis Cluster, budget **per shard/node**, not just cluster total.

Options to reduce cost:

- Limit the resource groups guaranteed monotonic reads, rather than storing versions for every one-off search result.
- Use session TTLs and termination rules **per explicit contract**; do not silently drop watermarks while the session remains active.
- Use compact tokens when the source has a valid **shared version**, without merging independent per-key versions into an arbitrary number.
- Separate session metadata from `allkeys-lru`-evicted caches if losing metadata breaks the guarantee; apply persistence/recovery as required.
- Cap header/token sizes to prevent unbounded growth in version lists.

Storing watermarks and versions is not free either: every request may need to read and update the watermark, adding network RTTs. You can batch updates, keep state in session, or use tokens, provided you prove no regression window opens during instance switches.

## 13. Contention Between Concurrent Requests in the Same Session

With HTTP/2 or multiple tabs, one session can issue two parallel requests:

```text
Request A: starts, reads floor=10, source returns v11
Request B: starts, reads floor=10, source returns v12
Response B: finishes first, client sees v12
Response A: finishes later, client sees v11
```

If the contract evaluates **display/completion order**, this is a regression. An atomic `MAX` when writing the watermark still does not coordinate response A **being sent or rendered** after B already returned.

Handling approaches:

1. **Client anti-regression rendering:** each response carries version and resource identity; UI state only accepts versions no smaller than already displayed. Across multiple tabs, share milestones if the contract spans tabs.
2. **Server check right before replying:** after loading a snapshot, check the latest floor; if snapshot < floor, reload. Still watch races at the exact point of sending the response.
3. **Serialize operations per session–resource:** process requests or commit responses under ordered coordination; stronger, yet adds latency and complexity across instances.
4. **Define overlapping requests as concurrent:** if the requirement applies only to requests started *after* a response completed, you avoid requiring strict ordering between overlapping responses; the client should still guard against rendering backward.

Agree with the product team: does "not reverting to an older version" mean **server responses** or **what actually renders on screen**? The two scopes require different tests.

## 14. Relationship to TTL, Invalidation, and Cache Stampede

| Mechanism | How it helps | Limitation |
| --- | --- | --- |
| **Short TTL** | Reduces how long stale entries stay cached | Does not guarantee subsequent requests won't read stale data from a replica |
| **Post-commit invalidation** | Helps reload entries after source changes | Suffers read–fill races and lost events |
| **Versioned values** | Enables detecting cached entries below watermark | Does not by itself provide ordered source versions or session floors |
| **Conditional cache put** | Prevents a slow writer from writing a lower version over current value | Insufficient if key was deleted and no trusted min-version fence remains |
| **Single-flight** | Reduces duplicate misses and repeated origin loads | Does not create consistency if the loader reads a lagging replica |
| **Primary source fallback** | Can provide a fresh-enough version when replicas lag | Increases load/latency; needs proper replication/failover guarantees |
| **Cache namespace generation** | Avoids reading prior-generation keys once pointer switches | Does not track which version a session saw or ensure refills come from a fresh source |

For instance, if 1,000 sessions all require version 12 while Redis holds v10, do not let 1,000 independent requests hit the primary together. Share a single load keyed appropriately (e.g., `(tenantId, orderId, requiredVersionFloor)` or equivalent mechanism), cap concurrent loads, and retry with backoff.

However, coalescing tasks by key must respect floors: a request needing v15 cannot accept v12 merely because it joined another request's load. The task must raise the target minVersion or keep loading until satisfied or timed out.

## 15. Which Metrics Measure Monotonic Reads?

You cannot infer monotonic reads from hit ratio. A 99% cache hit rate can still regress versions when a session switches instances.

| Metric | What to observe |
| --- | --- |
| `monotonic_read_violation_count` | Count of times a response/UI attempted to serve/show a version below session watermark |
| `cache_version_below_floor_count` | How many potential cache hits were rejected due to low version |
| `session_floor_update_conflict_count` | Is watermark contention frequent? |
| `replica_wait_for_version_ms` | How long do replicas take to catch up to the floor? |
| `primary_fallback_rate` | How often must reads fall back to primary instead of replica/cache? |
| `read_version_retry_count` and `timeout_count` | Cost when sources haven't reached floor or are unavailable |
| `api_latency_p95/p99` | How much tail latency does the consistency guarantee add? |
| `cache_hit_ratio`, `source_qps` | Impact on speed and origin load |
| `invalidation_lag_ms` / `replica_lag_ms` | Where do version skews originate? |
| `session_watermark_store_errors` | Are watermarks getting lost or unreadable? |
| `cache_evictions`, `memory_used` | Are cache and session metadata budgets healthy? |

Define `violation_count` carefully: if the server **detects and blocks** an older candidate, that is a **prevented stale candidate**, not a wrong response actually returned. Separate *candidate rejected* from *violation actually observed*. Sample traces by **resource group, tenant bucket, or cache layer**, avoiding full sessionIds, orderIds, or cache keys in metric labels to prevent cardinality explosion and data leaks.

If measuring end-to-end, the UI should emit an event if it ever renders a version lower than previously rendered. That measures something distinct from server-side floor checks and cache candidates.

## 16. Mandatory Test Scenarios

1. **Repeated reads on one instance:** v10 → v10 → v11; no regression.
2. **Instance switch:** A returns v12; B holds Caffeine v10; next request via B must reject v10 and obtain v12+.
3. **Unsynced Redis:** L1 miss, Redis holds v11 while floor=12; must not return v11.
4. **Lagging replica:** primary v12, replica v10; must wait/switch source or error on timeout.
5. **Failover data rollback:** client saw v12, yet after failover the source only reaches v11; do not silently lower the floor.
6. **Reader refill race:** R loads v11, W commits v12 and invalidates, R puts late; ensure no regression or requests with floor=12 still reject v11.
7. **Out-of-order events:** consumer receives v12 then v11; do not overwrite v12 with v11.
8. **Lost session state:** Redis session store restarts or evicts entry; handle fallback/session termination explicitly per contract, not returning stale versions normally.
9. **Concurrent requests:** B returns v12 before A returns v11; if contract includes display order, UI does not render v11.
10. **Tombstones:** order v12 deleted; lagging replica returns unversioned "not found" and cache holds v11; verify state differentiation.
11. **Epoch change:** object deleted and recreated, version resets; key/version model prevents confusion.
12. **Multi-device session:** verify whether versions seen on device A persist when device B reads, per stated scope.
13. **Revoked access:** never use cached v12 to bypass new permission decisions.
14. **High load:** many sessions reject stale cache simultaneously; observe single-flight, primary fallback, source QPS, and p99.
15. **TTL and eviction:** entry v12 evicted, only replica v11 available; still must not return v11.

### Sequential Test Pattern

```text
Given:
  session=S, resource=order42, watermark=10
  L1-A = v12; L1-B = v10
  Redis = v11; primary = v12
When:
  GET via instance A -> returns v12; watermark becomes 12
  GET via instance B -> B sees L1 v10, Redis v11
Then:
  B must not return v10 or v11
  B must read an authorized source with version >= 12
  final successful response version >= 12
  session watermark never decreases
```

In real tests, intentionally pause at `GET cache`, `load source`, `put cache`, `raise watermark`, and response sending using latches/test coordination to reproduce races, rather than testing only sequential happy paths.

## 17. Practice Exercise: Multi-Region Order Status

An Order API operates across two read regions, using per-instance Caffeine and regional Redis. The database primary sits in Region A; Region B's replica occasionally lags by 2 seconds. While a user tracks order 42:

| Step | Region / source | Observed version |
| --- | --- | --- |
| 1 | Region A, primary-backed cache | v21 |
| 2 | Region B, Caffeine | v19 |
| 3 | Region B, Redis | v20 |
| 4 | Region B, database replica | v20 |
| 5 | Region A, primary | v21 |

**Tasks:**

1. State the monotonic reads contract for **session S / order 42**, specifying which requests must be ordered.
2. After step 1, what should the minimum version be? Why can steps 2–4 not return a successful response under the contract?
3. Propose waiting for replica B to catch up to v21 or reading Region A's primary with a timeout. Describe the response if neither is available.
4. Design how to preserve the watermark when the load balancer shifts session S from a Region A instance to Region B; state one drawback of client tokens and one of server session stores.
5. If the user just **successfully wrote v22** yet hasn't read v22, does pure monotonic reads require returning v22? What additional guarantee is needed?
6. Two concurrent requests return v23 then v22 in UI arrival order; how do you prevent rendering backward without locking all requests globally?
7. If the order is deleted at v24 then re-initialized under the same ID, how do you avoid a "version reset" causing confusion?
8. Define a metric suite covering cache-below-floor, primary fallback, replica wait, response violations, and API p99. Explain the origin-load cost of the new guarantee.

**Suggested answers:** Once the session receives v21, the minimum version for order 42 is 21. Any candidate v19 or v20 fails; the app must seek v21+, do a bounded wait, or error rather than lowering the floor. A write of v22 only forces the session to see that write when **read-your-writes** or a contract folding write watermarks into the session is added. UIs with concurrent requests should compare versions before rendering; business mutations must still rely on the authoritative source.

## 18. Pre-Production Checklist

- [ ] Contract specifies session, resource, tenant scope, and criteria for "subsequent reads."
- [ ] Monotonically increasing version/epoch exists from a standard source per object, or a valid ordering for projections.
- [ ] Timestamps, ETags, hashes, or random IDs are not used as orderings without corresponding guarantees.
- [ ] Per-session watermark/minVersion exists; storage, TTL, recovery, and sharing scope are defined.
- [ ] Watermark updates atomically via max; floor is never lowered when cache/session store fails.
- [ ] Caffeine/Redis cache hits check version before returning; valid TTL does not substitute for checks.
- [ ] Readers support waiting for replica catch-up, falling back to fresh-enough sources, or erroring on explicit timeouts.
- [ ] Cache puts guard against regression under concurrent loaders/invalidation.
- [ ] Accounted for record deletion, tombstones, epochs, and source version resets on failover/restore.
- [ ] Dedicated policies exist for read-your-writes, consistent snapshots, or linearizability if needed by business rules.
- [ ] Concurrent requests and UI rendering do not silently display older versions within the committed scope.
- [ ] Authorization and business validity periods are checked independently of watermarks.
- [ ] Origin load is bounded via single-flight, backoff, timeouts, and concurrency control.
- [ ] Metrics and tests cover actual violations, rejected candidates, replica lag, latency, QPS, memory, and session store failures.

## Summary

**Requiring reads not to revert to an older version** is a guarantee tied to the session's observed history: after seeing v12, subsequent valid reads for the same object must not return v11. TTL, invalidation, or a shared Redis cache help yet do not create this guarantee automatically, especially with multi-instance Caffeine, replica lag, and concurrent reads/writes. You need reliable ordered versions, per-session minimum milestones, version checks before returning data, fresh-enough refill paths, and safe failure behavior if milestones cannot be met. Testing with races, failovers, and end-to-end observability keeps the non-regressing experience intact while measuring impacts on latency, origin load, and cache capacity.
