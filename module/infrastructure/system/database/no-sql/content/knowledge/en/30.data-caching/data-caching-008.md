# Negative Caching and the Bug of Turning Absent Data into Persistent Results

## 1. A Record Was Just Created Yet the System Still Says "Does Not Exist"

A Java application stores product details in NoSQL and uses Redis to reduce queries:

~~~text
t=00:00  GET /products/P101
         Redis miss -> database returns NOT_FOUND.

t=00:01  Service sets cache key "P101 does not exist",
         TTL = 24 hours.

t=00:02  Admin creates product P101 successfully in the database.

t=00:03  GET /products/P101
         Redis hits negative entry -> API returns 404.

t=12:00  Product P101 genuinely exists in the database,
         yet the API continues returning 404 from cache.
~~~

Here, data that **did not exist at one point in time** was turned into a **long-lived conclusion of non-existence**. The database never lost the record; the cache stored a temporary truth for far too long without any mechanism to revoke it when reality changed.

Developers often enable negative caching to avoid repeatedly querying non-existent keys. This technique is sensible when applied conditionally, yet easily introduces hard-to-diagnose bugs:

- A user registers an account, yet the API still claims the username is absent or the profile has not been created.
- An order has committed, yet the status endpoint keeps returning `NOT_FOUND`.
- A newly imported product fails to appear on the detail page.
- Status from a lagging replica gets cached as "does not exist."
- A downstream timeout is accidentally converted into `null` and cached as a missing record.
- Deleting an item leaves a stale cache resurrecting the deleted record, or an old negative entry hides a newly created item.

This lesson belongs to the **Database No SQL** module, **Data Caching** chapter. The focus is not merely Redis syntax, but **the meaning of absence, data authority scope, and how long a `NOT_FOUND` conclusion is permitted to live**.

### Learning Objectives

After this lesson, you should be able to:

1. Distinguish **cache miss**, **cached negative result**, **source `NOT_FOUND`**, **transient error**, **stale read**, and **business deletion**.
2. Understand negative caching mechanics, benefits against *cache penetration*, and the risk of turning transient absence into prolonged inaccuracy.
3. Design positive/negative TTLs, invalidation, key namespaces, and staleness bounds.
4. Identify races among reading `NOT_FOUND`, creating data, retries, invalidations, and cache fills.
5. Use versions, generations, and conditional writes to prevent stale negative entries from overwriting newer state.
6. Diagram cache-aside, read-after-write, multi-level caches, and failovers.
7. Write Java examples with Redis, classify repository outcomes explicitly, and evaluate Caffeine/Spring Cache.
8. Connect MongoDB, DynamoDB, Cassandra/ScyllaDB, and Elasticsearch/OpenSearch under eventual consistency in NoSQL systems.
9. Choose metrics and test cases proving negative caching does not break business correctness.

## 2. What Is Negative Caching?

**Negative caching** means storing a result signifying **object not found**, **no matching results**, or **a condition not met**, in order to avoid repeating an expensive query for a period of time.

Example:

~~~text
GET product P999
   |
   v
Cache miss
   |
   v
Database: NOT_FOUND
   |
   v
Cache NEGATIVE(P999) for 10 seconds
   |
   v
Repeated GET P999 -> return NOT_FOUND from cache
~~~

### 2.1. Why Cache "Nothing Found" Results Too?

If an API receives 100,000 requests for a non-existent ID, caching only found records does not help; every request hits the database.

Negative caching can:

- Cut wasteful queries to NoSQL.
- Lower latency when many queries hit the same non-existent key.
- Curb traffic from bots/crawlers or clients repeatedly typing wrong IDs.
- Reduce pressure on indexes and read replicas.
- Prevent repeated stampedes on a few missing keys.

### 2.2. Conditions for Negative Caching to Be Correct

The `NOT_FOUND` conclusion must originate from a **read path with sufficient reliability for the business**, and the conclusion's lifetime must fit the likelihood that the data will be created or updated shortly afterward.

If a service only learns "not seen on a replica," it may lack sufficient evidence to claim "the authoritative source confirms absence."

### 2.3. Negative Is Not an Exception

A valid `NOT_FOUND` can be a normal business outcome. Timeouts, server errors, permission denials, parse failures, or open circuit breakers are **different states**; never collapse all of them into a shared `null`.

### 2.4. A Negative Entry Is Not a Database Tombstone

A cache entry `NEGATIVE(P101)` states **this read path did not find P101 at a specific time and scope**.

A storage tombstone is deletion metadata supporting replication, compaction, and protecting deleted state. The two concepts differ in function, lifetime, and protocol. Never treat a cached `NOT_FOUND` as a `DELETE` command or proof of physical deletion.

## 3. Four Scenarios That Must Never Share One `null` Value

A profile cache typically involves these states:

| State | Meaning | Origin of conclusion | Handling |
|---|---|---|---|
| `CACHE_MISS` | Cache knows nothing about the key | Cache lookup | Query authoritative source |
| `POSITIVE` | Cached value present | Cache lookup | Return if freshness/authz passes |
| `NEGATIVE` | Cached a not-found conclusion | Previous source read | Return `NOT_FOUND` only within TTL/policy |
| `ERROR`/`UNKNOWN` | Existence could not be determined | Timeout, 5xx, throttle, driver error | Return error / controlled retry; never cache as `NOT_FOUND` |

### 3.1. Mistakes with `Optional.empty()`

A repository may return:

~~~java
Optional<Product> findById(String id);
~~~

When `Optional.empty()` represents **source-confirmed absence**, that makes sense. However, if a service catches every exception and returns `Optional.empty()`, the cache can no longer tell outages apart from absence.

### 3.2. Code You Should Never Write

~~~java
public Optional<Product> findProduct(String id) {
    try {
        return repository.findById(id);
    } catch (Exception error) {
        return Optional.empty(); // Dangerous: turns an error into NOT_FOUND.
    }
}
~~~

A 30-second outage can cause the system to cache thousands of false `NEGATIVE` entries and keep returning 404 for hours even after the database recovers.

### 3.3. Returning 503 Differs from Returning 404

When the database is unreachable:

~~~text
503 Service Unavailable
~~~

is more honest than:

~~~text
404 Not Found
~~~

provided the API contract classifies this failure as unavailable. Never turn poor availability into a claim that data does not exist.

### 3.4. A Cached Negative Entry Must Be a Meaningful Object

Instead of setting an ambiguous `null` value, store:

~~~json
{
  "kind": "NOT_FOUND",
  "observedAtEpochMs": 1794645000000,
  "source": "authoritative-products",
  "schemaVersion": 1
}
~~~

The timestamp is only metadata. It does not guarantee the conclusion remains true; TTL, read source, and invalidation still govern validity.

## 4. Cache Miss and Negative Cache Hit Are Two Distinct States

### 4.1. Cache Miss

~~~text
Redis GET product:P101
-> nil
~~~

No cache entry exists, meaning **the cache does not yet know** whether the product exists.

### 4.2. Negative Cache Hit

~~~text
Redis GET product:P101
-> "N"
~~~

The system previously stored a `NOT_FOUND` conclusion. If the key is still valid, it can return 404 without querying the database.

### 4.3. Why Using `null` as a Sentinel Breaks Easily

Some caches forbid `null`; some frameworks treat `null` as a valid value; Redis `GET` returning `nil` means the key is absent. If code uses `null` for both miss and negative, the system can:

- Fail to curb cache penetration.
- Falsely cache timeouts as absent.
- Lose track of when to query the source.
- Lose track of whether the negative entry expired.

### 4.4. How to Model It

~~~text
CacheLookup =
  MISS
  HIT_VALUE(value, metadata)
  HIT_NOT_FOUND(metadata)
~~~

And for source lookups:

~~~text
SourceLookup =
  FOUND(value, version)
  AUTHORITATIVE_NOT_FOUND(observation)
  UNAVAILABLE(error)
  FORBIDDEN
  INDETERMINATE
~~~

Not every system needs that many classes, yet **the semantics of each path must remain distinct**.

## 5. "Not Found" Also Depends on Query Scope

### 5.1. No Record with Exact ID

~~~text
GET product P101 by canonical primary key -> not found.
~~~

This can be a negative caching candidate if source/consistency are strong enough.

### 5.2. Empty Search Results

~~~text
SEARCH title contains "keyboard"
-> empty results.
~~~

Zero hits in a search index **does not prove** no matching product exists in the canonical source, because the index may still be catching up.

### 5.3. Absent Within One Tenant

~~~text
GET tenant=T17 product=P101 -> NOT_FOUND
~~~

does not mean `product=P101` is absent in tenant `T18`.

### 5.4. Not Authorized to View

A service may intentionally return 404 instead of 403 to avoid disclosing resource existence. That is a security/API policy, not proof that **the entity genuinely does not exist**.

Never cache access-hiding results under a global key shared across all users.

### 5.5. No Longer Exists Because Deleted

A deleted resource may yield 404 or 410 per API contract. When IDs can never be reused, a negative conclusion is more stable. If the business allows recreating the same ID, cached negatives still need expiration/invalidation.

### 5.6. Not Yet Visible Before Commit

An order creation workflow may have a `PENDING` state before creating the source record. Absence in a read replica is not proof the order will never exist; returning the operation's `PENDING`/`UNKNOWN` status is usually better than a long-lived 404.

## 6. Timeline of "Not Found" Becoming a Long-Lived Falsehood

~~~mermaid
sequenceDiagram
    participant C as Client
    participant Cache as Redis
    participant API as Product Service
    participant DB as NoSQL Source
    C->>API: GET P101
    API->>Cache: GET product:P101
    Cache-->>API: MISS
    API->>DB: Read P101
    DB-->>API: NOT_FOUND
    API->>Cache: SET NEGATIVE TTL=24h
    API-->>C: 404
    Note over DB: P101 is created successfully
    C->>API: GET P101
    API->>Cache: GET product:P101
    Cache-->>API: NEGATIVE
    API-->>C: 404 even though source has data
~~~

### 6.1. What Went Wrong?

The initial read wasn't wrong: at that instant P101 truly did not exist. The mistake was **letting a negative conclusion live for 24 hours with no invalidation upon creation**.

### 6.2. Business Impact

A brand-new product becomes "invisible" on the API even though create returned 201. Users hit contradictory experiences; monitoring shows a healthy database and high cache hit rates, making the bug easy to miss.

### 6.3. What If TTL Is 15 Seconds?

The system can still return 404 for up to roughly the remaining TTL, assuming the key isn't refreshed or held by another cache tier. If the app accepts 15-second eventual visibility, that can be a deliberate choice. If the API promises immediate read-your-writes, it is still insufficient.

### 6.4. What If Invalidation Fires After Create?

When Product Service commits P101, it must delete/overwrite the negative entry or emit an event to the cache invalidator. However, **simple cache deletion also has races**, analyzed shortly.

