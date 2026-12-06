# Distinguishing Client Capabilities, Spring Data, and Redis Configuration

## 1. “The Java Method Exists” Is Not Enough to Prove Redis Supports a Feature

In a Java project using Redis, a developer might spot `getAndExpire(...)` in Spring Data Redis, read Lettuce docs for `GETEX`, and assume the feature works immediately. Yet when deployed against an older Redis server, or a Redis Cluster whose ACL blocks the command, the operation throws an error even though the code **compiled cleanly**.

This is the core theme of **“Distinguishing Client Capabilities, Spring Data, and Redis Configuration”** in the **Java and Redis** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. The module examines how Java applications access NoSQL models including document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j), covering driver selection, read/write design, indexing, consistency, transactions, scaling, and error handling. Here we focus specifically on **Redis feature availability from Java**.

A Redis feature works end-to-end only when multiple conditions hold **simultaneously**:

- **The Redis engine** implements the required command/semantics in the running version.
- **Deployment configuration** permits the command: ACLs, TLS, standalone/Sentinel/Cluster mode, modules, memory/persistence, and managed-service limits.
- **The Redis Java client** (e.g. Lettuce or Jedis) provides the matching API or command mechanism, compatible with protocol/topology and properly configured.
- **Spring Data Redis**, if used, exposes the needed abstraction and maps cleanly down to the client.
- **The application** applies matching serializers, key schemas, timeouts, transaction/retry semantics, and business invariants.

Support does not flow downward automatically: “an upper layer exposes it, so lower layers must support it” is false. A command may exist on the server while Spring Data lacks a convenience wrapper; the framework may expose an API while the server or ACL denies execution; the driver may run fine on standalone Redis while a multi-key script fails on Redis Cluster.

Claims to distinguish:

| Statement | Enough to Greenlight Deployment? | Missing Evidence |
| --- | --- | --- |
| “IDE autocompletes `getAndExpire`” | No | Spring Data version, actual command, server version, ACLs, topology |
| “Redis server answers `PING`” | No | Target command support, permissions, memory, replication state |
| “`SET` returns `OK`” | No | Was TTL set? Does persistence/replica meet requirements? |
| “Spring Boot created `RedisTemplate`” | No | Connection factory, serializers, cluster/TLS settings, transactions |
| “Lettuce connects to Cluster” | No | Cross-slot rules, routing, multi-key ops, failover, actual ACLs |
| “Redis Stack has JSON” | Not yet | Distribution/module/edition, `JSON.*` commands, client API, ACLs |

**Practical rule:** verify **capability across all three layers** before making a feature part of an API contract, backed by integration tests against the matching deployment type or an equivalent environment.

## 2. Four-Layer Model: Application → Spring Data → Client → Redis

```mermaid
flowchart TD
    USE[Java business use case] --> SPR[Spring Data Redis / Spring Cache]
    SPR --> CLIENT[Lettuce or Jedis adapter]
    CLIENT --> TOPO[Standalone / Sentinel / Cluster / proxy]
    TOPO --> SERVER[Redis server and commands]
    SERVER --> CONFIG[ACL / TLS / modules / memory / persistence]
    USE --> DIRECT[Direct Redis Java client]
    DIRECT --> CLIENT
    CONFIG --> RESULT[Actual supported behavior]
```

Going through Spring Data is **optional**. Applications using Lettuce or Jedis directly skip Spring Data. Applications using Spring Data Redis still depend on a concrete client driver and matching Redis server. Spring Boot **auto-configures beans** based on dependencies and properties, yet Spring Boot is neither the Redis server nor the Redis protocol.

### 2.1. Role of Each Component

| Component | What It Provides | What It Never Provides Automatically |
| --- | --- | --- |
| Redis server | Commands, data structures, ACLs, replication, persistence, eviction, cluster behavior | Java APIs or Spring repositories |
| Redis Java client: Lettuce | Connections, RESP encoding, sync/async/reactive APIs per version, routing/topology | Changing Redis server version or guaranteeing business idempotency |
| Redis Java client: Jedis | Java APIs and connection/pool management per library version/topology | Ensuring RedisJSON/RedisSearch exist on every server |
| Spring Data Redis | `RedisTemplate`, `StringRedisTemplate`, `ReactiveRedisTemplate`, repositories, serializers, cache abstraction, transaction/pipeline hooks | Turning arbitrary commands into cross-store transactions or enabling server modules |
| Spring Boot | Starters, auto-configuration, properties, metrics/health integrations | Server version guarantees, ACL grants, HA, or RPO/RTO |
| Application code | Key schemas, versioning, TTLs, read/write policies, error classification, retries | Correctness if underlying layers fail requirements |

You can use Spring Data for 90% of cache calls while calling Lettuce directly for a new command lacking framework wrappers. Make that an **intentional choice** inside a dedicated adapter with tests and error handling—never accidentally spin up two large connection pools against the same Redis node.

### 2.2. “Supported” Has Multiple Levels

Track feature readiness across six levels:

1. **Compiles:** the symbol exists in project dependencies.
2. **Connects:** protocol/TLS/auth/topology handshake succeeds.
3. **Command permitted:** the server understands the command and ACLs allow it.
4. **Works under topology:** cluster routing, key slots, replica roles, and pipelines work properly.
5. **Business semantics hold:** TTL, atomicity, durability, retries, and consistency meet the contract.
6. **Operable:** metrics, alerts, failover tests, and downgrade/rollback procedures exist.

Reaching level 1 or 2 never proves level 5.

## 3. A “Capability Contract” Before Picking APIs

Instead of writing generically “app supports Redis 7”, build a **feature capability matrix**. What does each use case require, and what happens if it is missing?

Delivery service example:

| Use Case | Minimum Capability | Handling When Unavailable |
| --- | --- | --- |
| 3-minute order status cache | `SET` with `EX/PX`, `GET`, `DEL` | Skip cache write, read MongoDB source, or error per policy |
| Sliding session TTL | `GETEX` or equivalent atomic read+TTL refresh | Use tested Lua on compatible version, or disable sliding mode |
| Bounded visit counters | `INCR` with expiration bound safely | Never run two non-atomic commands claiming exactness |
| Cache-stampede guard lock | `SET NX PX` and token-checked release | Drop lock yet cap refill concurrency; never use simple locks for money |
| Event consumers | Streams: `XADD`, `XREADGROUP`, `XACK` | Pick a durable transport; never swap to Pub/Sub when replay is needed |
| Atomic multi-key logic | `EVAL` / Functions within valid slot/ACL bounds | Redesign key schema or confine operation to one shard |
| JSON path storage | `JSON.GET`/`JSON.SET` if deployment supports it | Store String JSON with app-side parsing or another store; never promise JSONPath on core Redis |
| Non-blocking pattern key deletion | Batched `SCAN` + delete (`UNLINK`) | Cap batch size/rate; never run `KEYS *` recklessly |

Each row should state **how to verify**: exact command, minimum server version, ACL permissions, cluster/sentinel tests, and behavior when absent. Never make `COMMAND INFO` a mandatory startup gate when production accounts lack permission to call it; rely on deployment manifests and controlled-environment testing.

### 3.1. Never Promise Fallbacks That Alter Correctness

Suppose a use case needs `GETEX` to **read and extend session lifetime in one atomic command**. Falling back to:

```redis
GET session:S-101
EXPIRE session:S-101 1800
```

is not equivalent: between both commands, the key could be deleted or mutated, the client could drop, and the pair is non-atomic. If business rules tolerate that gap, document the limitation explicitly. Otherwise, use an atomic Lua script where supported, or refuse to enable the feature where unsupported.

## 4. Cross-Layer Comparison of Common Redis Features

The table below is a **verification map**, not a claim that every version combination includes or permits every feature by default.

