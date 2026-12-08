# Migrating Data with DUMP, RESTORE, or MIGRATE in Redis

## 1. Context and Lesson Objectives

Redis stores data across multiple structures such as String, Hash, List, Set, Sorted Set, and Streams; a Java application may need to **move selected keys from one Redis instance to another** during service splitting, infrastructure migration, system upgrades, or keyspace reorganization.

For **individual keys**, Redis offers two main approaches:

- **`DUMP` + `RESTORE`:** an application or tool fetches a binary payload from the source and recreates the key on the target.
- **`MIGRATE`:** the source Redis connects directly to the target, performs the equivalent of DUMP/RESTORE, and **deletes the source key once the target confirms success**, unless `COPY` is specified.

These operations are very useful, yet **do not replace a full-system backup plan** and do not inherently guarantee consistency for a business flow actively writing to Redis.

This lesson belongs to the **Backup and Upgrades** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, tying together key/TTL design, replication, Redis Cluster, persistence, Java clients, and operational diagnostics.

After completing this lesson, you will be able to:

1. Distinguish migrating **one key or a group of keys** from RDB/AOF backups, replication, and Redis Cluster resharding.
2. Explain the `DUMP` payload, its binary nature, checksum, RDB version, and **absence of expiration metadata**.
3. Execute `RESTORE` with relative TTL, `ABSTTL`, and `REPLACE`; understand `BUSYKEY`.
4. Use `PTTL` and `PEXPIRETIME` to manage key lifetimes during copying.
5. Explain `MIGRATE` syntax and options `COPY`, `REPLACE`, `KEYS`, and `AUTH`/`AUTH2`.
6. Identify `OK`, `NOKEY`, `IOERR`, timeouts, and **ambiguous source/target state** after transfer failures.
7. Build a Java/Jedis key-transfer utility without corrupting binary payloads.
8. Design **preflight checks, reconciliation, write freezes, rollback, canaries, observability, and cutover**.
9. Evaluate memory, latency, TTL races, ACL/TLS, and Redis version differences before running.
10. Distinguish standalone/Sentinel Redis from Redis Cluster, never misusing `MIGRATE` as "cluster rebalancing."
11. Practice commands across **two isolated lab Redis instances**, using test keys without touching production data.
12. Decide when to use `MIGRATE`, when to use application dual-write, or when another backup/restore workflow is needed.

> **Warning:** By default, `MIGRATE` can **delete the source key** once the target confirms RESTORE; `RESTORE ... REPLACE` can **overwrite the target key**. All data-mutating examples must run only in a lab or under an approved change plan. Never test commands against live business keys serving real traffic.

## 2. Overview of the Three Tools and What They Do Not Guarantee

```text
                          Source Redis
                           key -> value
                                |
               +----------------+----------------+
               |                                 |
             DUMP                              MIGRATE
               |                                 |
       RESP bulk bytes                          |
               |                         Source Redis connects
       Java tool / app                       Target Redis
               |                                 |
             RESTORE                              |
               |                     DUMP + RESTORE on target
               v                                 |
          Target Redis                  target OK -> source DEL
                                         (unless COPY option)
```

### 2.1. Quick Selection Table

| Task | Suitable tool | Why |
| --- | --- | --- |
| Snapshot **a single key's value** | `DUMP` | Returns Redis-specific binary payload |
| Recreate key from payload | `RESTORE` | Deserializes into corresponding data type |
| Copy one key while keeping source | `DUMP` + `RESTORE` or `MIGRATE ... COPY` | Does not delete source key |
| Move one key and delete source on target OK | `MIGRATE` without `COPY` | Redis coordinates transfer then runs DEL |
| Move multiple keys in one command | `MIGRATE ... KEYS ...` | Pipelines multiple keys in a single invocation |
| Migrate millions of keys | Migration plan with batching/SCAN, copy/cutover | Avoids long commands, blocking, and timeouts |
| Restore entire Redis from backup | Official RDB/AOF/backup workflow | Covers broader scope than key-level payloads |
| Replace primary on primary crash | Replication/Sentinel/Cluster failover | Not the job of MIGRATE |
| Rebalance Redis Cluster slots | Proper resharding/cluster orchestration | Must update slot ownership and redirects |

### 2.2. Do Not Equate "Backup" With DUMP

A `DUMP` is not a backup strategy because:
- It contains only **one key's value**, without the key name itself.
- It **contains no TTL/expire metadata**.
- It excludes related keys, ACL users, Redis config, and cluster topology.
- It cannot produce a consistent snapshot across thousands of keys while apps keep writing.
- It requires binary-safe transport/storage and separate metadata for long-term recovery.
- The format carries a version/checksum and is not a Redis-version-independent eternal standard.
- It offers no protection against disk loss, regional outages, or backup vault loss.

When the goal is RPO/RTO, retention, and disaster recovery, design RDB/AOF backups, off-host copies, restore tests, and replicas/failover per SLA.

## 3. DUMP: What Does It Return?

Syntax:

```redis
DUMP key
```

Example in a Redis lab:

```redis
SET demo:move:source "hello" EX 600
DUMP demo:move:source
```

`DUMP` returns **a RESP bulk string containing raw binary bytes**. When `redis-cli` prints the payload, escaped characters like `\\x00` may appear; that is purely **display formatting**, not a JSON/UTF-8 string to copy manually.

### 3.1. Payload Uses Redis-Specific Binary Format

A DUMP payload contains serialized value data using the same core encoding as RDB, plus a 64-bit checksum and RDB version metadata checked during RESTORE.

```text
          DUMP key
             |
             v
  [ serialized value ... ]
  [ RDB version metadata ]
  [ checksum ]
             |
             v
  RESP bulk bytes (opaque)
```

Diagram is conceptual; **never** hand-parse or assemble payloads in production.

### 3.2. DUMP Does Not Include TTL

This is the most critical pitfall:

```redis
SET demo:move:ttl "short-lived" PX 120000
DUMP demo:move:ttl
PTTL demo:move:ttl
```

`DUMP` returns only the serialized value. To preserve expiration, the application must **separately read `PTTL` or `PEXPIRETIME`** and pass the right TTL to `RESTORE`.

Never assume `RESTORE` can "auto-detect TTL" from the payload.

### 3.3. If the Key Does Not Exist

```redis
DUMP demo:move:not-found
```

The result is nil/null. Never fabricate an empty payload for `RESTORE`; treat it as a missing key and log it in the migration report.

### 3.4. Never Store Payloads in a String

Data-corrupting mistake:

```java
byte[] payload = source.dump("demo:move:source");
String text = new String(payload);       // Can corrupt binary bytes
byte[] roundtrip = text.getBytes();      // Not guaranteed to match payload
```

Correct:

```java
byte[] payload = source.dump("demo:move:source");
target.restore("demo:move:target", 0L, payload);
```

Keep it as an **untouched `byte[]`**, without converting through UTF-8 strings, JSON, or poorly handled Base64. Use Base64 only if you intentionally design a proper storage/transport wrapper with dedicated checksums and metadata.

### 3.5. DUMP Is Not Free

For very large keys, serialization consumes CPU time, temporary RAM, and network bandwidth; `DUMP` can spike latency on Redis's event loop. Before handling keys of hundreds of MBs, measure `MEMORY USAGE`/`TYPE`, RESP size, bandwidth, and load-test.

## 4. TTL: Why Read and Transfer Alongside the Payload?

`RESTORE` takes its TTL argument **in milliseconds** (unlike `EXPIRE`, which takes seconds). Passing `0` creates the key **with no expiration**.

Common `PTTL` values:

| `PTTL key` | Interpretation | Decision |
| ---: | --- | --- |
| `-2` | Key no longer exists | Skip; do not restore from stale data |
| `-1` | Key exists without expiration | `RESTORE` with ttl `0` |
| `0` | Key nearly expired (< 1 ms left or on boundary) | Evaluate race; never turn into a persistent key |
| Positive value | Remaining lifetime, milliseconds | Pass appropriate TTL accounting for transfer time |

### 4.1. Reading DUMP Then PTTL Has a Race Condition

```text
T0: source DUMP key  -> bytes A
T1: another app SETs key -> value B
T2: source PTTL key  -> TTL of B
T3: target RESTORE  -> value A + TTL of B
```

