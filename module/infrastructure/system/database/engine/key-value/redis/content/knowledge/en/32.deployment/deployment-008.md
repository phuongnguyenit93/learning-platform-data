# Configuring Applications When the Redis Primary or Topology Changes

In a running Redis system, the **primary (master)** can change after failover, maintenance, or upgrades. With Redis Cluster, a group of hash slots can also move to another node due to failover or resharding. If a Java application pins a single fixed Redis address, write commands easily hit timeouts, `READONLY` errors, or nodes that no longer own the data.

This lesson belongs to the **Deployment** chapter of the Redis module: spanning String, Hash, Set, Sorted Set, and Streams structures, TTL, caching, transactions, replication, clustering, and Java clients. The focus is on **configuring connections and application behavior to adapt when node roles or data distribution maps change**.

After this lesson, learners will be able to:

- Distinguish how applications locate the primary in Redis standalone, Redis Sentinel, and Redis Cluster.
- Configure Spring Boot/Lettuce to discover a new primary or refresh the hash slot map.
- Handle stale connections, timeouts, redirects, retries, and unknown command execution outcomes.
- Test failover, resharding, and monitor actual application recovery.

## 1. What Does a Topology Change Mean to the Client?

**Topology** is the set of Redis nodes, primary/replica roles, connection addresses, and (in Cluster) hash-slot-to-node mappings. Changes can happen even while the service name used by the application stays unchanged.

| Deployment mode | Who determines the node handling writes? | What the application must configure | What can change |
|---|---|---|---|
| Single-node standalone | The configured node itself | Host/port or infra-managed endpoint | IP/DNS, pod/container, replaced node; no automatic Redis failover with one node. |
| Primary + replica, no Sentinel | Operations team or external management layer | Role-based endpoints or system-provided discovery | Primary node; replica addresses. Clients pinned directly to an IP will not detect the new node automatically. |
| Redis Sentinel | Sentinels announce the primary for a **master name** | Sentinel list, master name, matching auth and TLS | Promoted primary, node addresses, and open connections. |
| Redis Cluster | Every node knows the **16,384 hash slot** map | Multiple seed nodes and a **cluster-aware client** | Slot owners, primary roles, added/removed or resharded nodes. |
| Redis with proxy/managed endpoint | Service or proxy exposes a logical endpoint | Provider-contracted endpoint and suitable client mode | Backends can swap behind a stable endpoint; whether redirects are hidden depends on the service. |

A **seed** address is only used to discover topology at startup; it is not necessarily the sole address the application exchanges data with long-term. Specifically, a generic TCP load balancer in front of Redis Cluster nodes **does not turn them into a single Redis endpoint**: clients still must route by slot unless a proxy genuinely speaks the Cluster protocol.

```mermaid
flowchart TD
    A["Java application"] --> B{"Redis mode?"}
    B -->|Sentinel| C["Query Sentinel by master name"]
    C --> D["Connect to current primary"]
    B -->|Cluster| E["Query seed node for slot map"]
    E --> F["Route to node holding hash slot"]
    B -->|Managed endpoint| G["Follow service discovery/proxy mechanism"]
    D --> H["Failover: reconnect and rediscover"]
    F --> I["MOVED/ASK: redirect and refresh topology"]
    G --> J["DNS/reconnect or service-defined mechanism"]
```

## 2. Using Redis Sentinel: Connecting by Primary Name

Sentinel provides automatic failover for Redis **not running Redis Cluster**. A primary/replica group is given a name, such as `appcache`. Applications declare the **group name** alongside multiple Sentinel endpoints rather than hardcoding the initial primary's address in config files.

Typical connection flow:

1. The Sentinel client connects to a live Sentinel and asks `SENTINEL get-master-addr-by-name appcache`.
2. The client receives the current primary's IP/port and connects to the data node; clients compliant with the Sentinel spec may verify its role via `ROLE`.
3. When the primary fails and a replica is promoted, existing connections may close or commands may fail.
4. On reconnect, the Sentinel-aware client rediscovers the primary for `appcache` and sends new commands to the updated address.

