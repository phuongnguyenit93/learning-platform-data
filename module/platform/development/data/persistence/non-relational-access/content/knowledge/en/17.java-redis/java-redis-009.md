# Reading Multiple Keys, Cursor Scanning with SCAN, and Avoiding Blocking Scans

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — explores how Java applications read and write NoSQL systems across document, key-value, wide-column, and graph models—from MongoDB and Redis to Cassandra and Neo4j—covering drivers, consistency, scalability, and error handling.  
> **Chapter:** Java and Redis. This lesson focuses on **reading multiple Redis keys**, choosing among `GET`/`MGET`/pipelining, **keyspace traversal using `SCAN` cursors**, and protecting Redis latency by avoiding `KEYS` or massive collection scans on hot paths.

An admin dashboard asks to “list all active sessions for tenant A”. The seemingly quick approach in Java calls `KEYS session:tenant-a:*` followed by `GET` per key. In a test environment with a few hundred keys, the API runs smoothly. Once Redis holds tens of millions of keys, `KEYS` occupies server execution resources for a long duration, spiking latency for other requests. Issuing a separate `GET` round trip per key amplifies total latency even further.

The solution is **not merely** swapping `KEYS` for `SCAN`: you must distinguish **already knowing the key list** from **having to discover keys**, batched value reads, cursor semantics, keys expiring or mutating mid-scan, Redis Cluster topology, memory limits, deadlines, and termination criteria. Often the best answer over `SCAN` is **never scanning Redis inside an API request**, instead maintaining a dedicated business index.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish `GET`, `MGET`, pipelining, and `SCAN`: **reading known keys** differs from **discovering unknown keys**.
2. Explain why `KEYS pattern`, `HGETALL`, `SMEMBERS`, huge return sets, or excessive `SCAN COUNT` values cause latency disruptions.
3. Implement Java code using Lettuce or Spring Data Redis to read multiple values, batch operations, and iterate `SCAN` cursors to completion.
4. Understand `MATCH`, `COUNT`, and `TYPE`; why a single `SCAN` call can return **0 keys** while its cursor is unfinished, or return duplicate keys.
5. Handle expired, modified, deleted, or newly created keys mid-scan, lack of consistent snapshots, retries, and duplicate side-effect risks.
6. Distinguish `SCAN` on a single Redis server from **covering every primary/shard** in Redis Cluster.
7. Design rate limits, concurrency caps, timeouts, backpressure, metrics, and stateful stop/resume handling.
8. Choose ID-list lookups, Set/Sorted Set indexes, authoritative databases, or background jobs when `SCAN` does not fit the API contract.

## 2. The Right Mental Model: “Reading Multiple Keys” Splits Into Two Problems

### 2.1. Case A: The Keys to Read Are Already Known

For example, an API receives three authorized cart IDs:

```text
cart:tenant-a:41
cart:tenant-a:42
cart:tenant-a:43
```

The application simply needs their values. This is a **multi-key read**, so evaluate:

- Individual `GET`s if counts are tiny and latency is non-critical.
- `MGET` when all keys are Redis Strings and topology supports multi-key reads.
- Pipelining/async batching when sending multiple independent commands, handling mixed data types, or when the cluster driver splits by slot.

**Never call `SCAN` just to look up three known keys.** Keyspace discovery is a separate workload whose total cost scales with the number of keys in Redis.

### 2.2. Case B: Matching Keys Are Unknown

For example, “list every key starting with `session:tenant-a:`”. Without an index of session IDs in the authoritative store, the app must discover keys. `SCAN` provides incremental traversal, yet:

- It still inspects the entire keyspace (or a substantial portion) of the node over a full pass.
- `MATCH` is pattern filtering over visited keys, **not** an index jumping straight to matching prefixes.
- It gives no snapshot: keys added, expired, or deleted mid-scan have limited guarantees.
- It provides no stable business pagination by `createdAt` or user.

Hence `SCAN` generally fits **operations, migrations, approximate stats, and controlled batch cleanups**, rather than an API promising “find newest sessions within 50 ms”.

### 2.3. Quick Reference Matrix

| Need | Candidate Tool | Why |
| --- | --- | --- |
| Read one String key | `GET` | Single deterministic lookup |
| Read 20 known String keys | `MGET` or async batch | Cuts round trips; check slot/size |
| Read 20 known Hash keys | Pipeline multiple `HGET`/`HMGET`s | `MGET` cannot read Hashes |
| Find all keys in a namespace | `SCAN MATCH` across required node/shards | Avoids single-command full blocking `KEYS` |
| Iterate fields of a huge Hash | `HSCAN` | Avoids fetching entire Hash at once |
| Iterate elements of a large Set | `SSCAN` | Incremental traversal |
| Iterate member-score pairs of a large Sorted Set | `ZSCAN` | Incremental traversal; does not guarantee score order |
| List 20 most recent sessions by timestamp | Sorted Set or indexed authoritative store | `SCAN` never sorts by business time |
| Delete keys by namespace | Bounded `SCAN` + deletion job, or better yet, TTL design | Controlled scope and load |
| Scan across Redis Cluster | Per-primary/shard plan | No single global cursor by default |

## 3. Redis Execution Characteristics: One Heavy Command Stalls Small Ones

Redis executes keyspace command logic primarily sequentially on its main event loop; newer versions may offload network I/O or background tasks to threads. That still never makes `KEYS *` free of latency impact.

Consider:

```redis
KEYS session:tenant-a:*
```

`KEYS` scans the keyspace and builds a single response containing all matches. On large datasets, one call can:

- Occupy server CPU time and delay all other commands.
- Produce a massive output buffer over the network and client allocations.
- Spike p95/p99 latency for unrelated requests sharing that instance/shard.
- Trigger Java heap pressure allocating a giant `List<String>`.
- Trigger client timeouts even though the server performed heavy work.

**Reference complexity:** `KEYS` is O(N) in a single blocking call over N keys. `SCAN` spreads that cost across many calls—typically O(1) amortized per call with small COUNT—yet **a complete pass remains O(N)**. `SCAN` is not a prefix index lookup; it simply reduces the blocking spike of a single scan.

### 3.1. Solve via Data Modeling, Not Just Command Choice

If an API routinely needs “all sessions for a tenant”:

- Maintain IDs in a **Set** or **Sorted Set** synchronized with session creation.
- Query MongoDB/Cassandra using matching access patterns when structured filtering/pagination is needed.
- For TTL-backed caches, tolerate stale index entries and verify via `EXISTS`/`GET` while pruning expired members.
- For approximate counts, inspect `DBSIZE`/`INFO`/metrics where allowed instead of scanning every key to count.

The Redis keyspace is not a general secondary query engine indexed on arbitrary business attributes.

## 4. Designing Key Namespaces Before Reading Multiple Keys

Example:

```text
app:session:tenant-a:session-001
app:session:tenant-a:session-002
app:cart:tenant-a:cart-041
app:cache:tenant-b:product-019
```

A clean namespace captures:

1. Data type and role: `session`, `cache`, `cart`.
2. Tenant or authorization boundary: `tenant-a`.
3. Stable business ID, without relying on implicit ordering.
4. TTL policy and schema version where needed.
5. Encoding/escaping rules so special characters cannot collide keys.
6. Redis Cluster requirements when multi-key ops require same-slot placement.

**Security note:** `MATCH app:session:tenant-a:*` is merely a key-name filter, **not an authorization check**. The backend must derive the tenant from an authenticated identity; never let users pass `*` or `tenant-b` patterns directly. Redis ACLs should also restrict commands and key patterns per service.

### 4.1. Glob Patterns Are Not SQL LIKE

`SCAN MATCH pattern` uses Redis glob syntax (`*`, `?`, `[...]`), not regex or SQL escaping. Splicing unvalidated user input directly into a pattern lets special characters in a tenant ID widen the scan scope unexpectedly.

Validate identifiers against an allowlist or encode them safely, and double-check exact key prefixes after receiving keys—remembering **client-side checks are only defense-in-depth**, never a substitute for server authorization.

## 5. Reading Known Keys: GET, MGET, and Null

### 5.1. Individual GET per Key

```redis
GET app:cart:tenant-a:cart-041
GET app:cart:tenant-a:cart-042
GET app:cart:tenant-a:cart-043
```

For String keys/values, each `GET` is cheap, yet three sequential sync calls incur **three round trips**. At thousands of keys, network RTT and thread waiting dominate server execution time.

### 5.2. MGET Returns Values in Exact Input Key Order

```redis
MGET app:cart:tenant-a:cart-041 app:cart:tenant-a:cart-042 app:cart:tenant-a:cart-043
```

The result contains **one slot matching each input key position**. Missing keys yield nil/null at their index. `MGET` applies to **Redis String values**; keys holding other types may yield nil depending on command semantics, so **null does not prove the key never existed**.

Java Lettuce example:

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

RedisCommands<String, String> redis = connection.sync();

String[] keys = {
    "app:cart:tenant-a:cart-041",
    "app:cart:tenant-a:cart-042",
    "app:cart:tenant-a:cart-043"
};

List<KeyValue<String, String>> result = redis.mget(keys);

for (KeyValue<String, String> item : result) {
    if (item.hasValue()) {
        handleCartJson(item.getKey(), item.getValue());
    } else {
        recordCacheMiss(item.getKey());
    }
}
```

`connection` is a lifecycle-managed `StatefulRedisConnection<String,String>`. `handleCartJson` and `recordCacheMiss` are application helpers, not Lettuce APIs. If values are stored as Redis Hashes, use `HGET`/`HMGET` instead of `MGET`.

### 5.3. MGET Cuts Round Trips Without Changing Consistency Rules

A single `MGET` executes as one Redis command on an appropriate server, yet:

- Does not guarantee writes survived failovers lacking adequate persistence/replication.
- If Java splits across **multiple MGET batches**, data can change between batches.
- If a cluster client splits MGET across **multiple nodes**, there is no cross-shard atomic snapshot.
- Never stuff 100,000 large keys into a single MGET: response sizes, server execution time, and Java heap can explode.
- Never use MGET to fetch keys the caller lacks authorization for, even within the same prefix.

### 5.4. Redis Cluster and MGET

Redis Cluster partitions keys across **hash slots**. Server-side multi-key commands normally require keys in the same slot or return `CROSSSLOT`. Some cluster-aware drivers **split MGET by slot and recombine results**, which executes as multiple non-atomic commands rather than a cross-node atomic read.

Do not make one blanket assumption across every driver. Verify your Lettuce version, `standalone` vs `cluster` connection type, and actual multi-key semantics.

```text
cart:{tenant-a}:041
cart:{tenant-a}:042
cart:{tenant-a}:043
```

Hash tag `{tenant-a}` forces keys into one slot in Redis Cluster, aiding multi-key atomic commands, yet **never cram an entire giant tenant into one slot** if it creates a hotspot and skews load. For read-only batches needing no atomicity, slot-aware driver batching is often better than forcing co-location.

## 6. Reading Multiple Non-String Keys via Pipelining or Async Batching

When Redis stores Hashes:

```redis
HGET app:user:tenant-a:u-01 displayName
HGET app:user:tenant-a:u-02 displayName
HGET app:user:tenant-a:u-03 displayName
```

`MGET` does not apply because the keys are Hashes. Java can **dispatch multiple async requests before awaiting results**, avoiding sequential waits.

```java
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

RedisAsyncCommands<String, String> async = connection.async();

List<String> keys = List.of(
    "app:user:tenant-a:u-01",
    "app:user:tenant-a:u-02",
    "app:user:tenant-a:u-03"
);

List<RedisFuture<String>> futures = new ArrayList<>();

// Dispatch commands first without awaiting each call.
for (String key : keys) {
    futures.add(async.hget(key, "displayName"));
}

