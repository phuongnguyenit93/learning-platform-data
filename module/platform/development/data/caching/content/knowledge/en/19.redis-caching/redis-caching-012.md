# Bounding Scanning or Bulk Deletion Operations in Production

> **Module:** DATA_CACHING · **Chapter:** Redis for Caching

Suppose a new application version changes the value format in Redis. Operations wants to delete millions of old keys prefixed `course-public:v2:` before switching to `v3`. Running `KEYS course-public:v2:*` seems handy to find keys, followed by a script running `DEL` on all of them. On a live production Redis serving traffic, this approach can cause **CPU and latency spikes**, exhaust client memory, trigger mass cache misses, and overwhelm the database with queries. Worse still, an overly broad pattern can wipe keys belonging to **other tenants or namespaces**.

Redis provides tools like `SCAN` for incremental traversal and `UNLINK` to separate key deletion from heavy memory reclamation. Yet **using `SCAN` does not automatically make bulk deletion safe**: total work still scales with the keyspace, keys can repeat or be missed as data mutates, and continuous deletes still stress Redis, replicas, networks, and data sources.

This lesson belongs to the **DATA_CACHING** module: designing caches to reduce latency and source load while preserving correctness, freshness, and capacity. We will design scan/delete operations with **strict scope, resource budgets, dry-run defaults, rate limits, stop controls, observability, and recovery plans**, connecting cache keys, TTLs, invalidation, stampedes, Redis Cluster, Caffeine L1, and Spring Cache.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why `KEYS` and unbounded bulk deletion are risky on production Redis.
2. Use `SCAN` with `MATCH`, `COUNT`, `TYPE` matching **cursor-based, incremental, non-snapshot** semantics.
3. Understand why `SCAN` can return **duplicate keys, empty batches, and counts differing from `COUNT`**.
4. Distinguish `DEL`, `UNLINK`, `EXPIRE`, and managing namespaces/generations via TTL.
5. Design tools with **dry-run by default**, namespace allowlists, permission checks, bounded batches, rate limits, deadlines, kill switches, and stats.
6. Handle races between scanners/deleters and writers, stale-fill risks post-invalidation, and cold-cache stampedes.
7. Understand Redis Cluster requires scanning **each shard/primary** explicitly rather than assuming one `SCAN` covers the cluster.
8. Measure CPU, p95/p99, memory, lazy-free backlogs, Redis/DB QPS, cache hits, and test safely before rollout.

## 2. Why do administrative cache operations easily cause outages?

A cache is built to keep the **hot working set** in RAM. A job scanning every key shares Redis's event loop, network, and machine resources with live requests. Deleting actively accessed keys makes subsequent GETs **miss**, forcing the app to query sources or downstream services.

~~~mermaid
flowchart LR
    Users["User traffic"] --> API["API instances"]
    API --> Redis["Redis cache"]
    Redis -->|"Miss"| DB["DB / source"]
    Job["Cleanup job: scan + delete"] --> Redis
    Job -.->|"Wipes working set"| Miss["Cache misses climb"]
    Miss --> DB
    DB -.->|"Latency rises"| API
~~~

A task seeming merely like "cleaning Redis memory" can simultaneously **slow Redis down** and **overload the database**. The risk lies not solely in the command, but in timing, key sizes, deleted volume, access rates, and reload capacity.

### 2.1. Four impact categories

| Impact | Why it happens | Symptoms |
| --- | --- | --- |
| **Blocks or stalls Redis processing** | Scanning full keyspace or deleting huge objects takes significant work | Rising Redis latency, slowlog, CPU |
| **Raises client memory/load** | Pulling millions of keys in one response into RAM | Client OOM, network bursts |
| **Drops hit rate** | Hot keys deleted en masse | Rising Redis misses, source QPS, API p99 |
| **Wrong scope/correctness** | Broad patterns, wrong tenant/namespace, active writers | Wrong data deleted, cold reads, or stale fills |

For reconstructible caches, deleting the wrong values usually loses no source data, yet still causes **service disruption**, extra cost, and stale/permission bugs when loaders reload from insufficiently fresh sources.

### 2.2. Practical rule

**Never treat a "clear cache" request as permission to scan all of Redis.** First ask: which keys are truly invalid? Can you delete **exact keys**, **bump a generation**, **let TTL expire**, or **switch namespaces** instead of hunting/deleting keys globally?

## 3. KEYS: why is it dangerous in production?

Example:

~~~redis
KEYS course-public:v2:*
~~~

`KEYS` traverses the keyspace to list keys matching the pattern. Its complexity is **O(N)** in total keys within the scanned Redis database. A narrow pattern **does not mean Redis inspects only a few keys** in this lookup style.

### 3.1. Problems with KEYS

- Redis must perform massive work inside **one command**, delaying all other queued commands.
- The response can contain a giant key list, pressuring Redis/client memory and network bandwidth.
- If the client follows up with `DEL` on the entire list, deletes and cache misses erupt simultaneously.
- A `*` or unvalidated wildcard pattern can widen scope unexpectedly.

Never assume `KEYS some-prefix:*` is lightweight just because the prefix "looks specific." In production, key counts scale with tenants, time, and traffic.

### 3.2. Is KEYS completely forbidden?

Not necessarily. It can be handy on **isolated test Redis instances with small bounded datasets**, or dev tools where the keyspace is known. Yet it is **not safe by default for production admin tasks**, especially with large datasets or tight latency SLOs.

### 3.3. Dangerous anti-pattern

~~~text
keys = redis.KEYS("*")
for each key in keys:
    redis.DEL(key)
~~~

Never expose this logic behind a "Clear cache" button in a user-facing API. It combines unbounded listing cost with zero scope guards, rate limits, or checks that listed keys still match targets before deletion.

## 4. SCAN: iterating keys step-by-step

`SCAN` uses a **cursor** to traverse the keyspace incrementally across calls. An iteration starts at cursor `0`; Redis returns the **next cursor** and a list of keys. Repeat until the cursor returns `0`.

Example on a **test Redis** with a dedicated prefix:

~~~redis
SCAN 0 MATCH demo:course:v3:* COUNT 100
~~~

Conceptual output:

~~~text
1) "42"                   # next cursor
2) 1) "demo:course:v3:735"
   2) "demo:course:v3:736"
~~~

Continue:

~~~redis
SCAN 42 MATCH demo:course:v3:* COUNT 100
~~~

