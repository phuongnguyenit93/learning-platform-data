# Read-After-Write Through Caches and Observation Guarantees

A user updates their display name from `Minh` to `Minh Anh`. The profile update API returns `200 OK`, yet immediately afterward the profile page still shows `Minh`. An admin changes an order's status to `PAID`, yet an API reading from Redis or a CDN still returns `PENDING`. The database may have committed the write successfully; the issue is that **the cached read path has not yet observed the confirmed change**.

This is the **read-after-write** problem—or more accurately, depending on scope, **read-your-writes consistency (RYW)**. In **Database No SQL → Data Caching**, we will define what guarantees can genuinely be promised to users, what caches can and cannot do, and how to build a safe read path across multiple caches, database replicas, CDC, asynchronous indexes, and concurrent sessions.

Running example throughout:

```text
POST /users/U-101/profile
    { "displayName": "Minh Anh" }

Response:
    200 OK
    { "userId": "U-101", "revision": 18 }

Immediately afterward:

GET /users/U-101/profile
    -> should observe revision >= 18
       if the API promises read-your-writes.
```

You cannot simply say "written to NoSQL, so the user will definitely read it right away." You must inspect **what the write acknowledgment actually means**, **which tiers the read passes through**, and **what evidence proves the read data is fresh enough**.

> Specific configuration names, consistency levels, and invalidation mechanics differ across MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, application caches, and CDNs. Pseudocode in this lesson illustrates protocols, not a claim that every database exposes the same API. In real implementations, verify the exact product version, consistency levels, transactions, and failure semantics.

---

## 1. Define Terminology Before Designing

In practice, "read-after-write" gets used loosely for several distinct promises:

- **Read-your-writes (RYW):** once a session successfully writes, subsequent reads in that same session must observe that write or a valid later state.
- **Strong / linearizable read-after-write:** every client reading **after a write completes** sees state reflecting that write or a newer one in linearizable order. This is a stronger guarantee than single-session RYW.
- **Monotonic reads:** a session never reads backward to a state older than what it already observed.
- **Causal consistency:** causally related operations are observed in cause-and-effect order within the system's guaranteed scope.
- **Eventual consistency:** if writes stop and components recover, replicas eventually converge; **there is no fixed instantaneous deadline** implied by this name alone.
- **Bounded staleness / freshness SLO:** limits observation lag by explicit definitions and metrics, not an absolute synonym for RYW in every scenario.

For example, a system may satisfy:

```text
User who just edited their profile:
    sees revision 18 immediately.

Other users:
    briefly see revision 17 for 2 seconds.

Afterward:
    caches converge to revision 18.
```

This system can provide **session-scoped RYW** without **promising linearizable reads to all clients**.

## 2. Defining RYW via Ordering Relations

Suppose session \(S\) executes write \(W\), and \(W\) is acknowledged complete at time \(t_1\). A read \(R\) in the same session starting after \(t_1\) must reflect \(W\) or a valid state following \(W\) if the API promises RYW.

```text
Session S:

W: SET profile.name = "Minh Anh"
    |
    v
ACK committed, revision=18
    |
    v
R: GET profile
    |
    v
Observed revision >= 18
```

With concurrent writers, **reads do not have to return `"Minh Anh"` forever**. Example:

```text
W1: Minh -> Minh Anh, revision 18
W2: Minh Anh -> Mai, revision 19
R:  read revision 19 = Mai
```

If revision 19 is a valid update after W1, reading revision 19 satisfies RYW: the read observed history past W1. What must be prevented is **regressing to revision 17** as though W1 had never committed.

This guarantee requires a trustworthy ordering relation. A larger number does not mean newer if it comes from a different entity, generation, or epoch.

## 3. "Successfully Written" Must Have a Clear Meaning

Different milestones:

```text
REQUEST_RECEIVED
COMMAND_ACCEPTED
WRITE_APPLIED_ON_ONE_NODE
COMMIT_ACKNOWLEDGED_BY_REQUIRED_QUORUM
TRANSACTION_COMMITTED
REPLICATED_TO_READ_REGION
CACHE_UPDATED
CLIENT_RECEIVED_ACK
```

They are **not identical**.

For example, an API returns:

```http
HTTP/1.1 202 Accepted

{
  "operationId": "profile-change-101",
  "status": "PENDING"
}
```

This may only mean the command was durably enqueued into a workflow. You cannot demand that every `GET profile` immediately return the final mutation before the business command commits.

Conversely:

```http
HTTP/1.1 200 OK

{
  "status": "APPLIED",
  "revision": 18
}
```

if the contract states `APPLIED` means commit completed, then every `GET` in the same session promised RYW must observe a compatible revision. If the server only updated the cache while the durable store has not written yet, never use `APPLIED` to imply durable commit.

**The caching problem starts from the write ACK contract, not from TTL.**

## 4. Cache Layers That Can Participate in a Read

A request may pass through:

```text
Browser / mobile local state
          |
          v
HTTP cache / CDN / edge
          |
          v
API gateway cache
          |
          v
Application in-memory cache (Caffeine, local map...)
          |
          v
Distributed cache (Redis/Memcached)
          |
          v
NoSQL read replica / query projection
          |
          v
NoSQL authoritative data
```

With multiple tiers, fixing only Redis **is not enough**:

- Browsers may hold stale data in local state or HTTP caches.
- CDNs may serve cached responses per `Cache-Control`.
- Pod A invalidated its local cache while Pod B missed the event.
- Redis is fresh while the application's L1 cache is stale.
- Redis misses and reads a secondary experiencing replication lag.
- The source database is fresh while a search index or materialized read model lags behind.

Therefore, an RYW contract must specify **the read paths and tiers it covers**, not merely "the cache has a short TTL."

## 5. Table of Observation Guarantee Scopes

| Scope | Promise that can be made | What is required |
| --- | --- | --- |
| Same HTTP response | Caller receives committed state inside write response | Valid commit receipt |
| Same Java process | Reads on one pod never regress behind its writes | Update/verify local cache and source |
| Same login session | Reads after writes meet received revision | Session token/watermark carried across requests |
| Same device | Client preserves minimum version across page navigations | Preserve token, not just optimistic local state |
| Multiple devices for same user | Other devices see updates immediately too | Server-side watermarks or strong read paths, if promised |
| All clients in one Region | Post-commit reads are fresh everywhere | Region-wide consistency/authority + cache coherence |
| All Regions | Cross-region global freshness / linearizability | Strong distributed protocol, not just async replication |
| Search / list / reports | Queries reflect commits up to a point | Projection coverage/watermark, not just one item's version |

Never assume a design satisfying the top row automatically satisfies every row below it.

## 6. Timeline Example Causing "Wrote Yet Still Read Stale"

```text
T0  Source profile revision 17: "Minh"
T1  Redis cache = rev17
T2  Client POST update
T3  Source commits rev18: "Minh Anh"
T4  Server returns 200, revision=18
T5  Client GET profile
T6  Cache hits rev17: "Minh"
```

If the API promised RYW to this client, the `GET` at T5 broke that promise.

Direct cause: the read path **failed to check whether cached data was fresh enough relative to the write the client just received**.

## 7. How Does Cache-Aside Work?

Cache-aside, or lazy loading:

```text
GET:
    cache.get(key)
    if hit:
        return cached
    source.get(key)
    cache.set(key, result, TTL)
    return result

WRITE:
    source.update(key)
    cache.invalidate(key)
```

This pattern is popular because the cache stays simple and the source remains the authority. Yet correctness depends on ordering, errors, and concurrency.

### Realistic Guarantees

- Cache hits can be stale.
- Cache misses reading from the source can still be stale if the source path hits an eventual replica.
- Invalidation can fail.
- Invalidation can arrive later than another event or write.
- A reader handling a cache miss can repopulate stale data **after** the writer invalidated.

**Cache-aside does not promise RYW by default**, even when the writer deletes the cache right after commit.

## 8. Critical Race: Stale Cache Fill After Invalidation

Timeline:

```text
Initial source: revision 17.

Reader R:
  R1: cache miss.
  R2: reads source rev17 (fetched copy held in flight).
                    Writer W:
                      W1: commits source rev18.
                      W2: invalidates cache key.
                      W3: returns ACK rev18.
  R3: sets cache = rev17.

W's session:
  W4: GET profile -> cache hits rev17.
```

The cache was cleared **before** R wrote back the old value. Because R3 ran after W2, invalidation had no effect.

Diagram:

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as NoSQL authority
    participant W as Writer
    R->>C: GET profile
    C-->>R: MISS
    R->>D: READ profile
    D-->>R: revision 17
    W->>D: UPDATE profile
    D-->>W: COMMITTED revision 18
    W->>C: INVALIDATE profile
    C-->>W: OK
    W-->>W: Return ACK rev18
    R->>C: SET profile revision 17
    W->>C: GET profile
    C-->>W: stale revision 17