// Then collect replies aligned to each key.
for (int i = 0; i < futures.size(); i++) {
    String value = futures.get(i).get(2, TimeUnit.SECONDS);
    processDisplayName(keys.get(i), value);
}
```

This assumes `connection` is open, `processDisplayName` is a helper, and values are reasonably small. This is **async batching/pipelining**: commands dispatch upfront, yet still execute as separate commands on Redis.

**Pipelining is not a transaction:**

- No guarantee all commands succeed or fail together.
- Other clients' commands can interleave between them.
- Some replies may succeed while others error/time out.
- Connections and buffers can saturate if millions of commands enqueue unboundedly.
- Keys in Redis Cluster may route to different nodes with no global ordering across nodes.

When `MULTI/EXEC`, `WATCH`, or Lua is needed for atomic updates on a server/slot, that is a **separate transactional problem**; never conflate it with round-trip optimization.

### 6.1. Bounding Batches and In-Flight Requests

An illustrative set of bounds:

```text
keysPerBatch        = 100
maxInFlightBatches  = 4
maxPerKeyValueBytes = per data contract
requestDeadline     = 1_500 ms
retryBudget         = bounded + jitter
```

These numbers are **illustrative only**. Benchmark p95/p99, MTU/network, Redis CPU, key/value sizes, pool wait, Java GC, and topology. `MGET` of 100 tiny keys works great, whereas `MGET` of 100 multi-MB values can overwhelm memory and network.

## 7. KEYS vs SCAN: How Work Is Distributed

`KEYS` returns all matching keys in **one command**, whereas `SCAN` iterates incrementally with a cursor.

```redis
# Use only for controlled checks on known-small datasets.
KEYS app:session:tenant-a:*

# Prefer incremental traversal when keyspace discovery is truly necessary.
SCAN 0 MATCH app:session:tenant-a:* COUNT 100
```

Comparison:

| Criterion | KEYS | SCAN |
| --- | --- | --- |
| Result delivery | Single response with all matching keys | Multiple responses via cursor |
| Total cost of full pass | O(N) over keyspace | O(N) over a complete pass |
| Single-call cost | Potentially massive on big keyspaces | Typically small with moderate COUNT, though not strictly capped |
| Stability | Inspects keyspace at execution instant on node | **Not** a snapshot across calls |
| Duplicate keys across calls | One KEYS call does not emit the same key twice | Duplicates can occur across iterations |
| Concurrent key mutations | Single point-in-time view | Limited guarantees for keys added/deleted/expired mid-scan |
| Safe for production hot paths | Usually no | Still requires caution; heavy concurrent scans add load |
| Safe for bounded admin tasks | Only when dataset is proven tiny | Yes, with rate limits, observability, and recovery |

Never describe `SCAN` as “O(1) overall” or “zero impact on Redis”. It still consumes CPU, traverses keyspace structures, serializes network replies, and adds load—especially when multiple clients scan concurrently.

### 7.1. How Is the SCAN Cursor Used?

```redis
SCAN 0 MATCH app:session:tenant-a:* COUNT 100
```

Redis returns two parts: **the next cursor** and **an array of keys**.

Simulated trace:

```text
Request: SCAN 0 MATCH app:session:tenant-a:* COUNT 100
Reply:   cursor="73", keys=["app:session:tenant-a:s01", "..."]

Request: SCAN 73 MATCH app:session:tenant-a:* COUNT 100
Reply:   cursor="14", keys=[]

Request: SCAN 14 MATCH app:session:tenant-a:* COUNT 100
Reply:   cursor="0", keys=["app:session:tenant-a:s19"]
```

**Only when the server returns cursor `"0"` has the traversal finished.** An empty `keys=[]` reply is **not** a stop condition. `COUNT 100` does not guarantee 100 keys returned; it is a *work hint*, and `MATCH` can filter out every key visited in that step.

### 7.2. SCAN Is Not Database OFFSET/LIMIT

Cursor `73` does not mean “page 73” and cannot be synthesized from page numbers. Never do:

```text
page=1 -> SCAN 0
page=2 -> SCAN 100
page=3 -> SCAN 200
```

That is completely wrong. The cursor must come verbatim from the **previous SCAN reply** and be passed unchanged to the next call. It is opaque internal traversal state—not a business ID, sort index, or snapshot pagination token.

## 8. COUNT, MATCH, and TYPE: Three Common Options

### 8.1. COUNT Is a Work-Unit Hint

```redis
SCAN 0 COUNT 20
SCAN 0 COUNT 200
SCAN 0 COUNT 2000
```

Larger COUNT reduces total round trips in some workloads, yet increases per-call work/response size and latency impact. Smaller COUNT reduces single-call spikes at the expense of more calls and network overhead. Choose via **realistic load benchmarks**—no universal number fits every cluster.

Compact encodings for small Sets/Hashes/ZSets can cause `SSCAN`/`HSCAN`/`ZSCAN` to return all elements in a single call regardless of COUNT. Thus COUNT is **never a hard cap on returned items or CPU**.

### 8.2. MATCH Filters Patterns Without Avoiding Full Keyspace Cost

```redis
SCAN 0 MATCH app:session:tenant-a:* COUNT 200
```

MATCH returns only keys matching the glob pattern. Redis still walks keyspace buckets to evaluate candidates. If the matching namespace holds just 0.01% of all keys, a scan pass remains expensive and returns many empty pages.

Do not implement API queries like “find 20 orders by status” by embedding status in key names and running `SCAN MATCH` over millions of keys when an explicit index or query-capable database works far better.

### 8.3. TYPE Filters by Redis Data Type

Redis 6+ supports:

```redis
SCAN 0 MATCH app:cache:* TYPE string COUNT 100
```

`TYPE` restricts returned keys to a specific top-level type such as `string`, `hash`, `set`, `zset`, or `stream` (depending on version/config). It **does not** turn SCAN into an index over keys of that type. Keys can expire or change type between `SCAN` and `GET`.

If your driver/version lacks native `SCAN TYPE`, check matching APIs or inspect `TYPE key` in bounded batches—never fire millions of synchronous `TYPE` calls sequentially.

## 9. Guarantees and Limits During a Running SCAN

Redis defines guarantees for a **full iteration** regarding keys present continuously throughout the pass. Practical summary:

- A key **present from start to finish** of a full iteration is generally guaranteed to be returned at least once per SCAN semantics.
- A key **never present at any point** during the iteration will not be returned as a persistent member.
- Keys **added, deleted, expired, or modified mid-scan** may or may not appear under documented limits.
- **Duplicates can occur**, even when following cursors strictly.
- Completion guarantees assume keyspace churn does not perpetually delay convergence; enforce deadlines/budgets and controlled stops.

### 9.1. Never Treat Results as a Point-in-Time Snapshot

```mermaid
sequenceDiagram
    participant A as Java worker
    participant R as Redis
    participant B as Another writer
    A->>R: SCAN 0 MATCH session:*
    R-->>A: cursor=22, key session:A
    B->>R: DEL session:A; SET session:B ...
    A->>R: SCAN 22 MATCH session:*
    R-->>A: cursor=0, key session:C
    Note over A: No snapshot: A was deleted, B may be missed
