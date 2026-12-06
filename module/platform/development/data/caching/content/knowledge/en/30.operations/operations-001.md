# Separating Capacity, TTL, and Connection Configurations by Environment

A cache that runs well on a developer's machine does not necessarily operate safely in production. A personal machine has one JVM, a few hundred keys, and a local Redis without a password; production has dozens of JVMs, Redis Cluster, multi-tenant data, TLS requirements, secrets, RAM limits, and PostgreSQL sources with specific load budgets. Deploying the same configuration file containing `maximumSize=100000`, `TTL=30m`, and `redis=localhost:6379` to every environment can result in: tests failing to reproduce eviction; staging not resembling production; production accumulating overly stale data and filling up memory; or accidentally connecting to a shared Redis and deleting another system's data.

Conversely, "separating by environment" is not copying four YAML files and manually tweaking individual parameters without control. The goal is to **keep the business contract and safety invariants common**, while **making deliberate changes** to capacity, operational TTL, Redis topology, connections, retries, quotas, and observability based on dev/test/staging/prod conditions. Every override must have a source, rationale, validation constraints, and a release/rollback mechanism.

The lesson **"Separating Capacity, TTL, and Connection Configurations by Environment"** belongs to the **Operations** chapter of the **DATA_CACHING** module. The module's objective is to design caches that reduce latency and data source load while ensuring correctness, freshness, and capacity; practice cache keys, TTL, eviction, invalidation, cache stampede protection, and distributed caching; apply **Caffeine, Redis, and Spring Cache**; and measure operational effectiveness. We will build a configuration system for multi-tier caching, test it with Spring Boot, deploy it across different environments, and establish runbooks when configuration changes affect SLOs.

## 1. Why Are Three Independent Configuration Groups Needed?

Three questions require separate answers:

1. **Capacity:** how many entries/weight/bytes can be held in each cache region, JVM, and Redis node?
2. **TTL/freshness:** how long is an entry allowed to exist and be served, and under what update and invalidation rules?
3. **Connectivity:** where does the application access the cache backend, through what topology, with which timeouts/pools/TLS/credentials, and how is unavailability handled?

The three groups interact, but they do not replace one another. For example:

- Increasing TTL can **increase memory pressure**, not just increase the hit rate.
- Reducing capacity can cause an **eviction/miss storm**, not just save RAM.
- Increasing the Redis command timeout can **exhaust the source fallback deadline**.
- Switching from standalone Redis to Cluster requires a cluster-aware client, not simply changing the hostname.
- Pool configuration can increase **connection counts multiplied by JVM replicas**.
- Increasing local Caffeine size increases RAM **per instance**, unlike Redis shared capacity.

**Cache configuration must be treated as part of the performance and correctness contract, not as parameters conveniently tweaked after deployment.**

## 2. Invariants That Should Not Change Simply Because of Environment

Some constraints come from business or security requirements and should not be "relaxed in prod to increase hits":

| Invariant | Example | Why it must be preserved |
| --- | --- | --- |
| Authorization | Check permissions before every cache hit | Prevent cross-user/tenant data leakage |
| Source of truth | PostgreSQL is the ordering source | Redis eviction does not erase truth |
| Maximum data age | Reference prices no older than 30 seconds | Protect freshness |
| Version guard | Do not overwrite a newer revision with an older rev | Prevent stale fill |
| Tenant-scoped key | Tenant A/B have separate namespaces | Data correctness |
| Negative semantics | NOT_FOUND differs from CACHE_UNAVAILABLE | Do not return fake 404s |
| Deadline propagation | Expired requests do not retry indefinitely | Protect resources |
| Sensitive action | Payment/inventory verified at the source | Cache does not decide strong invariants |
| Cache security | Do not log secrets/keys containing PII | Protect data |
| No destructive tests | No `FLUSHALL` on shared Redis | Operational safety |

For example, production may use a physical TTL of 60 seconds instead of 10 seconds in dev, **but it must not exceed the 30-second hard freshness deadline** if the business does not accept it. It is necessary to explicitly state that **business limits** differ from **physical storage TTL**.

## 3. What Can Vary by Environment

| Group | Dev | Test/CI | Staging | Production |
| --- | --- | --- | --- | --- |
| Caffeine maxSize/weight | Small, easy to observe | Small to force eviction | Proportional to prod | Sized per workload/RAM |
| Physical TTL | Short or debug-oriented | Can test with fake clock | Close to prod to verify behavior | Based on SLO + memory |
| Redis topology | Local standalone | Isolated container | Prod-like Cluster | Managed/HA Cluster |
| Redis TLS/ACL | Can be simple locally | Test both TLS/ACL cases | Mandatory per policy | Mandatory per policy |
| Connection timeouts | Easy to debug but capped | Short and deterministic | Per production SLO | Budgeted per p99/deadline |
| Pool settings | Few connections | Few, with pressure cases | Representative | Per replicas/shards/limits |
| Test memory pressure | Allowed on private instance | Actively induced | In isolated cluster | No arbitrary destructive load |
| Redis data | Synthetic | Ephemeral | Synthetic/masked | Real, access controlled |
| Metrics/tracing | Controlled verbose | Assertions/fixtures | Like prod | Sampled/privacy-safe |
| Secrets | Local development store | CI secret injection | Secret manager | Secret manager/rotation |

**Staging must reflect important production mechanisms**, though not necessarily the same GB of RAM. What needs parity is **topology, policy, failover type, serialization, security, and overload behavior**; a smaller scale can suffice if tests apply proportional pressure.

## 4. "Environment" Is Not Just an Arbitrary Profile String

Define environments clearly:

- **Local dev:** single developer, dummy data, can use a standalone Redis container.
- **CI unit:** no real Redis needed, uses fake/cache instances to test algorithms and configuration.
- **CI integration:** dedicated Redis container with pinned version/policy; can intentionally induce eviction/OOM.
- **Staging:** production-like system with similar network/TLS, ACL, cluster routing, and deployment strategy.
- **Production:** live runtime prioritizing SLOs, data safety, change control, and incident response.
- **Ephemeral preview:** self-destructing, dedicated namespace, capped resource TTL.
- **Disaster recovery (DR):** standby endpoints/resources with separate topology and secrets requiring failover verification.

A Spring `prod` profile is only a **configuration label**; it does not automatically provide isolation, TLS, or reasonable capacity. You must prove the application is connecting to the right endpoint, account, and namespace.

## 5. Separating Four Configuration Layers

An operationally manageable model:

```mermaid
flowchart TD
    C[Business cache contract / invariants] --> P[Cache policy by region]
    E[Environment overlays] --> R[Runtime resource budgets]
    S[Secret manager & platform endpoints] --> CON[Redis connections / identity]
    P --> A[Validated effective configuration]
    R --> A
    CON --> A
    A --> APP[Spring Boot Caffeine / Redis adapters]
    APP --> MET[Metrics / runtime config fingerprints]
```

**Layer 1 — Contract:** tenant scope, hard freshness, allowed stale, authoritative source; may reside in code/tests/policy docs.

**Layer 2 — Cache-region policy:** `productCard`, `dashboard`, `negativeLookup` have different TTL/size/admission/serialization.

**Layer 3 — Environment runtime budgets:** Caffeine RAM per pod, Redis `maxmemory` per node, pool, timeouts, replicas, source quota.

**Layer 4 — Secret/connectivity:** Redis host, TLS, ACL username/password, cluster nodes, trust store, rotation.

The final configuration (effective configuration) is the **resolution result of all layers**. An accidental environment variable must not be able to break hard freshness without passing validation.

## 6. Parameter Classification Table: What Belongs to the Application vs. the Redis Server?

| Parameter | Layer | Where to test |
| --- | --- | --- |
| `Caffeine.maximumSize` | JVM cache instance | Unit/component |
| `Caffeine.maximumWeight`/weigher | JVM/cache region | Unit/heap load |
| Caffeine `expireAfterWrite` | Provider/application | Fake-clock/component |
| Redis `maxmemory` | Redis server/node | Redis integration/ops |
| Redis `maxmemory-policy` | Redis server/node | Redis integration/ops |
| `RedisCacheManager` TTL | App-side cache configuration | Spring integration |
| Cache key prefix | App-side identity/namespace | Unit/integration |
| Redis auth/TLS/network | Platform + client configuration | Staging/production preflight |
| Redis command timeout | Client application | Fault integration |
| Lettuce pool size | Client/application (if pooling) | Load test |
| Redis Cluster slot/routing | Cluster + client topology | Cluster integration |
| `CacheErrorHandler`/fallback | Application | Integration/chaos |
| Source bulkhead | Application/platform | Load test |
| Authz / tenant policy | Security/domain | E2E security test |

**Do not look for `maxmemory-policy` inside the `@Cacheable` annotation**, and do not expect Redis to automatically change each cache region's TTL just because `maxmemory` was adjusted.

## 7. Designing Configuration per Cache Region Instead of a Global TTL

A hypothetical service has three caches:

| Region | Data | Example TTL | Example Capacity | Rationale |
| --- | --- | --- | --- | --- |
| `product_card` | Public product info within tenant | L1 5s, L2 20s | L1 20k entries/JVM | Read-heavy, reloadable |
| `merchant_dashboard` | Revenue aggregation per tenant | L1 2s, L2 10s | L1 logical 40 MiB/JVM | Fast-changing data, large payload |
| `negative_product_lookup` | Source-verified NOT_FOUND | 3s | 2k entries/JVM | Avoid repeated misses, do not prolong 404 |
| `authorization_decision` | Sensitive permission decision | Configured per revocation SLO | Small limit | Do not cache ALLOW long without generation check |
| `idempotency_marker` | Duplicate event processing marker | Do not place in best-effort eviction pool | Durable semantics | Cannot be arbitrarily lost |

**Numbers are illustrative**, not a universal standard across industries. The main point is that **TTL/capacity are derived from data semantics**, after which environments may reduce/adjust resource budgets without changing semantics.

## 8. YAML Structure: Common Policy, Environment Overlays, and Separate Secrets

A logical configuration organization:

```text
application.yml          -> schema, safe defaults, cache region names
application-dev.yml      -> local Redis endpoint, tiny sizes
application-test.yml     -> ephemeral Redis and deterministic controls
application-staging.yml  -> staging cluster, representative budgets
application-prod.yml     -> production budgets, no credentials
Secret manager           -> Redis password/username, certificate material
Deployment manifest      -> hostnames, replicas, resource limits, source quota
```

This is only an **illustrative model**; this lesson does not create these files. Avoid putting production configuration in the common file and hoping dev/test override enough of it. If a production secret or endpoint is missing, **startup should fail** rather than falling back to localhost.

### An Important Note

The same application may use Spring profiles, a configuration server, Kubernetes ConfigMaps/Secrets, environment variables, or GitOps; choose a consistent mechanism and set clear precedence rules. Do not mix profiles, env vars, and CLI overrides without knowing **which effective value wins in the end**.

## 9. Example Common `application.yml` Without Credentials