```

This is one reason **"write DB then delete cache" does not create strong guarantees** when in-flight reads exist.

## 9. Why "Deleting Cache Twice" Is Not a Correctness Proof

Some systems do:

```text
Update database
Delete cache
Sleep briefly
Delete cache a second time
```

This can lower stale-fill probability for some workloads, yet is not a general guarantee:

- A reader can stall longer than the sleep interval.
- Queues/invalidations can arrive late.
- Network partitions can drop one delete.
- App L1, CDN, or edge caches hold their own TTLs.
- A reader can still load from a stale replica **after the second delete**.
- Upon reconnect, an old event can update a projection/cache again.

If session-scoped RYW is needed, use **min-version validation and authoritative fallback** instead of relying on guessed sleep delays.

## 10. Designing with Per-Entity Version/Revision

An authoritative record:

```json
{
  "tenantId": "T1",
  "userId": "U-101",
  "displayName": "Minh Anh",
  "revision": 18,
  "generation": 1
}
```

Cache entries should carry matching metadata:

```json
{
  "key": "T1:profile:U-101",
  "payload": {
    "displayName": "Minh Anh"
  },
  "revision": 18,
  "generation": 1,
  "cachedAt": "2026-11-14T10:00:00Z"
}
```

Write response returns:

```json
{
  "status": "APPLIED",
  "userId": "U-101",
  "revision": 18,
  "generation": 1
}
```

Subsequent read requests in the same session pass the minimum version:

```http
GET /profiles/U-101
X-Min-Revision: 18
```

The server may return a cache hit only if the cached entry satisfies the version condition.

### Never Substitute Arbitrary Timestamps for Revisions

`updatedAt` values across machines may not form a reliable order. When versions are issued by the source authority, CAS/transactions, or a consistent protocol, they fit min-version reads cleanly.

## 11. Read Algorithm Satisfying RYW for One Key

Conceptual algorithm:

```text
readProfile(userId, minVersion):
    cacheEntry = cache.get(key)

    if cacheEntry exists and
       cacheEntry.generation matches expected generation and
       cacheEntry.revision >= minVersion:
        return cacheEntry

    sourceRecord = authoritativeRead(key)

    if sourceRecord satisfies minVersion:
        optionally populate cache safely
        return sourceRecord

    if sourceRecord cannot satisfy minVersion:
        WAIT within budget, or return NOT_READY/UNKNOWN

    if source unavailable:
        return UNAVAILABLE, not stale success
```

If `minVersion` is absent, the read path can use the cache per the endpoint's **freshness contract**. When token rev18 is present, cached rev17 must be skipped.

Crucial technical requirement: **`authoritativeRead` must actually provide the needed consistency**, not query a lagging eventual replica and loop comparing versions endlessly.

## 12. Strengths and Limits of Min-Version Tokens

For a key with monotonically increasing source revisions within a generation, tokens let you:

- Skip cached rev17 right after seeing write rev18.
- Avoid invalidating every layer within the same microsecond.
- Route to the source if the cache hasn't caught up.
- Let the client observe its own updates immediately.
- Allow background read models to update asynchronously.

However, tokens **do not create global linearizability**:

- Other clients without the token may still see rev17.
- Multi-entity queries need watermarks across multiple keys/partitions.
- Revisions across distinct aggregates cannot be compared directly.
- If a client drops its token, client-side RYW promises may no longer hold.
- If `revision` numbers reset after delete/recreate, comparisons break.
- If the authority rolled back an un-durable write, a token might point to an invalid revision; inspect commit contracts.

## 13. Separating `generation` and `revision`

Suppose an entity is deleted and recreated:

```text
Generation 5:
    revision 100, status DELETED.

Generation 6:
    revision 1, status ACTIVE.
```

Comparing:

```text
100 > 1
```

does not mean generation 5 is newer than generation 6.

Use:

```text
(entityId, generation, revision)
```

per authority rules, or an opaque commit sequence/token defined cleanly by the database.

A cache entry from generation 5 must never satisfy `minRevision=1` of generation 6 merely because `100 >= 1`.

**Generations/fencing prevent late retries and stale cache entries from an earlier entity incarnation.**

## 14. With Multiple Writers, Tokens Must Represent History Properly

Two users edit the profile:

```text
A commits rev18: "Minh Anh"
B commits rev19: "Mai"
A reads.
```

Reading rev19 satisfies RYW because it follows rev18. If client A **needs confirmation that A's own command committed**, reading the current profile isn't enough because writer B could have produced the same or a different value.

Distinguish:

- **RYW:** seeing state at least as recent as the write in a defined order.
- **Operation outcome lookup:** checking `operationId`/receipt to verify whether *command A itself* applied.
- **Business correctness:** did update rev19 obey invariants and authorization?

A response with `revision=19` **does not prove** operation A succeeded if A timed out without receiving a receipt.

## 15. Unknown Write Outcomes: Know Whether the Write Committed Before Promising RYW

Timeline:

```text
Client sends UPDATE profile.
Database commits rev18.
Network drops response.
Client receives TIMEOUT.
```

The client never received a commit receipt, so it has no proof the update was confirmed.

One option:

```text
POST /profile with operationId=change-101
    -> TIMEOUT

GET /operations/change-101
    -> APPLIED, revision=18

GET /profile with minRevision=18
    -> revision >=18
```

If the operation lookup fails too:

```text
status=UNKNOWN
```

Never read cached `rev17` and infer the write failed; never invent a brand-new `operationId` to resend a side effect.

**RYW starts after a write confirmation point with clear semantics**, whereas resolving unknown write outcomes is a related but distinct problem.

## 16. Cache Policies Must Respect Commit/ACK Boundaries

A broken write-through pattern:

```text
Update cache rev18
Return 200
Async update database later
```

If the database update fails or crashes, the caller already received "committed" even though the authority never persisted it.

When a product promises durable commits, the safer order is normally:

```text
Commit authoritative source.
Get durable commit receipt rev18.
Update/invalidate cache per policy.
Return successful response with rev18.
```

Still, as shown earlier, **invalidation alone still has races**; formal RYW should be protected on the read path via tokens or authority reads.

If a workflow genuinely requires updating cache before the source, the API must report it honestly as **accepted/pending**, never labeled committed unless guaranteed by contract.

## 17. Write-Through, Write-Around, and Write-Behind

| Strategy | How it works | Effect on RYW |
| --- | --- | --- |
| Cache-aside | Read source on miss; write source then invalidate | Needs version gating to stop stale hits/fills |
| Write-through | Write cache and source along a defined sync flow | Two non-atomic stores still have failure windows; clarify ACKs |
| Write-around | Write straight to source, skip populating cache, invalidate | RYW must bypass stale cache |
| Write-behind / write-back | Write cache first, flush source later | Incompatible with durable-commit ACKs unless cache/log carries full durability contract |
| Event-driven cache | Source commit -> outbox/CDC -> consumer updates cache | Has lag, duplicates, reordering; needs revision guards |
| Read-through | Cache layer loads source on miss itself | Still prone to read-before-write and invalidation races |

**Write-behind is not inherently wrong**, provided you define the authoritative store and durability of write ACKs. When the cache itself serves as the authority under a purpose-built protocol, that is a different problem from "caching data from a NoSQL authority."

## 18. Eventual Propagation via Outbox/CDC

A system:

```text
Command API
   |
   v
NoSQL authority commits rev18
   |
   +--> Outbox / Change Stream
             |
             v
        Event broker
             |
             v
        Cache updater
             |
             v
     Redis/cache rev18
```

Benefits:

- Does not block write responses until every cache updates.
- Provides replayability and lag observability.
- Multiple views can update from one source.
- Decouples write scaling from read scaling.

Trade-offs:

- Cache can temporarily sit at rev17.
- Events can duplicate.
- Consumers can process out of order.
- Events can stall or expire past retention.
- Rebuilds can load older snapshots.
- Cache updaters can partition away from subsets of nodes.

If the API promises immediate RYW, **session reads must bypass/wait/fall back**, rather than trusting CDC "usually takes only 50ms."

## 19. Out-of-Order Events Regressing Cache Versions

Timeline:

```text
Event E18: profile rev18, displayName="Minh Anh"
Event E19: profile rev19, displayName="Mai"
```

Consumer receives:

```text
1. E19
2. E18 (arrives late)
```

With blind overwrites:

```text
Cache rev19 -> rev18
```

A guard:

```text
Apply incoming only if:
    same generation and incomingRevision > cachedRevision,
    or generation is a valid successor.

On duplicate/outdated event:
    do nothing.
```

The condition must be **atomic at the cache key**—never execute `GET revision` then unconditional `SET` across concurrent consumers.

For **delta events**, dropping rev18 merely because rev19 arrived loses cumulative changes. Distinguish snapshot/upserts from delta/counter events, detect sequence gaps, and support replay/recompute.

## 20. A Redis Lua Script Updating Cache by Revision

Assume one Redis hash:

```text
KEYS[1] = cache:profile:T1:U-101
ARGV[1] = incomingGeneration
ARGV[2] = incomingRevision
ARGV[3] = JSON payload
ARGV[4] = TTL seconds
```

An illustrative script executing **compare-and-replace in one Redis execution**:

```lua
local key = KEYS[1]

