# Evaluating Command, Format, and Extension Compatibility During Redis Backups and Upgrades

Upgrading Redis is more than swapping an executable from version A to B. A system may boot cleanly on the new version while the Java app still fails because a new command is missing on older nodes, RESP3 replies differ from RESP2, ACL rules block new commands, **RDB/AOF** data cannot restore on the target version, or modules like **RedisJSON, Redis Search, RedisTimeSeries, or RedisBloom** are incompatible with the running runtime.

The biggest risks often appear in two directions that look symmetric yet are not: **upgrading to a newer version** can load many older datasets once preconditions are verified; **rolling back to an older version** may fail to read snapshots/files written by the newer version. Therefore, **verified backups**, a **compatibility matrix**, **isolated restore tests**, and a **rollback plan independent of newly mutated data** are mandatory parts of a safe upgrade plan.

This lesson belongs to the **Backup and Upgrades** chapter of the Redis module, connecting Strings, Hashes, Sets, Sorted Sets, Streams, TTLs, AOF/RDB, transactions, replication, Redis Cluster, Java clients, and performance diagnostics. The goal is building an **evidence-based evaluation process** before promoting changes across environments, instead of relying on generic claims that "Redis is backward compatible."

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish compatibility across **command APIs**, **RESP protocol**, **persistence formats**, **data types**, **modules**, and **topology**.
2. Inventory Redis servers, Java client versions, modules, ACLs, and monitoring tooling.
3. Verify command and option availability using **COMMAND INFO**, **COMMAND DOCS**, and real tests on the target environment.
4. Analyze differences between command availability and **semantics/response types**.
5. Understand why **RESP2 and RESP3** can differ even for identical command names.
6. Evaluate read/write compatibility of **RDB**, **AOF**, **multi-part AOF**, **DUMP/RESTORE**, and downgrade constraints.
7. Explain why restoring module data requires compatible modules and serialization versions.
8. Assess the impact of **Lua scripts, Redis Functions, ACLs, Redis Cluster**, expirations, and client-side caching during upgrades.
9. Build a compatibility matrix for **source version → target version → rollback version**.
10. Design staging and canary tests: smoke, contract, restore, data comparison, load, and failover.
11. Write an upgrade runbook with **go/no-go gates, RPO/RTO, backups, rollback, and post-cutover verification**.
12. Spot incompatibility signals in Java/Spring Data Redis/Lettuce/Jedis before production fails.

## 2. Redis Compatibility Is a Multi-Dimensional Problem