| Feature / Command | Redis Server | Java Client | Spring Data Redis | Additional Checks |
| --- | --- | --- | --- | --- |
| `GET`, `SET`, `DEL` | Core Redis | Standard Lettuce/Jedis | `opsForValue`, `delete` | Serializers, timeouts, read/write permissions |
| `SET ... EX/PX/NX` | Core Redis | `SET` with options or `setex` | `opsForValue().set(..., Duration)`, `setIfAbsent` with TTL | Atomic TTL, key scoping, policy |
| `TTL`, `PTTL`, `PERSIST` | Core Redis | TTL/PTTL APIs | `getExpire`, `persist` | -1/-2 semantics, key types, expiration |
| `GETEX` | Redis 6.2+ | Version-dependent client API | `ValueOperations.getAndExpire` in supported releases | ACL: mutates TTL; read replicas reject writes |
| `EXPIRE ... NX/XX/GT/LT` | Redis 7.0+ options | Version-dependent client API | May need native API if abstraction lacks flags | Actual version and flag behavior |
| `HEXPIRE` / hash-field TTL | Redis 7.4+ in supported deployments | Release-dependent API; native command possible | Do not assume method exists on every Spring Data release | Hash fields only; cluster/module/ACL |
| `XADD`/`XREADGROUP`/`XACK` | Redis Streams 5.0+ | Version-dependent Stream API | `StreamOperations` and listener containers | Consumer groups, pending entries, persistence |
| `EVAL` / Lua scripts | Redis scripting | EVAL/script API | `RedisTemplate.execute(RedisScript, ...)` | ACLs, cross-slot, script cache, no runtime-error rollback |
| `FUNCTION LOAD`/`FCALL` | Redis Functions 7.0+ | Version-dependent API | `RedisTemplate` may lack high-level wrappers for all ops | Library/function lifecycle, ACLs, topology |
| `JSON.GET`/`JSON.SET` | Depends on RedisJSON/Redis Stack/edition | May require module client API or custom commands | Not core `opsForValue` functionality | Module/command availability, permissions, schema |
| Redis Search commands | Depends on distribution/edition/Redis Search module | Version-dependent client/module API | No generic built-in mapping for all search features | Index lifecycle, query planner, version |
| Redis Pub/Sub | Core Redis | Subscribe/pubsub API | `RedisMessageListenerContainer`, reactive subscriptions | No built-in durability or replay |
| `MULTI/EXEC` transactions | Core Redis | Transaction API | `SessionCallback` and transaction support config | Not ACID across MongoDB and Redis |
| Pipelining | Redis protocol/client | Client pipeline/async | `executePipelined` | Batches commands; **not** automatically atomic |
| Redis Cluster | Cluster-enabled server nodes | Cluster-aware client routing | `RedisClusterConfiguration` / connection factory | Hash slots, multi-key rules, DB 0, failover |
| Redis Sentinel | Sentinel + Redis master/replicas | Sentinel discovery/failover client | `RedisSentinelConfiguration` | Wrong master name, retries, replica lag |
| TLS/ACL | Enabled on Redis or managed service | Driver TLS/auth support | Connection factory / Boot properties | Certificates, credentials, ACL command/key patterns |
| RESP3 | Redis 6+ with matching negotiation | Release-dependent protocol support | Depends on driver and Spring Data version | Negotiation and reply type semantics |

Version numbers show **minimum Redis core releases** where noted; actual availability also depends on product edition, ACLs, and clients. Never copy this table blindly into deployment manifests without testing your actual versions.

### 4.1. Data Structures Also Have Version and Capability Limits

Redis String, Hash, List, Set, Sorted Set, and Stream each have fixed command sets and semantics. **A Java object** serialized to a JSON string gains zero JSONPath queries, secondary indexes, or nested field updates on core Redis. Likewise, a Redis Hash with fields does not gain multi-key transactions or arbitrary search across all fields.

When complex multi-attribute queries are needed, ask:
- Is Redis genuinely the right tool for that use case?
- Can data be structured via app-maintained secondary indexes/key schemas?
- Does your deployment include a supported JSON/Search module?
- Or are MongoDB/Cassandra/Neo4j the proper store for that query class?

**Never force Redis to act as a document database simply because Java has a POJO serializer.**

## 5. Redis Server Configuration Affects Even Simple Commands

Even `SET` can fail due to RAM, ACLs, replica roles, or networking.

### 5.1. ACLs Can Block Specific Commands or Key Patterns

Redis ACLs restrict users by command categories, command names, and key patterns. Illustrative commands (never run in production without approval):

```redis
ACL WHOAMI
ACL GETUSER app_user
COMMAND INFO GETEX
```

Application accounts often lack permission to run `ACL GETUSER` or `COMMAND INFO`. That does not mean `GETEX` is absent; it only shows restricted introspection privileges. In production, rely on **declared permission manifests** and test actual business commands under the app's real identity.

Common errors:

- `NOPERM`: command or key pattern forbidden.
- `NOAUTH` / `WRONGPASS`: authentication failed; never fall back to a privileged admin user.
- `READONLY`: write sent to a replica/read-only endpoint.
- `CROSSSLOT`: multi-key command/script spans distinct Cluster hash slots.
- `OOM command not allowed`: memory policy/limit blocks additional writes.
- `ERR unknown command`: server/proxy lacks the command, it was renamed/disabled, or versions differ.
- `MOVED` / `ASK`: Cluster requires client routing/redirect.

Never interpret these errors as **cache misses**. `GET` returning `nil` differs fundamentally from the server rejecting `GET`; nor does a network failure mean a key is absent.

### 5.2. Memory Policies Create “Command Supported Yet Writes Fail”

```conf
maxmemory 512mb
maxmemory-policy noeviction
```

Redis still **supports** `SET`, yet once memory hits the cap, commands needing RAM fail. Under `allkeys-lru`, `SET` may succeed while evicting another key—even one lacking a TTL. Under `volatile-lru` when no keys have expirations, writes still fail OOM because nothing is eligible for eviction.

Therefore a cache capability contract must answer:
- Can keys be lost prior to TTL expiry via eviction?
- If cache `SET` fails, can the API still return source data while skipping caching?
- For sessions, rate limits, and idempotency receipts: can key loss be tolerated, and if not, where should they live?
- Do `maxmemory`, RSS, replication/AOF buffers, and container limits leave adequate headroom?

Command support ≠ guarantee data stays in memory.

### 5.3. Persistence and Replication Cannot Be Inferred from Java APIs

`SET` returning `OK` means the server processed the command per its role—**not that all replicas fsynced** or backups captured it. Evaluate:
- RDB snapshots, AOF, and `appendfsync`.
- Redis replication and failover timing.
- `WAIT` (replica acknowledgment) and `WAITAOF` on supported versions/deployments.
- RPO/RTO and recovery across restarts, node loss, or site outages.
- TTL, eviction, or deletion occurring post-acknowledgment.

Never treat `RedisTemplate.opsForValue().set(...)` as a durably committed cross-store transaction.

## 6. Spring Boot, Spring Data Redis, and Client Dependencies Are Three Distinct Things

Typical dependency stack:

```text
Spring Boot application
  + spring-boot-starter-data-redis
    + Spring Data Redis
    + Redis client implementation (commonly Lettuce by default)
      + Redis server endpoint
```

Spring Boot auto-configures `RedisConnectionFactory` and `RedisTemplate`/`StringRedisTemplate` based on version and properties. **The starter does not install a Redis server**, configure TLS/Cluster externally, or upgrade a managed service's engine version.

Gradle dependency example (omitting explicit versions when managed by Spring Boot's BOM):

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
}
```

When switching to Jedis, pick the matching dependency and connection factory aligned with your Spring Boot release rather than mixing incompatible driver versions with Spring Data. Never blindly force “latest Lettuce” if Spring Data targets a specific API/binary contract.

### 6.1. Spring Boot 3.x Properties Example

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      timeout: 2s
      connect-timeout: 2s
      ssl:
        enabled: true
```

This illustrates a **standalone endpoint with TLS**; real deployments require secrets, certificate trust, and matching topology. On Spring Boot 2.x, property prefixes differ (e.g. `spring.redis`); verify docs for your exact release. Never mix YAML snippets from different Boot generations expecting all properties to bind.

If the Redis endpoint **does not enable TLS**, setting `ssl.enabled: true` breaks handshakes; conversely, if Redis requires TLS and the client disables it, connections fail. TLS is a two-sided transport contract, not a Spring service annotation.

### 6.2. Not Every `RedisTemplate` Bean Shares the Same Serializers

`StringRedisTemplate` works cleanly for text keys/values, while a `RedisTemplate<String, Object>` uses whatever serializers are configured. If two services share keys using mismatched serializers, one reads unreadable bytes or misses the key altogether.

For caches with meaningful schemas, standardize:
- Key prefixes and tenant/ID encoding.
- Value format and schema version.
- TTL and refresh strategy.
- Serializers for keys, values, and hash keys/values.
- Legacy data migration paths.
- Handling for malformed formats and sensitive fields.

A Redis key carries no metadata saying “this is Java class X”. Just because Spring Data deserializes cleanly in one service does not imply direct Lettuce/Jedis or another service understands those bytes.