local oldGen = tonumber(redis.call("HGET", key, "generation"))
local oldRev = tonumber(redis.call("HGET", key, "revision"))
local newGen = tonumber(ARGV[1])
local newRev = tonumber(ARGV[2])
local ttl = tonumber(ARGV[4])

if not newGen or not newRev or not ttl or ttl <= 0 then
    return { "INVALID" }
end

if oldGen and oldRev then
    if newGen < oldGen then
        return { "STALE_GENERATION" }
    end
    if newGen == oldGen and newRev <= oldRev then
        return { "OLD_OR_DUPLICATE" }
    end
end

redis.call("HSET", key,
    "generation", ARGV[1],
    "revision", ARGV[2],
    "payload", ARGV[3])
redis.call("EXPIRE", key, ttl)
return { "APPLIED" }
```

### Safe Scope of This Script

The script stops old events from overwriting **an existing newer cache entry**. However, if the entry was evicted or expired, old version metadata vanishes too. A late rev17 event can refill the empty key without an external source/version fence.

Additionally:

- The script does not protect the authoritative data source.
- Redis Cluster enforces hash-slot constraints across multi-key operations.
- Redis failover/persistence settings affect cache durability.
- If `generation` lacks meaningful ordering, `newGen > oldGen` cannot serve as a global rule.
- Read-your-writes still requires **min-version checks on reads**, even when cache writes use revision guards.

## 21. Metadata Fences to Block Stale Fills After Invalidation

A stronger pattern than basic cache-aside stores a **minimum allowable revision** or **invalidation epoch** for the key.

After source commit rev18:

```text
cacheFence[key] = minRevision 18
invalidate cached payload rev17
```

Reader R having read rev17 earlier checks atomically before filling:

```text
if loadedRecord.revision < cacheFence[key]:
    reject cache fill
else:
    allow write if version not older
```

This blocks stale-fill races **provided**:

1. The fence updates reliably before any write ACK promises coherence.
2. The fence is not lost or evicted before stale fills arrive.
3. Compare-and-write against the fence is atomic.
4. The fence matches the exact generation/version scope.
5. All writers and invalidation paths follow the same protocol.
6. Source reads obtain meaningful versions without misreading generations.

If the fence itself is a TTL-bound cache key and vanishes right before a delayed reader returns, the race reopens. Never treat an evictable marker as strong proof if the business requires global coherence.

**In many systems, session-scoped RYW using min-version + authoritative fallback is cheaper and easier to guarantee than global cache coherence.**

## 22. What If You Cannot Wait for the Cache to Catch Up?

A read specifies `minRevision=18`, while the cache holds only rev17.

Three contract-valid options:

**A. Bypass the cache and read the authoritative source**

```text
Cache rev17 < 18
  -> authoritative read
  -> source rev18
  -> return rev18
```

**B. Bounded wait for the projection/cache to catch up**

```text
Cache rev17 < 18
  -> wait for revision >=18, max 200ms
  -> if reached, return
  -> otherwise fall back or return NOT_READY
```

**C. Return a not-ready status**

```http
HTTP/1.1 503 Service Unavailable

{
  "code": "READ_MODEL_NOT_CAUGHT_UP",
  "requiredRevision": 18,
  "observedRevision": 17
}
```

These HTTP codes are illustrative; APIs may use `202`, `409`, `425`, or custom status envelopes per contract. What matters is **never returning rev17 as though it satisfied revision 18**.

Never wait unboundedly, since consumers can crash or hit network partitions.

## 23. Bounded Waits and Response Deadlines

Example:

```text
GET latency budget: 300ms

Cache lookup:          2ms
Wait for projector:   80ms
Authority fallback:  100ms
Response serialization: 5ms
```

Here the fallback fits comfortably within budget. However, if `wait` consumes 280ms and then triggers a 200ms source lookup, `GET` breaches its SLO.

Flow:

```text
remaining = requestDeadline - elapsed

if cache >= minRevision:
    return

if projection likely to catch up and sufficient budget:
    wait short bounded interval

if authoritative read fits remaining budget:
    fallback

otherwise:
    return NOT_READY/UNAVAILABLE with explicit semantics
```

**Enforce an overall request deadline** instead of per-layer timeouts that stack past what users tolerate.

## 24. Where Are Session Tokens Stored?

Options:

- **Response header or body:** write returns `minRevision`, and clients send it on subsequent reads.
- **Cookies / session tokens:** backend or client tracks watermarks per login session.
- **Server-side session store:** multiple devices or API servers share a governed watermark.
- **Database causal tokens:** where the database natively supports true session/causal consistency.
- **Request-local context:** supports read-after-write sequences within a single request/workflow.

Example:

```http
HTTP/1.1 200 OK
X-Entity-Revision: 18
```

Client:

```http
GET /profiles/U-101
X-Min-Entity-Revision: 18
```

### Security and Integrity

Never allow clients to abuse tokens to:

- Read another tenant's data.
- Force the server to look up an entity the user cannot access.
- Supply an arbitrarily huge version to stall requests indefinitely.
- Forge a receipt claiming a write committed.

Bind tokens to tenant/entity/session, sign them, or verify against source metadata. **Min-version is a freshness requirement, not proof of authorization or write success.**

## 25. What If the Client Loses Its Token?

User workflow:

```text
POST update -> response rev18.
Reload page -> JavaScript state loses rev18.
GET profile without minRevision -> cache rev17.
```

Systems storing revisions solely in in-memory component state fail across page reloads.

Define your RYW scope explicitly:

- Single request?
- Single browser tab?
- Entire login session?
- Across app restarts?
- Across multiple devices for the same user?
- Across Regional failovers?

If the promise is "anyone who edits their profile immediately sees changes across all devices," local client-carried tokens **are insufficient**. You need server-side per-user/per-entity watermarks or globally consistent read paths.

**Never advertise user-wide RYW if you only implemented single-tab RAM RYW.**

## 26. Read-Your-Writes Differs from Monotonic Reads

Suppose:

```text
Client read profile revision 20 from Pod A.
Next call hits Pod B and reads revision 18.
```

Even without a new write by this client, the second read **went backward**. That violates **monotonic reads**, not necessarily RYW relative to a specific write.

A session watermark can track:

```text
minimumObservedRevision = max(
    lastSuccessfulWriteRevision,
    lastReadRevision)
```

scoped accurately to entity and generation.

After every read or write, the client or server advances the watermark. Future reads must satisfy that watermark or return unavailable. **Monotonic reads** matter whenever apps bounce across pods, replicas, or Regions.

## 27. RYW Does Not Guarantee Atomic Multi-Key Snapshots

A dashboard API returns:

```text
Order status
Payment status
Inventory reservation
```

A source transaction may touch multiple records or services with independent state.

Checking only:

```text
order.revision >= 18
```

does not guarantee:

```text
payment = CAPTURED
inventory = RESERVED
```

come from the same logical snapshot.

Inspect:

- Is there an actual cross-key atomic transaction?
- Does the database provide a shared commit/causal token?
- Has the read model applied all related events?
- Which intermediate states does the domain permit?
- Can each status display its own freshness indicator?
- Is an authoritative composite read or saga state needed?

**Single-key RYW does not provide multi-source snapshot consistency.**

## 28. List Queries: Missing a Newly Created Item Is a Subtle Form of Staleness

Example:

```text
POST /orders -> creates O-501, commit revision 18.

GET /customers/C-10/orders
  -> result omits O-501.
```

An individual item cache has its own `revision`, whereas **a query result is a set of items**. How do you know "the list is updated enough" if the new item isn't in the list?

You cannot tell just by inspecting the revision of an existing item `O-500`.

Options:

1. **Projection watermarks** proving the source event creating `O-501` was processed.
2. **Query-scoped generations/versions** updated consistently with the source.
3. **Authoritative queries** for selected cases where supported by the DB.
4. **Client merging** verified write receipts temporarily into lists with clear semantics.
5. **Bounded wait** until the index passes the relevant checkpoint.
6. **Return `SYNCING`/stale indicators** if coverage cannot be proven.

**Proving absence is harder than proving presence**, especially when queries hit GSIs, search indexes, or full-page caches.

## 29. Projection Watermarks: Understand Scope Accurately

A partitioned stream:

```text
Partition P0: applied offset 2100
Partition P1: applied offset 1800
Partition P2: applied offset 2400
```

Offsets are not directly comparable across partitions. A single number `2400` does not mean the entire projection processed every event up to a global point.

If `O-501` sits on P1 at offset 1900 while P1's projector is at 1800, the list cannot yet claim to include `O-501`.

Include metadata such as:

```json
{
  "streamPartition": "P1",
  "requiredOffset": 1900,
  "appliedOffset": 1800
}
```

or a stream-contract barrier/commit token. Queries spanning multiple partitions need coverage proof across all relevant partitions.

**Consumer offsets track progress within one stream partition—they are not record revisions.**

## 30. List Query Caches Need Dedicated Invalidation

Example:

```text
cache key:
  orders:T1:C-10:first-page:PAID:sort-desc
