# Redis Disconnections, Hot Keys, or Rising Cache Misses on Alibaba Cloud

## 1. Lesson Objectives and Scope

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design, deploy, and operate applications on Alibaba Cloud: RAM, VPC, ECS, OSS, RDS, containers, serverless, monitoring, security, and cost. Within the **Troubleshooting** chapter, the lesson **Redis Disconnections, Hot Keys, or Rising Cache Misses** provides a diagnostic workflow for a caching tier that can become a system-wide bottleneck.

The official Alibaba Cloud service name today is **Tair (Redis OSS-compatible)**, spanning Redis OSS-compatible options alongside Tair editions and architectures. Throughout this lesson, **Redis** refers to the Redis-compatible protocol/data flow; specific management features such as **CloudDBA, Top Key Statistics, read/write splitting, and instance diagnostics** must be verified against the active **edition, engine/minor version, architecture (standard/cluster), connection mode (proxy/direct), and region**. Never assume every command, setting, or console screen exists in every edition.

After this lesson, learners can:

1. Distinguish **TCP/DNS/VPC/whitelist connectivity errors**, **TLS and auth errors**, **pool exhaustion**, **timeouts from a slow Redis server**, and brief errors during **primary/secondary switchovers**.
2. Explain the differences among **hot keys**, **big/large keys**, **cache stampede/breakdown**, **cache avalanche**, **cache penetration**, and **eviction**.
3. Build a decision tree from **symptom → measurement → hypothesis → test → mitigation → verification**.
4. Use Tair console/CloudDBA, CloudMonitor, ARMS, SLS, and Spring Boot/Lettuce/Jedis metrics to correlate cache failures with API latency and RDS load.
5. Interpret `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`, `connected_clients`, CPU, memory, QPS, bandwidth, p95/p99, and hit rates **over time windows** rather than misreading cumulative counters.
6. Mitigate hot keys using local caches/single-flight, controlled read distribution, cheaper queries, and careful data consistency.
7. Design cache-aside, TTL jitter, negative caching, refresh-ahead, and bounded circuit breakers to shield databases.
8. Author an incident runbook and safe lab exercises proving SLO recovery rather than stopping at `PING` → `PONG`.

**Running scenario:** Spring Boot `order-service` runs on ECS/ACK behind an ALB, connecting to a Tair instance over VPC to cache product info and prices while RDS MySQL holds the source of truth. During a flash sale, three things happen at once:

- The app logs `RedisConnectionFailureException` or `RedisCommandTimeoutException`.
- One key `product:flash-sale:sku-42` absorbs extreme QPS.
- Hit rate plunges, RDS CPU/slow SQL climb, and checkout API p95 spikes.

These three symptoms **may be linked**, yet you must determine causal order. For example, a hot key overloads Redis causing timeouts, which the app treats as cache misses, flooding RDS. Conversely, a release renaming key namespaces can drop hit rates first, triggering extra Redis writes and connection pool pressure.

## 2. Redis in Alibaba Cloud Architecture: Know the Connection Path Before Fixing

### 2.1. Component Diagram

```mermaid
flowchart LR
  Client["User / API request"] --> ALB["ALB / Ingress"]
  ALB --> App["Spring Boot on ECS/ACK"]
  App -->|"Redis protocol / TLS / VPC"| Tair["Tair (Redis OSS-compatible)"]
  App -->|"cache miss / fallback"| RDS[("RDS MySQL - source of truth")]
  App -. "metrics, logs, traces" .-> ARMS["ARMS / SLS / CloudMonitor"]
  Tair -. "CPU, QPS, keys, connections" .-> DBA["CloudDBA / Performance Trends"]
  RDS -. "CPU, SQL latency, connections" .-> ARMS
```

Separate **using Redis as a rebuildable cache** from **using Redis as business state storage**. If Redis merely caches catalog data, fallback to RDS within a rate budget is viable. If Redis holds **distributed locks, idempotency keys, mandatory sessions, inventory reservations, security rate limits, or queues**, failing open during a Redis outage can cause **double charges, overselling, or bypassed security limits**. Pick fallbacks by data semantics, not tool convenience.

### 2.2. Connection Architecture Dictates Remediation

| Tair Topology | Characteristics | Risks / Checks |
| --- | --- | --- |
| **Standard primary/secondary** | Endpoint routes to HA instance; secondary handles failover | Switchovers can drop connections briefly; clients must reconnect |
| **Cluster proxy mode** | Clients connect via proxies to shards; proxies route commands | Proxy connections, pending requests, proxy settings, data-node skew |
| **Cluster direct mode** | Cluster-aware clients talk directly to shards | Topology refresh, `MOVED`/`ASK`, routes to every shard, TLS/edition constraints |
| **Read/write splitting** | Proxies distribute reads to replicas, writes to primary | Stale reads from replication lag; toggling feature can disconnect briefly |
| **Self-managed Redis on ECS/ACK** | Operators manage OS, Sentinel/Cluster, persistence, monitoring | Inspect Redis processes/systemd/Pods, disk, failover, custom configs |

On **cloud-native cluster instances**, certain connection modes are fixed at creation and **cannot switch proxy↔direct in place**; migrating requires provisioning/restoring a new instance or data migration per supported workflows. Never assume changing an endpoint string in Spring Boot turns a standalone client into a Redis Cluster client.

**Operational reality:** **DNS-based endpoints** generally stay constant across Tair switchovers as supported—never hardcode backend IPs or primary data-node IPs. Tair docs note brief interruptions during failover, sometimes up to roughly **30 seconds** depending on instance/operation; applications must still implement retries/reconnections and handle failed requests gracefully.

## 3. System Protection First: The First 5 Minutes of an Incident

Before running Redis commands, assess impact:

- Which APIs are failing? **Catalog reads**, **checkout**, **login**, **payments**, or background jobs?
- Is data safety threatened? Are there **duplicate writes**, broken idempotency, or duplicate orders?
- Blast radius: one Pod/instance, one AZ, one Redis shard, or the entire app?
- Recent changes: image deploy, secret rotation, whitelist edit, TLS change, RDS/Redis scaling, flash sale, TTL policy, or cache flush?
- How much fallback can RDS absorb? If Redis misses jump 10x, immediate **rate limiting/load shedding** may be vital instead of dumping all traffic onto the DB.

### 3.1. Action Sequence During an Active Incident

1. **Assign an incident owner**, record UTC start time, service/region/instance ID, and request impact; freeze non-urgent changes.
2. **Never** run `FLUSHALL`, `FLUSHDB`, `KEYS *`, prolonged `MONITOR`, or restart Tair in production just because "cache looks weird."
3. Scan dashboards quickly: cache success/errors, QPS, hit rate, connected clients, Redis CPU/memory/traffic, RDS QPS/CPU/connection pools, HTTP 5xx/p95.
4. Pick one primary branch: **connectivity** / **hot key-saturation** / **rising cache misses**. If multiple apply, sort events by timestamp to find the initial trigger.
5. **Contain blast radius**: shed non-essential traffic, pause buggy batch/cache warmers, serve bounded stale catalog data, or throttle requests threatening RDS connections.
6. Preserve evidence before restarting or editing configs; change **one variable at a time** where possible and measure outcomes.

### 3.2. Initial Decision Diagram

```mermaid
flowchart TD
  A["Alert: Redis errors / slow API / rising cache misses"] --> B{"Can app connect / TLS / AUTH?"}
  B -->|"No"| C["Check endpoint, DNS, VPC, whitelist, TLS, credentials"]
  B -->|"Yes"| D{"High Redis latency / QPS / CPU / traffic?"}
  D -->|"Yes"| E["CloudDBA: shards, Top Keys, slowlogs, pending requests"]
  D -->|"No"| F{"Hit ratio dropped / RDS miss path rising?"}
  F -->|"Yes"| G["Check TTL/expired/evicted, deploys, namespaces, key generation"]
  F -->|"No"| H["Check app pool, timeouts, serialization, tracing, and workload mix"]
  C --> I["Remediate per hypothesis; test from same workload"]
  E --> I
  G --> I
  H --> I
  I --> J{"API + RDS + Tair SLOs stable over observation window?"}
  J -->|"No"| A
  J -->|Yes| K["Close incident, archive evidence, track corrective actions"]
```

**Never use a single passing `PING` to claim all Redis operations are healthy.** `PING` can succeed while `GET` on large keys, slow Lua scripts, pool exhaustion, proxy queues, or RDS fallbacks keep breaking checkout.

## 4. Metrics and Reading Them Properly Before Concluding