~~~mermaid
flowchart TD
    A["Redis upgrade plan"] --> B["Server version & command semantics"]
    A --> C["RESP2/RESP3, client drivers & ACLs"]
    A --> D["RDB/AOF/DUMP & TTL deadlines"]
    A --> E["Modules & custom data formats"]
    A --> F["Standalone, Sentinel, Cluster"]
    A --> G["Rollback, backup, restore & RPO/RTO"]
    B --> H["Compatibility matrix + staging gates"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
~~~

| Compatibility dimension | Mandatory question | Example risk |
| --- | --- | --- |
| **Command** | Do all commands and options used by the app exist? | Client sends `FCALL` to a server lacking Redis Functions support |
| **Semantics** | Do commands share identical preconditions, side effects, and error contracts? | `SET` / TTL flags clear key expiration unexpectedly |
| **Wire protocol** | Do driver and server agree on RESP mode and reply types? | Client parser expects an array yet receives map/set/push |
| **Data encoding** | Can the target server read source RDB/AOF files? | Restoring an older version from a newer RDB is rejected |
| **Modules** | Can runtime load the module, and can it decode old data? | RDB holds module data while restore node lacks the module |
| **Topology** | Do node/slot/replica roles and client routing align? | Multi-key `MGET` fails with `CROSSSLOT` |
| **Security** | Do ACLs, TLS, auth, and command renames still match? | New command hits `NOPERM` or `HELLO 3` is disallowed |
| **Operational** | Do monitoring, backups, load, failover, and rollback work? | Backup tool copies only one `.aof` file from multi-part AOF |

### 2.1. Three Assessment Outcomes

- **PASS**: proven by tests against the exact target version, data, and topology.
- **CONDITIONAL**: works only if documented config, module, client version, or migration steps are applied and verified by tests.
- **BLOCKED**: unable to load data, unsupported command, unsafe rollback, or risk exceeds acceptable thresholds.

Never collapse everything into a single `compatible=true` flag, because an API pass does not prove restore passes.

### 2.2. Upgrade Compatibility Differs From Downgrade Compatibility

~~~text
Old Redis version ----upgrade----> New Redis version
        ^                                 |
        |---------- downgrade ? ----------|
~~~

**Never assume the reverse arrow is supported.** The newer version may emit different RDB formats, commands, or module persistence encodings. Rollback plans must state explicitly whether **pre-upgrade backups must be restored** and how writes generated after cutover are handled.

### 2.3. Binary Startup Alone Is Insufficient

A Redis instance returning **PONG** after startup may still:

- Fail to load module-dependent keys.
- Misread app data due to serializer mismatches.
- Run `GET` fine while failing `XAUTOCLAIM`/`FCALL`.
- Return ACL errors when Java clients invoke new commands.
- Trigger Cluster redirections/slot migrations that older drivers mishandle.
- Fail over to a node with mismatched persistence config.

**Health checks must test functionality**, not just TCP connectivity or `PING`.

## 3. Inventory Before Making Changes

Document **current source state**, **planned target**, and **rollback environment** before drafting the plan.

### 3.1. Server and Topology

On an authorized read endpoint:

~~~bash
redis-cli INFO server
redis-cli INFO replication
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO keyspace
redis-cli ROLE
~~~

For Redis Cluster (if applicable):

~~~bash
redis-cli CLUSTER INFO
redis-cli CLUSTER SHARDS
redis-cli CLUSTER SLOTS
~~~

**`CLUSTER SHARDS`** requires a supporting version; never run Cluster commands on standalone Redis expecting success.

### 3.2. Information to Capture

| Group | Details |
| --- | --- |
| Redis server | `redis_version`, build, OS/platform, container image digest |
| Topology | Standalone/Sentinel/Cluster, primaries/replicas, node IDs/slots |
| Persistence | `appendonly`, `appendfsync`, RDB save schedule, `dir`/`appenddirname` |
| Dataset | DB size, key count, expire count, data types, and large keys |
| Security | TLS, ACL roles, auth mode, allowed commands |
| Modules | Module names, module versions, load args, custom data types |
| Java | JDK, Spring Data Redis, Spring Boot, Lettuce/Jedis versions |
| Operations | Exporters, backup agents, restore scripts, alert policies |
| SLO | p99 latency, allowed read staleness, RPO, RTO |
| Deploy | Current/future image, change window, rollback owner |

Keep plaintext secrets, tokens, and credentials out of compatibility reports.

### 3.3. Module Inventory

~~~bash
redis-cli MODULE LIST
~~~

In some newer Redis releases, capabilities formerly shipped as separate modules may be packaged or integrated differently. **Never infer solely from the "Redis" product name that every module command exists.** Verify via **`MODULE LIST`** where supported, command introspection, and integration tests.

### 3.4. Client Inventory

Beyond Maven/Gradle dependency versions, document:

- Does the app use `RedisTemplate`, `ReactiveRedisTemplate`, Lettuce async/sync, or Jedis?
- Do Redis connections use RESP2 or RESP3?
- Does the driver automatically retry `MOVED`/`ASK`?
- Are pipelines, transactions, Lua, Redis Functions, or client-side caching used?
- Are key/value serializers UTF-8 String, JSON, JDK serialization, or binary?
- Do server-side modules require specific codecs or client APIs?
- Do legacy tools rely on `redis-cli`, backup scripts, or custom health checks?

Listing dependencies is not enough; identify **features actually invoked on live production paths**.

## 4. Checking Command Availability Before Rollout

Redis provides introspection commands to inspect which commands a running server supports.

~~~bash
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO SET
redis-cli COMMAND INFO XREADGROUP
redis-cli COMMAND INFO FCALL
redis-cli COMMAND INFO JSON.GET
redis-cli COMMAND DOCS GET
~~~

**`COMMAND DOCS`** and command metadata structures depend on Redis version; older Redis releases may lack newer introspection commands. When unavailable, consult target version docs and run integration tests on a test Redis.

### 4.1. A Command Name Can Exist Without an Option

For example, **SET** is an ancient command, yet options like **GET**, **KEEPTTL**, additional expiration conditions, or specialized subcommands were added across different versions. `COMMAND INFO SET` shows `SET` exists, but does not prove every option you pass is supported.

Test **exact command syntax and options**, not merely command names.

### 4.2. Module Commands Are Not Automatically Part of Redis Core

~~~text
GET         -> core command
HGET        -> core command
XREADGROUP  -> core Streams command
JSON.GET    -> command provided by RedisJSON / compatible packaging
TS.ADD      -> command provided by RedisTimeSeries
FT.SEARCH   -> command under supported search/query capability
BF.ADD      -> command under Bloom functionality when present
~~~

Availability depends on **server version, distribution, module version, and config**. Never use "Redis version X" as sole proof that `FT.SEARCH` or `JSON.GET` is present.

### 4.3. Unknown Command Is Not a Network Error

Example:

~~~text
(error) ERR unknown command 'FCALL'
~~~

Investigate **server capability** (version / enabled commands) rather than raising TCP timeouts or endlessly retrying the same command.

A command may also be disabled, renamed, or restricted by a managed environment. Distinguish **unknown command**, **NOPERM**, **WRONGTYPE**, **CROSSSLOT**, **MOVED**, **TRYAGAIN**, and **OOM**.

### 4.4. Command Metadata and Runtime Tests Complement Each Other

| Check | Shows | Does not prove |
| --- | --- | --- |
| `COMMAND INFO` | Whether command sits in command table | Every option combination works |
| `COMMAND DOCS` | Structure, flags, docs if supported | App serializers remain compatible |
| `MODULE LIST` | Modules listed by server | Module data definitely restores cleanly |
| Integration test | Specific command/path works | All production data works |
| Restore test | Backup data loads on target | Every Java workflow runs |
| Load/failover test | Load and topology behavior | Downgrade path can read new files |

### 4.5. Building the List of Actually Used Commands

Combine:

- Source-level inventory across Java code, Lua scripts, and configs.
- Client instrumentation by command type (low-cardinality).
- Redis `INFO commandstats` for recently executed commands.
- Analysis of scripts/Functions and operational commands.
- Periodic background jobs and commands run only during failover/backups.

**`INFO commandstats` counts calls since server startup** and misses rarely executed paths. Never treat it as proof a command is unused system-wide.

## 5. Semantics and Reply Type Compatibility

Even when a command exists, reply structure and side effects can differ across modes, versions, libraries, or options.

String key example:

~~~redis
SET lab:upgrade:session "abc" EX 300
TTL lab:upgrade:session
GET lab:upgrade:session
~~~

If an app assumes TTL is preserved automatically on update:

~~~redis
SET lab:upgrade:session "updated"
TTL lab:upgrade:session
~~~

Plain `SET` **clears the old expiration** unless an option/method preserving TTL is used. This is a **semantics bug**, not an RDB format error.

### 5.1. Contracts to Test

- `GET` on missing key: how does the client map nil/null?
- `TTL` `-1` (no TTL) vs. `-2` (missing key).
- Multi-key `MGET`: reply order matches input order.
- `HGETALL`: which parser handles field/value maps?
- `ZRANGE` options: score ordering/representation.
- Streams: `XREADGROUP`/`XACK`/`XAUTOCLAIM` with PEL and consumers.
- `SCAN`: protocol cursor format and iteration semantics.
- Transactions: `MULTI`/`EXEC` reply counts and errors.
- Lua/Functions: `KEYS`/`ARGV` and error replies.

### 5.2. No Automatic Rollback Inside MULTI/EXEC

Upgrading the server does not turn Redis `MULTI`/`EXEC` into a SQL rollback-on-runtime-error transaction. If a command inside `EXEC` hits a type error after prior commands ran, Redis does not undo previous writes.

Applications must uphold invariants and retry/idempotency semantics across upgrades.

### 5.3. Binary Data and Serializers

Redis stores raw bytes and does not know whether a Java value is JSON, Java native serialization, or protobuf. Calling `GET` on the new server can return identical bytes while a newer Java client using a different serializer fails to decode them.

**Compatibility testing must validate end-to-end serialization through the real application**, not just Redis command replies.

## 6. RESP2, RESP3, and HELLO

RESP is the wire protocol between clients and Redis. **RESP2** remains widespread; **RESP3** adds types like maps, sets, booleans, nulls, and push messages.

In a test environment with supporting clients:

~~~redis
HELLO 2
HELLO 3
~~~

**`HELLO`** is supported on corresponding Redis versions and switches protocol for the current connection. Never send `HELLO 3` over a driver lacking RESP3 support expecting its parser to adapt automatically.

### 6.1. Where Response Types Impact Java

| Scenario | Risk |
| --- | --- |
| `HGETALL` | Raw parser expects a flat array, whereas RESP3 returns a map reply |
| Null reply | Legacy library expects one specific nil type |
| Client tracking | RESP3 push messages require async driver handling |
| Pub/Sub | Push frames differ from standard request/reply |
| Admin tooling | Custom text parsers relying on `redis-cli` output can break |

**Official Redis clients may normalize replies into their own API types**, so Java apps do not always see raw RESP types directly. Still, test the exact client configuration and decoders.

### 6.2. Testing Both Protocol Modes

Build a contract matrix:

~~~text
Feature             RESP2 test      RESP3 test
GET String          PASS            PASS
HGETALL Hash        PASS            PASS
ZSCAN cursor        PASS            PASS
Pub/Sub             PASS            PASS
Client tracking     N/A/conditional PASS/conditional
Unknown reply type  FAIL?           PASS?
~~~

Replace placeholder cells with **real test results**. Never claim RESP3 is always faster or safer than RESP2; pick based on driver and feature needs.

### 6.3. TLS Connections and Authentication

Swapping Redis executables can coincide with updated TLS libraries, cipher suites, ACLs, or certificate policies. When clients hit **SSL handshake failures** or **NOAUTH**, investigate connectivity/security rather than blaming RDB files.

## 7. ACLs, Command Renames, and Runtime Permissions

Redis ACLs restrict command categories and key patterns. When an app upgrades libraries and starts invoking newer commands, old permissions may fall short.

On an authorized test environment:

~~~bash
redis-cli ACL WHOAMI
redis-cli ACL CAT
redis-cli ACL CAT read
redis-cli COMMAND INFO GET
~~~

### 7.1. Command Exists Yet Is Denied

~~~text
(error) NOPERM this user has no permissions to run the 'fcall' command
~~~

This is an **authorization failure**, not Redis lacking Functions support. Check the connection's effective ACLs, logs, and key patterns.

### 7.2. Admin Commands Also Need Permission Audits

A backup agent may call `INFO`, `CONFIG GET`, or snapshot commands. An upgrade script may call `MODULE LIST`, `FUNCTION LIST`, or `CLUSTER SHARDS`.

**Never grant `@all` or wildcard ACLs to entire applications** just to silence errors during an upgrade. Separate permissions across runtime services, exporters, backup agents, and operators.

### 7.3. Command Rename/Disable and Legacy Apps

Some deployments use `rename-command` or restricted admin modes to limit commands. Command introspection and ACLs reflect those rules. When changing images, verify security restrictions still apply and remain supported as before.

### 7.4. Never Store ACL Secrets in Reports

Compatibility reports only need user roles and command/key category grants; never export raw `ACL LIST` outputs with password hashes/secrets or connection strings containing passwords into public docs.

## 8. Redis Cluster and Multi-Key Commands

A standalone app calling `MGET` on arbitrary keys can hit **`CROSSSLOT`** when moving to Cluster or changing drivers.

Example:

~~~text
cart:{cart:1001}:items
cart:{cart:1001}:coupon
cart:{cart:1002}:items
~~~

The first two keys share a hash tag and are guaranteed the same slot in Redis Cluster. Key `cart:1002` is not guaranteed to share a slot with `cart:1001`.

### 8.1. Compute Slots Before Testing Commands

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:coupon'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1002}:items'
~~~

Slot equals CRC16/XMODEM modulo 16,384 over the key or valid hash tag. Sharing a primary does not imply sharing a slot. Redis Cluster does not combine multiple slots into one transaction.

### 8.2. Features to Test

- `MGET`/`MSET`, multi-key `DEL`.
- `RENAME`/`COPY` source and destination.
- `UNION`/`INTER`/`DIFF` on Sets/Sorted Sets.
- Multi-key `WATCH`/`MULTI`/`EXEC`.
- Lua `EVAL`/`FCALL` accessing multiple keys.
- `XREAD`/`XREADGROUP` across multiple stream keys.
- Cross-shard pipelines and response ordering.
- Read-replica routing, `MOVED`/`ASK`/`TRYAGAIN` during resharding.

### 8.3. Drivers May Scatter–Gather, Yet It Is Not a Transaction

A Java Cluster client may split a logical multi-key call into multiple commands and merge results. Behavior depends on API/driver and **does not equal a server-side atomic multi-key command**.

If business logic requires atomicity, colocate keys in one slot or redesign; never just upgrade Lettuce assuming `CROSSSLOT` vanishes.

### 8.4. Topology Is Also a Compatibility Contract

During upgrades/failovers, slot owners can shift. Clients must refresh topology and handle redirects. Cluster tests must not run only `GET` on one primary; test `MOVED`/`ASK`, replica promotion, and read routing in an isolated environment.

## 9. RDB: Snapshot Format and Compatibility Limits

**RDB** is a binary representation of Redis state at snapshot time. RDB carries headers/versions and specific encoding/type identifiers; newer Redis versions may write data using encodings or semantics older versions cannot parse.

~~~mermaid
flowchart LR
    A["Source Redis"] --> B["Consistent RDB snapshot"]
    B --> C["Immutable copy"]
    C --> D{"Can target Redis read it?"}
    D -->|Yes| E["Load and reconcile"]
    D -->|No| F["BLOCKED: restore/format"]
~~~

### 9.1. What Can an RDB Contain?

- Key names and values for String/Hash/List/Set/ZSet/Streams plus metadata.
- Expiration timestamps for keys with TTL.
- Stream IDs, consumer groups, PEL, and related metadata.
- Auxiliary metadata and checksum/format version.
- Serialized payloads of module data types when present.

Never assume RDB holds only plain text key-value pairs.

### 9.2. Upgrading Differs From Downgrading

Newer Redis can read many older RDB formats **within supported ranges**, yet do not assume every version/module pair is compatible. Older Redis may **fail to read a newer RDB** even if the app stores only Strings; format versions or payload encodings can differ.

### 9.3. Validate on a Snapshot Copy

~~~bash
redis-check-rdb /path/to/copied-dump.rdb
~~~

Run only on **a copy**, never modifying production files. Structural/integrity tools **do not prove data makes business sense**.

Next, boot target Redis in an isolated environment with its own data directory, inspect logs, `INFO persistence`, key counts, `TYPE`/`PTTL`, and run command/Java contract tests. Passing certifies **this exact pair of versions and dataset**, not a blanket guarantee for every deployment.

### 9.4. Avoid Copying Actively Mutating Files

An RDB being written or replaced can be incomplete. Use supported backup methods or provider snapshots, confirm background save completion, and validate dataset consistency before restoring.

### 9.5. Never Hand-Edit RDB Headers

Patching a few header bytes to trick an older version into accepting a file does not change underlying encodings. It risks corrupted data or bypassing one check only to fail mid-load.

## 10. AOF: From Command Log to Multi-Part AOF

**AOF** lets Redis rebuild state from writes appended per persistence policy. AOF is no longer just a single plain text file; Redis 7+ uses **multi-part AOF** with a manifest, base file, and incremental files.

### 10.1. Command Stream Format

AOF can store commands as a RESP-encoded stream. If a newer version writes commands or options unsupported by an older version, downgrading by loading the newer AOF can fail.

### 10.2. Redis 7+ Multi-Part AOF

Example layout:

~~~text
appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.1.base.rdb
    appendonly.aof.2.incr.aof
    appendonly.aof.3.incr.aof
~~~

Names and sequence numbers are illustrative; the manifest defines valid files.

- **Base file** holds baseline state after rewrite; can use RDB or AOF encoding.
- **Incremental files** hold subsequent commands.
- **Manifest** declares file sequences and types Redis uses on recovery.

### 10.3. Never Back Up Just One .aof File

With multi-part AOF, preserve **the manifest and every file it references**, consistent at snapshot time. Copying individual files while Redis writes can yield mismatched manifest/base/incremental combinations.

Never delete old files simply because timestamps or sequence numbers look low: Redis's manifest determines which files are live.

### 10.4. BGREWRITEAOF Does Not Produce a Downgrade Format

Rewrites create a denser representation of current state; they do not promise AOF compatibility with older Redis. The base may use a newer RDB encoding and incrementals may hold newer commands.

### 10.5. Validate AOF With Matching Version on a Copy

~~~bash
redis-check-aof /path/to/copied-aof-or-manifest
~~~

Syntax and manifest handling vary by Redis version; check the documentation of **your exact binary tool** before running. Never run **`--fix`** on the sole copy, as it can truncate data. Always follow up with a real restore test.

## 11. DUMP/RESTORE: Versioned Binary Payloads

**`DUMP`** returns a key's serialized representation as binary-safe bytes. **`RESTORE`** loads the payload into a target key with a TTL and options.

Illustrative syntax:

~~~redis
RESTORE lab:restore:example 0 <binary-payload> REPLACE
~~~

`<binary-payload>` is a placeholder, not text you can paste into `redis-cli`.

### 11.1. Critical Rules

- **`DUMP`** does not embed TTL in a form apps can ignore; to preserve lifetimes, read TTL/deadline separately.
- **`RESTORE key ttl payload`** takes TTL in **milliseconds**.
- **`ttl=0`** normally means no expiration.
- **`REPLACE`** overwrites an existing target key when valid.
- **`ABSTTL`** on supporting versions interprets `ttl` as an absolute Unix millisecond timestamp.
- Payloads carry format/version/checksum metadata that target runtime must support.

### 11.2. Do Not Treat DUMP/RESTORE as a Downgrade Shortcut

Serialized payloads from newer versions may be unreadable by older versions or hold module data lacking a decoder. `RESTORE` can fail with checksum/version/module errors.

### 11.3. Never Copy Raw DUMP Output as Terminal Text

Output is binary bytes and may contain NUL/control characters. Use a binary-safe Java client or migration tooling that preserves payloads intact—never copy/paste through a terminal.

### 11.4. TTL Is a Business Contract

A key with 90 seconds left at backup restored 30 seconds later may need the original deadline (60 seconds remaining), not resetting to 90 seconds. Decide whether to preserve absolute deadlines or grant fresh lifetimes before running migrations.

## 12. RDB/AOF/RESTORE Direction and Rollback Matrix

| Source → Target | Default assessment | Required evidence |
| --- | --- | --- |
| Old RDB → New Redis | May be supported | Restore test on exact version/modules |
| New RDB → Old Redis | **Do not assume** | Vendor support + test; usually requires pre-upgrade backup |
| Old AOF → New Redis | Conditional | Replay/load test and parity |
| New AOF → Old Redis | High risk | Do not pick unless proven |
| Old DUMP → New RESTORE | Possible | Bytes/TTL/type/module tests |
| New DUMP → Old RESTORE | Not by default | Dedicated test or export/migrate |
| Module RDB → Missing module | BLOCKED | Module capability + decoder |
| Cluster → Cluster | Multiple nodes/shards | Full shard backups and topology plan |

### 12.1. Pin Exact Version Pairs

~~~text
SOURCE: redis-x.y.z + module versions
TARGET: redis-a.b.c + module versions
BACKUP: RDB / multi-part AOF / managed snapshot
TEST: load, TYPE/PTTL, module, Java command paths
RESULT: PASS / CONDITIONAL / BLOCKED
~~~

Never mark an entire major-version range `PASS` after testing only one patch version on a tiny sample.

### 12.2. Rollback Does Not Automatically Keep New Writes

Suppose post-cutover the new Redis accepts 1,000 orders. Rolling back via a **pre-cutover RDB** loses those 1,000 writes unless you have replay, dual-write, transaction logs, or reconciliation.

**Actual RPO/RTO** must factor in the entire rollback plan, not just snapshot copy speed.

### 12.3. Strategies Vary by Redis Role

- **Rebuildable cache**: cold cache may be tolerable; prevent cache stampedes and DB overload.
- **Streams/queues/idempotency markers**: need replay/dedup to avoid lost or duplicate work.
- **Critical source of truth**: demands strict migration/durability/recovery, not just copying files and restarting.

## 13. Redis Modules and Data Decoding on Restore

Redis core handles standard data types. **Modules** or integrated capabilities add custom commands, data types, indexes, and serializers. Thus, `JSON.GET` working on source does not prove target supports it or restores JSON documents identically.

### 13.1. Four Module Verification Layers

1. **Runtime/binary:** is the module compatible with target Redis version, OS, and CPU architecture?
2. **Command API:** are commands/options, ACL categories, and reply types compatible with the Java driver?
3. **Data serialization:** can the target module decode serialized module data inside RDB/AOF?
4. **Index/behavior:** do query schemas, analyzers, scoring, retention, and compaction rules return identical results?

### 13.2. Why Missing Modules Can Prevent RDB Loading?

Modules register custom data types and serialize/deserialize callbacks. Redis core cannot decode those payloads if the module is unloaded or its version does not support the format.

Hence, restore can fail **even when standard keys in the same RDB are fine**.

### 13.3. Module Version Is Not Redis Version

For example, the target Redis server upgraded while the RedisTimeSeries binary is incompatible with the server ABI. Or a newer module loads cleanly yet fails to read an older version's format.

Check release/compatibility notes for **the exact version pair**, not just the module name. For custom modules, test serialized data type versions and check developer-provided migration paths.

### 13.4. Managed Services Differ From Self-Hosted

Providers may bundle Redis Search/JSON with custom packaging, disallow `MODULE LOAD`, or use proprietary snapshots. Never assume a `.so` binary or backup file from provider A loads straight into provider B.

## 14. Matrix for RedisJSON, Search, TimeSeries, Bloom, and Custom Modules

| Component | Example commands | Mandatory tests |
| --- | --- | --- |
| **RedisJSON** | `JSON.SET`, `JSON.GET`, `JSON.MGET` | Paths, nulls, numeric values, UTF-8, TTLs |
| **Search/Query** | `FT.CREATE`, `FT.SEARCH`, `FT.INFO` | Schemas, indexing, queries, scoring, vector search |
| **RedisTimeSeries** | `TS.CREATE`, `TS.ADD`, `TS.MRANGE` | Retention, labels, compaction, samples |
| **RedisBloom** | `BF.RESERVE`, `BF.ADD`, `BF.EXISTS` | Capacity/error params, false positives, import/export |
| **Custom module** | Developer-defined commands | Module ABI, data type format, backward reader |
| **Redis Functions** | `FUNCTION LOAD`, `FCALL` | Function engine, persistence, ACLs, Cluster keys |

Commands exist only in **supported** environments and may vary in naming/packaging by version/distribution. Never run write commands in production just to probe capabilities.

### 14.1. RedisJSON: Data and Client Representation

Test:

- Nested objects/arrays, nulls, and Unicode strings.
- JSONPath expressions used by the application.
- Large integers, decimals/floats, and Java type mappings.
- `JSON.MGET` across Cluster using real workload keys.
- Key-level TTL vs. field-level semantics if applicable.
- Updating/deleting JSON paths and reading back after restore/failover.

**A String key holding Java-serialized JSON** differs from a **RedisJSON-native data type**. The two have completely different module and restore requirements.

### 14.2. Search: Indexes Can Be Critical Operational Data

Test:

- Index schemas/field types via `FT.INFO`.
- Full-text, exact-match, prefix, and language tokenizers.
- Numeric/tag filters, sorting, and pagination.
- Vector similarity and distance metrics if vectors are used.
- Whether source Hash/JSON data is fully indexed.
- Backfill/rebuild duration and query availability while rebuilding.

Do not assume every distribution/version restores index metadata and internal structures identically. If index rebuilding is required, treat it as a **deployment phase**—measure its duration and define separate readiness criteria.

### 14.3. RedisTimeSeries: Data and Rules

Test `TS.RANGE`/`TS.MRANGE` on a representative dataset covering retention, label filters, duplicate timestamps, compaction rules, aggregation buckets, and timezone/timestamp conventions.

Checking that `TS.ADD` returns `OK` is insufficient to prove aggregation rules remain intact.

### 14.4. Bloom Filters: False Positives Are Expected Behavior

Filters can return probabilistic false positives. Test capacity/error-rate settings, expansion, import/export, and new-version behavior. Rebuilding a filter in a different insertion order need not yield identical bit patterns while still behaving acceptably.

Define acceptance criteria by **false-positive rate** and zero false negatives per contract on test fixtures.

### 14.5. Custom Modules Require Serialization Docs

Inspect C/Rust module binaries, Redis Modules API compatibility, dynamic linking, legacy data inside RDBs, snapshots, load callbacks, and failure modes. Never load an unvetted module found online into an instance with real data.

## 15. TTL, Expiration, and Restore Timestamps

TTL semantics easily cause surprises because backup duration, downtime, and restore time can legitimately purge keys by wall clock even though they existed at snapshot time.

~~~redis
SET lab:upgrade:token abc EX 120
PTTL lab:upgrade:token
~~~

### 15.1. Expirations Use Deadlines

Redis stores key expiration timestamps. A key with two minutes remaining at backup restored ten minutes later may be expired and dropped on load or lookup.

Thus, **a key count mismatch post-restore does not automatically mean file corruption**.

### 15.2. Systematic TTL Testing

- `TTL=-2` (missing key), `-1` (exists without TTL), non-negative values.
- `PTTL` in milliseconds when high resolution is needed.
- Snapshot timestamp vs. restoration start time.
- Expiry/renewal of sessions, locks, and idempotency markers.
- Behavior when a key expires while the app is processing.

### 15.3. Plain SET vs. KEEPTTL

A new service release updating cache-refresh code can accidentally strip TTL via plain `SET`. The restored file is valid, yet updated keys become unintentionally persistent.

Test Java logic using **`SET ... KEEPTTL`**, `EX`/`PX`, or matching `Duration` APIs.

### 15.4. Expiration Can Be a Security Risk

Keeping a token alive past its deadline can be worse than losing a cache key. Acceptance tests must verify **security invariants**: revocation, expiration, refresh, and stale windows.

## 16. Specialized Data Types and Hidden State

Testing `GET`/`SET` is insufficient when workloads use Streams, Sorted Sets, Lists, Hashes, and specialized structures.

### 16.1. Streams and Consumer Groups

On a **lab dataset** with an existing group:

~~~bash
redis-cli XINFO STREAM lab:upgrade:stream
redis-cli XINFO GROUPS lab:upgrade:stream
redis-cli XPENDING lab:upgrade:stream group-name
~~~

Compare:

- Entry IDs and payloads.
- Group `last-delivered-id`.
- Pending Entries List (PEL).
- Consumer ownership and delivery counts per contract.
- `XACK`/`XAUTOCLAIM` behavior post-restore.
- Trimming, retention, and retry/dedup.

**Restoring only `XADD` entries without PEL/consumer group state** can cause duplicated or missed work.

### 16.2. Sorted Sets

Test score precision, tie-breaking order among equal-score members, `ZRANGE`, `ZSCORE`, range-by-score, and pagination. Redis uses floating-point scores, so not every arbitrary decimal is represented exactly.

### 16.3. Internal Encodings Are Not Application Contracts

Redis can change internal encodings of Hashes/Sets/Lists across releases. `OBJECT ENCODING` is a diagnostic tool—never rely on it for business logic, and never rely on `SCAN` iteration order as stable.

### 16.4. Bitmap, HyperLogLog, Geo

Test `GETBIT`/`BITCOUNT` with offsets, `PFCOUNT` within error bounds, and `GEOSEARCH` radii/coordinates plus boundary cases. If serializers change, binary values can break while `DBSIZE` looks normal.

### 16.5. Data Parity Must Include Invariants

Do not compare only key counts. A 1-million-key RDB can have identical counts while differing in TTLs, Stream offsets, ZSet scores, or module indexes. Verify business invariants.

## 17. Lua Scripts, Redis Functions, and Recoverability

Redis supports Lua scripting via `EVAL`/`EVALSHA`; newer releases add **Redis Functions** with a dedicated library management system.

### 17.1. Lua Script Cache Is Not Durable Storage Replacing Application Source

Apps using `EVALSHA` can hit **`NOSCRIPT`** when scripts are missing from cache, such as after restarts or failovers. Maintain a load/retry strategy using `EVAL` or `SCRIPT LOAD`.

**Never assume the script cache survives every upgrade** or treat `NOSCRIPT` as a Redis command incompatibility.

### 17.2. Redis Functions Have Their Own Lifecycle

On supporting versions:

~~~bash
redis-cli FUNCTION LIST
redis-cli FUNCTION STATS
~~~

Function libraries have server-appropriate persistence/replication, yet migrations must still confirm library sources, function names, engine versions, and ACLs exist on target post-restore.

### 17.3. Functions/Scripts Also Need Same-Slot Routing in Cluster

An `FCALL`/`EVAL` touching multiple keys must declare and respect Cluster key routing; upgrading libraries does not remove `CROSSSLOT` constraints.

### 17.4. Test Rollback Behavior and Idempotency

`MULTI`/`EXEC` or scripts can return runtime errors after earlier writes succeeded. Upgrades do not add SQL-style rollbacks. Test retries on timeouts or `NOSCRIPT` and use operation IDs/dedup for side-effecting workflows.

### 17.5. Manage Function Code as Versioned Artifacts

Keep library source in version control / deployment pipelines, record checksums/versions, and test correctness. Never rely solely on functions living on current Redis for disaster recovery.

## 18. Java Client and Serializer Compatibility

A Redis server upgrade often accompanies upgrading Java clients (Lettuce/Jedis), Spring Data Redis, Spring Boot, or JDK. That is **another compatibility surface**.

### 18.1. Components to Pin Versions For

| Component | Tests |
| --- | --- |
| JDK runtime | TLS, DNS, virtual threads, timeouts, charsets |
| Lettuce/Jedis | RESP mode, Cluster topology, retries, command support |
| Spring Data Redis | `RedisTemplate`/Reactive APIs, transactions, serializers |
| Jackson/JSON codec | JSON numeric/null/date compatibility |
| Binary codec | Schema versions / protobuf / Java serialization |
| Cache abstraction | TTLs, serialization, cache key generation |
| Observability | Micrometer, native command latency metrics |
| Connection security | ACL username, password, TLS CA/SNI |
| Operational scripts | CLI version, shell tools, backup/restore code |

### 18.2. Java Serializers Are Not Redis Encodings

Redis accepts bytes. Switching a service from **`JdkSerializationRedisSerializer`** to **`GenericJackson2JsonRedisSerializer`** or a String codec leaves old keys on the server unreadable by the new client.

Test **old writes → new reads**, **new writes → old reads** if client rollback must read new data, plus schema/TTL migration.

### 18.3. Changing Key Serializers Can Shift Cluster Slots

If an older Java client used UTF-8 `StringRedisSerializer` while a new version adds prefixes, alters charsets, or switches to binary-serialized keys, Redis hashes **different bytes** with CRC16, changing slot routing.

That can turn same-slot `MGET` into `CROSSSLOT` or make the app "lose keys" because actual key names changed.

### 18.4. Java Reply Contracts: Null, Empty, Exceptions

Test at least:

- `GET` missing key maps to `null` / empty `Optional`.
- `MGET` with missing values and preserved ordering.
- `HGETALL` empty Hash and map types.
- Streams consumer group replies and ack behavior.
- ZSet double score / `BigDecimal` conversion.
- Lua integer/array replies.
- Module JSON/Search/TimeSeries reply formats.

### 18.5. Beware Implicit Retries

Newer driver releases can alter timeout, backoff, or topology-refresh defaults. On `INCR`, `XADD`, or payment idempotency markers, losing a reply and retrying can double effects.

Measure retry attempts and ambiguous responses, and enforce **application-level idempotency** for operations unsafe to repeat.

## 19. Java Smoke Test on Target Redis

Java 17+ and Lettuce example testing core commands on a **test Redis**:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisUpgradeSmokeTest {

    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> redis = connection.sync();
            String prefix = "lab:upgrade:smoke:";

            String a = prefix + "value";
            String counter = prefix + "counter";
            String map = prefix + "hash";

            redis.setex(a, 60, "v1");
            require("v1".equals(redis.get(a)), "GET mismatch");
            require(redis.ttl(a) > 0, "Missing TTL");

            redis.set(counter, "0");
            require(redis.incr(counter) == 1L, "INCR mismatch");

            redis.hset(map, "field1", "value1");
            require(
                "value1".equals(redis.hget(map, "field1")),
                "HGET mismatch"
            );

            redis.del(a, counter, map);
            System.out.println("PASS: core commands and TTL");
        } finally {
            client.shutdown();
        }
    }

    private static void require(boolean ok, String reason) {
        if (!ok) {
            throw new IllegalStateException(reason);
        }
    }
}
~~~