## 7. Lettuce, Jedis, and Spring Data Abstractions: Choosing by Need

### 7.1. Lettuce

Lettuce builds on Netty and exposes sync/async/reactive APIs per version. A `RedisClient` manages connections; suitable connections can be shared depending on concurrency model and API usage. The synchronous API still **blocks the calling thread**. Having an async API available does not automatically turn blocking Spring MVC code non-blocking.

Lettuce sync example:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

final class LettuceBasic {
    static void sample(String uri) {
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands =
                connection.sync();

            // One command: write and set TTL atomically.
            String result = commands.setex(
                "cache:product:42", 120, "available"
            );
            String value = commands.get("cache:product:42");
            Long ttlSeconds = commands.ttl("cache:product:42");

            System.out.println(result + " " + value
                + " " + ttlSeconds);
        } finally {
            client.shutdown();
        }
    }
}
```

This creates a client for a short-lived script. In web services, never create and shut down `RedisClient` per request; manage its lifecycle via DI with proper timeouts and connection reuse. Obtain URIs from external configuration/secret management.

### 7.2. Jedis

Jedis likewise provides Redis command APIs and connection/pool management varying by version. When evaluating Jedis, check:
- Client type in use (`JedisPooled`, `JedisCluster`, or version-specific API).
- Pool sizing and timeout controls.
- Cluster topology refresh, MOVED/ASK, and failover handling.
- Streams/Functions/module APIs in your exact Jedis release.
- Spring Data Redis integration via `JedisConnectionFactory` if using the framework.

Do not copy Jedis 3.x snippets directly into 5.x/6.x codebases, or confuse Lettuce method names with Jedis: **identical Redis command names do not imply identical Java method signatures**.

### 7.3. Pick the Smallest API Layer That Solves the Problem

| Problem | Suggested Starting Point |
| --- | --- |
| Standard `GET/SET EX/DEL` caching in Spring Boot | `StringRedisTemplate` or Spring Cache |
| Typed read/write across Redis data structures | `RedisTemplate` + explicitly designed serializers |
| True end-to-end reactive operations | `ReactiveRedisTemplate` + compatible Lettuce factory |
| Pub/Sub in Spring | `RedisMessageListenerContainer` or reactive API matching stack |
| Streams consumer groups in Spring | `StreamOperations`, listener container per version |
| Brand-new command lacking Spring Data wrapper | Native Lettuce/Jedis call inside a tested adapter, or script/function |
| Fine-grained topology / low-level control | Explicitly configured direct client / connection factory |
| Fetching objects by ID with rich dynamic queries | Re-evaluate whether Redis fits or MongoDB should serve those queries |

There is zero benefit in “forcing every command through a repository” when `RedisRepository` cannot express the required semantics or hides critical flags.

## 8. Serializers and Mapping: Available APIs Can Still Misread Data

Suppose Java runs:

```java
redisTemplate.opsForValue().set("shipment:101", shipment);
```

What actually gets written? It depends on `RedisTemplate`'s serializers:
- How are keys encoded to bytes?
- Does the value use String, JSON, JDK serialization, or another codec?
- Do class or package renames break reading existing data?
- Does it embed unwanted type metadata or sensitive fields?
- Can a service using Lettuce directly read those exact bytes?

### 8.1. Safe Strategy for Shared Caches

An explicitly versioned value format:

```json
{
  "schemaVersion": 2,
  "shipmentId": "S-101",
  "status": "DELIVERED",
  "sourceVersion": 43,
  "cachedAt": "2026-11-29T09:00:00Z"
}
```

Services must agree on JSON keys, charset, timestamp formats, and backward-compatibility rules. Including `sourceVersion` lets readers verify minimum freshness; yet a JSON field is meaningful only when emitted by an **authoritative source** across an order-preserving pipeline.

Avoid JDK native serialization for untrusted or polyglot data: schemas are brittle and untrusted deserialization poses security risks. Even JSON becomes unsafe if configured with unrestricted polymorphic typing; enforce explicit schemas/allowlists.

### 8.2. Redis Hashes Are Not Arbitrary Relational/Document Queries

`HashOperations.put("shipments:S-101", "status", "DELIVERED")` writes a Hash field. It does not grant Redis arbitrary `WHERE status = ...` queries across all Hashes. Filtering by status requires app-maintained secondary indexes with matching consistency, or a database built for querying.

Spring Data Redis repositories map certain entity/hash structures and build secondary indexes via metadata in specific cases. Yet that **does not mean core Redis has a MongoDB-style query optimizer**, and index maintenance must be checked under TTL expiry, eviction, and out-of-band updates.

## 9. Feature Detection: Observing Server & Permissions Without Privileged Introspection

In authorized test/admin environments, diagnostic commands include:

```redis
INFO server
INFO memory
INFO replication
INFO modules
COMMAND INFO GETEX
COMMAND INFO FCALL
MODULE LIST
ACL WHOAMI
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

These commands are often blocked by ACLs or managed service restrictions. Never let application startup **crash simply because a least-privilege user cannot call `CONFIG GET`** when the app does not need that command for business work.

A more reliable capability verification combines:

1. **Deployment contract:** ops declares Redis version/edition, topology, modules, memory policy, and ACLs.
2. **Client/library BOM:** pin Spring Boot/Spring Data/Lettuce/Jedis versions and inventory used APIs.
3. **Integration tests:** run real commands using the app's actual user, endpoint, and topology to confirm semantics.
4. **Runtime readiness:** verify connectivity and minimum operational requirements without demanding admin privileges.
5. **Observability:** clearly classify unsupported commands, NOPERM, CROSSSLOT, READONLY, OOM, and timeouts.

`COMMAND INFO GETEX` returning metadata proves the server knows the command—it **never** proves the app user has ACL permission, proxies allow it, or Java targets the right endpoint. Across multi-node clusters, probing **one node** may miss inconsistencies during rolling upgrades.

### 9.1. Never Detect Capabilities by Catching All Errors and Silently Downgrading

Broken example:

```java
try {
    return sessionStore.getAndExpire(sessionId, ttl);
} catch (Exception ex) {
    // Downgrade to non-atomic GET + EXPIRE.
    return sessionStore.getThenExpire(sessionId, ttl);
}
```

The exception could be `NOPERM`, timeout, network partition, Redis OOM, or unsupported command. Falling back to two commands **silently changes semantics** or worsens outages. Classify errors first, decide upfront whether a contract-equivalent fallback exists, and fail closed on critical operations lacking guarantees.

## 10. Cross-Layer Walkthrough: `GETEX` for Sliding Session TTL

Business requirement: whenever a user accesses the app, read their session token and extend idle expiry to 30 minutes, subject to a hard 24-hour maximum lifetime from login.

In Redis, `GETEX key EX 1800` reads and resets expiry **in one atomic command**. To succeed across all layers:

| Layer | Condition |
| --- | --- |
| Redis server | Redis supports `GETEX` (6.2+), endpoint is writable, ACL permits it |
| Java client | Client release exposes `GETEX` or supports native execution |
| Spring Data Redis | Version supports `ValueOperations.getAndExpire`; bean uses right driver |
| Application | Key is user/tenant-scoped, TTL honors hard expiry limit, errors are not treated as missing session |
| Deployment | Proper TLS, auth, topology, failover, timeouts; eviction disabled if policy forbids dropping sessions |

### 10.1. Spring Data Redis API (Supported Releases)

```java
import java.time.Duration;
import java.util.Optional;

import org.springframework.data.redis.core.StringRedisTemplate;

final class SlidingSessionStore {
    private final StringRedisTemplate redis;

    SlidingSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    Optional<String> readAndRefresh(
        String opaqueSessionKey,
        Duration idleTtl
    ) {
        if (idleTtl.isZero() || idleTtl.isNegative()) {
            throw new IllegalArgumentException("idleTtl");
        }

        // Spring Data Redis versions supporting this operation
        // delegate to the corresponding server command.
        String token = redis.opsForValue()
            .getAndExpire(opaqueSessionKey, idleTtl);

        return Optional.ofNullable(token);
    }
}
```

Here `Optional.empty()` strictly represents **server confirmed no value exists** on a successful call; Redis connectivity errors, ACL denials, timeouts, serializer faults, or unsupported commands must be handled **separately**, never mapped to `Optional.empty()`.