```yaml
spring:
  application:
    name: product-service

app:
  cache:
    schema-version: 3
    enabled: true
    hard-freshness:
      product-card: 30s
      merchant-dashboard: 15s
    regions:
      product-card:
        l1-max-entries: 10000
        l1-ttl: 5s
        l2-ttl: 20s
      merchant-dashboard:
        l1-max-weight: 41943040
        l1-ttl: 2s
        l2-ttl: 10s
      negative-product-lookup:
        l1-max-entries: 2000
        l1-ttl: 3s
        l2-ttl: 3s

  source:
    max-concurrent-loads-per-instance: 8
    max-attempts-per-load: 2
```

**Dedicated binding/validation classes are required** for `app.cache` and `app.source`; Spring Boot does not understand them merely because they appear in YAML. The `hard-freshness` fields are **business constraints**; when setting L2 TTL lower than the hard deadline, `asOf`/revision must still be checked on read.

### Warning

A shared `CacheManager` with a single Caffeine builder may apply the same `maximumSize` to every region. To achieve different sizes, you must **create native caches per region and register the exact cache names**, rather than just declaring custom keys and expecting Spring to auto-configure them.

## 10. Example `application-dev.yml`: Easy to Test, Not Infinite

```yaml
spring:
  config:
    activate:
      on-profile: dev
  data:
    redis:
      host: 127.0.0.1
      port: 6379
      timeout: 500ms
      connect-timeout: 500ms

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 100
        l1-ttl: 2s
        l2-ttl: 5s
      merchant-dashboard:
        l1-max-weight: 1048576
        l1-ttl: 1s
        l2-ttl: 3s
      negative-product-lookup:
        l1-max-entries: 30
        l1-ttl: 1s
        l2-ttl: 1s
  source:
    max-concurrent-loads-per-instance: 2
    max-attempts-per-load: 1
```

Small development settings make cold cache, expiry, and eviction easy to observe; **they do not prove production capacity**. If the team debugs frequently, overly short TTLs can mask caching logic, so a test profile capable of selecting a fake clock and property overrides **in tests** is needed.

Host `127.0.0.1` only makes sense when Redis actually runs in the same network namespace or the port is mapped to the developer's machine. With Docker Compose, `redis` may be the DNS service name on the network; never assume localhost works inside a production pod.

## 11. Example `application-test.yml`: Dedicated Container, No Hard-Coded Port

```yaml
spring:
  config:
    activate:
      on-profile: test

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 3
        l1-ttl: 60s
        l2-ttl: 60s
      merchant-dashboard:
        l1-max-weight: 8192
        l1-ttl: 60s
        l2-ttl: 60s
      negative-product-lookup:
        l1-max-entries: 2
        l1-ttl: 5s
        l2-ttl: 5s
  source:
    max-concurrent-loads-per-instance: 2
    max-attempts-per-load: 1
```

Integration tests should provision the Redis endpoint **from the container runtime**, such as Testcontainers `@DynamicPropertySource` or a CI-injected endpoint. Do not declare the shared port `6379` if multiple tests run in parallel. When forcing eviction/OOM, use a **dedicated container/instance** rather than changing `CONFIG SET maxmemory` on a shared Redis.

### Separating Test Targets

- **Unit:** Caffeine fake clock/cache instance, no Redis required.
- **Integration:** isolated real Redis, pinned version/policy.
- **Staging load:** production-like topology and synthetic workload, no unapproved real data.

**Do not turn a test profile into an environment permitted to run destructive operations on production.**

## 12. Example `application-staging.yml`: Same Mechanisms, Different Scale

```yaml
spring:
  config:
    activate:
      on-profile: staging
  data:
    redis:
      timeout: 120ms
      connect-timeout: 200ms
      ssl:
        enabled: true

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 5000
        l1-ttl: 5s
        l2-ttl: 20s
      merchant-dashboard:
        l1-max-weight: 20971520
        l1-ttl: 2s
        l2-ttl: 10s
      negative-product-lookup:
        l1-max-entries: 1000
        l1-ttl: 3s
        l2-ttl: 3s
  source:
    max-concurrent-loads-per-instance: 4
    max-attempts-per-load: 2
```

Different Spring Boot versions may have **different property keys and TLS/Redis connection semantics**; check the metadata of the actual Boot version used. In staging, host/port/Cluster nodes and secrets must be supplied by deployment configuration, **not** by copying production credentials.

Staging should verify:

- TLS/ACL and secret rotation.
- Redis Cluster `MOVED`/`ASK`, failover.
- Connection pool limits, command timeout.
- Prod-like serializers/cache names.
- Redis `maxmemory-policy` of the same type as prod.
- Correct key namespaces and invalidation TTL.
- Canary/rolling restarts and cold cache.
- Alert behavior, source bulkhead, and retries.

## 13. Example `application-prod.yml`: Operational Config with Guardrails

```yaml
spring:
  config:
    activate:
      on-profile: prod
  data:
    redis:
      timeout: 100ms
      connect-timeout: 150ms
      ssl:
        enabled: true

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 20000
        l1-ttl: 5s
        l2-ttl: 20s
      merchant-dashboard:
        l1-max-weight: 41943040
        l1-ttl: 2s
        l2-ttl: 10s
      negative-product-lookup:
        l1-max-entries: 2000
        l1-ttl: 3s
        l2-ttl: 3s
  source:
    max-concurrent-loads-per-instance: 8
    max-attempts-per-load: 2
```

This is **not a recommended production configuration to copy blindly**. Every value must be derived from:

- Request deadline and cache/backend p95/p99.
- Redis node RAM and working set.
- JVM heap/cgroup memory limits, replica count.
- Source safe QPS/concurrency.
- Permission/freshness policy.
- Connection and network security.
- Retry/circuit breaker/single-flight behavior.

**Do not leave production defaulting to Redis localhost, insecure TLS, or passwords committed in the repo.** Missing valid endpoints/credentials must fail-start clearly when safe operation is impossible.

## 14. Source of Redis Hostname, Username, and Password

A deployment pattern:

```text
Application config:
    Spring Data Redis connection policy (timeouts, SSL)
Environment/deployment:
    cluster endpoints, DNS, port, client name
Secret manager:
    ACL user, password, certificate/trust roots
Runtime:
    validated effective settings (redacted)
```

Example property placeholders when the secret management system injects them:

```yaml
spring:
  data:
    redis:
      host: ${CACHE_REDIS_HOST}
      port: ${CACHE_REDIS_PORT:6379}
      username: ${CACHE_REDIS_USERNAME}
      password: ${CACHE_REDIS_PASSWORD}
      timeout: ${CACHE_REDIS_COMMAND_TIMEOUT:100ms}
      connect-timeout: ${CACHE_REDIS_CONNECT_TIMEOUT:150ms}
      ssl:
        enabled: true
```

The `${...}` syntax is a Spring configuration placeholder resolved from property sources; the environment variable names in the example are only valid when the deployment system actually provides them.

**Do not log resolved values of `password`, truststore contents, or full Redis URIs containing credentials.** If config drift auditing is needed, emit a **redacted/fingerprinted configuration** containing only non-sensitive settings.

## 15. Redis Standalone, Sentinel, and Cluster Are Three Different Configurations

A selection model:

| Topology | Connection config | Operational characteristics |
| --- | --- | --- |
| Standalone | Host/port or URI | Dev/small deployments, single server |
| Sentinel | Master name + Sentinel endpoints | Failover primary discovery; client support |
| Redis Cluster | Seed nodes list/topology refresh | 16,384 hash slots, MOVED/ASK |
| Managed proxy | Provider-supplied endpoint | Must read TLS/failover/slot handling contract |

Do not mix `sentinel.master` with `cluster.nodes` just "to be safe." An application should select **one clear topology** at runtime and validate that the configuration is not contradictory.

### Redis Cluster Topology Is Not a Single Host in Every Architecture

With a cluster-aware client, seed nodes are used to discover the topology; actual nodes can change during failover/resharding. You must verify network routing, TLS hostname validation, DNS, advertised endpoints, and client refresh/reconnect. Managed Redis proxy endpoint configurations may differ; do not assume a proxy is direct Redis Cluster.

**Topology changes between environments must be tested with the right protocol**, not just by verifying a successful `PING`.

## 16. Spring Boot Redis Property Keys Must Be Verified per Version

Spring Boot series can differ:

- Some older projects use the `spring.redis.*` prefix.
- Newer versions commonly use `spring.data.redis.*`.
- TLS config may live under `ssl.enabled` or corresponding property groups depending on the Boot version.
- Sentinel/Cluster/Lettuce pool metadata must be checked for the exact version.
- Micrometer metrics and reactive configuration may have differences.

When upgrading the framework, read the **configuration metadata of the dependency actually used** and run integration tests. Do not keep old YAML that no longer binds and assume timeouts/SSL are applied.

### Testing Effective Configuration Instead of Just Grepping YAML

At runtime, you can verify:

```text
redis connectionFactory type
topology mode (standalone/sentinel/cluster)
configured command and connect timeouts
TLS mode / trust policy (redacted)
selected cache names
TTL per region
Caffeine maximumSize/weight per region
source limiter/retry budget
```

**Do not expose passwords, secret URIs, or tokens on Actuator/public endpoints.** If `/actuator/env` and `/actuator/configprops` are enabled, they must have appropriate access control/secret sanitization.

## 17. Separating Redis Connection Timeout and Command Timeout

A request:

```text
HTTP deadline 250ms
  -> authorization 20ms
  -> L1 GET 1ms
  -> Redis connect/pool/command
  -> fallback source 140ms
  -> response 20ms
```

If the Redis command timeout is 500ms in production, the request has already expired before falling back. A policy might allocate at most 40–60ms to L2 GET, though exact numbers must be measured against SLOs.

Distinguish:

- **Connect timeout:** deadline for opening a new connection.
- **Command timeout:** deadline for waiting on a Redis command.
- **Pool acquire timeout:** wait time to borrow a connection from the pool (when used).
- **Overall operation deadline:** total cache/retry logic, propagated from HTTP.
- **Source deadline:** remaining time for the loader.
- **Retry backoff:** also consumes time within the overall deadline.

**Do not assume increasing timeouts increases resilience.** Overly long timeouts can hold threads/connections and let a cache outage cascade to the DB.

## 18. Connection Pool: Calculate by Replicas and Nodes, Not One JVM

Example:

```text
App replicas                 30 JVM
Lettuce max-active           20 connections / pool
Number of relevant pools     1 per JVM (assumed)
Total potential connections  <=600
```

If a Cluster client opens connections to multiple nodes, connections per node and actual pool counts may differ. **Do not multiply 30×20 and assert that is the exact Redis client connection count** without checking Lettuce/Netty sharing/pooling and the real topology.

Factors to measure:

- Connection count per Redis node.
- Active/idle/waiting pool metrics (if pooling).
- Pool acquire timeouts.
- Command queue depth/latency.
- Threads/event-loop/CPU.
- Redis `maxclients`/network limits.
- Autoscaling max replicas and cluster resharding.
- Whether multiple `CacheManager`s/`ConnectionFactory`s create duplicate pools.

**Lettuce can share a thread-safe connection across multiple operations when configured appropriately**; do not enable pooling solely because "production needs a pool." Pooling is necessary in certain cases (blocking/transaction/dedicated connections) but must be justified and load-tested.

## 19. Redis Memory Limit Is Server Configuration, Not Client Pool

A diagram:

```mermaid
flowchart LR
    APP[Spring Boot: RedisCacheManager TTL] --> CLIENT[Lettuce: connection/pool/timeouts/TLS]
    CLIENT --> NODE[Redis node: maxmemory + eviction policy]
    NODE --> DATA[Keyspace, TTL, evictions]
    APP --> L1[Caffeine: maximumSize/Weight, local TTL]
```

Increasing `lettuce.pool.max-active` does not increase Redis RAM. Increasing Redis `maxmemory` does not make Spring Cache TTL longer. Increasing Caffeine `maximumWeight` does not keep more Redis keys retained.

### Checking Redis Server Configuration Drift

If ops configures:

```text
expected maxmemory-policy = allkeys-lfu
actual node-3 policy      = noeviction
```

then one shard can return OOM on writes when full while other shards evict normally. Preflight/staging/monitoring must compare **effective Redis server config** against desired state; do not look only at application YAML.

## 20. Redis Namespace Needs to Separate Environment and Application

A suggested key:

```text
prod:catalog:v4:t:tenant-A:product:p42
staging:catalog:v4:t:tenant-A:product:p42
```

Ideally, **prod and staging use different Redis instances/accounts**, not just prefixes. Key prefixes remain defense-in-depth to prevent collisions when services share a backend in a controlled manner.

Requirements:

- Namespace includes app/service + environment + region/schema version.
- Tenant/resource/representation scope per security design.
- No raw passwords/PII.
- Use canonical encoding, not ambiguous concatenation.
- Redis Cluster hash tags are only for multi-key colocation, not tenant security.
- Prefix changes are a **cold cache rollout**; source QPS must be accounted for.
- Cache CLEAR must not delete another service's entire namespace.

**Different environments must have different resources or appropriate credentials**; a prefix cannot stop a staging app with overly broad credentials from reading the prod keyspace.

## 21. Caffeine L1 Capacity Is a Budget Multiplied by JVM Count

Suppose:

```text
20 JVM
Caffeine region productCard maximumWeight 40 MiB logical / JVM
Estimated resident bytes / logical byte factor = 1.6 (assumed)
```

L1 logical ceiling:

\[
20\times40 = 800\text{ MiB logical}
\]

Illustrative resident footprint:

\[
800\times1{,}6=1.280\text{ MiB}
\]

This is only a **model**; Caffeine does not guarantee a factor of 1.6 or that `maximumWeight` equals actual RAM. You must measure JVM heap and GC with real workloads.

### When Autoscaling

If replicas grow from 20 to 40, the total potential L1 footprint nearly doubles; Redis shared memory does not grow automatically, while traffic and connections may increase. Capacity parameters must be calculated **per-JVM, per-tenant, per-Redis-node, and cluster-wide** separately.

## 22. Source Fallback Capacity Must Accompany Cache Config

A system:

```text
API read QPS          = 30.000/s
Caffeine L1 hit       = 85%
Redis L2 conditional hit = 92%
```

Normal source load, ignoring coalescing/retries:

\[
Q_{L2}=30.000\times(1-0{,}85)=4.500/s
\]

\[
Q_{source}=4.500\times(1-0{,}92)=360/s
\]

During a Redis outage:

\[
Q_{\text{fallback candidates}}=4.500/s
\]

When changing L1 capacity/TTL, `H_L1` can change, leading to different source load. Therefore production config must include:

- Source load concurrency limiter.
- Global/cluster source QPS budget.
- Per-attempt timeout and retry limit.
- Single-flight per key, failure cooldown.
- Circuit breaker/cache unavailable policy.
- Allowed stale policy per business rules.
- Fallback funnel observability.

**A change request that only modifies `l1-max-entries` without evaluating source load is insufficient** for a high-traffic service.

## 23. Distinguishing Physical TTL and Freshness Contract

A cached envelope:

```json
{
  "sourceRevision": 42,
  "loadedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": {"productId": "p42", "priceMinor": 250000}
}
```

Suppose:

- L1 `expireAfterWrite` = 5s.
- Redis L2 expire = 20s.
- Hard freshness deadline = T+30s.
- Cache entry is put/promoted at T+12s.

When promoting L2 to L1 at T+12s, **do not treat the value as newly refreshed from the source** and set a new hard deadline of T+42s. Only the local physical TTL is bounded by remaining lifetime:

\[
TTL_{L1,\text{effective}}
\le \min(TTL_{L1,\text{configured}},
hardExpiresAt-now)
\]

If the Caffeine region uses fixed `expireAfterWrite` without per-entry expiry, the adapter must **check the envelope `hardExpiresAt` on read** and avoid returning expired values even if the entry physically remains.

### Clock Skew Margin

Across multiple JVMs, source/server clocks can drift. If the freshness SLO is strict, a reliable time model (source timestamp/monotonic revision, bounded clock skew) is needed, and do not promise an "exact 30s" if the system does not guarantee clock synchronization.

## 24. Environment-Specific TTLs Must Respect the Same Hard Bound

Example:

| Profile | L1 physical TTL | L2 physical TTL | Source hard freshness | Valid? |
| --- | ---: | ---: | ---: | --- |
| dev | 2s | 5s | 30s | Yes |
| test | 60s | 60s | 30s | Only if validation blocks usable hits >30s |
| staging | 5s | 20s | 30s | Yes |
| prod | 5s | 20s | 30s | Yes |
| bad prod | 90s | 180s | 30s | Dangerous without envelope deadline check |

**A physical TTL longer than the hard limit is not automatically wrong** if expired-for-business values are never returned; however, holding stale bytes wastes RAM and increases bug risk. When possible, physical TTL should be **capped at the hard deadline** for easier verification.

### Important Test Scenario

- T0 source value rev42.
- T+25s Redis hit rev42, still within hard deadline.
- T+31s Redis may still hold bytes, but adapter must reject.
- T+32s source rev43 is loaded.
- Do not resurrect rev42 from local L1 just because L1 TTL reset upon promotion.

## 25. Each Cache Type Has Its Own TTL Policy

| Result type | Freshness/invalidation | Risk if TTL is too long |
| --- | --- | --- |
| ProductCard | Source revision + update event | Stale displayed price |
| Merchant dashboard | CDC watermark, max age | Outdated metrics |
| Negative NOT_FOUND | Short TTL, invalidate on create | Newly created object invisible |
| Permission ALLOW | Revocation SLO, policy generation | Revoked user retains access |
| Stock/checkout critical | Source transaction validation | Overselling inventory |
| Immutable asset | Content-addressed key | Long TTL may be appropriate |
| Idempotency marker | Replay window/durability | Lost marker causes double effect |
| Lock lease | Ownership token/fencing | TTL is not cache freshness |

Do not lump everything into `default-ttl=1h` just to optimize hit rate. Data with **different freshness requirements** must be governed separately. Changing `authorization TTL` by environment must align with security revocation, not just performance.

## 26. Spring `CacheManager` Configuring TTL per Cache Name

With Spring Data Redis, TTL can be configured per region via `RedisCacheManager`, instead of one default applied to every cache.

```java
import java.time.Duration;
import java.util.Map;

import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachePolicyConfig {
    @Bean("redisCacheManager")
    CacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration base =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .prefixCacheNameWith("prod:catalog:v4:");

        return RedisCacheManager.builder(factory)
            .cacheDefaults(base.entryTtl(Duration.ofSeconds(5)))
            .withInitialCacheConfigurations(Map.of(
                "productCard",
                base.entryTtl(Duration.ofSeconds(20)),
                "merchantDashboard",
                base.entryTtl(Duration.ofSeconds(10)),
                "negativeProduct",
                base.entryTtl(Duration.ofSeconds(3))
            ))
            .build();
    }
}
```

**This is a structural example, not a complete implementation**: TTL/prefix must be **bound from validated configuration** per environment, not hard-coded as `prod` in a bean running across all profiles. Serializer/schema, Redis security, transaction semantics, and Spring Data version must be verified. `RedisCacheManager` config determines TTL **on put**, whereas Redis `maxmemory` is server-side.

### Unconfigured Cache Names

Define how unknown cache names are handled: **do not silently apply a long default TTL** to a new region containing sensitive data. Dynamic cache creation can be restricted where supported by the API/provider, and startup should fail if a used region lacks an approved policy.

## 27. Spring Caffeine Needs a Native Builder per Region if Capacities Differ

A simple `CaffeineCacheManager.setCaffeine(...)` typically applies the same builder to cache names created by the manager. If `productCard` limits to 20,000 entries while `merchantDashboard` limits to 40 MiB weight, you cannot assume the manager automatically picks different settings from custom `app.cache.regions`.

An example registering native caches:

```java
import java.time.Duration;
import java.util.List;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;

@Bean("localCacheManager")
CacheManager localCacheManager() {
    Cache<Object, Object> products = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(5))
        .recordStats()
        .build();

    Cache<Object, Object> dashboard = Caffeine.newBuilder()
        .maximumWeight(40L * 1024 * 1024)
        .weigher((Object key, Object value) ->
            calculateLogicalWeight(value))
        .expireAfterWrite(Duration.ofSeconds(2))
        .recordStats()
        .build();

    SimpleCacheManager manager = new SimpleCacheManager();
    manager.setCaches(List.of(
        new CaffeineCache("productCard", products),
        new CaffeineCache("merchantDashboard", dashboard)
    ));
    return manager;
}
```

`calculateLogicalWeight(value)` is a function **that must be implemented**, unit-tested, and return non-negative weights suitable for the API. The snippet must be placed in a `@Configuration` class with complete imports/beans. For production, **replace hard-coded numbers with validated configuration** and do not use raw mutable DTOs whose weights change after put.

**`maximumWeight` is measured by the weigher, not actual heap bytes.** A large region must be balanced against JVM heap, GC, and cgroup RAM.

## 28. `@Cacheable` Only Caches Properly When Selecting the Right Manager and Key Scope

Example:

```java
@Cacheable(
    cacheNames = "productCard",
    cacheManager = "localCacheManager",
    key = "#p0.tenantId().toString() + ':'"
        + " + #p0.productId().toString()"
)
public ProductCard read(ProductKey query) {
    return source.readProduct(
        query.tenantId(), query.productId());
}
```

Verify:

- Authorization in a façade always executes **before a cache hit**.
- `ProductKey` contains the required tenant/resource/representation.
- TTL/capacity apply to the correct cache instance from `localCacheManager`.
- Method is invoked through the Spring proxy, not self-invocation.
- If using Redis L2, there must be a coordinating adapter; two `CacheManager`s **do not automatically form a tiered cache**.
- Cache miss/error differs from domain NOT_FOUND.
- Source fallback has rate/concurrency limits.
- Use a separate cache name if a region requires different behavior.

Do not change **key semantics** or drop tenant validation just because the profile changes from dev to prod.

## 29. `ConfigurationProperties`: Typed Binding Instead of Scattered Env Var Reads