### 2.1. Spring Boot Example with Sentinel

Example for a Spring Boot 3.x app using `spring-boot-starter-data-redis` (Lettuce), configured in a dedicated Sentinel profile:

```yaml
# application-redis-sentinel.yml
spring:
  data:
    redis:
      sentinel:
        master: appcache
        nodes:
          - sentinel-a.internal:26379
          - sentinel-b.internal:26379
          - sentinel-c.internal:26379
      connect-timeout: 1s
      timeout: 2s
```

These three hostnames are illustrative and must be replaced with addresses reachable from the application's network. `master: appcache` must **match the master name monitored by Sentinel**, not a Redis pod name. Depending on ACL/TLS setup, provide proper credentials for both **Sentinel** and **Redis data nodes**; do not assume both use the same account. Load secrets from the runtime secret manager rather than putting passwords into docs or commits.

In Spring Data Redis, the equivalent setup can be built in Java:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.RedisSentinelConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class SentinelRedisConfig {
    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisSentinelConfiguration sentinel = new RedisSentinelConfiguration()
                .master("appcache")
                .sentinel("sentinel-a.internal", 26379)
                .sentinel("sentinel-b.internal", 26379)
                .sentinel("sentinel-c.internal", 26379);

        // For real projects: add ACL, TLS, timeouts per environment.
        return new LettuceConnectionFactory(sentinel);
    }
}
```

**Pick one configuration approach:** when Spring Boot auto-configuration works normally, YAML suffices for most cases; if defining a custom `RedisConnectionFactory`, manage all related settings inside that bean. Do not maintain a custom factory while expecting all Boot auto-properties to apply automatically.

Verify via admin commands in an authorized environment:

```bash
redis-cli -h sentinel-a.internal -p 26379 \
  SENTINEL get-master-addr-by-name appcache

# Replace HOST/PORT with the address just returned by Sentinel.
redis-cli -h primary-host.internal -p 6379 ROLE
```

After failover, the address returned by `SENTINEL get-master-addr-by-name` can change. Never hardcode that returned IP into application config: the client must **re-run discovery on every reconnect**.

**Limitation:** failover takes time for failure detection, election, and reconfiguration. Transient errors can occur during the switchover; there is no guarantee of uninterrupted connections or every write succeeding. Replication is normally asynchronous, so writes acknowledged by the old primary may still be absent on the new primary if not replicated in time.

## 3. Using Redis Cluster: Refreshing Hash Slots and Nodes

Redis Cluster uses **16,384 hash slots**. Every key maps to a slot; Cluster-compatible clients use a slot → primary map to route commands to the right node. When a primary is replaced or migrating slots, the client's cached map can briefly become stale.

Two important redirect types:

| Response | Meaning | Proper Cluster client behavior |
|---|---|---|
| `MOVED <slot> <host:port>` | The slot permanently belongs to another node. | Resend to the target and update the slot map; usually refresh topology to capture multi-slot shifts. |
| `ASK <slot> <host:port>` | The slot is actively migrating between source and target; only this command goes to the target. | Send `ASKING` before the redirected command; **do not** permanently alter the slot map just for `ASK`. |
| `TRYAGAIN` / `CLUSTERDOWN` | Cluster cannot process the command in its current state. | Apply bounded timeout/retry policies matching operation safety; alert if prolonged. |
| `CROSSSLOT` | Multi-key command violates the same-hash-slot requirement. | Fix key design or command; retrying the same command will not fix it. |

Lettuce and supported **cluster-aware** clients handle `MOVED`/`ASK` at the protocol level. Do not manually parse these errors in business code when the driver handles routing. Redis Cluster supports only logical database `0`; do not configure `SELECT 1` as in standalone deployments.

### 3.1. Spring Boot Example with Redis Cluster

```yaml
# application-redis-cluster.yml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      connect-timeout: 1s
      timeout: 2s
