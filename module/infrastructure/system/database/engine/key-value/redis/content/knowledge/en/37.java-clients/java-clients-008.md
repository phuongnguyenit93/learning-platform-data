# Connecting to Sentinel, Cluster, and Topology Auto-Discovery

## 1. The Initial Address Is Not Necessarily the Final Serving Endpoint

A Java application connects to Redis at startup but fails after a primary switch. Another application reads some keys yet receives `MOVED` for other keys. In both cases, configuring a single `host:port` lacks information about the deployment model.

**Topology** is how nodes, roles, and data partitions are organized. **Discovery** finds current addresses and roles from initial sources. **Topology refresh** updates the client's view when changes occur. **Reconnect** only re-establishes a connection path; it does not automatically ensure the client finds the right role or shard.

Three models to distinguish:

| Model | What Must the Client Know? | What Can Change? |
| --- | --- | --- |
| Standalone | Data-serving endpoint | Endpoint or connection via external mechanisms |
| Primary–replica with Sentinel | Sentinel list and monitored service name | Which node is currently primary |
| Redis Open Source Cluster | A set of seed nodes, hash slot map | Slot owners, nodes, and primary/replica roles |

Sentinel provides primary discovery and failover coordination for a replication group; it does not shard data into hash slots. Redis Cluster shards data and has the cluster's own discovery/failover mechanism; you do not combine Sentinel to build a slot map.

This lesson focuses on topology-aware Java clients. Services with proxies or provider-managed endpoints may require a different client model; follow the protocol the endpoint actually exposes.

## 2. Sentinel: Stable Service Name, Changing Primary Address

Suppose the Redis service has the logical name `orders-main`:

```text
Java application
    ├── asks Sentinel A/B/C: where is the primary for orders-main?
    └── connects directly to the returned Redis primary
                              └── replication to replicas
```

Sentinel does not sit in the middle forwarding every `GET` or `SET`. The application needs network access to both the Sentinels and the discovered Redis endpoints.

Basic discovery tries known Sentinels, queries `SENTINEL get-master-addr-by-name`, receives the address, and verifies/connects to the appropriate data node. A Sentinel-aware client must repeat discovery when recovering connectivity or roles. This mechanism is described in the [Sentinel client specification](https://redis.io/docs/latest/develop/reference/sentinel-clients/).

`orders-main` is the configuration name monitored by Sentinel, not an arbitrary hostname. Misspelling the name can leave Sentinel operating normally while failing to return a primary to the application.

### 2.1. Multiple Sentinels Improve Discovery Availability

Configuring multiple addresses lets the client keep trying when one Sentinel is unreachable. This differs from Sentinel's quorum and election requirements on the failover control plane.

For example, three Sentinels are commonly placed in separate failure domains. Quorum determines when enough Sentinels agree the primary is down; authority to execute failover also involves a Sentinel majority for leader election. Do not assume "the client can still reach one Sentinel" means the Sentinel group necessarily qualifies to switch primaries. See [High availability with Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).

### 2.2. After Failover, Old Connections Must Be Replaced

A transition can unfold like this:

```text
Redis A is primary
    ↓ A becomes unavailable per detection mechanism
Sentinel coordinates promoting Redis B to primary
    ↓
Client receives errors/notifications or needs to reconnect
    ↓
Client re-queries topology and connects to B
```

Details of event reception, role verification, and pool/connection replacement depend on the client, connection provider type, and version. Do not write a one-time Sentinel query at startup and keep that IP for the rest of the application's lifetime; doing so turns discovery into static configuration.

A command already in flight during a role switch can still fail or have an unknown outcome. Automatically finding the new primary does not turn failover into a period completely free of application errors.

## 3. Lettuce Example Connecting via Sentinel

The Java example below uses Lettuce APIs and illustrative test-environment hostnames. It requires an `io.lettuce:lettuce-core` dependency compatible with your JDK/framework.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;

import java.time.Duration;

RedisURI sentinelUri = RedisURI.Builder
    .sentinel("sentinel-a.internal", 26379, "orders-main")
    .withSentinel("sentinel-b.internal", 26379)
    .withSentinel("sentinel-c.internal", 26379)
    .withTimeout(Duration.ofSeconds(2))
    .build();

RedisClient client = RedisClient.create(sentinelUri);
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().set(
        "demo:sentinel:health",
        "ready",
        SetArgs.Builder.ex(30)
    );
    System.out.println(connection.sync().get("demo:sentinel:health"));
} finally {
    client.shutdown();
}
```

Place these statements inside an appropriate method. In a long-running service, create the client for the application lifecycle and reuse connections; do not open/close clients per request.

The URI here carries Sentinel information so the client can locate the primary. Connecting directly to a Sentinel to run Sentinel admin commands is a different kind of connection from the data connection discovered via Sentinel.

If you need replica reads and primary/replica topology per Lettuce's provider, there is the `MasterReplica` API with `ReadFrom` configuration. Do not assume the simple connection above already distributes reads to replicas. Lettuce documents these models separately at [High-Availability and Sharding](https://redis.github.io/lettuce/ha-sharding/).

The example addresses do not include full security configuration. In deployment, separately configure Sentinel and data-node credentials, TLS, and certificate verification according to client version. Credentials valid for Sentinel are not automatically assumed valid for primaries/replicas.

## 4. Jedis Example with the Modern Sentinel Client

Jedis from 7.2 onward has `RedisSentinelClient`; older projects may still use `JedisSentinelPool`. Use the API matching your selected dependency.

```java
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisSentinelClient;
import redis.clients.jedis.params.SetParams;