Loop using the actual returned cursor; `42` is just an **example**, not a fixed increment. Cursors are Redis-returned tokens; applications **never increment cursors** like page numbers.

### 4.1. SCAN loop diagram

~~~mermaid
flowchart TD
    Start["Cursor = 0"] --> Call["SCAN cursor MATCH scope COUNT hint"]
    Call --> Receive["Receive nextCursor and key batch"]
    Receive --> Evaluate["Filter/verify, record metrics, process within budget"]
    Evaluate --> Done{"nextCursor = 0?"}
    Done -->|"No"| Throttle["Rate limit / deadline / kill switch"]
    Throttle --> Call
    Done -->|"Yes"| End["Iteration pass complete"]
~~~

### 4.2. COUNT is a **work hint**, not a hard cap

`COUNT 100` **does not guarantee returning exactly 100 keys**, nor is it an absolute bound on keys per step or Redis execution time. Redis can return **0 keys while the cursor stays non-zero**; certain structures/encodings can cause returned counts to differ substantially from COUNT.

Thus a safe client must:

1. Accept empty batches and continue advancing the cursor.
2. Process unexpectedly large batches in **small client-side chunks**.
3. Track per-`SCAN` execution duration and returned byte sizes.
4. Never set `COUNT` arbitrarily huge just to save round trips.

### 4.3. MATCH is a filter, not a security guarantee

`MATCH demo:course:v3:*` only filters returned keys by **glob-style pattern**. It does not reduce scan complexity to O(keys with prefix), does not verify tenant authorization, and does not prevent accidental deletions.

Redis glob patterns interpret wildcards like `*`, `?`, `[...]`. Concatenating unvalidated user input into patterns widens matching scope. Build patterns solely from **statically configured, allowlisted namespaces/prefixes** and re-validate every returned key against canonical application rules before deleting.

### 4.4. TYPE filters key types

On Redis versions supporting the `TYPE` option on `SCAN`, you can filter Redis data types:

~~~redis
SCAN 0 MATCH demo:course:v3:* TYPE string COUNT 100
~~~

`TYPE string` refers to the **Redis storage type**, not JSON DTOs, schema versions, or value ownership. Both JSON-encoded Strings and compressed byte Strings have type `string`. Never treat `TYPE` as a tenant or version safety filter.

## 5. SCAN is not a snapshot and does not return each key exactly once

This is the single most important constraint when using `SCAN` for cleanup.

### 5.1. A key can appear multiple times

Within one scan pass, Redis **may return the same key more than once**. If a job increments "scanned 100,000 keys" by raw element count, that figure can exceed **unique keys**.

Side-effecting actions must be **idempotent**. Running `UNLINK key` twice does not delete two different objects if no writer recreated the key, yet **under active writers**, the second call can delete a **newly written value** created between scans. That is why command idempotence alone is insufficient.

### 5.2. Keys added or deleted mid-scan

Under concurrent Redis writers:

~~~text
T0: Job starts SCAN of v2 namespace.
T1: API creates a new v2 key.
T2: API deletes an old v2 key.
T3: Job finishes SCAN pass.
~~~

Keys created/deleted mid-pass have **no snapshot isolation**: they may or may not appear. Even reaching cursor 0 **does not guarantee the namespace is empty** if writers keep creating keys.

### 5.3. Keys continuously present throughout the scan

A complete `SCAN` pass over a stable existence set guarantees finding keys present for the entire pass per Redis semantics, while still potentially returning duplicates. This guarantee **never replaces snapshots** and has caveats during concurrent mutations, topology shifts, or cluster scans.

### 5.4. Never stop on an empty batch

Wrong:

~~~text
nextCursor, keys = SCAN(cursor)
if keys is empty:
    stop
~~~

Right:

~~~text
cursor = 0
do:
    cursor, keys = SCAN(cursor, MATCH pattern, COUNT hint)
    process(keys)
while cursor != 0
~~~

**Only a returned cursor of 0 signals the scan pass finished**, never the key count in one batch.

## 6. SCAN blocks less than KEYS, yet is not free

Comparison:

| Property | `KEYS pattern` | `SCAN cursor MATCH pattern` |
| --- | --- | --- |
| Traversal style | One huge command | Multiple cursor-based steps |
| Total work for full traversal | O(N) | Still O(N) across the full pass, conceptually |
| Single-command impact | Can be massive for large N | Usually smaller; tunable via COUNT |
| Returns everything at once | Yes | No, split across steps |
| Consistent snapshot | Not a transactional snapshot | **No** |
| Can return duplicate keys | Not a primary feature | **Yes** |
| Many concurrent clients | High pressure | Still causes pressure if too many jobs run |
| Fits bounded cleanup | Not by default | **Yes**, with budgets and controls |

"Non-blocking" in `SCAN` descriptions does not mean zero Redis CPU time. It simply means **typically smaller chunks of work per call**, allowing user traffic to interleave. Setting huge COUNTs, tight unthrottled loops, or 50 parallel jobs can still degrade Redis severely.

### 6.1. Total elapsed time can still be long

Across 10 million keys at ~1,000 effective keys/step, a job needs thousands of Redis round trips. The production goal is not "finish as fast as possible at all costs", but **finish within maintenance budgets without breaking latency SLOs**.

### 6.2. Never use SCAN as a user-facing pagination API

`SCAN` cursors have no stable order, no alphabetical key sorting, and no snapshots. Unsuitable for "page 2 of all keys" or exact live key counts under writes. Admin UIs needing exact inventories should use dedicated metadata/indexes.

## 7. DEL and UNLINK: both remove keys, differing in memory reclamation

`DEL key` deletes the key and reclaims memory inline on Redis's execution path, which can stall if objects are large. `UNLINK key` **unlinks the key from the keyspace immediately** so subsequent GETs miss, deferring heavy memory reclamation to **asynchronous** background processing where appropriate.

~~~redis
DEL demo:course:v3:735
UNLINK demo:course:v3:736
~~~

### 7.1. Comparison

| Factor | `DEL` | `UNLINK` |
| --- | --- | --- |
| Key gone to other Redis clients | Upon execution | Upon execution |
| Value memory reclamation | Can run inline on command path | Offloads heavy freeing to background |
| Risk of blocking event loop on large objects | Usually higher concern | Usually cuts inline freeing stall |
| RSS drops immediately after command? | No guarantee OS/allocator returns immediately | **No**; background reclaim has lag |
| Deletes wrong-scope keys? | Yes if key wrong | **Yes if key wrong** |
| Prevents cache stampedes? | No | **No** |