### 19.1. Limitations of This Example

- Uses local test Redis only; never run against production data.
- Code omits TLS/ACL, retries, Cluster, and module commands.
- Not a complete compatibility suite.
- Production `RedisClient` instances must be managed/reused per service lifecycle.

### 19.2. Expand With Contract Tests

A real suite must test Streams, JSON, Search, scripts, ACLs, RESP3, Cluster routing, failover, and restore parity matching all features the app uses.

### 19.3. Test Actual Serialized Bytes

Do not test only freshly written keys from the new serializer. Pull a **scrubbed realistic old dataset** and decode it with the new client; if rollback is needed, test **new writes read by the old client** in isolation.

## 20. Automatable Compatibility Contract Matrix

Before upgrading, turn application assumptions into a table tracking **test owner, input, expected output, source result, target result, and rollback result**.

| ID | Group | Contract to test | Criticality |
| --- | --- | --- | --- |
| CMD-01 | Core commands | `GET`/`SET EX`/`MGET`/`INCR`, nil and error handling | High |
| CMD-02 | Streams | `XREADGROUP`, `XACK`, `XAUTOCLAIM`, groups/PEL | Critical if used as queue |
| CMD-03 | Transactions | `WATCH`/`MULTI`/`EXEC` and result decoding | Critical |
| CMD-04 | Functions | `FCALL`/libraries/ACLs/`NOSCRIPT` paths | High if used |
| CLI-01 | Java serializers | Old-value → new-reader and reverse if needed | Critical |
| CLI-02 | RESP | RESP2/RESP3 reply maps, arrays, nulls, push | High |
| CLI-03 | Routing | Cluster hash slots, `MOVED`/`ASK`, failover | Critical for Cluster |
| DATA-01 | RDB | Full restore on exact target build | Critical |
| DATA-02 | AOF | Full manifest/base/incremental load | Critical if using AOF |
| DATA-03 | TTL | Deadlines/sessions/locks, expiry semantics | High |
| MOD-01 | JSON | JSON paths, encoding, native values | High |
| MOD-02 | Search | Index schemas, query/result parity | High |
| MOD-03 | TimeSeries | Retention, aggregation, sample parity | High |
| SEC-01 | ACL/TLS | Least privilege and client handshake | Critical |
| OPS-01 | Monitoring | Exporters, slowlog, latency metrics | High |
| OPS-02 | Backups | Fresh backup + restore drill | Critical |
| OPS-03 | Rollback | RPO/RTO, new writes, recovery path | Critical |