## 7. Why NoSQL Makes Negative Caching Harder

Not every NoSQL store is always eventual, yet many deployments involve:

- Replicas with varying read consistency levels.
- Asynchronously updated global secondary indexes (GSIs).
- CDC-driven search projections.
- Cross-Region replication.
- Multi-tier caches.
- Multi-step command/transaction workflows.
- Asynchronous TTL sweeps and tombstones.

A GET can return not-found from a replica or index even though the source write succeeded.

### 7.1. "Not Found on a Replica" Is an Observation, Not an Absolute Conclusion

~~~text
Source primary: item P101 exists, version 8.
Read replica:   item P101 not yet replicated.
~~~

If the API caches `NOT_FOUND` from the replica for an hour, a few seconds of replication lag becomes a one-hour outage.

### 7.2. Never Judge Consistency by Label Without Checking the Contract

For instance, quorum reads, strongly consistent reads, and read-index queries carry specific semantics per engine and scope. Never assume a GSI query or external search has the same consistency as a primary-key read on the canonical table.

### 7.3. Negative Cache and Read-After-Write

If a client just created a record and immediately runs GET, post-create reads may need to:

- Bypass negative cache by session/operation.
- Use the DTO returned directly by create.
- Read from the authoritative owner.
- Require a minimum version/revision before accepting a cached entry.

### 7.4. Practical Principle

**A cache can assert "does not exist" only as strongly as the source it queried, and only for as long as the business allows that assertion.**

## 8. When Does Negative Caching Provide Clear Benefits?

### 8.1. Non-Existent Key Queried Repeatedly

~~~text
10,000 repeated GETs for product P999.
Source lookup takes 10 ms.
Negative TTL = 5 seconds.
~~~

When the exact same key is hammered, only a few queries hit the source per TTL window, cutting load significantly.

### 8.2. Bots Scanning the ID Space

If a bot generates a distinct ID per request, per-ID negative caching **does not help** because the hit rate is near zero—and it fills Redis with useless keys. Use rate limiting, validation, bounded cache sizes, and anti-abuse controls.

### 8.3. Metadata with Low Change Probability

An invalid code in a rarely changing catalog can carry a longer negative TTL than a newly created order, yet still needs invalidation policies when the catalog expands.

### 8.4. Expensive External Lookups

An identity lookup against an external system can be costly. Negative caching reduces fees, provided you separate official external `NOT_FOUND` from `429`/`5xx` and account for when the resource might be created.

### 8.5. Do Not Use Blindly for All "Empty" Queries

Results of time-window queries, keyword searches, permission filters, or dynamic inventory change fast. Caching empty results must depend on the **full query key**, freshness, filter scope, and invalidation.

## 9. Choosing TTL for Negative Results

There is no single optimal negative TTL across all resources. Consider creation velocity, source consistency, read-after-write requirements, and query cost.

| Data type | Likelihood of appearing after `NOT_FOUND` | Negative TTL guidance |
|---|---|---|
| Product ID absent now, admin may create | Possible | Short + invalidate on create |
| Order ID mid-creation workflow | High right after create | Avoid negative or ultra-short; prefer operation status |
| Username being registered | Racy with unique claims | Never use negative cache to decide availability |
| Newly released feature flag | Possible | Short, event-driven invalidation |
| Empty search query on eventual index | High during indexing | Short; do not infer source absence |
| Permanently invalid ID per schema | Zero if validation catches it | Reject at validation; no need to cache source `NOT_FOUND` |
| Historical ID permanently deleted | Depends on reuse policy | Can be longer with tombstone/never-reuse contract |
| Permission-filtered resource | Changes by user/role | Key by principal/scope; TTL follows security policy |

### 9.1. Negative TTL Is Usually Shorter Than Positive TTL

This is a **pragmatic rule of thumb, not an absolute**:

~~~text
Positive TTL: 5 minutes
Negative TTL: 5–15 seconds
~~~

These numbers are illustrative. Businesses requiring immediate visibility after creation must invalidate or bypass rather than merely saying "a 5-second negative TTL is enough."

### 9.2. TTL Is a Conditional Staleness Bound

If a negative entry is created at `t0`, the item is created at `t1` right after, and no invalidation runs, maximum staleness is roughly the **remaining TTL**.

With multiple cache tiers or code extending TTL on reads, staleness can last longer than intended.

### 9.3. Fixed TTL Differs from Sliding TTL

Fixed TTL: entry expires at a fixed offset from creation.

Sliding TTL: each hit extends expiration. For negative caches, sliding TTL can turn a newly created resource into **nearly permanent `NOT_FOUND`** under steady traffic without invalidation.

### 9.4. Avoid Negative Entries Without a TTL

~~~text
SET product:P101 "NOT_FOUND"
~~~

Without `EX`/`PX`/TTL policies, the entry can survive indefinitely depending on eviction and persistence. This is a dangerous anti-pattern for any resource that can be created later.

### 9.5. Never Cache "Not Found" for 24 Hours Just Because Positive TTL Is 24 Hours

Reasons for caching existing data long term do not automatically carry over to negative entries. Existing positive data usually has update/invalidation hooks, whereas negative data **becomes wrong the instant a create occurs**.

## 10. TTL and Cost: An Intuitive Calculation

Suppose the same non-existent key is queried steadily at 100 requests/second.

Without negative caching:

~~~text
100 requests/second hitting the database
~~~

With a 10-second negative TTL and one source query per window:

~~~text
~0.1 source lookups/second for that key
~~~

This is idealized—ignoring concurrent misses, refreshes, outages, and races. It shows why negative caching shines for **hot missing keys**.

However, if 100 requests/second target **100 distinct random IDs**, each seen once:

~~~text
100 source lookups/second
100 negative cache entries/second
~0 future negative hits
~~~

Here negative caching mostly wastes cache memory. Enforce admission policies, max size, validation, or rate limits.

## 11. Designing Cache-Aside with Negative Entries

A common read flow:

~~~mermaid
flowchart TD
    A["GET resource K"] --> B["Lookup cache K"]
    B --> C{"Cache state?"}
    C -->|"POSITIVE"| D["Return cached value"]
    C -->|"NEGATIVE"| E["Return NOT_FOUND under policy"]
    C -->|"MISS"| F["Read authoritative source"]
    F --> G{"Source result?"}
    G -->|"FOUND"| H["Cache positive with TTL"]
    G -->|"NOT_FOUND"| I["Cache negative with short TTL"]
    G -->|"ERROR or UNKNOWN"| J["Propagate failure; do not cache negative"]
    H --> K["Return value"]
    I --> E
~~~

### 11.1. Only Negative-Cache Classified Outcomes

A mapper should yield explicit outcomes:

~~~text
Found(resource, revision)
NotFound(observedSourceRevision)
Unavailable(error)
Forbidden
Indeterminate
~~~

`observedSourceRevision` depends on storage capabilities; if unavailable, rely on TTLs, consistency, and invalidation rather than inventing a revision.

### 11.2. Cache Keys Must Include Full Scope

~~~text
product:{tenant=T17}:id=P101
~~~

If P101 exists in tenant A yet not in tenant B, B's negative cache must never cause A to return 404.

### 11.3. Positive and Negative Share Versioning Logic

That does not mean negative and positive share the same TTL. You may still need stored observation versions/epochs alongside source revisions so old cache entries never overwrite newer ones.

### 11.4. Cache Writes Are an Optimization

If the source returns `FOUND` while Redis is unavailable, the application can still return the source data for GET if policy permits. Do not turn a cache-write failure into an unnecessary business read failure.

### 11.5. Do Not Read from Unauthoritative Sources

A negative entry should only be written from a read path with matching consistency. If read from an eventual search index, tag it as **search result empty**, not **canonical item absent**.

## 12. Invalidation on `CREATE`: Necessary, Yet Not Sufficient

A simple rule:

~~~text
CREATE P101 commits in source
  -> DEL cache key product:P101
~~~

or:

~~~text
CREATE P101 commits in source
  -> write-through/cache positive P101
~~~

### 12.1. Invalidating Before Source Commit Is Dangerous

~~~text
t1 DEL cache negative P101
t2 Reader cache MISS, source still NOT_FOUND
t3 Reader re-populates negative P101
t4 CREATE commits P101
~~~

Without **post-commit** invalidation, the cache retains the wrong conclusion.

### 12.2. Post-Commit Invalidation Is the Proper Order

In principle:

~~~text
1. Commit source.
2. Publish invalidation/update after commit.
~~~

Never emit a "created" business event before the source truly commits.

### 12.3. Source Commit and Redis `DEL` Can Fail Mid-Way

~~~text
Source commits P101.
Process crashes before cache DEL.
~~~

The negative key survives until TTL. For stronger guarantees, use transactional outbox/CDC + consumer invalidation, backed by TTL fallback. Even outboxes have delivery lag; APIs requiring read-your-writes may still need cache bypass.

### 12.4. Invalidate Across Every Creation/Update Path

Not only standard POST APIs. Systems also have:

- Bulk imports.
- Admin maintenance tools.
- Batch migrations.
- CDC replication from upstream sources.
- Restore / undelete flows.
- Scheduled publishing.

If any creation path skips invalidation, the cache goes wrong.

## 13. Dangerous Race: Negative Entry Written After Invalidation

This bug is subtler than forgetting `DEL`:

~~~text
t1 Reader R: cache MISS P101.
t2 Reader R: queries source; at read time, P101 does not exist yet.
t3 Writer W: CREATE P101 commits.
t4 Writer W: DEL cache P101.
t5 Reader R: receives stale NOT_FOUND, SETs NEGATIVE(P101) TTL=10min.
t6 New GETs all return 404 for 10 minutes.
~~~

The writer **invalidated properly after commit**, yet an older in-flight reader wrote negative back into the cache afterward.

### 13.1. Root Cause

Cache fills and cache invalidations are not coordinated by **data generation**. `DEL` only affects the key at the moment it runs; it does not prevent an older request from writing to the key after `DEL`.

### 13.2. Shortening TTL Alone Does Not Fully Solve It

A 5-second TTL shrinks the blast radius, yet an API promising immediate read-your-writes can still fail. Critical resources need stale-fill guards or deliberate bypasses.

### 13.3. Using a Generation Token

Strategy:

~~~text
R: reads cache generation G=12 before querying source.
W: commits source P101.
W: increments generation to G=13 and deletes cache.
R: receives stale NOT_FOUND.
R: before SET NEGATIVE, checks if generation is still 12?
    No -> discard negative result; retry/re-read source if needed.
~~~

Comparing generation and setting the negative entry must run **atomically at the cache**, otherwise a race remains between check and set.

### 13.4. Scope of Guarantee

Cache generations block stale fills **after invalidation has incremented the generation**. They do not merge two independent systems (database and Redis) into one distributed transaction, so a window still exists between source commit and invalidation. Stronger APIs require owner/source reads and dedicated protocols.