import java.util.Set;

Set<HostAndPort> sentinels = Set.of(
    new HostAndPort("sentinel-a.internal", 26379),
    new HostAndPort("sentinel-b.internal", 26379),
    new HostAndPort("sentinel-c.internal", 26379)
);

try (RedisSentinelClient client = RedisSentinelClient.builder()
        .masterName("orders-main")
        .sentinels(sentinels)
        .build()) {
    client.set("demo:sentinel:jedis", "ready", SetParams.setParams().ex(30));
    System.out.println(client.get("demo:sentinel:jedis"));
}
```

This client manages primary discovery and connection resources according to its design. Do not fetch the primary address once and swap in a fixed standalone pooled client if you still want automatic adaptation to failover.

In the current API, `clientConfig()` configures data nodes and `sentinelClientConfig()` configures Sentinels. The docs also note `RedisSentinelClient` routes commands to the primary and does not provide replica reads in this class. See [Jedis: connect to Sentinel](https://redis.io/docs/latest/develop/clients/jedis/connect/).

Pool policies, connection/socket timeouts, and borrow wait times must be configured to fit application deadlines. The demo snippet only shows discovery; do not use default wait times without checking operational requirements.

## 5. Cluster: Clients Hold a Slot Map for Routing

Redis Open Source Cluster distributes keys across 16,384 hash slots. Each slot belongs to one primary at a time per the current topology; replicas can be promoted when the cluster's failover mechanism permits.

```text
Application holds slot map
    ├── slots 0..5460     → primary A
    ├── slots 5461..10922 → primary B
    └── slots 10923..16383→ primary C