### 4.1. Multi-Layer Dashboards

| Source | Metrics / Signals | Question Answered |
| --- | --- | --- |
| **App / ARMS** | Redis command success/error/timeout, p50/p95/p99, hit/miss per cache name, fallbacks, circuit-open counts | What is the application actually experiencing? |
| **Tair CloudDBA Performance Trends** | CPU, used memory, QPS, connection count, response time, network traffic, hit ratio | When did Tair load/latency shift? |
| **Tair Top Key Statistics** | Hot key QPS, big key size/element counts, historical top keys | Are a few keys skewing load? |
| **Tair slow query logs** | Command, duration, client/source, timestamp | Which commands block other requests? |
| **CloudMonitor Redis integration** | `hits`, `misses`, `evicted_s`, `expired`, `memory_usage`, `redis_up` | Are misses driven by TTL, eviction, or new access? |
| **Tair instance/cluster** | Per-node/shard CPU/memory, proxy latency, connection utilization, traffic in/out | Is one shard wedged or the whole instance? |
| **ECS/ACK** | CPU throttling, GC, network, DNS, Pod restarts, connection pool waits | Is the fault on the client runtime side? |
| **RDS** | QPS, CPU/IOPS, slow queries, DB connection usage, p95 | Are cache misses flooding the DB? |
| **ALB/HTTP** | Successful RPS, 5xx, checkout p95, rate limits | What is the customer-facing impact? |

**Tair Redis cache hit ratio** can be read from the service/console; **application hit ratio** must be tracked separately because they do not measure the exact same set of operations.

### 4.2. Hit Rate Must Be Computed Over a Time Window

Redis counters like `keyspace_hits` and `keyspace_misses` are **cumulative** since process startup; they rise monotonically except across restarts/failovers/resets. Never compute:

```text
HIT_1 / (HIT_1 + MISS_1)
```

at one instant and compare it to last month without accounting for uptime or traffic mix. Over a window `[t0, t1]`:

```text
ΔH = keyspace_hits(t1)   - keyspace_hits(t0)
ΔM = keyspace_misses(t1) - keyspace_misses(t0)

Redis_keyspace_hit_rate_5m = ΔH / (ΔH + ΔM) × 100%

Example:
  ΔH = 9,000, ΔM = 1,000 -> 90% in 5 minutes
  During incident: ΔH = 6,000, ΔM = 4,000 -> 60%
  Miss increase: 4,000 / 1,000 = 4x at identical request mix
```

If `ΔH + ΔM = 0`, the ratio is **undefined**—do not default it to 100%. If counters drop due to restarts/HA switchovers, flag a **counter reset** and recompute over clean windows. In Prometheus, use `rate()`/`increase()` properly rather than subtracting raw gauges across resets.

**Note:** `keyspace_hits/misses` counts one layer of Redis operations depending on command types; it does **not equal Spring `@Cacheable` hit rate**, nor does it reflect local L1 caches or HTTP caches. Application instrumentation should distinguish `cache_hit`, `cache_miss`, `cache_error`, `cache_bypass`, and `fallback_success`.

### 4.3. Read Metrics in Causal Sequence

Example:

```text
10:00 deploy v2 -> cache key prefix changed
10:01 application cache misses climb
10:02 RDS QPS and connection counts climb
10:03 Redis SETs and memory usage climb
10:04 checkout p95 climbs, 5xx appear

=> Primary suspect: key namespace change, NOT raising Tair CPU first.
```

Conversely:

```text
10:00 marketing launches SKU-42 flash sale
10:01 one Tair shard hits 95% CPU, hot key SKU-42 QPS skyrockets
10:02 Redis latency/command timeouts spike
10:03 app falls back to RDS heavily, app hit ratio drops
10:04 RDS p95 spikes, checkout fails

=> Primary suspect: hot key/saturation causing timeouts that trigger a fallback storm.
```

Only aligned timestamps plus correlation IDs/traces separate **root causes** from **secondary symptoms**.

## 5. Branch A: Redis Unreachable

### 5.1. Error Map and Investigation Direction

| Java/Redis Client Error | Hypothesis Direction | First Check |
| --- | --- | --- |
| `UnknownHostException`, unresolved host | DNS, wrong endpoint, private DNS unresolved | Tair domain, VPC DNS, resolution inside **failing Pod/ECS** |
| `connect timed out` | Network/VPC path, SG/whitelist, partition, handshake | TCP from same source subnet, routing, whitelist |
| `Connection refused` | Wrong endpoint/port, no listener, instance/switchover/proxy state | Exact endpoint+port from Console, instance status |
| `NOAUTH`, `WRONGPASS` | Missing credentials/rotated secret, ACL username/password | RAM/Secret config, DB user credentials (never log password) |
| `NOPERM` | Redis ACL/command permissions | Which command app calls; does user have permission? |
| `ERR client IP is not in the whitelist` | Workload IP/CIDR missing from whitelist | Actual source IP post-NAT/ENI/VPC vs whitelist |
| `ERR max number of clients reached` | Leaks, connection churn, exceeded `maxclients` | Connected/blocked clients, app pool config/replicas |
| `Could not get a resource from the pool` | Jedis pool exhausted, pending borrows, leaks, slow commands | Pool active/idle/wait, timeouts, concurrency |
| `Read timed out` / `RedisCommandTimeoutException` | Slow server, big keys, slow Lua, network, proxy queue | Command latency, slowlogs, shard CPU, events |
| `READONLY` / `NOWRITE` | Failover/read-only endpoint, misrouting | HA/switchover events, architecture, write target |
| `MOVED` / `ASK` / `CROSSSLOT` | Cluster topology/client mode, multi-key across slots | Proxy/direct mode, cluster-aware client, key hash tags |
| `ERR too many pending requests` | Proxy/backend queue full, oversized pipeline | Proxy pending queue, pipeline batch size, hot/slow commands |
| TLS handshake/`must use SSL connection` | TLS mode/port/cert/CA/SNI mismatch | Console TLS setting, JVM truststore, and certificate |

A `Read timed out` **does not prove a broken network link**; it can reflect Redis's event loop bogged down by a hot key or expensive command. Nor is pool exhaustion always solved by "bumping `maxActive`."

### 5.2. Verify Actual Connection Source

Confirm:

- **Tair instance ID, region, VPC ID, vSwitch, architecture, network type**.
- Which region/VPC runs the **ECS/ACK workload**, and which source IP appears after network hops.
- Is CEN/VPC peering configured across VPCs? **Same region yet different VPCs** do not connect automatically.
- Is the endpoint a **VPC endpoint**, public endpoint, or **direct connection endpoint**?
- Is Redis **TLS enabled or disabled**, and do port/CA match?
- Does the whitelist include actual client/source addresses, including after rollouts/node scaling?
- Do Security Groups/NACLs/routes/DNS/private network paths permit traffic?

Alibaba Cloud recommends **VPC endpoints** when ECS and Tair share a VPC—never enable public Tair access just as a "quick fix." Across VPCs/regions/accounts, build supported routed/peering/CEN paths with strict permissions rather than trying to hit private endpoints over unrouted networks.

### 5.3. Safe Diagnostic Commands from Authorized Hosts/Pods

Commands below are **read/test examples strictly for lab hosts or approved workloads**—never run them out of scope in production. Substitute the exact VPC endpoint from the Console.

```bash
# Run on the exact ECS host or inside the failing Pod.
# Check DNS without hardcoding resolved IPs into app configs.
getent hosts tair-vpc.example.internal

# Test TCP port; requires nc installed and network policy permission.
nc -vz -w 3 tair-vpc.example.internal 6379

# Non-TLS example: pass credential via secret/env, never -a on argv.
# REDISCLI_AUTH must be populated from a secure source before running.
redis-cli -h tair-vpc.example.internal -p 6379 --no-auth-warning PING

# TLS example: only when instance/port supports TLS and CA is verified.
redis-cli --tls --cacert /path/to/trusted-ca.pem \
  -h tair-vpc.example.internal -p 6379 PING
```

Note: never run inline password commands that land in shell history, process argv, or chat logs. `REDISCLI_AUTH` still exposes secrets via process environment if a host is compromised, so use secure secret injection, unset it immediately after testing, and follow org rules.

When `redis-cli PING` returns `PONG`:

- TCP/auth/TLS and basic command processing succeeded **at that instant**.
- It does not prove GET/SET on hot shards, p99 command timeouts, JDBC pools, or loaded app behavior succeed.
- Run one **GET/SET on an authorized test prefix** if verifying read/write role, never touching production keys or `FLUSHALL`.