```

These are **seed nodes**, not a fixed list of primaries. The client discovers the actual nodes/slots. Every hostname/IP advertised by Cluster in topology and redirects must be reachable from the application; `cluster-announce-ip`/`cluster-announce-hostname`, NAT, DNS, routing, TLS, and firewalls all affect this.

In Kubernetes, reaching a single ClusterIP Service **does not prove** the app can reach every individual node advertised by Redis Cluster. Test from inside the application pod. Likewise, if a managed service provides a dedicated endpoint or proxy, use the client mode specified by the provider; do not assume every endpoint replaces cluster-aware discovery.

### 3.2. Enabling Topology Refresh in Lettuce

Lettuce receives redirects while interacting with Cluster. To shorten the window of holding a stale map after failover/reshard, enable **adaptive refresh** (triggered by redirects, persistent reconnects, unknown nodes, etc.) and **periodic refresh**. Example with Lettuce 6.x / compatible API:

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import java.time.Duration;
import java.util.List;

public final class ClusterGateway implements AutoCloseable {
    private final RedisClusterClient client;
    private final StatefulRedisClusterConnection<String, String> connection;

    public ClusterGateway() {
        List<RedisURI> seeds = List.of(
                RedisURI.create("redis://redis-a.internal:6379"),
                RedisURI.create("redis://redis-b.internal:6379"),
                RedisURI.create("redis://redis-c.internal:6379"));

        client = RedisClusterClient.create(seeds);

        ClusterTopologyRefreshOptions refresh = ClusterTopologyRefreshOptions.builder()
                .enableAllAdaptiveRefreshTriggers()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .build();

        ClusterClientOptions options = ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build();
        client.setOptions(options);
        connection = client.connect();
    }

    public String read(String key) {
        // Driver routes the key based on the current hash slot map.
        return connection.sync().get(key);
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
```

This snippet focuses on **topology refresh**. Real environments must add TLS (`rediss://` where appropriate), ACL auth, timeouts, exception handling, logging, and lifecycle management. Share one `RedisClusterClient`/connection over the application lifecycle rather than creating a client per HTTP request. `30 seconds` is an illustrative value that should be measured and tuned; refreshing too aggressively also generates control-plane traffic. Verify exact APIs for your Lettuce version.

If using Spring Boot and `RedisTemplate`, instead of building a separate `ClusterGateway`, customize Boot's client configuration (depending on Boot version) to supply `ClusterClientOptions` with topology refresh; avoid running two parallel client stacks unnecessarily.

### 3.3. Multi-Key, Lua, and Transactions During Resharding

Cluster requires multi-key commands or atomic multi-key operations to share the **same slot**. Use **hash tags** to co-locate keys:

```text
order:{492}:state
order:{492}:items
order:{492}:events
```

The `{492}` portion places all three keys in the same hash slot. In Redis Cluster, `MULTI/EXEC`, Lua scripts, and multi-key reads/writes must respect slot boundaries; resharding can temporarily produce errors clients must handle. Never put the same hash tag on **all** keys, as that concentrates all load onto one slot and defeats sharding.

Scripts are cached per Redis node. When a primary changes or a new node joins, `EVALSHA` can return `NOSCRIPT`; the application's script mechanism must support reloading valid scripts. Even when the client routes commands accurately, a multi-step Java workflow does not become a distributed transaction across shards.

## 4. Configuring Timeouts, Reconnects, and Retries

Two conditions must be separated clearly:

1. **The application knows for sure the command was never sent**, e.g., it could not connect to any Redis node.
2. **The application does not know whether the command ran**, e.g., the command went over the socket yet the reply was lost due to disconnection. The second case is critical for side-effecting commands.