```

These ranges are purely illustrative, not a mandatory split. The client computes the slot from the key's bytes and chooses the node from the map.

Seed nodes are starting points for fetching topology. They are not necessarily the owners of every key, nor are they proxies forwarding all commands. The client needs network access to the data nodes announced by topology/redirects, not just one seed.

`MOVED` and `ASK` are two mechanisms helping the client handle cases where its current view does not yet match data placement. Routing rules and hash tags are documented in the [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

### 5.1. `MOVED`: Slot Ownership Has Changed

A response looks like:

```text
MOVED <slot> <host>:<port>
```

A Cluster-aware client can resend to the indicated node and update its slot/topology view. Applications generally should not catch raw error strings and re-implement routing protocol logic themselves.

If you point a standalone client at one Cluster node, some keys may happen to fall in that node's slots and work, while other keys get `MOVED`. One successful `GET` does not prove the client is configured for the right model.

### 5.2. `ASK`: Temporary Redirect During Data Migration

During resharding, a command may be asked to go temporarily to another node. The client must send `ASKING` per protocol on the target connection before the redirected command, rather than treating the entire slot as permanently moved from a single `ASK` response.

Do not confuse these two responses with network timeouts. With a valid redirect, the server is giving routing instructions; with a timeout after sending a write command, the application may not know whether the command ran.

## 6. Lettuce Cluster Example and Explicit Refresh

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

import java.time.Duration;
import java.util.List;

List<RedisURI> seeds = List.of(
    RedisURI.Builder.redis("redis-a.internal", 6379)
        .withTimeout(Duration.ofSeconds(2)).build(),
    RedisURI.Builder.redis("redis-b.internal", 6379)
        .withTimeout(Duration.ofSeconds(2)).build(),
    RedisURI.Builder.redis("redis-c.internal", 6379)
        .withTimeout(Duration.ofSeconds(2)).build()
);

ClusterTopologyRefreshOptions refresh = ClusterTopologyRefreshOptions.builder()
    .enablePeriodicRefresh(Duration.ofSeconds(30))
    .enableAllAdaptiveRefreshTriggers()
    .adaptiveRefreshTriggersTimeout(Duration.ofSeconds(5))
    .build();

RedisClusterClient client = RedisClusterClient.create(seeds);
client.setOptions(ClusterClientOptions.builder()
    .topologyRefreshOptions(refresh)
    .build());

try (StatefulRedisClusterConnection<String, String> connection = client.connect()) {
    connection.sync().set(
        "demo:cluster:{42}:health",
        "ready",
        SetArgs.Builder.ex(30)
    );
    System.out.println(connection.sync().get("demo:cluster:{42}:health"));
} finally {
    client.shutdown();
}
```

This is a configuration syntax example, not a recommendation of 2, 5, or 30 seconds for every system. Tune based on RTT, cluster size, instance count, SLOs, and how your provider operates endpoints.

`RedisClusterClient` maintains topology for connections belonging to that client. Do not create a new client on every request just to force reloading topology; doing so multiplies discovery, sockets, and background resources.