If `nc`/`redis-cli` are missing, use standardized network diagnostics or the Console rather than installing diagnostic binaries into production images casually.

## 6. Connecting to Tair: TLS, DNS, Whitelists, ACLs, and Cluster Mode

### 6.1. DNS and Endpoints

Common DNS/endpoint causes:

- Spec changes, VPC moves, or toggling TLS altered the endpoint/port per configuration rules.
- App moved to a new ACK node pool whose node/ENI CIDR is missing from the Tair whitelist.
- Hardcoded primary data-node IP went stale after an HA switchover.
- Selected a **direct mode** endpoint while using a standalone Redis client unable to follow Cluster redirects.
- Used a public endpoint from a Pod with private-only egress, or vice versa.

**Verification workflow:** verify endpoints in Tair Console → Connection Information, test DNS and TCP inside the failing container, verify source IP/whitelist, then check credentials/TLS. Never assume a production container connects just because your laptop did.

### 6.2. TLS and Authentication

Tair supports TLS/SSL depending on architecture/mode. Sending plaintext to a TLS-enabled port triggers `Connection reset by peer` or SSL-required errors. If the JVM lacks CA trust or hostname mismatches the cert, handshakes fail despite an open TCP port.

**Resolution steps:**

1. Verify TLS support, endpoint, port, and cert/CA for the exact instance.
2. Configure TLS in the Redis client (Lettuce/Jedis) matching your **actual Spring Boot/client version**.
3. Check truststore/SNI/hostname verification; never disable verification in production to dodge errors.
4. Check Redis ACL username (if used) and password via secret manager; keep plaintext out of Git.
5. After password rotations, ensure all Pods/instances picked up the new secret revision rather than pinning stale pools forever.

**Disabling TLS is not recommended** for certificate errors; fix trust chains/endpoints and verify operational policies first.

### 6.3. Redis Cluster: `MOVED`, `ASK`, and `CROSSSLOT`

In **direct connection clusters**, clients must speak Redis Cluster protocol, maintain slot/topology caches, follow `MOVED`/`ASK`, and reach permitted shard endpoints. In **proxy mode**, proxies handle routing, while supported multi-key command rules **differ** by edition/architecture.

Example keys:

```text
order:1001
order:1002

CROSSSLOT can occur if one command requires keys in the same slot.

Redis Cluster hash tag:
order:{customer-88}:1001
order:{customer-88}:1002

Both hash by "customer-88" to share a slot,
yet overly broad hash tags create data skew / hot shards.
```

Never slap one global hash tag onto your entire keyspace to "fix `CROSSSLOT`," as that funnels every load onto a single shard.

## 7. Java Connection Pools: Size Together with Replica Count and RPS

### 7.1. Pool Exhaustion Causes

Suppose 20 app Pods each set Jedis `maxTotal=50`. Theoretical max client connections hit **1,000**, excluding sidecars, batch jobs, admin tools, and connection churn. If Tair has a lower connection limit or a single proxy handles uneven load, apps hit `ERR max number of clients reached`.

```text
Potential_client_connections ≈
  Σ_pod(pool_max_per_pod)
  + background_workers
  + observability/admin_clients

Do not multiply vCPU by an arbitrary factor to bump pools.
Measure active, idle, pending borrowers, avg/max wait,
server connected_clients, and QPS per connection.
```

When Redis slows down, every connection is held longer. Even without leaks, **pool wait** spikes; raising `maxTotal` just piles more traffic onto the struggling server.

### 7.2. Lettuce vs Jedis

- **Spring Boot defaults to Lettuce** in `spring-boot-starter-data-redis`, supporting sync and reactive patterns per configuration.
- Lettuce multiplexes commands over shared native connections; **pooling is not always mandatory**. If enabling pooling or calling operations needing dedicated connections, monitor pool stats explicitly.
- Jedis typically uses **`JedisPool`**; always return borrowed connections (`try-with-resources`/`close`), and never share a non-thread-safe Jedis instance across threads.
- Timeouts span **connection acquisition**, **TCP connect**, **command/read timeout**, and **reconnect/backoff**. These are distinct; exact property names vary across Spring Boot and driver versions.

### 7.3. Example Spring Boot Config Using Lettuce

```yaml
# Example for current Spring Boot versions using spring.data.redis.* prefix.
# Check property names/SSL support against your exact Spring Boot docs.
spring:
  data:
    redis:
      host: ${TAIR_HOST}
      port: 6379
      username: ${TAIR_USERNAME:default}
      password: ${TAIR_PASSWORD}
      connect-timeout: 1s
      timeout: 2s
      ssl:
        enabled: true
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 250ms
```

**Prerequisites:** illustrative config for **standalone/proxy endpoints with TLS**; substitute real host/port/TLS/username and add `commons-pool2` when pooling requires it—**never apply standalone config directly to direct Redis Cluster mode**. `username=default` does not fit every Tair account model; use the exact auth settings for your instance.

**Tuning guidelines:**

- Keep `connect-timeout` short enough to detect broken paths quickly without tripping over real cross-AZ/region RTT.
- Base `timeout` on p99 command latency, API latency budgets, and fallbacks; stretching timeouts to tens of seconds to hide slow Redis stalls queues.
- `max-wait` **must be bounded** for latency-sensitive endpoints; never queue threads indefinitely.
- Match pool size to Tair capacity, Pod count, failover storms, and RDS fallbacks; **load test** before production.
- Where Redis is a non-authoritative cache, pair circuit breakers with **rate-limited DB fallbacks** and bounded stale values. Where Redis holds locks/idempotency, fail closed or switch to proven durable alternatives.

### 7.4. Preventing Cascading Connection Failures

- Reconnect with **bounded exponential backoff + jitter** so Pods do not synchronize retry spikes.
- Cap retries within the **HTTP request deadline**; infinite retries amplify traffic.
- Cap in-flight Redis commands using bulkheads around the Redis client.
- Never open a new Redis client/TCP socket per request; reuse managed connection factories.
- During deploys/secret rotations, honor readiness and graceful shutdown instead of killing all clients simultaneously.
- Separate **idempotent read retries** from **non-idempotent write retries**; on increments, transactions, or locks, timeouts may fire **after the server already executed the command**.

## 8. Branch B: Hot Keys and Big Keys — Two Different Problems

### 8.1. A Hot Key Is Not Always a Big Key

**Hot key:** receives disproportionate QPS/traffic compared to peers. A 300-byte key `product:flash-sale:sku-42` hit with 30,000 GETs/sec can overheat one shard's CPU.

**Big/large key:** holds large byte size or huge element counts (e.g., a multi-MB String or Hash/List/Set with huge cardinality). Even rarely accessed big keys stall `HGETALL`, serialization, replication, expiration, or deletion.

| Scenario | Type | Signals |
| --- | --- | --- |
| Tiny SKU fetched nonstop by thousands of clients | Hot key | One shard high CPU/QPS, high latency on that key |
| Hash holding hundreds of thousands of fields | Big key | High memory/traffic, slow `HGETALL`/`DEL` |
| Massive key also fetched constantly | Hot **and** big | Saturated CPU, bandwidth, and client output buffers |
| Nonexistent key queried relentlessly | Hot missing key / penetration | High misses, rising RDS fallbacks, Top Key may show `not-exist-key` |
| Keys sharing one hash tag | Hot shard/data skew | One node hot despite cluster-wide QPS headroom |

Adding cluster shards **does not split a single key across shards**. Scaling out shards while one hot key stays pinned to one shard often fails to clear the bottleneck.

### 8.2. Check Top Key Statistics Before Scanning Keys

In **Tair Console → instance → CloudDBA → Top Key Statistics**, 2026 docs list:

- Real-time Large Keys, Historical Large Keys.
- Real-time Hot Keys, Historical Hot Keys.
- Hot keys by QPS (e.g., documented default threshold **5,000 QPS**, tunable via `hotkey-threshold` on supported versions).
- On certain editions/minor versions, **hot keys by traffic**, size, and access frequency.

**Limitations:** stats capture only keys actively accessed during the window rather than scanning all keys in Redis. Restarts/HA switchovers can reset stats, and features/thresholds vary by version. Therefore, "empty Top Keys" does not prove no dormant big keys exist, nor does missing output guarantee zero app hotspots.

For wider keyspace inspection, use service-provided **offline key analysis** or safe scanning in staging. Never run `KEYS *` across millions of keys during a live production incident.

### 8.3. Slow Logs and Request Tracing