```

If business logic needs “all sessions existing at **one exact instant**”, `SCAN` cannot provide that guarantee. Use appropriate state models, snapshot/transactional databases, or read models.

### 9.2. SCAN Can Emit Duplicate Keys

For **approximate stats**, duplicates skew counts. For jobs **sending emails or deleting records**, duplicates can cause serious harm. Mitigations:

1. Make effects **idempotent by key/business ID**.
2. For small sets, a client-side `seen` Set can deduplicate, though **holding all keys in JVM memory** defeats streaming and risks OOM.
3. For large sets needing durable deduplication, track operation ledgers or batch checkpoints by business identity in suitable storage.
4. Never mistake “no duplicates observed in dev tests” for a production guarantee.

### 9.3. SCAN and GET Are Not Atomic Together

```text
T1: SCAN returns key session:123
T2: Session expires via TTL or is deleted via DEL
T3: GET session:123 -> nil
```

This is **not a SCAN bug**. Handle nulls/disappeared keys cleanly; a key could also switch from `string` to `hash`, causing `GET` to throw a type error. If read-back requires strict invariants, define authoritative sources and consistency outside two separate commands.

## 10. Java Lettuce: Proper Cursor Scanning and Batched Value Reads

### 10.1. Connections and Client Lifecycle

Lettuce uses `RedisClient` (standalone) or `RedisClusterClient` (cluster); regular connections can be shared per library guidance, yet blocking commands and heavy scan jobs should use **dedicated connections** to avoid stalling hot paths. Never open and close clients per request.

Examples below assume an active `StatefulRedisConnection<String,String>` configured safely with TLS/auth/timeouts. Keys/values use UTF-8 codecs and Strings/JSON.

### 10.2. Terminate SCAN Loops by Cursor, Not Empty Batches

```java
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

RedisCommands<String, String> redis = connection.sync();
ScanArgs args = ScanArgs.Builder
    .matches("app:session:tenant-a:*")
    .limit(100);

ScanCursor cursor = ScanCursor.INITIAL;

do {
    KeyScanCursor<String> page = redis.scan(cursor, args);

    List<String> keys = page.getKeys();
    for (String key : keys) {
        processDiscoveredKey(key); // Handle key only; value not yet read.
    }

    cursor = page; // Must reuse the cursor actually returned by Redis.
} while (!cursor.isFinished());
```

`processDiscoveredKey` is an application helper; it may receive duplicates and must handle them safely. This pattern is an **unbounded full scan** with a COUNT hint; lacking deadlines or rate limits, **never run it inside an HTTP request**. Use it as a building block for bounded workers below.

### 10.3. From SCAN to MGET: Batch Without Collecting All Keys

When **all discovered keys are Redis Strings**, each page can be fetched via `MGET`:

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

RedisCommands<String, String> redis = connection.sync();

ScanCursor cursor = ScanCursor.INITIAL;
ScanArgs args = ScanArgs.Builder
    .matches("app:cache:tenant-a:*")
    .limit(100);

do {
    KeyScanCursor<String> page = redis.scan(cursor, args);
    List<String> keys = page.getKeys();

    if (!keys.isEmpty()) {
        // Discovered page keys are fetched in a bounded MGET batch.
        List<KeyValue<String, String>> values =
            redis.mget(keys.toArray(String[]::new));

        for (KeyValue<String, String> kv : values) {
            if (!kv.hasValue()) {
                // Expired/deleted between SCAN and MGET, or non-String type.
                recordMissingOrNonString(kv.getKey());
                continue;
            }
            consumeCacheEntry(kv.getKey(), kv.getValue());
        }
    }

    cursor = page;
} while (!cursor.isFinished());
```

`consumeCacheEntry` must be **idempotent when needed**, since SCAN can emit duplicate keys. If a single SCAN page returns far more keys than the COUNT hint, never pass a giant array straight into MGET; **chunk `keys` into sub-batches capped by payload budget**. On Redis Cluster, apply slot-compatible multi-key handling; single MGET calls are not guaranteed cross-slot.

### 10.4. Real Workers Need Deadlines and “Partial” States

Worker design:

```text
scanJob:
  scope = "app:cache:tenant-a:*"
  owner = "maintenance-service"
  startedAt = ...
  deadline = ...
  maxScansPerSecond = ...
  maxKeysPerBatch = ...
  maxConcurrentFetches = ...
  cursor = "0"
  status = RUNNING / PARTIAL / COMPLETED / FAILED
```

Algorithm:

```text
while cursor != "0" OR firstRequest:
    check cancel/deadline/resource budget before next scan
    page = SCAN cursor MATCH scope COUNT hint
    save new cursor
    filter/validate namespace + key type
    chunk page keys into small batches, read and process idempotently
    update metrics + checkpoint if job permits
    back off if Redis p99/CPU/pool wait exceeds threshold
    if page cursor == "0": status=COMPLETED
if budget exhausted before cursor=0: status=PARTIAL, never mark completed
```

**Never checkpoint every key assuming resume yields a snapshot.** Saving cursors helps resume long jobs best-effort, yet under keyspace churn, Redis restarts/failovers, slot migrations, or concurrent workers, accept duplicates/misses per contract or restart full reconciliation against the authoritative source.

### 10.5. Never Turn SCAN Into a Business Pagination API

Exposing SCAN cursors to a frontend as “next page of customers” fails because:

- There is no stable business sort order.
- Keys repeat or vanish when data changes.
- Cursors depend on scan scope and cluster topology, not page indices.
- Scanning huge keyspaces violates API latency budgets.
- Key patterns/names can leak tenant structure or sensitive data.

For API pagination ordered by recency, use a domain index (Sorted Set) or an authoritative database with proper filtering, sorting, and cursor semantics.

## 11. HSCAN, SSCAN, ZSCAN: Iterating Inside Large Structures

`SCAN` traverses the **Redis database keyspace**. When you already know a large Hash or Set key, do not call `SCAN` to inspect its contents; use the type-specific scan command.

### 11.1. HSCAN: Iterating Field-Value Pairs in a Hash

```redis
HSCAN app:profile:tenant-a:u-42 0 MATCH preference:* COUNT 100
```