```

An order transitioning `PENDING → PAID` must refresh:

- `PENDING` queries (remove item).
- `PAID` queries (add item).
- Pages affected by sort order.
- Per-status counts and summaries.
- Possibly separate store/admin caches.

Deleting the **order detail** cache does not automatically update **query result** caches.

With hundreds of filter combinations, invalidating every query cache eagerly can be expensive. Options:

- Query/tenant-scoped generations.
- Short TTLs aligned with realistic freshness SLOs.
- Event-driven invalidation by index dependencies.
- Caching only high-frequency queries.
- Query-first projection design.
- Min-watermarks or authoritative fallbacks for RYW-mandated queries.

## 31. Negative Caching: `NOT_FOUND` Also Has a Version

A cache may store:

```text
profile:T1:U-101 -> NOT_FOUND, TTL=60s
```

Then a new user is created successfully. An immediate post-create `GET` still gets `NOT_FOUND` from the negative cache.

If the API promises RYW on creation, treat **negative cache entries** like stale data:

```text
Create commits rev1/generation1.
Client GETs with min token.
Cached NOT_FOUND cannot satisfy token.
Bypass and fetch authoritative record.
```

System-wide, maintain invalidation/fences or policies ensuring negative caches converge within SLA.

**`NOT_FOUND` is a time- and scope-bound observation**, not an eternal truth.

## 32. Deletes and Tombstones: Never Resurrect Deleted Data

Example:

```text
Source revision 21: profile DELETED.
Cache invalidated.
Delayed event revision 20: profile ACTIVE.
```

If a consumer writes rev20 to an empty cache key, the deleted profile **reappears**.

Solutions:

- Tombstones / versioned deletion receipts.
- Generation/revision guards.
- Tombstone retention long enough to outlive late replays.
- Consumer deduplication and ordering.
- Rebuilds from source applying delete events.
- Cache keys binding tenant, entity, and generation.
- Verifying deletion across L1, L2, CDN, and search per policy.

**Deleting is not merely calling `DEL key` and discarding all metadata** when asynchronous replay and privacy rules exist.

## 33. TTL Lifecycles and Freshness SLOs

A misconception:

```text
Cache TTL = 30 seconds
=> read after write definitely sees new data within 30 seconds.
```

Reality:

- TTL can restart on a post-write refill from a lagging replica.
- An outer L1 or CDN tier may hold a longer TTL.
- Refreshing can renew TTL while the source remains slow.
- Exact expiry belongs to cache engine semantics, not committed-state guarantees.
- Negative caches follow their own lifetimes.
- Broken event consumers keep refilling stale data.

TTL **bounds entry age under favorable assumptions**; it never delivers RYW at write ACK time.

Measure freshness SLOs end-to-end from source commit, not from configured TTLs.

## 34. Multi-Tier Caches: Versions Must Be Checked at Every Serving Boundary

Suppose:

```text
L1: rev17
Redis L2: rev18
Source: rev18
```

If the API returns L1 rev17 before checking Redis, Redis being fresh fails to save RYW.

Policy:

```text
Request carries minRevision=18.

L1 entry rev17 -> reject
L2 entry rev18 -> accept
Return rev18
```

If L2 also holds rev17, fall back to the source.

For CDNs/HTTP caches, classify endpoints:

- Public with no private RYW needs: cacheable per freshness contract.
- Private user/session-specific: proper keys and authz; use `private`/`no-store` where needed.
- Strong status endpoints: bypass CDN or use strict revalidation semantics.
- `GET profile` with min-token: CDN must vary on token or avoid serving insufficiently fresh entries.

Never let a public cache share keys solely by URL when responses depend on tenant or permissions.

## 35. HTTP `Cache-Control` and `ETag`

A server returns:

```http
HTTP/1.1 200 OK
ETag: "profile-U101-g1-r18"
Cache-Control: private, max-age=30
```

Then the client sends:

```http
If-None-Match: "profile-U101-g1-r18"
```

`ETag` enables conditional revalidation and saves bandwidth, yet **does not automatically ensure RYW** if revalidation runs against a stale tier or the API fails to tie `ETag` to the authority.

A `304 Not Modified` must be issued strictly under valid representation validators and freshness policies. If the server cannot verify a copy at least as new as `minRevision`, never return `304` just because a stale local cache matched the client's `ETag`.

Endpoints updating sensitive data may prefer `Cache-Control: no-store` over complex token choreography, trading off latency and origin load.

## 36. CDNs and Regional Edges: Narrow Observation Scopes

A write in Region A:

```text
Authoritative Region A: rev18.
Edge Singapore:         rev18.
Edge Frankfurt:         rev17.
```

One user switching networks or locations in the same session can route to a different edge.

If the promise is **RYW across all edges**, you need:

- Causal/min-version tokens carried on requests.
- Edge bypass/routing to the authority or a fresh-enough replica.
- A global invalidation protocol with strong coverage if avoiding tokens.
- Never assuming CDN purges finish synchronously everywhere.
- Bounded waits and honest responses if an edge cannot satisfy freshness yet.

**"Global cache purge request accepted"** differs from **"every edge has stopped serving old copies."**

## 37. Cross-Region Replication and Failover

Example:

```text
Write committed in Region A, revision 18.
Replication A -> B async.
Moments later client routes to Region B.
B only has revision 17.
```

If Region B serves cached rev17, RYW breaks.

Contract-dependent options:

- Sticky routing back to Region A briefly or until a watermark catches up.
- Session token/`minVersion` and **waiting for B to catch up**.
- Falling back to the authoritative Region if network connectivity allows.
- Strong cross-region commit/read protocols if required by the system.
- Returning `NOT_READY`/unavailable instead of stale data on RYW-mandated APIs.

During failover, also ask: under which **durability/replication guarantee** was revision 18 ACKed? If a write lacked durability across failover, holding token 18 cannot conjure lost data back. **Consistency and durability are two distinct axes.**

## 38. Session Tokens Are Not Free Global Sequences

Separate entities:

```text
Order A revision 18
Order B revision 6
Profile P revision 100
```

You cannot send:

```text
GET Order B?minRevision=100
```

merely because the session saw Profile P at revision 100. Per-entity versions do not share a common axis.

Design tokens as:

```json
{
  "scope": "profile",
  "entityId": "U-101",
  "generation": 1,
  "minRevision": 18
}
```

or an **opaque database causal token** with broader scoped semantics.

If a session touches thousands of entities, avoid storing unbounded per-key maps; retain key workflow tokens with size caps, expiry, and rules for when to fall back to the source.

## 39. An Explicit RYW API Contract

Example:

```http
PATCH /v1/profiles/U-101
Content-Type: application/json
If-Match: "g1-r17"

{
  "displayName": "Minh Anh"
}
```

Response:

```http
HTTP/1.1 200 OK
ETag: "g1-r18"
X-Read-Min-Token: "opaque-authority-token"

{
  "userId": "U-101",
  "displayName": "Minh Anh",
  "revision": 18
}
```

`GET`:

```http
GET /v1/profiles/U-101
X-Read-Min-Token: "opaque-authority-token"
```

Response when satisfied:

```json
{
  "userId": "U-101",
  "displayName": "Minh Anh",
  "revision": 18,
  "readConsistency": "READ_YOUR_WRITES"
}
```

Response when not yet satisfied:

```json
{
  "code": "MIN_VERSION_NOT_AVAILABLE",
  "status": "NOT_READY",
  "retryAfterMs": 150
}
```

`If-Match`/expectedVersion guards **write concurrency**; `X-Read-Min-Token` guards **read observation points**. The two tokens relate yet play distinct roles.

## 40. Java Code: A Min-Version Read Policy

Assume types:

```java
public record EntityVersion(
        long generation,
        long revision
) {}

public record VersionedProfile(
        String userId,
        String displayName,
        EntityVersion version
) {}

public interface ProfileCache {
    VersionedProfile get(String cacheKey);
    void putIfNewer(String cacheKey, VersionedProfile value);
}

public interface ProfileSource {
    VersionedProfile readAuthoritative(
        String tenantId, String userId);
}
```

Service:

```java
public final class ProfileReadService {
    private final ProfileCache cache;
    private final ProfileSource source;

    public ProfileReadService(
            ProfileCache cache,
            ProfileSource source) {
        this.cache = cache;
        this.source = source;
    }

    public VersionedProfile get(
            String tenantId,
            String userId,
            EntityVersion minVersion) {

        String key = tenantId + ":profile:" + userId;

        VersionedProfile cached = cache.get(key);

        if (satisfies(cached, minVersion)) {
            return cached;
        }

        VersionedProfile authoritative =
                source.readAuthoritative(tenantId, userId);

        if (!satisfies(authoritative, minVersion)) {
            throw new ReadNotReadyException(
                "Authority cannot satisfy requested version");
        }

        cache.putIfNewer(key, authoritative);
        return authoritative;
    }

