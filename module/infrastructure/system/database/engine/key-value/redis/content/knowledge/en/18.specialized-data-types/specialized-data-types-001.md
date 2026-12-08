# Identifying Integration Capabilities and Extensions by Redis Environment

Not every Redis server supports the same command set or the same data types. A Java application might run fine with `GET`, `HSET`, and `XADD` in a development environment, yet fail to call `JSON.SET`, `FT.SEARCH`, `BF.ADD`, or `TS.ADD` when deployed to a managed Redis service. Conversely, a system with Search or a vector index in production might require additional memory, permissions, and backup procedures that the test environment has never verified.

In the **Specialized Data Types** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, this lesson focuses on **identifying integration capabilities and extensions by environment**: investigating the actual capabilities of the connected Redis instance, evaluating the suitability of each data structure, verifying version and permission dependencies, and deciding whether to use a specialized feature or an alternative approach. The goal is not to memorize a list of modules, but to build an **evidence-based evaluation process** before depending on them in a Java service.

The examples use Redis core, Redis Search/Query Engine, JSON, Bloom Filter, and Time Series commands. **Extended features may not be installed in your environment.** Do not run test write commands on production Redis; perform smoke tests only in an authorized test namespace.

**Learning outcomes:**

1. Distinguish Redis core features from add-on capabilities that depend on distribution, module, version, license, or provider.
2. Gather evidence from `INFO`, `COMMAND INFO`, `MODULE LIST`, `ACL WHOAMI`, and appropriate scope-checking commands.
3. Build an `environment × capability` matrix for development, staging, production, and different regions/clusters.
4. Verify the **actual read/write** capability of JSON, Search, Bloom, Time Series, and vector indexes instead of relying solely on version names.
5. Evaluate Redis Cluster, replication, AOF/RDB, backup/restore, Java clients, security, and latency.
6. Design feature detection, fallbacks, migration, rollback, and compatibility testing before deployment.

## 1. Why Is "Using Redis" Not Enough to Infer Capabilities?

Two endpoints can both be called Redis yet differ significantly:

- **Self-managed Redis**: the operations team decides the Redis build, configuration, add-on modules, command permissions, and upgrade cycle.
- **Distributions with built-in features**: some versions/packages provide JSON, Search, or specialized structures without loading separate modules in the traditional way.
- **Managed Redis**: the provider decides features, service tiers, deployment regions, command restrictions, versions, and module loading capabilities.
- **Redis Cluster/replica**: the same application may connect to a primary, replica, or proxy, leading to differences in write permissions, routing, and multi-key command support.
- **CI or test container environments**: often have only minimal Redis core, unlike production.

Therefore, a statement such as "Redis supports vector search" is only meaningful when it specifies **which endpoint, which version and distribution, which features are enabled, which account has permissions, and which client can use it**.

### 1.1. Four Capability Verification Questions

For each capability, you need to answer:

1. **Is it present?** Are the required commands and engine registered/supported by the server?
2. **Is it permitted?** Does the service account have permission to run the commands and access the related keys/indexes?
3. **Is it usable?** Do the commands work properly with your data types, schema, Redis Cluster, test data, and actual Java client?
4. **Is it operable?** Does it meet latency, memory, durability, backup/restore, failover, and cost constraints?

Only when all four layers pass requirements should a capability be considered **production-ready**.

## 2. Classifying Specialized Structures

Before installing additional components, you need to know what is already in Redis core and what usually depends on extended capabilities.

| Data need | Structure or feature | Example commands | Conditions to verify |
| --- | --- | --- | --- |
| Key–value/cache | String, Hash | `SET`, `GET`, `HSET` | Redis core, version, ACL |
| Sets/identifiers | Set, Sorted Set, List | `SADD`, `ZADD`, `LPUSH` | Redis core |
| Event streams and consumer groups | Streams | `XADD`, `XREADGROUP` | Supported core version and permissions |
| Flag bits and packed counters | Bitmap, Bitfield | `SETBIT`, `BITFIELD` | Redis core and offset limits |
| **Approximate** distinct counting | HyperLogLog | `PFADD`, `PFCOUNT` | Redis core |
| Geographic points on Sorted Set | Geospatial | `GEOADD`, `GEOSEARCH` | Redis core, command version |
| Path-based JSON documents | JSON | `JSON.SET`, `JSON.GET` | JSON capability per deployment |
| Full-text/field search | Search / Query Engine | `FT.CREATE`, `FT.SEARCH` | Search capability, schema, index |
| Vector similarity search | Vector index in Search | `FT.CREATE ... VECTOR`, `FT.SEARCH ... KNN` | Search with vector support, embedding data, index |
| Bloom/Cuckoo filter | Probabilistic filter | `BF.ADD`, `BF.EXISTS`, `CF.ADD` | Appropriate Bloom capability |
| Count-Min Sketch/TopK/T-Digest | Approximate analytics | `CMS.INCRBY`, `TOPK.ADD`, `TDIGEST.ADD` | Provided statistical functionality |
| Time-series metrics | Time Series | `TS.CREATE`, `TS.ADD`, `TS.RANGE` | Time Series capability, retention/downsampling |
| Server-side logic | Lua, Redis Functions | `EVAL`, `FUNCTION` | Redis core by version, ACL, operational policy |

**Note:** `GEOADD` and the `GEO` field type of Redis Search are **two different mechanisms**. Similarly, `PFADD` of HyperLogLog is a core feature and is not `BF.ADD` of Bloom Filter. Do not lump everything into a single "module" category just because the names resemble specialized structures.

### 2.1. Distribution- and Version-Dependent Features