Per Tair docs, **SLOWLOG**/Console/`DescribeSlowLogRecords` cover data/proxy nodes. Run **bounded read commands** only when authorized:

```redis
SLOWLOG LEN
SLOWLOG GET 10
```

Notes:

- Slow logs measure **Redis command execution time** per engine/log source—excluding network RTT, queueing, serialization, and HTTP latency.
- In some modes, inspect **proxy slow logs** separately.
- If p99 rises while SLOWLOG stays quiet, inspect bandwidth, proxy queues, client pools, network, and GC.
- `MONITOR` streams nearly all commands, heavily taxing CPU/network and leaking keys/values; **never leave enabled in production**. Use only in exceptional approved, timeboxed, filtered cases.
- **Tair Real-time Log Tracing** on newer Tair Enterprise versions supports filters and duration/entry caps to catch client hot keys; **not available by default on Redis OSS editions**.

### 8.4. Matching Hot Key Mitigations to Load Patterns

| Mitigation | Best Fit | Risks |
| --- | --- | --- |
| Short-TTL **L1 local cache** (Caffeine) per JVM | Read-heavy data tolerating slight staleness | Invalidation, per-Pod RAM, cache coherence |
| Per-key **single-flight** | Many concurrent misses/refreshes | Requires bounding waiters, timeouts, and retries |
| **Serve stale-while-revalidate** | Display catalog/prices with allowed stale budget | Never serve stale prices/stock for checkout validation |
| **Read/write splitting** | Read-heavy, write-light, eventual consistency OK | Replica lag, toggling causes brief disconnects, extra cost |
| **Replicate hot key across shards** | Emergencies where other paths fail | Complex write sync and consistency in app code |
| **Rate-limit / key-specific load shedding** | Bot/campaign overloading one key | Returns 429/503 and degrades UX |
| **Optimize access patterns** | Excessive redundant GETs/JSON parsing | Needs code changes and business testing |
| **Split large keys** | Key is both big and hot | Data migration, more requests/keys, correctness |
| **Upgrade instance spec/tier** | Whole shard/instance genuinely out of capacity | Treats symptom only; does not split a single hot key |

Alibaba Cloud recommends **read/write splitting** for read-heavy workloads, noting read replicas sync **asynchronously** with the primary; never rely on stale replica reads for checkout pricing/inventory decisions needing read-your-writes. Per Tair docs, enabling/disabling read/write splitting **can cause brief disconnections**; schedule a change window, check edition/architecture support, and budget the cost.

### 8.5. Big Keys: Avoiding Event-Loop Blocking

Example needing only 2 fields from a 100,000-field Hash:

```redis
# Avoid on big keys:
HGETALL product:huge-details

# Fetch only needed fields:
HMGET product:huge-details price stockStatus
```

Additional guidelines:

- Avoid `SMEMBERS`/`LRANGE 0 -1`/`HGETALL` on huge collections; paginate or shard keys.
- Avoid synchronous `DEL` on massive keys; where supported by engine/edition, use `UNLINK` for asynchronous reclamation—**test in lab first** and ensure the key is truly disposable.
- Offload large String payloads to **OSS**, caching only metadata/URLs/keys in Redis.
- Enforce value-size and element-count ceilings in the application.
- When changing key schemas, plan versioned prefixes and migrations to avoid triggering mass misses.

## 9. Branch C: Rising Cache Misses — TTL, Eviction, Penetration, or Key Mismatch?

### 9.1. Distinguishing Easily Confused Failure Modes

| Name | Mechanism | Example | Impact |
| --- | --- | --- | --- |
| **Cache avalanche** | Many keys expire simultaneously / Redis unavailable | Batch sets exact 10:00 TTL on 1M keys | Sudden query flood hits RDS |
| **Cache breakdown / stampede** | **One** hot key misses, many threads rebuild it together | Flash sale SKU-42 cache expires | Thousands of concurrent SELECTs hit RDS |
| **Cache penetration** | Relentless queries for nonexistent/uncacheable keys | Bots probe random product IDs | Every request passes straight to DB |
| **Eviction-driven miss** | Full memory evicts keys before TTL expires | Redis near `maxmemory`, `evicted_keys` climbs | Sustained misses and CPU rebuild churn |
| **Namespace/version mismatch** | App reads different key pattern than stored | v2 rollout adds `v2:` prefix | Cold cache post-release; old keys ignored |
| **Serialization mismatch** | New serializer fails reading old bytes | Java type changed reusing old key | Logical misses, exceptions, or corrupted reads |
| **Timeouts treated as misses** | Redis holds value yet GET times out | Hot shard; app falls back on timeout | App hit rate drops while Redis `keyspace_misses` stays flat |

**Separating failure modes before acting** is essential. For timeouts treated as misses, extending TTL fixes nothing. For namespace mismatches, adding Redis memory wastes money.

### 9.2. TTL and Expired vs Evicted

- **Expired:** key reached its application TTL; Redis reclaims it lazily on access or via background expiration.
- **Evicted:** Redis removes a key **before TTL expires** to free memory under `maxmemory-policy` where supported.
- **No eviction policy:** when full, Redis may return **OOM** on writes instead of evicting keys; Tair persistent/ESSD/SSD editions also differ in eviction behavior.
- **Key-mismatch misses:** unrelated to TTL/memory; the app's key generation changed.

Metrics to correlate:

```text
keyspace_hit_rate_5m    ↓
expired_keys_rate       ↑  => check TTL alignment
evicted_keys_rate       ↑  => check maxmemory, large keys, eviction policy
used_memory / maxmemory ↑  => cache may be full
DB fallback QPS         ↑  => check RDS capacity, read sources
app Redis timeout       ↑  => check hot shards/proxies/network, not necessarily "misses"
```

**Policy caveat:** default `maxmemory-policy` varies by instance type. Per Tair docs, Redis OSS-compatible/Tair DRAM may default to **`volatile-lru`**, persistent memory-optimized may default to **`noeviction`**, and ESSD/SSD editions have eviction constraints. Never assume every instance defaults to `allkeys-lru`.

### 9.3. TTL Jitter to Prevent Avalanches

Suppose catalog entries average a 10-minute TTL:

```text
TTL = 600 seconds + random(-60..+60 seconds)
=> Keys live roughly 9–11 minutes, spreading out expirations.

If compliance mandates expiry no later than 600 seconds,
DO NOT exceed 600; use random(0..600) or compliant bounds.
```

TTL jitter spreads **expirations**, yet does not protect against misses when Redis itself is unavailable. For flash sales, pair **single-flight**, rate-limited warmups, and DB backpressure.

### 9.4. Negative Caching Against Penetration

If `sku:999999` does not exist, avoid hitting RDS on every request. Cache a short-lived sentinel `NOT_FOUND` (e.g., 10–30s per business rules):

```text
GET product:sku:999999
  -> cache miss
  -> DB SELECT ... WHERE sku=999999 => NOT FOUND
  -> SET product:sku:999999 "__NOT_FOUND__" EX 15
  -> return 404 per API policy
```

Watch out for:

- **Newly created items:** stale negative caches can hide a newly added SKU; keep TTL short and invalidate on creation.
- **BOLA/auth:** never cache "not found" for user A under a global key that blocks user B from accessing data they are authorized to see.
- **Data exfiltration:** pair caching with request ID validation and rate limits.
- **Bloom filters:** cut DB hits for certainly nonexistent keys, yet handle false positives/updates carefully and never skip DB authorization.

### 9.5. Key Naming and Cache Namespaces

Example:

```text
v1 writer: product:sku-42
v2 reader: catalog:product:sku-42

Redis still holds all v1 keys.
v2 never hits due to the namespace difference; misses spike at rollout.
```

When changing prefixes/serializers:

1. Use controlled **dual reads** during migration windows where appropriate.
2. Never wipe the entire production keyspace to "clean up old versions."
3. Test cross-version serialization compatibility and fallback paths.
4. Let old versions expire via TTL or clean scoped prefixes with bounded `SCAN` once no consumers remain.
5. Measure hit rates separately for v1 and v2 rather than aggregating and hiding regressions.

## 10. Safe Cache-Aside Design in Spring Boot

### 10.1. Standard Flow

