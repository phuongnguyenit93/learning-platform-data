# Missing Data Due to TTL, Eviction, Overwrites, or Recovery

## Objectives and Scope

In the **Troubleshooting** chapter, "missing data" is a symptom requiring verification. A key may have expired, been evicted under memory pressure, been deleted or overwritten, or been absent from a restored copy; or the application may simply be reading different key bytes or another node.

This lesson guides evidence-based investigation instead of guessing from a null result. After this lesson, you can:

- Distinguish a non-existent key from an overwritten value, missing fields/members, and masked read errors.
- Inspect TTLs alongside eviction settings and writer history.
- Explain how restarts, failovers, and restores affect data state.
- Choose rebuild/recovery methods that protect newer data and deadlines.
- Design Java access patterns that reduce time-unit bugs, key collisions, and races.

Examples use Redis Open Source 7.2 as the general baseline; `PEXPIRETIME` requires Redis 7 or later. Java examples use Spring Data Redis 3.5 and Java 17. All commands creating/modifying sample data target an isolated test namespace. For managed services or other versions, cross-check actual APIs, policies, and administrative permissions.

## 1. Pinpoint Exactly What Was Lost

A report saying "GET returns null" does not state the cause. First, classify the state:

| Observation | Question to answer |
|---|---|
| GET returns nil/null | Do those exact key bytes exist at the endpoint/database being read? |
| TYPE returns none | Key currently absent at observation time; where is its history? |
| Key exists yet old value is gone | Did a writer, restore, or concurrent update replace it? |
| Hash missing a field | Was the field deleted, key/field serializer mismatched, or wrong schema read? |
| Stream missing old entries | Was there trimming, XDEL, or whole-key replacement? |
| CLI reads it while Java reports miss | Do key bytes, routing, codecs, or exception handling differ? |
| Key seen briefly then gone | Do observations come from the same data version and time? |

An empty String value differs from a non-existent key. A JSON `null` object also differs from Redis nil. Never fold parse errors, timeouts, or permission errors into "cache miss", because doing so manufactures missing-data symptoms inside the application itself.

### 1.1. Four Primary Branches and a Verification Step

```mermaid
flowchart TD
    A[Application reports missing data] --> B[Verify endpoint, role, database, and key bytes]
    B --> C[Inspect TYPE, PTTL, and bounded content]
    C --> D{Evidence over time}
    D --> E[TTL or deadline]
    D --> F[Eviction due to maxmemory]
    D --> G[Writer deleted, overwrote, or renamed key]
    D --> H[Restart, failover, restore]
    E --> I[Reconcile authoritative source and fix root cause]
    F --> I
    G --> I
    H --> I
```

A key can traverse multiple branches: a writer sets the wrong TTL, the key expires, then restoring an old snapshot brings the key back. Root-cause reports need a timeline, not a single label.

### 1.2. Missing Keys Leave No Default "Deletion Receipt"

PTTL returning `-2` or TYPE returning `none` only describes current state. It does not reveal the deletion reason, last writer, or prior TTL before the key vanished.

Without proper logs/telemetry, you may only narrow down plausible hypotheses and confidence levels. Never write "definitely evicted" merely because the node uses an LRU policy.

## 2. Rule Out Looking in the Wrong Place

### 2.1. Endpoint, Node, Role, and Logical Database

Record:

```text
environment and actual cluster/service
configured endpoint and node actually receiving commands
relevant primary/replica or shard
logical database if topology supports it
application, connection factory, and codec versions
timestamp with timezone
```

Two Redis instances sharing a key prefix are not the same dataset. A freshly started local Redis can respond ultra-fast yet lack production data. In Redis Cluster, do not assume database switching like standalone Redis; understand routing and tool node scopes.

If clients read from replicas, reading immediately after writing can miss data due to replication lag. Cross-check the authoritative primary before calling it durability loss. Never fix the application by writing back to a replica.

### 2.2. Identical Java Strings Do Not Guarantee Identical Key Bytes

For example, two access paths might use:

```text
app:profile:v1:tenant-a:42
app:profile:v2:tenant-a:42
```

Different prefixes/schema versions create different keys. Even with identical text `profile:42`, a String serializer and an object serializer can emit two distinct byte sequences.