A good practice is binding to a typed object:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache")
public record CachePolicyProperties(
    int schemaVersion,
    boolean enabled,
    RegionSettings productCard,
    RegionSettings merchantDashboard,
    RegionSettings negativeProductLookup
) {
    public record RegionSettings(
        long l1MaxEntries,
        long l1MaxWeight,
        Duration l1Ttl,
        Duration l2Ttl
    ) {}
}
```

The record above is for **typing illustration**; it does not directly match the `app.cache.regions.product-card` structure in the earlier YAML because map/nested names differ. A real implementation must choose **one single binding schema** (e.g., `Map<String, RegionSettings> regions`) and test effective binding rather than copying this record and assuming Spring binds it automatically.

### Principles

- Clear, versioned prefix.
- Typed `Duration` instead of manually concatenating `"30s"`.
- Typed `long` capacity with documented units.
- Validation on bootstrap.
- Do not fetch Redis host/password with `System.getenv` across multiple service classes.
- Do not hard-code environments with `if (profile.equals("prod"))` at individual cache calls.
- Test that production/staging profiles have proper property overrides.

## 30. Example Typed Binding Matching YAML Schema and Bootstrap Validation

A version matching the `app.cache.regions` structure more closely:

```java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache")
public record AppCacheProperties(
    int schemaVersion,
    boolean enabled,
    Map<String, RegionPolicy> regions
) {
    public AppCacheProperties {
        if (schemaVersion < 1) {
            throw new IllegalArgumentException(
                "app.cache.schema-version must be positive");
        }
        regions = Map.copyOf(
            Objects.requireNonNull(regions, "app.cache.regions"));
        if (regions.isEmpty()) {
            throw new IllegalArgumentException("Empty cache region policy");
        }
        regions.forEach((name, policy) -> {
            if (name.isBlank() || policy == null) {
                throw new IllegalArgumentException("Invalid cache region");
            }
            policy.validate(name);
        });
    }

    public record RegionPolicy(
        Long l1MaxEntries,
        Long l1MaxWeight,
        Duration l1Ttl,
        Duration l2Ttl
    ) {
        public void validate(String name) {
            if (l1Ttl == null || l2Ttl == null
                    || l1Ttl.isNegative() || l1Ttl.isZero()
                    || l2Ttl.isNegative() || l2Ttl.isZero()) {
                throw new IllegalArgumentException(
                    "Invalid TTL for cache region " + name);
            }

            boolean byEntries =
                l1MaxEntries != null && l1MaxEntries > 0;
            boolean byWeight =
                l1MaxWeight != null && l1MaxWeight > 0;

            if (byEntries == byWeight) {
                throw new IllegalArgumentException(
                    "Exactly one L1 capacity mode required for " + name);
            }
            if ((l1MaxEntries != null && l1MaxEntries <= 0)
                    || (l1MaxWeight != null && l1MaxWeight <= 0)) {
                throw new IllegalArgumentException(
                    "Non-positive L1 capacity for " + name);
            }
        }
    }
}
```

This configuration can map the `product-card` key into an entry in `Map<String, RegionPolicy>`, and map `l1-max-entries` to the Java property `l1MaxEntries` via relaxed binding (test against your exact Spring Boot version).

### What Needs to Be Added in a Real Application?

- Enable `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(AppCacheProperties.class)`.
- Validate a **region names allowlist** so arbitrary cache names are not created unexpectedly.
- Validate that expected regions (`product-card`, `merchant-dashboard`, `negative-product-lookup`) all exist.
- Validate hard business freshness and separate TTL caps.
- Validate `l1MaxWeight` does not exceed resource RAM/per-pod budget per sizing policy.
- Validate booleans/empty values/unknown properties according to rules.
- Do not log the entire configuration object directly if it contains secrets (in other examples).
- Test from real YAML/profiles, not only constructor unit tests.

**Configuration parsing successfully does not mean it is valid for the business.** For example, a 90-minute TTL parses fine, yet prices may only be stale for 30 seconds.

## 31. Cross-Constraints Between TTL, Capacity, and Source

A validation service should check these conditions:

\[
TTL_{L1} \le TTL_{\text{hard}}
\]

\[
TTL_{L2} \le TTL_{\text{hard}}
\]

\[
N_{\text{replicas,max}}\times
M_{L1,\text{estimated}} \le
M_{\text{cluster budget}}
\]

\[
Q_{\text{source physical attempts, p99}}
\le Q_{\text{source allowed}}
\]

The first two inequalities may require **runtime envelope validation** if physical TTL is intentionally longer than hard freshness. The last inequality must be **measured under real traffic or representative workload**; it cannot be proven from YAML alone.

### Policy Validation Example

```text
productCard:
    business maxAge = 30 seconds
    configured L2 TTL = 20 seconds
    configured L1 TTL = 5 seconds
    -> PASS

negativeProduct:
    negative maxAge = 5 seconds
    configured L2 TTL = 15 seconds
    -> FAIL unless adapter independently enforces maxAge

authorizationDecision:
    revocation objective = 2 seconds
    L1 ALLOW TTL = 1 minute
    generation source not rechecked
    -> FAIL
```

Do not turn "failed to parse configuration" into silently disabling the cache if doing so sends all requests straight to the DB. For critical dependencies, **fail startup with a clear message** or use an explicit guarded degraded mode.

## 32. Validating Parameters by Unit: Avoiding Byte, MiB, and Millisecond Confusion

Common configuration mistakes:

```text
max-weight: 40             # Author thought 40 MiB
max-weight: 41943040       # 40 MiB if unit is logical bytes
timeout: 500               # milliseconds? seconds? unit binding?
ttl: 30                    # 30 seconds or 30 minutes?
```

Good conventions:

- Use `5s`, `150ms`, `2m` for Duration properties.
- Name memory properties explicitly, e.g., `max-weight-bytes`, or document units.
- Redis memory quotas use the format accepted by the backend and per Redis instance.
- If using `@DataSizeUnit` or typed `DataSize`, verify framework binding/version.
- Caffeine weigher must use the same unit as `maximumWeight`.
- Do not manually write `long x * 1024 * 1024` if overflow is possible.
- Enforce sensible min/max bounds, not just `> 0`.
- Unit test round-trips for both large values and boundaries.

### Testing Invalid Configurations

```text
TTL = "-5s"                 -> startup must fail
maxEntries = 0              -> startup must fail
maxWeight = 0               -> startup must fail
maxEntries + maxWeight both -> startup must fail
Redis TLS = false in prod   -> policy check must fail
Redis host = localhost prod -> policy check must fail
source bulkhead = -1        -> startup must fail
```

**Unit confusion is a real operational cause of incidents**, not just a YAML style issue.

## 33. Connection Configuration Must Not Be Hard-Coupled to Cache Data Policy

An anti-pattern:

```java
if (environment.equals("prod")) {
    redisHost = "redis-prod.internal";
    productTtl = Duration.ofHours(1);
    maxEntries = 100000;
} else {
    redisHost = "localhost";
    productTtl = Duration.ofSeconds(5);
    maxEntries = 1000;
}
```

The code above couples **topology, business TTL, and capacity** into one conditional branch. When adding staging/DR, operators have to edit code instead of a validated config.

A better direction:

```text
RedisConnectionProperties:
    topology, endpoint, TLS, credentials reference,
    connect timeout, command timeout, pool

CacheRegionPolicy:
    region, key schema, TTL, max count/weight, admission

SourceFallbackPolicy:
    retry budget, source permits, deadlines, circuit breaker
```

Each environment then overrides each group **independently** for its own rationale, without altering hard security semantics.

## 34. Secret Injection: Do Not Put Passwords in `application-prod.yml`

Do not do this:

```yaml
spring:
  data:
    redis:
      password: "my-prod-redis-password"
```

Reasons:

- Secrets end up in Git history/CI logs.
- Repository readers do not necessarily have backend access rights.
- Rotation requires cumbersome source edits and redeployments.
- Some logging systems print resolved properties if configs are unmasked.
- Staging may accidentally share the production credential.

Instead:

- Secret manager issues credentials per environment and workload identity.
- TLS and hostname verification per policy.
- Least-privilege ACL scope for Redis commands/keys.
- Rotation has reconnect, overlap/cutover, and testing plans.
- Audit secret changes through the platform.
- Do not emit secrets into metrics/traces/Actuator/logs.
- Tests without credentials must fail cleanly, never falling back to unauthenticated Redis.

**An environment variable is also a secret-bearing channel**; process/config read permissions and CI/CD injection must be protected, rather than assuming env vars are automatically secret.

## 35. TLS and Trust Store Must Be Verified at Runtime

Enabling a flag `ssl.enabled: true` is not enough if:

- Endpoint/certificate hostname does not match.
- Trust store is misconfigured.
- Proxy/LB requires SNI.
- Redis Cluster advertises nodes unreachable via the TLS route.
- Client disabled certificate validation in dev and copied it to prod.
- Certificate rotation has not been tested.
- Managed Redis has a different TLS contract.

A production preflight should verify:

```text
TLS enabled? true
Certificate validation enabled? true
Endpoint name verified? true
Trust roots valid/current? true
Redis ACL credential present? yes (redacted)
Connection mode matches backend topology? yes
Command timeout within request budget? yes
```

**Do not enable insecure trust-all to "fix" certificate errors.** Fix PKI/hostname configuration and verify network paths.

## 36. Redis ACLs by Service and Namespace

In Redis, ACLs can restrict commands/key patterns per deployment. However:

- Key prefixes are logical partitions, not automatic authorization.
- Redis Cluster hash tags are only for co-location, not ACLs.
- A service credential allowed to `GET/SET` all keys can read another service's data if namespaces share a backend.
- A misconfigured cache key can delete important keys on `@CacheEvict`.
- Redis snapshots/backups and admin credentials remain access vectors that require control.

### Separation by Environment

```text
dev principal     -> dev Redis instance / least privilege
test principal    -> ephemeral test Redis instance
staging principal -> staging Redis service and prefix
prod principal    -> prod Redis cluster and designated key patterns
```

If the same backend serves multiple tenants, application authorization and scoped keys remain mandatory. Redis ACLs generally authorize by application/service, **not automatically verifying tenant users inside a JWT**.

## 37. Connection Pool Exhaustion Is a Failure Mode Requiring Dedicated Config

Example:

```text
30 JVM
per-JVM max connections (assumed) = 25
potential connections = 750
Redis server maxclients = 1000
additional jobs/admin connections = 400
```

The estimated total of 1,150 can exceed `maxclients`, causing connection errors. This is only an illustrative model when each JVM actually uses a pool of 25 connections; real Lettuce may share connections depending on operations and Cluster topology.

Needs testing:

- Pool-acquire wait/timeouts.
- Startup burst when many pods connect simultaneously.
- Reconnect/failover when nodes change.
- Connection leaks or blocked operations.
- HPA scaling up replicas.
- Number of `ConnectionFactory`s/`CacheManager`s in the service.
- Redis server rejected connections.
- Impact on HTTP p99 and source fallback.

**A large pool can increase overload** and does not always make Redis faster. Size it based on traffic/command throughput and real topology.

## 38. Timeout, Retry, and Circuit Breaker Configurations Must Be Coordinated

A policy example:

```yaml
app:
  cache-resilience:
    redis-read:
      max-attempts: 2
      overall-budget: 80ms
      jitter-enabled: true
    source-fallback:
      max-concurrent-loads-per-instance: 8
      max-attempts: 1
      max-queue-wait: 10ms