This snippet does not yet enforce the 24-hour absolute cap. Production apps must inspect `absoluteExpiresAt` from a trusted session record and clamp TTL to remaining lifetime, or check/refresh atomically so concurrent requests cannot push past the hard cap.

### 10.2. Approved and Tested Lua Fallback

If the deployment lacks `GETEX` yet permits `EVAL`, a script provides **atomic single-key read + TTL update**:

```lua
-- KEYS[1] = session key
-- ARGV[1] = duration milliseconds, validated > 0
local value = redis.call('GET', KEYS[1])
if not value then
    return nil
end

redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[1]))
return value
```

Still, the script does not automatically enforce absolute session deadlines or solve persistence/failover. Verify `EVAL` ACLs, Redis Cluster compatibility, timeouts, and Spring Data `RedisScript` support. If Java hits a network timeout after the script executed, the read result was lost—never treat that as a missing key.

**Never “fall back” from `GETEX` to `GET` followed by `EXPIRE` claiming full equivalence**, since two separate commands lack single-command or single-script atomicity.

## 11. Pipelining, `MULTI/EXEC`, Lua, and Functions Are Not Interchangeable

These four mechanisms appear in Java clients and Spring Data Redis, yet solve **four distinct problems**.

| Mechanism | Primary Goal | Atomic Across the Command Group? | Limits to Understand |
| --- | --- | --- | --- |
| **Pipelining** | Cut RTTs sending multiple commands | **No**; commands do not form a transaction | Partial application on error; batched replies |
| **`MULTI/EXEC`** | Queue commands and run sequentially as a Redis transaction | No other client interleaves during `EXEC`; not SQL rollback | Runtime error in one command never rolls back others |
| **Lua `EVAL`** | Compute and mutate atomically in one script execution | Script runs atomically per Redis model | Errors mid-script do not roll back prior writes; slot constraints apply |
| **Redis Functions `FCALL`** | Register and run managed server-side libraries | Follows function atomic execution semantics | Requires server Functions support, ACLs, library/version ops, cluster routing |

### 11.1. Spring Data Redis Pipelining

Minimal example:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;

import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisPipelineExample {
    private final StringRedisTemplate redis;

    RedisPipelineExample(StringRedisTemplate redis) {
        this.redis = redis;
    }

    List<Object> writeThenRead(String key, String value) {
        byte[] k = key.getBytes(StandardCharsets.UTF_8);
        byte[] v = value.getBytes(StandardCharsets.UTF_8);

        return redis.executePipelined(
            (RedisCallback<Object>) connection -> {
                connection.stringCommands().set(k, v);
                connection.stringCommands().get(k);
                return null; // Pipeline callback returns null.
            }
        );
    }
}
```

`executePipelined` returns replies in dispatch order decoded by matching serializers. Yet **it provides zero atomicity**: if the server executes the first command and the connection drops before the second, only the first applied.

In Redis Cluster, pipelining across slots depends on client splitting and routing. Never copy standalone pipeline assumptions straight to Cluster without testing key distribution and per-command outcomes.

### 11.2. Spring `@Transactional` Does Not Automatically Wrap Redis with MongoDB

```java
@org.springframework.transaction.annotation.Transactional
public void changeOrderAndEvictCache(String id) {
    mongoRepository.updateStatus(id, "PAID");
    redisTemplate.delete("cache:order:" + id);
}
```

Assuming both adapters exist, this annotation **never means** MongoDB update and Redis `DEL` share **a distributed transaction**. `@Transactional` behavior depends on the active transaction manager and resource binding; Spring Data Redis transaction support also requires explicit opt-in and understanding rather than automatically wrapping every `RedisTemplate` call in `MULTI/EXEC`.

If the source commit succeeds and cache eviction fails, the true state is **source committed, cache invalidation pending**. Outboxes/change-events with idempotent consumers are far clearer than assuming one annotation commits two datastores atomically.

### 11.3. `MULTI/EXEC` Has No Relational Rollback

In Redis:

```redis
MULTI
SET cache:order:101 "PAID"
INCR stats:paid-orders
EXEC
```

Commands enqueue and run on `EXEC`; a runtime failure in one command never undoes earlier writes like RDBMS rollback. `WATCH` adds optimistic key checks, requiring careful handling of retries, expirations, and evictions.

If Java times out during or after `EXEC`, **the outcome is indeterminate**: the server may have run the entire batch while the response dropped. Never blindly retry `INCR` just because `EXEC` returned no reply.

### 11.4. Running Lua Scripts with Spring Data Redis

Example script **releasing a lock only when the owner token matches**, preventing a stalled worker from deleting a lock re-acquired after expiry:

```java
import java.util.List;

import org.springframework.data.redis.core.RedisScript;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisLockRelease {
    private static final String RELEASE_LUA = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final RedisScript<Long> releaseScript =
        RedisScript.of(RELEASE_LUA, Long.class);

    RedisLockRelease(StringRedisTemplate redis) {
        this.redis = redis;
    }

    long release(String key, String ownerToken) {
        Long released = redis.execute(
            releaseScript, List.of(key), ownerToken
        );
        if (released == null) {
            throw new IllegalStateException(
                "No Redis script result");
        }
        return released;
    }
}
```

Uses **Java text blocks** (Java 15+) and Spring Data Redis `RedisScript`. Never log or expose `ownerToken` in public metrics. This lock optimizes cache-refill contention—it is not sufficient proof for payments or exactly-once stock reservations.

When a script touches multiple keys on Redis Cluster, all accessed keys must be declared upfront and share the **same hash slot** per Redis Cluster rules. Never construct arbitrary keys inside Lua to reach across shards.

### 11.5. Functions Are Not Simply “Pre-Built Lua Methods in Spring”

Redis Functions (Redis 7.0+ where supported) register libraries invoked via `FCALL`. However:
- The Java client must expose matching APIs or raw command support.
- Spring Data Redis may lack high-level wrappers for all Functions management operations in your release.
- `FUNCTION LOAD`, ACLs, rollouts, and naming/versioning are deployment responsibilities.
- Functions run server-side under the same cluster/atomicity rules; they never turn MongoDB/Neo4j calls into transactions.
- Persistence/replication of function libraries follows Redis deployment rules; test restarts and failovers.

Do not fall back to `EVAL` just to bypass `FUNCTION LOAD` restrictions when org policy mandates reviewed libraries; conversely, never grant app accounts permission to load server code if they only need to call pre-deployed functions.

## 12. Redis Cluster: Driver Topology Support Does Not Fix Multi-Key Semantics

Redis Cluster splits the keyspace across **16,384 hash slots**. Clients route keys to slot owners, track topology, and handle `MOVED`/`ASK` redirects. Having cluster support in the Java client does not preserve standalone multi-key semantics.

Example:

```redis
MGET customer:101:profile customer:102:profile
```

If both keys land in different slots, Cluster rejects server-side multi-key execution unless the client **splits the operation** into separate commands; if split, the combined output is not an atomic snapshot. Never assume Spring Data `multiGet` provides cross-shard transactional reads.

### 12.1. Hash Tags to Co-Locate Related Keys in One Slot

Example:

```text
cart:{TENANT-1:101}:items
cart:{TENANT-1:101}:version
cart:{TENANT-1:101}:receipt:OP-101
```

The `{...}` substring serves as the hash tag in Redis Cluster slot calculation, placing keys sharing the **same tag** in one slot so scripts/transactions can operate across them within Cluster rules.

However:
- Hash tags never create distributed transactions across distinct **tenants**.
- Overusing one tag funnels disproportionate load/RAM into one slot, defeating sharding.
- Two keys sharing a slot without schema/TTL hygiene remain exposed to eviction losses.
- Behind proxies or managed services, verify exact routing and supported command constraints.

### 12.2. Configuring Cluster in Spring Data Redis

Spring Data Redis provides `RedisClusterConfiguration` and matching factories. When Spring Boot configures cluster nodes, it wires the appropriate cluster-capable client.

Never point `RedisStandaloneConfiguration` at a single cluster node expecting `MOVED` handling identical to a native cluster client. Verify:
- Network reachability to **advertised node addresses** (especially under Kubernetes/NAT).
- TLS and ACLs across every node/proxy.
- Topology refresh intervals/triggers during failover and resharding.
- Driver behavior for multi-key ops, pipelining, scripting, Pub/Sub, and Streams on Cluster.
- Database index limits: Redis Cluster typically supports **database 0** only, never `SELECT` across logical DBs like standalone.

Spring Data APIs working on standalone can carry different costs or fail on Cluster. Switching topology **requires re-running integration tests**, not just swapping URIs.

### 12.3. Per-Shard TTL and Eviction

`maxmemory` and eviction apply per node. One hot shard can evict keys aggressively while sibling shards have free RAM. If critical idempotency keys sit in an `allkeys-lru` pool, cluster routing never shields them from eviction.

Monitor `used_memory`, `evicted_keys`, `expired_keys`, latency, and OOM errors **per node**, not only via cluster-wide aggregates.

## 13. Redis Sentinel: Discovering Master Does Not Guarantee Failover Safety

Sentinel monitors masters/replicas and orchestrates role promotion in properly configured deployments. Clients query Sentinel endpoints to discover the master/replicas and follow topology transitions.

Spring Data Redis offers `RedisSentinelConfiguration`; Lettuce and Jedis support Sentinel per version. Verify:

1. Logical master name and Sentinel endpoints match.
2. Client holds credentials for both **Sentinel** and **Redis data nodes**, as they can use separate auth layers.
3. Client reconnects and discovers the newly promoted master post-failover.
4. Writes in flight during failover surface timeouts/indeterminate outcomes cleanly.
5. Configured replica reads (`readFrom`) do not serve unacceptable stale data to business paths.
6. TTL, AOF/replication, and RPO align with acknowledged writes.

Never confuse **Sentinel discovery** with **strong consistency**. Sentinel keeps clients pointed at the new master, yet never turns asynchronous replication into quorum disk consensus.

## 14. Streams and Pub/Sub: Similar “Messaging” Labels, Different Guarantees

Redis offers two frequently confused mechanisms:

- **Pub/Sub**: broadcasts to currently connected subscribers; no durable backlog or replay by default like a message queue.
- **Redis Streams**: appends ID-tagged events to a stream structure; supports consumer groups, pending entries, and acknowledgments alongside retention/trimming and deployment persistence.

| Requirement | Pub/Sub | Streams |
| --- | --- | --- |
| Real-time fan-out while subscribers are online | Fits | Can work depending on consumer model |
| Offline consumer catching up later | No durable log/replay by default | Yes, while entries remain retained |
| Load-balanced consumer groups | Not the same model | Supports consumer groups |
| `XACK` processing confirmation | No | Yes |
| Retention and trimming | No stream entries to trim | Must configure/manage proactively |
| Exactly-once business effects | No | **Not automatic**, even with XACK |

### 14.1. Using Spring Data `StreamOperations`

Appending an event via `StringRedisTemplate`:

```java
import java.util.Map;