### 13.5. Positive Caches Have the Exact Same Race

A reader fetches version 7; a writer commits version 8 and `DEL`s; the old reader `SET`s version 7 after `DEL`. Stale cache fills are not unique to negative entries, though with `NOT_FOUND` the consequence is making a newly created record **vanish from reads**.

## 14. Redis Generations and Lua: Blocking Stale Negative Fills

Suppose two Redis keys per logical resource:

~~~text
resource:{T17:P101}:data
resource:{T17:P101}:generation
~~~

Share the same hash tag so both keys map to the same slot in Redis Cluster when running multi-key Lua.

### 14.1. Starting a Read

~~~text
GET resource:{T17:P101}:data
GET resource:{T17:P101}:generation
~~~

On a data MISS, the reader records the current generation, say 12; if the generation key does not exist, default to `"0"` per contract.

### 14.2. Writer Post-Commit

An atomic Lua script in Redis:

~~~lua
-- KEYS[1] = generation key
-- KEYS[2] = data key
redis.call("INCR", KEYS[1])
redis.call("DEL", KEYS[2])
return redis.call("GET", KEYS[1])
~~~

Run this script only **after a successful source commit**. Never let a failed cache invalidation treat the source write as uncommitted; pair invalidation with retries, outbox, or reconciliation.

### 14.3. Reader Conditionally Writes Negative

~~~lua
-- KEYS[1] = generation key
-- KEYS[2] = data key
-- ARGV[1] = generation observed before source lookup
-- ARGV[2] = negative TTL in milliseconds

local generation = redis.call("GET", KEYS[1]) or "0"
if generation ~= ARGV[1] then
    return 0  -- stale observation; do not cache
end

-- Do not overwrite a concurrently populated positive/negative entry.
local ok = redis.call("SET", KEYS[2], "N", "NX", "PX", ARGV[2])
if ok then return 1 else return 0 end
~~~

### 14.4. Why Use `NX`?

Two readers can query the source concurrently. If another reader already populated a fresh positive entry, a stale negative must not overwrite it. Still, **`NX` alone is insufficient** if a stale negative writes before a positive and the writer did not invalidate; generation/ordering remains essential.

### 14.5. Generation Keys Must Live Long Enough

If the generation key expires via TTL or gets evicted and resets to 0 while an old in-flight reader holds `expected=0`, an ABA hazard arises (the old value repeats). Ensure generation persistence/epoch uniqueness, retention exceeding request lifetimes, and cache-failure handling.

Alternatively, use non-reusable unique epochs/tokens or source-version validation depending on technology.

### 14.6. Illustrative Limitations

- Lua cannot be atomic with an external NoSQL transaction.
- Redis failovers and durability settings affect generation state.
- Multi-Region caches need per-region invalidation/generations or a suitable authority.
- Positive cache fills must use matching guards too.
- When Redis fails, bypass the cache per API contract; never trust unreliable generations to assert absence.

## 15. Negative Caching with Source Versions

When the source exposes explicit revisions:

~~~text
Source revision 41: P101 absent.
Source revision 42: P101 created.
~~~

A negative observation can record revision 41 and be served only when requests do not require data newer than revision 41.

### 15.1. Minimum Revision

After `CREATE` returns `sourceRevision=42`, the client sends:

~~~text
GET P101, minimumRevision=42
~~~

Cached negative entries from revision 41 must be bypassed/rejected. The read path must guarantee observing at least revision 42 per source semantics; never pretend "versioning exists" if the source lacks that guarantee.

### 15.2. Global Revision Differs from Entity Revision

A record that **does not exist yet** rarely has its own entity version. A collection/partition/log revision can describe the absent observation. If your system only versions existing records, never fabricate `entityVersion=0` and assume it prevents create races.

### 15.3. Delete Then Recreate with the Same ID

~~~text
P101 v5 exists.
P101 deleted, generation 6.
P101 recreated, generation 7.
~~~

A negative from generation 6 must not mask P101 generation 7. Where business rules permit, forbidding ID reuse simplifies invariants and cuts stale-write risk.

### 15.4. Cache TTL and Revision Are Two Separate Layers

TTL bounds staleness when invalidation is missing; versions/generations prevent overwrites and power minimum-revision reads. Sensitive systems usually need both.

## 16. Negative Caches and Immediate Visibility After `CREATE`

### 16.1. Defining Read-Your-Writes

If a user sends:

~~~text
POST /products -> 201 Created, productId=P101
GET /products/P101 -> 404
~~~

immediately after success, this violates application read-your-writes expectations, even if search/index consistency is eventual.

### 16.2. Options

**Option A — Return the newly created resource:** `POST` returns the full `ProductDto`. The UI renders directly from it instead of immediately issuing a cached `GET`.

**Option B — Post-commit invalidation / write-through:** Populate cached positive with the right revision/generation.

**Option C — Bypass negative cache in the session:** If the session/operation carries a create result or minimum revision, read directly from a sufficiently strong source.

**Option D — Pending state:** If creation is asynchronous, return `operationId` and `PENDING` rather than claiming the resource exists before commit.

### 16.3. Do Not Turn Canonical GET into a Search Lookup

`GET /products/P101` by primary key should use an authoritative/consistent read path. Text search indexes should never be the sole authority confirming item existence.

### 16.4. When Is Eventual Visibility Acceptable?

A search API may state new products appear within a few seconds. An API returning `201` on create and promising immediate `GET` by ID requires stronger guarantees. **Differentiate endpoint contracts** instead of forcing identical consistency onto every query.

## 17. Distinguish 404, 403, 410, 429, and 5xx Before Caching

| Outcome | Possible meaning | Negative-cache as "resource absent"? |
|---|---|---|
| `200 FOUND` | Resource exists | No; positive cache per policy |
| `404` authoritative | No item in scope | Yes, with appropriate TTL/invalidation |
| `404` hiding authz | Avoid disclosing existence | Never global-cache; scope per principal/policy |
| `410 Gone` | Resource deleted per contract | Possible per lifecycle/ID-reuse policy |
| `403 Forbidden` | May exist, unauthorized | Never cache as global absence |
| `401 Unauthorized` | Unauthenticated | Never cache as absence |
| `429 Too Many Requests` | Rate limited | No; backoff/`Retry-After` per API |
| `500`/`502`/`503`/`504` | Service/downstream error | No; never convert to `NOT_FOUND` |
| Timeout / connection reset | Unknown outcome | No; return error / controlled retry |
| Empty search result | No index/query match at that instant | Cache only per query scope/freshness |

### 17.1. HTTP Status Codes Alone Do Not Define Cache Policy

An HTTP `404` may intentionally mask an unauthorized resource. You need **error origin/type and user scope**, not just checking `statusCode == 404` and writing a Redis negative entry.

### 17.2. CDNs and HTTP Negative Caching

Proxies, CDNs, and browsers can cache `404` responses based on HTTP caching headers or default rules. If an API sends long `Cache-Control` headers on 404s, CDNs keep serving 404 even after Redis is `DEL`ed.

Inspect `Cache-Control`, `Vary`, `Authorization`, surrogate keys, and negative caching across every tier, not just Redis.

### 17.3. Never Accidentally Cache Gateway HTML 404s

A misrouted gateway path can return a `404` "endpoint not found" while the product genuinely exists. If the app treats every downstream 404 as item absence, the cache persists a routing error as business truth.

### 17.4. Negative Caches Can Aid Account Enumeration

Latency differences between `FOUND` and `NEGATIVE` can reveal whether a user or email exists. Authentication endpoints need anti-enumeration design, rate limiting, and uniform response policies rather than relying on negative caches as security.

## 18. Java: Classifying Source Outcomes Before Caching

A clear pattern uses a sealed interface for read results (Java 17 syntax):

~~~java
public sealed interface ProductLookup
        permits ProductLookup.Found,
                ProductLookup.NotFound,
                ProductLookup.Unavailable {

    record Found(Product product, long sourceRevision)
            implements ProductLookup {}

    record NotFound(long observedRevision)
            implements ProductLookup {}

    record Unavailable(String reason)
            implements ProductLookup {}
}

public record Product(
        String tenantId,
        String productId,
        String name
) {}
~~~

### 18.1. Source Repositories Must Preserve Errors

~~~java
public interface ProductRepository {
    // NotFound only for validated authoritative absence.
    // Timeouts and errors must never silently become NotFound.
    ProductLookup lookup(String tenantId, String productId);
}
~~~

Not every NoSQL engine provides a revision for negative observations. Where unavailable, replace it with available metadata or a different result type; **never assume `observedRevision=0` carries strong meaning**.

### 18.2. Converters Must Never Merge Outcomes

~~~java
public ProductLookup lookupSource(String tenantId, String productId) {
    try {
        return repository.lookup(tenantId, productId);
    } catch (DatabaseTimeoutException ex) {
        return new ProductLookup.Unavailable("SOURCE_TIMEOUT");
    }
}
~~~

`DatabaseTimeoutException` is an illustrative application exception name, not a standard JDK class. With real drivers, match the exact exception hierarchy and separate retryable from non-retryable failures.

### 18.3. Never Return `NOT_FOUND` on Deserialization Failures

If a record exists yet the converter fails to parse an older schema, that is a data-contract or service error. Returning 404 and negative-caching it hides real reading bugs on existing documents.

## 19. Java: Explicitly Separating Cache Hit, Miss, and Negative

A clean cache interface:

~~~java
public sealed interface CachedProduct
        permits CachedProduct.Miss,
                CachedProduct.Present,
                CachedProduct.Absent {

    record Miss() implements CachedProduct {}

    record Present(Product product) implements CachedProduct {}

    record Absent() implements CachedProduct {}
}

public interface ProductCache {
    CachedProduct get(String tenantId, String productId);

    void putPresent(
            String tenantId, String productId, Product product);

    void putAbsent(
            String tenantId, String productId);
}
~~~

### 19.1. Cache-Aside Implementation

~~~java
public final class ProductReadService {
    private final ProductRepository repository;
    private final ProductCache cache;

    public ProductReadService(
            ProductRepository repository,
            ProductCache cache
    ) {
        this.repository = repository;
        this.cache = cache;
    }

    public ProductLookup get(String tenantId, String productId) {
        CachedProduct hit = cache.get(tenantId, productId);

        if (hit instanceof CachedProduct.Present p) {
            return new ProductLookup.Found(p.product(), -1);
        }

        if (hit instanceof CachedProduct.Absent) {
            return new ProductLookup.NotFound(-1);
        }

        ProductLookup source = repository.lookup(tenantId, productId);

        if (source instanceof ProductLookup.Found p) {
            cache.putPresent(tenantId, productId, p.product());
        } else if (source instanceof ProductLookup.NotFound) {
            cache.putAbsent(tenantId, productId);
        }

        return source;
    }
}
~~~

### 19.2. This Is Only a Baseline, Not Full Race Protection