```

This is a **custom schema requiring binding and implementation**, not configuration automatically applied to Spring/Lettuce or Resilience4j.

### What Must Be Checked?

- `maxAttempts` is the **total number of attempts including the first**.
- Does the driver perform internal retries/redirects?
- Do per-attempt connect/command timeouts fit within the overall budget?
- Does total delay + attempts stay within the HTTP deadline?
- Is source fallback protected by a limiter during Redis errors?
- Does an OPEN circuit breaker reduce Redis attempts?
- Should a failed cache PUT be retried or treated as best-effort?
- Does after-commit EVICT have a durable retry/consistency protocol?
- Do not blindly retry `INCRBY` on timeout after side effects.

**Changing Redis timeout without updating retry/fallback policies can cause timing bugs and source overload.**

## 39. Disabling Cache Config Needs Safe Modes

Sometimes the cache must be disabled:

- Cross-tenant cache key collision detected.
- Incompatible serialization schema.
- Prolonged Redis outage.
- Invalidation pipeline is unsafe.
- Need to route critical reads to the source for investigation.

However, `app.cache.enabled=false` **does not mean the source can handle all traffic**. If 30,000 QPS previously had a 99% cache hit rate, bypassing can generate nearly 30,000 source queries/s if unlimited.

### Defining Modes

| Mode | Read path | Condition |
| --- | --- | --- |
| `NORMAL` | L1→L2→source | Normal state |
| `BYPASS_L2` | L1→bounded source | Redis unavailable/bad schema |
| `BYPASS_ALL` | Bounded source | Cache data has security/correctness bug |
| `READ_ONLY_CACHE` | Allow GET, restrict PUT | Be careful with freshness/eviction |
| `DEGRADED` | Stale within contract or 503 | Source overloaded |
| `DISABLED_UNSAFE_REGION` | Fail-safe for sensitive region | Do not serve wrong data just to increase 200s |

These modes are **application orchestration patterns**, not built-in modes in the Spring Cache abstraction. Switching modes requires an owner, audit, flag TTL, safe defaults, and a runbook; never relax authorization when bypassing.

## 40. Distinguishing Restart-Required vs. Dynamically Changeable Config

Not every change can be applied "hot":

| Component | Impact of change | Strategy |
| --- | --- | --- |
| Caffeine `maximumSize`/Weight | Policy API may allow direct changes, but adapter/controller must manage | Pin/version and test |
| Caffeine fixed builder TTL | Requires rebuilding cache or adjustable expiry policy | Rolling restart, cache generation |
| `RedisCacheManager` TTL | Usually applies to new writes per config/bean | Controlled bean restart/refresh |
| Redis key prefix/schema | Creates new logical namespace | Migration/warmup |
| Redis connection credentials | Reconnect/rotation | Coordinated secret rotation |
| Redis topology endpoints | Topology refresh/client recreation | Canary/failover testing |
| Redis server `maxmemory` | Server-side resource policy | Controlled infrastructure change |
| Redis server eviction policy | Affects entire instance keyspace | Change control, pressure testing |
| Source bulkhead permits | Can be dynamic if implementation supports | Validate and guard budget |

### TTL Changes Do Not Immediately Alter Existing Keys

If Redis previously ran `SET EX 300`, changing config TTL to 30s **does not make all old keys expire after 30s**. New writes may use 30s, while old keys retain their original expiry.

If policy requires immediate enforcement of the new age limit:

- Keep hard deadline in the envelope and enforce on GET.
- Bump cache schema/generation with controlled warmup.
- Targeted invalidation per cache region.
- Run a safe migration script **only if approved**.
- Do not default to `FLUSHALL` on shared Redis.

**A config change may involve a mixing phase of old/new entries**, which must be described in the rollout plan.

## 41. Dynamic Refresh Must Not Create a Half-Old, Half-New State

For example, a runtime hot-refresh changes:

```text
Region productCard:
    l1TTL: 5s -> 15s
    l2TTL: 20s -> 60s
    hard freshness: 30s
```

If one bean picks up the new TTL while another still uses the old hard deadline, strange behavior can result. Greater risks occur when:

- `ConnectionFactory` changes endpoint before `CacheManager`.
- Cache key prefix changes while the EVICT path still uses the old prefix.
- One JVM has updated config while another has not.
- In-flight requests mix old and new policies.
- Metric labels do not tag config revision.
- A new cache tier opens a namespace before the source limiter is adjusted.

### Guidance

- Maintain a **config revision/epoch** for a related set of changes.
- Validate the full snapshot before activation.
- Swap related components atomically at application scope, or use a backward-compatible rolling release.
- Do not assume `@RefreshScope` solves all side effects/reconnects/old entries.
- Have a rollback strategy covering behavior when the keyspace holds both old and new versions.

**A system running two config revisions concurrently is normal during rolling deployments**, but it must be designed and tested upfront.

## 42. Process for Releasing Capacity Changes

Suppose you want to raise `productCard L1 maxEntries` from 20,000 to 40,000:

1. Document the problem statement: too many evictions or high source load?
2. Measure current entries, hits/misses, source QPS, object sizes, heap/GC.
3. Estimate memory delta **per JVM** and maximum replicas.
4. Check pod/container memory limits and restart/OOMKill risk.
5. Run staging/load tests with a similar distribution.
6. Select a canary subset of pods with the new config.
7. Measure delta hit rate, heap/GC/p99, Redis traffic, DB load.
8. Observe at least one meaningful workload cycle.
9. Roll out gradually; do not restart all pods simultaneously.
10. If GC/heap degrades, roll back; check source impact from cold restarts.
11. Update desired state/config revision and documentation.
12. After rollout, verify effective configuration across all replicas.

**Increasing size does not guarantee significantly higher hits**, especially with low key reuse or oversized payloads. Use a capacity–hit–source curve, not just free memory.

## 43. Process for Releasing TTL Changes

Suppose you want to increase Redis `productCard` TTL from 20s to 120s:

1. Verify business hard freshness. If max age = 30s, a 120s config is only acceptable if the adapter blocks values older than 30s.
2. Measure current L2 misses, source QPS, eviction pressure.
3. Estimate increased key residency/memory.
4. Determine whether post-update invalidation is reliable.
5. Plan for old keys, old/new TTLs, and per-region migration.
6. Test stale scenarios after DB commit, event lag, Redis PUT timeout.
7. Monitor `served_data_age_seconds` and revision gaps.
8. Canary the new TTL with an explicit config revision.
9. Halt rollout if memory pressure, stale served, or source SLOs degrade.
10. Rollback does not automatically alter old keys' TTLs: a hard deadline/generation strategy is needed.

### Long TTLs Do Not Always Prevent Cache Stampedes

Data expiring simultaneously can still cause bursts even with long TTLs. Consider soft refresh, jitter applied to **physical TTL** when contract allows, admission, single-flight, and source bulkheads.

**Jitter must not push the hard deadline past business limits**, and `RedisCacheManager` does not provide a per-entry TTL jitter policy by default across all providers/versions.

## 44. Process for Changing Redis Endpoint or Topology

A migration from standalone to Cluster should not just edit `host`. Steps:

1. Review client mode supporting the new topology.
2. Check Redis Cluster slot routing, `MOVED`/`ASK`, key hash tags.
3. Verify TLS/ACL/certificates across nodes.
4. Choose serialization/key prefix/generation migration.
5. Define semantics while the cache is cold on the new Cluster.
6. Size `maxmemory`/policy **per shard**, not using a fake cluster RAM total.
7. Canary with read/write test keys and negative caches.
8. Verify cache GET nil vs. timeout/`CLUSTERDOWN`.
9. Verify source protection while the cache is warming.
10. Measure client reconnects, Redis command errors, and per-node latency.
11. Keep a rollback endpoint with old cache data **only if still valid**.
12. Do not treat Redis cache replication/backups as the business source of truth.

### Things That Can Break

- Multi-key Lua scripts require keys in the same hash slot.
- Clients configured for a single standalone node cannot route slots.
- Unreachable DNS/advertised addresses.
- Connections/pools multiply by the number of nodes.
- Different Redis ACL/trust stores.
- Different latency/failover behavior.
- Source load spikes while the new prefix is cold.

**Connectivity preflight must run functional GET/SET/DEL tests in a safe namespace**, not just TCP connect.

## 45. Canary and Rollback: Account for Cache Coldness

A new config rollout might look like:

```text
Deployment A:
    key prefix v3, Redis warm
Deployment B canary:
    key prefix v4, Redis cold
```

If 10% of traffic goes to canary B, that portion can generate heavy source load even if B has no errors. Rolling B back to A may restore hit rates, but if v3 keys already hold stale data past the hard deadline, they should not be reused.

### Canary Guardrails

- Cache usable hit ratio.
- API p95/p99.
- Redis GET/SET error rate.
- Actual physical source queries.
- Source limiter rejections.
- Caffeine JVM heap/GC.
- Redis memory/eviction per shard.
- Stale served / `minRevision` unmet.
- Tenant scope mismatches.
- Config revision adoption.

**Do not push 100% traffic before verifying the source has headroom for a cold cache.** If code changes schema/value format, rollback compatibility must be evaluated separately.

## 46. Testing Direction for Dev/Test/Staging/Prod Configurations

A test suite:

| Test | Dev | Test/CI | Staging | Prod preflight |
| --- | --- | --- | --- | --- |
| Config binding + validation | Yes | Mandatory | Yes | Mandatory |
| TTL/hard freshness cap | Yes | Mandatory | Yes | Mandatory |
| Per-cache region size/weight | Yes | Mandatory | Yes | Startup/effective checks |
| Redis endpoint identity | Local | Testcontainer | Staging-only | Prod-only |
| Redis TLS/ACL | Per local | With/without cases | Mandatory | Mandatory |
| Redis Cluster failover | Not required | Nightly container | Mandatory | Planned game day |
| `maxmemory-policy` pressure | Yes on test Redis | Mandatory isolated | Isolated test cluster | Non-destructive |
| GET timeout fallback | Yes | Mandatory | Controlled chaos | Monitor |
| Key namespace/tenant | Yes | Mandatory | Mandatory | E2E audit |
| Source max load budget | Mock/synthetic | Load tests | Load tests | Alert |
| Secret rotation | No prod secrets | Mock/test | Real test | Controlled rollout |
| Config drift detection | Optional | Contract test | Yes | Mandatory |
| Canary/rollback | Local sim | Pipeline test | Rehearsal | Change management |

**Production is not a lab for intentionally exhausting Redis RAM.** Use staging/ephemeral clusters and approved planned game days.

## 47. Spring Tests: Confirming Property Binding and Fail-Fast

An illustrative test using `ApplicationContextRunner` or `@SpringBootTest`. Validator logic example:

```java
import java.time.Duration;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@Test
void rejectsRegionWithInvalidTtl() {
    var invalid = new AppCacheProperties.RegionPolicy(
        100L, null,
        Duration.ofSeconds(-1),
        Duration.ofSeconds(20)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new AppCacheProperties(
            3, true, Map.of("product-card", invalid)
        )
    );
}
```

This is a **constructor validation test**; it does not prove Spring can bind YAML. You must test with `ApplicationContextRunner` and properties using real names:

```text
app.cache.schema-version=3
app.cache.regions.product-card.l1-max-entries=100
app.cache.regions.product-card.l1-ttl=5s
app.cache.regions.product-card.l2-ttl=20s
```

After the context starts, assert:

- Key `product-card` exists in the map.
- `l1MaxEntries==100`.
- `l1Ttl==PT5S`.
- `l2Ttl==PT20S`.
- Real `CacheManager` bean picks up these policies.
- Omitting TTL or using a negative TTL causes startup to fail.

**Constructor tests and Spring configuration binding tests are two separate tests**; both are valuable.

## 48. Integration Test: Each Profile Points to the Right Redis Backend

A configuration test can use separate containers:

```text
Container A: Redis for test/dev simulation
Container B: Redis for staging-like simulation