Therefore, automatic reconnect **does not mean automatically replaying every command**. Some drivers maintain command queues or replay logic on reconnect; read the defaults carefully and configure them to match data safety and request deadlines. Never stack unbounded queues with multi-layer retry loops.

| Operation group | Examples | Retry notes after timeout |
|---|---|---|
| Reads | `GET`, `HGET`, `ZRANGE` | Bounded retries allowed if business logic tolerates data changing between attempts. |
| Idempotent value writes | `SET cache:key payload EX 60` | Rewriting the same payload may be acceptable, though TTL resets; verify business expectations. |
| Increments/pushes/queues | `INCR`, `LPUSH`, `XADD`, `ZINCRBY` | Blind retries can double-increment, double-push, or duplicate events. Needs idempotency keys/unique IDs and state verification. |
| Distributed locks | `SET lock:key token NX PX 10000` | Failover can lose lock state if replicas lacked writes. Do not treat plain Redis locks as absolute guarantees for critical transactions. |
| Stream consumers | `XREADGROUP`, `XACK` | Consumers must tolerate reprocessing, inspect pending/claim entries, and be idempotent; failover does not guarantee exactly-once. |

**Side-effect example:** a request invokes `INCR orders:counter`, Redis increments the counter, yet the connection drops before the app receives the reply. If the app retries unconditionally, the counter increments twice. For payment/order flows, use unique transaction IDs, store idempotent results in a suitably durable store, and reconcile against authoritative state; never treat Redis cache as the sole correctness guarantee.

Configuration parameters must derive from service SLOs and measured failover durations:

| Parameter | Purpose | Selection principle |
|---|---|---|
| **Connect timeout** | Bounds TCP/TLS setup to an endpoint. | Prevent dead nodes from blocking requests indefinitely; account for cross-AZ latency and TLS. |
| **Command timeout** | Bounds wait time for command/response. | Separate fast operations from blocking commands like `XREAD BLOCK`; align with request deadlines. |
| **Retry budget** | Maximum retry attempts/duration. | Use exponential backoff with jitter, cap total time, and prevent retry storms when many instances reconnect. |
| **Max redirects** | Maximum `MOVED`/`ASK` hops followed. | Set a finite cap; exceeding it should log/emit metrics to flag unstable topology. |
| **Topology refresh** | Updates slot map and node addresses. | Combine adaptive + periodic refresh sensibly; monitor redirect and refresh counts. |
| **DNS cache TTL** | Controls how long JVM/OS caches resolved IPs. | When endpoints change IPs, enforce finite TTL and confirm the driver re-resolves on reconnect; verify against environment DNS/service discovery. |
| **Pool/connection lifecycle** | Limits stale connections or excessive connections. | Evaluate pooling by operation type; after errors, avoid reusing invalidated connections. |

`connect-timeout: 1s` and `timeout: 2s` in the YAML examples are illustrative only. For services with tight SLOs, all retry budgets must fit inside the request deadline. For caches, design graceful fallback (e.g., reading the origin database if permitted) while Redis recovers without sending uncontrolled load spikes downstream.

## 5. How Topology Changes Affect Application Functionality

### 5.1. New Primary and Data Consistency

Redis replication is normally **asynchronous**. A primary can return success before replicas receive the write; when a replica promotes, recent changes can be lost. Having clients reconnect to the right node **does not eliminate** this risk.

Review requirements per data group:

- **String/Hash/Set cache:** tolerate misses, refresh cache, handle invalidation failures; never interpret a cache miss as "business entity does not exist."
- **Sorted Set leaderboards:** may need rebuilding scores/rankings from an authoritative source if data rolls back.
- **TTLs and sessions:** keys may expire or vanish after failover; apps must handle missing sessions and not depend on exact expiration timing across primary switches.
- **Redis Streams:** events written right before failover may be absent on the new primary; consumers may reprocess items across disconnects or interrupted ACKs. For critical events, back them with durable storage or outbox/idempotency designs.