`HSCAN` returns a cursor and Hash field-value pairs. Like SCAN, COUNT is a hint, and duplicates or concurrent edits can occur across pages. `HGETALL` returns everything in one shot, risking high CPU/network/heap spikes on massive Hashes.

Lettuce example:

```java
import io.lettuce.core.MapScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import java.util.Map;

ScanCursor cursor = ScanCursor.INITIAL;
ScanArgs args = ScanArgs.Builder.matches("preference:*").limit(100);

do {
    MapScanCursor<String, String> page =
        redis.hscan("app:profile:tenant-a:u-42", cursor, args);

    for (Map.Entry<String, String> entry :
            page.getMap().entrySet()) {
        processProfileField(entry.getKey(), entry.getValue());
    }
    cursor = page;
} while (!cursor.isFinished());
```

This snippet assumes `redis` is `RedisCommands<String,String>` and `processProfileField` is a helper. Small Hashes may return all fields in one step due to compact internal encodings; COUNT never enforces a hard page limit.

### 11.2. SSCAN: Iterating Members of a Set

```redis
SSCAN app:active-sessions:tenant-a 0 COUNT 100
```

Useful for large Sets, though a consumer scanning a Set does not get a snapshot while workers run `SADD`/`SREM`. To check one member, use `SISMEMBER`; for total count, use `SCARD`; for a small sample, use appropriate Set commands instead of a full scan.

### 11.3. ZSCAN: Iterating Member-Scores, Not Sorted by Score

```redis
ZSCAN app:active-users-by-score:tenant-a 0 COUNT 100
```

`ZSCAN` returns member-score pairs in internal iteration order—**it does not guarantee ascending/descending score order across batches**. To fetch “top 20 highest-scoring users”, use `ZREVRANGE` or the version-appropriate Sorted Set range API—**never `ZSCAN` followed by sorting in Java**.

### 11.4. Command Selection by Structure

| Structure to Traverse | Full Read (Use Carefully) | Incremental Traversal | When Element Is Known |
| --- | --- | --- | --- |
| Keyspace | `KEYS` | `SCAN` | `EXISTS`, `GET`, `TYPE` |
| Hash | `HGETALL` | `HSCAN` | `HGET`, `HMGET` |
| Set | `SMEMBERS` | `SSCAN` | `SISMEMBER`, `SCARD` |
| Sorted Set | Large-range `ZRANGE` | `ZSCAN` | `ZSCORE`, bounded `ZRANGE`/`ZREVRANGE` |
| List | `LRANGE 0 -1` | Indexed `LRANGE` windows (careful on edits) | `LINDEX`/pop/push per workflow |
| Stream | Full-history `XRANGE` | `XREAD`, `XRANGE COUNT` | Entry ID, consumer group per contract |

No single `SCAN` command compensates for poor data-structure modeling. A giant container sits under one key, yet `GET` never applies to Hashes, Sets, Sorted Sets, or Streams.

## 12. Redis Cluster: SCAN Covers Only the Targeted Node

Redis Cluster splits keys across hash slots and primaries. Sending `SCAN` to **a specific node** scans that node's keyspace—**not automatically every primary** in the cluster.

```mermaid
flowchart LR
    A["Java maintenance worker"] --> B["Primary A / slots subset"]
    A --> C["Primary B / slots subset"]
    A --> D["Primary C / slots subset"]
    B --> E["SCAN cursor-A"]
    C --> F["SCAN cursor-B"]
    D --> G["SCAN cursor-C"]
    E --> H["Dedup + bounded processing"]
    F --> H
    G --> H
```

### 12.1. One Cursor per Scan Scope

To scan all keys across a Cluster:

1. Discover all primaries/shards from **verified cluster topology** via the driver/provider.
2. Issue `SCAN` connections/commands to each primary per client semantics.
3. Track a **separate cursor per node**; never reuse a cursor from one node on another.
4. Bound concurrency so all primaries are not scanned with high COUNTs simultaneously.
5. Track topology version, slot migrations, and reconciliation plans when topology shifts.

Some Redis clients/proxies provide cluster-aware `scan` abstractions aggregating across nodes; verify **which nodes it scans, whether it finishes all nodes, and how it handles resharding** instead of assuming identical server SCAN semantics.

### 12.2. Resharding and Failover Complicate Resume

If slots migrate from Primary A to B while two cursors run, keys can appear twice or get skipped. On failover, a cursor from the old node may be invalid on the newly promoted node; resumption behavior depends on client/topology/Redis state.

**Never use cross-cluster SCAN as an authoritative financial audit snapshot.** For exact counts or zero-loss migrations, use authoritative stores, change logs, stable IDs, reconciliation, and explicit cutovers.

### 12.3. When Patterns Constrain Hash Tags

Some Redis versions optimize `SCAN` when `MATCH` fixes a hash tag targeting a single slot. This optimization is version- and pattern-conditional—**never** a promise that every prefix pattern is an indexed lookup or that SCAN spans the cluster automatically. Never rely on unmeasured optimizations in your deployed version.

## 13. Maintaining Set/Sorted Set Indexes Instead of SCAN

Suppose you want to list active sessions for a tenant:

```text
session:tenant-a:s01 = "{...}"
session:tenant-a:s02 = "{...}"

idx:tenant-a:active-sessions = Set("s01", "s02")
```

Design options:

- For unordered ID lists, maintain a **Set** and read with `SSCAN`/`SMEMBERS` depending on size.
- For “most recent sessions”, maintain a **Sorted Set** scored by timestamp and page with `ZREVRANGE`.
- When sessions expire via TTL, indexes retain **stale** IDs; handle missing sessions on read and prune dead entries.
- If uniqueness/consistency between session keys and indexes is required, coordinate via same-slot Lua/`MULTI` where suitable; in Redis Cluster, account for hash slots.
- If missing an entry is unacceptable, keep the authoritative catalog in a durable database and treat Redis as a projection/cache.

Example creating a session with Redis commands:

```redis
SET session:{tenant-a}:s01 "{...}" EX 1800
SADD idx:{tenant-a}:sessions s01
```

These two commands **do not commit together**. A crash between them leaves the index missing or stale. Lua can coordinate same-slot operations, though it still lacks rollback on mid-script runtime errors and requires persistence/failover policies.

### 13.1. Indexes Avoid Full-Redis Scans