Historically, Redis had modules such as RedisJSON, RediSearch, RedisBloom, and RedisTimeSeries, often packaged together with Redis Stack. Newer Redis releases may integrate some of these features differently than before. Product names, packaging, and support may change.

Therefore:

- Do not take the **Redis core version name** as sufficient proof that `FT.SEARCH` or `TS.CREATE` is ready.
- Do not take an empty `MODULE LIST` result as definitive proof that the server **does not have** directly integrated features.
- Do not take "Redis Stack" or "Redis compatible" in marketing documentation as a guarantee that every subcommand, dialect, and index type is supported.
- Do not assume modules can be loaded manually in a managed service; many providers restrict this operation.

**The ultimate source of truth** is the actual endpoint together with command check results, permissions, a corresponding smoke test, and the support documentation of the distribution/provider.

## 3. Defining a "Capability" More Clearly Than a True/False Boolean

Storing only `hasSearch=true` easily leads to wrong decisions: the server has the `FT.SEARCH` command, but the application account lacks permission to create indexes; Search works on Hash but does not support JSONPath or HNSW vectors; or the command exists on the primary, but the proxy client you use cannot route it.

An evaluation record should have the following dimensions:

| Attribute | Example | Why it matters |
| --- | --- | --- |
| `environment` | `dev`, `staging`, `prod` | Do not infer prod results from dev |
| `endpoint/role` | Primary via cluster-aware client | A replica may not allow writes |
| `redisVersion` | Obtained from `INFO server` | Some syntax only appears starting from certain versions |
| `distribution/provider` | Self-host, managed, build with Query Engine | Affects features and support contracts |
| `capability` | `search.text`, `search.vector.hnsw` | Avoid merging multiple feature levels under one name |
| `commandRegistered` | Yes/no/unknown | Command exists on the server |
| `commandAuthorized` | Yes/no/unknown | Command may be blocked by ACL |
| `smokeResult` | PASS/FAIL/SKIPPED | Whether actual behavior has been tested |
| `clientCompatibility` | Lettuce + verified module adapter | Server having the command is not enough |
| `operationalApproval` | Memory/backup/failover verified | Avoid going live without an operational plan |
| `checkedAt` | Evaluation timestamp | Upgrades/failovers can make results stale |

### 3.1. Do Not Use a Single Boolean Flag for All States

At minimum, distinguish:

- **`SUPPORTED`:** the required commands and behaviors have been verified with the application account.
- **`UNAVAILABLE`:** the feature genuinely does not exist or is not provided.
- **`FORBIDDEN`:** the feature may exist, but the account or endpoint policy denies usage.
- **`INCOMPATIBLE`:** the command exists, but the version, dialect, index type, cluster, or client does not meet requirements.
- **`UNKNOWN`:** insufficient evidence (for example, a managed service locks down `COMMAND` permissions and does not allow smoke tests).

A network error or timeout during verification **must not automatically be turned into `UNAVAILABLE`**. That may be a connectivity/resource issue and needs separate investigation.

## 4. Initial Inventory Process Using redis-cli

First, connect to the exact **endpoint and identity** that the application actually uses. The examples below assume `redis-cli` is already configured securely with URI/TLS/credentials from the environment; do not put passwords into shell history or documentation.

```bash
redis-cli PING
redis-cli INFO server
redis-cli INFO replication
redis-cli INFO persistence
redis-cli ACL WHOAMI
```

Results that should be recorded:

- `redis_version` and build details from `INFO server`.
- Current role as primary/replica and related replication configuration.
- Whether AOF/RDB is enabled according to configuration and persistence status.
- Actual ACL username (if the server permits viewing it).
- Whether the Redis endpoint goes through a proxy or load balancer, and whether Java connections follow that same path.

**Potential limitations:** managed services/ACLs may block `INFO`, `ACL WHOAMI`, or sensitive information sections. A `NOPERM` error alone does not prove Redis does not support a feature; it only indicates the current probing session lacks permission.

### 4.1. Checking Registered Commands

```bash
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO XADD
redis-cli COMMAND INFO JSON.SET
redis-cli COMMAND INFO FT.CREATE
redis-cli COMMAND INFO FT.SEARCH
redis-cli COMMAND INFO BF.ADD
redis-cli COMMAND INFO TS.CREATE
redis-cli COMMAND INFO TS.ADD
```

In common versions, `COMMAND INFO` returns metadata for registered commands; for missing commands, the corresponding entry may be **nil/null/empty**. The display format varies by RESP and client version.

**Do not confuse three outcomes:**

1. **Command does not exist:** the server has not registered the queried command name.
2. **`NOPERM` or metadata query error:** insufficient permission to inspect; cannot conclude capability yet.
3. **Command exists:** only proves metadata has the command; you still need to verify ACLs, version syntax, data types, and actual behavior.

If a provider renames/hides a command or a proxy does not expose full metadata, `COMMAND INFO` may not be the final verification.

### 4.2. Viewing Modules When the Environment Allows

```bash
redis-cli MODULE LIST
```

When supported, the response can show loaded modules along with name and version information. However:

- Not all modern features are required to appear as a **loadable module**.
- Managed Redis may block `MODULE LIST`.
- A module being present does not guarantee it has the **subcommand or index schema** the application requires.
- Do not run `MODULE LOAD`/`UNLOAD` for a "quick test" in production; this is an operationally risky operation and usually requires high privileges.

### 4.3. Checking Redis Cluster According to Deployment Type

```bash
redis-cli CLUSTER INFO
redis-cli CLUSTER SLOTS
```

