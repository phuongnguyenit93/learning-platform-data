# Redis Sentinel, Redis Cluster, and Choosing Based on Store Requirements

When multiple Spring Session instances store sessions in Redis, Redis becomes a critical infrastructure component on the request processing path. If Redis stops serving requests, switches primary, experiences a network partition, or runs out of capacity, users may be unable to read or save sessions even while all Spring instances remain healthy. Therefore, choosing a Redis topology must be based on requirements for availability, capacity, throughput, recovery time, acceptable data loss, and how Spring Session uses keys and notifications.

Redis Sentinel and Redis Cluster address two different sets of needs. Sentinel monitors a single primary alongside its replicas and coordinates failover to increase availability for an unsharded Redis dataset. Redis Cluster partitions the keyspace into multiple slots across multiple primaries while also supporting replicas/failover for each shard. Cluster provides horizontal sharding; Sentinel does not provide sharding. Neither option automatically guarantees that every session write is durably persisted or that in-flight requests suffer zero disruption during failover.

In `SPRING_SESSION`, Spring Session's Redis repository uses Spring Data Redis to read and write sessions and related keys. The application must configure an appropriate connection factory, align namespaces and serializers across instances, test expiration events, and treat datastore errors as a distinct infrastructure failure. This lesson helps you choose Sentinel, Cluster, or a managed Redis service based on real operational requirements.

## 1. Distinguishing Sentinel and Cluster

| Criterion | Redis Sentinel | Redis Cluster |
|---|---|---|
| Primary goal | High availability for one Redis primary and its replicas | Keyspace sharding and per-shard high availability |
| Data distribution | One logical dataset on the primary; replicas copy data | Keys distributed into 16,384 hash slots across multiple primaries |
| Writes | Clients write to the current primary | Clients route commands to the primary owning the key's slot |
| Failover | Sentinel elects/selects a replica to promote to primary | A shard's replica can be promoted when the shard primary fails |
| Scaling write capacity | Mainly scaling up resources on one primary; replicas do not share write load | Add shards/primaries to increase capacity and distribute load |
| Multi-key operations | Supported across one Redis dataset within standard Redis rules | Keys in a multi-key command/script generally must share the same hash slot |
| Client | Must understand Sentinel to discover the new primary | Must understand cluster topology and handle `MOVED`/`ASK` redirects |
| Operational complexity | Lower than Cluster, though still requires quorum, replicas, and client reconnects | Higher due to slots, shards, topology, rebalancing, and cross-slot constraints |

Both Sentinel and Cluster can use replicas and failover, yet they are not interchangeable. You cannot enable Sentinel and expect data to automatically shard across multiple primaries. Nor should you configure Sentinel endpoints in a cluster client or vice versa.

## 2. How Does Redis Sentinel Work?

A Sentinel deployment typically includes:

- One Redis primary accepting write commands.
- One or more Redis replicas replicating data from the primary.
- Multiple Sentinel processes monitoring the primary/replicas, exchanging state, and coordinating failover.

The application connects to Sentinel nodes and asks for the current primary by logical name, such as `mymaster`. When the primary is deemed unavailable, Sentinel coordinates using quorum and majority to confirm failover, pick an eligible replica, and promote the new primary. Sentinel-aware clients detect the change and reconnect to the new primary.

```mermaid
flowchart TD
    App[Spring Session instances] --> Sentinel[Sentinel nodes]
    Sentinel --> Primary[Redis primary]
    Primary --> Replica1[Redis replica 1]
    Primary --> Replica2[Redis replica 2]
    Primary -. primary fails .-> Failover[Sentinel coordinates failover]
    Failover --> Replica1
    Replica1 --> NewPrimary[New primary]
    App -. rediscover master .-> Sentinel
    App --> NewPrimary
```

Sentinel does not sit in the forwarding path of every Redis command. It provides topology discovery and coordinates failover; the application then connects directly to the Redis primary/replicas according to client configuration.

### 2.1. Quorum and Sentinel Count

Sentinel needs enough processes to distinguish a real primary failure from a local connectivity glitch. A single Sentinel can mark a node as subjectively down (SDOWN); confirming objectively down (ODOWN) requires votes meeting the configured quorum. Executing a failover also depends on a majority of known Sentinels and leader election.