Because `DUMP` and `PTTL` are **two separate commands**, they do not yield an atomic snapshot while the key is being mutated.

Conversely, reading `PTTL` before `DUMP` still lets the key expire or mutate in between. Reordering **does not fully solve concurrency**.

### 4.2. Relative TTL Elapses During Transfer

Suppose a key has 5 seconds left on source:

```text
12:00:00 PTTL = 5000 ms
12:00:03 target RESTORE key 5000 payload
12:00:08 target key finally expires
```

If you pass `5000` verbatim at restore time, target expiration shifts **about 3 seconds later** than source.

This may be fine for caches, yet dangerous for tokens, leases, or sessions that must expire no later than their original deadline.

### 4.3. Preserve Absolute Deadlines With PEXPIRETIME and ABSTTL

Redis 7.0+ provides:

```redis
PEXPIRETIME demo:move:ttl
```

This returns the **Unix expiration timestamp in milliseconds**, `-1` if persistent, or `-2` if missing.

Combined with `RESTORE ... ABSTTL` (available since Redis 5.0), you can pass an absolute deadline:

```redis
RESTORE demo:move:target <unix-expire-ms> <binary-payload> ABSTTL
```

This is a **syntax pattern**, since `<binary-payload>` cannot be pasted as a literal. Execute via a binary-safe client or verified migration tooling.

For non-expiring keys, pass ttl `0`. When an expiration timestamp is already in the past or near current time, never restore it as a key "living longer" past business limits; enforce a **skip/expire/reconcile** policy.

### 4.4. ABSTTL Still Does Not Make DUMP and Deadline Atomic

Another session can modify the value or TTL between the two commands. `ABSTTL` only handles **deadline drift** better—it does not provide an atomic value+expiration snapshot across two Redis instances.

When strong consistency is required, **quiesce writes**, lock at the application protocol level, or use a reconcilable source of truth / versioning strategy.

## 5. RESTORE: Creating a Key from a Binary Payload

Official syntax:

```redis
RESTORE key ttl serialized-value [REPLACE] [ABSTTL] [IDLETIME seconds] [FREQ frequency]
```

Parameters:

| Parameter | Meaning |
| --- | --- |
| `key` | Target key name to create in target Redis |
| `ttl` | Relative TTL (ms); `0` means no expiration |
| `serialized-value` | Binary payload from `DUMP` |
| `REPLACE` | Permits overwriting an existing target key |
| `ABSTTL` | Interprets `ttl` as an absolute Unix timestamp in **ms** |
| `IDLETIME seconds` | Sets idle time metadata for LRU eviction |
| `FREQ frequency` | Sets access frequency metadata for LFU eviction |

### 5.1. RESTORE Outcomes

- Target lacks key, valid payload → returns `OK`, creates key.
- Target has key, no `REPLACE` → returns `BUSYKEY` error (target key is busy).
- Target has key and `REPLACE` set → old key is **replaced**.
- Bad payload checksum / incompatible RDB version → returns error, fails to restore value.
- TTL equals 0 → key has **no expiration**, even if source previously had a TTL.
- Positive TTL → key expires per supplied value, not automatically synced with source.

### 5.2. RESTORE Can Be CPU-Intensive

Redis must deserialize and allocate the internal structure; for huge Hashes, Sets, Sorted Sets, or Streams, cost can be substantial. `RESTORE` can impact latency; avoid sending a multi-hundred-MB key during peak hours without load testing and capacity planning.

### 5.3. IDLETIME and FREQ Are Not TTLs

`IDLETIME`/`FREQ` set eviction metadata (LRU/LFU). They **do not** modify TTL and do not guarantee target evicts identically to source. If access statistics matter, verify server version, eviction policy, and API support; do not assume `DUMP` preserves full LRU/LFU history.

### 5.4. RESTORE Performs No Business Merge

If target holds a newer version while the `DUMP` payload came from an older source, `RESTORE ... REPLACE` **overwrites** target without checking versions or merging JSON/Hashes.

Therefore, it is **unsafe** as a bidirectional sync mechanism if applications can still write to both sides.

## 6. BUSYKEY and Deciding Whether to REPLACE

Example:

```text
Source: order:42 = PENDING (version=3)
Target: order:42 = PAID    (version=4)

RESTORE order:42 ... (without REPLACE)
-> BUSYKEY

RESTORE order:42 ... REPLACE
-> target may revert to PENDING
```

`BUSYKEY` is not an error to "fix by slapping REPLACE on it." It is usually a **key collision signal** requiring triage.

### 6.1. Three Policy Options

1. **Fail on collision:** no `REPLACE`; log conflict, halt/reconcile.
2. **Skip existing:** skip target key when already present per defined migration rules.
3. **Replace intentionally:** overwrite only with proof source is authoritative and target can be discarded, under change approval.

If target holds data written by another client mid-migration, `REPLACE` can cause business data loss even while Redis returns `OK`.

### 6.2. EXISTS Preflight Does Not Eliminate Races

`EXISTS targetKey` followed by `RESTORE` are two separate operations. Another client can create `targetKey` in between. Never write a fallback "if `BUSYKEY`, retry with `RESTORE REPLACE`" without an explicit conflict policy.

## 7. RDB Version, Checksum, and Compatibility

A `DUMP` payload carries **RDB version** metadata and a checksum; `RESTORE` validates both before creating the key.

### 7.1. Why Can Two Redis Instances Still Fail to Restore?

A newer source Redis can emit a serialized format an older target Redis **does not understand**. Never assume a `DUMP` from any version always `RESTORE`s on another version.

Before migrating:
- Record source/target Redis versions.
- Verify required modules/data types on target.
- Run a `DUMP`/`RESTORE` canary on **a representative test key** without sensitive data.
- Verify TTL and encoding post-restore.
- Confirm APIs/clients did not alter bytes.
- Never assume "source is newer than target so it'll be fine" without compatibility tests.

### 7.2. What Does the Checksum Protect Against?

The checksum detects **payload corruption** during transit/storage or inconsistent tampering. It does not prove:
- The payload holds the right business version.
- Target has enough memory.
- ACLs allow the command.
- Source and target stopped receiving writes.
- Multi-key transactions moved atomically.

Never manually patch checksums or bytes to bypass version checks; use proper upgrade and conversion workflows.

### 7.3. Redis Modules May Have Separate Requirements

If a key belongs to RedisJSON, Search index metadata, or another module type, restorability depends on target having compatible module/type serializers. "Both are Redis" is not enough.

Some managed Redis services restrict `DUMP`/`RESTORE` or `MIGRATE` by tier; check permissions and actual product docs before running.

## 8. MIGRATE: Source Redis Transfers Keys to Target Directly

Syntax:

```redis
MIGRATE host port key destination-db timeout [COPY] [REPLACE] [AUTH password | AUTH2 username password] [KEYS key [key ...]]
```

Where:
- Sent to **source Redis**.
- `host port` is the **target Redis** that **source server** opens a connection to.
- `key` is the single key to migrate; pass `""` when using multi-key `KEYS` mode.
- `destination-db` is the DB index on target.
- `timeout` is transfer timeout in **milliseconds**; Redis primarily describes it as maximum idle time on communication steps.
- `COPY` keeps the key on source after transfer.
- `REPLACE` allows overwriting an existing key on target.
- `AUTH`/`AUTH2` authenticates source server against target if target requires auth.

### 8.1. Internal Flow of MIGRATE

```text
Client / admin -> MIGRATE on SOURCE
                    |
                    v
           DUMP serializes key
                    |
          Source Redis opens connection
                 to target
                    |
                    v
             TARGET RESTORE
                    |
                +---+---+
                |       |
             target OK  Error/timeout
                |       |
           SOURCE DEL   Outcome cannot be
           (if !COPY)   assumed clear
                |
                v
               OK
```

Redis describes `MIGRATE` as **atomic** per key transfer between two instances on the success path, meaning the key transfers and is deleted from source per protocol. Do not stretch this into a **distributed transaction** over the whole dataset or a guarantee across timeouts.

### 8.2. Basic Lab Command

Suppose two standalone lab Redis instances exist:

```text
Source: 127.0.0.1:6379
Target: 127.0.0.1:6380
DB index: 0
```

Connected to source:

```redis
SET demo:migrate:move:1 "from-source" EX 180
MIGRATE 127.0.0.1 6380 demo:migrate:move:1 0 3000
```