    private boolean satisfies(
            VersionedProfile profile,
            EntityVersion minVersion) {

        if (profile == null) return false;
        if (minVersion == null) return true;

        EntityVersion actual = profile.version();

        return actual.generation() == minVersion.generation()
            && actual.revision() >= minVersion.revision();
    }
}
```

This is a **design template**, omitting `ReadNotReadyException` and concrete adapters; not a complete application. Where delete/recreate exists, whether a larger `generation()` satisfies RYW depends on domain/protocol; this example strictly enforces the same generation. `putIfNewer` must use **atomic compare-and-write**; separate `GET` then `SET` in Redis has a race.

In particular, `ProfileSource.readAuthoritative` must genuinely enforce the required **read consistency**. Naming an eventual read `readAuthoritative` does not make it strong.

## 41. Java: Runnable Demo Simulating Stale Cache and Tokens

This standalone Java 17 snippet shows: source committed revision 18; cache still holds revision 17; read with min token skips the cache and returns from the source.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class ReadYourWritesDemo {
    record Profile(String name, long revision) {}

    static final class Store {
        private volatile Profile source =
                new Profile("Minh", 17);

        private final Map<String, Profile> cache =
                new ConcurrentHashMap<>();

        void seedOldCache() {
            cache.put("U-101", new Profile("Minh", 17));
        }

        synchronized Profile commitUpdate(String newName) {
            Profile previous = source;
            source = new Profile(
                    newName, previous.revision() + 1);
            return source;
        }

        Profile read(String key, long minRevision) {
            Profile entry = cache.get(key);
            if (entry != null
                    && entry.revision() >= minRevision) {
                return entry;
            }

            Profile authoritative = source;
            if (authoritative.revision() < minRevision) {
                throw new IllegalStateException(
                        "Required revision unavailable");
            }

            // In this demo the cache holds a single key.
            // Production requires atomic put-if-newer.
            cache.compute(key, (ignored, previous) ->
                    previous == null
                      || previous.revision()
                            < authoritative.revision()
                    ? authoritative
                    : previous);

            return authoritative;
        }
    }

    public static void main(String[] args) {
        Store store = new Store();
        store.seedOldCache();

        Profile committed =
                store.commitUpdate("Minh Anh");

        System.out.println(
                "Write ACK revision=" + committed.revision());

        Profile result =
                store.read("U-101", committed.revision());

        System.out.println("Read=" + result);
    }
}
```

Expected output:

```text
Write ACK revision=18
Read=Profile[name=Minh Anh, revision=18]
```

**Demo limitations:** `ConcurrentHashMap.compute` is atomic only within one JVM. It does not protect across multiple pods, Redis failovers, CDNs, replica lag, delete generations, or unconfirmed writes. `volatile`/`synchronized` provide intra-JVM visibility, not distributed commits. This example solely illustrates the **`minVersion` read path**.

## 42. Multi-Node Caches Must Enforce Compare-and-Set at the Store

Suppose two projectors receive:

```text
P1: event revision 18
P2: event revision 19
```

Both run:

```text
GET cachedRevision
if incoming > cachedRevision:
    SET payload
```

Possible interleaving:

```text
P1 reads rev17
P2 reads rev17
P2 SETs rev19
P1 SETs rev18
```

The cache regresses.

Move the comparison into an **atomic store operation**, such as:

- Redis Lua script on the same key/slot.
- Engine-supported CAS primitives/transactions.
- Version-aware write conditions.
- Single keyed workers with ordering **plus** replay guards.
- Snapshot replacements carrying source versions rather than blind overwrites.

Even when cache writes are version-gated, **RYW `GET`s must still verify `minRevision`** because the cache may simply not have caught up yet.

## 43. A Read-Only Fast Path Must Never Silently Overwrite the Source

A read API `GET /profile` detecting a stale cache may perform:

```text
cache <- source
```

That is **cache repair**, valid with authorization, version checks, and bounded load. Never do the reverse from a stale cache:

```text
source <- cache
```

because stale caches will overwrite committed source data.

If a read path ever needs to update the source for a special migration/protocol, design it as an explicit **conditional business write**, never calling it harmless read repair.

**The authoritative source must remain unambiguous and never yield ownership to a cache/projection merely for read convenience.**

## 44. RYW Across Local Caches on Multiple Pods

A Java application uses Caffeine L1:

```text
Pod A:
    GET profile -> cache rev17

Pod B:
    PATCH profile -> source rev18
    publish invalidation

Pod A:
    has not received invalidation yet
    GET profile -> rev17
```

If the load balancer routes the session from B to A after `PATCH`, RYW breaks.

Approaches:

- Min-version tokens travel with requests to whichever pod handles them.
- L1 cache hits verify versions.
- Distributed invalidation helps pods catch up faster without replacing the contract.
- Session affinity is an optimization, never a guarantee during pod crashes or deploys.
- Invalidation events can duplicate, reorder, or drop; maintain replay or TTL/fallbacks.

**"Same user" does not mean "same process"** in multi-replica applications.

## 45. If the Client Keeps Optimistic State, Does the Server Still Need RYW?

A UI might do:

```text
User edits name -> local state = "Minh Anh"
API returns success -> UI keeps new name.
```

This improves UX, yet:

- Page reloads lose local state.
- Switching devices loses local state.
- Another API call can read stale data and overwrite local state.
- After timeouts/`UNKNOWN`, the UI can show false success.
- A valid concurrent writer may change the name.
- Lists and searches can still lag.

Optimistic UI is not proof of **database/cache RYW**. It should rely on verified write receipts and pair with status/`minVersion` reads.

## 46. Caches Can Be Deliberately Eventual and Still Meet Product Goals

Not every query needs instant RYW.

Example:

```text
Search product catalog:
    tolerates a few seconds of update lag.

Public article view count:
    accepts approximate counts.

Personal profile detail:
    must see own changes immediately.

Payment status:
    requires authoritative outcome.

Inventory last unit:
    conditional write at authority.
```

Classify by **business semantics and risk** rather than enforcing one global policy across all endpoints.

A system is well-designed when it commits clearly:

```text
- After PATCH profile: GET detail in the same session has RYW.
- User search: eventual, p99 freshness <= 5s.
- Analytics page: watermarked and refreshed per minute.
```

What matters is **explicit, tested promises**, not making every view instantaneously synchronous.

## 47. MongoDB: Read Concern, Write Concern, Sessions, and Caches

MongoDB provides read/write concerns, read preferences, and session/causal consistency under specific conditions. Specify:

- Which write concern is required before ACKing writes?
- Do subsequent `GET`s read from primary or secondary?
- Does the read concern meet the freshness requirement?
- Are session/causal tokens or operation times propagated?
- Can reads return from Redis/Caffeine/CDN before ever reaching MongoDB?
- Does the data span multi-document transactions?

A driver session/causal guarantee (when used properly per contract) **does not automatically span across a Redis cache**. If a cache hit returns rev17 before MongoDB is called, the driver's causal session never gets a chance to protect the response.

### A Pattern

```text
MongoDB update commits revision 18.
API response includes revision 18.
GET carries minRevision 18.
Redis entry rev17 -> bypass.
Read via MongoDB path satisfying required consistency.
Return rev18.
```

Never assume reading from a secondary with `readPreference=secondary` yields RYW simply because the primary write ACKed.

## 48. MongoDB: Watch / Change Streams and Invalidation

Flow:

```text
MongoDB source
    -> change stream
    -> cache invalidation/update
```

Requirements to handle:

- Resume tokens/checkpoints and oplog retention.
- Duplicate event delivery.
- Ordering scoped appropriately to collection, shard, or transaction.
- Reconnecting after stream interruptions.
- Cache updaters never overwriting newer versions.
- Deletes, replaces, renames, and schema evolution.
- Seeing an event at the consumer does not mean every local/edge cache already processed it.

Change streams help caches **eventually catch up**; guaranteeing RYW right after write ACK still requires `minVersion`/source reads or a synchronous invalidation protocol with clear scope.

## 49. DynamoDB: Base Tables, GSIs, Streams, and Caches

In DynamoDB, query/read semantics differ across:

- Base table `GetItem`/`Query` with supported read-consistency options.
- Global Secondary Indexes (GSIs) with asynchronous propagation.
- DynamoDB Streams driving projections/caches.
- External cache layers like Redis or in-app caches.
- Global Tables / multi-region with mode-specific replication and consistency semantics.

Example:

```text
UpdateItem base table:
    profile revision 18 committed.

GSI:
    has not reflected revision 18 yet.

Redis:
    still holds revision 17.
```

`GetItem` via the appropriate authority and consistency option supports sufficiently fresh reads within bounds. By contrast, a GSI `NOT_FOUND` or Redis rev17 **is not proof** that the write failed to commit.

When updating caches/projections from Streams, enforce properly scoped event IDs/sequences, idempotent consumers, checkpoints, replay/rebuild, and `minRevision` fallbacks.