In production, at least three Sentinels are usually deployed across separate failure domains so a single host or zone cannot decide the entire system's fate. Quorum is not the replica count; it is the number of Sentinels that must agree on the down state. Setting quorum too low can trigger false failovers; setting it too high can prevent failover when some Sentinels lose connectivity.

### 2.2. Replicas and Risk of Losing the Most Recent Writes

Standard Redis replication is asynchronous. The primary can acknowledge a write before replicas receive and apply that command. If the primary fails right after acknowledging, the promoted replica may be missing some of the most recent writes.

For a session store, the consequences can include:

- A newly created session disappears after failover.
- A recently updated attribute reverts to its previous value.
- A recently deleted session reappears if the replica had not yet received the deletion.
- TTL or metadata on some keys differs from what the client just observed.

Do not treat Sentinel as synchronous write durability. `WAIT` or durability settings can improve certain replication acknowledgment properties, but they do not turn Redis replication into strictly durable transactions and must be evaluated against your topology and client. Sessions should be viewed as temporary authentication state; critical business data must live in a store with appropriate durability.

## 3. How Does Redis Cluster Work?

Redis Cluster divides the keyspace into 16,384 hash slots. Each key maps to a slot via CRC16; different primary nodes own different slot ranges. Each primary can have one or more replicas for failover.

Example of a three-primary cluster:

```mermaid
flowchart TB
    Client[Spring Data Redis / Lettuce cluster client]
    Client --> P1[Primary A: slots 0-5460]
    Client --> P2[Primary B: slots 5461-10922]
    Client --> P3[Primary C: slots 10923-16383]
    P1 --> R1[Replica A]
    P2 --> R2[Replica B]
    P3 --> R3[Replica C]
```

The slot ranges in the diagram only illustrate partitioning; actual allocation can differ. A cluster-aware client can receive `MOVED` redirects when a slot belongs to another node and `ASK` redirects during slot migration. Lettuce/Spring Data Redis manages topology and redirects according to client configuration.

### 3.1. Sharding and Failover

Cluster distributes keys across multiple primaries, allowing capacity and write throughput to scale by adding shards. When a primary becomes unavailable, an eligible replica can be elected as the new primary for that shard's slots.

Cluster failover does not mean the entire cluster serves all commands in every scenario. If a shard loses its primary and has no eligible replica, slots belonging to that shard can become unavailable. The cluster requires a majority of masters able to communicate to maintain consistent topology state under Redis Cluster rules.

In production, do not deploy a cluster with only one primary or omit replicas and expect high availability. A common layout is at least three primaries across suitable failure domains, each with a replica on another node/zone. Exact counts and placement depend on load, cloud topology, and SLAs.

### 3.2. Multi-Key Operations and Hash Slots

Redis Cluster requires keys in certain multi-key commands, transactions, or Lua scripts to reside in the same hash slot. Otherwise, the server returns a `CROSSSLOT` error. Redis supports hash tags: the substring inside `{...}` is hashed to compute the slot, allowing related keys to share a slot.

Example:

```text
cart:{user-42}:items
cart:{user-42}:metadata
```

These two keys share the hash tag `user-42`, so both map to the same slot. Hash tags are useful when designing your application's own keyspace. Do not modify Spring Session's internal key format yourself or force every session into one global hash tag without understanding the repository; doing so can concentrate all load onto a single shard and negate sharding benefits.

Spring Session may use multiple related keys for sessions, expiration, and indexes. Cluster compatibility depends on the Spring Session version, repository implementation, actual Redis operations, and key generation. Test your exact version against a real cluster, especially save, delete, expiration, principal index, and event subscription operations. Do not assume custom multi-key commands work on Cluster merely because single-key reads and writes succeed.

## 4. Configuring Spring Data Redis with Sentinel