On standalone, `CLUSTER INFO` may return an error because cluster mode is not enabled. This is not an error if the application **does not use Cluster**. With Redis Cluster, you must confirm the Java client handles slot routing and failover; do not infer from a successful `PING` that all multi-key commands will work.

## 5. Safe Three-Tier Verification

To avoid misdiagnosis, proceed in ascending order of mutability:

**Tier 1 — Non-mutating:** `INFO`, `COMMAND INFO`, `MODULE LIST`, version and configuration details, provider documentation.

**Tier 2 — Bounded reads:** inspect existing test schemas/indexes, read permissions, and query parsing; avoid sending unbounded `FT.SEARCH *` against a large production index.

**Tier 3 — Write smoke test in a lab namespace:** create a small JSON document, a lab Search index, a small Bloom filter, or a small Time Series and read it back. Do this only when authorized and with a cleanup process for the exact **lab keys/indexes**, never using `FLUSHDB` or broad prefix deletions.

Workflow:

```mermaid
flowchart TD
    A["Identify endpoint, role, and account"] --> B["Read version, distribution, topology"]
    B --> C["COMMAND INFO: commands and metadata"]
    C --> D{"Clear result?"}
    D -->|No| E["UNKNOWN: check ACL/provider"]
    D -->|Yes| F["Verify permissions and required syntax"]
    F --> G["Small smoke test in lab namespace"]
    G --> H{"Correct behavior and results?"}
    H -->|No| I["FORBIDDEN/INCOMPATIBLE/FAIL"]
    H -->|Yes| J["Benchmark + backup/failover + Java integration"]
    J --> K["APPROVED for specific environment"]
```

Do not skip handling `UNKNOWN` by **assuming a feature exists or does not exist by default**. You can choose a safe alternative or defer depending on the feature until evidence is gathered.

## 6. JSON Scenario: Is Hash Enough or Do You Need JSON?

Redis Hash fits flat fields well. When data contains arrays, nested objects, or requires JSONPath operations, the JSON capability may be appropriate:

```json
{
  "id": 42,
  "profile": {
    "name": "Lan",
    "language": "vi"
  },
  "tags": ["java", "redis"]
}
```

### 6.1. Testing JSON Capability in the Lab

**Run only if `COMMAND INFO JSON.SET` shows the command exists and the account is permitted to write lab keys:**

```bash
redis-cli JSON.SET lab:cap:json '$' '{"id":42,"profile":{"name":"Lan"},"tags":["java","redis"]}'
redis-cli JSON.GET lab:cap:json '$.profile.name'
redis-cli JSON.GET lab:cap:json '$'
```

Expected result: the data is stored as JSON and `JSON.GET` can read the path properly. Check the response structure according to **JSONPath and version**; querying `$.profile.name` may return an array of matching values, unlike `HGET` returning a single string.

Do not run `TYPE key` and expect the literal string "json" on every Redis build with integrated features; internal data type representation or reporting may vary by implementation.

### 6.2. When Should You Keep Hash?

- Data is small and **flat**: Hash is easy to read/write with `HGET`/`HSET`.
- You need independent updates to specific fields without actually needing arrays/objects.
- Your Java client, migrations, and operational tools already support Hash well.

Choose JSON when structural and path benefits outweigh memory, serialization, and operational costs. Do not convert every Hash to JSON just because a new environment allows `JSON.SET`.

## 7. Search and Vector Scenario: Verifying Multiple Capability Levels

Search lets you index documents from HASH/JSON and filter by `TEXT`, `TAG`, `NUMERIC`, and `GEO` fields; vector indexes enable similarity queries with embeddings when the corresponding feature is supported.

**Do not equate the levels:**

1. `FT.SEARCH` is present.
2. `FT.CREATE` is permitted to create indexes.
3. Indexing `ON HASH` or `ON JSON` works properly.
4. The fields/filters used by the application are supported.
5. `VECTOR` with the algorithm (`FLAT`, `HNSW`, or supported type) and embedding type is supported.
6. `KNN`, dialect, parameter binding, and vector metrics work with your client and topology.

An endpoint having `FT.SEARCH` **does not automatically guarantee** all six levels are met.

### 7.1. Search Smoke Test on Hash

In a **dedicated lab** with Search and index creation permissions:

```redis
FT.CREATE idx:lab:cap ON HASH PREFIX 1 "lab:cap:search:" SCHEMA title TEXT category TAG price NUMERIC SORTABLE
HSET lab:cap:search:1 title "Redis basics" category "database" price 120
HSET lab:cap:search:2 title "Java Redis client" category "java" price 180
FT.SEARCH idx:lab:cap "@category:{java}" RETURN 2 title price LIMIT 0 10
FT.INFO idx:lab:cap
```

Expected to find document `lab:cap:search:2`. If `FT.CREATE` succeeds but `FT.SEARCH` returns no results:

- Check whether `PREFIX` matches the key names.
- Check the `category TAG` schema and source data.
- Check index build/backfill, permissions, and Search dialect.
- Avoid assuming instant indexing in every architecture without verifying.

### 7.2. What Needs to Be Verified for a Vector Index?

**Syntax illustration** example, run only when the engine supports the corresponding vector index:

```redis
FT.CREATE idx:lab:vector ON HASH PREFIX 1 "lab:cap:vector:" SCHEMA embedding VECTOR HNSW 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
```

This snippet declares a three-dimensional vector using `FLOAT32` and cosine distance. To actually add a document, the `embedding` field must contain a **binary byte sequence matching the exact type, dimensions, and byte order of the client/engine**. **You cannot pass a CSV string `"0.1,0.2,0.3"` and expect Search to automatically decode it into a FLOAT32 vector.**