On success, source normally no longer holds the key; target holds the `RESTORE`d key with matching expiration.

**Never run `MIGRATE` on production Redis with real keys**, because by default it moves **and deletes from source**.

### 8.3. Why Timeout Is Not "Total Command Duration"?

Per Redis docs, `MIGRATE` timeout bounds **maximum idle time during communication with target**, not necessarily total duration to transfer everything.

With large keys or many keys, total duration can exceed the timeout value if bytes continue flowing. Bound batch/key sizes and monitor latency rather than assuming `timeout=3000` guarantees the command returns within 3 seconds.

## 9. MIGRATE COPY: Copy Without Deleting Source

Example on **source lab Redis**:

```redis
SET demo:migrate:copy:1 "keep-source" EX 240
MIGRATE 127.0.0.1 6380 demo:migrate:copy:1 0 3000 COPY
```

On success:
- Source retains `demo:migrate:copy:1`.
- Target has a copy of the key, with TTL handled by `MIGRATE`.
- From this point on, **the two keys can diverge** if applications keep writing to one or both sides.

`COPY` does not set up replication, CDC, or automatic dual-write. It merely retains the source key.

### 9.1. When to Use COPY?

- Canary testing before cutover.
- Migrating rebuildable caches while preserving rollback.
- Pre-populating target before pausing writes.
- Comparing source/target data during a temporary window.

### 9.2. When Is COPY Insufficient?

If source takes continuous writes, a snapshot from T0 grows stale after T0. To migrate critical workflows, include **write quiesce / delta replay / version reconciliation** before switching clients fully to target.

## 10. MIGRATE REPLACE: Intentional Collision Handling

In the lab, suppose target intentionally already holds a key with the same name:

```redis
SET demo:migrate:copy:1 "existing-target"
```

Re-running `MIGRATE` **without REPLACE** will fail because target already has the key.

With explicit approval to overwrite target:

```redis
MIGRATE 127.0.0.1 6380 demo:migrate:copy:1 0 3000 COPY REPLACE
```

**`REPLACE` does not compare data versions, merge fields, or check request IDs.**

### 10.1. Never Auto-REPLACE Simply on Retry

If the first `MIGRATE` timed out after target already received the key, retrying without `REPLACE` can return `BUSYKEY`. That signals the need to **inspect state on both sides**, not blindly add `REPLACE`.

Specifically, if target already began taking new writes post-cutover, `REPLACE` from an older source can wipe newer updates.

## 11. MIGRATE KEYS: Multiple Keys in One Command

On versions supporting `KEYS`, you can migrate a list of keys in one invocation:

```redis
MIGRATE 127.0.0.1 6380 "" 0 3000 COPY KEYS demo:migrate:k1 demo:migrate:k2 demo:migrate:k3
```

**Crucial detail:** when using `KEYS`, the single `key` argument must be the **empty string `""`**. Supplying another key name alongside `KEYS` is invalid.

### 11.1. Why Is KEYS Useful?

Redis pipelines multiple keys within one command, avoiding per-key connection/setup overhead and improving throughput for small batches.

### 11.2. KEYS Does Not Mean a Multi-Key Business Transaction

- A multi-key `MIGRATE` does not block other application writes on either Redis instance.
- It provides no cross-server ACID transaction.
- It does not automatically migrate unlisted related keys.
- On error/timeout, inspect each key individually per procedure rather than assuming the entire batch succeeded or failed atomically.

### 11.3. Bounding Batches

Never send hundreds of thousands of keys in a single `MIGRATE ... KEYS` without benchmarking. Size batches by:
- Total payload bytes.
- Key count.
- Largest single key size.
- Remaining TTL.
- Latency SLO.
- Network/CPU/cluster bus and target Redis load.

Prefer batching that supports **pausing, checkpointing, auditing, and conditional retries**.

## 12. MIGRATE AUTH, AUTH2, and ACLs

When target requires authentication:

```redis
MIGRATE 127.0.0.1 6380 demo:migrate:1 0 3000 COPY AUTH LAB_ONLY_PASSWORD
```

For named ACL users on Redis 6+:

```redis
MIGRATE 127.0.0.1 6380 demo:migrate:1 0 3000 COPY AUTH2 svc_migration LAB_ONLY_SECRET
```

- `AUTH` supplies a single password for target, typically matching the legacy `default` user.
- `AUTH2` supplies username + password for target.
- The two options are **mutually exclusive**.
- The source user needs permission to run `MIGRATE`; the target user must permit Redis commands required during restore and DB selection per deployment.
- Production must keep secrets out of shell history, logs, and command tracing.

### 12.1. Target Permissions Differ From Read Permissions

A `svc_migration` user on target may need `RESTORE`, `SELECT` (if selecting DBs), and implementation handshake commands, scoped to the right key patterns. This is **powerful write access**—never grant it to read-only cache users.

### 12.2. Source Must Be Able to Reach Target

Unlike Java `DUMP` followed by `RESTORE` (where the client connects to both Redis instances), `MIGRATE` requires the **source Redis process to open a TCP/TLS connection to target**. Firewalls, routing, NAT, or service meshes might permit Java→target while blocking Redis source→target.

Diagram:

```text
Java admin tool
    |
    v
Source Redis -----------------> Target Redis
             server-to-server
                 network path
```

If source cannot reach target, raising timeouts or granting Java ACLs **will not fix the network error**.

### 12.3. TLS and Managed Service Caveats

How `MIGRATE` opens connections to target may not fit some TLS-only, proxy, or managed Redis models; command syntax does not offer a universal TLS switch for every topology. **Explicitly test transport/ACL support for your exact version and environment.** If end-to-end TLS is required and `MIGRATE` lacks compatible transport, use dual TLS Java connections or official migration tools instead of weakening TLS policies.

### 12.4. Protecting Permissions and Networks

- Grant `+migrate` only to admin/migration jobs.
- Restrict outbound Redis source→target network paths via network policy outside migration windows.
- Never grant `+@all` to runtime users.
- Keep passwords out of command arguments that might be captured in audit logs.
- Revoke migration users/secrets upon completion.
- Ensure operators can halt jobs before overload occurs.

## 13. IOERR and Timeouts: Uncertain Transfer Outcomes

Redis describes `MIGRATE` as **atomic on the success path**: source sends data, waits for target confirmation, and only then deletes from source if `COPY` is absent. However, upon a communication error `IOERR`, the application must never assume "nothing happened."

Two possibilities Redis explicitly notes on I/O or timeout errors:

1. The key exists only on source.
2. The key exists on **both source and target**.

```text
T0  Source K=v1, target lacks K
T1  MIGRATE sends DUMP/RESTORE
T2  Target creates K=v1
T3  Response lost before source receives it
T4  Source reports IOERR, still has K
T5  Target also has K
```

If code blindly retries with `REPLACE`, it can overwrite newer values updated on target after T2. If you blindly `DEL` source immediately, you may delete the sole rollback copy.

### 13.1. Rules After IOERR

- Record status `UNKNOWN` rather than `FAILED_NOTHING_CHANGED`.
- Log request/migration ID, source/target, redacted key name, timestamp.
- Pause automated retries or cleanup for affected keys.
- Read `EXISTS`, `TYPE`, `PTTL`, and **business version/value** from both sides.
- If target already began receiving new writes, never `REPLACE` with old payloads.
- Pick skip/replace/delete/retry per approved, reconcilable policy.
- For financial data, critical sessions, or events, rely on the source of truth / event log if needed.

### 13.2. Client Timeouts Differ From Server IOERR

If a Java client sends `MIGRATE` and **loses connection to source before receiving the reply**, the outcome is likewise uncertain: source Redis may have completed the command. A Java socket exception does not prove source did not delete the key.

### 13.3. MIGRATE Is Not an Application Distributed Transaction

`MIGRATE` returning `OK` **does not** atomically sync related keys, fence writers, provide two-phase commit across network partitions, or guarantee durability across async replication failovers.

## 14. Classifying NOKEY, BUSYKEY, and Other Errors