```mermaid
flowchart TD
  Request["GET /products/sku-42"] --> RedisGet["Redis GET product:sku-42"]
  RedisGet --> Has{"Cache hit?"}
  Has -->|"Yes"| Return["Return validated value"]
  Has -->|"Miss"| Lock["Single-flight / bounded coalescing"]
  Lock --> DB["SELECT from RDS"]
  DB --> Found{"Product found?"}
  Found -->|"Yes"| Set["Cache SET with TTL + jitter"]
  Found -->|"No"| Neg["Short negative cache TTL"]
  Set --> Return
  Neg --> NF["HTTP 404 per policy"]
  RedisGet -. "Timeout/Error" .-> Policy["Circuit breaker + fallback budget"]
  Policy --> Safe{"Non-authoritative cache only?"}
  Safe -->|"Yes"| DB
  Safe -->|"No"| Deny["Fail closed / controlled 503"]
```

Redis **cuts latency and DB load**, yet cache-aside **does not automatically enforce consistency** on mutations. When a price changes in RDS, invalidate the key or update appropriately; never charge checkout using stale cached prices if business rules require live pricing.

### 10.2. Pseudocode Example for Stale-While-Revalidate

```java
// Policy-illustrating pseudocode, NOT production-ready code.
ProductView getProduct(String sku) {
    CacheValue<ProductView> cached = l1Cache.getIfPresent(sku);

    if (cached != null && cached.isFresh()) {
        return cached.value();
    }

    if (redisCircuitBreaker.isOpen()) {
        if (cached != null && cached.isWithinAllowedStaleWindow()) {
            return cached.value(); // Only for catalog data permitted to be stale
        }
        return rateLimitedDatabaseFallback(sku);
    }

    try {
        var redisValue = redisClient.get(keyFor(sku));
        if (redisValue != null) {
            return deserializeAndValidate(redisValue);
        }
    } catch (RedisTimeoutException ex) {
        recordCacheError(ex);
    }

    // Coalescing must bound wait times and tracked key counts.
    return singleFlight(sku, () -> {
        ProductView value = database.findProduct(sku);
        if (value != null) {
            redisTrySetWithJitter(sku, value);
        } else {
            cacheNotFoundBriefly(sku);
        }
        return value;
    });
}
```

**Critical constraints:**

- `singleFlight` must be implemented or sourced from a concurrency-safe library; this shows only the conceptual contract.
- **Never serve stale values** for inventory reservations, payments, idempotency, authorization, or legally binding data unless explicitly contracted.
- DB fallbacks require **rate limits / bulkheads / timeouts / circuit breakers**—never let unbounded concurrent requests hammer RDS.
- Cache write failures should not fail catalog reads when the DB succeeded and contract permits.
- Never log Redis payloads or cache keys holding tokens or PII.

### 10.3. Spring Cache and TTLs

Spring Data Redis provides `RedisCacheManager` and `RedisCacheConfiguration`. Example configuring a 10-minute TTL:

```java
// Illustrative Spring Data Redis bean matching active library version.
@Bean
RedisCacheManager cacheManager(RedisConnectionFactory factory) {
    RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                    .entryTtl(Duration.ofMinutes(10))
                    .disableCachingNullValues();

    return RedisCacheManager.builder(factory)
            .cacheDefaults(config)
            .build();
}
```

**Notes:**

- `disableCachingNullValues()` stops Spring Cache from storing nulls; to counter penetration, design an **explicit negative-cache sentinel** with short TTL.
- Per Spring Data Redis docs, **default cache clearing can use `KEYS`/`DEL`**. For large keyspaces, configure `RedisCacheWriter` with the supported `SCAN` strategy; `KEYS` in production risks latency spikes.
- `@Cacheable(sync=true)` and writer locking offer local guarantees—not automatically global cross-Pod per-key single-flight; check library docs and use distributed locks when genuinely required.
- Standard TTL resets on write; reading a key does not extend TTL. New Spring Data Redis **time-to-idle** configs require server support for commands like `GETEX`.

## 11. Resilience: Where Can Cache Fail Open vs Where Must It Fail Closed?

| Data Stored in Redis | Redis Unavailable | Recommended Behavior |
| --- | --- | --- |
| Catalog/titles/images/recommendations | Fetch from RDS/OSS within budget or serve stale | **Graceful degrade** if stale policy permits |
| Non-critical search/filters | Temporarily degrade feature | Return limited/degraded notice |
| Display product prices | Display can tolerate brief stale, yet revalidate at checkout | Never charge stale prices when live accuracy is required |
| Stock reservations | Can oversell | **Fail closed** or use authoritative DB transactions |
| Payment idempotency keys | Retries risk double-charging | **Fail closed** or fall back to durable idempotency table—never skip |
| Distributed locks | Lost locks allow concurrent writes | **Fail closed**; check fencing tokens/lease semantics |
| Auth/sessions | Cannot verify sessions | Enforce security policy; never allow default access |
| Security rate limits | Bots bypass caps | Fail closed or gateway fallback with protective caps |
| Notification dedup | Duplicate alerts sent | Durable dedup/outbox; never skip checks |

**Rule:** Redis is not always "just a cache." If Redis holds **authoritative state** that cannot be safely rebuilt from RDS on loss, "fall back to DB" is completely wrong. Classify every keyspace by **criticality, allowed staleness, and write authority**.

## 12. Load Spikes, Hot Keys, and Protecting RDS

### 12.1. Cache Miss Cascade Example

Suppose a product read API handles `10,000 requests/s` with a 95% baseline hit rate. Read misses are roughly:

```text
Baseline:
  10,000 × (1 - 0.95) = 500 misses/s

Incident:
  Hit rate drops to 50%
  10,000 × (1 - 0.50) = 5,000 misses/s

Potential miss load jump: 5,000 / 500 = 10x.
```

**Hypothetical math** assuming each miss issues at most one DB query with constant request mix. Good single-flight lowers DB calls; N+1 queries or retries push them even higher. Even a modest Redis hit-ratio dip can multiply RDS load dramatically under high baseline traffic.

### 12.2. Mandatory Guardrails

1. **Cap fallback concurrency** from app to RDS to keep DB pools from exhausting.
2. **Rate limit** by endpoint/tenant/key; during flash sales, degrade non-critical catalog refreshes.
3. **Circuit break** failing Redis calls, paired with jittered half-open probing to avoid thundering reconnects.
4. **Single-flight** per key so concurrent misses never spawn thousands of identical SELECTs.
5. **TTL jitter + bounded warmups** for key entries without preloading the entire catalog at once.
6. **Short negative caching** for nonexistent IDs while keeping authorization intact.
7. **Assess DB capacity** beyond cache bypass: read replica/primary topology, connection pools, SQL indexes, read/write consistency.
8. **Measure successful orders**, not just lower Redis CPU.

If RDS already sits at 90% CPU, **never raise maximum Redis fallback limits** "to help users"; return 429/503 with `Retry-After` or enable read-only degradation on eligible routes.

## 13. Incident Runbook 1: Intermittent Redis Connectivity

### 13.1. Symptom

ARMS shows a spike in `RedisCommandTimeoutException` after scaling replicas from 5 to 30; Tair CPU is moderate while connection count climbs sharply. New Pods in a fresh vSwitch fail to connect at all.

**Ordered hypotheses to test:**

1. Which node pools/vSwitches/SGs host the failing Pods? Are routes and private DNS valid?
2. Does Tair's whitelist cover the source IPs/CIDRs of the new nodes/ENIs?
3. Do ConfigMaps/Secrets differ across Pods? Was TLS or a password rotated?
4. Did aggregate connection pools exceed Tair `maxclients` after scale-out?
5. Did a switchover/resize/maintenance coincide with the errors?
6. Are server/proxy slowlogs, pending requests, or network traffic spiking abnormally?

### 13.2. Execution Steps

1. **Pause non-essential scale-out** or rate-limit affected endpoints; avoid killing healthy Pods blindly.
2. Isolate whether errors hit **one subnet/node** or the whole instance.
3. From a failing Pod, test DNS/TCP/TLS/auth with an authorized **test account**.
4. If the whitelist is missing ranges, add the **minimal approved CIDR**—never `0.0.0.0/0` or public endpoints.
5. If pools exhausted, check recent releases for Jedis leaks/unclosed handles; check max wait/active/idle and server connection utilization.
6. During HA switchovers, confirm instance Running state, clean client reconnections, and idempotent retries.
7. If proxy/server command latency climbs, pivot to the hotkey/slowlog branch instead of just raising timeouts.
8. Post-fix, run synthetic GET/SET on a test key under light load and verify errors/latency across a representative window.

### 13.3. Recovery Criteria

- Connections succeed from **every active node pool and AZ**, not just one ECS.
- App Redis timeouts/retries and pool waits drop back within approved SLOs.
- Tair connection utilization retains headroom with zero `maxclients` or proxy pending alerts.
- RDS fallback QPS stops climbing uncontrollably.
- Checkout p95/5xx and business transactions stay stable over the observation window.