**`UNLINK` does not mean "soft delete while keeping reads hitting".** Keys detach immediately on execution; only memory deallocation is deferred. Never expect `UNLINK` to keep serving API hits during cleanup.

### 7.2. When to prefer UNLINK?

When deleting large values or multi-element Redis structures, `UNLINK` is typically preferable to cut synchronous freeing stalls. Yet it is not a license for unbounded deletion:

- Millions of `UNLINK`s still trigger **cache misses**.
- Redis still looks up keys, runs commands, and updates the keyspace.
- Background lazy-freeing can accumulate **backlogs and CPU/RAM pressure**.
- Replication, AOF/persistence, and network load still apply.

### 7.3. Never promise instant RAM drops

When a job runs many `UNLINK`s, `used_memory` and RSS may not drop in lockstep. Monitor lazy-free pending object metrics (exact names depend on Redis version) alongside RAM. Never launch a second cleanup job just because RSS hasn't fallen within a few seconds without checking reclamation progress.

## 8. Expiring via TTL instead of bulk scanning

When a key already carries an appropriate TTL:

~~~redis
SET demo:course:v3:735 "{\"version\":42}" EX 120
~~~

it expires naturally per policy without scanning the whole keyspace. For most reconstructible cache values, **TTL is the primary cleanup mechanism**, and bulk deletion should remain a justified exception.

### 8.1. When waiting for TTL works

- Schema v2 is no longer read after v3 rollout and v2 keys already carry short finite TTLs.
- Public eventual-consistency data tolerating its documented max age.
- Redis has plenty of free RAM; orphan entries vanish upon expiry or eviction.

### 8.2. When waiting for TTL is not enough

- Revoked access permissions must take effect immediately.
- A caching bug stored private data shared across users.
- Keys lack TTLs due to a bug.
- Redis memory is critically high and must be reclaimed safely before TTL expiry.
- Legacy writers keep recreating an old namespace, requiring write-path fixes/cutover first.

Yet for **immediate security enforcement**, a scan taking minutes is also insufficient. Invalidate affected exact keys or verify permissions against a consistent source on the read path.

### 8.3. Bounding data age across L1/L2

When Caffeine L1 loads from Redis L2, an entry near expiry in L2 must never turn into "fresh for 60s" in L1 if only 3 seconds remain until hard freshness cutoff. Carry `loadedAt`/`hardExpiresAt` or generation inside envelopes and validate on read. Deleting L2 also **never clears local Caffeine automatically**.

## 9. Switching namespaces or generations instead of immediate deletion

To retire all v2 projections on a DTO upgrade:

~~~text
Old version readers -> course-public:v2:t17:...
New version readers -> course-public:v3:t17:...
~~~

New traffic reads/writes only v3. v2 keys become **unreferenced** and vanish via TTL. This avoids scanning/deleting millions of keys during deployment.

### 9.1. Generations for query/page caches

A category's paginated caches:

~~~text
category-generation:t17:c42             -> 19
category-page:v3:t17:c42:g19:p0:s20       -> [...]
~~~

When membership changes, bump generation to 20; new reads query current generation and read `g20`. `g19` keys expire naturally. Conditions:

1. Generation must be fetched from a sufficiently fresh/reliably coordinated source.
2. Old writers must not publish old-generation content under the new generation.
3. Caffeine L1 per JVM must not serve an old generation past freshness SLOs.
4. Old-namespace TTLs must be finite, or followed by a separate post-cutover cleanup.

### 9.2. TTL and version do not replace one another

Versioned keys stop new readers from parsing old-schema bytes; TTLs bound orphan memory. Yet **`sourceVersion`** remains necessary to prevent loaders reading stale replicas from writing into new-generation keys; switching namespaces does not make read sources consistent.

## 10. Before deleting: define scope tightly

"Clear course cache" is underspecified to run safely. Specify:

| Attribute | Mandatory Question |
| --- | --- |
| **Cache namespace** | Only `course-public:v2`, or also permissions, search, counts? |
| **Tenant / region** | Tenant 17 only or all tenants? Any GDPR/security boundaries? |
| **Contract version** | Have reads and writes for v2 stopped completely? |
| **Source** | Is data reconstructible, and how many misses can DB survive? |
| **Key format** | Does the canonical prefix have explicit delimiters and zero glob chars? |
| **Key/byte totals** | Estimated key count, memory, and hot-key share? |
| **Remaining TTL** | Can entries expire naturally? |
| **Stakeholders** | Service owners, DBA/SRE, rollback owner |
| **Maintenance window** | Peak traffic, deploys, replica lag, source capacity |
| **Stop & recovery** | Kill switch, deadline, observability, prewarming? |

### 10.1. Scope by explicit prefix

To target only tenant 17's v2 keys, use:

~~~text
course-public:v2:tenant=17:*
~~~

Avoid:

~~~text
course*
*735*
*
~~~

Broad patterns catch query/page caches, permissions, other tenants, or other application namespaces. Base prefixes on **actual physical key schemas**, not similar-looking guesses.

### 10.2. Never interpolate raw inputs into globs

If an admin inputs `tenant=17*` and the app interpolates it directly into `MATCH`, scope expands wildly. Validate tenant IDs as numeric/UUID per contract; build patterns from escaped/canonicalized parts and **allowlisted cache types**. Never rely on Redis ACLs to excuse arbitrary pattern construction.

### 10.3. RBAC and separating scan/delete privileges

Permission to "view cache stats" should not grant "delete millions of keys". Isolate an operational cleanup service/job with:

- A Redis account scoped solely to required permissions/keyspaces via ACLs where supported.
- An allowlist of approved namespaces, prohibiting request-triggered `FLUSHALL`.
- Audit logs capturing requester, justification, scope, dry-run mode, limits, and outcome.
- Two-person review/approval for large-scale cleanups per org policy.

**Note:** ACL command/key patterns are defense-in-depth; they never replace application-level scope checks and avoiding dangerous commands under overly broad credentials.

## 11. Production workflow: dry-run first, then bounded execution

Execution should follow clear phases:

~~~mermaid
flowchart TD
    A["Scoped cleanup request"] --> B["Verify owner, key contract, TTL"]
    B --> C["Dry-run: SCAN sample and estimate"]
    C --> D{"Scope and capacity safe?"}
    D -->|"No"| E["Abort delete; pick TTL/version or narrow scope"]
    D -->|"Yes"| F["Run tiny canary"]
    F --> G{"Latency, DB QPS, misses healthy?"}
    G -->|"No"| H["Kill switch / stop, re-evaluate"]
    G -->|"Yes"| I["Scan and delete small chunks, rate-limited"]
    I --> J["Monitor Redis, L1, DB, and abort thresholds"]
    J --> K["Cursor finishes, record audit / reconciliation"]
~~~

### 11.1. Phase 0: pre-flight design

- Justify why exact-key eviction, TTL, or namespace generations cannot solve it.
- Estimate **key count, bytes, and hit traffic** of the target set.
- Verify **reload paths**, replica lag, source latency, and DB QPS headroom.
- Confirm legacy writers stopped creating target keys if aiming for permanent cleanup.

### 11.2. Phase 1: dry-run by default

Dry-run **only SCANs and collects metrics**, issuing zero `DEL`/`UNLINK` commands. Sample keys, verify prefixes, TTLs, and sizes from a **small sample**. Never pull millions of keys into client RAM just to "get an exact count".

A full SCAN pass can estimate key count at observation time, yet due to duplicates and concurrent writes, **never publish it as an exact count**. State approximation and timestamp clearly.

### 11.3. Phase 2: tiny canary

Illustrative limits:

~~~text
Canary: max 100 explicitly verified keys
Max delete rate: 20 keys/s
Max job duration: 30s
Abort if DB QPS or API p99 crosses approved thresholds
~~~

These numbers are **not universal defaults**; derive them from Redis benchmarks, live traffic, and source capacity. What matters is having **measurable thresholds** that halt execution on bad signals.

### 11.4. Phase 3: chunked, stoppable execution

Execution uses cursors, **small batches**, rate limits, deadlines, and frequent kill-switch checks. If Redis or the DB strains, the job stops mid-pass — never treating "haven't finished the keyspace" as a reason to keep pushing regardless of impact.

### 11.5. Phase 4: reconciliation

Log keys seen, unlinks sent, keys actually removed, elapsed time, errors, retries, and SLO impact. When cleaning a writer-less namespace, a final **read-only** verification scan can check remnants, while never claiming a scan proves zero keys remain permanently in an active system.

## 12. Budgeted cleanup pseudocode

Below is **operational pseudocode**, not a tool pre-authorized for production execution:

~~~text
cleanup(redisPrimary, approvedScope, plan):
    require plan.operatorApproval and plan.scopeAllowlisted
    require plan.dryRun == true OR plan.explicitExecutionApproval
    require noActiveWritersForRetiredNamespace OR plan.hasRaceMitigation

    cursor = "0"
    stats = new Counters()

    do:
        assert not plan.killSwitchTriggered()
        assert not plan.deadlineExceeded()

        nextCursor, keys = redisPrimary.SCAN(
            cursor, MATCH=plan.fixedPattern, COUNT=plan.scanCountHint)

        for key in keys:
            if not matchesCanonicalNamespace(key, approvedScope):
                stats.rejectedOutOfScope += 1
                continue
            stats.seen += 1  # may include duplicates

            if plan.dryRun:
                recordBoundedSample(key)  # never hold all keys in RAM
                continue

            if plan.killSwitchTriggered() OR plan.deadlineExceeded():
                stopSafely()

            tokenBucket.acquire(1)   # job-wide keys/s cap
            recheckDeletionSafetyIfNeeded(key, approvedScope)
            result = redisPrimary.UNLINK(key)  # one key/command
            stats.unlinkAffected += result
            observeLatencyErrorsAndAbortThresholds()

        cursor = nextCursor
        sleepOrYieldIfRequired()
    while cursor != "0"

    return stats
~~~

Never treat `recheckDeletionSafetyIfNeeded` as atomic if it merely runs `GET` then `UNLINK`: a writer can update the key **between** the two commands. For active namespaces, use a fenced **conditional delete** protocol or switch generations to avoid deleting fresh copies.

### 12.1. Rate-limit both SCAN and UNLINK

Rate-limiting `UNLINK` alone is insufficient: an unthrottled dry-run scan still burns Redis CPU/network. Cap **SCAN calls/s**, `COUNT` hints, concurrent job count, and execution duration while watching p99.

### 12.2. Limit retries

A Redis timeout after `UNLINK` leaves uncertain whether the command ran. Retrying is relatively safe if the namespace **is retired and keys cannot reappear**, yet with active writers a late retry can delete a fresh value. Retries require deadlines, idempotency assumptions, and generation/namespace policies.

### 12.3. Never buffer all keys into a List before deleting

Wrong:

~~~text
allKeys = []
while cursor != 0:
    allKeys.addAll(SCAN(...))
UNLINK(allKeys)
~~~

This risks client OOM, delays deletions, and makes listed keys **stale** before execution. Process chunk-by-chunk, retaining summary stats instead of accumulating full lists.

## 13. Redis-cli: safe read examples in test environments

Examples below target only `demo:`, never live data.

### 13.1. Create test data

~~~bash
redis-cli SET demo:course:v3:735 v42 EX 120
redis-cli SET demo:course:v3:736 v19 EX 120
redis-cli SET demo:other:v1:1 x EX 120
~~~

### 13.2. Manual cursor iteration

~~~bash
redis-cli SCAN 0 MATCH 'demo:course:v3:*' COUNT 100
~~~

Pass the returned cursor into subsequent calls until `0` returns. Never substitute page numbers.

### 13.3. Redis-cli scan mode

~~~bash
redis-cli --scan --pattern 'demo:course:v3:*'
~~~

`redis-cli --scan` automates cursor looping and prints matched keys. **Never pipe its output straight into delete commands in production**; a raw pipe lacks rate limits, scope verification, and race guards. Printing millions of keys can also flood terminals/logs/disks, so always cap output safely outside real cleanup pipelines.

### 13.4. Inspecting one sample key

~~~bash
redis-cli TYPE demo:course:v3:735
redis-cli PTTL demo:course:v3:735
redis-cli MEMORY USAGE demo:course:v3:735
~~~

This checks a **specific** key; never call `MEMORY USAGE` across millions of keys concurrently unbounded. `MEMORY USAGE` reports Redis's storage estimate, not an exact prediction of how much RSS drops after `UNLINK`.