Never assume every DynamoDB API, GSI, and Global Table Region shares the same strong-read guarantee.

## 50. Cassandra/ScyllaDB: Consistency Levels and Caches Are Not Independent

In CQL, read and write consistency levels govern observable data.

A rule of thumb like:

```text
WRITE QUORUM
READ ONE
```

does not guarantee reads always see the latest write across every topology and concurrency pattern. Conditions involve replica overlap, timestamps, concurrent writes, hinted handoff, repairs, topology, and read paths.

When adding a Redis/Caffeine cache:

```text
CQL read at appropriate CL
    -> cache
```

a `GET` hitting cached rev17 **no longer executes a CQL read**; every argument about query CL is bypassed unless the cache verifies versions.

To design RYW:

- Define the consistency contract required at authoritative reads.
- Store meaningful application revisions/generations.
- Propagate `min` tokens after writes.
- Bypass stale caches.
- If a replica path cannot satisfy the min token, select an appropriate CL/authority or return not-ready.
- For LWT/conditional writes, separate `[applied] = false` from `UNKNOWN` timeout outcomes.

Never blindly raise or lower CL just to "fix" stale caches; align with capacity, latency, and correctness contracts.

## 51. Redis: Fast Cache Reads Do Not Equal Global RYW

Redis commonly acts as a distributed cache, yet:

- Reads can hit lagging replicas depending on client/config.
- Eviction can drop both payloads and version fences.
- TTL expiry never updates the authoritative source.
- Failovers can alter cache visibility and durability.
- Redis Cluster slot routing, `MOVED`/`ASK`, and stale client topology caches introduce error conditions.
- Two Java pods can keep stale local L1 copies even while Redis is fresh.
- Cache scripts are atomic only per key/instance, not system-wide transactions with the NoSQL source.

A Redis key holding `revision=18` lets the server **verify** observation points on read; it does not prove other keys or CDNs are at matching revisions.

## 52. Multi-Entity Dependencies

For example, a customer renames themselves and opens an order page:

```text
Profile source:
    U-101 displayName="Minh Anh", rev18.

Order read model:
    orderCard.customerName="Minh", rev7.
```

If the read model denormalizes customer names, committing Profile rev18 does not automatically update Order cards.

There are two distinct semantics:

**Snapshot semantics:** the order card intentionally preserves the name at order placement time. Then `"Minh"` is accurate, not stale.

**Current-profile semantics:** the order card must display the current name. This requires propagating updates from profiles to the orders projection, or valid joins/enrichment reads.

When specifying RYW, state explicitly:

```text
RYW of the Profile entity?
Or RYW of every view depending on Profile?
```

The second promise is far broader and may require dependency tokens, composite snapshots, or source-backed enrichment.

## 53. Permission Changes Are a Special Cache Case

A user's admin role is revoked:

```text
Authority:
    role ADMIN -> USER, rev18.

Authorization cache:
    still ADMIN, rev17.
```

This is not merely stale UX; it can be a **security vulnerability**.

Never apply catalog freshness policies to authorization:

- Define dedicated revocation policies and SLOs.
- Require authority checks or token revocation/versioning where needed.
- Never let clients elevate privileges via version headers.
- Bind cache keys to tenant, role, and permission scope.
- Enforce invalidation protocols and fail-closed behavior when verification fails.
- Long-lived JWTs with stale claims need revocation or session-version strategies.

**The admin's RYW does not substitute for preventing revoked subjects from using old privileges.** That is a global/security consistency requirement, not merely a session guarantee.

## 54. Cache Consistency and Business Command Correctness

For an action:

```text
POST /inventory/reserve
```

never do:

```text
cache.available > 0
    -> return CONFIRMED
```

because the cache can lag.

Instead:

```text
Read/display cache stock for UX.
At reservation:
    conditional write on inventory authority.
    verify commit/result.
    return CONFIRMED only with receipt.
```

Then update the cache via events or invalidation.

Even when the customer's `GET` has RYW, **RYW does not replace atomic conditional writes** when two users race for the last item.

## 55. RYW and Cache Stampedes

When a writer invalidates a hot key:

```text
1000 clients GET same key -> cache miss.
1000 requests hit NoSQL source.
```

The system can overload, spiking latency or triggering uncontrolled stale fallbacks.

Mitigations:

- Per-key single-flight / coalescing.
- Bounded concurrency and admission control.
- Short waits on a shared cache fill.
- Controlled negative caching.
- Jitter / soft TTL for eventual endpoints.
- Version-guarded cache warming.
- Protected source fallback budgets.
- Per-tenant/key rate limits.

Still, **single-flight does not create RYW on its own**. If the fill leader reads rev17 from a stale replica, 1,000 clients all get stale data. Check fill versions against min tokens or watermarks.

## 56. Stale-While-Revalidate Applies Only When Permitted by Contract

A cache may return:

```text
Cached rev17 immediately.
Background refresh to rev18.
```

This is **stale-while-revalidate**—great for low-sensitivity public data.

Unsuitable when an endpoint promises:

```text
After PATCH profile rev18, session GETs never return rev17.
```

Unless the cache enforces:

```text
if cachedRevision >= minRevision:
    allow stale-while-revalidate
else:
    bypass/wait/fail
```

A `stale` response can expose `dataRevision`, `staleAge`, and `freshnessMode` so consumers aren't misled.

## 57. Avoid Relying on Infinite Session Pinning for RYW

A simple idea is **sticky sessions**: after a write, keep routing the client to the pod or Region that handled it.

This cuts stale reads yet is not a complete guarantee:

- Pods can crash.
- Load balancers reroute during deployments.
- That pod's own L1 cache might fail to invalidate cleanly.
- Source replicas can fail over.
- Mobile apps switch networks and Regions.
- Tokens/sessions can expire.
- CDNs in front of pods still return old cached copies.

Sticky routing is an **optimization**; `minVersion`/authority checks are the **freshness verification mechanism**.

## 58. Measuring Freshness via Commit and Observation Timestamps

Let:

- \(t_w\): time the source write is confirmed committed per contract.
- \(t_v\): time a read path observes the matching new revision.

Visibility lag:

\[
L_{\mathrm{visibility}} = t_v - t_w
\]

In distributed systems, comparing clocks across two machines introduces skew; use same-clock-domain instrumentation, correlated traces, or source commit/event timestamps with bounded error.

Hypothetical example:

```text
Source commit:           T0
Outbox publish:         +40 ms
Broker delivery:       +70 ms
Projector apply:        +30 ms
Redis visible:         +10 ms

End-to-end visibility: ~150 ms
```

This is the **convergence latency** of an async path, not an instant RYW promise. A `GET` at T0+20ms must bypass or wait if it requires the new revision.

## 59. Minimum Metrics

```text
# Source and writes
write_committed_total
write_unknown_outcome_total
source_commit_latency_p95_p99
source_revision_current

# Cache
cache_hit_total
cache_miss_total
cache_entry_revision_lag
cache_stale_hit_rejected_total
cache_min_version_bypass_total
cache_fill_rejected_old_version_total
cache_negative_hit_total
cache_invalidation_failures_total
cache_local_l1_staleness_total
cache_evictions_total

# Read guarantees
ryw_read_requests_total
ryw_read_satisfied_from_cache_total
ryw_read_satisfied_from_authority_total
ryw_read_not_ready_total
ryw_read_violation_detected_total
read_min_revision_wait_seconds
read_your_writes_latency_p95_p99
monotonic_read_regression_total

# Events / projections
cdc_source_to_cache_lag_seconds
projector_checkpoint_lag
projector_duplicate_events_suppressed_total
projector_out_of_order_events_total
projection_reconciliation_mismatches_total

# Capacity
source_fallback_qps
singleflight_waiters
read_timeout_total
cache_stampede_events_total
```

Metric names are illustrative, not built-ins across every engine. Never put high-cardinality raw `userId`/`orderId` values into labels; keep operation details in access-controlled logs and traces.

## 60. Tracing a `GET` That Returned Stale Data

A helpful trace:

```yaml
traceId: req-789
tenantScope: T1
entityKeyHash: profile-hash-101
request:
  operation: GET_PROFILE
  minGeneration: 1
  minRevision: 18
l1Cache:
  hit: true
  generation: 1
  revision: 17
  accepted: false
redis:
  hit: true
  generation: 1
  revision: 17
  accepted: false
source:
  readMode: authoritative
  generation: 1
  revision: 18
result:
  revision: 18
  satisfiedReadYourWrites: true
```

Traces pinpoint **which tier was stale** and whether the server bypassed the cache properly. Never dump sensitive profile/PII payloads unnecessarily into traces.

## 61. Test 1: Update Followed Immediately by `GET`

```text
Given:
    Source = rev17.
    Cache L1/L2 = rev17.

When:
    PATCH profile -> committed rev18.
    Same session GET profile with token rev18.

Then:
    GET returns rev18 or later valid revision.
    No cache rev17 is returned.
```