Start Spring app with profile=test:
    app writes safe test key K
    assert K present in Container A
    assert K absent in Container B

Start Spring app with profile=staging-like:
    app writes safe test key K2
    assert K2 present in Container B
    assert K2 absent in Container A
```

Do not use **production endpoints** in tests. To avoid external DNS/credential dependencies, inject endpoints via `@DynamicPropertySource` or test-specific property overrides.

### What Behaviors Must Be Verified?

- `ConnectionFactory` connects to the right host/port/topology.
- Cache GET/SET uses the right namespace.
- TTL per cache region.
- Serializer passes round-trip.
- Credentials/TLS tested per policy.
- Startup fails if endpoint is missing in a required profile.
- No fallback to localhost Redis in production when env vars are missing.
- App has least-privilege permissions, not using admin credentials to mask errors.

**Checking connection with just a ping is insufficient** if cache PUT uses different serialization/prefix/ACL.

## 49. Testing Redis Server Memory Policy Separately from Client Config

In an isolated Redis test node:

```text
maxmemory = 64 MiB
maxmemory-policy = allkeys-lfu

Run app profile=staging-like:
    write enough test values under test prefix
    verify evicted_keys delta >0
    verify reload source works
    verify memory/latency within test bounds
```

Then isolated test `noeviction`:

```text
maxmemory = 64 MiB
maxmemory-policy = noeviction

Write until an allocating SET fails:
    cache PUT error is recorded
    source value is not turned into NOT_FOUND
    retry is bounded, not infinite
```

Some Redis operations still succeed near `maxmemory`; do not assert all GET/SET calls fail identically. And under `volatile-*`, only keys with a TTL are eviction candidates.

**Do not edit a fake Redis server policy in app config** and assume it takes effect. Tests must check `CONFIG GET`/`INFO` on the corresponding Redis test instance or provider-supported configuration retrieval.

## 50. Observability: Reporting Effective Config Without Leaking Secrets

During an incident, you need to answer:

```text
Service product-service:
    profile=prod
    deployment revision=v1.42.7
    cache policy epoch=2026-12-05-a
    productCard.l1MaxEntries=20000
    productCard.l1Ttl=5s
    productCard.l2Ttl=20s
    redis.mode=cluster
    redis.tls=true
    redis.commandTimeout=100ms
    source.maxConcurrentLoads=8
    redis.user/password=REDACTED
```

Values can be exposed through **restricted diagnostics**, metrics with small finite dimensions, or redacted startup logs.

### Cardinality

Do not create a new Prometheus `configEpoch` label on every config change if cardinality is unmanaged; keep an info/gauge metric with one active time series per deployment using bounded labels, or keep deployment metadata outside metrics. Never put raw endpoints/passwords or tenant/user IDs in labels.

### Metrics to Read Alongside Policy

- `cache_lookup_total{tier,region,outcome}`.
- Caffeine entries/weight/evictions, JVM heap/GC.
- Redis memory/`evicted_keys`/`expired_keys` per shard.
- Redis GET/PUT timeouts/errors.
- Fallback requested/admitted/rejected.
- Source actual QPS/in-flight/pool wait.
- API p95/p99, 5xx/degraded.
- Freshness/revision lag.
- Cache scope mismatches/security indicators.

**A config can be syntactically valid yet miss SLOs when workload shifts**, so post-startup monitoring is always required.

## 51. Calculating Source Pressure When Reducing Cache Capacity

Suppose:

```text
Before:
    API QPS = 40.000/s
    L1 hit = 92%
    L2 conditional hit = 95%
    Source safe QPS = 500/s

After change:
    L1 size halved
    Observed L1 hit drops to 80%
    L2 conditional hit remains 95%
```

Initially:

\[
Q_{\text{source,before}}
=40.000(1-0{,}92)(1-0{,}95)
=160/s
\]

After the change:

\[
Q_{\text{source,after}}
=40.000(1-0{,}80)(1-0{,}95)
=400/s
\]

That leaves 100/s headroom if the real source budget is 500/s. During a Redis outage:

\[
Q_{\text{fallback candidates}}
=40.000\times0{,}20=8.000/s
\]

This can exceed the budget by **16×** without a limiter/coalescing. Thus reducing L1 RAM to save costs must be paired with checking **source fallback capacity** and Redis-unavailable behavior.

### A Better Measurement

Use source **physical attempt** metrics, not just candidate calculations. One request may execute multiple queries, or 1,000 requests for the same key may coalesce into one load; retries can multiply physical attempts.

## 52. Calculating Caffeine RAM by Replicas and Policy

Suppose `merchantDashboard` uses `maxWeight=40 MiB logical/JVM` and the system has 30 JVMs:

\[
M_{\text{logical,L1,max}}
=30\times40=1.200\ \mathrm{MiB}
\]

If an average resident footprint factor of 1.8 is measured (separate assumption):

\[
M_{\text{resident,estimate}}
\approx1.200\times1{,}8=2.160\ \mathrm{MiB}
\]

This **is not a hard limit**, because Caffeine's logical weigher may not reflect the object graph, peak allocations, and other heap usage.

### When Scaling Replicas

Autoscaling up to 60 JVMs can double the theoretical total L1 budget even if total traffic stays constant. Per-JVM policy should be chosen based on:

- Hot set locality per instance.
- Available heap/cgroup limit.
- GC/p99.
- Min/max replica counts.
- Redis traffic reduction.
- Cost/availability tradeoff.

**Setting `maxWeight` to 40 MiB does not mean the process uses only 40 MiB of RAM.**

## 53. Redis Cluster Capacity Must Be Calculated per Shard

Example:

```text
Redis Cluster: 3 master shards
Each master maxmemory: 4 GiB
Nominal aggregate master maxmemory: 12 GiB
Shard #1 used: 3.9 GiB
Shard #2 used: 2.0 GiB
Shard #3 used: 2.0 GiB
```

Even though aggregate usage is ~7.9/12 GiB, shard #1 is **nearly full** and can evict/error on writes before the other shards.

Possible causes:

- Hash tags co-locating too many tenant/product keys.
- A set of hot keys concentrated in specific slots.
- Shard #1 holding larger payload values.
- Reshard/failover/replica buffers altering memory behavior.
- Source fallback skewed by region/tenant rather than uniform.

### Adjustments

- Check key distribution and hash tag scope.
- Size per-shard headroom.
- Evaluate safe reshuffling/resharding.
- Admission/region separation.
- Do not claim Redis Cluster balances keys by RAM bytes automatically.
- Measure per-node `used_memory`, `evicted_keys`, `maxmemory-policy`.

**Cluster topology and memory budget must be evaluated together**, not inferred from aggregate RAM.

## 54. Key Namespace Migration Must Not Break Tenant Isolation

A rollout:

```text
old prefix: prod:catalog:v3:
new prefix: prod:catalog:v4:
```

May be needed when:

- Changing serialization/schema.
- Changing logical key dimensions.
- Changing how representations are cached per permission scope.
- Changing TTL/freshness policy enough that old entries are no longer valid.

However, **do not build prefixes like `prod:{tenantId}` if `tenantId` comes from an unauthenticated header**. Keys must be constructed from authorized tenant/resource/audience.

### Negative Caching

If v3 cached `NOT_FOUND` under `tenant A` and v4 drops tenant scope, a negative response can block valid access for tenant B. Migrations must test:

- Same resource ID across two tenants.
- U1/U2 with different roles.
- Cache HIT after revocation.
- Negative results.
- Source version/`minRevision`.
- Stale fill/invalidation.
- Backward/forward serializer compatibility.

**Changing prefixes does not fix all security bugs**; authorization must still be checked on cache hits.

## 55. Staging Does Not Need Real Data to Measure Memory Pressure

When a product holds sensitive data, staging should use:

- Synthetic dataset with similar key cardinality.
- Representative payload sizes/distributions without PII.
- Request skew/hot-key profile from **sanitized statistics**, not raw user key dumps.
- Similar TTL and invalidation traffic.
- Similar account/tenant data churn rates.
- Comparable Redis Cluster topology.
- Exact versions/serializers.
- Permitted error/failover scenarios.

**Representative key counts and payload sizes matter more than copying production data.** If staging only has dozens of small keys, capacity/p99 tests do not prove production behavior.

## 56. Managing Config Drift via GitOps and Runtime Inspection

Drift occurs when:

```text
Git desired:
    Redis maxmemory-policy = allkeys-lfu

Node actual:
    maxmemory-policy = volatile-lru

Application desired:
    productCard TTL = 20s

Runtime bean:
    productCard TTL = 300s (old config)
```

Possible causes:

- Ops modified runtime manually.
- A pod kept old config during a rolling deploy.
- Unexpected env var override.
- Secret/config refresh not yet propagated.
- Wrong Spring Boot version key causing property not to bind.
- Redis node replaced with an instance configured differently from baseline.
- Per-cache policy not applied because a different `CacheManager` bean was selected.

### Detection Mechanisms

1. Store desired config in version control/config service.
2. Pin image/version and deployment revision.
3. Expose redacted config metadata to operators.
4. Startup validation on every pod.
5. Compare effective Redis server config against desired state.
6. Alert when drift affects TLS, `maxmemory`, TTL, key namespace, pool.
7. Maintain clear ownership and change control.
8. Avoid continuously auto-mutating Redis server runtime when drift stems from deployment; reconcile via platform design.

**Config in YAML is intent; active runtime config must be observed and proven.**

## 57. Configuration Rollout and TTL Shift: Migration Window

Example rolling deploy over 10 minutes:

```text
At T0:
    80% JVM still config v1: TTL=20s
    20% JVM config v2: TTL=10s

At T+5m:
    Redis contains entries written by both policies
    Some keys are v1 entries with 20s remaining
    Some keys are v2 entries with 10s remaining