### 20.1. Every Test Needs Evidence

Never mark a row PASS by gut feel. Include:

~~~text
Test ID: DATA-01
Source: Redis vX.Y.Z; module list/checksums
Target: Redis vA.B.C; module list/checksums
Fixture: sanitized_snapshot_2026-11-29
Input: immutable RDB with integrity checksum
Steps: boot isolated target; compare invariants
Expected: key types, PTTL semantics, Stream PEL, JSON queries
Observed: exact counts/results + logs
Result: PASS / CONDITIONAL / BLOCKED
Owner: SRE + data owner
Evidence: test run link/approved artifact
~~~

### 20.2. Never Turn UNKNOWN Into PASS

If RedisTimeSeries compaction rules or a legacy Java serializer went untested, mark **NOT TESTED** with a risk owner. Never write `PASS` just because `PING` succeeded.

### 20.3. Severity Classification

- **Critical**: data lost, wrong permissions, restore fails, or core business commands fail.
- **High**: key functionality breaks, yet a verified workaround exists.
- **Medium**: impacts only admin tooling or latency misses expectations with a workaround.
- **Low**: docs or metrics display differently without affecting correctness.

Base severity on system requirements rather than a rigid generic template.

## 21. Designing Staging With Representative Data Copies

A compatibility test using five String keys will not catch issues seen with millions of Hashes, Stream PELs, JSON module keys, and TTLs.