import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisEventPublisher {
    private final StringRedisTemplate redis;

    RedisEventPublisher(StringRedisTemplate redis) {
        this.redis = redis;
    }

    RecordId publishDelivery(String shipmentId, String eventId) {
        RecordId id = redis.opsForStream().add(
            "events:deliveries",
            Map.of(
                "eventId", eventId,
                "shipmentId", shipmentId,
                "eventType", "DELIVERED"
            )
        );
        if (id == null) {
            throw new IllegalStateException("No stream record ID");
        }
        return id;
    }
}
```

A `RecordId` from `XADD` confirms the stream append per Redis semantics—it **never** proves a consumer processed it, `XACK`ed it, or that it survived every crash. Configure AOF/replication/backups matching event RPO.

For consumer groups, manage:
- Group initialization state and ACL command rights.
- `XREADGROUP`, calling `XACK` only after protecting downstream business effects.
- Pending entries, consumer crashes, claiming (`XAUTOCLAIM`/`XCLAIM` per version), and duplicate deliveries.
- Retention (`XTRIM`) that does not delete entries still needed by lagging consumers.
- Never rely on `EXPIRE` over the **entire stream key** to prune individual processed events.

### 14.2. Spring Abstractions Can Hide Crucial Choices

`StreamMessageListenerContainer` and `StreamOperations` simplify Java/Spring code, yet the application must still choose offset commits, ACK timing, backpressure, concurrency, and poison-message handling. “Using a stream listener” never guarantees at-least-once correctness across all failure paths automatically.

For critical durable domain events, also weigh Redis Streams against dedicated message brokers on retention, multi-region durability, throughput, replay, and operations. Never swap Pub/Sub for Streams solely because both APIs speak of “messages”.

## 15. Reactive Redis: Non-Blocking Only When the Whole Pipeline Is Non-Blocking

Spring Data Redis offers `ReactiveRedisTemplate` and `ReactiveStringRedisTemplate` on reactive stacks, returning `Mono`/`Flux` typically backed by Lettuce.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

import org.springframework.data.redis.core.ReactiveStringRedisTemplate;

final class ReactiveTrackingCache {
    private final ReactiveStringRedisTemplate redis;

    ReactiveTrackingCache(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    Mono<String> get(String key) {
        // Empty Mono means Redis returned no value
        // only if operation completed successfully.
        return redis.opsForValue().get(key);
    }

    Mono<Boolean> put(String key, String value) {
        return redis.opsForValue().set(
            key, value, Duration.ofMinutes(3)
        );
    }
}
```

**Never do this inside a reactive request pipeline**:

```java
String status = reactiveRedis.opsForValue()
    .get(key)
    .block(); // Turns a reactive step into a blocking call.
```

Calling `block()` on an event-loop thread destroys concurrency and risks deadlocks/stalls. Similarly, if the fallback MongoDB client is blocking or CPU work is heavy, using `Mono` for Redis alone does not make the pipeline non-blocking; pick compatible reactive drivers and schedulers.

### 15.1. `Mono.empty()` Differs from `Mono.error(...)`

With `ReactiveStringRedisTemplate`:
- `Mono.just(value)`: Redis returned a value.
- `Mono.empty()`: Redis confirmed the key/value is absent on read.
- `Mono.error(...)`: connectivity, ACL, timeout, serializer, or server failure.

Never write `onErrorResume(error -> Mono.empty())` across all errors without an explicit fallback policy: that disguises Redis outages as cache misses and risks retry storms against the authoritative store. Regenerable tracking caches may fall back cleanly; critical sessions or receipts should **fail closed** per policy.

### 15.2. Backpressure and Pipelining

`Flux` does not cap Redis command concurrency automatically when using unbounded `flatMap`. Across millions of keys, bound concurrency, batch sizes, deadlines, and payloads while monitoring connection buffer memory. Nor does reactive execution make `KEYS *` safe in production.

## 16. Spring Cache: Convenient Abstraction That Does Not Understand All Redis Commands

Spring Cache provides `@Cacheable`, `@CachePut`, `@CacheEvict`, and `CacheManager`. With `RedisCacheManager`, entries persist in Redis per configured TTL and serializers.