### 13.5. Deleting an explicitly selected demo key

~~~bash
redis-cli UNLINK demo:course:v3:735
redis-cli EXISTS demo:course:v3:735
~~~

Never extrapolate from deleting 1 demo key to assuming deleting 1 million keys has negligible latency/impact.

## 14. Bounding batches/pipelines in Redis

For 10,000 target keys, awaiting each individual `UNLINK` reply wastes RTT. **Pipelining** cuts round trips, yet command counts and bytes per batch must be capped.

~~~text
for chunk of at most 50 approved keys:
    pipeline:
        UNLINK key1
        UNLINK key2
        ...
        UNLINK keyN
    await responses
    check abort thresholds
    rateLimitNextChunk()
~~~

### 14.1. Pipelines are not transactions

Pipelining sends multiple commands without awaiting each reply. It provides **no** batch-wide atomicity, no rollback on partial errors, and no snapshot guarantee over scanned keys.

### 14.2. Why not send one UNLINK with thousands of keys?

`UNLINK k1 k2 ...` supports multiple keys on standalone Redis, yet one massive command still stalls execution and creates bursts. In Redis Cluster, **multi-key commands normally require the same hash slot**; cross-slot lists fail with `CROSSSLOT`.

For cluster compatibility, **pipeline single-key `UNLINK` commands** through a cluster-aware client rate-limited per shard, or group by slot where multi-key ops are needed and tested with the driver. Never fire cross-slot multi-key `UNLINK` assuming all clients split automatically.

### 14.3. Choose batch size by measurement

20–100 keys/chunk is only illustrative. Tune based on:

- Redis RTT and p99 under live user traffic.
- Bytes returned by `SCAN` and key lengths.
- Background lazy-free, replication/AOF headroom.
- Redis ops/s and current CPU utilization.
- Source QPS spikes as hot keys disappear.

If p99 crosses thresholds, **shrink batch/rate or stop** — never raise `COUNT` just to finish faster.

## 15. Redis Cluster: scan every primary/shard individually

Redis Cluster assigns **16,384 hash slots** across primaries. `SCAN` iterates the keyspace **of the executed node**. Sending `SCAN` to one Redis Cluster node does not automatically return keys across the entire cluster.

~~~mermaid
flowchart TD
    Job["Cleanup coordinator"] --> M["Fetch primary topology + slot ownership"]
    M --> A["Primary A: SCAN cursor A"]
    M --> B["Primary B: SCAN cursor B"]
    M --> C["Primary C: SCAN cursor C"]
    A --> Stats["Stats / scope / rate budgets"]
    B --> Stats
    C --> Stats
~~~

### 15.1. One cursor per node

Never feed A's cursor into B; cursors belong to **one iteration pass on one node**. If the cluster reshards mid-job, migrating keys can appear twice or be skipped relative to expectations. Critical cleanups must track topology shifts, reconcile, and rely on versioned namespaces.

### 15.2. Never scan replicas and blindly delete primaries

Replicas lag replication; key lists on a replica can diverge from the primary at delete time. Writes like `UNLINK` execute on primaries, and scanning replicas yields no authoritative snapshot for primaries. Use proper topology/drivers and verify semantics on your Redis version.

### 15.3. Client behavior varies

Some APIs/drivers support cluster-wide or per-node `SCAN`, while others scan only a single connection. **Never assume a bare `RedisTemplate.scan()` scans all primaries across all modes and versions**. Test against a multi-slot cluster, including during `MOVED`/`ASK` slot migrations.

### 15.4. Rate-limit both per node and cluster-wide

Across 5 primaries, 100 UNLINK/s **per primary** becomes 500 UNLINK/s cluster-wide. Enforce both a **global budget** protecting sources/cluster and a **per-node budget** matching individual shard capacity. Watch DB QPS closely because keys across multiple shards can trigger reloads against the same database.

## 16. Spring Data Redis: controlled scanning

In Spring apps, `ScanOptions` and `Cursor` support incremental scanning. This example **only reads a bounded sample** in `demo:`, without deleting:

~~~java
import java.io.IOException;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisKeySampler {
    public List<String> sample(StringRedisTemplate redis)
            throws IOException {
        Set<String> keys = new LinkedHashSet<>();
        ScanOptions options = ScanOptions.scanOptions()
            .match("demo:course:v3:*")
            .count(128)
            .build();

        try (Cursor<String> cursor = redis.scan(options)) {
            while (cursor.hasNext() && keys.size() < 100) {
                String key = cursor.next();
                if (key.startsWith("demo:course:v3:")) {
                    keys.add(key);
                }
            }
        }
        return List.copyOf(keys);
    }
}
~~~

`StringRedisTemplate`, `Cursor`, `ScanOptions`, and `scan` depend on Spring Data Redis version and topology. This illustrates **closing the cursor, bounding RAM, and re-checking the prefix**; verify whether your driver scans all shards or only one connection before deploying on a cluster. Stopping at 100 keys is a sample, **never** claiming full-namespace coverage.

### 16.1. Configuring RedisCacheWriter for cache clearing

Some Spring Data Redis versions support **`BatchStrategies.scan(batchSize)`** in `RedisCacheWriter`, replacing `KEYS`-based clearing for operations like `Cache.clear()`. Conceptual configuration:

~~~java
RedisCacheWriter writer =
    RedisCacheWriter.nonLockingRedisCacheWriter(
        connectionFactory,
        BatchStrategies.scan(500));

RedisCacheManager manager = RedisCacheManager.builder(writer)
    .cacheDefaults(cacheConfiguration)
    .build();
~~~

To integrate this, add exact imports for `RedisCacheWriter`, `BatchStrategies`, `RedisCacheManager`, and real beans. **Verify driver support, Cluster mode, Spring Data Redis API, and actual emitted Redis commands**: not every driver/cluster combo scans all namespaces identically. Furthermore, `BatchStrategies.scan(500)` **does not automatically add** approvals, rate limits, kill switches, or source stampede protection.

### 16.2. Spring Cache `@CacheEvict(allEntries = true)`

~~~java
@CacheEvict(cacheNames = "coursePublicV3", allEntries = true)
public void invalidateAllCourseViews() {
    // Not automatically a lightweight operation in Redis.
}
~~~