### 21.1. Safety Principles

1. Use a **consistent backup/snapshot** generated per approved workflow.
2. Create an **immutable copy** with checksums and version metadata.
3. Scrub sensitive data or use a synthetic dataset matching production profiles.
4. Restore into an isolated environment, **never accidentally connecting to production**.
5. Boot target binary with matching modules and config.
6. Wait for restore/index rebuild and inspect server logs.
7. Run contract tests and data parity tests.
8. Simulate representative workloads.
9. Test failover/restart/backup/restore on target.
10. Record PASS/FAIL, timestamps, and artifact evidence.

### 21.2. What a Representative Dataset Should Include

- Large Strings, Unicode characters, binary NULs if used.
- Hashes/Sets/ZSets/Lists with varied sizes and encoding edge cases.
- Keys without TTL, very short TTLs, and very long TTLs.
- Streams, consumer groups, PELs, and pending deliveries.
- Lua/Functions libraries.
- JSON documents with nested values, nulls, and numeric boundaries.
- Search indexes with a standard query suite.
- TimeSeries with retention/compaction labels.
- Bloom filters and custom module types when used.
- Key names/hash tags with special brace characters.
- Large keys and hot-key profiles matching production.

### 21.3. Never Copy PII Unnecessarily

If production-like snapshots are unavoidable, enforce access controls, encryption, retention, and network isolation. Never export session tokens, credentials, or payment data to developer laptops.

### 21.4. Check Module Index Readiness

A module booting cleanly may still be rebuilding indexes. Readiness checks must verify query parity or indexing completion via module APIs—not just waiting for a TCP port to open.

### 21.5. Keep Test Runs Reproducible

Each run must log snapshot ID, Redis image digest, module binaries/checksums, Java dependency versions, configs, command contract fixtures, and expected outputs. Without reproducibility, an old `PASS` means little for a new release.

## 22. Consistent Backups Prior to Upgrade

A backup has value only when **restorable via a tested procedure**. File existence alone proves nothing.

### 22.1. Components to Preserve

| Category | Minimum items to check |
| --- | --- |
| Standalone RDB | Complete snapshot, exact version, config, checksums |
| Multi-part AOF | Manifest and all referenced base/incremental files |
| Redis Cluster | Every shard dataset, topology, and timestamp coordination policy |
| Redis Functions | Libraries or verified deployment source artifacts |
| Modules | Module binaries/packages, versions, configs, and custom data |
| Java app | Serializer/version contracts, migrations, seed metadata |
| Security | ACL/TLS configs backed up securely with separated permissions |
| Operations | Backup/restore scripts, monitoring, and alerting configs |

### 22.2. Redis Cluster Backups Are Not Automatic Cluster-Wide Snapshots

Each primary owns part of the dataset, and each replica tracks its own state. Backing up one node does not back up the Cluster; backing up nodes sequentially does not create a **Cluster-wide atomic transaction snapshot**.

If your app requires cross-shard consistency, define write-coordination/application-checkpoint rules and check RPO accordingly.

### 22.3. Capture Pre-Cutover and Post-Stabilization

A solid strategy usually includes:

- **Pre-upgrade immutable backup** verified compatible with old-binary rollback.
- **Cutover checkpoint** recording write offsets/topology.
- **Post-upgrade backup** once the new system stabilizes, never replacing the pre-cutover point.
- **Offsite/cross-failure-domain copy** per RPO and security policy.
- **Restore drill** independent of the live production environment.

### 22.4. Encryption and Checksum Concerns

Cloud backups need encryption, key controls, read restrictions, and retention. Checksums detect transit corruption, not data parity or correctness. Test decryption and restore on an independent host.

### 22.5. Never Touch Active Redis Files

Never overwrite, rename, delete, or "fix" AOF manifest/base/incremental files while Redis is running. To swap data, run an offline restore on an isolated instance or use official backup/provider mechanisms.

## 23. Upgrade Strategies for Standalone, Sentinel, and Cluster

No single upgrade strategy fits every deployment. Impact varies with HA, downtime tolerance, module compatibility, and target versions.

### 23.1. Standalone Redis

Options:

- Stop/start during a maintenance window with prepared backup/restore.
- Stand up a parallel new instance and migrate data consistently.
- Cut over the application after contract tests pass.

For a single standalone node with no replica, stopping impacts availability. Define RTO and rollback plans.

### 23.2. Sentinel With Primary/Replica

Rolling upgrades can be designed when **the exact Redis version pair supports replication compatibility** and topology is healthy. Never assume upgrading a replica and attaching it to an old primary works across all major versions or modules.

Before promoting:

- New replica finished syncing with acceptable offset/lag.
- All required module commands and Redis Functions exist on the new node.
- Persistence/ACL/TLS configs match.
- Java client/Sentinel discovery sees the right primary.
- Binary/data rollback path has been tested.

### 23.3. Redis Cluster

Each shard owns its primary/replica pair and slots. During a rolling upgrade, mixed versions may coexist **only within vendor-supported and tested compatibility windows**.

Verify:

- Cluster bus/protocol and node join behavior.
- Client handling of `MOVED`/`ASK`/`TRYAGAIN`.
- `migrating`/`importing` slot states; avoid resharding during upgrades unless planned.
- Cross-version replica sync and module data handling.
- Failover election and role transitions.
- Persistence on the newly promoted primary.
- Health/coverage of all 16,384 slots.

### 23.4. Blue-Green Migration

Standing up a full parallel target Redis allows longer testing and lowers direct risk to source. Still, **data synchronization between blue and green** plus write cutover are the hard parts: atomicity and exactly-once are not automatic.

You may need versioned dual-read/dual-write, event log replay, and reconciliation; for rebuildable caches, dropping stale data can be simpler.

### 23.5. Managed Redis

Cloud providers may offer in-place major upgrades supporting or blocking specific version pairs. Follow provider docs—never attempt manual binary/dir/config swaps as in self-hosted setups. Verify provider behavior for backups, modules, rollbacks, and maintenance windows.

## 24. Upgrade Ordering Between Client and Server

A critical decision is whether to upgrade the Java client first or the Redis server first.

### 24.1. Conditional Safety Rule

If the newer Java client version **supports both old and new Redis versions**, upgrade the client first for protocol/telemetry readiness while keeping API usage at the old feature level.

Next, upgrade the server; finally **enable new features via feature flags** once every node is ready.

### 24.2. Why Not Enable New Commands While the Fleet Runs Mixed Versions?

Suppose the app starts calling `FCALL` before every Redis node supports it or holds the function library. Requests routed to older nodes hit unknown command or function-not-found errors.

Keep feature flags off until the entire fleet and ACLs are verified. Avoid split-brain behavior across shards or AZs.

### 24.3. Rolling Client Upgrades and Serializers

Even when servers share one version, two groups of Java pods using old vs. new serializers can **overwrite each other's data in two formats**. During rolling app deploys, guarantee old-read/new-write contracts or use versioned namespaces.

### 24.4. Client Rollback Needs Bidirectional Readability

If new Java writes a new format, rolling back to the old app can fail. This is **backward/forward compatibility of application schemas**, independent of Redis RDB file versions.

### 24.5. Sample Deployment Phases

~~~text
Phase 0: Inventory / compatibility matrix
Phase 1: Target build, modules, and backups verified
Phase 2: Java clients compatible with both versions
Phase 3: Redis staging restore + contract tests
Phase 4: Canary shard/node or blue-green subset
Phase 5: Full rollout; old features still enabled
Phase 6: Enable new commands/serializers via flags
Phase 7: Monitor; post-upgrade backup; close rollback window
~~~

Adjust this sample sequence for your version's HA/compatibility traits and data requirements.

## 25. Go/No-Go Gates for Cutover

Plans need crisp decision gates rather than "looks good, let's try."

| Gate | PASS condition | BLOCK if |
| --- | --- | --- |
| Inventory | Exact server/client/module versions locked | Unclear which modules/runtimes are in use |
| Backup | Restore test covers all data and dependencies | Files exist without restore testing |
| Commands | All critical paths PASS | Unknown command or unsupported option |
| Protocol | RESP2/3 parsers/drivers PASS | Null/map/push decoding errors |
| Module data | Load/query parity PASS | Incompatible decoder/index |
| TTL/Streams | Expiry/PEL invariants PASS | Lost pending work or bad TTLs |
| ACL/TLS | Least privilege and connectivity PASS | `NOPERM` / handshake blockers |
| Topology | Cluster/Sentinel failover tests PASS | Missing slots / redirect loops |
| Performance | p99 latency, CPU/RAM/Disk/NIC headroom | Breaches SLO/RTO |
| Rollback | Tested rollback and new-write reconciliation | No way to preserve acceptable RPO |
| Observability | Dashboards, alerts, runbooks active | Blind to post-cutover failures |

### 25.1. Critical Gates Must Not Be Waived Under Time Pressure

If RDB restore fails or post-rollback writes have no plan, status is **BLOCKED** for critical data. Never push to production just because `GET`/`SET` commands passed.

### 25.2. Document Acceptance Thresholds

Example (customize per service):

~~~text
Restore test: no missing critical keys beyond expected TTL expiry
Java command contract pass: 100% critical paths
Redis API error rate during canary: under agreed threshold
p99 GET/SET: within service SLO
Replication lag: within defined stale-read budget
Backup age: within RPO
Rollback drill duration: within RTO
~~~

A 10 ms p99 target may suit one service yet is not a universal Redis rule.

## 26. Measuring Performance Compatibility and Resource Limits

Syntactically compatible commands can still **shift latency, CPU, or memory footprint** when engines, module indexes, or clients change.

### 26.1. Metrics to Measure

~~~bash
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
~~~

Pair with Java call histograms, pool wait times, retries, output bytes, OS CPU/RSS/cgroup metrics, disk I/O, and TCP RTT.

### 26.2. Compare Identical Workloads and Sample Windows

Comparing Redis A vs. B requires matching datasets, key sizes, hit/miss ratios, request mix, concurrency, test duration, warmup, modules, and persistence settings.

If target enables a new Search index absent on source, do not blame every CPU difference on the core Redis server upgrade.

### 26.3. Key Encoding and Memory Overhead

A Redis release can alter internal encodings and memory overhead. Even with identical data, `used_memory` or RSS can shift. Keep enough headroom for upgrades, index rebuilds, replication full syncs, and background rewrites.

### 26.4. Cold Cache After Cutover

If a cache migration rebuilds instead of copying, p99 and SQL fallback load spike temporarily. Rate-limit refill concurrency, pre-warm selected keys, and protect databases from overload. Never evaluate target using load tests that skip the cold-start window.

### 26.5. Module Query Performance

`FT.SEARCH`/`TS.MRANGE`/`JSON.MGET` can change execution behavior and memory profiles. Measure query latency and result parity; higher throughput with wrong results fails compatibility.

## 27. Rollback, Downgrade, and Post-Cutover Write Control

Rollback encompasses **two distinct problems**:

1. Can the old system/binary start safely?
2. Can data be recovered accurately without losing or duplicating writes created on the new system?

### 27.1. Why Keeping the Old Image Alone Is Insufficient

Older Redis may reject newer RDB/AOFs. Older modules may fail to decode new data. Older Java apps may fail to decode new serializer formats. Rolling back solely by switching image tags **risks data loss**.

### 27.2. Rolling Back to a Pre-Cutover Backup

This works when RPO tolerates losing writes between cutover and rollback, or when an event log/replay restores them.

Define the **write freeze/quiesce boundary**, operation IDs, consumer group positions, and post-recovery reconciliation steps.

### 27.3. Dual-Write Is Not Automatically a Transaction

Writing A then B consists of two independent calls that can succeed partially. A network glitch between them creates divergence. Safe dual-write requires idempotency, versioning, reconciliation, queues/outboxes, and runbooks for one-sided failures.

### 27.4. Feature Flags for New Schemas/Commands

Keep commands/formats unrecognized by the old version **disabled** during the rollback window if architecture allows. Note this still does not guarantee RDB format rollback if the new Redis changed encodings upon saving—test empirically.

### 27.5. Conditions to Close the Rollback Window

Declare the rollback window closed only when:

- Post-upgrade backups pass restore tests.
- Data reconciliation passes acceptance.
- Java clients and modules are stable.
- SLOs/monitoring hold within thresholds over the target period.
- Target disaster recovery plans are updated.
- Responsible owners accept the changed downgrade risk posture.

## 28. Compatibility-Verified Redis Upgrade Runbook

This is a **process framework**, not production commands to copy verbatim. Adapt for topology, provider, versions, data criticality, and operational permissions.

### 28.1. Preflight: Lock Scope and Artifacts

~~~text
Source Redis + module versions:
Target Redis + module versions:
Old/new Java clients and serializers:
Standalone/Sentinel/Cluster topology:
Services and key groups affected:
Maintenance window and availability requirement:
Latency SLO, RPO, and RTO:
Rollback owner, incident commander:
Target build and backup tool checksums:
~~~

Record only non-sensitive details; never include passwords or tokens in reports.

### 28.2. Check Commands, Modules, and Config

On source and **test** target Redis:

~~~bash
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO replication
redis-cli MODULE LIST
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO XREADGROUP
redis-cli COMMAND INFO FCALL
~~~