| Response | Initial interpretation | Action |
| --- | --- | --- |
| `OK` | Protocol-level command finished | Verify target, TTL, source, and business consistency |
| `NOKEY` | Key not found on source for that command | Check expiration, DB index, ownership, or another worker |
| `IOERR` | I/O or timeout error; two copies may exist | Halt auto-retry, inspect source/target |
| `BUSYKEY` | Target already has key, `REPLACE` not given | Classify collision/version |
| `WRONGPASS`/`NOAUTH` | Target/source auth mismatch | Check `AUTH2`, ACL, secrets |
| `NOPERM` | Command or key namespace blocked | Grant proper permissions per migration contract |
| Checksum / RDB version error | Payload rejected | Check compatibility; never hand-edit bytes |
| OOM / eviction | Target out of RAM or memory policy triggered | Capacity plan; never raise `maxmemory` blindly |
| Java socket timeout | May have executed while reply was lost | Outcome unknown; reconcile |

### 14.1. NOKEY Can Be Normal

For keys near TTL expiry, a key can expire between `SCAN` and `MIGRATE`. If permitted by contract, record `EXPIRED/SKIPPED`; never fabricate empty placeholder keys or retry indefinitely.

### 14.2. BUSYKEY Can Indicate a Newer Version

Suppose target `order:42` is `PAID v4` while source is `PENDING v3`. `RESTORE ... REPLACE` / `MIGRATE ... REPLACE` would revert target to an older version, causing business bugs. Enforce version-based conflict policies—never add `REPLACE` just for throughput.

### 14.3. Never Turn Redis Errors Into Cache Misses

If target is unready or returns `OOM`/`NOPERM`, Java code must not catch every exception and return `null`; that disguises infrastructure failures as "data does not exist."

## 15. Preflight: What to Verify Before Migrating

On **both source and target**, run authorized observation commands:

```redis
INFO server
INFO replication
INFO persistence
INFO memory
INFO stats
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

### 15.1. Verification Matrix

| Check | Why |
| --- | --- |
| Redis version / RDB compatibility | Target may reject payloads generated by newer source |
| Data types / modules | Module values require compatible module support |
| `maxmemory` / headroom | `RESTORE` can OOM; `COPY` temporarily holds two copies |
| Eviction policy | Target could evict keys right after transfer |
| RDB / AOF | Newly transferred copies need durability per SLA |
| Replication lag | Target failover can lose freshly `RESTORE`d writes |
| `AUTH2` / ACL | What `RESTORE` / key patterns target allows |
| Network / TLS | Can source Redis open connections to target? |
| DB index | Standalone supports multiple DBs; Cluster uses only DB 0 |
| Key collisions / versions | Does target already hold newer data? |
| Source writers | Can writes be frozen or delta-reconciled? |
| Rollback | If source is `DEL`eted, is there a backup/revert path? |

### 15.2. Inspect Representative Keys

```redis
TYPE demo:move:sample
PTTL demo:move:sample
MEMORY USAGE demo:move:sample
OBJECT ENCODING demo:move:sample
```

Inspect String, Hash, List, Set, Sorted Set, Stream, and module types if present. Never estimate large keys by assuming "all keys are under 1 KB."

### 15.3. Never Run Alongside an Unstable Incident

If Sentinel is flapping primaries, Cluster state is `fail`, AOF rewrites are failing, or replication lag is high, key migration increases data-loss risk. Pause and stabilize system health before proceeding.

## 16. Redis Cluster: Moving Keys Differs From Slot Resharding

Redis Cluster uses **16,384 hash slots**, with each key mapped to a slot owned by one primary. `MIGRATE` by itself does not change **slot ownership** in the Cluster.

```text
Normal Redis Cluster:
  Slot 8400 -> Primary A

Manual MIGRATE:
  Key in slot 8400 placed on Primary B
  Yet slot 8400 still routes to A
  => clients will not automatically know the key is on B
```

### 16.1. Must Coordinate Cluster Migration Protocol

Valid resharding involves preparing source/target owners, `MIGRATING`/`IMPORTING` states, moving keys, updating ownership, bumping epochs, and client `ASK`/`MOVED` redirects.

Redis provides `RESTORE-ASKING` for internal cluster migration paths; never invoke it as a normal `RESTORE` in applications.

### 16.2. Use Tools Matched to the Goal

```bash
redis-cli --cluster check 127.0.0.1:7000
redis-cli --cluster reshard 127.0.0.1:7000
```

`check` observes; `reshard` **changes topology and moves data**. Run `reshard` only under approved plans; never manually call `CLUSTER SETSLOT` or `RESTORE-ASKING` to "fix MOVED."

### 16.3. Cluster Supports Only DB 0

On standalone Redis, `MIGRATE` can target non-zero DB indices if configured/supported. Redis Cluster uses only DB 0; never attempt migrating into DB 1 as a "new cluster namespace."

### 16.4. Importing Standalone Into Cluster Needs Its Own Workflow

`redis-cli --cluster import` supports certain workflows importing into an existing Cluster; it can **move/delete source keys**. Evaluate key naming, hash tags, conflicts, TTLs, versions, ACLs, source/target transports, and client routing before running.

### 16.5. Hash Tags and Multi-Key Commands

If the app uses `{tenant42}` to colocate keys in one slot for `MULTI`/Lua, renaming keys during migration can trigger `CROSSSLOT`. Compute `CLUSTER KEYSLOT` when needed; never alter key formats without verifying business atomicity.

## 17. Replication, Sentinel, and Failovers During Migration

`MIGRATE` does not isolate source or target from independent failovers.

### 17.1. Source Failover Mid-Migration

Source primary may have ACKed some commands while a newly promoted replica lacks every change. Java clients may drop connections mid-command. Reconcile target with the new source primary if failover occurs during migration.

### 17.2. Target Failover After RESTORE

Target may return `OK` before replicas receive or fsync the value. If target primary fails, newly `RESTORE`d keys can be lost per async replication limits. Never claim RPO=0 solely because `MIGRATE` returned `OK`.

### 17.3. When to Pause

- Replication link down or lag exceeds SLA.
- RDB/AOF errors reported.
- Cluster `fail` or interrupted resharding.
- Sentinel repeatedly switching primaries.
- Target memory near limits, evictions/OOM occurring.
- Unable to quiesce writers and lacking versions/event logs.
- `IOERR`/conflicts exceed error budget.

### 17.4. WAIT/WAITAOF Do Not Replace Business Verification

`WAIT`/`WAITAOF` can strengthen ACK/fsync guarantees within compatible connection/version scopes, but do not turn migration into a distributed transaction or guarantee which replica gets promoted. Never treat them as proof of linearizability in Redis Cluster/Sentinel.

## 18. Concurrent Writes and Data Ownership

`COPY` or `DUMP`+`RESTORE` captures state **at execution time**, creating no replication stream.

```text
T0 Source: K=v1
T1 COPY -> Target: K=v1
T2 Java API still SETs Source: K=v2
T3 Target still holds K=v1
T4 Cutover misses delta -> reads stale data
```

### 18.1. Write Freezes Must Cover Every Producer

Do not stop only HTTP APIs: cover job schedulers, Stream consumers, cron jobs, admin scripts, and all related services. If freezing is impossible, use CDC/outbox/event logs and version-based reconciliation.

### 18.2. Business Versions and Fencing

For critical data:
- Use consistent `eventId`/requestId across retries.
- Attach monotonically increasing business versions from an authoritative source.
- Never let target overwrite a newer version with an older payload.
- Record a cutover marker and list of `UNKNOWN`-outcome requests.
- Reconcile before deleting source.

Redis `REPLACE` performs no version checks.

### 18.3. Multi-Key Invariants

If an order spans `order:state`, `order:items`, and `order:payment`, missing one key creates inconsistent state. `MIGRATE ... KEYS` does not guarantee a global business transaction while multiple clients keep writing.

### 18.4. Why Dual-Write Does Not Automatically Solve Everything?

Writes to source and target can succeed on one side and fail on the other; retries and reordering cause conflicts. You need explicit idempotency, retry queues, version ordering, and reconciliation. Never add two `SET` calls in Java and call it a safe migration.

## 19. TTL: Relative, Absolute, and Expiry Races

| Technique | Benefit | Limitation |
| --- | --- | --- |
| `DUMP + PTTL + RESTORE ttl` | Simple and widely supported | TTL gets extended by transfer delay; race window |
| `DUMP + PEXPIRETIME + RESTORE ABSTTL` | Preserves absolute deadline more closely | Depends on Redis version and synchronized clocks; still races |
| `MIGRATE` | Server handles key transfer with expiration | `IOERR`/timeouts/concurrent writes need separate handling |

### 19.1. Values to Handle Correctly

- `PTTL=-1` → key exists without TTL: `RESTORE` with `0`.
- `PTTL=-2` → key is gone: do not restore from old payload.
- `PTTL=0` → key about to expire: **never** convert to `RESTORE 0`, because `0` makes it persistent.
- `PTTL>0` → milliseconds remaining; account for transfer delay before restoring.

### 19.2. ABSTTL Is Better When Deadlines Are Invariant

For tokens/sessions/leases, stretching TTL by a few seconds may be unacceptable. When target supports it, `PEXPIRETIME` gives the deadline and `RESTORE ... ABSTTL` preserves it better. However, source and target clocks must be synchronized and already-expired keys must be handled.

### 19.3. Never Make TTL the Sole Source of Truth for Permissions

Even with accurate `ABSTTL`, Redis replication/failover, event lag, or ACLs cannot guarantee revoked tokens never appear in every failure mode. Sensitive systems require dedicated authorization policies and authoritative backing stores.

## 20. Performance: Key Size, Event Loop, and Temporary Memory

`DUMP` serializes, `RESTORE` deserializes/allocates, and `MIGRATE` adds network I/O plus source deletion. Multi-MB keys or structures with millions of elements can spike Redis latency.

A migration job should enforce:
- Limits on keys/batch and total bytes/batch.
- A cap on the largest key processed automatically.
- Concurrency and throughput limits.
- Timeouts/deadlines calibrated to measured profiles.
- Bounded retries, pause/resume/cancel controls.
- Per-key error stats and checkpoints.
- Memory headroom on target/replicas for copy-on-write, replication buffers, and AOF.

### 20.1. SCAN Instead of KEYS

To find keys in a large namespace:

```redis
SCAN 0 MATCH "cache:catalog:*" COUNT 100
```

Iterate the cursor until `0` is returned. `COUNT` is a hint rather than a hard cap; `SCAN` can emit duplicates and does not provide a consistent snapshot while the keyspace mutates. In Redis Cluster, scan **each primary** rather than assuming one connection covers all slots.

### 20.2. COPY Increases System Memory Footprint

During copying, source and target both hold the data. Target also spends RAM on client buffers, AOF/replication buffers, and COW. Never size solely by `used_memory_dataset`; compare `INFO memory`, `maxmemory`, and host/container RSS.

### 20.3. Never Move Huge Keys With Default Batches

If a key's `MEMORY USAGE` is hundreds of MBs, test with real sizes in a lab and measure p99 latency. You may need schema changes, key splitting, or a maintenance window. A small timeout on `MIGRATE` **does not make large transfers non-blocking**.

## 21. Manifests and Per-Key Outcome Tracking

A migration plan can store **metadata** (never plaintext sensitive payloads):

| Field | Example | Meaning |
| --- | --- | --- |
| `migration_id` | `catalog-2026-q4` | Identifies migration run |
| `source/target` | `redis-a`/`redis-b` | Instance scope |
| `namespace` | `cache:catalog:*` | Authorized scope only |
| `key_hash` | Protected hash/ID | Avoids logging raw keys unnecessarily |
| `source_type` | `hash` | Data type check |
| `source_ttl` | `300000` | TTL at inspection |
| `business_version` | `42` | Version comparison |
| `action` | `COPY`/`MOVE`/`SKIP` | Policy rule |
| `result` | `OK`/`IOERR`/`BUSYKEY` | Command outcome |
| `verify_status` | `verified`/`unknown` | Post-reconciliation status |
| `timestamp` | UTC | Race investigation |

### 21.1. Statuses to Distinguish

- `COPIED_VERIFIED`: target matches policy, source intact.
- `MOVED_VERIFIED`: target verified and source transferred/deleted per policy.
- `SKIPPED_EXPIRED`: source key already expired.
- `CONFLICT`: target exists with no replace/skip decision yet.
- `UNKNOWN`: I/O, timeout, or role change occurred; needs investigation.

### 21.2. Never Log Raw DUMP Payloads

Payloads can hold sessions, tokens, and PII. Long-term payload storage requires encrypted backup vaults with dedicated access/retention policies; this lesson never recommends logging raw payloads.

## 22. Safe Cutover Plan

```text
Inventory -> Preflight -> Canary COPY -> Batch copy
    -> Freeze / delta reconcile -> Validate
    -> Switch Java endpoint -> Observe
    -> Grace window -> Decommission/rollback