Lettuce handles `MOVED`/`ASK` automatically; refreshing helps minimize continued use of stale maps. Official guidance is at [Lettuce production usage](https://redis.io/docs/latest/develop/clients/lettuce/produsage/).

### 6.1. Two Refresh Triggers

| Type | When Does It Run? | Value |
| --- | --- | --- |
| Periodic | After a configured interval | Can update even without many commands hitting changed regions |
| Adaptive | On events such as redirects, prolonged reconnects, unknown node/slot | Reacts to signs of stale topology |

Adaptive triggers have rate limits so multiple errors do not cause a refresh storm. Periodic refresh also generates load; very short intervals multiplied across many JVMs and nodes can keep the control plane busier.

Do not apply one conclusion about defaults to every Lettuce version. For instance, current source code records changes to default adaptive triggers and timeouts starting in Lettuce 7.0. Read your exact dependency version and configure explicitly when operationally required. See [ClusterTopologyRefreshOptions](https://github.com/redis/lettuce/blob/main/src/main/java/io/lettuce/core/cluster/ClusterTopologyRefreshOptions.java).

### 6.2. Refresh Sources and Stale Connections

Refresh can use seeds or discovered nodes, depending on configuration. Dynamic refresh sources cannot fix misannounced addresses or networks that block access to new nodes.

Connections to nodes that have left the cluster need to be closed via appropriate mechanisms, otherwise the client may hold resources or reconnect to a node no longer serving. Options for refresh sources, triggers, and stale connections are explained at [Lettuce client options](https://github.com/redis/lettuce/blob/main/docs/advanced-usage/client-options.md).

Balance the ability to find topology sources when a seed dies against the cost of querying many nodes. Do not disable node validation or alter routing rules just to make a network error disappear without understanding the deployment endpoints.

## 7. Jedis Cluster Example

With the new Jedis API from 7.2 onward:

```java
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClusterClient;
import redis.clients.jedis.params.SetParams;

import java.util.Set;

Set<HostAndPort> seeds = Set.of(
    new HostAndPort("redis-a.internal", 6379),
    new HostAndPort("redis-b.internal", 6379),
    new HostAndPort("redis-c.internal", 6379)
);

try (RedisClusterClient client = RedisClusterClient.create(seeds)) {
    client.set("demo:cluster:{42}:jedis", "ready", SetParams.setParams().ex(30));
    System.out.println(client.get("demo:cluster:{42}:jedis"));
}
```

Older Jedis typically used `JedisCluster`; do not mix two API generations in one configuration. The Cluster client manages routing and per-node resources. Details of redirect limits, timeouts, background refresh, and pooling must be read for your exact version rather than copying Lettuce option names into Jedis.

A seed list with multiple nodes avoids relying on a single node at bootstrap. Still, if all seeds sit behind one network failure or announce unreachable addresses, discovery will still fail.

Do not hold a raw connection to node A and assume it will always remain the right write path for every key after resharding/failover. Native calls, pipelines, scripts, and transactions must also be evaluated in the Cluster context.

## 8. Hash Tags and Data Constraints Still Exist After Discovery

A Cluster client can route commands, yet it does not turn a multi-slot operation into a cross-cluster atomic transaction.

Example:

```text
order:{o:731}:header
order:{o:731}:items
order:{o:731}:state
```

Keys sharing a tag can serve multi-key operations within slot scope per protocol. Conversely, `order:731:header` and `inventory:sku-9` are not guaranteed to share a slot just because the same application uses them.

Verify:

- Do Lua scripts or transactions use keys in the same slot?
- Does your client version execute certain multi-key commands as one command or split them into multiple operations?
- Does a command return a cross-slot error, or can it partially execute in APIs supporting scatter/gather?
- Is a database other than 0 being carried over from an old standalone config?

Redis Open Source Cluster only supports database 0 in its standard model; do not migrate a design relying on multiple logical databases to Cluster without revisiting namespaces.

A logical Cluster connection may use multiple physical connections. When calculating socket/pool limits, factor in node count, replica read style, clients per JVM, and total application instances.

## 9. Announced Addresses Must Be Reachable from the Application's Network

The most common failure after discovery is "can connect to seed, cannot connect to node." The seed or Sentinel returns an address the Java process cannot reach:

```text
Java → public seed: succeeds
          ↓ topology returns 10.x.y.z:6379
Java → that internal address: times out
```

Causes can include NAT, containers, port mapping, DNS, firewalls, TLS, or announce configuration. Fix the network/announced address or an environment-supported mapping mechanism; increasing timeouts does not turn a wrong address into a reachable one.

Check from the exact place where the application runs:

| Layer | Question |
| --- | --- |
| DNS | Do discovered hostnames resolve? |
| Connectivity | Are new nodes and data ports reachable? |
| TLS | Do certificates match endpoint hostnames? |
| Authentication | Do credentials/ACLs exist on every reachable node? |
| Discovery | Are the commands needed to fetch topology permitted? |
| Routing | Does the client type (Sentinel/Cluster) match the endpoint? |

Distinguish client ports from the cluster bus used for inter-node communication. Having the seed port open for the application does not prove the cluster's node–node channels are healthy, and the application has no reason to pretend to be a cluster bus member.

With proxy/managed-service endpoints, the client may be required to use a single entry point that hides topology, or use real Cluster protocol. Do not infer the model from the word "cluster" in a product name; check the specific endpoint documentation and provider support policy.

## 10. Authentication and ACLs Have Two Sides: Data and Discovery

An account that can run `GET`/`SET` is not necessarily permitted to call the discovery commands the client uses. When tightening ACLs, test startup, refresh, and failover, not just a single regular read command.

With Sentinel, three flows often require separate review:

1. The application authenticates to Sentinel to query topology.
2. The application authenticates to the current data node and promotable nodes.
3. Sentinel itself authenticates to Redis nodes for monitoring/coordination per operational config.

These are distinct configuration paths. Rotating a password in one place while missing another can surface errors only when failover happens.

Do not log secrets, URIs containing passwords, or sensitive message bodies in discovery logs. You can log endpoints, roles, slots, and error codes after redacting sensitive details. Diagnostic permissions should allow verifying topology without unnecessarily granting broad data write privileges.

## 11. Reconnect and Refresh Do Not Mean Safe Business Retries

Suppose the application sends `INCR payment-attempts:{42}`:

```text
Client sends INCR
Redis executes increment
Connection drops before response returns
Client discovers new primary
Application resends INCR
```

Discovery did its job, yet the application still has to resolve the unknown outcome. Re-sending can create a second side effect. Similarly, an `XADD` or a transaction may require a business identifier and deduplication mechanism.

Lettuce documents dispatch/replay rules and disconnect limits in [Command execution reliability](https://github.com/redis/lettuce/blob/main/docs/advanced-usage/command-execution-reliability.md). For Jedis and frameworks as well, check re-send behavior at each layer.

Classify operations before enabling retries:

| Situation Type | Interpretation |
| --- | --- |
| Valid `MOVED`/`ASK` redirect | Routing issue per Cluster protocol |
| Cannot connect to node before sending | Execution path to that node was not established |
| Lost response after sending | May have executed; needs unknown-outcome policy |
| Timeout waiting on pool/queue | Client-side resource shortage or wait budget exceeded |
| Data/ACL/cross-slot error | Will not self-heal through infinite retries |

Retries need limits, backoff, and deadlines. A widespread topology disruption can cause thousands of JVMs to reconnect/refresh/retry simultaneously; unbounded queues will spread a Redis incident into application heaps and threads.

## 12. Connection Recovery Does Not Guarantee Zero Lost Writes

Both Sentinel and Cluster rely on replication models that have windows of unsynchronized data. A write acknowledged by the primary may not yet exist on the promoted replica in certain scenarios.

Automatically finding the new primary answers "where to connect next," not "do all recently confirmed writes still exist." Evaluate persistence, replication, acknowledgment mechanisms, and recovery against data requirements. See [Redis replication](https://redis.io/docs/latest/manual/replication/).

Similarly, replica reads can return older data. After a write, reading via a replica path does not automatically guarantee read-your-writes. Topology changes can alter replica selection and replication lag; this is part of the application's consistency contract.

When Redis holds rebuildable caches, recovery policy can prioritize availability and rebuilding. When Redis holds jobs or state requiring high reliability, stronger reconciliation paths are needed. Do not apply the same data promise to both workloads just because they use the same client.

## 13. Recovery Time Budget

How long it takes the application to get good results again depends on multiple components:

```text
server/client failure detection
    + election/promotion when needed
    + topology update or re-query
    + DNS/TCP/TLS/AUTH
    + borrow/create connection and resolve pending work
```

Phases can overlap, so this is a recovery-path breakdown rather than a rigid sum formula for every incident.

A 30-second periodic refresh interval does not mean failover always takes 30 seconds. Adaptive events can make the client update sooner; conversely, quorum, timeouts, networking, or ineligible nodes can make it take much longer.

Define separate budgets:

- Connection/discovery timeout to an endpoint.
- Command timeout and pool/queue wait time.
- Total request budget and retry count.
- Service recovery SLO across tested scenarios.

Blocking commands need timeouts matching `BLOCK` intervals or expected wait times. Never let an infinite-wait socket stall shutdown or recovery paths uncontrollably.

## 14. Diagnosing with Evidence from Both Server and JVM

Useful read commands in an authorized diagnostic environment:

```redis
SENTINEL get-master-addr-by-name orders-main
SENTINEL master orders-main
ROLE
INFO replication
CLUSTER INFO
CLUSTER SHARDS
CLUSTER KEYSLOT order:{o:731}:header
```

Sentinel commands go to Sentinel endpoints; `ROLE`, `INFO replication`, and Cluster commands go to the appropriate Redis nodes. `CLUSTER SHARDS` requires Redis 7.0 or later; for other versions use compatible discovery tools. A proxy endpoint may restrict the diagnostic command set.

| Symptom | Where to Check |
| --- | --- |
| Primary not found by name | Wrong master name, Sentinel not monitoring it, or wrong Sentinel reached |
| Connects to Sentinel, cannot reach Redis | Returned endpoint, routing, TLS, and data credentials |
| `READONLY` error on writes after change | Hitting a replica; role/map/pool out of sync—recheck discovery |
| `MOVED` surfaces repeatedly to application | Wrong client used or redirects/topology not handled properly |
| `ASK` rises during resharding | Check slot migration activity, frequency, and duration |
| Repeated unstable refreshes | Announced addresses, unreachable new node, or unconverged view |
| `NOPERM` appears only during failover | Discovery permissions, roles, and credentials on the new node |
| Pool growth/long waits after failover | Stale connections, pool limits, connection setup time, and retry storms |

On the JVM side, observe discovery/refresh durations, per-node connections, reconnects, command timeouts, pool waits, in-flight counts, and per-endpoint success rates. Correlate with server role/slot change timestamps; a single "reconnected" log line does not prove the application has recovered business operations.

## 15. Practicing Controlled Topology Changes

Run in a test environment with reproducible data and prepared scenarios. You do not need a load-breaking write loop to test discovery; a rate-limited, identifiable test stream suffices to observe the transition path.

| Scenario | What Must Be Proven |
| --- | --- |
| One Sentinel seed unreachable before startup | Client still finds another discovery source |
| Sentinel promotes replica to primary | Client connects to new primary without changing IPs in app |
| Old node returns as replica | Writes are no longer sent to the old path |
| One Cluster seed down | Bootstrap still succeeds via another seed |
| Slot migration between two primaries | `MOVED`/`ASK` handled and map converges |
| Replica promoted for a shard | Commands for those slots recover within budget |
| New node announces unreachable address | Clear errors and metrics, not infinite silent retries |
| ACL blocks discovery commands | Startup/refresh fails with a specific cause |
| Lost write response | Unknown-outcome/idempotency handling avoids duplicate side effects |
| Shutdown during reconnect | Resources stop according to ownership without holding the JVM unintentionally |

Record incident start time, topology change time, first client error, first successful discovery/refresh, and first successful business operation. Also check post-incident data: "reconnected" and "no lost work" are two different outcomes.

## 16. Self-Check Questions

1. Why is connecting to Sentinel not the same as connecting to the Redis primary?
2. How does a client's list of multiple Sentinels differ from failover quorum?
3. What is the role of Cluster seed nodes, and why must the application be able to reach discovered nodes?
4. How do `MOVED` and `ASK` differ when updating the slot map?
5. Why should you not recreate `RedisClusterClient` per request to refresh topology?
6. Is a 30-second periodic refresh interval a 30-second recovery SLA?
7. Why does discovering a new primary not make retrying `INCR` after a timeout execute exactly once?
8. When a new node only fails with `NOPERM`, which credential/ACL flows should be checked?

A topology-aware client requires configuring the right model, sufficient initial sources, reachable announced endpoints, and updating roles/slots according to the library version. Combined with deadlines, retry bounds, observability, and failover testing, auto-discovery becomes a measurable recovery capability for the application.