Spring Session uses the `RedisConnectionFactory` provided by Spring Data Redis. With Lettuce, Sentinel can be configured in Java:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.RedisSentinelConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class RedisSentinelConnectionConfiguration {

    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisSentinelConfiguration sentinel =
                new RedisSentinelConfiguration()
                        .master("mymaster")
                        .sentinel("sentinel-1.internal", 26379)
                        .sentinel("sentinel-2.internal", 26379)
                        .sentinel("sentinel-3.internal", 26379);

        return new LettuceConnectionFactory(sentinel);
    }
}
```

The master name must match the Sentinel configuration. The Sentinel list should include multiple addresses reachable from every Spring instance. If Redis/Sentinel requires username, password, or TLS, configure credentials and SSL according to your Spring Data Redis/Lettuce version; never commit secrets to source control.

With Spring Boot, you can configure via properties instead of manually creating the factory. Common format in newer Boot versions:

```yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - sentinel-1.internal:26379
          - sentinel-2.internal:26379
          - sentinel-3.internal:26379
```

Configuration prefixes vary by Spring Boot version; older releases use `spring.redis.*`. Check the configuration metadata for your exact project version. Do not declare both Sentinel and Cluster properties expecting Spring Boot to combine the two topologies.

### 4.1. Enabling Spring Session on Sentinel

For Servlet applications, Redis HTTP session configuration uses the same `RedisConnectionFactory`:

```java
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "customer-portal:session",
        maxInactiveIntervalInSeconds = 1800)
public class SessionConfiguration {
}
```

For WebFlux, use the corresponding Redis WebSession configuration, such as `@EnableRedisWebSession`, with a supported reactive connection factory. Do not mix Servlet `HttpSession` repositories with WebFlux `WebSession` just by swapping connection factories.

All instances of the same application must use the same namespace, serializer, session timeout, and Sentinel master name. If one node connects to a different Redis instance or uses a different namespace, sessions may appear to vanish when the load balancer routes requests to that node.

## 5. Configuring Spring Data Redis with Cluster

With Lettuce, you can supply a list of seed nodes to `RedisClusterConfiguration`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class RedisClusterConnectionConfiguration {

    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisClusterConfiguration cluster =
                new RedisClusterConfiguration(List.of(
                        "redis-1.internal:6379",
                        "redis-2.internal:6379",
                        "redis-3.internal:6379"));

        return new LettuceConnectionFactory(cluster);
    }
}
```

Seed nodes only help the client discover the topology; they are not necessarily every node in the cluster. The client must be able to reach the node addresses advertised by the cluster. If a firewall or NAT prevents the client from reaching advertised addresses, the initial connection may succeed while commands for other slots fail.

With Spring Boot, a common configuration is:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-1.internal:6379
          - redis-2.internal:6379
          - redis-3.internal:6379
        max-redirects: 5