## 14. Incident Runbook 2: Flash Sale Hot Key

### 14.1. Symptom and Investigation

At 10:00 a flash sale starts. `product:flash-sale:sku-42` receives 20,000 GETs/s; one data shard hits its CPU ceiling while sibling shards sit under 30%, Redis p99 spikes, and RDS QPS surges as app timeouts fall back.

**Confirming evidence:**

- CloudDBA Top Key Statistics highlights the key's extreme QPS/traffic.
- Per-shard CPU/bandwidth skew rather than instance-wide averages.
- ARMS spans show heavy GETs for one key or product path, with RDS load rising **after** Redis latency.
- No deploy or namespace change preceded the spike (or excluded by timeline).

### 14.2. Risk-Tiered Mitigations

**Short-term:**

1. Enable **1–5s local L1 caching** for catalog reads within stale budgets; exclude reservations/authorization.
2. Rate-limit abused keys/endpoints or engage timeouts/circuit breakers to block cascading failures.
3. Coalesce misses via single-flight, serving bounded stale data where contracted.
4. Check if clients call `HGETALL` or oversized payloads; fetch only needed fields.
5. For read-heavy workloads on supported editions, **evaluate read/write splitting** in a change window if replica lag is acceptable.
6. Protect RDS headroom; if reducing cache relieves Redis CPU yet pushes DB toward collapse, shed non-essential traffic.

**Long-term:**

- Standardize cache keys/TTLs; rate-limit pre-campaign warmups.
- Separate display-price read models from authoritative inventory/checkout paths.
- Offload large payloads to OSS and shard big Hashes/Sets.
- Track request distribution by key and client with hotkey dashboards.
- Revisit replica/instance sizing when aggregate CPU/QPS exceeds capacity—remembering adding shards alone does not split a single hot key.

### 14.3. Recovery Criteria

Tair hot-shard p95/CPU/bandwidth normalize, Redis timeouts drop, RDS QPS stabilizes, catalog staleness stays within contract, checkout computes prices/stock from authoritative sources, and HTTP p95 returns to SLO.

## 15. Incident Runbook 3: Cache Hit Drop After Release or TTL Change

### 15.1. Scenario 1 — Prefix Rename

Release v2 adds prefix `catalog:v2:`. Redis still holds `catalog:v1:` keys, yet v2 misses them, dropping app hit rate from 94% to 15%.

**Investigation:**

1. Align deploy timestamp with app miss rate and RDS QPS.
2. Diff key prefixes, serializers, and TTLs between v1 and v2 without dumping plaintext keys.
3. Compare Redis `keyspace_hits/misses` against app cache hits per namespace, watching for counter resets.
4. Confirm v2 populates keys with expected TTLs and zero deserialization failures.
5. Confirm whether Redis memory/evictions actually played a role.

**Fix:** roll back the **app** if safe and backward-compatible, or roll out bounded **dual-read/warmup** logic migrating to the new prefix. Never bulk-delete v1 keys while v1 Pods still run, which triggers an avalanche.

### 15.2. Scenario 2 — Synchronized TTL Expiration

A batch loads 500,000 keys with identical `EX 600`; 10 minutes later they expire together. Redis `expired_keys` and RDS queries spike.

**Fix:** rate-limit batch warmups, add jitter, refresh ahead on hot items, and enforce single-flight. If business rules impose a strict max age, never exceed it. Track key lifetimes by group and resulting RDS impact.

### 15.3. Scenario 3 — Memory/Eviction Pressure

Redis used memory nears max and `evicted_keys` climbs despite long TTLs. Keys get evicted early, cutting hit rates.

**Fix:** analyze keyspace sizes, large keys, and non-expiring keys; split big keys, drop low-value cache entries, tune TTLs, and size instances appropriately. Never raise `maxmemory` or switch eviction policies blindly on managed services without checking edition rules. **Eviction policies are not backups**; if Redis stores critical state, design persistence, backups, and data recovery properly.

### 15.4. Recovery Criteria

Windowed hit rates per keyspace/business cache, RDS fallback QPS/slow SQL, API p95, and memory evictions return to SLO, with mixed-version releases reading compatible values safely.

## 16. Dangerous Investigation Commands to Avoid

Certain Redis commands look handy yet are hazardous during incidents:

| Command / Action | Why It Is Dangerous | Safe Alternative |
| --- | --- | --- |
| `KEYS *` | $O(N)$ blocks event loop, burns CPU, spikes latency | CloudDBA Top Keys/offline analysis, bounded `SCAN` when needed |
| Prolonged `MONITOR` | Streams all commands, heavy CPU/network cost, leaks keys/values | Supported real-time tracing, timeboxed and filtered |
| `FLUSHALL`/`FLUSHDB` | Wipes entire cache or authoritative Redis data | Delete only authorized test keys; version cache namespaces across releases |
| `HGETALL`/`SMEMBERS` on big collections | Massive payloads block loop and fill client output buffers | `HMGET`, pagination, or key splitting |
| `DEL` on big keys | Synchronous freeing blocks Redis | `UNLINK` where supported and reviewed |
| `CONFIG SET` / changing eviction policy | Alters instance behavior and data retention globally | Analyze metrics first; follow change approval |
| Mass `CLIENT KILL` | Disconnects unrelated apps, triggers reconnect storms | Terminate only verified target sessions post-triage |
| Restarting Tair / upgrading mid-incident | Drops connections, triggers failover/cold caches | Preserve evidence, follow product runbooks |
| Opening public endpoint / wide whitelist | Expands exposure, risks data/credential leaks | Fix VPC, routes, and scoped whitelists |
| Setting Redis timeouts to minutes | Hides bottlenecks, piles up request queues, ruins p99 | Diagnose server latency and enforce tight deadlines |

**Never use apps/Redis to log passwords or test tokens.** When tracing hot keys, hash or obfuscate keys per policy to minimize PII leakage.

## 17. Security, HA, and Cost in Redis Troubleshooting

### 17.1. Security

- Connect to Tair over **private VPC endpoints**, scoped whitelists, Security Groups, and minimal network routes; enable TLS per policy.
- Never embed primary Alibaba Cloud AccessKeys in apps for Redis; manage DB credentials via secret stores and rotation.
- Scope Redis ACL/user permissions by command group and keyspace; never grant `FLUSHALL` or `CONFIG SET` to app runtimes.
- Restrict Console/CloudDBA permissions and audit who views or edits parameters, whitelists, TLS, scaling, and key analyses.
- Keep sensitive data/tokens out of shared caches without TTLs, encryption, access controls, and deletion policies.
- Never expose diagnostic endpoints/Actuator/JVM heap dumps publicly where Redis passwords or cached PII could leak.

### 17.2. HA and Failover

- HA switchovers can cause **brief** disruptions; apps must reconnect with backoff/jitter and stop retrying past request deadlines.
- Read/write splitting provides eventual consistency; transactions needing read-your-writes must route to authoritative nodes.
- Cluster proxy and direct modes differ in routing/topology and failure handling; always match client mode.
- Re-check private DNS, networking, and whitelists across all Pods/zones after ACK/ECS scaling, especially if node IPs change.
- One Tair instance in one region does not replace **multi-region DR**; for rebuildable caches, prioritize protecting the DB source of truth while rate-limiting cache warmups after recovery.

### 17.3. Cost and Optimization

| Action | Cost That May Increase | Value / When Justified |
| --- | --- | --- |
| Upgrade Tair memory/CPU/bandwidth | Tair compute/storage | Sustained load genuinely exceeds capacity |
| Read/write splitting, add read replicas | Replica capacity, traffic | Read-heavy, eventual consistency OK |
| Switch to multi-shard cluster | Tair shards/proxies, ops overhead | Evenly distributed load—will not fix single hot key |
| L1 local cache | JVM memory and invalidation complexity | Hot keys with clear stale budget |
| Longer TTLs | Stale data, cache memory footprint | Read-heavy, rarely changing data |
| Warmup/preload | RDS load, Redis writes, egress | Controlled and rate-limited |
| Circuit breakers/fallbacks | RDS connections/IOPS, 429s when degraded | Prevents cascading failures |
| Top Key/traces/logs | Telemetry retention and operator time | Scoped by duration and sample rate |
| Scale RDS to absorb cache misses | DB compute/IOPS | Only if source needs headroom—never substitutes for fixing misses |
| HA/DR/backups | Standby/backup storage | Required when data/state demands recovery |