The snippet above illustrates **outcome classification**. It still needs:

- Positive/negative TTLs and namespaces.
- Source consistency contracts.
- Invalidation on create, delete, and update.
- Stale-fill guards via generation/version or explicit policy.
- Bypass when clients require a minimum revision.
- Cache error handling and circuit breakers.
- Authorization on every request.

The `revision=-1` values on cached results are only sentinel placeholders so the example compiles—**never use them as proof of consistency**. Real implementations should carry revision/metadata inside `CachedProduct` or avoid pretending revision checks occurred on that path.

### 19.3. Avoid Generic "Catch Exception -> Cache Absent" Handlers

~~~java
try {
    return repository.lookup(tenantId, productId);
} catch (Exception e) {
    cache.putAbsent(tenantId, productId);  // Wrong.
    return new ProductLookup.NotFound(-1);
}
~~~

Network errors, JSON parser failures, permission denials, and schema errors are never evidence that a record is absent.

## 20. Redis Sentinels: Simple Encoding Patterns

### 20.1. Use Prefixes to Distinguish States

Example:

~~~text
P:<serialized-product>    positive
N                         negative
nil                       cache miss
~~~

This requires strict encoders/decoders and schema versioning; if a serialized product could ever collide with the sentinel string, explicit prefixes keep them distinct.

### 20.2. Illustrative Redis Commands

~~~redis
SET product:{T17:P101}:data "N" EX 10
GET product:{T17:P101}:data
TTL product:{T17:P101}:data
~~~

This is illustrative Redis CLI syntax; `EX 10` sets a 10-second TTL. `GET` returning `"N"` is a negative hit; `nil` is a miss.

### 20.3. Never Infer Source Absence from `GET nil`

~~~text
GET key -> nil
~~~

only says Redis lacks an entry, not whether the database has it. You must query the source.

### 20.4. Set TTL Atomically Inside `SET`

Never split into:

~~~text
SET key "N"
EXPIRE key 10
~~~

because crashing between the two calls leaves a permanent negative entry until evicted or manually fixed. Use `SET` with `EX`/`PX` in a single atomic command.

### 20.5. `EXPIRE` Is Not Event-Driven Invalidation

TTL only expires entries on a timer; it has no idea an admin just created Product P101 in MongoDB. `CREATE` commits still need invalidation or an explicit staleness contract.

### 20.6. Sentinels Can Carry Metadata

~~~json
{
  "kind": "NOT_FOUND",
  "observedAt": "2026-11-14T08:30:00Z",
  "source": "product-owner",
  "generation": 12,
  "schema": 2
}
~~~

Not every negative entry needs verbose JSON. For lightweight APIs with simple consistency needs, sentinel `"N"` with a TTL suffices at the basic caching layer. Metadata becomes vital for debugging and version-aware reads.

## 21. Java and Redis: Deliberate TTL Policies

~~~java
import java.time.Duration;

public record ProductCachePolicy(
        Duration positiveTtl,
        Duration negativeTtl
) {
    public ProductCachePolicy {
        if (positiveTtl.isZero() || positiveTtl.isNegative()) {
            throw new IllegalArgumentException("positive TTL must be > 0");
        }
        if (negativeTtl.isZero() || negativeTtl.isNegative()) {
            throw new IllegalArgumentException("negative TTL must be > 0");
        }
    }
}

var policy = new ProductCachePolicy(
        Duration.ofMinutes(5),
        Duration.ofSeconds(10)
);
~~~

This is an example policy. Pick TTLs per resource/tenant type, and make them adjustable or toggleable during incidents.

### 21.1. Why Do Positive and Negative Entries Have Different TTLs?

Negative entries are sensitive to **new creations**. Positive entries are sensitive to **updates and deletes**. Their mutation probabilities and staleness consequences differ.

### 21.2. When to Disable Negative Caching?

You may want to disable or shorten negative caching during:

- Catalog bulk imports.
- Migrations and backfills.
- Rapid new-data rollouts.
- Heavy source/replica lag.
- Invalidation pipeline outages.

### 21.3. Configuration Does Not Substitute for Consistency

A 10-second negative TTL cannot fix an unreliable source read. If the negative entry came from an eventual GSI, it can be wrong the moment it is cached; TTL only caps how long the wrong result lingers.

## 22. Jitter for Negative TTLs

If 10,000 negative entries are created together and expire at exactly 10 seconds, the database can take a massive reload wave.

Add small jitter:

~~~text
base negative TTL = 10 seconds
actual TTL = 8..12 seconds (example)
~~~

### 22.1. Jitter Spreads Expiration

Expiration timestamps no longer align on one exact second, smoothing synchronized cache misses.

### 22.2. Jitter Does Not Make `NOT_FOUND` More Accurate

If actual TTL reaches 12 seconds while the staleness SLO ceiling is 10 seconds, the policy violates the SLO. When enforcing a hard cap:

~~~text
base TTL = 8 seconds
random addition = 0..2 seconds
maximum = 10 seconds
~~~

or jitter strictly downward from the ceiling without exceeding the staleness budget.

### 22.3. Jitter Does Not Replace Single-Flight

1,000 requests hitting **the same** newly expired key still trigger 1,000 source lookups even when other keys' expirations are spread out. Use coalescing/single-flight for hot missing keys.

## 23. Cache Penetration: Requests for Non-Existent Keys

**Cache penetration** happens when queries continuously pass through the cache to the source because no positive cached value exists.

### 23.1. Hot Missing Keys

~~~text
GET P999, GET P999, GET P999 ...
~~~

Negative caching helps because repeated requests share the same key.

### 23.2. Random Missing Keys

~~~text
GET P000001
GET P000002
GET P000003
...
~~~

When each key appears only once, negative caching yields ~0 hits while inflating cardinality and memory usage.

### 23.3. Reject Invalid Inputs Early

If valid IDs strictly match:

~~~text
P-<12 digit decimal>
~~~

malformed IDs can return 400/404 per API contract right at the validation boundary without hitting the database or caching each bogus variant.

Ensure validation matches domain rules so valid IDs under newer schemas are never rejected.

### 23.4. Rate Limiting and Abuse Detection

Enforce per-client/per-tenant rate limits, circuit breakers, and cache key admission caps. Negative caching is not an anti-abuse defense.

### 23.5. Bounded Caches

Redis uses `maxmemory` eviction policies; in-process caches like Caffeine use `maximumSize`/`maximumWeight`. Never run an unbounded negative cache over an unbounded key space.

## 24. Cache Stampedes on Non-Existent Keys

A negative entry expires:

~~~text
t0  product:P999 NEGATIVE expires.
t1  1000 clients hit cache MISS together.
t2  1000 queries hit the database.
t3  All source results are NOT_FOUND.
t4  1000 clients SET negative together.
~~~

No wrong business data is returned, yet caching benefits vanish and the database can overload.

### 24.1. Single-Flight

An application node collapses concurrent requests for the same key into **one in-flight lookup**:

~~~text
Client A ---\
Client B ----> one source read for P999 -> shared result
Client C ---/
~~~

### 24.2. Never Confuse Single-Flight with a Distributed Lock

In-JVM single-flight only coalesces requests on one instance. Across 20 instances missing together, 20 source queries can still fire.

### 24.3. Distributed Coalescing

Short Redis leases/locks can cut concurrent source reads across instances, provided you handle:

- Lock owner crashes.
- Lease timeouts.
- Waiters never blocking indefinitely.
- Source lookup errors.
- Fencing against late cache fills.

Never treat `SET NX` locks as atomic with external NoSQL queries. Generation/version guards remain necessary when correctness requires them.

### 24.4. Overload Protection

Use bounded request queues, deadlines, rate limits, and clearly specified stale-positive policies. Never convert DB failures into negatives just to "preserve uptime."

## 25. Negative Caching with Local Caffeine Caches

Caffeine is an in-process Java caching library. One pattern:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public record NegativeObservation(String sourceName) {}

Cache<String, NegativeObservation> missingProducts =
        Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(8))
                .build();
~~~

### 25.1. Reading the Cache

~~~java
String key = tenantId + ":" + productId;
NegativeObservation negative = missingProducts.getIfPresent(key);

if (negative != null) {
    // May return NOT_FOUND only under the endpoint's freshness policy.
}
~~~

### 25.2. When the Source Confirms Absence

~~~java
missingProducts.put(key, new NegativeObservation("product-owner"));
~~~

Never `put` on source timeouts or insufficiently consistent read paths.

### 25.3. When the Product Is Created

~~~java
missingProducts.invalidate(key);
~~~

Remember that invalidating in one JVM does not remove negative entries in other instances.

### 25.4. Multi-Instance Consequence

~~~text
App A local cache: NEGATIVE(P101).
App B local cache: NEGATIVE(P101).
Product created via App C.
Only App C invalidates its local cache.
~~~

A and B keep returning 404 until TTL expires unless invalidation events broadcast to all instances or reads bypass.

### 25.5. `expireAfterWrite` Differs from `expireAfterAccess`

For negative caches, `expireAfterWrite` makes staleness upper bounds far easier to reason about. If `expireAfterAccess` keeps extending whenever a key is queried, a wrong conclusion can survive indefinitely.

### 25.6. Caffeine Cache Loaders and Exceptions

A loader must classify `NOT_FOUND` into a sentinel value to store negatives. Never catch all exceptions and return an absent sentinel, as that hides source errors. With async/loading APIs, also verify behavior when concurrent callers load and time out.

## 26. Spring Cache: Storing `null` Can Create Unintended Negative Caches

A service has:

~~~java
@Cacheable(cacheNames = "products", key = "#productId")
public Product findProduct(String productId) {
    return repository.findById(productId).orElse(null);
}
~~~

Depending on the `CacheManager` and cache configuration, `null` may be stored as a sentinel or rejected, instead of simply acting as a cache miss.

### 26.1. Why Check Framework Behavior?

Some cache implementations cache `null` while others forbid it. If your method returns `null` for `NOT_FOUND` and your cache stores nulls under a long TTL, you have enabled negative caching even if the team never named it that.

### 26.2. Annotations Do Not Classify Errors Automatically

If the repository turns timeouts into `null`, the framework caches that `null`. Fix it cleanly at the boundary: never equate **source unavailable** with **not found**.

### 26.3. Two Different TTLs Under One Cache Name?

If `CacheManager` applies one TTL to all entries in a cache, positive and negative share the same TTL. To separate TTLs:

- Split into separate positive and negative caches.
- Build a custom cache abstraction/policy.
- Use Redis commands or a `CacheManager` supporting per-entry expiry.

### 26.4. Example Avoiding Caching `null`