Where introspection commands are blocked by version/ACL, record **NOT TESTED** and use vendor-supported verification. Never weaken production ACLs just to run checks.

### 28.3. Immutable Pre-Upgrade Backup

Take snapshots via a supported method. For RDB, verify a complete file; for multi-part AOF, preserve manifest and referenced files. For Cluster, cover all shards and assess cross-shard consistency.

Also back up module binaries/configs and Java serializer contracts, with checksums, access controls, and off-domain copies.

### 28.4. Restore Drill

Boot the target server against a **copy in an isolated environment**. Inspect startup logs, `INFO persistence`, key counts, sample values/`TYPE`/`PTTL`, Stream PELs, module queries, and Java contract tests.

### 28.5. Staging Regression/Failover

Execute:

- Core commands/options, RESP2/RESP3.
- ACL/TLS and module commands.
- Redis Cluster same-slot and `MOVED`/`ASK`.
- Sentinel/Cluster failover in staging per approved workflow.
- RDB/AOF restart/recovery.
- Performance/cold-cache/module index rebuilds.
- Rollback drill and post-cutover write reconciliation.

### 28.6. Go/No-Go

Never cut over if critical tests fail or data recovery is unverified. Every `PASS` requires exact versions, expected vs. observed outcomes, and evidence.

### 28.7. Controlled Cutover

- Establish data checkpoints and track in-flight writes.
- Upgrade via the tested strategy; never mix ad-hoc resharding and module migrations.
- Run Java smoke tests on live paths.
- Keep new features off while fleet versions are mixed.
- Monitor command errors, ACLs, serializers, network, replication, p99, and restore readiness.

### 28.8. Approved Rollback Execution

On critical failures, halt rollout and run the rehearsed rollback. **Never simply start old Redis binaries against a new data dir** unless format compatibility is verified. Account for post-cutover writes, RPO, and replay/dedup.

### 28.9. Post-Upgrade

Once the new system stabilizes:

- Capture a fresh snapshot and test-restore it.
- Reconcile any lingering data drift.
- Lock running Java/Redis/module versions.
- Update exporters, alerts, runbooks, and on-call docs.
- Close the rollback window upon owner sign-off.

## 29. Post-Upgrade Error Classification Table

| Error / symptom | Root cause category | Investigation path |
| --- | --- | --- |
| **ERR unknown command** | Missing or disabled command/module/option | `COMMAND INFO`, `MODULE LIST`, version |
| **NOPERM** | Missing ACL permission | Effective ACL, client identity |
| **NOAUTH/WRONGPASS** | Wrong auth/secret/config | TLS/ACL/credentials |
| **MOVED/ASK** | Cluster routing/topology | Slot ownership, driver |
| **CROSSSLOT** | Keys in one command span slots | `CLUSTER KEYSLOT`, hash tags |
| **TRYAGAIN** | Slot migrating | Migration state, bounded retry |
| **NOSCRIPT** | Missing Lua script cache | Script load/`EVAL` fallback |
| **Function not found** | Missing function library | `FUNCTION LIST`, deploy |
| **WRONGTYPE** | Wrong schema or value serializer | `TYPE`, migration mapping |
| **RDB unsupported version** | Newer RDB unreadable by runtime | Target version, `redis-check-rdb` on copy |
| **AOF manifest/load error** | Missing/inconsistent base/incremental | Manifest, snapshot, `redis-check-aof` |
| **Module type load failure** | Missing/incompatible decoder | Module version, logs |
| **JSON/FT/TS unknown** | Missing module command capability | Distribution/provider support |
| **Java deserialization exception** | Client codec/schema/RESP mismatch | Old/new client contract |
| **Changed TTL** | `SET` dropped expire, wrong backup TTL policy | `TTL`/`PTTL` and write paths |
| **Data mismatch** | Expired data, snapshot skew | Restore timeline/parity |
| **p99 spike** | Driver, network, indexes, fork, encoding | Java/Redis/OS metrics |
| **Lost writes on rollback** | Snapshot older than cutover | Replay/reconciliation/RPO |

### 29.1. Never "Fix" by Deleting Production Keys

If module keys fail to load, never delete them just to bypass errors. Preserve corrupted AOF originals rather than running `--fix` on the sole copy. Java decode errors do not justify `FLUSHDB`/`FLUSHALL`: rebuild only when all data is verified rebuildable cache under an approved procedure.

### 29.2. Infinite Retries Never Fix Compatibility

Unknown commands, `NOPERM`, and `CROSSSLOT` require fixing capabilities, ACLs, or key design. Retry storms add load and can amplify side effects when errors actually reflect timed-out replies.

### 29.3. Log Minimal Diagnostics Without Leaking Data

Log command name, node, version, module versions, error class, trace ID, and timestamp. Never print secret payloads, session tokens, or PII key names onto shared dashboards.

### 29.4. Module Query Errors Are Not Necessarily RDB Corruption

Module keys may have restored while indexes are still rebuilding or query analyzers changed. Separate **data restore**, **index readiness**, and **query contracts** before intervening.

## 30. Case Study A: Java + Streams + RedisJSON + Search

A Java service uses:

~~~text
cache:profile:{userId}     -> String, 10-minute TTL
stream:orders              -> Stream + consumer group
profile:json:{userId}      -> RedisJSON-native values
search:profile             -> Search index
~~~

The team wants to upgrade Redis server, modules, and the Java client in a single maintenance window.

### 30.1. Risks to Isolate

- New Java serializer might not read old String cache values.
- Stream entries exist while consumer PEL/last-delivered IDs may need reconciliation.
- Target RedisJSON module binary/data format may be incompatible.
- Search indexes may need rebuilding or alter query analyzers/scoring.
- RESP3 may alter raw reply representations.
- New Java client may send commands not yet live on all Redis nodes.
- AOF backup copies might omit the manifest or incrementals.
- Old rollback image cannot read target data formats.

### 30.2. Test Matrix

| Area | Fixture | Acceptance |
| --- | --- | --- |
| Cache | Unicode Strings, TTLs, missing keys | Byte/TTL parity |
| Stream | Pending + acked messages | PEL, IDs, group offsets |
| JSON | Nested objects/nulls/numerics/paths | Query parity |
| Search | Full-text/tag/numeric/vector queries | Result parity and index readiness |
| Java | Old data → new codec | Decode PASS |
| App rollback | New data → old codec if needed | Decode PASS or migration |
| RDB | Restore on isolated target | Zero errors + invariants |
| AOF | Manifest/base/incremental snapshot | Load + parity |
| Cluster failover | Replica test promotion | Routing/correctness |
| Performance | Representative workload | p99/CPU/RAM budget met |

### 30.3. Architectural Decision

Caches are rebuildable; Streams holding un-acked work cannot be treated as cache. Rolling back to an older snapshot risks losing or duplicating recent messages; rely on event sources, idempotency, and reconciliation.

### 30.4. Never Treat PING as Sole Criterion

`PING` succeeding tests neither module decoding, Search indexing, Redis Functions, consumer groups, nor Java serializers. Go/no-go must rely on end-to-end workflows.

## 31. Case Study B: Self-Hosted Redis to Managed Service

Source is self-managed Redis with custom-installed modules; target is managed Redis whose capabilities and permissions are governed by the provider.

### 31.1. Assumptions That Easily Break

- Being able to run `MODULE LOAD` arbitrarily on target.
- Provider supporting exact `JSON.GET`/`FT.SEARCH`/`TS.MRANGE`.
- Direct read access to `appendonlydir`.
- Shell access to pull AOF/RDB files.
- Permission to run `CONFIG SET`/`BGREWRITEAOF`.
- Identical Redis Cluster node endpoint access as source.
- Pinning arbitrary minor patch versions or module binaries.

### 31.2. Verification Workflow

1. Obtain provider-supported versions and feature/command matrices.
2. Provision a test instance directly on the target provider.
3. Test module commands with fixtures and effective ACLs.
4. Confirm supported import/export/snapshot mechanisms.
5. Test Java DNS/TLS/auth/topology routing.
6. Compare key/value/TTL parity and module query results.
7. Measure cross-AZ/region RTT, bandwidth, and module index rebuild time.
8. Drill rollback without requiring provider filesystem access.
9. Record provider-specific limitations in the compatibility matrix.

### 31.3. Choosing a Data Migration Path

If the provider lacks compatible RDB/AOF import, you may need **application-level data migration** with a source of truth, versioning, and controlled write cutover. For module data, rebuild indexes or convert through intermediate formats using only verified procedures.

### 31.4. Managed Does Not Equal Automatically Compatible

Even sharing the Redis name, distributions, module packaging, and provider APIs can diverge sharply. **Test on the exact target environment** rather than upgrading a local Redis container and declaring PASS.

## 32. Hands-On Labs on Lab/Staging Redis

Run strictly on **local or staging Redis dedicated to labs**, using synthetic data. Never modify configs, modules, topology, or delete files on production Redis for exercises.

### Lab 1 — Accurate Version Inventory

~~~bash
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO replication
redis-cli MODULE LIST
~~~

Record version, role, persistence mode, module versions, and unavailable fields. If `MODULE LIST` is restricted, mark **NOT TESTED** rather than assuming zero modules.