```

### 22.1. Inventory and Success Criteria

Before running, record:
- Namespaces, owners, approvers.
- Data types and key sizes.
- TTL contract, durable source of truth.
- Reading/writing clients and related workflows.
- Redis topology, source/target versions/modules.
- Conflict policy, rollback plan.
- Acceptable error budget, RPO/RTO/SLO.

### 22.2. Canary via COPY

Select a few non-critical/lab keys covering String, Hash, Stream, with/without TTL, large keys, and collision cases. `COPY` and verify types, values, TTLs, and latency before running large batches.

### 22.3. Freeze / Delta Reconciliation

Before switching production writers, stop all valid producers or replay updates from an outbox/event log in order. Never run `COPY` at T0 and point clients to target at T5 while source kept receiving writes without replay.

### 22.4. Cutover and Grace Window

- Update endpoints, client pools, and Cluster routing per topology.
- Verify sample keys on target from real Java clients.
- Monitor error rates, latency, memory, evictions, and stale reads.
- Keep source intact per policy during a rollback grace window if possible.
- Delete/decommission only after reconciliation and formal approval.

## 23. Rollback Is More Than Flipping the Endpoint Back

If `MIGRATE` ran without `COPY`, source keys may already be deleted; pointing Java back to source will leave many keys **missing**.

### 23.1. If You Want Fast Rollback

Prefer `COPY` + verify + freeze/delta replay + cutover; keep source recoverable per policy. Once target has received new writes, never blindly `COPY` old payloads back with `REPLACE`.

### 23.2. If You Already Ran MOVE

Reverting may require:
- Freezing writes on target.
- Building a manifest of where keys live.
- Comparing versions/values and resolving conflicts.
- Migrating back using tested tooling and approval.
- Verifying TTLs and business invariants.
- Reconciling timed-out requests.
- Cutting clients over once more.

### 23.3. Critical Data

Redis caches can rebuild from a source of truth, whereas job queues, sessions, and payment markers often cannot. A key-level rollback script alone does not undo external business side effects.

## 24. Data Security During DUMP/MIGRATE

- `DUMP` holds raw values and must be protected like original data.
- Store `AUTH2` credentials in a secrets manager; never leave them in shell history, tickets, or logs.
- Use TLS when required by environment; verify **source→target** reachability for `MIGRATE`.
- With Java `DUMP`/`RESTORE`, use two Redis connections with TLS and proper certificate validation.
- Restrict `+migrate`/`+restore`/`+dump` by role and namespace. Never grant `+@all` to web services.
- Restrict outbound source→target network paths and ACL key patterns.
- Revoke migration users when finished.
- Managed Redis may not support `MIGRATE`; use official tools/APIs rather than workarounds.

## 25. Observability and Stop Criteria

### 25.1. Redis Metrics

```redis
INFO memory
INFO persistence
INFO replication
INFO stats
INFO clients
SLOWLOG GET 10
LATENCY LATEST
```

Monitor both source and target: Redis p95/p99 latency, used memory/RSS, evictions/OOM, replication lag, RDB/AOF status, network bytes, and source/target connection failures.

### 25.2. Migration Metrics

- Keys/bytes scanned, copied, moved, verified.
- Keys expired/skipped.
- `BUSYKEY` collisions.
- `IOERR`/timeouts/`UNKNOWN`.
- Wait times and retries.
- TTL drift beyond policy.
- Version mismatches.
- Backend cache-miss rate and request errors post-cutover.

### 25.3. When to Stop Immediately?

Halt if target starts evicting critical keys, persistence fails, `IOERR` exceeds thresholds, latency breaches SLO, uncontrolled writers appear, or metadata/versions mismatch. Never raise concurrency or turn on `REPLACE` just to push progress.

## 26. Tool Selection Matrix

| Need | Tool to consider |
| --- | --- |
| Clone a key, keep source | `DUMP` + `RESTORE` or `MIGRATE COPY` |
| Permanently move key, source may delete | Controlled `MIGRATE` with rollback plan |
| Target allows only TLS unsupported by `MIGRATE` | Java TLS connections + `DUMP`/`RESTORE` |
| Preserve absolute TTL strictly | `PEXPIRETIME` + `RESTORE ABSTTL` (if version supports) |
| Batch-transfer a key list | `MIGRATE KEYS` with bounded batches |
| Reshard Redis Cluster | Official Redis Cluster orchestration |
| Import standalone Redis into Cluster | Tested import tool/workflow |
| Back up entire database | RDB/AOF and backup/restore pipeline |
| Continuous concurrent writers, high correctness | CDC/outbox/version reconciliation |
| Source and target differ in modules/versions | Canary/compatibility test first |

**The decision criterion is not shortest syntax**—it is TTL, consistency, security, rollback, and SLOs.

## 27. Java/Jedis: Copying a Key Using DUMP + RESTORE

One practical reason to pick Java over `MIGRATE` is that **Java clients connect to both Redis instances** over driver-managed secure connections, whereas source Redis is blocked from opening connections to target.

The example below **copies** without deleting source; run only against **two lab Redis instances without auth/TLS** at `127.0.0.1:6379` and `127.0.0.1:6380`. Production requires named ACL users, TLS, secrets management, timeouts, connection pools, and organizational monitoring.

```java
import redis.clients.jedis.Jedis;