If an API needs “the 20 newest sessions within 100 ms”, bounded `ZRANGE`/`ZREVRANGE` on a sorted index is far more defensible than `SCAN MATCH` + sorting in Java. When scoring by timestamp, address duplicate scores, clock skew, cleanup, and identity uniqueness; Sorted Sets follow Redis ordering rules rather than providing a snapshot across concurrent writers.

### 13.2. When SCAN Is Still Appropriate

SCAN remains useful for:

- Finding orphaned keys missed by indexes.
- Periodic keyspace-to-index reconciliation.
- Namespace or schema migrations in Redis.
- Controlled cleanup of legacy keys where TTL or active deletion fell short.
- Approximate operational sampling/stats on large datasets.

Keep such jobs **time-budgeted, least-privilege, rate-limited, and restartable**—outside user request paths.

## 14. Bulk Deletion: SCAN + UNLINK Is Not “Risk-Free Deletion”

Common anti-pattern:

```redis
KEYS session:tenant-a:*
DEL session:tenant-a:s01 session:tenant-a:s02 ...
```

Risks include blocking scans, client RAM exhaustion, deleting the wrong tenant, giant batches, and hard recovery. For approved cleanup jobs, traverse via `SCAN MATCH` in batches, validate each key, and issue bounded `UNLINK`/`DEL` calls.

### 14.1. DEL vs UNLINK

- `DEL` deletes keys and reclaims memory according to standard synchronous semantics; freeing huge values/collections can stall latency.
- `UNLINK` unlinks keys from the keyspace immediately and reclaims memory asynchronously where appropriate, reducing event-loop blocking in many scenarios. It **does not** guarantee instant durable propagation across replicas/backups.
- Both permanently delete data; running against the wrong keys causes real data loss. Restrict permissions and validate scopes strictly.

### 14.2. Checklist for a Maintenance Delete Job

1. Document ownership, tenant, namespace, retention, and approved deletion criteria.
2. Perform a dry run logging counts and redacted key samples.
3. Never accept raw glob patterns directly from API callers.
4. Loop `SCAN` until cursor `0`—never exit on an empty batch.
5. Chunk keys into small batches, validating prefix/type/TTL before deleting if required.
6. Throttle based on Redis CPU, p99, network bandwidth, and replica health.
7. Tolerate already-vanished keys, duplicates, and mid-batch errors; `UNLINK` retries by exact key ID when policy permits.
8. On Cluster, cover every primary and handle topology shifts.
9. Write an audit log with `jobId` and discovered/deleted/error counts; **never** claim it is an exact snapshot of keys existing at one moment.
10. Stop and investigate if metrics/SLOs breach; keep restore procedures ready if the wrong scope was targeted.

Never auto-delete keys simply because one read/SCAN saw them missing from the source if the source has replication lag, active migrations, or uncommitted flights.

## 15. Timeouts, Retries, Consistency, and Read Correctness

### 15.1. Retrying SCAN Can Repeat Keys

If `SCAN cursor=73` returns keys, Java processes some, and the connection drops before checkpointing, retrying repeats those keys. For idempotent actions (TTL checks, deduplicated metrics), that is fine. For “deduct balance per key” or “email every session”, **never** treat raw scans as an exactly-once work queue.

### 15.2. MGET / Pipeline Timeouts Are Not Transactional Aborts

`MGET` is read-only so retries are usually safer than writes, yet subsequent reads **may differ** as keys expire or update. In pipelines containing writes, some commands may already have applied before timeout. Never resend non-idempotent `INCRBY`/`LPUSH`/`XADD` blindly simply because Java missed the response.

### 15.3. TTL, Eviction, and Disappearing Values

`SCAN` can return a key right before it expires, causing `MGET` to receive null. Redis can also evict keys per memory policy. Cache misses do not prove application data corruption; classify them per cache contracts, TTLs, and authoritative sources.

When Redis is the **authoritative store** for critical data, configure persistence (AOF/RDB), replication/failover, backups, and RPO/RTO; neither `SCAN` nor `MGET` provides durability.

### 15.4. What If a Point-in-Time Snapshot Is Truly Required?

No repeated `SCAN` loop produces a consistent snapshot of a live keyspace under writes. Depending on requirements:

- Pick a source store offering transactional/snapshot reads, e.g. MongoDB for documents.
- Query a versioned immutable set ID containing the exact frozen members.
- Use change logs/CDC/snapshots + event replay and reconciliation.
- Accept **eventually consistent** views while explicitly documenting missing/duplicate possibilities and lag windows.

Never pause all writes or run `KEYS` in production unless part of a formally designed, approved maintenance window.

## 16. Spring Data Redis: Reading Multiple Keys and Using Cursors

Lettuce can be used directly or via Spring Data Redis. In Spring, `StringRedisTemplate` suits String keys/values while `RedisTemplate<K,V>` handles custom codecs/serializers.

### 16.1. `multiGet` for Known Keys

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

List<String> keys = List.of(
    "app:cart:tenant-a:cart-041",
    "app:cart:tenant-a:cart-042"
);

List<String> values = stringRedisTemplate
    .opsForValue()
    .multiGet(keys);

if (values != null) {
    for (int i = 0; i < keys.size(); i++) {
        String value = values.get(i);
        if (value != null) {
            consumeCart(keys.get(i), value);
        }
    }
}
```

Null values represent missing keys per operation semantics or provider behavior; never confuse them with valid business-domain null records. Depending on client/cluster setup, multi-key routing may carry slot constraints. For authorization, validate every key rather than trusting raw user inputs.

### 16.2. `scan` via Connection Callback and Closing the Cursor

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.RedisCallback;

String prefix = "app:cache:tenant-a:";

stringRedisTemplate.execute((RedisCallback<Void>) connection -> {
    ScanOptions options = ScanOptions.scanOptions()
        .match(prefix + "*")
        .count(100)
        .build();

    try (Cursor<byte[]> cursor = connection.scan(options)) {
        while (cursor.hasNext()) {
            String key = new String(
                cursor.next(), StandardCharsets.UTF_8
            );
            if (!key.startsWith(prefix)) {
                continue;
            }
            inspectCacheKey(key);
        }
    }
    return null;
});
```

`inspectCacheKey` is a helper; this remains a **full scan** needing production bounds. Always close `Cursor` within its callback lifecycle; never return a cursor outside the callback/transaction context for later use. Key serializers must match decoding assumptions—UTF-8 here matches `StringRedisTemplate`.