Acceptance criteria to verify:

- **Dimensions:** the embedding model returns the exact `DIM` dimension count.
- **Element type:** FLOAT32/FLOAT64 or engine-supported type; do not mix arbitrarily.
- **Metric:** COSINE/L2/IP per the index; score and score direction must be interpreted accurately.
- **Index algorithm:** FLAT or HNSW, index build parameters, and RAM–latency–recall trade-offs.
- **Query syntax/dialect:** Do `KNN` and binary vector parameters work through your client?
- **Update/delete:** when a document is deleted or its embedding changes, is the index updated as expected?
- **Recovery:** do restarts, snapshot/restore, and reshard/failover reliably preserve indexes and data?

If the system only needs TAG/NUMERIC filtering, **do not enable a vector index** thinking it speeds up every Search query. Vector indexes serve a different problem and typically carry significant RAM/CPU costs.

## 8. Bloom Filter and Probabilistic Structures Scenario

A **Bloom Filter** tests whether a value *might already exist* or *definitely does not exist* in the inserted set, with the property that **false positives can occur**. It is suitable when you need to reduce unnecessary queries to a large database and accept re-verifying "may exist" results.

### 8.1. Bloom Smoke Test in the Lab

If `BF.RESERVE`, `BF.ADD`, and `BF.EXISTS` are supported:

```bash
redis-cli BF.RESERVE lab:cap:bloom 0.01 1000
redis-cli BF.ADD lab:cap:bloom user:42
redis-cli BF.EXISTS lab:cap:bloom user:42
redis-cli BF.EXISTS lab:cap:bloom user:missing
```

`BF.RESERVE ... 0.01 1000` requests an initial design with a target false positive rate around **1%** and a capacity of 1,000 elements. These are parameters of the filter, **not a guarantee that outputs will be 100% exact**.

Interpretation:

- `BF.EXISTS ... user:42` returns may exist; for freshly added data, the result is typically `1`.
- `BF.EXISTS ... user:missing` usually returns `0`, but **can still return `1` due to false positives** as the filter accumulates data.
- **Do not use a Bloom Filter alone to deny or grant security permissions**, and do not treat it as a source-of-truth ledger.

A standard Bloom Filter does not support deleting arbitrary members the way Redis Set supports `SREM`. If deletion is needed, evaluate Cuckoo Filter or another architecture along with the false-positive/false-negative trade-offs of deletion.

### 8.2. HyperLogLog Is a Different Feature

Redis core provides `PFADD` and `PFCOUNT` to **estimate the number of distinct elements**, not to check individual ID membership like Bloom:

```bash
redis-cli PFADD lab:cap:hll user:1 user:2 user:2 user:3
redis-cli PFCOUNT lab:cap:hll
```

On small sets, the result is usually close to 3, yet HyperLogLog remains a **statistical estimation** structure. Do not use `PFCOUNT` as the exact source of truth for user counts or revenue requiring reconciliation. It differs from `SCARD` on a real Set because a Set stores all members completely.

### 8.3. Do Not Confuse Estimation Primitives

| Need | Structure to consider |
| --- | --- |
| Check whether an ID is definitely absent, accepting false positives for "may exist" | Bloom Filter |
| Estimate distinct users without needing individual users | HyperLogLog |
| Approximate element frequency counting | Count-Min Sketch |
| Find frequently occurring items | TopK |
| Estimate percentiles/quantiles of a distribution | T-Digest |
| Exact membership and need to list elements | Redis Set |

CMS/TopK/T-Digest choices depend on the specialized functionality actually present on the endpoint. Do not use a single `MODULE LIST` check to assume all `CMS.*`, `TOPK.*`, and `TDIGEST.*` commands are permitted.

## 9. Time Series Scenario: Measurements Over Time

If you need to record temperature, CPU, latency, or device metrics by timestamp, Redis Time Series (when supported by the environment) provides dedicated commands for samples, labels, and certain aggregation/retention policies.

### 9.1. Smoke Test in a Dedicated Namespace

After confirming `TS.CREATE` and `TS.ADD` are present/permitted:

```bash
redis-cli TS.CREATE lab:cap:latency LABELS app demo metric p95
redis-cli TS.ADD lab:cap:latency 1700000000000 12.5
redis-cli TS.ADD lab:cap:latency 1700000001000 13.7
redis-cli TS.RANGE lab:cap:latency - +
```

Two samples have millisecond timestamps and numeric values. The `TS.RANGE` response should contain the two recorded points in chronological order.

**Important differences:**

- `TS.ADD` operates on a specialized time-series key, not adding an entry to a Redis Stream with `XADD`.
- Redis Streams store multiple field–value pairs per entry ID, fitting event logs and consumer groups.
- Redis Time Series targets numeric samples by timestamp, series range queries, and suitable aggregation/retention operations.
- If you only need an updated counter or a few samples, Redis String/Hash/Sorted Set may suffice; do not add complex capabilities without a concrete requirement.

### 9.2. Requirements to Verify

1. **Timestamp policy:** do producers use milliseconds or seconds, and are device clocks trustworthy?
2. **Duplicate timestamp:** when two samples share the same timestamp, is the policy to keep, update, or return an error?
3. **Retention:** purging old samples based on data age, not to be confused with key TTL.
4. **Aggregation/downsampling:** which average, min/max, or rollup rules actually exist on the deployed version?
5. **Labels/cardinality:** millions of distinct series can consume metadata memory even if each series has few samples.
6. **Java client:** returned values are timestamp/value pairs, not by default the same API as `XREADGROUP`.