A seemingly harmless annotation invokes `Cache.clear()`, potentially triggering **bulk deletion** per cache writer strategy. Never let user endpoints invoke `allEntries=true` freely on large caches. Prefer exact-key eviction or generation bumps where contracts allow.

### 16.3. Spring `@Cacheable` and differing namespaces

`@Cacheable(cacheNames = "coursePublicV3")` does not reveal the final Redis key if `RedisCacheManager` prepends prefixes/cache names or custom converters. Before running cleanup, verify the **actual physical key pattern** rather than guessing from annotations. A single delimiter or prefix mismatch can miss keys completely or scan far too broadly.

## 17. Races between SCAN and deletion under active writers

Duplicates are not the only hazard: keys can change **contents** after the job sees them:

~~~mermaid
sequenceDiagram
    participant Job as Cleanup job
    participant Redis
    participant Writer as API writer
    Job->>Redis: SCAN -> sees course:v2:735
    Writer->>Redis: SET course:v2:735 newValue EX 120
    Job->>Redis: UNLINK course:v2:735
    Note over Redis: Freshly written newValue also deleted
~~~

If the namespace is **retired** and writers stopped, risk is low. While writers remain active, pattern deletion is **not exact invalidation**.

### 17.1. Rechecking before delete is insufficient

~~~text
value = GET K
if value.version == oldVersion:
    UNLINK K
~~~

A writer can update K **between** `GET` and `UNLINK`. To achieve "delete only if value still holds old version", use **atomic compare-and-delete** (Lua/Redis Function or verified equivalent) in Redis, scoping version checks consistently. Across shards, conditions must obey slot/atomicity constraints.

### 17.2. Never write a Lua script scanning the entire keyspace

Redis scripts run atomically without interleaving commands while executing. Putting a multi-million-key scan/delete loop inside Lua **stalls Redis for a long time**, causing the exact outage we want to avoid. Restrict scripts to **checking and deleting one key or a tiny same-slot group**, never replacing paced SCANs with giant `EVAL`s.

### 17.3. Retire namespaces before cleanup

A safer sequence:

~~~text
Phase 1: Deploy readers/writers on namespace v3.
Phase 2: Verify zero writers still produce v2.
Phase 3: Let v2 expire via TTL or clean up v2 within rate budgets.
Phase 4: Verify v2 drops as expected; clean metadata per procedure.
~~~

While old-version writers still run, plan rolling deploys/canaries carefully; never start purging v2 merely because one new instance booted.

## 18. Exact invalidation differs from bulk deletion

A transaction modifying course 735:

~~~text
DB COMMIT course v43
  -> invalidate course-public:v3:t17:vi:id735
  -> invalidate dependent category pages/counts if needed
  -> fan out to Caffeine L1
~~~

This is **dependency invalidation**. Even when touching multiple keys, targets are identified by business mutation — not "scan Redis and wipe anything matching an arbitrary pattern."

### 18.1. Stale fills after invalidation

~~~text
T0 Loader A reads replica version 41.
T1 Writer COMMITs primary version 42.
T2 Invalidation deletes old Redis key.
T3 Cleanup job also UNLINKs some keys.
T4 Loader A finishes, SET Redis version 41 EX 120.
~~~

No number of deletions guarantees accuracy if slow loaders can **write stale values back** afterward. You need `sourceVersion`, generation/fencing, or sufficiently fresh read sources at publish time. `SET EX` sets TTL atomically, **not** proof that version 41 is still valid.

### 18.2. Caffeine L1 retains independent copies

Deleting Redis L2 does not make API B's Caffeine L1 miss immediately. You need local invalidation fan-out, short TTLs, reconnect resync, or version checks per freshness SLOs. A single Redis cleanup is never an instant access-revocation mechanism.

### 18.3. Query/page/collection caches are easy to miss

If course 735 moves categories:

~~~text
course-public:735
category-page:old-category:*
category-page:new-category:*
category-count:old/new
search-results:filters-involving-course
~~~

Scanning all `category-page:*` can be an overly broad hammer. Use group generations or dependency mappings to invalidate exact affected sets, reducing misses and sparing unrelated caches.

## 19. Cache stampedes after wide deletion

Suppose an API serves 10,000 GET/sec with a 95% Redis hit ratio, leaving roughly **500 source reads/s** in a simple model. A cleanup wiping 50% of the hot working set can spike misses into thousands of source requests/s.

~~~text
Before: R = 10,000/s, hit = 95% -> source ≈ 500/s
After purge: hit temporarily drops to 50% -> source ≈ 5,000/s

=> Source load can jump 10× under these assumptions.
~~~

Numbers are illustrative; reality also involves Caffeine L1, coalescing, negative caching, TTLs, traffic skew, and failures. The takeaway stands: **cleanups must be budgeted against source capacity**, not Redis CPU alone.

### 19.1. Cushioning load after deletion

- Delete strictly invalid namespaces/keys.
- Retire caches via **generations**, letting old keys expire naturally where possible.
- Run cleanups off-peak and **ramp** gradually.
- Prewarm hot keys from sufficiently fresh sources before/after cutover per plan.
- Use per-instance Caffeine single-flight and shared hot-key coordination where truly needed.
- Cap DB concurrency/access via bulkheads, bounded queues, and deadlines.
- Use SWR/stale-if-error **only** where business contracts allow stale reads; never return stale permissions.

### 19.2. "100% purged" is not always the right goal

If Redis holds retired v2 keys while new readers read only v3, letting v2 expire naturally can be **far safer** than a load-inducing purge. With versioned namespaces, v2 keys sit outside the request path so their impact is purely memory, not freshness. Weigh memory headroom and TTLs before running cleanup.

## 20. When are FLUSHDB or FLUSHALL ever appropriate?

`FLUSHDB` deletes all keys in the selected database; `FLUSHALL` reaches broader across all databases on the Redis instance per semantics/version. These are **extreme-blast-radius** operations, never meant to clear a single namespace or tenant.

Asynchronous variants like `FLUSHDB ASYNC`/`FLUSHALL ASYNC` move memory freeing to background threads, yet keys still vanish immediately across scope and **cache misses still hit**. "ASYNC" does not make them safe.

### 20.1. Acceptable cases

A **completely isolated Redis instance** dedicated solely to testing, with a rebuild plan and explicit authorization. In multi-service/multi-tenant production, never use these commands to fix a localized cache issue.

### 20.2. Operational permission safeguards