### Lab 2 — Command Availability and Option Semantics

~~~bash
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO SET
redis-cli COMMAND INFO FCALL
redis-cli COMMAND INFO XAUTOCLAIM
~~~

Across different lab Redis versions, compare command availability and test **the exact options** used by your app. Why does `COMMAND INFO SET` existing not guarantee every `SET` option works?

### Lab 3 — Unknown Command vs. NOPERM

On a test Redis with two ACL roles, block one role from an existing command and test an unsupported command as well. Distinguish `NOPERM` from `unknown command` and state remediation.

### Lab 4 — RESP2, RESP3, and Reply Types

Using independent connections supporting **`HELLO 2`** and **`HELLO 3`** on test Redis, test missing `GET`, `HGETALL`, and a collection-returning command. Compare raw protocol replies against normalized Java API outputs.

### Lab 5 — TTL, SET, and KEEPTTL

~~~bash
redis-cli SET lab:upgrade:key alpha EX 120
redis-cli TTL lab:upgrade:key
redis-cli SET lab:upgrade:key beta
redis-cli TTL lab:upgrade:key
~~~

Then on a lab Redis supporting `KEEPTTL`, test `SET ... KEEPTTL` and measure `PTTL`. Explain how a Java code edit can inadvertently make sessions never expire.

### Lab 6 — Real RDB Restore

Create sample data covering String, Hash, Set, ZSet, Stream, and TTLs. Take an RDB backup per lab steps, make a copy, verify with `redis-check-rdb`, then restore into a **separate** Redis with a clean data directory. Reconcile `TYPE`, values, TTLs, and logs.

### Lab 7 — Multi-Part AOF

On a Redis 7+ lab with multi-part AOF, inspect manifest/base/incremental files and draw their dependency graph. Explain why copying a single incremental file is not a backup. Restore only from a **consistent snapshot** in a second environment.

### Lab 8 — Binary-Safe DUMP/RESTORE

Use a binary-safe Java client to `DUMP` a dummy key and `RESTORE` to another Redis version (if available). Read TTL/deadlines and report any version/serialization errors. Never copy binary payloads via terminal clipboard text.

### Lab 9 — Modules and Query Parity

If your lab includes RedisJSON, Search, or TimeSeries, create fixtures and save baseline queries. Test restoring on a compatible target lab and compare JSON paths, index results, and TimeSeries aggregation/retention. If modules are absent, record **NOT APPLICABLE** rather than `PASS`.

### Lab 10 — Streams / Consumer Group PEL

Create a Stream/group on lab Redis, read a message without `XACK`, back up, and restore per procedure. Compare `XINFO GROUPS`, `XPENDING`, IDs, and delivery counts; test `XACK` to confirm workflow recovery.

### Lab 11 — Java Serializer Migration

Write data with the old codec and read with the new codec. Include fixtures with Unicode, JSON null/numeric boundaries, binary payloads, and schema versions. If Java rollback is needed, test the old codec reading new writes.

### Lab 12 — Same-Slot Redis Cluster

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:{42}:a'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:{42}:b'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:{99}:c'
~~~

Confirm the first two keys share a slot while a different key tag is **not guaranteed** to land in a different slot due to CRC collisions. Test same-slot and cross-slot `MGET` after verifying actual slots.

### Lab 13 — Java Retries/Redirects During Failover

On an isolated Cluster/Sentinel staging setup, simulate failover via authorized procedures. Measure retries, timeouts, `MOVED`/`ASK`, connection lifecycles, and data correctness—not just reconnection time.

### Lab 14 — Rollback Rehearsal

After a simulated cutover, execute 10 more write operations. Restore from the pre-upgrade backup onto an isolated old Redis. Compute actual RPO and propose an event log/replay or reconciliation mechanism to protect post-backup writes.

### Lab 15 — Go/No-Go Matrix

Build a table covering commands, RESP, modules, RDB/AOF, Streams, TTLs, Java serialization, ACLs, Cluster, and rollback. Assign `PASS`/`CONDITIONAL`/`BLOCKED` with evidence. Pick one critical blocker and explain why it halts cutover.

### Lab 16 — Full Upgrade Rehearsal

Author a mini-runbook covering inventory, backup, restore, integration tests, canary, latency benchmarks, failover drill, rollback, and post-checks. Submit secret-redacted logs, data parity results, and at least one untested limitation.

## 33. Self-Assessment Questions

1. Why does a Redis binary starting cleanly not prove application compatibility?
2. How does command compatibility differ from RDB format compatibility?
3. Why are upgrade and downgrade paths asymmetric?
4. What does `COMMAND INFO` help verify?
5. Does `COMMAND INFO SET` existing prove every `SET` option works?
6. Does `MODULE LIST` prove module RDB data loads cleanly?
7. How does `ERR unknown command` differ from `NOPERM`?
8. Which notable reply types does RESP3 introduce?
9. Why does a Java driver using a RESP2 parser not automatically understand every RESP3 reply?
10. Why does Redis storing raw bytes make serializer compatibility an issue?
11. How can changing a key serializer shift Cluster hash slots?
12. Why does sharing a primary not guarantee `MGET` keys share a slot?
13. Does driver scatter–gather provide cross-shard transaction atomicity?
14. Can RDB hold TTLs and module data types?
15. Why shouldn't you hand-edit RDB headers so older Redis accepts them?
16. Does `redis-check-rdb` passing prove Java data parity?
17. What components comprise multi-part AOF in Redis 7+?
18. Does `BGREWRITEAOF` automatically emit a backward-compatible format?
19. How does `redis-check-aof --fix` risk data loss?
20. Does `DUMP` preserve TTL in a way `RESTORE` uses automatically?
21. What does `RESTORE` with `ttl=0` mean?
22. Why must you never copy/paste `DUMP` binary payloads via terminal text?
23. What do module data types in an RDB require on target Redis?
24. How does module binary ABI differ from module data serialization?
25. How does a RedisJSON-native value differ from a String containing JSON?
26. Why must Search index rebuilds factor into RTO?
27. For TimeSeries, which retention/compaction rules need testing?
28. How do Bloom filter false-positive rates relate to compatibility?
29. Why are Stream PELs critical when restoring message processing?
30. Can Lua `EVALSHA` hit `NOSCRIPT` after a restart?
31. Can Redis Functions/libraries be missing on the target?
32. Why can TTL cause post-restore key counts to be lower than at snapshot time?
33. How do you distinguish legitimate TTL expiry from corruption?
34. Why might an older rolled-back Java app fail to read values written by the new Java app?
35. During rolling app upgrades, what old-read/new-write contract is needed?
36. Why measure memory footprint and p99 after upgrading?
37. What extra checks does Redis Cluster require compared to standalone?
38. Does a Sentinel failover test prove downgrade format safety?
39. Which writes can a pre-upgrade backup rollback lose?
40. Does dual-write guarantee atomicity or exactly-once?
41. When does enabling new features make rollback harder?
42. Why record exact module versions and container image digests?
43. Why never copy active AOF files sequentially on live production?
44. Which go/no-go gates are critical for important data?
45. How do you test RedisBloom behavior post-migration?
46. Why are `PING` and TCP connection checks insufficient?
47. Should `CROSSSLOT` or `unknown command` be retried indefinitely?
48. Why can managed Redis differ from self-hosted even within the same major version?
49. What evidence must a good restore drill preserve?
50. When is cold-cache rebuild better than file-level restore?

## 34. Summary: Pre-Version-Change Compatibility Checklist

To safely evaluate a Redis upgrade, answer all eight questions thoroughly:

1. **Are commands/options supported?** Check `COMMAND INFO`/`DOCS`, module commands, and real code paths.
2. **Do clients/protocols parse replies properly?** Test RESP2/RESP3, Java serializers, null/map/array, and error handling.
3. **Are data backups restorable?** Test RDB, multi-part AOF, and `DUMP`/`RESTORE` on the exact target build.
4. **Are modules fully compatible?** Binary loading, command APIs, serialized data, and index/query semantics.
5. **Are TTLs/Streams and complex types business-accurate?** Check PELs, ZSet scores, JSON paths, Search readiness, and expiry deadlines.
6. **Are topology and security intact?** Cluster slots, Sentinel failover, ACLs, TLS, and retry routing.
7. **Does performance meet SLO?** p99 latency, RAM, CPU, disk, network, indexing, and cold-cache refill.
8. **Is rollback genuinely executable?** Never assume old Redis reads new files; protect or reconcile post-cutover writes.

**Key takeaway:** **Redis compatibility spans server version, commands/options, Java clients/protocols, persisted data, modules, and topology.** A passing `GET`, a `PONG` from `PING`, or an existing backup file does not prove an upgrade is safe. Rely on a **compatibility matrix**, **isolated restores**, **integration tests**, **go/no-go gates**, and **rollback drills accounting for new writes**.

Official references: [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [Redis protocol specification](https://redis.io/docs/latest/develop/reference/protocol-spec/), [COMMAND INFO](https://redis.io/docs/latest/commands/command-info/), [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [DUMP](https://redis.io/docs/latest/commands/dump/), [RESTORE](https://redis.io/docs/latest/commands/restore/), and [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/).