**Important Cluster caveat:** `connection.scan(options)` behavior on specific connections/proxies may not automatically scan every primary node. Verify against `RedisClusterConnection`, your provider, and driver version rather than assuming cluster-wide scans.

### 16.3. Never Use `keys(pattern)` as a Shortcut for SCAN

In Spring Data Redis, methods like `keys(pattern)` normally translate directly to Redis `KEYS`. Never call them on production request paths just because the API looks like a harmless collection lookup.

To scan inside Hashes/Sets/Sorted Sets, `opsForHash().scan`, `opsForSet().scan`, and `opsForZSet().scan` work per version; always close cursors and remember semantics stay iterative, never snapshot-consistent.

## 17. Monitoring and Optimizing SCAN/MGET/Pipeline Performance

### 17.1. Metrics to Collect

| Metric | Question | Alert Signal |
| --- | --- | --- |
| `redis_scan_calls_total` | How many iterations did a scan job take? | Spikes sharply when MATCH is sparse |
| `redis_scan_keys_returned` | How many keys did Redis emit? | Does not equal unique keys |
| `redis_scan_duplicate_keys` | How many duplicates did dedup catch? | Cannot count accurately without retaining IDs |
| `redis_scan_empty_pages` | How many empty pages occurred before cursor 0? | Must not exit early |
| `redis_scan_duration_p95/p99` | Are scan passes breaching SLOs? | COUNT too high or too many concurrent scanners |
| `redis_fetch_bytes` | How many bytes did MGET/pipelines pull? | Heap/GC/network pressure |
| `redis_mget_nulls` | How many keys vanished or mismatched type? | TTL/eviction/races or schema drift |
| `redis_connection_wait` | Are clients waiting on the pool? | Scans starving primary traffic |
| `redis_command_latency_p95/p99` | Are user commands degrading? | Throttle, lower COUNT, or change architecture |
| `redis_cpu_used`, `blocked_clients` | What pressure is Redis under? | Blocking commands, slow consumers, overload |
| `redis_slowlog` / latency events | Are commands causing spikes? | `KEYS`, oversized values, or aggressive scans |
| `cluster_coverage` | Which primaries were scanned? | Rebalances/node drops/missed shards |

Never attach raw keys or high-cardinality tenant IDs to metric labels. Track jobs using bounded `jobId`s in controlled logs without exposing payloads, PII, or credentials.

### 17.2. Benchmarking Methodology

1. Build representative datasets: 100k, 1M, 10M keys, or production scale in authorized staging.
2. Vary pattern match rates (0.01%, 10%, 90%), TTL churn, value sizes, and type distributions.
3. Compare COUNT 20/100/500/1000 by scan speed, per-call latency, and p95/p99 impact on background traffic.
4. Measure sequential GET, MGET batches of 20/100/500, and pipelined HGET with bounded in-flight caps.
5. On Cluster, measure per primary and during test resharding/failovers; document topology.
6. Test cancellation, job deadlines, duplicates, missing keys, and rapid keyspace churn.
7. Record throughput, keys/s, bytes/s, Redis CPU, network, memory, pool wait, timeouts, and errors.
8. Tune batch sizes for **overall system health**, not merely fastest background job completion.

### 17.3. Before/After Comparison Table (Illustrative Metrics)

| Approach | Expected Impact | What to Measure to Decide |
| --- | --- | --- |
| `KEYS` + sequential GET | High server spike risk + heavy RTTs | Traffic p99, output bytes, timeouts |
| `SCAN COUNT 100` + sequential GET | Spreads scan cost, yet still many RTTs | Scan calls, RTT, total duration |
| `SCAN COUNT 100` + MGET batch 100 | Cuts value-read RTTs, still scans full keyspace | MGET payload sizes, memory, races |
| `SCAN` + async pipelined HGET | Suits many Hash keys with bounded in-flight caps | p95/p99, callbacks, partial errors |
| Domain Sorted Set + range read | Avoids keyspace scans for ordered queries | Index maintenance cost and stale entries |
| Indexed authoritative DB query | Cleanest query/filter/paging contract | DB latency, projection sync lag, load |

## 18. Testing Semantics and Failure Scenarios

| Scenario | How to Test | What Must Be Proven |
| --- | --- | --- |
| `KEYS` on large keyspace | Staging only under background load | Single command spikes latency; banned from hot paths |
| Complete `SCAN` | Scan quiet keyspace until cursor `0` | Never quits on empty pages; covers keys within contract |
| `SCAN` returning empty pages | Ultra-sparse pattern | Java keeps advancing returned cursor |
| `SCAN` emitting duplicates | Test fixture/injected scenario or simulated handler | Handler triggers zero duplicate side effects |
| Key expires between `SCAN`/`MGET` | Short TTL + delayed fetch | App handles null/missing safely |
| Key changes String to Hash | Scan key then alter type | Job does not crash on WRONGTYPE/null |
| High COUNT | Compare COUNT 20 vs 2000 | Measures not just throughput, but impact on sibling traffic p99 |
| `MGET` with missing keys | Mix existing and absent keys | Preserves index alignment without mis-mapping |
| `MGET` with non-String keys | Mix String and Hash | Understands nil/type semantics without confusing business null |
| Pipeline timeout | Drop replies mid-batch | Never treats batch as atomic; classifies partial failures |
| Concurrent scanners | Increase worker concurrency | Enforces backpressure without retry storms |
| Redis Cluster | Three primaries across slots | SCAN covers all primaries and detects missing shards |
| Resharding mid-scan | Move slots in staging | Handles duplicates/misses and reconciles |
| Restart/failover | Switch primary while cursor runs | Never treats old cursors as exact snapshots |
| `HSCAN` on large Hash | Mutate fields mid-scan | Never assumes Hash snapshot; handler idempotent |
| `ZSCAN` vs sorting | Scan scored Sorted Set | Never assumes ZSCAN emits score order |
| Scan + bulk delete | Dry run and rate limits | Never deletes wrong tenant; audit/runbook verified |
| Pagination API | Mutate keys across “pages” | Confirms SCAN lacks ordering/page guarantees |
| Data integrity | Reconcile with authoritative source | Never uses one SCAN pass as sole financial truth |

### 18.1. Mandatory Test Case: Key Deleted After SCAN