Isolate admin service accounts, restrict dangerous commands, enforce audits, and require approvals. Keep `FLUSHALL`/`FLUSHDB` and broad delete scripts behind mandatory sign-off. Never put a dashboard button wired directly to those commands just for quick "cache clearing".

## 21. Cleanup metrics and stop conditions

A cleanup job needs dashboards spanning **the job, Redis, and apps/sources** simultaneously:

| Logical Metric | What It Watches | How to Use |
| --- | --- | --- |
| `cache_cleanup_scan_calls_total` | `SCAN` commands issued | Spot overly aggressive scanning |
| `cache_cleanup_candidates_total` | Keys returned in scan results | May include duplicates |
| `cache_cleanup_out_of_scope_total` | Keys failing allowlist | Catch pattern bugs immediately |
| `cache_cleanup_unlink_affected_total` | Keys actually detached per reply | Not identical to initial unique keys |
| `cache_cleanup_rate_keys_per_second` | Deletion rate | Compare against approved budget |
| `cache_cleanup_errors_total` | Timeouts, rejections, CROSSSLOT, permissions | Halt when threshold breached |
| `redis_command_latency_seconds` | p95/p99 of SCAN/UNLINK/GET | Impact on live traffic |
| `redis_cpu_utilization` | Per-shard CPU | Detect resource strain |
| `redis_used_memory_bytes` | Memory and fragmentation | Measure cleanup effect |
| `redis_lazyfree_pending_objects` | Background reclaim backlog if exposed by Redis | Avoid enqueueing faster than freeing |
| `redis_evicted_keys_total` | Maxmemory evictions | Separate cleanup from eviction |
| `cache_hit_ratio` | L1/L2 by cache name | Watch working-set impact |
| `db_source_reads_total` | DB QPS, connection pool wait | Detect miss storms |
| `api_request_duration_seconds` | p95/p99 and errors | User-impact stop condition |
| `invalidation_lag_seconds` | Post-DB-commit freshness | Never sacrifice correctness |

Metric names are illustrative; verify which metrics Redis/exporters/Micrometer actually expose and instrument gaps. Never put full cache keys, user IDs, or raw tokens into labels due to cardinality and exposure risks.

### 21.1. Example stop conditions

~~~text
STOP if:
  - API p99 breaches SLO in defined observation window
  - DB pool waits/timeouts or QPS exceed approved budget
  - Redis GET p99 climbs past limit
  - Redis lazy-free pending backlog grows uncontrollably
  - Out-of-scope keys > 0
  - Redis topology enters unplanned failover/resharding
  - Any security/authorization or corrupt-data alert fires
  - Job deadline expires or operator flips kill switch
~~~

Never hardcode generic thresholds across all projects; calibrate baselines, SLOs, and bounds from real data. Stop conditions belong in **executable code**, not merely ticket notes.

### 21.2. What does a kill switch mean?

A kill switch stops **sending further** `SCAN`/`UNLINK` commands. It does not "undo" commands already executed by Redis, halt already-queued background freeing, or restore deleted cache values. To recover, use **prewarming/refills from sufficiently fresh sources**, never rolling back by injecting unversioned old bytes.

## 22. Test matrix

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| Read-only dry-run | Job lacks execution approval | Zero DEL/UNLINK sent |
| Exact scope | Only `demo:course:v2:t17:*` | Touches zero tenant-18 or unrelated namespace keys |
| User glob input | Input contains `*`/`?` | Rejected/escaped; scope never widens |
| SCAN empty batch | Cursor stays non-zero | Job continues without stopping early |
| SCAN duplicates | Same key appears twice | Counts clarified; races handled per policy |
| SCAN >COUNT | Batch exceeds hint | Client chunks boundedly without OOM |
| Writer creates keys mid-scan | Active namespace writers | Never claims 100% clean after one pass |
| Writer updates key post-scan | Job saw older key | Never deletes fresh value out of contract |
| Redis timeout on UNLINK | Reply lost | Never retries blindly deleting recreated keys |
| Large Redis collection | Key with thousands of elements | Compare DEL vs. UNLINK impact and lazy-free backlog |
| Multi-shard Redis Cluster | Keys spread across slots | Scans each primary properly with per-node cursors |
| Redis Cluster reshard | Slot owner moves mid-job | Detects topology shift, halts/reconciles |
| Cross-slot multi-key UNLINK | Two keys in different slots | Never relies on invalid command |
| Oversized pipeline | 10,000 commands in one batch | Job caps batch size/bytes and latency |
| High Redis load | GET p99 rises mid-scan | Abort/rate-limit engages |
| DB hot-key burst | Deleting hot key under high GETs | Single-flight/bulkheads shield source |
| Stale Caffeine L1 | Redis key UNLINKed | Never assumes all instances invalidated automatically |
| Stale source version | Slow replica loader writes back | Version/generation guard blocks it |
| Negative cache | Missing key or source timeout | Timeout never cached as NOT_FOUND |
| Namespace v2 retired | Readers fully moved to v3 | Zero v2 writers; TTL cleanup succeeds |
| Restricted ACL | Standard app calls FLUSHALL | Rejected per permissions/config |
| Kill switch | Operator triggers mid-pass | Zero further delete commands sent |
| Spring Cache clear | `allEntries=true` on large cache | Actual writer strategy verified and guarded |

### 22.1. Barrier-based race test

~~~text
T0: Redis holds course:v2:735 = v41.
T1: Cleanup SCAN sees key; pauses before UNLINK.
T2: Writer writes course:v2:735 = v42 with TTL.
T3: Release cleanup to proceed.
T4: GET course:v2:735.

ASSERT:
  - If namespace active, cleanup must not unconditionally delete v42.
  - If namespace retired, legacy writers must be blocked from cutover.
  - Job logs status accurately without claiming an exact snapshot.
~~~

Run such tests against real integrated Redis when proving CAS/script correctness. Simple `SCAN` mocks miss topology changes or commands that succeeded before reply loss.

## 23. Case Study Exercise

An online learning platform runs:

- **Redis Cluster with 4 primaries**, holding roughly **8 million keys**.
- 8 Spring Boot instances, each with Caffeine L1.
- API serves **10,000 GET/s**; normal Redis hit ratio is 95%.
- PostgreSQL primary plus one read replica; replica lags up to 2 seconds occasionally.
- Legacy namespace `course-public:v2:tenant=17:*` holds ~2 million keys, with TTLs ranging from 30 minutes to **no expiry** due to an old bug.
- New release uses `course-public:v3:tenant=17:*`.
- A few old JVMs can still create v2 keys while rolling deployment finishes.