~~~java
@Cacheable(
    cacheNames = "existingProducts",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public Product getExisting(String tenantId, String productId) {
    return repository.findExisting(tenantId, productId);
}
~~~

This snippet demonstrates **not caching `null`**, rather than optimal negative caching. When distinct negative TTLs are needed, design an explicit sentinel/negative-cache path.

### 26.5. Keys Must Include Tenant/Security Scope

If data differs across tenants/users, keying only on `productId` leaks info or returns false 404s. Keys and authorization need matching contracts.

### 26.6. Spring Cache Can Span Multiple Tiers

An app might layer local Caffeine over Redis with a CDN in front. Deleting Redis without clearing local or CDN negatives leaves 404s alive.

## 27. Bloom Filters and Negative Caching

A **Bloom filter** answers:

~~~text
Definitely not in set
Possibly in set
~~~

With a properly built filter and an appropriately updated dataset, it avoids DB queries for keys guaranteed absent from the set.

### 27.1. False Positives

A Bloom filter can report *possibly present* even when a key does not exist; in that case, the request still queries the source.

### 27.2. False Negatives Should Not Happen in the Standard Model

A traditional Bloom filter has zero false negatives **for keys properly inserted into the filter**, assuming the filter data is uncorrupted and up to date.

However, if the filter was built before a new product was created and has not been updated, it will answer "definitely not" for a key **that now exists in the source**. That is a filter freshness/synchronization bug, not a theoretical false-negative probability over keys the filter already knows.

### 27.3. Filter Rebuilds and Incremental Updates

To use a Bloom filter when creates are allowed:

- Update the filter when new items are created.
- Or periodically rebuild with a cutoff/watermark.
- Or bypass the filter for newly created keys/sessions.

### 27.4. Never Use a Filter as Authority

A Bloom filter never replaces primary-key reads for critical business operations like unique usernames or reservations.

### 27.5. Filters Curb Random-Key Penetration

Against floods of non-existent random IDs, a gateway Bloom filter cuts DB lookups, provided you manage memory, false-positive rates, rebuilds, and update consistency.

## 28. MongoDB: Reading from a Secondary and Caching `NOT_FOUND`

A replica set has a primary and secondaries:

~~~text
Primary:   Product P101 was just inserted.
Secondary: Has not yet received/applied write P101.
~~~

### 28.1. Negative Caching via a Secondary

~~~text
POST /products/P101 -> write acknowledged per contract.
GET /products/P101 -> read preference = secondary.
Secondary -> NOT_FOUND due to replication lag.
Redis -> NEGATIVE(P101) TTL=30 minutes.
~~~

Brief replication lag gets turned into "absent" for 30 minutes.

### 28.2. Read Preference and Read Concern

MongoDB supports multiple read paths and read concern/session semantics. Depending on requirements, a post-CREATE `GET` may need to read from the primary with appropriate settings/sessions or wait for freshness guarantees.

Never assume "write majority ACKed" means every secondary immediately sees the write.

### 28.3. Change Streams and Invalidation

An index/cache consumer can watch a change stream for inserts, updates, and deletes to invalidate Redis. However:

- Consumers can lag.
- Resume tokens / oplog history have finite retention.
- Source writes are not atomic with Redis `DEL`.
- A stale read can still populate a negative entry after invalidation.

Therefore, pair event invalidation with TTLs and stale-fill protection whenever freshness matters.

### 28.4. Read the Canonical Source Instead of External Search

`GET` by `_id` should use a path with a matching consistency contract—never use a search index merely because a search API is handy. Search missing a document may simply reflect indexing lag.

### 28.5. Uncommitted Transactions

A read not seeing a record inside an uncommitted transaction is normal. Never cache `NOT_FOUND` via a protocol that could report `CREATE` success moments later without invalidation or bypass.

## 29. DynamoDB: Eventual GSIs and Negative Caches

Suppose DynamoDB is the canonical source:

~~~text
Table Users:
  PK = USER#U101
  emailCanonical = alice@example.test

GSI byEmail:
  PK = alice@example.test
~~~

### 29.1. GSIs Can Lag

Right after `PutItem` on the base table, the GSI may lack the entry. Querying the GSI by email and getting empty does not prove the user is absent from the base table.

### 29.2. Negative Caching a GSI Amplifies Lag

~~~text
t0 PutItem succeeds.
t1 Query byEmail GSI -> empty.
t2 Cache "email absent" for 1 hour.
t3 GSI catches up in seconds.
t4 API still returns absent from Redis for 1 hour.
~~~

### 29.3. Strongly Consistent `GetItem` on the Base Table

DynamoDB supports strongly consistent reads on supported base-table APIs, whereas **GSIs do not support strongly consistent reads**. When you know the canonical key, `GetItem` answers existence far more accurately.

### 29.4. Never Enforce Username Uniqueness via GSI Queries

Two requests:

~~~text
Query GSI email=alice -> none.
Put user U101.

Query GSI email=alice -> none.
Put user U102.
~~~

can create two users unless uniqueness is enforced via a conditional key or transaction authority.

Better design:

~~~text
PK = UNIQUE_EMAIL#T17#alice@example.test
Conditional PutItem if absent
~~~

Then link the claim to user creation via an appropriate transaction/workflow.

### 29.5. Global Tables and Multi-Region

Under eventual Global Tables, Region A and Region B see different states during replication. Never rely on a Region B negative cache to declare an identifier globally unclaimed when the consistency mode doesn't guarantee it.

### 29.6. DynamoDB TTL

An item past its TTL does not vanish instantly; TTL deletion is asynchronous. Whether queries return absent, present, or stale depending on read paths and TTL state must follow your API/business contract—never treat `expiresAt` alone as proof physical deletion finished.

## 30. Cassandra/ScyllaDB: Consistency Levels and Negative Caching

In a multi-replica cluster, reads can choose different consistency levels.

### 30.1. Low-Consistency Reads

A read contacting too few replicas can observe stale state before a mutation converges. Caching a resulting `NOT_FOUND` for long hides the record.

### 30.2. `QUORUM` Reads Are Not Magic Everywhere

Quorum reads and writes intersect in certain configurations, yet visibility and concurrent-write handling depend on topology, timestamps, replication semantics, repairs, and protocol details.

Never cite a simple quorum formula to claim all Cassandra queries are linearizable.

### 30.3. LWT for Unique Claims

Cassandra/ScyllaDB support lightweight transactions / conditional statements within supported scopes. To verify "username is unclaimed," use the matching conditional statement rather than negative-caching a `SELECT`.

### 30.4. Tombstones and Deletions

Storage tombstones stop deleted data from resurrecting across replicas, compaction, and repairs. A cached `NOT_FOUND` does not replace a storage tombstone, and a negative TTL never dictates when tombstones get purged.

### 30.5. Separate Query Tables

A user may appear in `users_by_id` before appearing in `users_by_email` due to denormalization pipelines or failed application dual-writes. A negative cache from `users_by_email` means **absent from query view**, not proof the user doesn't exist in the source of record.

## 31. Elasticsearch/OpenSearch: "No Hits" Does Not Mean "Document Never Existed"

Search engines have refresh intervals and asynchronous indexing pipelines.

### 31.1. Refresh Latency

~~~text
Source product v8 committed.
Indexer receives event.
Search has not refreshed.
Search query -> 0 hits.
~~~

If the app caches "product missing" for 20 minutes from a search query, a few hundred milliseconds of indexing lag turns into a prolonged bug.

### 31.2. Many Reasons for Zero Search Hits

- Document not indexed yet.
- Search refresh hasn't run.
- Query analyzer mismatch.
- Tenant/status filter excluded the document.
- Index alias points elsewhere.
- Schema mapping error.
- CDC consumer lag.

Never equate "no query matches" with "canonical item absent."

### 31.3. Search Results Can Negative-Cache per Query

If the search API accepts eventual freshness, short-term caching of empty results keyed by **full query + filters + tenant + index generation** is valid.

Never use a negative entry keyed by `productId` to block canonical `GET` by ID merely because a search query returned empty.

### 31.4. Reindexing / Cutovers

When switching an index alias from `products-v1` to `products-v2`, cached empty results from `v1` become invalid. Include index generation in the cache key or invalidate on cutover.

### 31.5. Delete Then Recreate

If an old index received a delete while a new index rebuilds from a pre-delete snapshot, documents can resurrect. Protect deletes/tombstones and replay watermarks; negative caches cannot fix missing index updates.

## 32. Negative Caching in Multi-Level Caches

A read path can traverse:

~~~text
Browser cache
    |
CDN / API gateway
    |
Application local Caffeine
    |
Redis cluster
    |
NoSQL source
~~~

### 32.1. Which Tier Is Holding the 404?

If Redis deleted the negative entry while Caffeine still holds the key, the API keeps returning 404. If both deleted it while the CDN cached 404 for 10 minutes, users still fail to see the resource.

### 32.2. Total TTL Is Not Simply the Maximum TTL

When chained tiers store entries and **refill from stale upstream tiers**, a 404 can stretch across multiple cycles. For example, a local cache expires, refills a negative from a stale CDN/proxy/Redis tier, and resets a fresh TTL.

To bound it, check:

- Which tiers are allowed to mint fresh negative TTLs?
- Does TTL count from source observation or cache refill?
- Are stale-while-revalidate / stale-if-error active?
- Is invalidation fanned out?
- When copying from an older tier, is the original `observedAt` preserved?

### 32.3. Preserve Original Observation Age

If a negative entry was observed at `t0`, downstream tiers must not treat `t1` as a fresh source observation. Store `observedAt` and `maxStaleUntil` so logical TTLs never reset when crossing tiers.

### 32.4. HTTP Caching

For public resources, CDNs may cache 404s if configured. For authenticated/tenant data, carefully enforce `Cache-Control: private`/`no-store`, `Vary`, and authorization per API contract.

### 32.5. Multi-Tier Invalidation

Creating a resource may require:

~~~text
Invalidate Redis key
Publish invalidation event to app instances
Purge CDN/surrogate key where applicable
Return source commit version for session reads
~~~

Not every system has all these tiers; what matters is knowing which tiers exist and how staleness behaves across them.

## 33. Cache Keys: Accurate on Tenant, Query, Permissions, and Version

### 33.1. Primary Resource Keys

~~~text
product:{tenant=T17}:id=P101
~~~

### 33.2. Query Keys

~~~text
search:{tenant=T17}:qHash=H:filtersHash=F:indexGen=7
~~~

Empty-query caches must account for:

- Canonical query text.
- Filters, locale, and language.
- Tenant/authorization scope.
- Paging/sorting (when affecting the response).
- Index/schema generation.

### 33.3. User and Policy Keys

If one user lacks permission to view P101 while another has permission, a global cached 404 keyed only by `productId` wrongly blocks the authorized user.

Do not just "stick `userId` in the key" and skip authorization. Permissions change by role, membership, session, and policy version; design caches to invalidate whenever permissions change.

### 33.4. Canonicalization

~~~text
P101
p101
P101<space>
~~~

may be treated as identical or distinct per domain. Canonicalize before cache lookups and source lookups using **the exact same rule** to avoid cache fragmentation or key collisions.

### 33.5. Avoid Raw PII in Keys Unless Necessary

Emails/phone numbers in Redis keys leak into logs, monitoring, and memory dumps. Use HMACs, opaque identifiers, or policy-compliant hashes and protect salts/keys.

### 33.6. Key-Space Cardinality

An attacker querying millions of random keys can bloat negative caches in RAM. Enforce per-scope quotas, max entries, admission controls, and cardinality monitoring.

## 34. Deletes, Tombstones, Recreates, and Negative Caches

### 34.1. Authoritative Deletes

~~~text
DELETE P101 commits -> resource no longer active.
~~~

The API may return `NOT_FOUND`/`410` per contract. If IDs can be reused or undeleted, invalidate negatives upon recreate/restore.

### 34.2. Soft Deletes

A document:

~~~json
{
  "productId": "P101",
  "deletedAt": "2026-11-14T08:30:00Z",
  "state": "DELETED"
}
~~~

The resource remains in the source yet is hidden from users. Negative caches must treat this as **not visible under policy**, not physical absence.

### 34.3. Tombstones Differ from `NOT_FOUND`

Storage tombstones protect deletion propagation. Business tombstones record non-reusable IDs, generations, and deletion timestamps. Negative caches are derived artifacts that can be evicted and rebuilt.

### 34.4. Protecting Against Stale Events

~~~text
v5: Product active
v6: Product deleted
v7: Product recreated
~~~

A cache projector must never apply a late `v6` event to wipe `v7`. Use versions/generations and source ordering checks.

### 34.5. Privacy

Never cache deleted sensitive data under long positive TTLs without purging. Negative caching will not rescue a stale positive entry holding PII; deletion workflows must fan out across all tiers.

### 34.6. Forbidding ID Reuse Is Helpful

When domain rules forbid reusing deleted IDs, negative conclusions meaning "ID has no active resource" stay far simpler. Still verify permissions, restores, and eventual reads against your contract.

## 35. Negative Caching When a Create Command Returns `UNKNOWN`

A client:

~~~text
POST /orders (operationId=CREATE-O101)
   -> timeout
GET /orders/O101
   -> NOT_FOUND from a read replica
~~~

The `POST` may have committed even though the response was lost. Reading a lagging replica and negative-caching 404 for 30 minutes tricks the client into thinking creation failed and retrying with a brand-new ID.

### 35.1. Never Treat Timeouts as Create Failure

The true state may be **`UNKNOWN`**. Look up by `operationId` or query a source with matching authority and consistency.

### 35.2. Idempotency

Retrying `CREATE` with the **same `operationId`** lets the service return the original outcome if already committed rather than spawning a duplicate business operation.

### 35.3. Pending Lookups

If the source lacks the Order while the workflow is still running:

~~~text
GET /operations/CREATE-O101 -> PENDING
~~~

is far more accurate than negative-caching `Order NOT_FOUND` and pretending it won't appear.

### 35.4. Never Let Negative Caches Affect Payment Decisions

If a Payment/Order projection is missing an item, never re-trigger capture automatically. Business invariants belong in authoritative services and idempotency ledgers, not negative caches.

## 36. Metrics: Knowing Whether Negative Caching Helps or Hurts

A dashboard showing only **cache hit rate** is insufficient. A high negative hit rate can be good (fewer DB reads) or disastrous (users repeatedly getting false 404s).

| Group | Example metric | Question |
|---|---|---|
| Cache lookup | `positive_hit_total` | How many hits served cached values? |
| Cache lookup | `negative_hit_total` | How many requests used cached absence? |
| Cache lookup | `miss_total` | How many requests still hit the source? |
| Source result | `authoritative_not_found_total` | How often did the source confirm absence? |
| Source errors | `source_timeout_total` / `source_error_total` | Are source errors turning into 404s? |
| Cache write | `negative_fill_total` | How many negative entries were written? |
| Cache write | `stale_fill_rejected_total` | How many stale fills did generation/version block? |
| Invalidation | `cache_invalidation_total` | Do invalidations fire on create/update/delete? |
| Invalidation | `invalidation_failure_total` | Are entries failing to invalidate? |
| Freshness | `negative_false_hit_total` | Cache returned absent while source held the resource? |
| Freshness | `negative_stale_duration_seconds` | How long was a created resource hidden? |
| Load | `extra_source_reads_total` | How many reads came from stampedes/negative misses? |
| Capacity | `cache_keys_by_kind` / memory | Are negative entries crowding out memory? |
| Business | `create_then_get_404_total` | `POST` succeeded yet `GET` by ID returned 404? |
| Security | `resource_enumeration_attempts` | Unusual ID/permission probing traffic? |

These metric names are suggestions, not built-in names from Redis, Caffeine, or NoSQL engines.

### 36.1. How to Measure False-Negative Cache Hits?

You shouldn't query the database on **every** negative hit, as that defeats caching. Instead:

- Sample a small percentage.
- Reconcile in the background against the authoritative source.
- Measure create-to-first-visible SLOs.
- Track business error incidents.

Shadow comparison reads must still respect authorization and data sensitivity.

### 36.2. Break Down 404 Causes

Separate:

~~~text
404_cache_negative
404_authoritative_source
404_filtered_by_policy
404_search_no_hits
~~~

Never lump all of them into one HTTP 404 counter that hides where errors originate.

### 36.3. Measure Lag Before Negative-Caching

If source lookups hit eventual replicas, track replication lag, GSI propagation lag, or CDC/index lag. Lag spikes are a signal to shorten or disable negative caching on that path.

### 36.4. Measure Cache Entry Age

Remaining TTL is useful, while `observedAt` and source revisions reveal when the entry actually reflected the source. Especially in multi-level caches, `observedAt` must never reset when copying across tiers.

### 36.5. Negative Hit Rate Is Not Success Rate

If positive hits drop and negative hits jump after a deployment, products may have vanished from search or switched key namespaces rather than performance improving.

## 37. SLOs for Visibility of New Data

### 37.1. Create-to-Visible Latency

Definition:

\[
\text{VisibilityLag}
=\text{first successful authoritative GET time}
-\text{source commit time}.
\]

For cached APIs, measure **first successful user-visible `GET` time** through the cache path rather than just source `GET`s.

### 37.2. Example SLOs

~~~text
GET /products/{id} after successful create:
  read-your-writes for creating session

Public catalog search:
  99% new products visible within 15 seconds

Negative cache:
  maximum fixed TTL 5 seconds,
  plus invalidation on create
~~~

These are illustrative targets. Never claim Redis guarantees them automatically; measure actual deployments.

### 37.3. Guarantees Stronger Than TTL

If read-your-writes must be immediate, even a 5-second max negative TTL allows a 5-second failure window. Use session bypasses, version-aware reads, write-through, and appropriate source reads.

### 37.4. SLOs When Invalidation Events Lag

If an invalidation pipeline lags 30 seconds while negative TTL is 5 seconds, many negative entries expire before the event arrives. With a 30-minute negative TTL, dropped or lagged invalidations hurt far worse.

### 37.5. SLOs Under Peak Load

Do not measure only median visibility. High-lag tail cases and source errors under load cause user-facing incidents. Track p95/p99 and maximum observed stale duration on business-critical paths.

## 38. Load and Negative Cache Ratio Calculations

Suppose an endpoint receives:

~~~text
Total requests:             100,000/minute
Positive cache hits:        60,000
Negative cache hits:        25,000
Misses requiring source:    15,000
~~~

Without other bypasses, cache hit rate:

\[
\frac{60{,}000 + 25{,}000}{100{,}000} = 85\%.
\]

Share of negative hits in total requests:

\[
\frac{25{,}000}{100{,}000} = 25\%.
\]

### 38.1. Still Insufficient to Prove Correctness

A 25% negative hit rate could come from users mistyping IDs—or from source lag caching thousands of brand-new records as 404.

### 38.2. Cost of False Negatives

Suppose 0.1% of negative hits are wrong:

\[
25{,}000\times 0.001 = 25
\]

requests/minute can receive false `NOT_FOUND`s in this example. Depending on the use case, 25 errors/minute can be unacceptable.

### 38.3. Measure by Logical User Journey

If a user creates a product and refreshes 10 times seeing 404 every time, that is **one masked product** across ten failed requests. Track both distinct affected resources and affected requests/user journeys.

### 38.4. Cache Misses Do Not Equal Database Misses

Applications use multi-tier caches, single-flight, and batch reads. A local cache miss can hit a positive Redis entry without touching the database.

## 39. Runbook When "Resource Created Yet GET Still Returns 404"

### Step 1 — Verify the Authoritative Source

Look up by canonicalized primary/business key, tenant scope, and an appropriately consistent read path. Never rely solely on search queries or stale replicas to confirm source presence.

### Step 2 — Collect Operation Metadata

~~~text
tenantId
resourceId
operationId
source commit timestamp/revision
cache key or redacted key hash
request trace IDs
cache layer and node identity
~~~

Never log raw PII or credentials; use IDs and controlled sampling.

### Step 3 — Pinpoint Which Tier Returned 404

~~~text
Browser/CDN?
Gateway?
Local Caffeine?
Redis?
Search index?
Authoritative read path?
~~~

### Step 4 — Inspect TTL and Generation

Check:

- Is the cache entry `NEGATIVE` or `MISS`?
- How much TTL remains?
- Was `observedAt` before or after create?
- Did an invalidation event fire?
- Did generation/version increment after commit?
- Did an old reader write a stale negative after invalidation?

### Step 5 — Remediate Within Scope

Options:

- Invalidate the exact key across all tiers.
- Bypass negative caching for affected resources/tenants.
- Temporarily disable negative fills if the pipeline is broken.
- Replay invalidations from outbox/CDC.
- Route critical API paths to source reads.

Never run `FLUSHALL` on Redis carelessly if unrelated services share keys or locks.

### Step 6 — Verify Post-Fix

Read the resource through the exact user HTTP path (with valid permissions), verifying version and invalidation. Also verify other newly created resources are unaffected.

### Step 7 — Investigate Root Cause

Possible causes:

- Negative TTL too long.
- Missing invalidation on create.
- Reader stale fill after invalidation.
- Local/CDN cache still holding negative.
- GSI/secondary/search lag.
- Source timeout converted into `null`.
- Mismatched tenant or cache key normalization.
- Event publisher/consumer failure.
- Buggy soft-delete flag or filter.

### Step 8 — Prevent Recurrence

Add fault-injection tests, separate negative/positive TTLs, conditional fills, strict source error classification, create-to-GET SLOs, and business-level alerts.

## 40. Test Matrix for Negative Caching

| Scenario | Setup | Expected result |
|---|---|---|
| Repeated missing key | `GET P999` many times | Source reads drop; negative entry expires on TTL |
| Create after `NOT_FOUND` | Cache negative then `CREATE` | Read-your-writes per contract; no prolonged 404 |
| Delete then recreate | `DELETE`, cache negative, recreate | Old tombstones/negatives never hide new generation |
| Stale fill race | Reader gets `NOT_FOUND` pre-commit, `SET`s post-invalidation | Generation/version guard blocks it |
| Source timeout | Database unresponsive | Never cached as `NOT_FOUND` |
| Source 503 | Transient driver error | Propagate error/retry policy; no negative |
| Unauthorized | User B lacks access | Never causes authorized User A to hit a global cached 404 |
| Wrong tenant | Same `productId` in T17/T18 | Cache keys never collide |
| Secondary lag | Secondary misses create | Never caches canonical absence against policy |
| DynamoDB GSI lag | GSI query empty after `PutItem` | Never uses empty GSI to enforce uniqueness |
| Search refresh lag | Index hasn't refreshed | Empty search cache never blocks `GET` by ID |
| Concurrent misses | 1,000 `GET`s on one key | Coalescing/backpressure curbs DB burst |
| Random missing keys | 1 million random IDs | Cache does not grow unboundedly |
| Cache outage | Redis unavailable | Outage never turns into `NOT_FOUND` |
| Stale local cache | App B missed invalidation | Bypass/TTL/event fan-out works |
| CDN negative | CDN caches HTTP 404 | Proper purge / `Cache-Control` |
| Sliding TTL | Continuous hits | Negative never lives forever beyond stale policy |
| Bulk import | Thousands of new IDs | Planned invalidation or negative-cache disablement |
| Reindex | Switch search generation | Old empty-result caches do not affect new index |
| Outbox lag | `CREATE` commits, event delayed | Critical reads stay accurate; lag is monitored |

### 40.1. Test Failures After Source Commit

~~~text
1. CREATE succeeds in database.
2. Simulate process crash before Redis invalidation.
3. Retry/outbox eventually invalidates.
4. GET creating session must satisfy its contract.
~~~

This is critical; testing only pre-commit failures is insufficient.

### 40.2. Test Races Using Synchronization Barriers

Use test-controlled barriers to pause a reader between source `NOT_FOUND` and cache `SET`, let the writer commit and invalidate, then release the reader. This deterministically reproduces a race hard to catch in ordinary tests.

### 40.3. Multi-Instance Tests

Run two or more service instances with local caches rather than single-process unit tests alone. Verify invalidation fan-out and TTL policies.

### 40.4. Reconcile Outcomes Against the Source

Do not merely assert HTTP 200 after `CREATE`; verify business resource ID and version against the source to ensure no old document or other tenant's data was returned.

## 41. Common Anti-Patterns

| Anti-pattern | Consequence | Replace with |
|---|---|---|
| Caching `null` with 24-hour positive TTL | New resources hidden for hours | Short dedicated negative TTL + invalidation |
| Catching exceptions and returning `Optional.empty` | Outages turn into sticky 404s | Classify `NOT_FOUND` vs. `ERROR` |
| Redis `GET nil` means absent in DB | Confuses cache miss with source absence | Query source |
| Querying eventual GSI and caching absent as authoritative | Real creates get masked | Read source at proper consistency |
| Search zero hits means record doesn't exist | Indexing lag stretched by cache | Separate search from canonical `GET` |
| Redis `DEL` before `CREATE` commit | Reader refills negative | Invalidate after commit |
| Only Redis `DEL` after `CREATE` | Stale reader can `SET` after `DEL` | Generation/version guards where needed |
| `SET` negative without `EX`/`PX` | No freshness bound | Atomic `SET` with TTL |
| Sliding TTL on hot negative keys | "Does not exist" lives forever | Fixed expiry, observation-age cap |
| Keying only by `productId` in multi-tenant apps | Cache poisoning / scope leaks | Tenant-scoped keys |
| Caching 403/401 as global `NOT_FOUND` | Legitimate users blocked | Permission-aware policy |
| Caching 429/503/timeouts as 404 | Masks system failures | Retries/backoff/errors |
| Unmonitored duplicate layer TTLs | 404 lingers after Redis delete | Cache inventory and purge fan-out |
| Letting negative entries fill RAM | Evicts positive entries, spikes load | Bounded admission / rate limits |
| Caching username availability to decide uniqueness | Two users register same name | Conditional claim / transaction |
| Ignoring delete/tombstone events | Deleted data retained/resurrected | Delete propagation and versioning |
| Reindexing while keeping old empty search caches | New search keeps returning empty | Generation keys / invalidation |
| Relying solely on cache hit rate | Misses false-negative user impact | Source sampling and create-to-GET SLOs |
| Negative caching with no on-call owner | Prolonged opaque outages | Metrics, alerts, runbook |
| Using Redis `FLUSHALL` to fix one key | Breaks unrelated workloads | Targeted invalidation / bypass |

## 42. Decision Checklist for Negative-Caching an Endpoint

### 42.1. Data

- Can the resource be created after returning `NOT_FOUND`?
- Can IDs be reused after `DELETE`?
- Are there soft deletes, restores, or delayed publishing?
- Is this a canonical key lookup or an eventual index query?

### 42.2. Source

- Does the source read have strong enough consistency to assert absence?
- Do timeouts, 5xx, and 403 follow separate paths?
- Are versions, revisions, generations, or `operationId`s available?
- Do all writers emit post-commit invalidations?

### 42.3. Cache

- Do positive and negative entries have separate TTLs?
- Is there a fixed maximum age avoiding indefinite sliding?
- Do cache keys include tenant, query, and permission scope?
- Are multiple cache/CDN tiers or regional caches involved?
- How are stale negative fills after invalidation blocked?

### 42.4. Operations

- How are negative false hits and create-to-visible latency measured?
- Is there a runbook to bypass/disable negative caching when source lag spikes?
- Are admission controls and rate limits in place for random IDs?
- Have delayed events, source crashes, races, and multi-instance setups been tested?

### 42.5. Business

- If a false 404 lasts 5 seconds, is the impact acceptable?
- If `POST` commits and the response drops, does `GET` accurately report `UNKNOWN`/`PENDING`?
- Does any sensitive action rely on negative caches for uniqueness, inventory, or payment checks?
- Is there a sensitive-data deletion policy with cross-tier invalidation?

## 43. Exercise 1 — Classifying Three Read Outcomes

A service uses MongoDB and Redis. Classify each scenario:

~~~text
A. Redis GET key -> nil
B. Redis GET key -> "N"
C. MongoDB find by _id -> no document, authoritative read
D. MongoDB request -> timeout
E. JSON decoder cannot parse stored document
F. Secondary reports no document during replication lag
~~~

Tasks:

1. Which scenario is a cache miss?
2. Which scenario is a negative cache hit?
3. Which scenario can be an authoritative `NOT_FOUND`?
4. Which cases must never write a negative entry?
5. For F, how must the read path or cache policy change?
6. Why does returning `Optional.empty()` for C, D, and E alike make debugging hard?

## 44. Exercise 2 — Prolonged 404 Bug After `CREATE`

An API has:

~~~text
Positive TTL = 10 minutes
Negative TTL = 24 hours
Cache invalidation on create = none
~~~

On Nov 14 at 09:00, a user `GET`s absent P501. At 09:01, an admin creates P501 successfully. At 09:02, the user `GET`s again.

1. What result can be returned at 09:02?
2. Without eviction/refresh, how long can that behavior persist?
3. Based on what criteria should the negative TTL be chosen?
4. If the API promises immediate read-your-writes, is a 5-second negative TTL enough?
5. Propose changes to the `CREATE` path, `GET` path, and metrics.

## 45. Exercise 3 — Timeout Converted into `NOT_FOUND`

A developer writes:

~~~java
public Optional<Product> fetch(String id) {
    try {
        return repository.find(id);
    } catch (Exception ignored) {
        return Optional.empty();
    }
}
~~~

Then Spring Cache caches `null`/empty for a long duration.

1. Describe what happens during a 30-second database outage.
2. Once the database recovers, why does `GET` keep returning 404?
3. Design `SourceLookup` with `Found`, `NotFound`, and `Unavailable`.
4. Which state should be negative-cached?
5. Which exceptions need separate classification per driver?
6. Propose alerts to detect source errors and sudden spikes in negative cache fills.

## 46. Exercise 4 — Race: Invalidate Then Stale Fill

Timeline:

~~~text
t1 R cache miss
t2 R reads source -> NOT_FOUND
t3 W CREATE P501 commits
t4 W invalidates Redis P501
t5 R SET negative P501 TTL=600s
~~~

1. Why is post-commit invalidation still insufficient?
2. Does Redis `SET NX` alone prevent all races?
3. Design a generation `G` initialized to 10.
4. What must the writer do to `G` on commit?
5. How does the reader compare generation before `SET`?
6. Why must generation check and `SET` be atomic?
7. Analyze the remaining window between source commit and Redis invalidation.

## 47. Exercise 5 — Writing Conditional Negative-Fill Lua

Redis holds:

~~~text
resource:{T17:P501}:generation = 21
resource:{T17:P501}:data = nil
~~~

Before the source lookup, the reader recorded `expectedGeneration=20`. After the source returns `NOT_FOUND`, it wants to set `"N"`.

1. Write Lua to fetch the current generation.
2. If actual differs from expected, return 0 without calling `SET`.
3. If equal, call `SET ... NX PX`.
4. Explain Redis Cluster hash tags for the two keys.
5. If the generation key is evicted/reset to 0, what is the ABA risk?
6. How do negative TTL and generation tokens solve two different problems?

## 48. Exercise 6 — Positive and Negative TTLs

A service has:

~~~text
GET products frequently.
Product names change rarely.
New product IDs appear every minute.
Business accepts catalog search lag 15 seconds.
GET by ID after create should be immediate for creator.
~~~

1. Propose positive and negative TTLs with justification.
2. Why does a long positive TTL not imply a long negative TTL?
3. Design read-your-writes for the creator.
4. Propose invalidation after `CREATE`.
5. If invalidation is delayed 30 seconds, what protects source `GET`s?
6. With negative TTL jitter, how do you avoid exceeding the freshness budget?

## 49. Exercise 7 — Cache Penetration

Two patterns:

~~~text
Pattern A:
  10,000 requests all query P999.

Pattern B:
  10,000 requests query 10,000 different random IDs.
~~~

1. In which pattern is negative caching more effective?
2. Why can Pattern B fill up Redis?
3. Propose input validation, key admission, quotas, and rate limiting.
4. How does a Bloom filter help in Pattern B?
5. Why must the Bloom filter be updated when new items are created?
6. How do you avoid using a Bloom filter to decide unique usernames?

## 50. Exercise 8 — Stampede When Negative TTL Expires

In one second, 2,000 clients query P999 right as its negative entry expires.

1. Without coalescing, up to how many source lookups can occur?
2. How much can in-JVM single-flight reduce this if all clients hit one instance?
3. If requests spread across 20 instances, what limits local single-flight?
4. With a Redis distributed lease, how must owner crashes and TTLs be handled?
5. Why doesn't a distributed lease replace a generation guard?
6. Propose QPS caps and backpressure when the source overloads.

## 51. Exercise 9 — MongoDB Secondary Lag

Application:

~~~text
POST P501 -> majority write acknowledged
GET P501 -> read secondary
Secondary has not applied P501
Cache NEGATIVE(P501) for 20 minutes
~~~

1. Is secondary `NOT_FOUND` definitive absence?
2. Does majority write ACK mean every secondary has already applied the write?
3. Pick an appropriate read path satisfying read-your-writes.
4. What risks can change-stream invalidation encounter?
5. If an old reader sets negative after invalidation, how do you handle it?
6. Compare source-path `GET` by ID with a search index query.

## 52. Exercise 10 — DynamoDB GSIs and Username Availability

Someone just registered `alice@example.test`. The base table wrote it, yet GSI `byEmail` hasn't caught up.

1. Does an empty GSI query mean the email is definitely available?
2. How can negative caching from the GSI prolong the bug?
3. Which strongly consistent read can be used on the base table when the key is known?
4. Design a conditional unique claim keyed by canonical `tenant+email`.
5. If two Regions with eventual Global Tables accept claims concurrently, can a local conditional write assert global uniqueness?
6. Why is a read cache never the place to enforce unique claims?

## 53. Exercise 11 — Search No Hits After Reindex

An application has `products-v1` and `products-v2`. When the alias flips to `v2`, the cache still holds:

~~~text
search:{tenant=T17}:q="keyboard":indexGen=1 -> EMPTY
~~~

1. If the key omits index generation, what will users experience?
2. Which query filters and locales belong in the cache key?
3. If the source has P501 while `v2` hasn't refreshed yet, how should an empty result be interpreted?
4. Design freshness bounds for empty search caches.
5. Can an empty search result be taken as proof P501 does not exist in Product Service?
6. How do cache invalidation and search index watermarks relate?

## 54. Exercise 12 — Multi-Level Caches and CDN 404s

Read path:

~~~text
Browser -> CDN -> App Caffeine -> Redis -> MongoDB
~~~

The Redis negative entry was `DEL`ed after product P501 was created, yet the CDN and App B still return 404.

1. List every tier that could be caching the 404.
2. Why isn't deleting from Redis enough?
3. Which `Cache-Control`/`Vary` decisions must be reviewed?
4. If a negative entry is copied across tiers with a brand-new TTL each time, what bug happens?
5. Propose original `observedAt`/`maxStaleUntil`.
6. Design an end-to-end invalidation and verification plan.

## 55. Exercise 13 — Security: 403 Turned into 404

A system intentionally returns 404 when User B is not permitted to see document D101, while User A is permitted.

1. Why is caching 404 under global key D101 wrong?
2. If cached by `userId`, what bug arises when permissions change afterward?
3. Which policy/security scope does the cache key need?
4. Why must authorization still execute before returning a cached positive?
5. How can negative cache latency contribute to resource enumeration?
6. What roles do rate limiting and uniform response policies play?

## 56. Exercise 14 — Delete Then Recreate with the Same ID

~~~text
P501 version 4 active.
P501 version 5 deleted.
P501 version 6 recreated.
DELETE event v5 arrives at cache after CREATE event v6.
~~~

1. If applied in arrival order, what wrong conclusion can the cache reach?
2. How do you use `sourceVersion`/generation?
3. Compare storage tombstones, business tombstones, and negative caches.
4. If IDs cannot be reused under business policy, how does the design change?
5. If data contains PII, which positive caches must be purged?
6. Why doesn't a negative cache prove a deletion propagated everywhere?

## 57. Exercise 15 — Spring Cache and `null` Results

A method:

~~~java
@Cacheable(cacheNames = "products", key = "#id")
public Product get(String id) {
    return repo.find(id).orElse(null);
}
~~~

1. How does `CacheManager` configuration affect whether `null` is cached?
2. If the `products` TTL is one hour, what is the risk for new products?
3. Use an `unless` expression to avoid caching `null`.
4. To give negatives a shorter TTL than positives, how do you design two separate caches?
5. With multiple tenants sharing IDs, what is wrong with the current key?
6. If `repo` errors and returns `null`, which boundary must be fixed?

## 58. Exercise 16 — Local Caffeine Negative Caching

An app has three JVM instances A/B/C, each using Caffeine:

~~~text
expireAfterWrite = 10 minutes
maximumSize = 100,000
~~~

1. If `CREATE` runs on C while A and B hold negative entries, what happens?
2. How can invalidation be broadcast to all instances?
3. If you simply lower TTL to 5 seconds, does that satisfy immediate read-your-writes?
4. How can `expireAfterAccess` keep negative entries alive longer?
5. Propose metrics for per-instance negative entries and cache eviction.
6. Outline a multi-instance test that catches stale negative entries.

## 59. Exercise 17 — Failover and `UNKNOWN` Outcomes

A client sends `POST` to create Order O101. The database commits, yet the response is lost. The client `GET`s status via a stale replica and caches 404.

1. Distinguish `FAILED`, `NOT_FOUND`, and `UNKNOWN` in this timeline.
2. Why is retrying `POST` with a new `operationId` dangerous?
3. Design a status endpoint keyed by stable `operationId`.
4. If `GET` by ID requires a minimum revision, where does the client obtain it?
5. If the source lacks revisions, what mechanisms can be used?
6. Why must a negative cache never decide whether to re-charge a payment?

## 60. Exercise 18 — Designing a Dashboard

A system reports:

~~~text
100,000 requests/minute.
60,000 positive cache hits.
25,000 negative cache hits.
15,000 cache misses.
0.1% of negative hits sampled are false.
~~~

1. Calculate the cache hit rate.
2. Calculate the negative hit rate over total requests.
3. Estimate the number of false-negative responses if the sample reflects the population.
4. Why track distinct masked resources as well?
5. Design alerts for `create_then_get_404_total` and stale duration p99.
6. Which metrics distinguish mapper bugs from replication lag?
7. If hit rate rises while create-to-visible SLO degrades, should the deployment be considered successful?

## 61. Exercise 19 — Designing a Deterministic Race Test

Build an integration test with a barrier coordinating two threads:

~~~text
Reader:
  cache MISS -> source NOT_FOUND -> pause at barrier

Writer:
  CREATE P501 commit -> invalidate cache -> signal barrier

Reader:
  resume -> attempt to cache NEGATIVE
~~~

1. Write the test sequence before adding a generation guard.
2. Identify which assertion exposes the bug.
3. Add generation compare-and-set.
4. Verify the Redis key does not revert to `NEGATIVE` after writer invalidation.
5. Add a similar test for positive stale fills.
6. If Redis failover loses generation state, what additional safeguard is needed?

## 62. Exercise 20 — Designing Negative Caching Policies for Three Endpoints

A SaaS product exposes:

~~~text
GET /catalog/search?q=...
GET /orders/{orderId}
GET /users/{userId}/permissions
~~~

For each endpoint, tabulate:

1. Which system is the authoritative source?
2. Does the read path have eventual or strong semantics?
3. At which tiers may negative caching apply?
4. What must the cache key include for tenant/user/query/generation?
5. What is the max negative TTL under proposed SLOs?
6. When creating/updating permissions, how does invalidation work?
7. How are timeouts, 403, and 404 classified?
8. Is bypass required right after the client ran a command?
9. Which metrics and fault tests prove correctness?

## 63. Exercise 21 — Simulated Production Incident

After a release, 3% of customers see "product does not exist" even though admins confirm creation. Telemetry shows:

~~~text
Redis negative hit ratio:   jumped from 5% to 38%.
NoSQL source errors:        spiked for 2 minutes post-deploy.
Invalidation consumer lag:  climbed from 1s to 90s.
CDN negative TTL:           10 minutes.
Product API negative TTL:   30 minutes.
~~~

Write a runbook:

1. Scope affected tenants and resources.
2. Assess whether timeouts were converted into `NOT_FOUND`.
3. Inspect CDN, local, and Redis negative entries.
4. Verify `CREATE` commits and outbox/CDC lag.
5. Propose immediate mitigation without running Redis `FLUSHALL`.
6. Propose long-term fixes for TTLs, error classification, and generation guards.
7. Add a regression test simulating network timeout after source commit.
8. State criteria confirming the incident is resolved for users.

## 64. Summary: Caching "Not Found" Requires Deadlines and Authority

**Negative caching is a valid optimization when many requests repeatedly ask for a non-existent key**, yet it must never turn a temporary observation or system error into a persistent falsehood.

Core principles:

1. **Cache miss differs from cached `NOT_FOUND`.** `nil` from Redis only means the cache has no entry; a negative entry is a previously stored conclusion.
2. **`NOT_FOUND` differs from `ERROR`/`UNKNOWN`/`FORBIDDEN`.** Never turn timeouts, 503s, 403s, deserialization failures, or lagging replicas into cached 404s.
3. **Cache conclusions only from trustworthy sources.** Authoritative primary-key reads differ from eventual GSIs or unrefreshed search indexes.
4. **Negative TTLs must reflect how quickly data can appear.** An ID missing now may exist moments later; long TTLs cause prolonged false 404s.
5. **Never extend negative entries indefinitely on every hit.** Fixed expiration and observation-age caps establish clear staleness bounds.
6. **Invalidate after source commit.** All create, recreate, import, and restore paths must revoke negatives.
7. **`DEL` alone does not block stale fills.** An old reader can `SET NOT_FOUND` after a writer invalidated; generations, versions, and conditional `SET`s prevent races.
8. **Read-your-writes requires an appropriate read path.** Session bypasses, source reads, or minimum revisions satisfy immediate post-create reads.
9. **Multi-level caches can retain 404s in many places.** Redis, Caffeine, CDNs, and browsers each have separate TTLs and invalidation paths.
10. **Cache penetration and stampedes are load problems.** Short negative TTLs, bounded admission, single-flight, synchronized Bloom filters, and rate limits help without altering business correctness.
11. **Cache keys must preserve tenant, query, and permission scope.** User A's 404 must never block User B or leak information.
12. **Deletes/tombstones are not negative entries.** Deletions, restores, versions, and privacy rules require governance across storage and caches.
13. **Measure user-facing false negatives.** A high hit rate means nothing if newly created resources are hidden; monitor create-to-visible SLOs and stale negative incidents.
14. **During incidents, check the authoritative source first.** Verify versions/commits, locate the tier holding 404, run targeted invalidations, and reconcile events rather than flushing caches blindly.

The most important design question is:

> **"Within what scope, from which source, and for how long is the system caching a confirmed absence—and if the record appears moments later, what mechanism guarantees the old conclusion will not keep hiding real data?"**