public final class RedisKeyCopyLab {
    public static void main(String[] args) {
        String sourceKey = "demo:migrate:java:source";
        String targetKey = "demo:migrate:java:target";

        try (Jedis source = new Jedis("127.0.0.1", 6379);
             Jedis target = new Jedis("127.0.0.1", 6380)) {

            // Lab data only.
            source.setex(sourceKey, 300, "value-for-demo");

            // DUMP returns byte[]: never convert through String.
            byte[] payload = source.dump(sourceKey);
            if (payload == null) {
                System.out.println("Source key does not exist");
                return;
            }

            // PTTL returns ms; -1 = persistent, -2 = disappeared.
            long pttl = source.pttl(sourceKey);
            if (pttl == -2L) {
                System.out.println("Key expired during copy");
                return;
            }

            // PTTL == 0 is about to expire; RESTORE 0 would create a
            // persistent key, which must not happen.
            if (pttl == 0L) {
                System.out.println("Key is about to expire; skip");
                return;
            }

            long restoreTtlMs = pttl == -1L ? 0L : pttl;
            // Without REPLACE: throws BUSYKEY if target exists.
            // Some Jedis versions provide overloads accepting RestoreParams.
            target.restore(targetKey, restoreTtlMs, payload);

            System.out.println("Source value = " + source.get(sourceKey));
            System.out.println("Target value = " + target.get(targetKey));
            System.out.println("Target PTTL = " + target.pttl(targetKey));
        }
    }
}
```

### 27.1. The Illustrative Code Still Has a Race

If `sourceKey` is updated between `DUMP` and `PTTL`, the code pairs an older payload with a newer TTL. Hence, **this code alone does not guarantee snapshot consistency** for actively mutated keys. Use only in labs or after writes are quiesced.

### 27.2. Production Must Bound Payload Sizes

`byte[] payload` loads the entire serialized key onto the Java heap. Multi-hundred-MB keys can overwhelm JVM memory and GC. Implement size preflight checks, bounded batches, metrics, timeouts, and heap budgets before copying.

### 27.3. Never Turn RESTORE BUSYKEY Into Automatic REPLACE

If `targetKey` already exists, the code receives a Redis error. That is intentional to **prevent overwriting data**. Compare versions/values per policy before opting for `RESTORE` with `REPLACE`—never catch every exception and flip to overwrite mode.

### 27.4. Relative TTL and API Versions

The snippet uses relative TTL. For absolute deadlines on supported Redis versions, fetch `PEXPIRETIME` and pass `ABSTTL` via your Jedis version's API/`RestoreParams`. Never assume passing a Unix timestamp to a non-`ABSTTL` overload works properly.

### 27.5. Checking Data Types

The example uses a String for clarity. `DUMP`/`RESTORE` also work for Hash/Set/Sorted Set/List/Stream when target supports the data type and RDB format. For structured types, verify with type-appropriate commands like `HLEN`/`HGETALL`/`SCARD`/`ZCARD`/`XLEN` instead of calling `GET`.

## 28. Java: Handling Binary Payloads and Reconciliation

A reliable migration tool should follow this flow:

```text
sourceClient (authenticated, TLS)
       |
       +-- Validate TYPE, TTL, version
       |
       +-- DUMP -> byte[]
       |
       +-- Check target collision/policy
       |
       +-- RESTORE with selected TTL
       |
       +-- Verify data type/value/expire
       |
       +-- Record per-key status
       |
       +-- Only after approval, cleanup source
```

### 28.1. Do Not Compare Raw DUMP Bytes as Sole Business Version

RDB payloads are Redis-specific and can differ across versions/encodings while representing identical logical data. Business reconciliation should rely on:
- Key identity and data type.
- Structure counts/lengths.
- Authoritative business version/`updatedAt`.
- Well-defined **logical** hashes/checksums when needed.
- TTL/expiration deadline within tolerance.
- Related side effects, such as whether events were processed.

### 28.2. Never Build Key Prefixes From Untrusted Input

If a tool accepts user-supplied key names, enforce namespace allowlists and ACL permissions. Never let an HTTP parameter trigger copying/deleting arbitrary `session:*` or `payment:*` keys.

### 28.3. Never Print Payloads to Logs

Logs should capture migrationId, a controlled key hash, data type, byte count, TTL, and outcome. Never log full `byte[]` payloads, raw Redis URIs with passwords, or dumps containing PII.

### 28.4. Retries Must Be Stateful

Even a logically idempotent copy API needs collision handling: if the first `RESTORE` succeeded right as Java timed out, the retry sees `BUSYKEY`. Never treat `BUSYKEY` as a failure safe for infinite `REPLACE` retries.

## 29. Lab A — Two Isolated Redis Instances and MIGRATE COPY

**Run only in an isolated lab**, with two standalone Redis instances:
- Source: `127.0.0.1:6379`.
- Target: `127.0.0.1:6380`.
- Both on DB 0.
- Zero production data.
- No host network changes needed for the lab.

From a terminal, prepare a key on source:

```bash
redis-cli -h 127.0.0.1 -p 6379 SET demo:migrate:copy "hello-from-source" EX 180
redis-cli -h 127.0.0.1 -p 6379 PTTL demo:migrate:copy
```

On source, run:

```bash
redis-cli -h 127.0.0.1 -p 6379 MIGRATE 127.0.0.1 6380 demo:migrate:copy 0 3000 COPY
```

Check both sides:

```bash
redis-cli -h 127.0.0.1 -p 6379 GET demo:migrate:copy
redis-cli -h 127.0.0.1 -p 6380 GET demo:migrate:copy