## 10. Cross-Environment Compatibility Matrix

Do not rely on an unverified matrix like "Redis 8 has everything." Below is an **illustrative template**; cells must be filled with results from **your own system**:

| Capability | Local Redis core | Staging (build with Search) | Managed Prod |
| --- | --- | --- | --- |
| String/Hash/Set/Streams | Verify version/ACL | Requires smoke test | Verify endpoint and permissions |
| Core HyperLogLog/Bitfield/GEO | Check specific commands | Check | Check |
| JSON path | May be missing | May be present | **UNKNOWN** until verified |
| Search TEXT/TAG/NUMERIC/GEO | May be missing | May be present | **UNKNOWN** |
| Vector HNSW/KNN | May be missing | Requires specific check | **UNKNOWN** |
| Bloom/Count-Min/TopK | May be missing | Depends on packaging | **UNKNOWN** |
| Time Series | May be missing | Depends on packaging | **UNKNOWN** |
| Module load or high-privilege config | Depends on host permissions | Depends on policy | Usually managed/restricted |

An **accepted** matrix should record specific statuses with evidence:

```yaml
# Illustrative example of an inventory record; not real machine output.
environment: staging
endpointRole: primary
capabilities:
  redis.streams:
    status: SUPPORTED
    evidence: "COMMAND INFO XADD + smoke XADD/XLEN"
  search.text:
    status: SUPPORTED
    evidence: "FT.CREATE/FT.SEARCH on lab index"
  search.vector.hnsw:
    status: UNKNOWN
    evidence: "Vector index not yet tested with Java client"
  timeseries:
    status: FORBIDDEN
    evidence: "Test account blocked by ACL on TS.CREATE"
```

The information above is only a **structural template**; do not copy hypothetical statuses into production reports. For each real environment, record the check date, server version, client, ACL principal, and test ID so you can re-verify after upgrades.

## 11. Redis Cluster and Managed Services: Constraints to Check

A feature may run on standalone Redis yet fail in a distributed deployment:

- **One key belongs to one hash slot** in Redis Cluster; multi-key core commands typically require the same slot.
- Search/Query Engine has its own distributed query mechanism depending on the distribution; do not assume `FT.SEARCH` always shares the exact same constraints as `MGET` or vice versa.
- JSON or Bloom/TimeSeries use specialized commands; the client must route to the right node and execute multi-key transactions according to the rules.
- Not every replica or read endpoint accepts write commands; a provider's proxy may alter error messages.
- Some managed services restrict `MODULE LOAD`, `CONFIG`, `ACL`, `SCRIPT`, or other administrative commands even when capabilities are pre-enabled.

### 11.1. Key Naming and Hash Tags

Example:

```text
profile:{tenant42}:user:1
profile:{tenant42}:user:2
events:{tenant42}:audit
index:tenant42:products
```

Two keys sharing the same hash tag `{tenant42}` are typically assigned to the same slot. This is useful when a transaction/script **genuinely needs** multi-key operations on the same slot, but concentrating all tenant data into one slot can create a **hot slot**.

Search indexes do not automatically "follow" the hash-tag placement rules of every core key in all distributions. You must test the exact Search commands against your actual managed/cluster topology.

### 11.2. Do Not Infer Application Permissions from Admin Permissions

A `FT.CREATE` that succeeds under an admin account does not mean a least-privilege ACL service account can:

- Call `FT.SEARCH` or `JSON.GET`.
- Create indexes or modify schemas.
- Read all keys under a namespace.
- Access another tenant's data.

Use the **actual service identity** for required read/write probes, and separate bootstrap/migration privileges from runtime privileges.

## 12. Persistence, Replication, and Extension Recovery

This is the prerequisite for a capability to be considered ready for long-term business workloads. Redis has RDB/AOF and replication mechanisms, but each specialized feature has its own way of storing data/indexes and its own restore compatibility requirements.

### 12.1. What Needs Verification?

1. **Persistence:** do RDB/AOF files capture all data of the specialized structures in the distribution you use?
2. **Restore:** does the target Redis build have the matching capability/version to read snapshot/AOF files and reload module data?
3. **Index rebuild:** do Search or vector indexes need to be rebuilt after restore/upgrade, and how long does it take?
4. **Replication/failover:** is the feature supported on all nodes eligible to become primary? After failover, do commands and schemas still work?
5. **Backup portability:** can backups be used when moving from self-hosted to managed, or from a build with modules to a core-only build?
6. **Data loss window:** do fsync and replication settings meet the RPO/RTO required by the business?
7. **Rollback:** if you upgrade to a build with a new capability and write data in a new format, can the old build read it back?

**Do not assume:** just because `SAVE` or `BGSAVE` succeeds, all JSON/vector/TimeSeries data can be restored onto another endpoint lacking the corresponding capability. A **backup → restore → read/query → failover** test is mandatory when that data matters.

### 12.2. For Probabilistic Data

Bloom Filter/Count-Min/HyperLogLog represent **aggregated state**. If the structure is lost or unrecoverable, the application may have to **rebuild from the source of truth**. Answer beforehand:

- Is there an event source or database to rebuild from?
- During rebuild, what fallback can the application use?
- How long does rebuild take, and how does it affect false positive rates or estimation results?
- Do capacity, error rate, and algorithm version parameters need to be stored/restored?

## 13. Java Integration: Check Capabilities Before Choosing a Code Path