The team proposes:

1. Running `KEYS course-public:v2:*` on one Redis node.
2. Pulling the full list into the admin app's RAM.
3. Sending `DEL` or `UNLINK` for all keys at once.
4. Raising COUNT to 100,000 if Redis slows down to scan faster.
5. Treating the job as done once any `SCAN` returns an **empty batch**.
6. Using `@CacheEvict(allEntries=true)` as an alternative without checking the cache writer.

**Questions:**

1. Why can `KEYS` and deleting millions of keys impact API p99 even though only cache is touched?
2. Is one `SCAN` on a single Redis Cluster primary enough to inspect all 8 million keys?
3. Is `COUNT 100,000` a hard upper limit on keys returned per response?
4. Why wait until all legacy writers stop writing v2 before running cleanup?
5. If the goal is merely stopping **v2 reads**, what alternative exists instead of an immediate purge?
6. How do DEL and UNLINK differ? Does UNLINK keep keys readable while memory frees?
7. At 10,000 GET/s, when hit ratio temporarily drops from 95% to 50%, how does source QPS change in the simplified model?
8. Design dry-run/canary/rate-limit/abort/kill-switch controls for tenant 17's namespace.
9. How do you lower the risk of a loader from a lagging replica writing stale values after keys are deleted?
10. Name at least six metrics and five test cases used to decide whether to run cleanup.

### 23.1. Suggested Solutions

**1.** `KEYS` scans O(N) in one command with potentially huge replies; wiping the working set triggers miss storms pushing QPS/latency onto DB. Redis and the source can strain together.

**2.** No. `SCAN` iterates a single node; you need topology-aware scanning across each primary/shard, with tracking and reconciliation across resharding/failovers.

**3.** No. COUNT is a hint; replies can contain fewer, more, or zero keys before cursor reaches 0. Iteration ends only when cursor = 0.

**4.** While v2 writers remain active, scanning and deleting can delete fresh data, miss newly created keys, and loop endlessly. Retire the namespace first, verifying rollout and rolling-deploy compatibility.

**5.** Move all readers and writers to v3, letting TTL-equipped v2 keys expire naturally; for `TTL=-1` keys, consider a bounded **post-cutover** cleanup or approved expiry updates.

**6.** DEL can reclaim memory synchronously and stall; UNLINK detaches keys immediately and frees heavy structures in the background. UNLINK does not keep keys readable once executed.

**7.** Before: `10,000×(1−0.95)=500 source reads/s`. After: `10,000×(1−0.50)=5,000 source reads/s`. Load can jump ~10× absent L1/coalescing/other budgets.

**8.** Pick exact pattern `course-public:v2:tenant=17:*`, enforce audit/approval, run sampling dry-run for stats, execute tiny canary, rate-limit SCAN + UNLINK per node and cluster-wide, watch Redis p99/CPU/lazy-free backlog and DB QPS, halt on breached thresholds, and never buffer all keys in RAM.

**9.** Enforce `sourceVersion`/commit watermarks, primary/verified-replica reads, and generation/fencing at publish time. `SCAN`/`UNLINK` do not stop stale fills, and Redis DEL does not clear Caffeine L1.

**10.** Measure Redis GET p99, cleanup ops/s, memory/lazy-free pending, per-shard key counts/bytes, L1/L2 hit/miss, DB QPS/pool wait, API p95/p99, invalidation lag, stale fills rejected, out-of-scope counts. Test dry-run, scope enforcement, SCAN duplicates/empty batches, concurrent writes, multi-shard/reshard Cluster, Redis timeouts, kill switches, source miss storms, and Spring Cache clear strategies.

## 24. Operational Checklist Before Scanning or Bulk Deletion

~~~text
Have we asked why deletion is needed instead of exact eviction/TTL/generations?
Is the Redis key pattern verified against real physical keys?
Does scope explicitly include cache name, tenant, region, schema version, and delimiters?
Is the pattern built from allowlists rather than raw user input?
Is dry-run default and separate approval required for execution?
Have target key counts, bytes, and hotness been measured or estimated?
Have old-namespace readers/writers stopped writing before cleanup?
In Redis Cluster, is topology known and each primary scanned individually?
Is there a separate cursor per node and handling for resharding/failover?
Is SCAN COUNT treated as a hint, not a strict batch limit?
Does the job handle empty batches, duplicates, and mutating keyspaces?
Is client RAM bounded, never collecting all keys in a List?
Do SCAN calls/s and UNLINK/DEL keys/s share a cluster-wide budget?
Are batches/pipelines capped and CROSSSLOT checked for multi-key ops?
When picking UNLINK, are background reclaim and lazy-free backlogs understood?
Are deadlines, abort thresholds, and a real kill switch implemented in code?
Are plan ID, scope, operator, timestamps, outcomes, and errors logged/audited?
Does the DB source have headroom for purge-induced misses?
Does Caffeine L1 have TTL/invalidation so stale data isn't held past SLO?
Can old loaders SET after UNLINK/invalidation?
Do sourceVersion/generation and read sources prevent stale fills?
Are negative caches/permissions handled under dedicated policies?
Has @CacheEvict(allEntries=true) had its RedisCacheWriter batch strategy verified?
Are Redis CPU/p99, DB QPS, hit ratios, memory, and app errors monitored?
Are canary, pause/ramp, prewarm, and safe stop/restart procedures ready?
Have glob scoping, empty batches, duplicates, cluster, races, and timeouts been tested?
Post-cleanup, does reconciliation recognize SCAN is not a snapshot?
Are FLUSHDB/FLUSHALL excluded from normal namespace deletion paths?
~~~

**Takeaway:** On production Redis, **never make `KEYS` and mass deletion a default strategy**. `SCAN` breaks traversal into steps yet **is not a snapshot, COUNT is not a hard cap, and full passes still cost resources**. `UNLINK` avoids inline memory-freeing stalls yet **still deletes keys immediately and drives cache misses**. Safe operations require **tight scope, dry-run, canaries, rate limits, monitoring, and kill switches**; better yet, prefer **TTL, exact-key invalidation, or namespaces/generations** whenever they meet the goal. Never trade latency, correctness, multi-tenant safety, and source stability just to finish a cleanup quickly.