**Optimize for cost per successful request/order** and SLOs. A tweak cutting Redis CPU while driving RDS CPU to 100% is not a net optimization.

## 18. Alerts and Observability for Early Detection

### 18.1. Correlated Alert Dashboards

| Alert | Suggested Signal | Action |
| --- | --- | --- |
| Redis unreachable | `redis_up`/connect error rate spikes | Check VPC/TLS/endpoint/instance/whitelist |
| Timeout p99 spike | App Redis command p99 + Tair latency/slowlogs | Inspect CPU, key hotspots, traffic, pools |
| Pool exhaustion | Client active ≈ max, wait p95 climbs, connect errors | Check leaks, Pod count, server connections |
| Shard CPU skew | One shard CPU far higher than siblings | Top Key Statistics, big/hot keys |
| Cache miss surge | 5-min hit ratio drops, miss count rises | Check deploys, TTL, eviction, missing keys |
| Eviction storm | High `evicted_keys` delta and memory near max | Inspect keyspace, sizes, policy |
| Expiry burst | Synchronized `expired_keys` delta spikes | Add TTL jitter, warmup throttling |
| RDS fallback overload | RDS QPS/CPU/pool rises following misses | Engage circuit breakers/load shedding |
| HA failover | Tair status/switchover event + reconnect spikes | Verify reconnection and retry safety |
| Hot missing key | Top keys show `not-exist-key`/miss bursts | Negative caching, rate limits, input validation |

Base alert thresholds on **live instance baselines**. 80% CPU carries very different risk during a brief burst vs a continuously saturated shard. Watch API p95/p99, Redis command latency, RDS load, and availability together.

### 18.2. Avoiding Telemetry Blind Spots

Use clear metric names:

```text
cache_redis_command_total{cmd="GET",outcome="success|timeout|error"}
cache_application_lookup_total{cache="catalog",outcome="hit|miss|error|bypass"}
cache_fallback_total{cache="catalog",result="success|rejected|error"}
cache_loader_inflight{cache="catalog"}
redis_pool_active_connections{service="order-service"}
redis_pool_wait_seconds_bucket{service="order-service"}
redis_keyspace_hit_rate_5m  # derived from delta/rate, handling resets
rds_read_qps
http_server_request_duration_seconds{route="/products/{id}"}
```

**Never use raw product IDs or user IDs as metric labels**, which creates high cardinality and blows up Prometheus/SLS/ARMS costs and load. Track top keys via dedicated tools or sampled/obfuscated logs rather than turning every key into a time series.

### 18.3. Sample PromQL with a Compatible Redis Exporter

```promql
sum(rate(redis_keyspace_hits_total[5m]))
/
clamp_min(
  sum(rate(redis_keyspace_hits_total[5m]))
  + sum(rate(redis_keyspace_misses_total[5m])),
  1
)
```

**Example assumes your live system runs an exporter with matching metric names**; CloudMonitor 2.0 Redis integrations may expose similar names, yet exact labels/metrics depend on exporter/dataset. Verify dashboard schemas before deploying. Handle zero hits and zero misses as **no traffic** rather than paging on "0% hit rate."

## 19. Hands-On Lab: Rehearsing Three Redis Incidents Safely

### 19.1. Lab Preparation

- Dedicated VPC Tair (Redis OSS-compatible) **test instance**; document exact edition/mode/engine version.
- Demo Spring Boot `catalog-service` or `order-service` on ECS/ACK connecting over private endpoint.
- Test RDS MySQL database holding synthetic catalog and order rows.
- ARMS/SLS/CloudMonitor capturing HTTP, Redis command/error, and RDS query metrics.
- Console access to CloudDBA/Top Key/diagnostics without needing full administrator rights.
- Zero production credentials, PII, or objects; zero risk to real data.

### 19.2. Lab A — Connection Failures

1. Record Tair instance ID, VPC, subnet, endpoint, TLS state, whitelist, and test credentials.
2. Confirm connectivity from test ECS/Pod via DNS/TCP/`PING`; record baseline connection latency.
3. In the **isolated lab environment**, point the test app at an invalid endpoint or invalid secret—avoid altering shared production whitelists.
4. Observe distinct errors: `UnknownHostException` vs `WRONGPASS` vs connect timeout.
5. Fix each fault one by one; verify reconnection, p95, and pool active/wait recovery.
6. If the lab Tair supports HA and allowed, trigger a Console failover per docs; verify retries and data consistency.

**Evidence:** error categories, log IDs, DNS/TCP outputs, before/after latencies (zero passwords logged).

### 19.3. Lab B — Hot Keys and Big Keys

1. Populate test keys `lab:product:sku-42` and `lab:product:sku-43` with small payloads.
2. Run a controlled load generator (**20–100 RPS** in **lab**) targeting one key, then spread evenly across 10 keys; compare p95 and per-shard CPU.
3. If your edition includes **Top Key Statistics**, inspect hot key QPS, collection limits, and thresholds. Under low lab load, official thresholds may **show no key**—do not conclude the feature is broken.
4. Create a moderately sized Hash (never hundreds of MBs); compare `HMGET` vs `HGETALL` in **lab**.
5. Add Caffeine L1 with 1–3s TTL for catalog GETs; measure reduced Redis QPS/latency.
6. Test single-flight on test-key expiry; compare RDS call counts against concurrent requests.

**Evidence:** workload mix, hot-key visibility explained, Redis/HTTP p95, RDS QPS, per-node CPU.

### 19.4. Lab C — Rising Cache Misses

1. Populate 1,000 **lab** keys with identical TTLs and watch behavior near expiry.
2. Repeat with compliant TTL jitter; compare `expired_keys` rate, misses/DB QPS, and p95.
3. Deploy test v2 changing prefix from `lab:v1:` to `lab:v2:`; confirm app hit rate plunges without Redis evictions.
4. Design version-safe dual-read/warmup handling concurrent v1/v2 Pods.
5. Query 100 nonexistent SKUs, add a short negative-cache sentinel, and measure DB query drop.
6. Simulate Redis unavailable: catalog GET uses rate-limited fallback, while idempotency routes fail closed or use durable guards.
7. Contrast `keyspace_hits/misses` against app cache hit/miss when L1 local caching is active.

**Evidence:** 5-minute charts, expired/evicted counters, request success, DB calls, data correctness notes.

### 19.5. Sample Lab Report

```yaml
# Internal lab format, not an Alibaba Cloud API schema.
incident_id: LAB-REDIS-009
environment: staging
service: order-service
tair_instance: example-instance-id
region: example-region
architecture: standard-or-cluster-proxy
start_time_utc: "2026-11-29T08:00:00Z"
symptom:
  - "cache hit rate drop"
  - "Redis command timeout"
baseline:
  app_cache_hit_ratio_pct: 94
  redis_cmd_p95_ms: 3
  rds_read_qps: 300
during_incident:
  app_cache_hit_ratio_pct: 60
  redis_cmd_p95_ms: 80
  rds_read_qps: 1400
hypotheses:
  - "hot key on one shard"
  - "TTL alignment / namespace change"
evidence:
  - "Top Key Statistics screenshot / run id"
  - "ARMS trace/CloudDBA chart links"
action: "single-flight + bounded fallback + TTL jitter"
verification: "same request mix, p95 and DB QPS recovered"
owner: "on-call SRE"
```

Figures and timestamps are **hypothetical**, not measured from a live Tair instance. When executing for real, record app version, DB schema, tool edition, target vs achieved load, and stop conditions.

### 19.6. Evaluation Criteria

| Criterion | Evidence |
| --- | --- |
| VPC routing | Exact endpoint/whitelist/TLS/credentials, no open public exposure |
| Error diagnosis | Separates connect timeout, read timeout, pool exhaustion, Redis failover |
| Hot vs big key | Identifies QPS/size and per-shard skew instead of average CPU |
| Cache hits | Windowed delta/rate, handles counter resets, separates app vs Redis |
| TTL/eviction | Distinguishes expired vs evicted, checks edition policy |
| Fallback | Bulkheads/rate limits, fails closed on critical state |
| Observability | Timestamp-aligned correlation across ARMS + CloudDBA + RDS + HTTP |
| Correctness | Zero duplicate orders/payments, no out-of-contract stale reads |
| Verified improvement | Same-workload before/after tests meeting SLO |
| Safety/cost | Zero `FLUSHALL`/`KEYS *`/`MONITOR` in production; scaling costs tallied |

### 19.7. Self-Check Questions