```text
Given:
  session:tenant-a:s1 exists
  scan pattern = session:tenant-a:*
When:
  SCAN returns session:tenant-a:s1
  another thread runs DEL session:tenant-a:s1
  Java runs GET / MGET
Then:
  Java gets null/miss and handles cleanly
  does not recreate deleted session from guessed state
  job neither crashes nor loops forever
```

### 18.2. Mandatory Test Case: Cursor Unfinished Despite Empty Page

```text
Given:
  Redis holds many keys outside tenant-a's namespace
When:
  SCAN cursor=X MATCH session:tenant-a:* COUNT 10
  reply keys=[], nextCursor=Y (Y != 0)
Then:
  Java calls SCAN Y next
  does not mark job COMPLETED
  marks COMPLETED only when cursor actually returns 0
```

### 18.3. SLA Guardrail Testing

Simulate background traffic of 2,000 GET/s (**illustrative**) while running a SCAN job in staging. Increase COUNT and concurrent scanners to measure how background GET p99 degrades. If a setting finishes maintenance twice as fast yet pushes user p99 past SLOs, it is an invalid optimization. Throttle, schedule off-peak, redesign indexes/queries, or isolate workloads where architecture supports it.

## 19. Practical Exercises

**Context:** A Java service stores tenant sessions as Redis Strings with 30-minute TTLs, user profiles as Redis Hashes, and rankings as Sorted Sets. Production runs Redis Cluster; MongoDB holds authoritative orders while Cassandra/Neo4j hold downstream projections.

### Exercise A — Picking Commands by Requirement

For each requirement, pick GET, MGET, pipelining, SCAN, HSCAN, SSCAN, ZSCAN, Sorted Set range, or authoritative DB query; explain trade-offs:

1. Read three sessions with known IDs.
2. Walk 2 million sessions during a namespace migration.
3. Fetch top 20 users by score.
4. Read only `email` from 50 known user Hashes.
5. Iterate `preference:*` fields inside one massive Hash.
6. Count exact orders by status in MongoDB.
7. Clean up expired sessions when Redis already enforces TTLs.

### Exercise B — Java Lettuce

Write a worker using `SCAN MATCH` with COUNT 100, reading String values via MGET batches up to 100 keys, handling vanished keys, duplicates, timeouts, and deadlines. Persist `PARTIAL/COMPLETED` state ensuring `COMPLETED` is set only when the cursor finishes. Propose backpressure when Redis p99 crosses thresholds.

### Exercise C — Cluster Coverage

A Cluster has three primaries A/B/C owning distinct slot ranges. A Java program calls `SCAN` only on A and reports all sessions processed.

- Why is that conclusion wrong?
- Design per-primary cursors and bounded concurrency.
- If resharding happens between scanning A and B, how can results skew?
- Propose reconciliation/idempotency to mitigate missed or duplicate keys.

### Exercise D — Scan and Delete

Design a maintenance job deleting `app:cache:tenant-a:*` with dry-run, ACLs, batching, `UNLINK`, kill switch, progress metrics, and recovery steps. Explain why **`KEYS *` + bulk `DEL` is banned** and why Java prefix checks do not replace Redis permissions.

### Exercise E — Benchmarking

Compare sequential GET, MGET batches of 50/100/500, and SCAN COUNT 50/100/500 on a representative dataset alongside background traffic. Report:

```text
totalKeys
matchingKeys
scanCalls
emptyPages
keysReturned (may include duplicates)
uniqueKeysObserved (if deduplicated, state memory cost)
elapsedTime
redisCommandP95/P99
backgroundTrafficP99
heapUsed / GC
clusterNodesCovered
timeouts / retries
```

**Grading Criteria:** Learners must distinguish **key discovery from value reads**, understand SCAN cursors under live mutations, select structure-specific scan commands, and evaluate **system-wide latency impact** before picking batch sizes or query designs.

## 20. Pre-Production Redis Scanning Checklist

- [ ] Distinguished known-key reads from keyspace discovery; never SCAN when IDs are known.
- [ ] `MGET` restricted to String keys in bounded batches handling nulls/types/TTL.
- [ ] Pipelining used solely to save RTT, **never** mistaken for atomic transactions.
- [ ] `KEYS`/`keys(pattern)` banned from hot request paths on large or unbounded keyspaces.
- [ ] SCAN uses proper MATCH/COUNT, advances returned cursors verbatim, and stops only at 0.
- [ ] Never exits early on empty batches; treats COUNT as a hint rather than a strict page size.
- [ ] Never treats SCAN as a snapshot, prefix index, or ordered business pagination.
- [ ] Handlers tolerate duplicates, expired keys, type changes, and concurrent adds/deletes.
- [ ] Caps concurrent scans, keys/batch, bytes, deadlines, and supports throttling/cancellation.
- [ ] Uses HSCAN/SSCAN/ZSCAN matching target data structures.
- [ ] Uses Sorted Sets, domain indexes, or authoritative sources for top-N and sorted pagination.
- [ ] Redis Cluster coverage verified across every primary/shard along with MGET/Lua slot limits.
- [ ] Resharding/failover handled via PARTIAL status and reconciliation without claiming snapshots.
- [ ] Security: tenant derived from auth, Redis ACLs enforced, patterns validated; logs scrub keys/PII.
- [ ] Bulk deletes use dry runs, bounded batches, `UNLINK`/TTL, audit logs, and kill switches.
- [ ] SCAN kept off low-latency HTTP paths unless rigorously justified and measured.
- [ ] Monitors GET/MGET/SCAN p95/p99, key throughput, memory, empty pages, errors, Redis CPU, and slowlog.
- [ ] Benchmarked against realistic datasets/traffic, including cluster failovers and churn.
- [ ] Distinguishes cache misses/expirations from authoritative durability/consistency errors.
- [ ] Marks jobs COMPLETED strictly when end-of-scan or business completion criteria hold, never based on batch item counts.

**Completion Criteria:** For any multi-key Redis read in Java, you must be able to answer **(1)** whether keys are already known or must be discovered, **(2)** which read command matches each Redis data type, **(3)** why `SCAN` cursors provide neither snapshots nor ordered pagination, **(4)** how to protect sibling request p95/p99 during large scans, and **(5)** how TTL expirations, Cluster resharding, and retries cause missing or duplicate keys. Only when all five have test evidence will your application avoid disruptive scans while keeping data handling accurate within committed bounds.