```

Check the prefix for your Spring Boot version. Configure appropriate passwords/ACLs and TLS across all nodes, not just seed nodes.

### 5.1. Integrating with Spring Session

Spring Session continues using the chosen Redis repository and namespace. The repository does not need to know whether the application has three or six primaries; the Spring Data Redis/Lettuce cluster client routes commands by key slot.

However, verify actual repository operations are cluster-compatible. Specifically test:

- Creating a session and writing multiple attributes.
- Reading the session on a subsequent request and from another instance.
- Updating or removing attributes.
- Invalidating a session.
- Key expiration and auxiliary key cleanup.
- Principal index if using an indexed repository.
- Keyspace notifications and `SessionExpiredEvent` if the application relies on events.

If a custom repository or custom Redis script runs multi-key operations, ensure related keys share a slot or redesign the operation. When encountering `CROSSSLOT`, do not handle it with infinite retries; fix key placement or command design.

## 6. Sentinel or Cluster for Spring Session?

The choice depends on the problem you need to solve:

### 6.1. Choose Sentinel When You Need HA for a Moderate Dataset

Sentinel fits when:

- Session volume and throughput fit comfortably on a single primary.
- The main requirement is automatic primary failure detection and failover.
- You want to keep the standard Redis keyspace model with minimal cross-slot constraints.
- The system does not yet need horizontal sharding.
- Operations prefers a simpler topology than Cluster.

Sentinel does not increase write capacity by splitting keys across multiple primaries. Replicas primarily serve failover and may serve some read workloads if eventual consistency is acceptable; avoid reading sessions from a lagging replica when read-after-write freshness is required right after saving.

### 6.2. Choose Cluster When You Need Sharding and Higher Capacity

Cluster fits when:

- Dataset size or throughput exceeds what one primary can reasonably handle.
- You need to distribute keyspace and write load across multiple primaries.
- Operations can manage slots, rebalancing, replicas, and cluster-aware clients.
- The repository and all custom commands have been tested against multi-key/slot constraints.
- You have monitoring for key distribution, hot slots, and per-shard failover.

Cluster carries higher operational cost and is not always faster for a small session workload. If you only need failover for a moderate dataset, Sentinel or managed Redis HA may be a better fit.

### 6.3. Managed Redis Services

Some cloud providers offer primary/replica endpoints, Sentinel-compatible endpoints, or Redis Cluster-compatible endpoints with provider-managed failover. When using a managed service, verify:

- Whether the endpoint speaks the Sentinel protocol or requires a provider-specific endpoint configuration.
- Whether a cluster endpoint advertises node addresses reachable from your application.
- How ACLs, TLS, subnets, security groups, and DNS failover operate.
- Whether keyspace notifications are permitted and enabled across all primaries.
- Whether the service imposes command, connection, Pub/Sub, or script restrictions.
- SLAs, backups, persistence, and data recovery mechanisms.

Do not assume an endpoint named "primary" implies the client must configure Sentinel; many managed services orchestrate failover via DNS or a dedicated proxy.

## 7. Comparison by Operational Requirements

| Requirement | Sentinel | Cluster |
|---|---|---|
| Automatic primary failover on failure | Yes, via Sentinel quorum/majority | Yes, via each shard's replicas |
| Partition capacity across primaries | No | Yes |
| Single unsharded keyspace model | Yes | No; keys are partitioned by slot |
| Multi-key complexity | Standard Redis multi-key semantics | Requires same-slot co-location for multi-key commands |
| Scaling write capacity | Mainly vertical scaling of primary | Add primaries/shards and rebalance slots |
| Client topology awareness | Sentinel-aware | Cluster-aware |
| Replica lag risk | Yes | Yes, per shard |
| Event/notification operation | Follows active primary and listener | Must account for keys across all primaries and version behavior |
| Fit for small/medium session stores | Usually suitable | Often overly complex if sharding is unneeded |
| Fit for very large session stores | Bounded by one primary | Scales horizontally |

Do not choose Cluster solely because your application runs many Spring instances. Many Spring instances can share a single Redis Sentinel primary; application node count and Redis shard count are independent decisions.

## 8. How Does Failover Affect Requests and Sessions?

When a primary fails, there may be a window where clients cannot read or write. With Sentinel, clients must discover the new primary and reconnect. With Cluster, clients must refresh topology and handle redirects or shard errors during failover.

During the transition:

- `findById` may time out or raise connection errors.
- `save` may fail before reaching the new primary.
- Clients may time out after Redis already received the command, leaving commit status ambiguous from the application's perspective.
- Some of the most recent writes may be lost due to asynchronous replication.
- Subsequent requests may see stale session data or miss a newly created session.

Never convert Redis connection errors into `Mono.empty()`, `null`, or "session does not exist." That is an infrastructure error and must be distinguished from a genuinely expired session. Turning an outage into an anonymous session can cause mass logouts and hide Redis failures.

### 8.1. Bounded Retries and Idempotency

For session reads, bounded retries with backoff can be appropriate for transient connection errors. Do not retry authentication, ACL, serialization, or misconfiguration errors.

For write operations, a timeout does not tell you whether the command committed. Retrying might rewrite the same data or repeat side effects if the application couples session saving with other business actions. You should:

- Use bounded retries, backoff, and jitter where appropriate.
- Classify transient errors instead of catching every exception.
- Design critical business logic with idempotency keys/transactions in the primary store.
- Re-read state after failover when outcome verification is required.
- Avoid infinite retries or triggering retry storms from every instance at once.

### 8.2. Sessions Are Not Durable Business Data

A Redis session store can lose recent writes during failover or eviction. Never store orders, balances, payment transactions, or sole approval states inside the session. Sessions should hold authentication state and short-lived references; authoritative data belongs in a business database with proper durability and transactions.

## 9. Expiration Events and Keyspace Notifications

Spring Session Redis can use Redis keyspace notifications to detect key expiration/deletion and emit application events such as `SessionExpiredEvent` or `SessionDeletedEvent`, depending on the repository and version. Redis Sentinel does not emit Spring events itself; it only manages topology. Redis Cluster likewise does not automatically ensure an application listener receives all events from every shard.

A common notification setting for Spring Session Redis is `notify-keyspace-events Egx`, covering generic and expired keyevent notifications. Exact values should match the Spring Session documentation for your version and the events your repository expects.

With managed Redis where applications cannot run `CONFIG SET`, Spring Session can be configured not to attempt modifying Redis server configuration, such as using `ConfigureRedisAction.NO_OP`. In that case, administrators must enable keyspace notifications on the managed service; `NO_OP` does not enable notifications on its own.

### 9.1. Sentinel and Notifications

When Sentinel fails over, the listener must track the new Redis primary and reconnect according to Sentinel configuration. If subscriptions remain tied to the old node or the listener container fails to recover, sessions may still expire via TTL while the application receives no expiration events.

Test after failover:

1. Create a session with a short timeout.
2. Verify expiration events arrive before failover.
3. Trigger failover in the test environment.
4. Create a new session and wait for it to expire.
5. Verify the listener connected to the new primary and events are processed per implementation.

### 9.2. Cluster and Notifications

Keyspace notifications in Cluster must be evaluated per node holding keys. Keys are spread across multiple primaries; a subscriber connected to only one node may miss local events from other nodes depending on how Redis and the listener are implemented. Check whether your Spring Session/Spring Data Redis version supports cluster-wide event subscriptions and configure the listener accordingly.

Do not rely on expiration events as the sole mechanism to revoke permissions. Pub/Sub notifications can be missed when a subscriber restarts or during failover. Requests must still validate active sessions; cleanup/reconciliation jobs may be needed for auxiliary data.

## 10. Namespace, Serializer, and All Application Instances

Whether using Sentinel or Cluster, all instances of the same application must agree on:

- `redisNamespace`/key prefix.
- Serializer for session attributes.
- Stored attribute names and structures.
- Session timeout and renewal policy.
- Principal index configuration if used.
- Required Redis ACLs, TLS, and credentials.
- Spring Session/Spring Data Redis versions during rolling deployments.

If one instance uses a different serializer, sessions written by node A may be unreadable by node B. If namespaces differ, node B will not find the session. If a node configures a different Redis database or cluster seed, requests may hit a completely different store despite sharing the same cookie.

Do not change namespace, serializer, and topology simultaneously without a migration plan. Serializer changes may require dual-read or waiting for old sessions to expire; topology changes require verifying key placement and notifications.

## 11. Connection Pool, Timeouts, and Topology Refresh

Failover only helps if the application can reconnect quickly and safely. Configure:

- A connection pool sized for actual concurrency without exceeding server limits.
- Connect timeouts and command timeouts matched to network latency.
- Lettuce topology refresh/cluster refresh as supported by your version when using Cluster.
- DNS/network routes to every advertised node.
- Consistent TLS and ACLs across primary, replicas, Sentinels, or all cluster nodes.
- Shutdown/reconnect behavior so stale connections are replaced after failover.

Do not set timeouts so short that normal requests fail under minor network jitter; nor set them so long that threads/requests hang indefinitely during an outage. Measure p95/p99 latency, pool wait time, and reconnect duration to tune them.

With Cluster, `max-redirects` caps how many redirects a client follows. If too low, topology migrations can fail requests; if too high, routing loops persist longer. Do not raise it arbitrarily to mask a broken cluster topology.

## 12. Capacity, Eviction, and Persistence

A session store usually holds many small keys, yet can grow rapidly with concurrent users, attribute sizes, and timeouts. Sentinel does not partition capacity; Cluster splits the keyspace, yet still requires per-shard capacity planning.

Monitor:

- Memory used, fragmentation, and headroom.
- Session count, expired key counts, and average attribute size.
- Evicted keys and expired keys.
- Replication lag, failover count, and link status.
- CPU, command latency, and connection counts per node.
- Cluster slot distribution and hot keys/hot slots.

Choose an eviction policy intentionally. If Redis evicts active session keys under memory pressure, users can be logged out unexpectedly. `noeviction` avoids silently dropping keys, yet causes writes to fail once memory is full; applications must alert and handle capacity before hitting the limit. No single policy fits every service; session stores should maintain memory headroom and enforce payload limits.

Redis RDB/AOF and replication affect recovery after restarts or failovers. Sessions are typically transient data where users can re-authenticate if lost; if longer session survival is required, define explicit durability and backup policies. Never trade away primary business database availability to over-engineer a session cache.

## 13. Securing Redis Connections

The Redis session store holds session attributes and may contain `SecurityContext`, principals, CSRF state, or other authentication data. Secure both connections and access rights:

- Allow only application nodes and authorized operators network access to Redis.
- Use ACL username/password with least privilege; separate application and admin credentials.
- Use TLS over untrusted networks or whenever required by platform standards.
- Never expose Redis/Sentinel/Cluster ports to the public Internet.
- Never log passwords, cookies, session IDs, or serialized values.
- Separate environments and namespaces; never share staging and production credentials.
- Manage secrets via a secret manager or secure deployment mechanism.

In Cluster, apply ACLs/TLS to every node a client may be redirected to. Securing only seed nodes while leaving other nodes unreachable or missing matching credentials causes hard-to-diagnose failures.

## 14. Testing Sentinel Failover

Tests should simulate primary failure in an environment isolated from production:

1. Start a primary, at least one replica, and enough Sentinel nodes matching test config.
2. Start at least two Spring Session instances with the same namespace/serializer.
3. Log in and create a session through instance A.
4. Read the session through instance B to confirm the shared store works.
5. Stop/block the primary in the test and wait for Sentinel failover.
6. Verify Lettuce/Spring Data Redis discovers the new primary and reconnects.
7. Create, read, update, and delete sessions after failover.
8. Verify requests during the failover window receive appropriate errors rather than silently being treated as empty sessions.
9. Verify keyspace notifications and expiration events after the listener reconnects.
10. Observe which sessions were lost or reverted due to replication lag.

Do not merely test `PING` against the new Redis primary. Test real repository operations and cookies across two instances.

## 15. Testing Redis Cluster

Integration tests should run a cluster with multiple primaries and replicas if testing real failover:

1. Verify cluster state and complete slot coverage.
2. Start two Spring Session instances pointing at the same cluster seed nodes.
3. Create multiple sessions with varying IDs so data spreads across slots.
4. Read sessions from the other application node and confirm uniform namespace/serializer behavior.
5. Perform attribute sets/removals, invalidation, and expiration.
6. Verify custom multi-key commands/scripts do not trigger `CROSSSLOT`.
7. Perform slot migration/rebalancing in test and observe `MOVED`/`ASK` redirects.
8. Shut down a primary, verify its replica is promoted, and verify the client refreshes topology.
9. Verify listeners receive expiration events from shards according to implementation behavior.
10. Verify unavailable slot/node errors are classified as datastore errors.

Single-node tests or mocked connection factories do not prove Cluster compatibility. Use the exact Spring Session, Spring Data Redis, Lettuce, and Redis Cluster versions targeted for production.

## 16. Choosing by Scenario

| Scenario | Reasonable Starting Choice | Rationale and Conditions |
|---|---|---|
| Medium app needing automatic primary failover | Sentinel or equivalent managed HA | No sharding required; preserves simple keyspace model |
| Large session store exceeding one primary's throughput/memory | Redis Cluster | Distributes keys and load across primaries; must test repository and multi-key behavior |
| Managed Redis service with provider failover endpoint | Topology per provider contract | Do not assume Sentinel/Cluster purely from endpoint naming |
| Sessions as transient cache, re-login acceptable on failure | Sentinel/Cluster sized for capacity and SLA | Optimize for availability/cost; primary DB handles durability |
| Custom Lua scripts or heavy multi-key operations | Sentinel is simpler unless slot-designed | Cluster requires same-slot keys; must design hash tags and test |
| Need read scaling via replicas | Evaluate dedicated read routing | Session read-after-write can go stale if reading from lagging replicas |
| Operations lacks Cluster experience yet | Sentinel/managed service | Avoid slot/rebalancing overhead until genuinely needed |

Do not decide on Cluster solely from the number of application instances. Measure session count, write rate, payload size, Redis memory/CPU, latency, and growth projections. If one primary has ample headroom, sharding adds operational complexity without improving user experience.

## 17. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Sentinel client cannot find primary | Wrong master name, insufficient Sentinel quorum, or unreachable network | Check master name, quorum, Sentinel addresses, and ACLs/network |
| Failover occurs, yet app keeps hitting old primary | Client did not refresh topology or connections failed to reconnect | Check Lettuce/Spring Data Redis versions, reconnect settings, and Sentinel config |
| Newly written session vanishes after failover | Replica missed the latest write before primary failed | Evaluate replication lag/durability; never use sessions as business source of truth |
| Cluster returns repeated `MOVED`/`ASK` | Non-cluster-aware client, stale topology, or unreachable node address | Use a cluster connection factory and open networking to all advertised nodes |
| `CROSSSLOT` | Multi-key command/script touches different slots | Design key co-location/hash tags for app-managed keys or redesign operations |
| Cluster state missing slots | Incomplete rebalance/failover or dead node | Restore slot coverage and inspect cluster health |
| Only certain sessions fail to read | Mismatched namespace, key distribution, serializer, or failing node | Check key slot, namespace, serializer, and per-shard errors |
| Expiration events missing after failover | Listener failed to reconnect or notifications disabled on new node | Inspect listener container and `notify-keyspace-events` |
| Cluster misses some expiration events | Listener does not subscribe to all primaries or version-specific behavior | Verify cluster event subscription and test across shards |
| Redis write timeout treated as new session | Exception swallowed into empty/null | Keep datastore errors distinct from missing/expired sessions |
| Mass user logouts when Redis fills up | Active sessions evicted or saves failing | Monitor memory/evictions, leave headroom, and set intentional eviction policy |
| Seed nodes connect, yet commands fail | Cluster advertises node addresses unreachable by the app | Fix announce addresses, DNS, NAT, firewalls, and TLS/ACL across all nodes |

## 18. Production Deployment Checklist

Before choosing and deploying a Redis topology for Spring Session:

1. Measure session count, write rate, payload size, TTL, peak concurrency, and memory growth.
2. Define RTO/RPO targets, acceptable disruption, and acceptable session loss.
3. Choose Sentinel for HA on a single dataset; choose Cluster when horizontal sharding is truly needed.
4. Verify managed service topology/endpoints against provider documentation.
5. Configure the exact `RedisConnectionFactory` type for Sentinel or Cluster; never mix both topologies.
6. Ensure all application nodes can reach Sentinel/primary or all advertised Cluster nodes.
7. Align namespaces, serializers, timeouts, ACLs, and TLS across every instance.
8. Verify keyspace notifications and listeners if the application depends on session lifecycle events.
9. Test session create/read/update/delete/expire on the exact production topology and versions.
10. Test failover, reconnect, replication lag, `MOVED`/`ASK`, `CROSSSLOT`, and offline nodes.
11. Configure timeouts, pooling, topology refresh, bounded retries, and observability.
12. Monitor memory, evictions, replication lag, slot coverage, failovers, latency, and repository errors.
13. Keep critical business data in a transactional/durable database; use sessions strictly for transient state and references.

Sentinel fits when you need failover for an unsharded Redis dataset; Cluster fits when you need to partition the keyspace and scale capacity across multiple primaries. With Spring Session, choosing is not just about connectivity: verify key layout, multi-key constraints, TTLs, expiration notifications, serializers, and repository behavior during failover. When topology, clients, and all Spring instances are configured consistently, Redis provides a reliable shared session store; failover errors must still be handled as infrastructure failures without compromising business data integrity.