1. At which layers do `connect timed out` and `Read timed out` differ?
2. Why might a Pod newly scheduled in a new vSwitch fail Tair whitelisting?
3. Why does `PING PONG` not prove checkout is healthy?
4. Why shouldn't you hardcode a Tair primary IP after HA switchovers?
5. Switching a Redis cluster from direct endpoint to proxy can require what changes in client/instance?
6. Does increasing Jedis `maxTotal` always speed up the system?
7. How do Lettuce shared connections differ from `JedisPool`?
8. How do a tiny hot key and a rarely read big key differ?
9. Why doesn't adding shards always resolve a single-slot hot key?
10. Does CloudDBA Top Key Statistics scan every dormant key in Redis?
11. What risks come with leaving `MONITOR` enabled in production?
12. When does read/write splitting help hot keys, and why can it serve stale data?
13. Are `keyspace_hits/misses` cumulative counters or rates? How do you compute a 5-minute rate?
14. Once an app adds L1 local caching, does the Redis hit rate still equal the app hit rate?
15. How do cache avalanche, breakdown/stampede, and penetration differ?
16. What distinct issues do rising `expired_keys` vs rising `evicted_keys` indicate?
17. Why isn't `maxmemory-policy` identical across every Tair instance type?
18. Can stale cached product prices determine checkout payment amounts?
19. During a Redis timeout, can an idempotency route fail open like catalog reads?
20. Why can falling back 5,000 QPS onto RDS be more dangerous than returning 429?
21. Which dangerous command can Spring Data Redis default cache-clear invoke on large keyspaces?
22. During a `v1:`→`v2:` namespace change, how do you handle mixed-version rollouts?
23. Why track both API success rate and DB fallback call count when evaluating a fix?
24. When should you upgrade Tair memory/CPU rather than tweaking code and TTLs?

## 20. Common Mistakes and Operational Lessons

**Mistake 1 — Treating all timeouts as network failures.** `RedisCommandTimeoutException` can stem from slow commands, hot shards, bandwidth caps, or pool waits; inspect server metrics/slowlogs.

**Mistake 2 — Opening public Tair or `0.0.0.0/0` whitelists for "quick tests."** Expands attack surface needlessly; fix VPC paths, routing, scoped source whitelists, and TLS.

**Mistake 3 — Hardcoding backend IPs instead of instance endpoints.** HA switchovers rotate IPs; rely on DNS endpoints and client reconnects.

**Mistake 4 — Bumping all timeouts to 30 seconds.** Stalls threads/queues, worsening p99 and DB fallback floods; bound deadlines and fix the bottleneck.

**Mistake 5 — Growing Jedis pools without summing across Pods.** Risks hitting `maxclients` or triggering connection storms.

**Mistake 6 — Running `KEYS *` and prolonged `MONITOR` to hunt hot keys.** Can worsen an outage; use Top Key Statistics, offline key analysis, or bounded tracing.

**Mistake 7 — Calling a big key a hot key.** Size and QPS are independent dimensions; measure both and match the fix.

**Mistake 8 — Adding shards assuming hot keys vanish.** One key still lives on one shard; change access patterns, add local caching, or replicate.

**Mistake 9 — Enabling read/write splitting for checkout ignoring lag.** Async replicas can return stale data; enforce business consistency gates.

**Mistake 10 — Reading cumulative hit ratios across restarts.** Counters reset; calculate windowed deltas/rates and handle missing data.

**Mistake 11 — Setting infinite TTLs to boost hit rates.** Stale data breaks business/security rules; align TTLs to freshness contracts.

**Mistake 12 — Loading millions of keys with identical TTLs at once.** Triggers avalanches; add jitter, rate-limited warmups, and single-flight.

**Mistake 13 — Ignoring evictions because "TTL is still 1 hour."** Full memory evicts keys prematurely under active policies.

**Mistake 14 — Unbounded RDS fallback whenever Redis errors.** Triggers RDS overload and cascading failure; enforce bulkheads, rate limits, and conditional stale serving.

**Mistake 15 — Failing open on idempotency, locks, or sessions.** Causes double charges, overselling, or auth bypasses.

**Mistake 16 — Assuming `@Cacheable(sync=true)` provides a cluster-wide distributed lock.** Verify library scope; implement proper cross-Pod single-flight where needed.

**Mistake 17 — Failing to compare app cache hits with Redis keyspace hits.** L1 caches, timeouts, and serialization errors make them diverge.

**Mistake 18 — Upgrading Tair solely because one shard has high CPU.** Analyze hot/big keys, per-node traffic, and client behavior first.

**Mistake 19 — Skipping tests after failovers or config edits.** Verify every Pod/zone reconnects, writes hit the right role, and RDS avoids fallback floods.

**Mistake 20 — Watching only cache metrics while ignoring orders.** True recovery means API SLOs and transaction correctness pass, not just Redis `PONG`.

## 21. Official References

Verify Alibaba Cloud docs below against active **engine/minor version, instance architecture, edition, region, and pricing rules** at deployment time:

1. [Tair (Redis OSS-compatible) – Troubleshoot connection issues](https://www.alibabacloud.com/help/en/redis/support/troubleshooting-and-solving-redis-connection-problems) – VPC endpoints, whitelists, failovers, diagnostics.
2. [Tair – Common connection and client errors](https://www.alibabacloud.com/help/en/redis/support/common-errors-and-troubleshooting) – `NOAUTH`, `WRONGPASS`, `maxclients`, `Read timed out`, proxy pending requests.
3. [Tair – View connection endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints) – DNS endpoints, proxy/direct modes, HA switchovers.
4. [Tair – Direct connection mode with Redis Cluster clients](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-private-endpoint-to-connect-to-an-apsaradb-for-redis-instance) – `MOVED`, topology, supported clients.
5. [Tair – Manage direct connection endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/manage-direct-address/) – conditions for classic vs cloud-native clusters.
6. [Tair – Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption) – certificate/port/connection constraints.
7. [Tair – Performance Trends (CloudDBA)](https://www.alibabacloud.com/help/en/redis/user-guide/performance-trends) – CPU, QPS, hit ratio, connections, memory, bandwidth.
8. [Tair – Top Key Statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature) – hot/large keys, version/threshold details, historical and real-time collection.
9. [Tair – Identify and handle large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) – cache sizing, splitting big keys, local hot key mitigation.
10. [Tair – Read/write splitting](https://www.alibabacloud.com/help/en/redis/user-guide/enable-read-write-splitting) – supported architectures, fees, transient disconnects.
11. [Tair – Mitigate hot keys with read/write splitting](https://www.alibabacloud.com/help/en/redis/user-guide/use-read-write-splitting-to-mitigate-issues-caused-by-hotkeys) – read-heavy workloads, replica lag.
12. [Tair – Slow query logs and timeouts](https://www.alibabacloud.com/help/en/redis/user-guide/use-slow-logs-to-troubleshoot-timeout-issues) – data node/proxy slowlogs.
13. [Tair – High CPU troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-cpu-utilization-on-an-apsaradb-for-redis-instance) – hot keys, big keys, slow commands.
14. [Tair – High memory troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) – memory distribution, key analysis.
15. [Tair – Default eviction policy](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default) – `volatile-lru`/`noeviction` and edition differences.
16. [Tair – Clear expired keys](https://www.alibabacloud.com/help/en/redis/support/how-do-i-clear-expired-keys) – active/passive expiration, memory pressure.
17. [Tair – Real-time log tracing](https://www.alibabacloud.com/help/en/redis/user-guide/real-time-tracking-log) – availability limits for Tair Enterprise minor versions.
18. [Tair – JedisPool optimization](https://www.alibabacloud.com/help/en/redis/use-cases/jedispool-optimization) – pool sizing and connection management.
19. [Cloud Monitor 2.0 – Integrate Redis/Valkey](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/integrate-redis) – hit rates, evictions, expirations, memory, and alerts.
20. [Spring Boot – Working with NoSQL/Redis](https://docs.spring.io/spring-boot/reference/data/nosql.html) – Lettuce/Jedis setup and connection properties.
21. [Spring Data Redis – Redis Cache](https://docs.spring.io/spring-data/redis/reference/redis/redis-cache.html) – TTL, null caching, key prefixes, locking writer, and `SCAN` strategy.

**Closing note:** never fix Redis by guessing or just upsizing instances. Pinpoint **whether the first failure occurred at client/network, shard/command, or cache policy**, measure over **time windows at the right layer**, throttle load to shield RDS, apply targeted fixes, and finally verify **APIs, data correctness, and costs** all recover together. Redis/Tair is one component in the business delivery chain, never the sole measure of incident resolution.