In Java, `StringRedisTemplate`/`RedisTemplate`/Lettuce/Jedis support core Redis commands well depending on client version. Handling JSON/Search/Bloom/TimeSeries may require specialized client APIs, sending raw commands, or appropriate adapters.

**A newer Java client version does not "install" commands onto the Redis server.** Conversely, a command existing on the server is not enough if the client does not know how to encode payloads, decode responses, or route Cluster requests.

### 13.1. Example Reading Command Metadata with Spring Data Redis

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisCapabilityProbe {
    private final StringRedisTemplate redis;

    public RedisCapabilityProbe(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    // Returns raw reply for the adapter layer to decode by RESP/client version.
    // This is a metadata probe; it does not prove the service is authorized
    // to execute the actual command on the target key/index.
    public Object inspectCommand(String commandName) {
        if (!commandName.matches("[A-Z][A-Z0-9.]*")) {
            throw new IllegalArgumentException("Invalid command name");
        }
        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "COMMAND",
                utf8("INFO"),
                utf8(commandName)
            )
        );
    }
}
```

Explanation:

- `COMMAND INFO` typically returns a nested structure; a **non-existent** command entry may be represented as null/nil in the array.
- `Object` here is not the final domain model. The adapter needs to decode it according to Lettuce/Jedis/Spring Data and the RESP version in use.
- `NOPERM`, Redis unavailable, connection reset, and timeout exceptions must be distinguished; do not return a blanket `false` for all errors.
- Do not run this probe **on every HTTP request**. Execute it during controlled bootstrap/health checks, cache the result alongside endpoint/version, and refresh upon failover/upgrade.
- For commands with binary data such as `JSON.SET` or vector queries, use the proper serializer/codec; do not send FLOAT32 embeddings as CSV strings.

### 13.2. Interface Decoupling Capability from Business Logic

```java
public interface UniqueVisitorCounter {
    void record(String visitorId);
    long approximateUniqueCount();
}

// When approximate cardinality is needed, PFADD/PFCOUNT (core) can be used.
// When exact membership/user listing is needed, choose a Set/DB design.

public interface SearchGateway {
    java.util.List<String> findProducts(String text, long minPrice,
                                        long maxPrice, int limit);
}

// Factory selects a verified implementation:
// - Redis Search implementation if supported and permitted
// - Database search implementation if equivalent requirements are met
// - Fail fast if no backend satisfies required functionality
```

The strength of this design is that controllers and business services **do not know** whether a specific environment has `FT.SEARCH` or must use database search.

**However, do not build fake fallbacks:** running `KEYS product:*` and loading millions of Hashes into the JVM is not a safe substitute for an indexed full-text query. A fallback must have equivalent business semantics, acceptable resource budget, and acceptable consistency; otherwise, reject the feature or intentionally degrade functionality.

### 13.3. Version Compatibility at Application Startup

The application should have two verification layers:

1. **Required capabilities:** if missing, **do not mark readiness as PASS** for dependent services (e.g., when Search is mandatory).
2. **Optional capabilities:** you can disable secondary features, use a tested fallback, or mark the feature as "unavailable."

Avoid failing open in security/authorization. An unavailable Bloom cache or Search index must never cause the system to **bypass permission checks**.

## 14. Roadmap for Promoting an Extension from Dev to Production

### Phase A — Lock Requirements

Define the real problem, accuracy, data durability, scale, and query frequency:

```text
Requirement: search products by keyword + category + price
Core Redis commands enough? Not suitable for full scans
Option 1: Redis Search      Needs FT.CREATE, FT.SEARCH, index
Option 2: Database search   If already indexed and SLA meets requirements
Required:                   TEXT/TAG/NUMERIC, limit, tenant isolation
Optional:                   vector KNN, GEO
```

### Phase B — Inspect the Environment

Gather command metadata, ACLs, topology, version, and provider support, then run a small smoke test. Record **actuals**, do not fill in based on assumptions.

### Phase C — Testing and Benchmarking

Test:

- Realistic data with schemas/serializers matching production.
- Boundary values, Unicode characters, nested JSON/missing fields, and input errors.
- Concurrent producers updating, deleting/expiring, and modifying indexes.
- p50/p95/p99 latency, index memory, write throughput, and CPU impact.
- Read replica/Cluster routing, restart, failover, and backup/restore.
- Cases where a restricted account is not allowed to create indexes/modules.

### Phase D — Controlled Rollout

1. Create or update indexes/modules with appropriate admin privileges.
2. Ensure the **index is ready** and data is backfilled if needed.
3. Use feature flags/traffic ramps to gradually shift traffic to the new path.
4. Monitor query errors, memory, latency, failover, and business-correct results.
5. Have a rollback plan covering **both code and data/index formats**, not just swapping Java binaries.

### Phase E — Long-Term Operations

Schedule capability re-verification on Redis upgrades, provider changes, tier changes, cluster resizes, ACL updates, or Java client upgrades. Set up alerts when commands begin returning `unknown command`, `NOPERM`, `CROSSSLOT`, or missing-index errors.

## 15. Fallbacks and Deciding Not to Use an Extension

| Desired feature | If available and meets requirements | If unavailable/not permitted |
| --- | --- | --- |
| JSON path | `JSON.SET`/`JSON.GET` with compatible serializer | Hash for flat fields or DB JSON if required |
| Full-text & filters | Redis Search index | Indexed database search; do not scan all of Redis |
| Vector nearest neighbor | Search vector index with suitable metric/scope | Another vector store or disable semantic search |
| Bloom membership | Bloom Filter as a lookup-assist cache | Query source of truth/Redis Set when exactness is required |
| Unique estimation | Redis core HyperLogLog | Batch/DB aggregation when exact/other results are needed |
| Time Series metrics | `TS.*` with retention/aggregation | Monitoring TSDB, Streams/DB as required |
| GEO radius | Redis GEO core or Search GEO | Database spatial index if needed |
| Lua/Functions | Atomic logic with evaluated runtime | Core transactions or DB design with suitable consistency |

**The value of a fallback** does not lie in "the command still runs." It lies in the system **still upholding its business contract**. For instance, returning all products instead of filtering when Redis Search fails is **failing open** on search conditions; if filters involve tenants/permissions, that behavior can cause data leaks.

## 16. Capability Inventory as a Deployment Contract

A **capability contract** for a service can be expressed as:

```yaml
# Template of service requirements, not an inventory result.
service: DATABASE_ENGINE_KEY_VALUE_REDIS
capabilityRequirements:
  redis.core.hash:
    required: true
  redis.core.streams:
    required: true
  redis.search.text:
    required: false
  redis.json:
    required: false
  redis.search.vector.hnsw:
    required: false
  redis.bloom:
    required: false
  redis.timeseries:
    required: false