`WAIT` or extra sync mechanisms can lower data-loss probability under certain conditions, yet do not turn Redis replication into a consensus transaction preserving every write across all failovers. Define acceptable loss and test real scenarios.

### 5.2. Replica Reads and Stale Data

If an application uses `ReadFrom.REPLICA_PREFERRED` or driver replica-read modes, read data can lag behind the primary. During role switches, read routing can shift. Flows needing **read-after-write** or version comparisons should read from the primary or use matching consistency designs.

Do not dismiss `READONLY` as a "generic network error." Sending a write to a node now acting as a replica triggers errors like `READONLY You can't write against a read only replica`. That signals you must rediscover the primary or fix routing config. Note that Redis Cluster also has a `READONLY` command for clients authorized to read from replicas; that command differs from the error returned when writing to a replica by mistake.

### 5.3. Pub/Sub, Blocking Commands, and Long-Lived Connections

A Pub/Sub connection or blocking command like `XREAD BLOCK` can drop on failover. Successful reconnection does not recover Pub/Sub messages published while disconnected. Applications must handle re-subscribing, consumer health, timeouts, consumer groups, pending entries, and replay workflows.

With connection pools, sockets held by the app may point to a node that switched roles or disconnected. Drivers must validate/reconnect per supported mechanisms; never cache raw `Socket` objects or resolved primary IPs in app code, bypassing driver discovery.

## 6. DNS, Security, and Operations in Deployment Environments

- **DNS/Kubernetes:** pod IPs change frequently. Use stable DNS and proper discovery modes; check JVM DNS cache TTLs, verify drivers re-resolve on reconnect, and ensure Cluster nodes advertise reachable addresses. Never replace Cluster topology with a Service randomly load-balancing across shards.
- **TLS and ACL:** when new nodes join or replicas promote, apps must authenticate against them. Sync ACL/certificate policies across deployments; verify CA trust, hostname/SNI, and required command permissions. Connection retries cannot fix `WRONGPASS`/`NOAUTH`.
- **Readiness:** a "running" process does not prove every shard is reachable. Base readiness on serving essential operations with bounded probes; avoid turning a brief Redis blip into full service restart loops.
- **Rolling deployments:** new app instances must receive accurate mode, seed, and secret configs before taking traffic. In Cluster, connections to shards are sometimes opened lazily; controlled startup warm-up can prevent latency spikes on first requests.
- **Monitoring:** collect reconnects, errors/timeouts, `MOVED`/`ASK`, topology refresh duration, per-node/shard error rates, p95/p99 latency, retries, queue sizes, replica lag, and app recovery time after failover.

Classify errors for fast triage:

| Signal | Primary suspect | What to check |
|---|---|---|
| Excessive repeated `MOVED` | Stale slot map, failed refreshes, or flapping topology | Driver cluster mode, seeds, reachability of announced nodes, refresh events. |
| Rising `ASK` during reshard | Slots actively migrating | Migration progress, client `ASKING` support, and redirect limit. |
| `READONLY` on writes after failover | Writes hitting demoted node | Sentinel discovery/connection cache, current primary address. |
| `Connection refused`/timeouts to new node | Wrong announced hostname/IP, network ACL, DNS, firewall, or node unready | Test reachability from app network to each advertised endpoint. |
| `NOAUTH`/`WRONGPASS`, TLS handshake failure | Credentials/certificates mismatch new node | Secret management, ACL, truststore, SNI, and cert expiration. |
| `CROSSSLOT` after standalone-to-Cluster move | Multi-key operations spanning multiple slots | Add hash tags or redesign access flow. |
| `NOSCRIPT` after promotion | Script not cached on new node | Ensure script manager reloads and runs safely. |

## 7. Drilling Primary or Topology Changes

An auto-failover setup is only trustworthy when **tested from the application's perspective**, because Redis promoting a primary does not guarantee Java requests succeed. Use staging with production-like topology, data, and connection policies; never stop nodes or reshard production without an approved change process.