```

If the goal is merely performance/gradual TTL reduction, coexistence may be acceptable. If the goal is **urgently shortening hard freshness from 20s to 5s**, you cannot just wait for keys to expire under the old TTL when the business requires immediate enforcement.

Safe path:

- Hard freshness in envelope/validator enforced per current policy.
- Bump generation/prefix if old representations must not be used.
- Targeted invalidation or cache region rebuild.
- Never `FLUSHALL` shared Redis.
- Verify revoked users cannot reuse cached ALLOW.
- Have a rollback plan and metrics distinguishing config revisions.

**Policy changes need a migration strategy while old cached values remain alive.**

## 58. Applying Policies Safely with Spring Boot Actuator

Actuator can help with:

- Health/liveness/readiness.
- Metrics/Prometheus.
- Configuration properties introspection when enabled.
- Environment properties introspection when enabled.

However, distinguish:

- Redis unavailable may be **cache degraded**; not every endpoint must stop receiving traffic if source fallback has sufficient budget.
- Dropping readiness when cache fails can remove all pods from the load balancer and worsen an outage; policy must fit the architecture.
- Losing an authz-critical cache backend may require fail-closed behavior.
- Do not expose `env`, `configprops`, or secret-containing endpoints to the Internet.
- A `PING` health check does not prove GET/SET serialization, TTL/policy, or permissions.
- Readiness checks must have timeouts and must not become a traffic source overloading Redis.

**Separate cache operational health from business request capability**; a successful Redis ping does not prove cache configuration is correct.

## 59. When to Fail-Fast, Fail-Open, or Degrade

| Configuration issue | Approach | Rationale |
| --- | --- | --- |
| Prod missing required Redis credentials/TLS | Fail startup or block deploy | Do not run insecure |
| Negative cache region TTL / size 0 | Fail startup | Meaningless config |
| Cache key missing tenant scope | Block region/deploy | Security correctness |
| Redis GET timeout on best-effort cache | Degraded/bounded source fallback | Availability if source handles it |
| Redis SET timeout after successful source READ | Can return source value | Cache PUT is usually best-effort |
| Redis EVICT after source COMMIT failure | Durable retry/reconciliation | Do not make false coherence promises |
| Authz cache/permission backend unavailable | Fail-closed if unverifiable | Do not grant blind permissions |
| Redis Cluster DR not yet warmed | Rate-limit/warmup/degraded | Protect source |
| Negative cache TTL violates creation/revocation policy | Fail config validation | Do not return fake NOT_FOUND |
| Redis backend out of RAM | Evict per policy or explicit write error | Do not classify as source NOT_FOUND |

**Fail-open cache means skipping optimization to read the source**, never skipping authorization or freshness contracts.

## 60. Environment and Config Error Test Matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| 01 | Dev has dedicated local Redis | Connects locally, never touches prod keyspace |
| 02 | CI test injects ephemeral port | Does not hard-code `localhost:6379` |
| 03 | Staging TLS enabled | Proper cert verification |
| 04 | Prod missing password/ACL | Startup fails with reason |
| 05 | Prod `host=localhost` due to missing env | Guardrail fails |
| 06 | Old `spring.redis` key fails to bind on newer Boot | Contract test detects |
| 07 | Wrong Redis Cluster/Sentinel mode | Startup/connectivity preflight fails |
| 08 | Wrong SSL truststore/hostname | TLS failure, no trust-all |
| 09 | Redis client pool too small | Pool wait timeout metrics |
| 10 | High pool × replicas | Redis `maxclients`/source analysis |
| 11 | Product TTL configured > hard deadline | Validation/GET guard blocks |
| 12 | Negative TTL longer than creation freshness policy | Fails policy |
| 13 | Permission cache ALLOW remains after revoke | Does not mistakenly return permission |
| 14 | Caffeine `maxEntries=-1` | Startup fails |
| 15 | Both `maxEntries` and `maxWeight` set | Startup fails |
| 16 | Logical `maxWeight` does not match actual bytes | Capacity/load test clarifies |
| 17 | Undeclared region name | Fails/bounded explicit default |
| 18 | Wrong `CacheManager` bean selected | Integration test fails |
| 19 | `@Cacheable` self-invocation | Test catches proxy bypass |
| 20 | L1 and L2 keys missing tenant at one tier | Security test fails |
| 21 | Test Redis `noeviction` full | Cache PUT error, no fake MISS |
| 22 | Redis memory policy drift | Alert/preflight warns |
| 23 | Redis shard skew | Per-shard capacity metrics |
| 24 | Rolling TTL change | Old/new entries handled properly |
| 25 | Key prefix version bump | Canary cold-cache source budget |
| 26 | Rollback prefix v4→v3 | No stale/invalid data served |
| 27 | 30s Redis outage | Bounded fallback/source protection |
| 28 | Redis GET timeout vs. MISS | Distinct metrics/outcomes |
| 29 | Retry amplification from nested layers | Deadline/attempt budget |
| 30 | Source concurrency × max replicas exceeds safe limit | Guardrail/load test fails |
| 31 | Local vs. global source limiter | Do not confuse 8 permits/JVM with 8 cluster permits |
| 32 | Dynamic config mid-flight | Clear snapshot/version semantics |
| 33 | Redis secret rotation | Reconnect without unsafe logging |
| 34 | High-cardinality config revision labels | Metrics bounded |
| 35 | Missing config when cache disabled | Explicit mode and source budget |
| 36 | Production memory pressure test accidentally points to shared Redis | Abort |
| 37 | Source hard revision mismatch | Cache hit rejected |
| 38 | Cache stale after DB update | Invalidation/revision guard |
| 39 | Temporary data source failure | Do not fabricate business 0/NOT_FOUND |
| 40 | HPA doubles JVMs | Re-verify RAM/connections/source permits |
| 41 | Managed Redis endpoint DNS change | Client reconnection/routing |
| 42 | Replica failover during rolling deploy | Retry policy and data source correctness |
| 43 | Redis ACL narrows key permissions | Clear error, no blind privilege escalation |
| 44 | Tiny staging dataset | Do not conclude production capacity |
| 45 | Multiple service namespaces on Redis | No cross-environment crossover |
| 46 | Secret leaked in actuator/log | Test redaction/access control |
| 47 | App restarts all pods at once | Cold-start spike/rollout control |
| 48 | Genuinely empty negative source result | Cache proper scoped NOT_FOUND |
| 49 | Cached COUNT=0 | HIT value=0, not treated as MISS |
| 50 | Config changing Redis server `maxmemory` | Per-node change control |

Run **unit/config contract tests on every commit**, Redis integration tests on CI containers, and topology/failover/load tests on staging or approved game days. Do not run destructive pressure tests on production Redis just for coverage.

## 61. Runbook: Production Connects to the Wrong Redis Endpoint

Symptom: after deployment, application startup succeeds, but `cache.GET` loses permissions or staging cache data appears in logs.

1. Verify deployment revision/profiles **without exposing secrets**.
2. Cross-check effective Redis endpoint identity/mode via restricted diagnostics.
3. Verify intended instance/account/network namespace.
4. Stop the app from reading/writing the wrong cache region via kill switch/safe degraded mode.
5. Check source fallback capacity before bypassing the entire cache.
6. Verify Redis key prefix and tenant scope in both L1 and L2.
7. Assess whether another system's keys could have been overwritten/deleted.
8. Verify secrets/ACLs were not compromised; rotate if needed per security incident process.
9. Fix precedence/config injection, not just YAML in Git.
10. Canary the corrected config, verify functional GET/SET/TTL/ACL in a test namespace.
11. Roll out safely, monitoring p99/source QPS.
12. Review processes to prevent recurrence; add startup guards and integration tests.

**Do not remediate with `FLUSHALL` without authorization and defined scope.** If cross-tenant disclosure occurred, handle it as a security incident under policy.

## 62. Runbook: Increasing TTL Causes Cache to Return Stale Data

Scenario:

```text
Before: L2 TTL 20s; hard freshness 30s
After:  L2 TTL 300s
Symptom: old product price appears for several minutes
```

Steps:

1. Verify the new config and change objective.
2. Check source revision/`asOf`/`hardExpiresAt` in the envelope.
3. Check whether code **validates** the hard deadline before returning.
4. Check invalidation event lag/failures.
5. Check old entries retaining TTL from rollout.
6. Stop serving stale beyond contract: bypass region/enforce revision guard.
7. Consider targeted invalidation or namespace bump with source limiter.
8. Avoid resetting hard deadline on L2→L1 promotion.
9. Inspect Redis/Caffeine local staleness separately.
10. Canary valid reduced TTL; verify source p99 and memory headroom.
11. Never silently override business hard freshness via env var.
12. Add an integration test verifying T+31s does not return the old rev.

**Reducing TTL post-incident does not immediately alter existing Redis entries' expiry.** Runtime validation or a migration/invalidation plan is needed.

## 63. Runbook: Reducing Caffeine Capacity Overloads the DB

```text
Before:
    L1 maxEntries = 20000
    L1 hit = 92%
After:
    L1 maxEntries = 3000
    L1 hit = 70%
DB source QPS climbs sharply
```

Actions:

1. Check config rollout revision, Caffeine stats, and JVM heap.
2. Measure L1 miss → Redis L2 hit/miss → actual source loads.
3. Check whether Redis L2 availability/evictions are rising.
4. Protect the DB with source bulkheads and request degradation, not infinite retries.
5. Capacity can be rolled back upward, noting restarts make L1 cold.
6. If RAM is genuinely insufficient, consider shrinking payloads, cache admission, splitting regions, or controlled pod memory increases.
7. Verify negative cache/`value=0` semantics; do not fake NOT_FOUND.
8. Verify tenant scope/version on reload.
9. Check HPA max replicas and total source permits.
10. Update capacity curves, source budgets, and alerts post-incident.

**The goal is not merely restoring hit rate**, but reducing source load to safe levels without altering correctness or security.

## 64. Runbook: Redis `noeviction` OOM After Policy Change

Symptoms:

```text
Redis GET mostly healthy
Redis SET returns OOM errors
evicted_keys counter remains near zero
memory near maxmemory
```

Steps:

1. Read **actual** `maxmemory` and `maxmemory-policy` on the affected node.
2. Check desired policy vs. runtime drift.
3. Identify keyspaces and key TTL coverage.
4. Distinguish intentional `noeviction` (state-critical) from misconfiguration.
5. If best-effort cache, choose an approved eviction policy or resize backend.
6. Do not apply allkeys eviction to an instance holding critical idempotency/lock state without review.
7. Throttle cache PUTs and source fallbacks during investigation.
8. `CacheErrorHandler` logs PUT errors; do not turn them into source misses.
9. Check Redis replica/memory buffers, shard skew.
10. Test policy in staging before changing production.
11. Canary server policy change under change control.
12. Monitor evictions, OOM, hit ratio, and source QPS post-change.

**A PUT error due to full RAM differs from a GET MISS; use proper taxonomy to avoid treating the wrong root cause.**

## 65. Exercise: Designing a Configuration Matrix for Multi-Tenant SaaS

A system:

```text
Service: catalog-and-dashboard

Data:
    productCard: per-tenant shared view, max data age 30s
    merchantDashboard: per-merchant, max data age 15s
    negativeProduct: NOT_FOUND after source verification, max age 5s
    authorization: must reflect revocation within 2s

Application:
    dev: 1 JVM
    CI integration: ephemeral Redis container
    staging: 4 JVM, Redis Cluster with 3 masters
    prod: 30 JVM, Redis Cluster with 6 masters
    max prod autoscale: 60 JVM

Capacity:
    Redis prod per-master maxmemory = 4 GiB
    Caffeine productCard max entries = 20k/JVM
    Caffeine merchantDashboard maxWeight = 40 MiB logical/JVM

Traffic:
    API 40k reads/s
    baseline L1 hit = 92%
    conditional L2 hit = 95%
    DB safe budget = 500 physical reads/s
    HTTP deadline = 250ms

Change proposal:
    prod productCard L1 maxEntries 20k -> 5k
    prod productCard Redis TTL 20s -> 120s
    rotate Redis ACL credential
    move staging from standalone to Cluster