Example:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class CacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(
        RedisConnectionFactory factory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

This sets a default 5-minute TTL for caches managed by this manager, yet **does not apply** to keys written directly via Lettuce or `RedisTemplate`. Nor does it grant read-your-writes: cache hits can still return stale versions after MongoDB updates.

### 16.1. `@Cacheable` Does Not Guarantee Freshness

```java
@org.springframework.cache.annotation.Cacheable(
    cacheNames = "productCards",
    key = "#tenantId + ':' + #productId"
)
public ProductCard findProduct(
    String tenantId,
    String productId
) {
    return productSource.load(tenantId, productId);
}
```

`ProductCard` and `productSource` are illustrative app types. Real systems need:
- `tenantId` derived from authenticated identity rather than caller-spoofable params.
- Never caching prices/inventory for payment decisions if stale values violate invariants.
- Invalidating/refreshing on source updates instead of relying purely on TTL for freshness.
- Capping cache RAM/sizes, defining eviction behavior, and handling Redis failures.
- Preventing concurrent cache-fill stampedes across instances.
- Managing cache key/version/serializer evolution across deployments.

### 16.2. Transaction-Aware Caches Do Not Replace Distributed Transactions

Spring Cache offers framework-level transaction synchronization hooks, yet they never make Redis cache writes and MongoDB commits atomic across databases. Design outboxes or retryable post-commit cache syncs, and treat projection/cache lag as an explicit system property.

## 17. RedisJSON, Search, and Edition/Module-Dependent Features

A common design mistake is confusing **JSON serialization** with **RedisJSON commands**.

- `StringRedisTemplate.opsForValue().set(key, "{\"x\":1}")` writes a plain **JSON String** to Redis.
- `JSON.SET`/`JSON.GET` manipulate **JSON document paths** and work only when the Redis deployment loads that module/distribution/edition.
- Redis Search introduces separate commands, indexes, and queries that do not materialize simply because a Java client exposes a `search` method.

Compare:

```redis
SET product:42 "{\"id\":42,\"price\":250000}"
GET product:42
```

against a RedisJSON-enabled deployment:

```redis
JSON.SET product:42 $ '{"id":42,"price":250000}'
JSON.GET product:42 $.price
```

The second snippet fails on core Redis lacking `JSON.*` or if ACLs forbid it; JSONPath syntax and return shapes also carry distinct semantics.

### 17.1. Three-Layer Check for Any Module Command

| Layer | Question |
| --- | --- |
| Redis server | Does the distribution/managed service enable RedisJSON/Redis Search? Are commands present? |
| ACL/module | Can the app user execute `JSON.GET`/`JSON.SET` or index reads/writes in scope? |
| Java client | Does this Lettuce/Jedis version offer module APIs or require custom commands? |
| Spring Data Redis | Does a matching abstraction exist? If not, is a native adapter properly tested? |
| Application | Is the data a Redis String or a RedisJSON document? What are schema, mapping, and key TTLs? |
| Operations | Are module indexes/RAM/quotas, backups/restores, and rolling upgrades supported? |

**Never** assume every managed Redis service or new Redis release includes identical module commands. Providers package Redis, Redis Stack, or Redis-compatible engines with differing command coverage. Verify product contracts and run integration tests.

### 17.2. When Spring Data Lacks a High-Level API

You can invoke native Lettuce/Jedis commands inside an isolated adapter, provided:

1. The exact command exists on the Redis server.
2. The client dispatches it with proper codecs and RESP encoding.
3. ACLs and topology permit it.
4. Client internals never leak through domain interfaces.
5. Error replies, timeouts, and schema decoding are thoroughly tested.
6. Upgrade or feature-disable paths exist for differing deployments.

Never call arbitrary `execute(...)` helpers ignoring output serialization and thread safety; a raw command lacking proper codecs can run yet return misdecoded data.

### 17.3. Newly Released Features Do Not Always Fit Your Use Case

Hash-field expiration (`HEXPIRE` on supported Redis 7.4+) enables per-field TTLs inside Hashes, yet never adds per-element TTLs to Lists, ZSets, or Streams. Redis Functions ease some script management headaches yet never make external payment callbacks idempotent.

For newer features, test thoroughly:
- Actual commands, return values, and failure modes.
- Compatibility with your Java client and Spring Data versions.
- Cluster/Sentinel/failover behavior.
- Persistence and replication behavior.
- ACLs and observability.
- Migrations from legacy models.

If a feature saves a few lines of Java yet forces upgrading an entire Redis Cluster and loosening sensitive ACLs, weigh the cost/benefit before adopting it.

## 18. Designing Java Adapters Around Contracts Rather Than Library Names

Domain services should not ask “does Lettuce have a `getex` method?” on every call. They express **business semantics**, while the adapter ensures technical preconditions hold.

```java
import java.time.Duration;
import java.util.Optional;

record SessionKey(String value) {}
record SessionValue(String token, long absoluteExpiresAtEpochMs) {}

interface SessionAccessPort {
    // Protects sliding idle timeout and absolute expiry
    // per defined and tested contract.
    Optional<SessionValue> readAndRefresh(
        SessionKey key, Duration idleDuration
    );
}

interface CachePort {
    Optional<String> read(String key);
    void putWithTtl(
        String key, String value, Duration ttl
    );
    void invalidate(String key);
}
```

Both ports enforce distinct contracts:

- `CachePort` serves **regenerable** data: cache misses are normal; Redis outages can fall back to the source.
- `SessionAccessPort` serves security-bound sessions: read+refresh must obey expirations and permissions; Redis failures must reject safely rather than inventing “no session”.

**Adapters must never silently downgrade semantics.** If a deployment lacks `GETEX` and forbids equivalent Lua scripts, the adapter should refuse initialization or mark the feature unavailable rather than running two non-atomic commands under the same method name.

### 18.1. A Capability Manifest Prevents Version-Name Guesswork

Illustrative environment contract (not a new file to create for this task):

```yaml
redisCapabilities:
  topology: cluster
  minimumRedisVersion: "7.0"
  required:
    - set-with-expiration
    - getex
    - stream-consumer-groups
  optional:
    - server-side-functions
  disabled:
    - arbitrary-json-module-commands
    - hash-field-expiration
  operational:
    applicationAclCanUseGetex: true
    applicationAclCanUseEval: false
    crossSlotWritesAllowed: false
    nonEvictableReceiptsStoredElsewhere: true
```

The manifest is a **deployment contract**, not Redis configuration itself. `minimumRedisVersion` never replaces checking ACLs, modules, proxies, or rollout status; `disabled` entries may reflect organizational policy even when the server knows the command.

Deployment pipelines should match manifests against Java artifacts (BOM, client driver, Spring Data) and run smoke/integration tests under real permissions. During rolling upgrades, never enable features present on only a subset of nodes until the entire request path meets requirements.

### 18.2. Never Use Feature Flags to Bypass Business Invariants

Feature flags work well to toggle optional caches, swap serializers, or route read paths. Yet when business rules demand safe non-duplicated writes, **never disable idempotency** simply because Redis lacks script support temporarily. Missing capabilities may require making a **use case unavailable**—often the right choice over returning success while breaking invariants.

## 19. Classifying Errors Across Layers: Missing Feature, Missing Key, and Indeterminate Outcome

A Redis error traverses several layers:

```text
Redis server -> RESP error reply / network failure
             -> Lettuce/Jedis exception
             -> Spring Data exception translation
             -> repository/cache adapter
             -> application result / HTTP response
```

Concrete exception classes change as they cross framework layers. Classify failures by **evidence**, **dispatched command**, **retry safety**, and **key semantics**.

| Error / Event | Justified Conclusion | Action |
| --- | --- | --- |
| `GET` succeeds returning nil | Key absent on that read path | Valid cache miss; do not guess why it vanished |
| `ERR unknown command` | Endpoint does not support/recognize command here | Check version, proxy/module, manifest; never retry blindly |
| `NOPERM` | ACL denies command or key pattern | Fix least-privilege ACLs; never switch to admin credentials |
| `NOAUTH`/`WRONGPASS` | Invalid authentication | Fix credentials/secrets; never treat as cache miss |
| `CROSSSLOT` | Multi-key op spans slots | Fix key schema/routing or contract |
| `READONLY` | Write hit replica/read-only endpoint | Refresh routing; retry safely within deadline |
| `OOM` on write | Redis refuses further memory allocation | Caches may skip writes; critical state must fail loudly |
| Connection timeout | Insufficient proof regarding write outcome | Separate read retries from indeterminate write outcomes |
| Timeout after `EVAL`/`EXEC`/`XADD` | Command may have executed while ACK dropped | Idempotency/receipts and reconciliation |
| Serializer/decode failure | Stored bytes mismatch expected schema | Report data error; never treat as absent key |
| `MOVED`/`ASK` | Cluster slot ownership moving | Cluster-aware routing; cap redirects/retries |

### 19.1. Never Turn Every Exception into `Optional.empty()`

Broken example:

```java
Optional<String> unsafeRead(String key) {
    try {
        return Optional.ofNullable(
            redis.opsForValue().get(key)
        );
    } catch (Exception ex) {
        return Optional.empty();
    }
}
```

Redis outages or revoked ACLs get disguised as **valid cache misses**; if the primary store is also slow, this triggers cache stampedes or false “not found” responses.

For regenerable caches, controlled fallback looks like:

```java
String readTracking(String key, String shipmentId) {
    try {
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return cached;
        }
    } catch (org.springframework.dao.DataAccessException error) {
        // Record a controlled cache-degradation metric.
        // Do not log secrets or all key names.
    }

    // AuthoritativeStore must apply authorization,
    // freshness and timeout requirements.
    return authoritativeStore.loadTracking(shipmentId);
}
```

`redis` and `authoritativeStore` are illustrative dependencies. Fallback applies only when **Redis is a cache** and the source enforces freshness, tenant scoping, and authorization. Never apply this pattern to ignore failures on sessions, OTPs, mandatory rate limiters, or receipts.

### 19.2. Write Timeouts Are Indeterminate, Not Definite Failures

```text
t0 Java sends INCRBY counter 1.
t1 Redis increments the value.
t2 Response is lost between Redis and Java.
t3 Java times out.
t4 Java retries INCRBY counter 1.
t5 The counter is now incremented twice.
```

You cannot fix this by “enabling 3 client retries”. Non-idempotent operations require persisting `operationId` and receipts alongside the effect in a fitting boundary, or changing the data model.

An app using Spring Data Redis alongside MongoDB/Cassandra/Neo4j also cannot conclude whole workflows succeeded from one Redis ACK. Use outboxes/sagas/idempotent consumers whenever events and external side effects span stores.

### 19.3. Spring Cache Can Hide Infrastructure Failures If Error Handlers Are Overly Broad

`CacheErrorHandler` lets you control how cache errors impact callers. Yet “swallow all Redis errors” fits only droppable caches where business correctness stays intact. For authorization data, quotas, or unique state, ignoring read/write errors can be unsafe. Scope error handling **by cache name and use case**, not merely exception class.

## 20. Testing Real Compatibility: Three Layers Instead of Mocking One API

Mocking `RedisTemplate` proves code invokes a method, yet **never proves the Redis deployment knows the command, app ACLs allow it, or Cluster routes keys into compatible slots**.

Testing layers:

1. **Unit tests:** TTL policies, feature fallbacks, validation, retry budgets, error mapping.
2. **Real-server integration tests:** matching Redis version/distribution/edition, real app ACLs, real client.
3. **Topology tests:** standalone, Sentinel, or Cluster matching production, exercising role shifts/redirects.
4. **Spring Data contract tests:** `RedisTemplate`/`ReactiveRedisTemplate` and direct clients handle shared bytes identically.
5. **Security tests:** TLS, ACL allow/deny, key patterns, serializers, tenant isolation.
6. **Recovery tests:** restarts, replica lag, AOF/RDB, TTLs/receipts post-failover.
7. **Negative tests:** unsupported commands, NOPERM, OOM, CROSSSLOT, and timeouts classified cleanly.

### 20.1. Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| C01 | Spring Data writes `SET EX` on Redis | Value correct, `TTL` is not -1 |
| C02 | `getAndExpire` on Redis 6.2+ with ACL grant | Reads and refreshes TTL |
| C03 | `getAndExpire` on Redis lacking `GETEX` | Capability error or approved fallback |
| C04 | Redis has `GETEX` yet ACL denies it | Classified as NOPERM, not cache miss |
| C05 | Endpoint is read-only replica | `GET` succeeds, `GETEX` rejected |
| C06 | Plain `SET` replaces key having TTL | Test catches wiped TTL |
| C07 | `TTL` returns -1/-2 | Distinguishes no-expiration from missing |
| C08 | `noeviction` hits RAM cap | Memory-allocating writes fail OOM |
| C09 | `allkeys-lru` under RAM pressure | Non-TTL keys may be evicted |
| C10 | `MULTI/EXEC` hits runtime command error | Never assumes full rollback |
| C11 | Pipeline disconnects after first command | Partial execution possible |
| C12 | Same-slot Cluster Lua script | Runs per key schema |
| C13 | Cross-slot Cluster Lua script | Explicit `CROSSSLOT` |
| C14 | Resharding emits `MOVED`/`ASK` | Client refreshes routes within deadline |
| C15 | Sentinel failover during `SET` | Indeterminate outcome reconciled when needed |
| C16 | Stream consumer crashes before `XACK` | Consumer handles redelivery idempotently |
| C17 | Pub/Sub subscriber offline | Never expects replay upon reconnect |
| C18 | Server lacks RedisJSON | `JSON.GET` unsupported, distinct from String JSON |
| C19 | Server has RedisJSON yet user lacks ACL | Distinguishes NOPERM from missing module |
| C20 | Two services use different serializers | Incompatibility detected instead of returning bad data |
| C21 | Reactive `Mono.empty` vs `Mono.error` | Errors never turn into fake cache misses |
| C22 | Stale cache fill after invalidation | Stale cache rejected on RYW paths |
| C23 | App user denied `COMMAND INFO` | App still runs via manifest/tests |
| C24 | Rolling upgrade with mixed server versions | New feature stays gated until all paths support it |
| C25 | Receipts under eviction policy | Exposes lost markers risking duplicates |
| C26 | Restart/failover with TTL keys | Separates valid expiry from non-durable write loss |
| C27 | MongoDB commits, Redis cache write fails | Never claims atomic cross-store rollback |
| C28 | Tenant A and B use cache | Zero cross-tenant access |

### 20.2. Testing Against a Real Environment Redis

Testcontainers or a disposable Redis instance works well. More important than “a container ran” is ensuring:
- Matching server version, distribution, and edition.
- Matching Redis user/ACL/TLS and topology, or dedicated suites covering them.
- Assertions on **both outcomes and failures**, not just happy paths.
- Assertions covering TTL, serializers, scripts/transactions, and failover.
- Never granting `CONFIG SET` or `FLUSHALL` to production users just to make tests convenient.

Spring Data Redis assertion example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.StringRedisTemplate;

class RedisContractTest {
    private final StringRedisTemplate redis;

    RedisContractTest(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Test
    void setWithTtlDoesNotCreatePermanentKey() {
        String key = "test:ttl:OP-101";
        redis.opsForValue().set(
            key, "value", Duration.ofSeconds(30)
        );

        Long ttl = redis.getExpire(key);

        assertNotNull(ttl);
        assertTrue(ttl >= 0L);
        assertNotEquals(-1L, ttl);
    }
}
```

This illustrates the assertions; a real integration test requires a test runner/Spring context or constructor injection. Isolate keys per run and clean up afterward; **never run against production**. Use TTLs comfortably longer than test execution to avoid flaky assertions.

### 20.3. Passing Mocks Never Proves Endpoint Support

A mock can make `getAndExpire` always return `"session"`, while real Redis throws `ERR unknown command` or `NOPERM`. True contract tests verify:

```text
Actual Redis server/distribution
  + actual application ACL
  + actual client implementation
  + actual Spring Data version
  + actual connection factory/serializer
  -> expected behavior of the business operation
```

Never test solely against a wildly different Redis image and declare production Cluster/ACL/proxy compatibility verified.

## 21. Upgrading Redis/Spring: Version Alignment Is a System-Wide Problem

Upgrades involve **independent** moving parts:

1. Upgrading Spring Boot / BOM.
2. Upgrading Spring Data Redis.
3. Upgrading Lettuce / Jedis.
4. Upgrading Redis server or switching managed Redis-compatible services.
5. Switching topology standalone → Sentinel/Cluster.
6. Changing ACLs, TLS, certificates, or credentials.
7. Enabling modules, Functions, RESP3, or new commands.
8. Changing serializers, key schemas, TTLs, or `maxmemory-policy`.

Upgrading the Redis server does not give older Spring Data new methods; upgrading the Java client does not upgrade the server. When updating dependencies, follow the compatibility matrix of **your exact Spring Boot release** rather than mixing arbitrary major versions by hand.

### 21.1. Verifiable Rollout Process

1. Document capability manifests, commands used, and per-key-group RPO/RTO.
2. Verify Boot–Spring Data–Lettuce/Jedis dependency graphs.
3. Lock baseline server versions and target topologies; verify ACLs/modules.
4. Run positive/negative tests in environments mirroring production configuration.
5. Roll out layer by layer; never invoke new commands until all traffic paths support them.
6. Monitor command errors, redirects, reconnects, read/write p95/p99, evictions/OOM.
7. Prepare rollbacks for binaries, serializers, Redis scripts/Functions, and cache schemas.
8. Test failover and recovery, not just `PING`.
9. Update deployment contracts and runbooks post-rollout.

### 21.2. Feature Gates Should Express Capabilities, Not Just Version Strings

Example:

```text
Feature: SESSION_SLIDING_EXPIRY
Required command: GETEX or tested atomic alternative
Required permissions: GETEX on session:* keys
Required route: writable key owner
Required client API: Spring Data getAndExpire tested
Business rule: absolute session deadline still enforced
Fallback: fail closed when atomic expiry cannot be guaranteed
```

Saying “Redis >= 7” **never** proves RedisJSON exists, `FUNCTION LOAD` is permitted by ACL, or a proxy forwards `GETEX` cleanly. Tie feature flags to **tested capabilities**.

### 21.3. Prepare Serializer/Schema Rollbacks Upfront

If new Java writes cache JSON schema 3 while old Java reads only schema 2, rolling back binaries breaks cache decoding. Safe compatibility steps:

- Deploy readers accepting both old and new formats before writers emit the new format.
- Include `schemaVersion` or versioned key prefixes where needed.
- Bound TTLs on old formats so transitions complete predictably.
- Never `FLUSHALL` an entire shared Redis to fix a serializer bug—you will wipe unrelated sessions/state.
- When Redis holds authoritative data, plan restorable schema migrations/rollbacks rather than merely reverting binaries.

For engine-specific features like hash-field expiration, rolling back to an older server alters semantics; keep migration plans or hold server baselines high enough.

## 22. Observing Live Runtime State, Not Just Health Checks

Signals to monitor:

| Group | Metrics | Goal |
| --- | --- | --- |
| Connectivity | Connect errors, TLS/auth failures, reconnect counts | Spot network/certificate/credential faults |
| Commands | Unknown command, NOPERM, CROSSSLOT, READONLY | Detect server/client/ACL/topology mismatches |
| Topology | MOVED/ASK, topology refreshes, failover counts | Track routing stability |
| Performance | Command p50/p95/p99, connection wait, timeouts | Separate pool, network, and server slowness |
| Memory | `used_memory`, `used_memory_rss`, `evicted_keys`, `expired_keys` | Track memory pressure and retention policies |
| Cache | Hit/miss, source fallback rate, cache fill errors | Confirm Redis genuinely relieves source load |
| Streams | Pending entries, consumer lag/idle, reclaims | Spot stalled consumers or missing ACKs |
| Scripts/Functions | Script errors, latency, unknown outcomes | Catch partial side effects or timeouts |
| Durability | Replication, AOF/RDB, restore drills | Confirm ACKs survive contracted failure models |
| Schema | Decode errors by schema/serializer version | Catch rollout incompatibilities |
| Business | Duplicate effects, RYW violations, session expiry anomalies | Measure correctness, not merely uptime |

Never attach raw Redis keys, session tokens, credentials, or operation IDs to high-cardinality metric labels. Mask sensitive data in reconciliation logs and restrict access and retention.

### 22.1. Cache Misses Differ from Cache Errors

A dashboard showing “cache hit ratio dropped” without Redis error metrics often hides an outage: the adapter is converting every exception to nil. Separate `cache_miss` (server successfully returned empty) from `cache_error` (no valid response).

In Java distinguish:
- `missing`: confirmed absent on read path.
- `expired/evicted`: inferred from telemetry/policies/logs, not merely `GET=nil`.
- `rejected`: proven ACL/command/slot/OOM denial.
- `unavailable`: connection or server-selection failure.
- `unknown write outcome`: write may have executed yet reply dropped.

Each state drives different handling depending on the use case.

## 23. Lab Exercise: One Java Application Across Three Redis Environments

A delivery system uses MongoDB as the authoritative order store, Cassandra for scan history, and Neo4j for graph projections. Redis caches tracking data and manages sessions.

The Java service uses Spring Boot, Spring Data Redis, and Lettuce, requiring:
- `opsForValue().getAndExpire` for sliding session TTLs.
- `@Cacheable` for product cards.
- `XADD`/consumer groups for tracking events.
- A Lua script mutating locks/key versions.
- RedisJSON to update a JSON path where the module is available.

Environments:

| Environment | Redis Setup | Characteristics |
| --- | --- | --- |
| DEV | Modern standalone Redis, near-admin user | All tested commands succeed |
| STAGING | Redis Cluster, restricted ACL, no RedisJSON | Two-key cross-slot script throws CROSSSLOT, `JSON.GET` missing |
| PROD | Managed/proxied Redis Cluster, `allkeys-lru` policy | App user denied `COMMAND INFO` introspection; cache and sessions risk sharing pools |

**Tasks:**

1. Build a capability matrix per feature across server/edition, client, Spring Data, ACL, and topology.
2. Explain why `PING` succeeding in staging fails to prove `GETEX` or two-key Lua works.
3. Write `SessionAccessPort` and a Spring Data adapter using `getAndExpire`; what fallback applies if the server lacks `GETEX`, and what are its limits?
4. Propose hash tags for cart/session keys without collapsing all tenants into one hash slot.
5. Classify which data tolerates `allkeys-lru` eviction vs session/idempotency data that must not vanish per contract.
6. Design a Streams consumer with `eventId`, calling `XACK` post-effect protection and handling redeliveries.
7. Distinguish a Redis String holding JSON from RedisJSON commands; propose an approach when staging lacks the module.
8. Write at least 10 integration tests covering GETEX, ACL, CROSSSLOT, serializers, Streams, OOM, failover, JSON/modules, and timeouts.
9. When production blocks `CONFIG GET` and `COMMAND INFO`, how do you verify the deployment contract without requesting admin permissions?
10. During a Boot upgrade rollout, how do you preserve data rollback compatibility with older serializers?
11. If MongoDB commits an order while Redis cache hits OOM, what should the API return and how does the cache resync later?
12. When `INCRBY` times out, how do you prevent double-counting on client retries?

**Passing Criteria:** Answers must address **server commands, ACLs, topology, Java client, Spring Data abstractions, codecs, operational config, and business semantics**. Standalone/admin tests never count as proof for production Cluster/ACLs.

## 24. Checklist for Choosing a Redis Feature in Java Applications

Before release:

1. **Use case:** which commands, freshness, atomicity, TTL, and durability are truly required?
2. **Server:** does the exact version/edition/distribution/module/managed engine support the command?
3. **ACLs:** does the app user have least-privilege command/key pattern permissions?
4. **Topology:** standalone, Sentinel, Cluster, or proxy; any slot/replica/failover constraints?
5. **Client:** compatible Lettuce/Jedis versions, RESP, TLS, timeouts, pooling, and cluster refresh?
6. **Spring Data Redis:** supported by your abstraction version and compatible with Spring Boot BOM?
7. **Codec:** String, JSON, Hash, schema version, key prefixes, and tenant/ID encoding?
8. **Atomicity:** how do pipelining, `MULTI/EXEC`, Lua/Functions, and `@Transactional` differ here?
9. **Fallback:** if a command is missing, is an alternative **contract-equivalent** or must it fail closed?
10. **Memory:** can `maxmemory`, eviction, TTLs, or OOM wipe critical keys?
11. **Persistence:** do AOF/RDB/replication/backups satisfy RPO/RTO for the data?
12. **Consistency:** is Redis cache or authoritative; are versions/watermarks and rebuilds in place?
13. **Error classification:** nil, NOPERM, unknown command, CROSSSLOT, READONLY, OOM, timeouts?
14. **Write retries:** do non-idempotent commands have operation IDs and receipts for lost ACKs?
15. **Real integration tests:** matching ACL/topology/server and framework mapping, never mocks alone?
16. **Rollout/rollback:** mixed versions, serializers, schemas, scripts/Functions/modules reversible?
17. **Observability:** latency, redirects, memory, expired/evicted keys, Streams lag, domain invariants?
18. **Security:** TLS, cert validation, secrets, and key patterns free of PII leaks?
19. **Resource bounds:** batch sizes, concurrency, backpressure, Lua runtimes, and deadlines?
20. **Deployment contract:** when a feature is absent, does the app disable optional paths, degrade safely, or reject?

### 24.1. Versioned Technical Documentation References

- [Redis Commands](https://redis.io/docs/latest/commands/): command syntax, version history, and return values.
- [Redis Configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/): memory, persistence, ACLs, and server options.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, redirects, multi-key restrictions.
- [Lettuce Reference](https://redis.github.io/lettuce/): sync/async/reactive, cluster, connection behavior.
- [Jedis Project](https://github.com/redis/jedis): Java client and release-specific APIs.
- [Spring Data Redis Reference](https://docs.spring.io/spring-data/redis/reference/): RedisTemplate, repositories, Streams, scripting, transactions, cache, reactive.
- [Spring Boot NoSQL Support](https://docs.spring.io/spring-boot/reference/data/nosql.html): auto-configuration and properties per Boot release.

Documentation URLs can evolve; always check your **exact release** and test in your own project environment. Documentation never replaces integration tests against real endpoints, ACLs, and topologies.

**Conclusion:** Redis feature availability from Java is **the intersection of three conditions: Redis server and deployment config, the Redis Java client, and Spring Data Redis/Spring Boot if used**. An API appearing in your IDE proves only one slice; a feature is truly ready when the server permits the command, the client routes and decodes properly, and the application upholds contracts for TTL, atomicity, consistency, durability, and errors. Strong designs pair **capability manifests, topology/ACL-matched integration tests, and explicit behavior when support is absent**.