Measure:

- Chosen read path.
- Latency against SLO.
- Cache bypass count.
- Authority version.
- User-visible value.
- Response correctness if another writer concurrently produced rev19.

This is only the first test; concurrency races involving in-flight fills remain.

## 62. Test 2: Stale Fill After Invalidation

Using barriers/harness:

```text
Reader R:
    1. cache miss.
    2. read source rev17.
    3. PAUSE before cache.set().

Writer W:
    4. commit rev18.
    5. invalidate/cache fence.
    6. return ACK rev18.

Reader R:
    7. resume cache.set(rev17).

Writer W:
    8. GET with minRev18.
```

Expected:

- W's `GET` never returns rev17.
- If fenced, the stale fill is rejected.
- Without a fence, if the cache temporarily holds rev17, the `minVersion` read still bypasses properly.
- Do not "pass" merely because lucky timing made the race rare.

**Deterministic race tests** beat firing 10,000 random requests with no pause control.

## 63. Test 3: Out-of-Order Event Arrival

```text
Event rev18 -> cache updated.
Event rev19 -> cache updated.
Event rev17 -> delayed duplicate.
```

Expected:

- Cache never regresses to rev17.
- `putIfNewer` is atomic across concurrent consumers.
- Even if the cache key was just evicted, the system still upholds RYW for clients carrying `minRev19`.
- For delta events, gaps never silently drop required deltas.

Tests should assert both **stored cache revision** and **read-path responses**.

## 64. Test 4: Negative Cache Before Create

```text
T0: GET user U-NEW -> NOT_FOUND cached.
T1: CREATE user -> source generation1 revision1 committed.
T2: Same session GET U-NEW.
```

Expected: `GET` never returns cached `NOT_FOUND` when the client supplies the create token; the source record is read via authority.

If an API for other users accepts eventual reads, apply a dedicated freshness SLO for negative caches. Test both contracts instead of one blanket assertion.

## 65. Test 5: Delete and Recreate

```text
Generation 2 rev99: deleted.
Generation 3 rev1: recreated.
Old cache event gen2 rev98 arrives late.
Old DELETE retry arrives late.
```

Expected:

- Cache never resurrects gen2.
- Delete retry never deletes gen3.
- `GET` with `min` token `gen3 rev1` never accepts `gen2 rev99`.
- Rebuilds preserve tombstone/generation semantics.

## 66. Test 6: Moving Across Pods and Regions

```text
PATCH request -> Pod A / Region A.
GET request   -> Pod B / Region B.
```

Expectations per contract:

- Cross-region session RYW: token travels along; `GET` satisfies token or returns `NOT_READY`/routes appropriately.
- Single-region RYW only: contract/API states scope explicitly and routing aligns.
- Strong global reads: Region B never returns stale data.
- Token lost on reload: does the test catch gaps against the published scope?

Never test only within one JVM if production runs multiple pods.

## 67. Test 7: List Projection Missing Newly Created Record

```text
POST create order O-501 -> source committed.
GET list orders (via read model) -> event not yet applied.
```

Expectations:

- List promised eventual: may lag within freshness SLO; measure it.
- List promised RYW: token/barrier/query fallback prevents omitting `O-501`.
- A newer revision on an existing item does not prove full result-set coverage.
- When CDC consumers die, the API responds within budget/contract rather than hanging forever.

## 68. Test 8: Auth Role Revoked

```text
T0: Authorization cache says ADMIN.
T1: Authority commits role revoked.
T2: Session/API attempts protected operation.
```

Expected per **revocation security contract**: never rely on stale caches to grant revoked privileges. This typically demands fail-closed behavior or authoritative checks—stronger than single-admin RYW.

Test the revoked subject, the admin writer, and every API reading authorization caches.

## 69. Comprehensive Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Update rev18 then `GET` same session | Never returns rev17 |
| T02 | Cache-aside stale fill | Min-token protects; fence rejects if active |
| T03 | Redis update events out of order | Never overwrites newer rev |
| T04 | L1 rev17, L2 rev18 | Never returns stale L1 for `minRev18` |
| T05 | CDN edge A fresh, edge B stale | RYW/global scope enforced properly |
| T06 | Negative cache before create | Session `GET` never returns false `NOT_FOUND` |
| T07 | Delete then recreate entity | Generations/tombstones hold |
| T08 | Client loses token on reload | Published scope promise still holds |
| T09 | Cross-region replication lag | Wait/route/not-ready, never stale success |
| T10 | Authority read timeout | Never falls back to stale on RYW endpoints |
| T11 | List projection missing item | Watermark/fallback or explicit eventual |
| T12 | Concurrent writer rev19 | Reading rev19 satisfies causal order |
| T13 | Cache eviction drops fence | Never falsely claims global coherence |
| T14 | Projector crash/replay | Cache converges; RYW read path stays accurate |
| T15 | Outbox/CDC gap | Detected and rebuilt |
| T16 | Cache stampede after invalidation | Bounded source fallback and SLO met |
| T17 | HTTP 304 from stale edge | Revalidation checks accurate revision/validator |
| T18 | Auth role revoked | Never grants access from stale cache |
| T19 | Write timeout after commit | `UNKNOWN` operation reconciled properly |
| T20 | Write ACK only `ACCEPTED` | Never falsely promises committed RYW |
| T21 | Multi-key dashboard | Never infers global snapshot from one token |
| T22 | Cache key missing tenant scope | Zero cross-tenant leakage |
| T23 | Slow read after cache bypass | Deadlines and not-ready handled cleanly |
| T24 | Cache TTL refresh extends staleness | Freshness SLO measured from source |
| T25 | Stale event after privacy delete | Sensitive data never resurrected |

Run tests on representative topologies: multi-pod apps, distributed caches, replicas/Regions, and stream processors wherever production uses them.

## 70. RYW Design Acceptance Criteria

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-01 | Clearly defined RYW scope (session, entity, Region, device) | API contract review |
| AC-02 | Write ACKs have explicit commit semantics | Transaction/driver contract tests |
| AC-03 | Valid revision/generation or causal tokens exist | Source write/read tests |
| AC-04 | Session carries write watermark across subsequent `GET`s | HTTP/API integration tests |
| AC-05 | Cache hits validate min-version | rev17 vs. `minRev18` test |
| AC-06 | Source fallback has sufficient consistency | Authoritative read test |
| AC-07 | Exhausting budget never returns stale as success | Deadline / `NOT_READY` test |
| AC-08 | Stale fills after invalidation are handled | Deterministic race test |
| AC-09 | Cache updates never overwritten by older events | Concurrent projector test |
| AC-10 | Cache eviction / fence loss never breaks RYW | Redis eviction test |
| AC-11 | Negative caches never mask same-session creates | Create/read test |
| AC-12 | Delete/recreate enforces generations/tombstones | Late replay test |
| AC-13 | L1/L2/CDN respect request freshness | Multi-layer cache test |
| AC-14 | Cross-pod/session routing never drops tokens | Load-balancer test |
| AC-15 | Cross-region behavior matches published promise | Replication lag/failover test |
| AC-16 | List queries use coverage/watermarks or explicit eventual contract | Create-then-list test |
| AC-17 | Read-my-writes never infers commit from timeouts | Unknown-outcome test |
| AC-18 | Auth checks never trust policy-violating stale caches | Revocation security test |
| AC-19 | Stale cache bypasses never overload the source | Load/soak test |
| AC-20 | Metrics detect stale responses and lag | Observability test |
| AC-21 | Rebuilds and CDC replays never resurrect deletes | Backfill/repair test |
| AC-22 | Java code avoids racy read-then-write cache guards | Concurrent fill test |
| AC-23 | Consistency and latency SLOs measured separately | End-to-end benchmark |
| AC-24 | Cache keys and tokens never cause cross-tenant leaks | Security isolation test |

## 71. Practice Exercise 1: Defining Guarantee Scope

A service has:

```text
Write API -> MongoDB primary.
GET detail -> Redis.
GET list -> search index.
GET stats -> daily aggregate.
```

After a user changes an order status from `PENDING` to `PAID`, answer:

1. Which endpoint can use item-revision RYW?
2. Which endpoint needs a projection watermark because results are a set?
3. If only Redis is invalidated, does search update immediately?
4. If the user switches devices, does browser-token RYW still hold?
5. When payment status is critical, which source should be queried?
6. If the API advertises "every `GET` sees updates immediately," what extra protocols are needed?

**Hint:** each read path has its own consistency/freshness contract; a per-item token does not prove whole-index search coverage.

## 72. Practice Exercise 2: Drawing an Interleaving Causing Stale Cache

Given:

```text
Reader R: cache MISS, source GET rev5, cache SET rev5.
Writer W: source SET rev6, cache INVALIDATE.
```

Tasks:

- Write a step order leaving the cache at rev5 while the source holds rev6.
- Explain why invalidating before ACK is insufficient.
- Add `minRev6` on W's reads and describe the fallback path.
- Propose a version fence and the conditions for the fence to hold.
- If the fence is evicted, how does W still preserve RYW?