```

### Questions

1. Which parameters are business invariants that should not be overridden per environment?
2. Is a 120s Redis TTL valid with a 30s max data age? Under what condition?
3. If only physical Redis TTL exists without checking `hardExpiresAt`, how is this change dangerous?
4. Does Caffeine `maxEntries=20k` measure `20k × size bytes`?
5. With 60 JVMs, what is the total L1 count budget?
6. Is `merchantDashboard maxWeight=40 MiB` equal to 40 MiB resident heap/JVM?
7. In a 6-master Redis Cluster, does `4 GiB/master` mean a self-balancing 24 GiB pool?
8. Does 4-JVM staging need Cluster to test `MOVED`/`ASK`/failover?
9. Why is staging useful even with less Redis memory than prod?
10. Where should Redis credentials be supplied? Should the URI be logged?
11. When rotating ACLs, how must live connections/pools be handled?
12. Why is switching host to Cluster not just a DNS change?
13. Does Spring `CacheManager` automatically set `maxmemory-policy`?
14. Why is one TTL per cache region needed instead of a global one-hour TTL?
15. When the test profile sets TTL 60s against hard `maxAge` 30s, what must tests assert?
16. Why don't old Redis `SET EX 120` keys automatically become 20s on rollback?
17. When bumping prefix v3→v4, how can source load increase?
18. On Redis GET timeout, can it be treated as MISS to increase availability?
19. If source fallback overloads, can a fake `COUNT=0` be returned?
20. If ACL fails in prod, should it automatically fall back to a non-TLS connection?
21. What happens when Caffeine L1 is completely lost across 30 JVM restarts?
22. Can one Redis Cluster be shared across dev/staging/prod using only prefixes?
23. Which metrics measure actual config drift?
24. Why must pool `max-active` be multiplied by replicas and nodes/contexts?
25. Outline a safe rollout plan for the four proposed changes in the prompt.
26. Which tests must be mandatory before release?
27. How does authorization cache unavailability differ from `productCard` cache unavailability?
28. If an endpoint caches negative `NOT_FOUND`, how long after CREATE might the product remain invisible?
29. Propose a rollback strategy if the TTL increase causes memory pressure.
30. From the QPS/hit ratios, calculate source loads normally and during a Redis outage.

### Quantitative Solution

At baseline:

\[
Q_{L2}=40.000(1-0{,}92)=3.200/s
\]

\[
Q_{\text{source,baseline}}=3.200(1-0{,}95)=160/s
\]

Within the 500/s DB budget. If Redis is unavailable, L2 hit=0:

\[
Q_{\text{fallback candidates}}=3.200/s
\]

**20×** higher than baseline source loads and **6.4×** the safe budget; the source must have limiters/coalescing/degraded behavior.

Suppose reducing L1 entries drops L1 hit to 75%, while L2 stays at 95%:

\[
Q_{L2,\text{new}}=40.000(1-0{,}75)=10.000/s
\]

\[
Q_{\text{source,new}}=10.000(1-0{,}95)=500/s
\]

The DB has consumed its entire safe budget. If a Redis outage occurs then:

\[
Q_{\text{fallback candidates,new}}=10.000/s
\]

**20× the source budget** if unprotected.

Total `productCard` L1 entry ceiling by count across 60 JVMs:

\[
60\times20.000=1.200.000\text{ entries}
\]

After reducing to 5k:

\[
60\times5.000=300.000\text{ entries}
\]

This is not an actual entry counter or real memory measurement; per-JVM counts depend on traffic/hot sets. It helps evaluate **theoretical reduction and hit-ratio drop risk**.

### Design Direction

- Keep source hard freshness separate from physical TTL.
- Use typed validated `app.cache.regions` and `app.source`.
- Endpoints/credentials from platform/secret manager, never hard-coded.
- Staging uses comparable Cluster topology with synthetic data.
- Source bulkheads and budgeted retries.
- Canary one major change at a time for clear attribution.
- Monitor config revision, hits/misses, heap/Redis memory, p99, source QPS.
- Rollback plans cover old keys, namespaces, and credential rotation.
- Check authz/tenant scope even on cache hits or backend unavailability.

## 66. Operational Checklist Before Approving Config Changes

- [ ] Separate business invariants from operational tuning.
- [ ] Document `SERVICE_NAME=DATA_CACHING` and related cache regions.
- [ ] Dev/test/staging/prod use appropriate backends or accounts/namespaces.
- [ ] No production secrets in repo/sample YAMLs/logs.
- [ ] Redis TLS/ACL/trust policy verified at runtime.
- [ ] Redis topology matches standalone/Sentinel/Cluster/proxy.
- [ ] Pool max-active/idle/wait and timeouts justified by load tests.
- [ ] Connect/command timeouts bounded within request deadline.
- [ ] Retry budget does not amplify requests unboundedly.
- [ ] Source bulkhead accounts for maximum replica count.
- [ ] Caffeine `maxSize`/`maxWeight` per region have clear units.
- [ ] Caffeine weights are not mistaken for JVM heap bytes.
- [ ] Redis `maxmemory` and policy governed on server/node.
- [ ] Redis per-shard headroom and drift checked.
- [ ] L1/L2/negative/permission TTLs differentiated by semantics.
- [ ] Hard freshness/revision validation cannot be wrongly overridden by profiles.
- [ ] Verified L1 promotion does not reset source data timestamps.
- [ ] Cache key namespace/version covers environment/service/tenant/view.
- [ ] Correct `CacheManager` bean selected, not assuming automatic L1/L2.
- [ ] `ConfigurationProperties` binding matches schema/version.
- [ ] Missing/invalid region settings fail startup clearly.
- [ ] Enum/types/Duration/DataSize units covered by contract tests.
- [ ] Strategy exists for old cached entries after TTL/prefix changes.
- [ ] Caffeine/Redis serializer schema migrations tested.
- [ ] Redis ACL rotation and Cluster failover rehearsed in staging.
- [ ] Cache disable/bypass preserves source protection and authorization.
- [ ] Health/readiness/degraded policies clear when Redis is down.
- [ ] No pressure tests/`FLUSHALL` run on shared/prod Redis.
- [ ] Redacted config revision/fingerprint exposed in restricted diagnostics.
- [ ] Raw tenant/user/Redis keys never used as metric labels.
- [ ] Monitor Redis server/client metrics and Caffeine stats separately.
- [ ] Source actual QPS/in-flight, API p99, and freshness measured.
- [ ] Autoscaling impact on RAM, connections, and source limits considered.
- [ ] Canary thresholds/abort/rollback owner designated.
- [ ] Cross-tenant/cross-user and negative `NOT_FOUND` tests exist.
- [ ] Runbooks exist for timeouts, OOM, stale after TTL, and config drift.
- [ ] Desired/effective config compared after deployment.
- [ ] Changes document rationale and source/cost impact.

## 67. Decision Table: Which Parameter to Change First?

| Symptom | Analyze first | Do not do immediately |
| --- | --- | --- |
| High L1 misses, ample heap | Measure working set, per-JVM hot keys, entry sizes | Increase `maxSize` indefinitely |
| High L1 hits, bad GC p99 | Measure actual heap/object sizes/GC | Increase `maxWeight` |
| High L2 misses, rising Redis evictions | Measure per-shard memory, TTL, key churn | Blindly increase TTL |
| Frequent Redis GET timeouts | Identify network/pool/command/failover | Increase all timeouts |
| Redis SET OOM, healthy GETs | Check `maxmemory-policy`/`noeviction` | Treat as cache MISS |
| DB QPS spikes after deploy | Compare config revision, hit ratios, physical attempts | Disable entire cache unboundedly |
| Stale data after TTL change | Check hard deadline/revision/old keys | Just edit YAML and ignore |
| Hot cluster shard | Measure hash tag/slot mapping, skew | Just add cluster-wide RAM |
| Staging tests pass, prod fails | Check topology/SSL/ACL/workload differences | Claim staging equals prod |
| Prod credential leaked | Security incident/rotate/restrict access | Print extra URLs/stacktraces to debug |
| Long negative cache 404 | Check creation/invalidation/revocation | Increase negative TTL |
| Permission backend down | Check authoritative policy/fail-closed | Serve stale ALLOW indefinitely |

**Changing the right parameter requires classifying root causes and measuring end-to-end**, not optimizing an isolated metric.

## 68. Hands-On Workflow: From Configuration to Acceptance

A complete lab can be executed **in a dedicated environment**:

1. Create a Spring Boot sample with two cache regions: `productCard` and `merchantDashboard`.
2. Apply typed `AppCacheProperties` with `Map<String, RegionPolicy>`.
3. Set common YAML according to business hard freshness.
4. Create `dev` profile with small Caffeine and local test Redis.
5. Create `test` using dedicated Redis Testcontainers, dynamically injecting endpoints.
6. Create `staging-like` simulating cluster/topology and TLS/ACL where possible.
7. Use native Caffeine caches with distinct `maxEntries`/`maximumWeight`.
8. Use `RedisCacheManager` per-region TTL.
9. Define an L1→L2→source cache-aside adapter and bounded fallback.
10. Test product rev1 at T0, source rev2 at T+10s.
11. Test cache hit still within physical TTL but past hard freshness.
12. Force Caffeine eviction and verify proper source load.
13. Force Redis memory pressure on a **dedicated container** and measure `evicted_keys`.
14. Run Redis `noeviction` test; assert clear write errors.
15. Inject Redis GET timeout; assert error differs from MISS.
16. Boot `prod` profile in harness missing credentials; assert startup failure.
17. Test old/new key prefix rollout and canary cold-cache.
18. Measure L1/L2 conditional hits, physical source attempts, p99.
19. Compare capacity curves when changing `maxSize`/TTL.
20. Record results in a table: config revision, profile, memory/TTL/connection, SLO, and pass/fail criteria.

### Acceptance Criteria

- Each profile uses scoped endpoints/test resources properly.
- No production secrets in learning artifacts.
- Invalid configs do not start blindly.
- Cache hits do not bypass authorization.
- TTL/freshness limits hold even during migration.
- Redis memory OOM/timeout does not fake domain `NOT_FOUND`.
- Source QPS/latency have protective guardrails.
- Metrics/traces distinguish MISS, ERROR, eviction, and fallback.
- Rollouts can be aborted/rolled back without corrupting other systems' keyspaces.

## Conclusion

**Separating capacity, TTL, and connection configurations by environment** is an **operational policy governance** problem, not merely creating four `application-*.yml` files. In **DATA_CACHING**, clearly separate: Caffeine **capacity** per JVM/region and Redis per server/shard; **physical TTL** from **hard freshness deadlines and access permissions**; and **Redis connectivity** across topology, TLS, ACLs, pools, timeouts, and secrets. Dev/test/staging/prod may use different resource budgets, but must preserve invariants around source of truth, tenant scope, freshness, idempotency, and authorization.

With **Spring Cache**, the `CacheManager` and provider determine actual TTL/capacity; use typed `ConfigurationProperties`, startup validation, and integration tests to avoid config "present in YAML but unapplied." With **Caffeine**, verify actual `maxSize`/`maxWeight` per cache/JVM. With **Redis**, verify `maxmemory`, eviction policy, and headroom per node. When changing TTL, namespaces, or endpoints, require **canaries, config revisions, old-entry checks, source fallback budgets, and rollback plans**. When a backend fails, fail-open only means **safely bypassing cache optimization within limits**, never bypassing permissions, revisions, or source correctness.

Good configuration not only lets environments run, it makes cache behavior **predictable, testable, measurable, and recoverable** when traffic, memory, Redis topology, or business requirements change.