Inspect key builders, tenants, case sensitivity, whitespace, charsets, key serializers, and the actual connection factory. Do not look only at the generic `RedisTemplate<String, Profile>` and assume keys are definitely UTF-8 text.

If Java swallows deserialization exceptions and returns `Optional.empty`, the data may still sit in Redis. That is a read-contract bug; preserve the cause rather than creating a replacement key.

### 2.3. One SCAN Page Does Not Prove a Key Is Gone

When you know the exact key, prefer direct TYPE, EXISTS, and PTTL. When searching by pattern, use SCAN with cursors and targeted patterns:

```text
SCAN 0 MATCH app:profile:v2:tenant-a:* COUNT 100
```

COUNT is a hint, not a guaranteed page size. An empty page can still return a non-zero cursor; keep iterating until the loop finishes. SCAN does not provide a consistent snapshot under concurrent mutations and may return duplicates. In Cluster, you must also cover all relevant nodes. See [SCAN](https://redis.io/docs/latest/commands/scan/).

Do not use database-wide KEYS as a default step to locate an object with a known ID. Even if a listing sees the key, writers or TTLs can alter state before the next command.

## 3. TTL Branch: How Was the Expiration Set?

### 3.1. Read TTL Accurately

```text
TYPE demo:missing:ttl
PTTL demo:missing:ttl
```

| PTTL result | Meaning at command time |
|---|---|
| Positive or 0 | Remaining lifetime in command resolution |
| -1 | Key exists, no key-level expiration |
| -2 | Key does not exist |

TTL uses seconds; PTTL uses milliseconds. Never treat every negative result as "never expires". See [TTL](https://redis.io/docs/latest/commands/ttl/) and [PTTL](https://redis.io/docs/latest/commands/pttl/).

Individual diagnostic commands do not form an atomic snapshot. TYPE may observe the key present, then PTTL sees `-2` because the key just expired/got deleted. Record timestamps and do not treat two sequential observations as an impossible contradiction.

### 3.2. Reproduce Expiration Loss

On an unused test namespace:

```text
SET demo:missing:ttl "payload-v1" PX 5000
PTTL demo:missing:ttl
```

Once elapsed time passes the deadline, reading again returns nil and PTTL `-2`. Initial PTTL will be slightly under or near 5000, not necessarily exact since time passes.

In real investigations, locate the command that set the TTL and the intended policy, not solely remaining TTL. A 5000-millisecond TTL is syntactically valid yet wrong if business logic expected 5000 seconds.

### 3.3. Time Units and Timestamp Types

| Group | Meaning |
|---|---|
| EXPIRE or SET EX | Duration in seconds |
| PEXPIRE or SET PX | Duration in milliseconds |
| EXPIREAT or SET EXAT | Unix timestamp in seconds |
| PEXPIREAT or SET PXAT | Unix timestamp in milliseconds |

Do not pass `Duration.toMillis()` into an API expecting seconds. Do not pass 300 meaning "300 seconds left" into an API expecting a Unix timestamp.

A small relative value interpreted as a timestamp in the past causes immediate expiration. Refer to [EXPIREAT](https://redis.io/docs/latest/commands/expireat/) and [PEXPIRE](https://redis.io/docs/latest/commands/pexpire/).

Zero values must also be checked per command: EXPIRE with a non-positive timeout deletes the key; SET EX/PX requires valid positive expiration values; RESTORE with TTL 0 means no expiration. Never apply a universal "0 always means forever" rule across APIs.

### 3.4. Deadlines Keep Ticking While Redis Is Stopped

Redis stores expirations as absolute timestamps; stopping the process does not pause the TTL clock. A key with 30 seconds left before a 5-minute outage will be gone when the server returns.

Moving files to a machine with clock skew or large wall-clock shifts affects deadline evaluation. Check time synchronization and log display timezones; Unix timestamps carry no timezone implicitly. See [Keys and values](https://redis.io/docs/latest/develop/using-commands/keyspace/).

Do not "fix" by extending every key after a restart. A token or session expired under contract must not be resurrected just to match pre-incident key counts.

### 3.5. Absolute Deadlines Aid Investigation

With Redis 7+, `PEXPIRETIME` returns the expiration deadline in Unix milliseconds:

```text
PEXPIRETIME demo:missing:ttl
```

It helps cross-check deadlines against writer logs and restart times. Still handle `-1`/`-2` and races. See [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/).

Do not deduce key creation time solely from the deadline without knowing initial TTL and refresh history.

## 4. Writers Can Alter TTL Without Renaming the Key

### 4.1. Plain SET Drops the Old TTL

In the lab:

```text
SET demo:missing:overwrite "old" EX 120
SET demo:missing:overwrite "new"
PTTL demo:missing:overwrite
```

The final result is typically `-1` without other writers: a successful SET replaces the value and discards the prior expiration.

Conversely, SET with EX/PX sets a new deadline. A writer intending only to update a value can accidentally wipe expiration or set a shorter lifetime. See [SET](https://redis.io/docs/latest/commands/set/).

`KEEPTTL` retains an existing expiration when SET succeeds; it does not create a TTL for new keys and does not mean "reset to full original lifetime". Choose intentionally among keeping the deadline, refreshing timeout, or setting an absolute deadline per business rules.

### 4.2. HSET and In-Place Updates Do Not Auto-Extend Key TTL

Example:

```text
HSET demo:missing:hash name An
EXPIRE demo:missing:hash 60
HSET demo:missing:hash locale vi
PTTL demo:missing:hash
```

As of Redis 7.2, setting a Hash field via HSET does not reset the Hash key's TTL. A newly updated field still vanishes with the key when the old deadline arrives.

Whole-key replacement and in-place mutation have distinct expiration semantics. Do not assume "just wrote it so it has 60 seconds left". See [EXPIRE](https://redis.io/docs/latest/commands/expire/). Versions supporting field-level TTLs must be inspected specifically around those features if used.

### 4.3. RENAME Transfers the Source's Lifecycle

RENAME can overwrite the destination. When renaming, account for the expiration attached to the source and the replacement of old destination data.

For example, a job renaming a short-TTL staging key onto a live key can make the live key vanish sooner than readers expect. Investigate both source and destination rather than searching only for DEL on the live name. See [RENAME](https://redis.io/docs/latest/commands/rename/).

In Cluster, command slot constraints also apply; never assume standalone rename patterns work across every topology.

### 4.4. Reads Can Also Modify Expiration via Selected APIs

Normal GET never refreshes TTL. `GETEX` can read and set/alter expiration; depending on options, it can even remove expiration.

If sliding expiration relies on GETEX yet one code path calls plain GET, sessions/caches can expire despite active reads via that path. Conversely, refreshing on every read can extend data past absolute-lifetime policies. See [GETEX](https://redis.io/docs/latest/commands/getex/).

When investigating Java, check the actual method invoked and cache manager/session frameworks, not merely the word "read" in a service method name.

## 5. Races Between Writing and Setting TTL

### 5.1. Two Commands Leave a Gap

Error-prone pattern:

```text
SET key value
EXPIRE key timeout
```

If the app crashes between the two commands, the key can live forever. That is more often a memory leak than premature loss, yet an even worse race exists:

```text
A: SET key generation-A
B: SET key generation-B PX 600000
A: EXPIRE key 5
```

A's TTL applies to `generation-B`. After 5 seconds, B's new data disappears even though B requested 10 minutes.

Without generation checks, EXPIRE only knows the current key, not "the version A just wrote".

### 5.2. Write Value and TTL in One Command

When the contract replaces value with a new timeout, `SET EX/PX` or corresponding Java APIs eliminate the gap between SET and EXPIRE for that write.

This does not eliminate all concurrency hazards: a later writer can still overwrite, eviction policies can still drop the key, and persistence still carries a loss window.

If the contract is "extend only while token/version still matches", use CAS, conditional transactions, or appropriate scripts/functions. Merging EXPIRE into an unguarded operation does not protect ownership.

### 5.3. Conditional Writes Must Check Outcomes

`SET NX/XX` can skip writing when conditions are unmet. If code ignores the return value and logs "stored", subsequent reads reporting misses will be misdiagnosed.

In async/reactive flows, inspect completion/subscription outcomes. Firing a future without checking errors is not proof of a successful write.

With pipelines/transactions, a direct return value from a wrapper may not represent the final server outcome. Read proper result APIs rather than conflating pending, null, and miss.

## 6. Eviction Branch: Keys Without Expired TTLs Can Still Be Dropped

### 6.1. TTL Does Not Shield Keys from Memory Pressure

Eviction drops keys per policy when Redis must control memory. It differs from deadline-based expiration. A key with a long remaining TTL can still be evicted.

Under `allkeys` policies, keys without TTL are also candidates. Hence, `PTTL -1` prior to an incident does not prove a key could not disappear.

Overview of common policies in Redis 7.2:

| Policy group | Candidate scope |
|---|---|
| `allkeys-lru` / `allkeys-lfu` / `allkeys-random` | Keys in the dataset per corresponding mechanism |
| `volatile-lru` / `volatile-lfu` / `volatile-random` | Keys with an expiration |
| `volatile-ttl` | Keys with an expiration, prioritizing shorter remaining time |
| `noeviction` | Does not drop keys to satisfy maxmemory; writes needing memory may be rejected |

Redis LRU/LFU use approximations; do not promise exact eviction ordering in labs. See [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

### 6.2. Side Effects of Mixing Responsibilities

If critical sessions and regenerable caches share one instance under an `allkeys` policy, cache growth can evict sessions.

Using distinct prefixes does not create isolated memory pools. You may need separate instances/policies and resource budgets matched to acceptable loss levels.

Under `volatile` policies, attaching a TTL does not merely set a deadline; it also places the key into the eviction candidate pool. Do not strip TTLs to dodge eviction without evaluating memory leaks and data-lifetime requirements.

### 6.3. noeviction Does Not Guarantee Data Cannot Disappear

`noeviction` does not stop DEL, TTLs, overwrites, restarts from old backups, or application bugs. Nor does it make maxmemory a hard host RSS limit.

When out of memory for writes, applications must handle errors instead of assuming Redis saved data. If the host/container hits OOM and kills the process, shift investigation to persistence/recovery; that is a different mechanism from rising `evicted_keys`. See [Redis OOM error](https://redis.io/docs/latest/develop/reference/errors/common/oom/).

### 6.4. Read Metrics Over Time Intervals

Targeted collection:

```text
INFO memory
INFO stats
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Common metrics:

```text
used_memory
maxmemory
maxmemory_policy
mem_not_counted_for_evict
expired_keys
evicted_keys
keyspace_hits
keyspace_misses
```

Field definitions are in [INFO](https://redis.io/docs/latest/commands/info/). `expired_keys` and `evicted_keys` are node-wide totals, not per-key histories for the investigated key.

Example of two samples from the same node/process:

```text
10:00 expired_keys=10000  evicted_keys=200
10:05 expired_keys=10020  evicted_keys=6200
```

A large eviction delta strengthens the memory-pressure hypothesis during that window. It does not prove one specific key was evicted.

If the node restarted, failed over to another node, or counters reset, subtraction becomes meaningless. Always tie samples to node/process identity, uptime, and config events. Never reset metrics mid-investigation just to tidy graphs.

## 7. Overwrite, Deletion, and Partial Data Loss Branches

### 7.1. Key Exists Yet Newer State Is Lost

A stale writer can finish late:

```text
A reads source at version 7
B reads source at version 8
B SET cache version 8
A SET cache version 7
```

Redis does not automatically know version 8 is newer if code simply SETs a payload. Users see data "revert" or lose updates even while the key never left.

Solutions live in the cache/write contract: versions, generations, conditional checks, or proper invalidation workflows. Raising TTL does not fix out-of-order writes.

### 7.2. Deletions Can Hide Behind Read-Like APIs

Search paths including:

- Application-side DEL/UNLINK or cache eviction.
- GETDEL or get-and-delete APIs.
- Cleanup jobs, logouts, token revocations, completed-job handlers.
- Scripts/functions/transactions performing deletions.
- Test/admin tools pointed at the wrong environment.
- FLUSHDB/FLUSHALL or restores/imports replacing the dataset.

GETDEL reads and deletes a String in one command, unlike GET. See [GETDEL](https://redis.io/docs/latest/commands/getdel/).

Do not search only for literal DEL on that key in current source code; older app versions, background workers, and ops tools can also act as writers.

### 7.3. Missing Fields/Members Differ from Missing Keys

`HDEL` on the last field removes the Hash key itself. Across several collections, popping/removing the final element causes the key to disappear. See [HDEL](https://redis.io/docs/latest/commands/hdel/).

Streams can lose entries via trimming while the key still exists. `XTRIM` enforces entry retention rather than whole-key expiration. See [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

Therefore, intact TYPE and `PTTL -1` do not prove all business entries/members remain. Inspect cardinality and relevant IDs/fields with bounded commands.

### 7.4. Namespace Collisions and Context-Missing Key Names

A key `user:42` can be shared by two tenants/services if key builders omit tenant or domain. Meaningful prefixes must be agreed among all writers.

Lock down ownership details:

```text
service/domain
environment
tenant
data purpose
schema/namespace version
entity ID
Redis type and format
TTL/eviction policy
```

You need not cram every field into every key string, yet responsibilities must remain cleanly separated so two contracts never collide on the same key bytes.

## 8. Restarts and Restores Can Shift the Dataset to Another State

### 8.1. RDB Is a Point-in-Time Snapshot

Example:

```text
12:00 snapshot succeeds
12:02 create key A
12:03 delete key B
12:05 incident; restore 12:00 snapshot
```

A may vanish because it was not in the snapshot. B may reappear if still valid by deadline, because the snapshot predated the deletion.

This is not Redis randomly picking keys to drop. It is the result of restoring a past state. Evaluate both newly lost data and resurrected old data.

### 8.2. AOF and Load Configuration Must Be Verified

AOF generally narrows the data-loss window compared to infrequent snapshots, yet protection depends on sync policy and actual errors. Never assume all ACKs survive a crash.

If both RDB and AOF are enabled, know which source Redis loads at startup. With Redis 7+, AOF can comprise a manifest, base, and incremental files rather than a single file.

Check startup logs, effective configuration, mount paths, file sets, and specific backups. Refer to [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

### 8.3. Wrong Data Paths Can Produce an Empty Instance

After redeploy, Redis may point to another directory or a fresh/empty volume. A healthy running process does not prove the old data volume was mounted.

Verify volume identity, path settings, load logs, scoped key counts, and deployment change timestamps. Never copy files into a guessed path based on container names and restart to test.

If persistence had been failing silently for a long time, remaining files may be very stale. A restart at that point turns the RAM-to-disk divergence into real impact.

### 8.4. Full Restore Is a Major State Transition

Restoring a backup does not simply "add missing keys". It can reintroduce stale values, old TTLs, deleted items, and old consumer/counter states.

For caches backed by a source of truth, rebuilding may beat restoring an old snapshot. For sessions, queues, locks, or ledgers, evaluate deadlines, idempotency, side effects, and business reconciliation before bringing data back.

## 9. Failover and Replica Reads

Typical Redis replication is asynchronous. A primary may have ACKed a write before the promoted replica received it. After failover, the newest keys may be absent on the new primary.

Conversely, if only readers hit lagging replicas, keys may still exist on the current primary; that is a read-consistency issue during that window.

Collect a timeline:

```text
which node ACKed the write, and when
observed replication link/lag and offsets
disconnect/failover/promotion events
when clients refreshed topology
which node/role served the miss
```

Offsets/lag are supporting evidence, not per-key audit trails. See [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Never blindly write misses back into the new primary from an old local copy. An old copy can overwrite valid newer data or resurrect expired state. Plans must rely on authoritative sources and versions.

## 10. Build a Timeline and Collect Proportionate Evidence

### 10.1. Investigation Workflow for a Known Key

1. Preserve the raw error/return value; confirm the application did not mask it.
2. Identify endpoint, node/role, database, and key bytes.
3. Read TYPE, PTTL; read only necessary, authorized values/fields.
4. Cross-check last successful write timestamp, writer, requested TTL, and conditional write result.
5. Check expired/evicted deltas, memory policy, and restart/failover timestamps.
6. Check deployment, cleanup, persistence, and restore logs.
7. Classify evidence-backed causes, data-gap hypotheses, and impact scope.
8. Fix the root cause before executing planned rebuilds/restores.

Do not inject PERSIST, EXPIRE, or SET mid-investigation just to keep a key alive without recording it. Diagnostic actions themselves can alter symptoms and data lifecycles.

### 10.2. Keyspace Notifications Help Yet Are Not Audit Logs

You can watch expiration/eviction and target events via keyspace notifications. Lab example for keyevent expiration/eviction:

```text
CONFIG SET notify-keyspace-events Exe
PSUBSCRIBE __keyevent@0__:expired __keyevent@0__:evicted
```

Enable observation settings only within designed scope; capturing key names can also expose sensitive data.

Notifications run over Pub/Sub, so disconnected subscribers lose events. Expired events emit when Redis actually detects/deletes expired keys, not guaranteed at the exact instant TTL hits zero. In Cluster, observe all relevant nodes rather than assuming one subscription covers the entire cluster. See [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Absent events do not prove a key did not expire or get evicted. Nor do events supply writer identity, old payloads, or generation history.

### 10.3. MONITOR Is Not a Time Machine

MONITOR streams live commands while running, carries overhead, and exposes access data. Do not leave it enabled in production by default, nor expect it to reveal commands from yesterday. See [MONITOR](https://redis.io/docs/latest/commands/monitor/).

To trace writers, purposeful application telemetry is usually more useful: namespace/purpose, writer version, operation, requested TTL, outcome, and correlation ID. Never log full payloads or put individual keys into high-cardinality metric labels.

Commandstats and global counters aid pattern finding without replacing per-key auditing. Rising DEL counts do not tell you which service deleted the key under investigation.

## 11. Controlled Recovery Preserving Deadlines

### 11.1. Identify Regenerable Data

Before fixing, ask:

```text
What is the source of truth?
Can lost data be rebuilt or is it non-regenerable state?
Are writers currently active?
Does newer data exist at the destination?
Are old deadlines still valid?
Will restoring replay a job or side effect?
If wrong, how do we roll back and reconcile?
```

Profile caches can be rebuilt from the database at current versions. Expired tokens, stale locks, or completed tasks cannot simply be revived like ordinary cache entries.

### 11.2. Restore First Into an Isolated Environment

Inspect backups on a separate recovery instance: version/modules, types, schemas, keyspace, and TTLs. Select data needing reconciliation rather than loading an entire backup over live writes.

When importing back to serving systems, control writers, versions/CAS, conflict policies, and scope. `REPLACE` does not mean "replace only if target is older"; it can overwrite newer data.

### 11.3. DUMP Does Not Carry Expiration

DUMP creates a binary representation of the value without expiration metadata. Reading DUMP and calling RESTORE with TTL 0 turns deadline-bound data into eternal keys. See [DUMP](https://redis.io/docs/latest/commands/dump/).

If workflows must preserve TTL/deadlines, gather and handle metadata separately while addressing races between reading value and reading expiration. Two separate commands can observe two different generations.

### 11.4. RESTORE and Relative vs. Absolute Time

RESTORE accepts TTL in milliseconds; 0 sets no expiration. `ABSTTL` interprets the time parameter as an absolute Unix millisecond timestamp on supported versions. `REPLACE` governs handling existing target keys. See [RESTORE](https://redis.io/docs/latest/commands/restore/).

For example, a key had 10 minutes left when captured yet waited 8 minutes before import. Reapplying a 10-minute TTL extends its deadline by roughly 8 minutes unless adjusted.

Preserving absolute deadlines prevents unintended extensions, yet still requires handling clocks, already-expired keys, and concurrent updates. If the deadline has already passed, never change TTL to 0 just to make the import succeed.

Never edit binary payloads directly in text tools or copy escaped display strings assuming they equal raw bytes.

## 12. Java Example Reducing Key and TTL Mistakes

The following example targets UTF-8 String caching via `StringRedisTemplate` backed by an external source of truth. The key builder and TTL bounds illustrate a policy and are not universal rules for sessions/locks/queues.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProfileCache {
    private static final Pattern ID =
        Pattern.compile("[a-zA-Z0-9_-]{1,64}");

    private final StringRedisTemplate redis;

    public ProfileCache(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public void put(
            String tenant, String profileId,
            String value, Duration ttl) {
        Objects.requireNonNull(value);
        Objects.requireNonNull(ttl);
        if (ttl.compareTo(Duration.ofMillis(1)) < 0
                || ttl.compareTo(Duration.ofDays(7)) > 0) {
            throw new IllegalArgumentException("TTL outside cache policy");
        }
        redis.opsForValue().set(key(tenant, profileId), value, ttl);
    }

    public Optional<String> get(String tenant, String profileId) {
        return Optional.ofNullable(
            redis.opsForValue().get(key(tenant, profileId)));
    }

    private static String key(String tenant, String profileId) {
        if (tenant == null || !ID.matcher(tenant).matches()
                || profileId == null || !ID.matcher(profileId).matches()) {
            throw new IllegalArgumentException("Invalid cache identity");
        }
        return "app:profile-cache:v2:" + tenant + ":" + profileId;
    }
}
```

Here value and TTL are set together in a single timeout-enabled operation; there is no separate set-then-expire gap. `Duration` makes units explicit in Java; TTL bounds reject zero/negative and extreme out-of-policy values.

The API is documented in [ValueOperations 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/ValueOperations.html). This example assumes normal synchronous calls, not placeholder returns inside pipelines/transactions.

Additional requirements still apply:

- Explicitly define beans/factories and connection environments.
- Specify value format and inner String schema.
- Handle read/write errors; never convert arbitrary exceptions into `Optional.empty`.
- Prevent stale writers from overwriting newer versions if the application requires it.
- Accept and control eviction misses if this is a cache.
- Maintain rebuild sources, load limits, and freshness policies.

`get` only reads without sliding TTL. If business logic requires sliding expiration, pick the matching API and enforce absolute lifetime caps too; never sneak refreshes into every read path silently changing contracts.

## 13. Verification and Recurrence Prevention

### 13.1. Test Contracts Instead of Just Happy Paths

Valuable test cases:

| Case | What must be proven |
|---|---|
| Write with TTL | Deadline/unit accurate within tolerance |
| Update SET | Preserves, clears, or refreshes TTL per chosen policy |
| HSET on key with TTL | Updated field is not mistaken for extending whole-key lifetime |
| Two competing writers | Newer generation is not broken by stale TTL/cleanup |
| Conditional write skipped | Application does not report false success |
| Evicted cache entry | Miss triggers bounded rebuild without losing authoritative source |
| Restart/restore | Data and deadlines fit RPO without reviving forbidden states |
| Replica reads | Consistency policy enforced rather than conflating lag with data loss |
| Codec/timeout errors | Not masked as misses |
| Old/new keyspace versions | Rollout avoids misreading or stranding data needing migration |

Never assert exact millisecond equality for TTL after network I/O. Use sensible bounds, deadlines, or bounded polling; keep bounds tight enough to catch unit bugs.

Never test eviction by lowering `maxmemory` on a shared instance. Use an isolated environment with bounded load; avoid relying on exact eviction order from approximate algorithms.

### 13.2. Monitor Symptoms Tied to Data Purpose

Track miss rates, expiration/eviction deltas, write errors, data age/versions, memory policies, node identity, and restore/failover events.

Rising misses can indicate overly short TTLs, a growing working set, cold caches post-deploy, or reading the wrong namespace. Tie metrics to timelines instead of blindly raising maxmemory or TTLs everywhere.

For data prohibited from eviction loss, design isolation and memory management up front. Backups, replication, TTLs, and eviction solve different problems; having one mechanism never compensates for misconfiguring another.

### 13.3. Investigation Practice

On an isolated test instance and namespace:

1. Create a String with short PX, record PTTL before/after expiry, and explain `-1`/`-2`.
2. Overwrite a TTL-bearing key with SET, comparing no options against KEEPTTL or new timeouts.
3. Update a Hash field just before key-level TTL expires; explain why the newly written field still vanishes.
4. Reproduce the two-writer race with separate EXPIRE, then switch to single-command value/TTL writes.
5. Observe eviction on an isolated instance, separating eviction deltas from expiration deltas.
6. Produce an old-version overwrite and fix it with an appropriate concurrency policy.
7. Restore a backup into an isolated instance; compare newly missing items and resurrected old items.
8. Design an import preserving deadlines and avoiding overwriting newer entries, including already-expired deadlines.
9. Write an investigation report stating evidence, certainty bounds, and recurrence prevention.

Report template:

```text
Which data/key/field/entry was reported lost:
Endpoint, node, role, database, key bytes:
Last successful write and generation:
Requested and observed TTL/deadline:
Eviction policy, counter deltas, node identity:
Related writers/cleanups/overwrites:
Restart/failover/backup/restore timeline:
Evidence-backed causes and remaining unknowns:
Recovery source, conflict policy, and deadline:
Post-fix evidence and recurrence-prevention tests:
```

The goal is explaining a concrete state transition: expired deadline, memory eviction, writer mutation/deletion, or recovery replacement. A current miss result is merely the starting point of the investigation.