policies:
  redisAclLeastPrivilege: true
  productionSmokeWrites: false
  backupRestoreVerifiedBeforeLaunch: true
  optionalFeatureMissingBehavior: "disable-or-tested-fallback"
```

This template is **educational material**, not a library configuration or a file generated by the lesson. A specific service can adjust required/optional attributes according to its goals.

### 16.1. Acceptance Checklist

| Question | Required evidence |
| --- | --- |
| Do you know the actual Redis build running? | `INFO server` and provider details |
| Have specific commands been checked? | `COMMAND INFO` or equivalent test |
| Does the runtime account have permissions? | Smoke test with service identity, proper ACLs |
| Are schema and data types accurate? | Lab read/write results, boundary queries |
| Is the Java client compatible? | Integration tests with current library/serializer |
| Do Cluster/replicas work? | Routing/failover/slot tests |
| Are RAM/latency sufficient? | Benchmark + capacity model |
| Does backup/restore succeed? | Trial restore and data read/query |
| Is there a fallback/fail-fast path? | Tests when command missing/NOPERM/unavailable |
| Is there an upgrade/rollback procedure? | Runbook and reproducible test environment |

Whenever any cell lacks evidence, record `UNKNOWN` rather than marking `PASS` by default.

## 17. Lab Exercises on a Redis Lab

The exercises below **do not require** your machine to have every extension. Before each exercise, run write commands only after checking the command, verifying account permissions, and ensuring keys/indexes belong to a test namespace. If a capability does not exist, that is a valid survey finding, **not a reason to alter a production server**.

### Exercise A — Inventory Core Commands and Extensions

```bash
redis-cli PING
redis-cli INFO server
redis-cli COMMAND INFO SETBIT
redis-cli COMMAND INFO PFADD
redis-cli COMMAND INFO XADD
redis-cli COMMAND INFO JSON.SET
redis-cli COMMAND INFO FT.SEARCH
redis-cli COMMAND INFO BF.ADD
redis-cli COMMAND INFO TS.ADD
```

Create a table `Command / Registered? / Authorized? / Smoke tested? / Notes`. Clearly distinguish **command missing**, **permission missing**, and **not yet tested**.

### Exercise B — Check Whether JSON Is Available

If `JSON.SET`/`JSON.GET` are available:

```bash
redis-cli JSON.SET lab:cap:json '$' '{"topic":"redis","difficulty":2}'
redis-cli JSON.GET lab:cap:json '$.topic'
```

Compare with storing similar data using Redis Hash:

```bash
redis-cli HSET lab:cap:hash topic redis difficulty 2
redis-cli HGET lab:cap:hash topic
```

Answer: when data becomes an array of nested objects, what are the benefits and costs of switching to JSON?

### Exercise C — Create a Search Index If Permitted

In a Redis lab supporting Search, run `FT.CREATE`, `HSET`, and `FT.SEARCH` as in Section 7.1. Then change `price` and verify the index result:

```redis
HSET lab:cap:search:2 price 250
FT.SEARCH idx:lab:cap "@price:[200 300]" RETURN 2 title price LIMIT 0 10
```

If Search is unavailable, record `UNAVAILABLE` or `UNKNOWN` per collected evidence; **do not** replace the exercise with `KEYS lab:cap:search:*` on production Redis.

### Exercise D — Compare Bloom and HyperLogLog

If Bloom functionality exists, run the `BF.*` commands in Section 8.1. Regardless of whether Bloom is enabled, in any Redis core environment supporting HLL you can try:

```bash
redis-cli PFADD lab:cap:hll a b c a b
redis-cli PFCOUNT lab:cap:hll
```

Explain why HLL cannot answer "does `a` exist?", and why Bloom cannot be treated as a complete member list.

### Exercise E — Time Series and Recovery

If `TS.CREATE`/`TS.ADD` are present, create a test series as in Section 9.1 and read back with `TS.RANGE`. Based on that result, propose:

- A 7-day sample retention policy and how to measure real retention.
- How to store `tenant`/`metric` labels to avoid excessive cardinality.
- A backup/restore test on a build with the same Time Series capability.

### Exercise F — Java Readiness and Missing Permissions

Ask these questions about your Java system:

1. If `COMMAND INFO FT.SEARCH` is blocked by ACL, is the status `FORBIDDEN` or `UNKNOWN`?
2. If Search is required but the smoke query fails, should the service report readiness success?
3. If Search is optional, which fallback **genuinely satisfies the same tenant and filter conditions**?
4. When Redis fails over to a new node, does the capability cache need re-verification?

### Exercise G — Clean Up Exact Lab Resources

Delete **only the exact** keys that the lab created and you own. For example:

```bash
redis-cli DEL lab:cap:json lab:cap:hash lab:cap:bloom lab:cap:hll lab:cap:latency lab:cap:search:1 lab:cap:search:2
```

If you created index `idx:lab:cap` in a Search-enabled lab, delete **only the lab index** with `FT.DROPINDEX idx:lab:cap` and **do not add the `DD` option** unless you intentionally want to delete the source documents. For a separate vector lab index, clean up the exact authorized index name. Never use `FLUSHDB`, `FLUSHALL`, or broad wildcard deletions to clean up a lab on a shared Redis instance.

## 18. Common Mistakes

| Misconception | Correct understanding |
| --- | --- |
| "Having Redis 8 means having every specialized structure." | Capabilities depend on actual distribution, version, service, and configuration |
| "An empty `MODULE LIST` means JSON/Search does not exist." | Features may be integrated directly, or module viewing permissions may be restricted |
| "`COMMAND INFO` existing means the app can definitely use it." | Also depends on ACLs, syntax, data types, topology, and Java client |
| "`NOPERM` means the command is unsupported." | May be missing permission, not a missing command |
| "Redis Cluster supports every multi-key command without considering slots." | Many commands have same-slot requirements; Search has its own mechanism per distribution |
| "JSON and Hash have the same purpose and cost." | JSON has nested structures, paths, and its own overhead |
| "`FT.SEARCH` present means HNSW vectors definitely work." | Must separately test VECTOR index, KNN, binary embeddings, and dialect |
| "`GEOADD` and Search GEO fields share the same index." | They are two separate mechanisms |
| "Bloom returning yes means the ID definitely exists." | Bloom can produce false positives |
| "HyperLogLog counts exact values and lists IDs." | HLL estimates cardinality and does not store a retrievable list |
| "Time Series is like Redis Streams; commands are interchangeable." | Different sample/entry semantics, retention, consumer groups/ACKs |
| "A newer Java client automatically adds server features." | Clients only communicate with capabilities the server already has |
| "A dev benchmark proves production has enough RAM." | Must test corresponding production topology, payloads, load, and config |
| "Backup succeeded, so restoring to Redis core will definitely work." | Module/index data has specific compatibility and restore requirements |
| "When Search errors, return unfiltered data." | Can leak tenant/permission boundaries; must fail-safe or use a tested fallback |
| "Indexes don't need refresh checks when source data changes." | Update/indexing mechanisms and caches must be verified |

## 19. Review Questions and Scenario Exercises

1. Name three features typically found in Redis core and three features that depend on add-on capabilities. Why is the version name alone insufficient to confirm them?
2. `COMMAND INFO FT.SEARCH` succeeds, but `FT.SEARCH` actually returns `NOPERM`. Is the capability `SUPPORTED`, `FORBIDDEN`, or `UNKNOWN` for the service account?
3. `MODULE LIST` does not show RedisJSON on a new Redis build. What follow-up checks are needed before concluding JSON is absent?
4. Compare `JSON.SET` and `HSET` when storing a profile with an address array and nested metadata.
5. An engine supports `FT.SEARCH` but errors when creating `VECTOR HNSW`. How should you record Search TEXT and vector capabilities?
6. An embedding has 768 FLOAT32 dimensions, yet the schema declares `DIM 384`. What verification steps are needed?
7. Why must a Bloom Filter never replace a database unique constraint?
8. When should you use HyperLogLog instead of Set? What error characteristics and feature limits must you explain to the product team?
9. How do Time Series and Streams differ when monitoring CPU versus processing events that require consumer groups?
10. Why does `TS.ADD` working on staging not prove production backups can restore the corresponding data?
11. Managed Redis forbids `MODULE LOAD`, yet provider docs state Query Engine is included. How do you verify?
12. Redis Cluster has multiple nodes, yet a very large Search/vector index strains RAM and latency. Which measurements and decisions should you review?
13. What do "capability present", "authorized", and "operationally accepted" mean? Give concrete examples.
14. A microservice requires Search to filter by tenant and price. If Search is missing in production, should the service continue serving all products or fail readiness? Why?
15. Point out the difference between core Redis `GEOSEARCH` and the `@location:[lon lat r km]` condition in Search.
16. Build an inventory matrix for three environments (dev/staging/prod) with fields for version, endpoint, ACL, JSON, Search, Bloom, TimeSeries, Java client, and backup test results.
17. Describe a controlled smoke test that creates one exact test index and deletes the exact resources afterward.
18. If Redis has a feature but the account running `COMMAND INFO` is blocked, why must you not conclude the feature is `UNAVAILABLE`?
19. When migrating from self-managed Redis to a managed service, what factors must be re-verified before migrating module data?
20. Design a Java capability registry for an optional Search feature: probe timing, error classification, fallback, readiness, alerting, and post-failover refresh.

**Takeaway:** Evaluating specialized data types in Redis does not stop at asking **"does this command exist?"**. Verify **distribution/version → command registration → ACL → behavior on test data → Java client → Cluster/replication → persistence/backup → performance and operations**. JSON, Search/vector, Bloom/Count-Min, Time Series, and core structures carry different capabilities and risks. Record `SUPPORTED`, `UNAVAILABLE`, `FORBIDDEN`, `INCOMPATIBLE`, or `UNKNOWN` for **each environment**, enable features only with evidence, and prepare fallbacks that **never compromise business requirements or bypass security**.