redis-cli -h 127.0.0.1 -p 6379 PTTL demo:migrate:copy
redis-cli -h 127.0.0.1 -p 6380 PTTL demo:migrate:copy
```

### 29.1. Expectations

- `MIGRATE ... COPY` returns `OK` when target lacks the key and transfer conditions hold.
- Source and target both hold the same value when inspected.
- Both TTLs are positive and decrease over time, though not necessarily identical to the millisecond.
- If target is unreachable, an error is returned for network classification/debugging.

### 29.2. Do Not Re-Run Plain COPY Once Target Exists

A second run hits `BUSYKEY`. Use this to practice conflict policy: **do not automatically add `REPLACE`** without knowing whether target received newer updates.

### 29.3. Clean Up Only the Lab Namespace

After verifying, delete **only the demo key** on both Redis instances:

```bash
redis-cli -h 127.0.0.1 -p 6379 UNLINK demo:migrate:copy
redis-cli -h 127.0.0.1 -p 6380 UNLINK demo:migrate:copy
```

Never use `FLUSHALL`/`FLUSHDB` to clean up labs if Redis serves anything else.

## 30. Lab B — Default MIGRATE Deletes the Source Key

Use a fresh key under `demo:migrate:*` in the lab:

```bash
redis-cli -p 6379 SET demo:migrate:move "lab-move" EX 240
redis-cli -p 6379 MIGRATE 127.0.0.1 6380 demo:migrate:move 0 3000
```

Verify:

```bash
redis-cli -p 6379 EXISTS demo:migrate:move
redis-cli -p 6380 GET demo:migrate:move
redis-cli -p 6380 PTTL demo:migrate:move
```

Expected when `MIGRATE` returns `OK`:
- Source `EXISTS` returns `0`.
- Target holds the value and remaining TTL.
- Re-running from source can return `NOKEY`.

### 30.1. Interpretation Limits

This does not certify a backup: if target loses a disk or loses data during failover afterward, having deleted the source key makes recovery harder. Use `MOVE` only when target and rollback plans satisfy SLA.

### 30.2. Never Call MIGRATE Against Source Itself

The lab requires two independent Redis instances. If target port is wrong or points to an instance serving unintended data, the command can fail or cause collisions. Verify endpoint/DB before running.

## 31. Lab C — RESTORE, TTL, and BUSYKEY in Java

Scenario to verify:

1. Source has `demo:migrate:java:source` with a 5-minute TTL.
2. Java `DUMP` retrieves `byte[]`.
3. Java reads `PTTL`.
4. Java `RESTORE`s to a different key on target.
5. Java reads back `TYPE`/`GET`/`PTTL`.
6. Run again against the same target key and observe `BUSYKEY`.
7. Do not add `REPLACE` unless the learner confirms **overwriting the lab key is permitted**.

### 31.1. When Testing REPLACE in the Lab

If testing `REPLACE`, use only a temporary target key you created with no important data. Inspect values before/after and note the old value **disappears**—do not call that a merge.

### 31.2. Test Keys Without TTL

Create a non-expiring source key. `PTTL=-1` so `RESTORE` uses `ttl=0`. If source has a positive TTL, never pass `0`.

### 31.3. Test Keys Expiring Between Commands

Use a very short TTL in the lab and intentionally let the key expire before `PTTL`/`RESTORE`. When `DUMP` returns nil or `PTTL=-2`, the job must **skip/mark expired**, never creating a persistent key.

## 32. Lab D — Migrating Multiple Keys With KEYS

Create three lab keys on source, ensuring target lacks keys with those names:

```redis
SET demo:migrate:k1 v1 EX 300
SET demo:migrate:k2 v2 EX 300
SET demo:migrate:k3 v3 EX 300
```

Connected to source Redis:

```redis
MIGRATE 127.0.0.1 6380 "" 0 3000 COPY KEYS demo:migrate:k1 demo:migrate:k2 demo:migrate:k3
```

### 32.1. What to Observe?

- All keys appear on both source and target after `COPY` succeeds.
- Each key retains a corresponding TTL.
- `NOKEY` or newly expired keys are classified per workflow.
- Do not conclude a multi-key batch provides global business atomicity.
- Overly large batches raise Redis latency; always bound batch size.

### 32.2. Do Not Pass Wildcards to KEYS

`MIGRATE ... KEYS cache:*` does **not** scan every prefix key. `KEYS` in `MIGRATE` is an **explicit list of literal key names**, not a pattern-matching scanner.

To migrate by prefix, use bounded `SCAN`, handling cursors, duplicates, and keys disappearing mid-scan. Never use `KEYS *` on large datasets.

## 33. Lab E — Analyzing IOERR Without Cutting Live Networks

You do not need to break production firewalls/networks to learn failure modes.

Suppose a tool receives:

```text
MIGRATE K -> IOERR
```

And subsequent reads show:

| Source K | Target K | Likely cause | Initial decision |
| --- | --- | --- | --- |
| Has v1 | Missing | Target never received key or restore failed | Inspect error, retry per policy |
| Has v1 | Has v1 | Target restored key, but source never ran `DEL` | Mark `UNKNOWN`; check target writes and TTL |
| Has v1 | Has newer v2 | Target already received an update | Never `REPLACE` with source v1 |
| Missing | Has v1 | Command may have finished while client lost reply | Verify; do not blindly re-run |
| Missing | Missing | Expired, failover, eviction, or queried wrong node | Investigate; preserve evidence |

The first two rows match documented Redis I/O error scenarios; the others illustrate **post-error client observations** as time elapses, roles shift, or more writes arrive.

**Exercise:** design a state machine `PENDING → COPIED → VERIFIED → CUTOVER` with an `UNKNOWN → RECONCILE` branch. Why not automate `UNKNOWN → REPLACE`?

## 34. Business Case: Migrating a Session Store

A Java service stores sessions:

```text
session:web:<token>
TTL = 30 minutes
```

When migrating Redis:
- Sessions can be read and renewed continuously.
- `DUMP` excludes expiration.
- `PTTL` can change between commands.
- `COPY` leaves target with an older snapshot while source keeps renewing TTLs.
- If target restores past the old deadline, sessions can outlive intended lifetimes.
- If using `MOVE` then rolling back, sessions may no longer exist on source.

### 34.1. Safer Approach

1. Define **absolute expiry** and idle timeouts, not just drifting TTLs.
2. Fence/coordinate session writers during cutover.
3. Use appropriate absolute deadlines or regenerate sessions from an authoritative auth store.
4. Never overwrite a newer session version on target with an older payload.
5. Verify logouts/revocations, not merely key presence via `GET`.
6. Have a fallback to force re-login if SLA permits, rather than risking broken authorization.

### 34.2. Why Is a Simple Cache Easier Than Sessions?

A product cache can drop keys and reload from the database; sessions carry security, expiry, and revocation contracts. The same `MIGRATE` command faces **different tolerances for data loss or stale state**.

## 35. Post-MIGRATE Incident Runbook

### Step 1. Halt Mutating Actions

If `IOERR`, `BUSYKEY`, OOM, mismatches, or rising app errors occur:
- Pause migration workers and new batches.
- Never automatically add `REPLACE`.
- Never `DEL` source to "clean up migrated keys."
- Never manually alter Redis Cluster slot ownership.
- Preserve manifests, logs, and backups before retrying.

### Step 2. Verify Topology

- Which source/target nodes are currently primary?
- Did Redis Sentinel/Cluster fail over or reshard?
- Which endpoint are Java clients writing to?
- Can source Redis reach target?
- Does target share matching modules/versions?

### Step 3. Inspect Keys on Both Sides

```redis
EXISTS demo:migrate:example
TYPE demo:migrate:example
PTTL demo:migrate:example
MEMORY USAGE demo:migrate:example
```

Query **the right instance**; when reading values, use type-appropriate commands (`GET`/`HGETALL`/`ZCARD`/`XLEN`...). Never access sensitive raw data beyond authorized scope.

### Step 4. Reconcile Versions and TTLs

Check business sources, timestamps, eventIds, newest data, expiration deadlines, and side effects from timed-out clients. Never rely solely on raw `DUMP` byte equality as a business version.

### Step 5. Take Controlled Action

- Source key expired legitimately → `SKIPPED_EXPIRED`.
- Target verified, source remains with no active writers → complete cleanup if policy allows.
- Target is newer → keep target, reconcile source.
- Target lacks key and source is valid → retry safely without accidental `REPLACE`.
- State remains ambiguous → keep `UNKNOWN`, escalate for review.

### Step 6. Re-Verify the System

- Sample keys and TTLs match.
- Zero unresolved key conflicts.
- Only target receives post-cutover writes.
- Redis latency/memory/replication/persistence are within thresholds.
- Java never unconditionally retries non-idempotent writes.
- RPO/RTO and business side effects are reconciled.

## 36. Common Mistakes

| Mistake | Consequence | Right practice |
| --- | --- | --- |
| Assuming `DUMP` includes TTL | Target key lives forever | Read `PTTL`/`PEXPIRETIME` separately |
| Treating `DUMP` as JSON/text | Corrupts binary payload | Keep `byte[]` intact |
| Treating `DUMP` as full Redis backup | Missing keys/config/TTLs | Use proper RDB/AOF backup/restore |
| Passing seconds to `RESTORE` TTL | TTL off by 1000x | TTL is in milliseconds |
| `RESTORE 0` for nearly expired keys | Unintended persistent key | Distinguish `PTTL` `0`/`-1`/`-2` |
| `RESTORE REPLACE` on `BUSYKEY` | Overwrites newer version | Use conflict policy / reconciliation |
| Assuming `MIGRATE` keeps source by default | Unexpectedly deletes source | Pass `COPY` when keeping source |
| Assuming `COPY` syncs future writes | Target becomes stale | Freeze / delta replay |
| Treating `KEYS` in `MIGRATE` as a pattern | Fails to match keys | `KEYS` takes literal key names |
| Treating `timeout` as hard total cap | Command runs longer than expected | Account for idle timeout, bound batches |
| Treating `IOERR` as nothing transferred | Duplicate keys / lost updates | Inspect both sides |
| Unconditional retry with `REPLACE` | Destroys newer target data | Stateful workflow and versions |
| Using `MIGRATE` for Cluster resharding | Slot owner stays unchanged | Use Cluster migration orchestration |
| Assuming Redis Cluster has DB 1 | `SELECT`/target DB errors | Cluster uses DB 0 only |
| Assuming source→target network is always open | `IOERR`/firewall blocks | Test server-to-server path |
| Disabling TLS for `MIGRATE` | Exposes payloads/secrets | Use TLS-capable tooling |
| Checking only `MIGRATE OK` | Misses failover/persistence | Verify data and RPO |
| Ignoring RAM headroom for `COPY` | Target OOM/evictions | Capacity plan / headroom |
| Deleting source before reconciliation | Hard or impossible rollback | Grace period + approval |
| Retrying Java `INCR` after timeout | Double counting | Idempotency / source of truth |
| Scanning one node in a Cluster | Misses other shards' keys | Scan every primary |
| Printing `DUMP` payloads in logs | Leaks PII/secrets | Aggregate metadata, redact |
| Treating `MOVE` as multi-key transaction | Half-migrated business state | Application-level protocols |
| Assuming module RDBs always match | `RESTORE` errors | Compatibility canary |

## 37. Production Pre- and Post-Migration Checklist

1. Namespace scope and owner confirmed.
2. Source/target endpoints and Redis versions checked.
3. `DUMP`/`RESTORE`/`MIGRATE` support confirmed in product/tier.
4. Data type and module compatibility tests passed.
5. TTL semantics defined: no TTL / relative / absolute.
6. Never convert `PTTL 0` into `RESTORE 0`.
7. Explicit collision rules in place; no auto-`REPLACE`.
8. Migration ID, checkpoints, and per-key statuses recorded.
9. Source→target network/TLS/ACL tested.
10. App admin credentials not reused for migration.
11. Target has sufficient RAM/CPU/network plus headroom for AOF/replication/COW.
12. Eviction policy aligns with data criticality.
13. RDB/AOF backups and restore drill prepared.
14. Sentinel/Cluster topology healthy enough to proceed.
15. For Cluster, slot ownership managed by official tooling.
16. All writers, workers, cron jobs, and consumers inventoried.
17. Reliable write freeze or delta reconciliation ready.
18. Business versions and request idempotency in place where needed.
19. Canary `COPY` completed prior to cutover.
20. Huge keys handled with dedicated workflow, not unbounded batches.
21. `SCAN` bounded/throttled, accounting for duplicates/races.
22. Java uses `byte[]` for `DUMP` payloads.
23. No raw `DUMP` payloads or secrets in logs.
24. Error budget and pause/resume/cancel controls active.
25. `IOERR`/timeouts transition to `UNKNOWN` and reconciliation.
26. No reflexive `REPLACE` retries.
27. `TYPE`/value/TTL verified on target.
28. Post-cutover, clients write exclusively to intended target.
29. Latency/memory/replication/evictions monitored.
30. Rollback/restore plan ready before deleting source.
31. Business invariants and side effects reconciled.
32. Source decommission date/window approved.
33. Migration credentials and network rules revoked upon completion.
34. Outcome report and key exceptions archived per retention.

## 38. Self-Assessment Questions

1. Does `DUMP` include a key's TTL?
2. What RESP type does `DUMP` return? Why must you not convert it to a Java `String`?
3. Why does `RESTORE` validate checksums and RDB versions?
4. How does `PTTL=-1` differ from `PTTL=-2`?
5. What does `RESTORE` with `ttl=0` mean?
6. When is `ABSTTL` better than relative TTL?
7. Does `REPLACE` merge data?
8. Should `BUSYKEY` trigger an automatic retry with `REPLACE`?
9. Is `MIGRATE` executed on source or target?
10. Which endpoint do `MIGRATE`'s `host` and `port` refer to?
11. What unit is `timeout` in `MIGRATE`, and is it guaranteed to cap total command runtime?
12. What does `MIGRATE` without `COPY` do to the source key after target returns `OK`?
13. Does `MIGRATE COPY` automatically sync subsequent writes?
14. When using multi-key `KEYS`, what must the single-key argument be set to?
15. How does `AUTH` differ from `AUTH2` in `MIGRATE`?
16. Why does Java reaching target not guarantee `MIGRATE` can reach target?
17. After `IOERR`, where might the key exist?
18. If Java times out mid-`MIGRATE`, can you conclude the command never ran?
19. Can `NOKEY` happen when a source key just expired?
20. Why are `DUMP`/`RESTORE` not a full database backup?
21. Why can differing source/target Redis versions fail restore?
22. When must Redis modules exist on target?
23. Why not use manual `MIGRATE` instead of Cluster resharding?
24. Which DB index does Redis Cluster use?
25. Why can `COPY` followed immediately by cutover leave target stale?
26. Why must every writer—not only HTTP APIs—be quiesced?
27. How should multi-key workflows protect invariants?
28. Why is target returning `OK` insufficient to prove durability across failover?
29. Are unequal `PTTL` values across two nodes necessarily an error?
30. Which limits and checkpoints should a solid migration job include?
31. How does `DUMP`ing a 500 MB key affect Java heap and Redis latency?
32. Why does `DEL` on source make rollback harder?
33. What policy should session TTLs follow during migration?
34. Which metrics help decide when to pause a migration?
35. How would you design reconciliation after `IOERR`?

## 39. Official References

- Redis — [DUMP](https://redis.io/docs/latest/commands/dump/): binary serialization, checksum/RDB version, and omission of expiration.
- Redis — [RESTORE](https://redis.io/docs/latest/commands/restore/): millisecond TTL, `REPLACE`, `ABSTTL`, `IDLETIME`, `FREQ`, and compatibility errors.
- Redis — [MIGRATE](https://redis.io/docs/latest/commands/migrate/): source→target transfer, `COPY`, `REPLACE`, `KEYS`, `AUTH2`, `NOKEY`, and `IOERR`.
- Redis — [PTTL](https://redis.io/docs/latest/commands/pttl/): remaining TTL in milliseconds, `-1`/`-2`.
- Redis — [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/): Unix expiration deadline in milliseconds.
- Redis — [TYPE](https://redis.io/docs/latest/commands/type/) and [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/): key classification and size estimation.
- Redis — [SCAN](https://redis.io/docs/latest/commands/scan/): cursor-based keyspace iteration and snapshot limitations.
- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous replication and acknowledged-write durability limits.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF backups, fork/COW, and recovery.
- Redis — [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): slot migration, `redis-cli --cluster reshard/import`, and cluster checks.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): 16,384 slots, `ASK`/`MOVED`, migration state, and failover.
- Redis — [Jedis client](https://redis.io/docs/latest/develop/clients/jedis/): operating Redis from Java and connection API choices.
- Redis — [Redis security/ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): source/target permissions, users, and command/key restrictions.

**Conclusion:** `DUMP` returns a binary payload of **a key's value without its TTL**; `RESTORE` recreates the value with a caller-supplied TTL and can overwrite when `REPLACE` is given; `MIGRATE` lets source transfer keys directly and normally deletes source after target `OK`, unless `COPY` is used. These utilities **do not automatically create full-database backups, multi-key consistent snapshots, or distributed transactions**. Upon `IOERR`/timeouts, reconcile both Redis instances instead of blindly retrying with `REPLACE`. Safe migration requires preflight checks across versions/modules/ACLs/TLS/RAM, bounded batches, proper TTL and collision handling, write freezes or delta reconciliation, canaries, validation, rollback plans, and monitoring. For Redis Cluster, use official resharding workflows to protect slot ownership and Java application correctness.