**Hint:** R reads rev5 pre-commit yet `SET`s rev5 post-invalidation; token validation on the read path is the final barrier.

## 73. Practice Exercise 3: Profile Deletion and Negative Caches

Scenario:

```text
T0 GET U-NEW -> NOT_FOUND cached.
T1 CREATE U-NEW -> committed generation1 rev1.
T2 GET same session -> ?
T3 DELETE U-NEW -> generation1 rev2 tombstone.
T4 RECREATE U-NEW -> generation2 rev1.
T5 Late event generation1 rev1 arrives.
```

Design:

- Token contract across create/delete/recreate.
- Negative cache handling at T2.
- Tombstone/invalidation at T3.
- Generation guard at T5.
- Cache key/tenant isolation.
- Tests ensuring deleted data never leaks.

## 74. Practice Exercise 4: Multi-Tier Caches

```text
Browser cache: rev10
CDN:           rev11
Java L1:       rev12
Redis L2:      rev13
Source:        rev13
Client needs:  rev13
```

Questions:

1. Which tiers can satisfy `minRev13`?
2. How do you stop the browser/CDN from returning rev10/rev11 before Java checks?
3. If the client omits the token, does the contract change?
4. If Redis evicts the entry, what semantics must the source read enforce?
5. Should an operation-status API use `no-store`?

Hint: request freshness must be enforced at **every tier authorized to return a response**, not only the bottom tier.

## 75. Practice Exercise 5: RYW for List Queries

An order creation command:

```text
POST /orders -> O-501 committed.
```

The search index updates after 3 seconds.

Tasks:

- How can the list show `O-501` right away if required by the UI?
- Does `O-500`'s min-version prove the result set contains `O-501`?
- How are event-stream offsets/watermarks used?
- If the query spans multiple stream partitions, which checkpoint suffices?
- Under what UX policy can clients merge receipts into lists?
- Should pagination ordering be tested when a new order inserts?

## 76. Practice Exercise 6: Designing Java Profile Reads

Create interfaces:

```java
interface CacheReader {
    VersionedProfile get(String key);
}

interface SourceReader {
    VersionedProfile readAuthoritative(String tenant, String id);
}
```

Implement `get(tenant, id, minVersion)` with:

1. Cache entry checking generation/revision.
2. Source fallback when cache is stale.
3. Overall deadline and explicit `NOT_READY` response if source fails to satisfy.
4. Atomic version-aware cache fills.
5. Logging of min version, observed version, and cache tier.
6. Tenant/user authorization.
7. Tests for stale fills, cross-pod local caches, and source outages.

Never assume a `volatile` field synchronizes across JVMs.

## 77. Sample Runbook When a Customer Just Saved Yet `GET` Returns Old Data

### Phase A — Identify the Broken Promise

1. Does the endpoint promise RYW or only eventual freshness?
2. Is scope a tab, session, account, Region, or all clients?
3. Was the write ACK `APPLIED` or `PENDING`?
4. Did the write return a receipt, version, or generation?
5. When did the post-write `GET` start, and which min token did it carry?

### Phase B — Isolate the Read Path

6. Did the browser serve from local cache?
7. Did the CDN return an old response before reaching the API?
8. What revision does the target pod's Java L1 hold?
9. What revision does Redis L2 hold?
10. Which replica or read projection was queried?
11. What revision does the source authority hold?
12. Did the cache key match tenant, entity, and generation?

### Phase C — Check Concurrency and Propagation

13. Did a stale fill run after invalidation?
14. Did a consumer process out-of-order or duplicate events?
15. Is CDC/outbox/checkpointing lagging or past retention?
16. Did a delete/recreate lose a tombstone?
17. Has another Region caught up yet?
18. Was the min-version token dropped across a reload or reroute?

### Phase D — Recover Without Corrupting Data

19. For RYW requests, bypass stale caches to a sufficiently consistent authority.
20. Never force-write the source from a stale cache.
21. Throttle fallback QPS to prevent stampedes.
22. Replay/repair projections using version guards.
23. Fix invalidation/fences if a race caused the issue.
24. When the authority is unavailable, return not-ready instead of stale success on strong APIs.
25. Audit permissions and sensitive data after invalidation.

### Phase E — Postmortem

26. Re-run deterministic stale-fill tests.
27. Measure the rate of rejected stale cache hits.
28. Measure p95/p99 source-to-cache visibility lag.
29. Verify cross-pod and cross-region token propagation.
30. Clarify contracts so users know which paths are eventual.
31. Add alerts when freshness/RYW violations exceed thresholds.
32. Document runbooks for cache, CDC, and source outages separately.

## 78. Misconceptions to Eliminate

**"We deleted Redis after writing, so `GET` is guaranteed fresh."** False: stale cache fills after invalidation and L1/CDNs can still serve old copies.

**"Short TTL = read-your-writes."** False: TTL only limits entry age, not immediate post-commit visibility.

**"Fast cache reads mean accurate reads."** Latency and consistency are independent properties.

**"RYW means every user immediately sees the same version."** RYW is typically session-scoped; global visibility is stronger.

**"Same session always hits the same pod."** Load balancers, deploys, and failovers switch pods.

**"Reading a higher revision of a different entity suffices."** Per-entity revisions are not globally comparable.

**"A `GET` from an eventual replica confirms the source committed."** It can be stale or missing; verify against the right source/consistency contract.

**"A `NOT_FOUND` from cache means create never happened."** Negative caches can be stale.

**"The read model updated order details, so the order list is accurate too."** Lists need coverage over query results/indexes, not just one item.

**"Invalidating all query caches is free."** Filter combinations, pages, and hot keys multiply fan-out and cost.

**"`ETag` creates strong consistency."** `ETag` is a validator; it must revalidate against an appropriate source.

**"Redis Lua solves stale fills, eviction, and cross-region sync automatically."** Scripts are atomic only within Redis's scope; outer boundaries remain.

**"Update timed out and `GET` returned old data, proving the update failed."** It may have committed while the response dropped; run an operation outcome lookup.

**"Client optimistic UI shows the new data, so the backend achieved RYW."** UI state is not proof of server/NoSQL reads.

**"Stale auth caches are just like stale catalog caches."** Access-control data carries security exposure requiring stricter contracts.

**"Stale-while-revalidate works for every API."** On strong/RYW reads, never return entries below `minVersion`.

**"Bypassing caches everywhere is best."** Unchecked bypasses overload NoSQL; use selective fallbacks, bounded concurrency, and capacity planning.

## 79. Checklist Before Claiming an API Supports RYW

```text
[ ] Write responses carry clear commit semantics.
[ ] Each entity has valid revisions/generations or causal tokens.
[ ] minVersion is preserved across reads in the promised scope.
[ ] Tokens are not lost when switching pods/Regions within scope.
[ ] Tokens cannot be abused by clients to bypass authorization.
[ ] L1/L2/CDN never serve stale without checking freshness.
[ ] Source fallbacks use matching read consistency.
[ ] When source cannot satisfy, API returns clear NOT_READY/UNAVAILABLE.
[ ] Cache-aside stale-fill races have been tested.
[ ] Cache updaters use atomic version-aware applies.
[ ] Eviction does not break assumptions of version fences.
[ ] Negative caching is handled on creates.
[ ] Deletes/tombstones/generations prevent resurrection.
[ ] List/search queries use watermarks/coverage if promising RYW.
[ ] CDC/outbox replays handle deduplication, ordering, and gaps.
[ ] Eventual views have explicit freshness SLOs.
[ ] Authorization caches enforce dedicated revocation policies.
[ ] Cache bypasses/fallbacks have capacity budgets.
[ ] Metrics track cache-stale-hits and RYW read failures.
[ ] Fault tests run across multi-pod, multi-layer caches.
[ ] Product/API docs accurately state observation scopes.
```

## Conclusion

**Read-after-write through caches** is not merely deleting a key after writing NoSQL. It is a **contract defining what can be observed after a confirmed write**, specifying **session, entity, device, pod, Region, query type, and source consistency scope**. Session-level read-your-writes is a narrower promise than every reader seeing updates instantaneously; read models and eventual indexes serve non-critical queries well yet must never silently replace authoritative reads on strict correctness paths.

Durable designs rely on **versioned/generational commit receipts, min-version tokens carried across reads, version validation at every cache layer able to respond, and authoritative fallbacks or bounded waits**, combined with invalidation/event propagation, atomic version-aware cache updates, tombstones, replay, and reconciliation. Pay special attention to races like **stale fills after invalidation, out-of-order events, negative caching, delete/recreate, dropped tokens across pods/Regions, and list queries missing new items**.

Finally, validate using **histories and fault injection**, not just happy paths: commit then read immediately, pause readers before cache fills, replay old events, crash consumers, simulate source outages, and test cross-region lag. The goal is to **serve sufficiently fresh data wherever promised, report honestly when evidence falls short, and keep caches as performance accelerators rather than misleading sources of truth**.