| Test scenario | Controlled action | Expected evidence |
|---|---|---|
| Sentinel primary failover | Promote replica via prepared Sentinel workflow in staging | App detects disconnect, rediscovers primary, resumes read/write; no manual IP edits. |
| Redis Cluster primary failover | Switch primary of one shard in staging | Cluster-aware client refreshes slot map; shard operations recover within measured time. |
| Cluster resharding | Move slot range between two primaries | `ASK`/`MOVED` handled cleanly; no infinite redirect loops or unexpected `CROSSSLOT`. |
| Node IP/DNS change | Change endpoint per deployment model | New connections resolve cleanly; nodes advertise reachable addresses. |
| Slow Redis / packet loss | Simulate bounded timeouts/packet loss | Bounded retries, deadline-respecting timeouts; no retry storms or pool exhaustion. |
| Disconnect right after write | Drop connection inside reply window of `INCR`, `XADD`, or business op | No duplicated side effects thanks to designed idempotency/reconciliation. |

Testing workflow:

1. Record baseline: topology, primary state, latency, error rate, Stream backlog, replica lag, and sample data.
2. Drive read/write traffic tagged with **request IDs**; log sent commands, app-observed outcomes, and final Redis state.
3. Trigger a single controlled change in staging; watch driver logs/metrics throughout.
4. Measure **application-level downtime**, failed request count, redirect count, topology refresh time, and before/after latency.
5. Reconcile data: duplicate events, double increments, lost records, TTLs, pending consumers, and business integrity.
6. Verify app recovery after restoring the node/network without clinging to broken connections or infinite retries.

### Example Walkthrough of a Test Run

A Java service stores sessions in Strings with 30-minute TTL, shopping carts in Hashes, and an `orders` Stream. Redis Cluster has three primaries. When one primary is replaced in staging:

- Before the change, the client reads data across all three shards; `SET`/`HSET`/`XADD` maintain steady latency.
- During switchover, some requests time out or receive redirects. The driver fetches the new map, connects to the new primary, and resumes processing.
- Writes with **unknown execution outcome** must be reconciled by request ID/idempotency; `XADD` must not be blindly replayed.
- Afterward, verify cart data, session TTLs, and Stream consumers; error counts and recovery time must satisfy agreed SLOs.

A health check running only `PING` against one seed node misses failures on other shards. Tests must intentionally exercise keys across multiple slots and verify business-level results.

## 8. Pre-Production Checklist

1. Confirm exact Redis mode: standalone, Sentinel, Cluster, or managed/proxy. App uses the matching driver mode.
2. Sentinel has multiple endpoints and exact master name; Cluster has diverse seed nodes, slot map, and proper refresh settings.
3. Discovered and redirect-returned node addresses are reachable from the app network; TLS/ACL/DNS work after primary changes.
4. Connect timeout, command timeout, retry budget, and max redirects are bounded; blind retries disabled for side-effecting commands.
5. Multi-key/Lua/transactions obey hash-slot rules; app never assumes synchronous replication.
6. Monitoring tracks reconnects, redirects, per-shard errors, and recovery duration; alerts fire on SLO breaches.
7. Failover/reshard drills completed, documenting impact on String, Hash, Set, Sorted Set, Streams, and TTL data per real requirements.

## References

- [Redis — Sentinel client specification](https://redis.io/docs/latest/develop/reference/sentinel-clients/): primary discovery, role checks, and reconnection.
- [Redis — High availability with Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): primary election and failover states.
- [Redis — Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, `MOVED`, `ASK`, and slot migration.
- [Redis — Lettuce production usage](https://redis.io/docs/latest/develop/clients/lettuce/produsage/): timeouts, topology refresh, DNS, and warm-up.
- [Spring Data Redis — Connection modes](https://docs.spring.io/spring-data/redis/reference/redis/connection-modes.html): configuring standalone, Sentinel, and Cluster Redis.
