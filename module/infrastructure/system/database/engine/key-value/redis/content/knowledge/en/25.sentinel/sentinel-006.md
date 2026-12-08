# Client-Side Primary Discovery in Redis Sentinel

## 1. Why Should Applications Never Hardcode the Primary Address?

A Java learning platform uses Redis for lesson caches, String/Hash counters, ranking Sorted Sets, Streams, and short-lived access states. The application sends writes to the **primary** and may read from **replicas** when delayed data is acceptable. When the primary fails, Sentinel can coordinate promoting an eligible replica to become the new primary.

If an application hardcodes configuration:

```properties
redis.host=10.0.1.10
redis.port=6379
```

then after failover, `10.0.1.10:6379` may be a stopped machine or a node demoted to a replica. Common errors are timeouts, `READONLY` on writes, or the application continuing to read an unsuitable copy. Having Redis replicas and Sentinel running normally **does not automatically fix** Java connections still pointing to the old address.

Redis Sentinel provides a **primary discovery** mechanism: the client knows the logical name of a primary group, queries an available Sentinel to obtain the Redis primary endpoint currently recognized by Sentinel, and connects **directly to the Redis data node** to run GET/SET/HSET/XADD...

```text
                    Bootstrap / lookup                       Data traffic
Java application --------------------------> Sentinel :26379
       |                        "mymaster"       |
       |<-------- ["10.0.1.20","6379"] ----------|
       |                                          |
       +------------------------------------------+--------> Redis primary :6379
                                                          GET / SET / HSET

After failover:
Sentinel can report the new primary address.
The Java client must rediscover, drop/replace stale connections, and retry under control.
```

**This lesson follows the topic "Client-side primary discovery" in the Sentinel chapter** of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The overall goal of the module is to understand Redis String, Hash, Set, Sorted Set, Streams, TTL, and persistence; apply key design, caching, transactions, replication, clustering, Java clients, and performance diagnostics. There are no special extra notes for this lesson.

### After this lesson, you will be able to

1. Distinguish **Sentinel endpoints**, **primary group name (master name)**, and **Redis data endpoints**.
2. Use `SENTINEL get-master-addr-by-name`, `SENTINEL master`, `SENTINEL replicas`, and `SENTINEL sentinels` to read topology.
3. Design bootstrap across **multiple Sentinels** instead of hardcoding one Redis primary.
4. Describe connection lifecycle, new primary discovery, reconnects, and handling `READONLY`/timeouts after failover.
5. Understand what Sentinel **can** guarantee and what it still does not guarantee: lost writes, consistency, split-brain, timeouts, and idempotency.
6. Integrate Java Lettuce or Jedis with a Sentinel-aware client instead of picking a primary via `PING`.
7. Check ACL/TLS configuration, networking, hostnames/NAT, Sentinel quorum, and availability of at least one coordination endpoint.
8. Design tests and dashboards observing primary switch timing, downtime, retries, duplicate effects, and replica lag.

## 2. Primary, Replica, and Sentinel Have Distinct Responsibilities

| Component | Main job | Common default port |
|---|---|---|
| Redis primary | Receives writes, holds dataset, sends replication stream | 6379 |
| Redis replica | Replicates dataset asynchronously, can serve reads | 6379 on another host |
| Sentinel process | Monitors Redis, participates in failure detection/failover, answers topology queries for clients | 26379 |
| Java Sentinel-aware client | Queries Sentinel, selects active primary, creates data connections | From client to both 26379 and 6379 |

Ports 6379 and 26379 are merely **default/common values**. Any node can use different ports. When running a lab on one machine, choose non-colliding ports.

### 2.1. Sentinel is not a proxy forwarding every command

An architectural error:

```text
Java -> Sentinel :26379 -> SET key value    // WRONG role
```

Sentinel is not a Redis data proxy for all GET/SET commands. It returns topology metadata and coordinates failover. After receiving the primary endpoint, the client connects **to the Redis primary** for data operations.

The right path:

```text
Java --SENTINEL get-master-addr-by-name--> Sentinel
Java <------ primary host/port ------------ Sentinel
Java ----------------- SET ---------------> Redis primary
```

Some Sentinel-aware client libraries hide these steps behind their API; underneath, the boundary between control plane and data plane still remains.

### 2.2. Sentinel does not replace Redis Cluster

- **Sentinel** coordinates failover for one or more **Redis primary–replica groups**, without splitting the keyspace into hash slots.
- **Redis Cluster** distributes data across multiple primaries by slot and has its own failover/topology mechanism.
- **Replication** transfers primary changes to replicas, usually asynchronously.

Do not put a Redis Cluster behind Sentinel just to look up a primary under one shared name. With Cluster, use a **cluster-aware client** that understands `MOVED`, `ASK`, slot maps, and topology, rather than using `get-master-addr-by-name` as a single primary lookup for the entire keyspace.

## 3. Logical Name of the Primary: What Does "mymaster" Mean?

In Sentinel config, an administrator can declare:

```conf
sentinel monitor mymaster 10.0.1.10 6379 2
```

Parts:

| Part | Meaning |
|---|---|
| `sentinel monitor` | Monitor a primary–replica group |
| `mymaster` | **Logical name** of the group, chosen by admins |
| `10.0.1.10` | IP/hostname of the initial primary monitored by Sentinel |
| `6379` | Initial primary port |
| `2` | **Quorum** to agree the primary is objectively down |

Other example names: `redis-learning-cache` or `redis-user-session`. Applications must use the **exact name** known by Sentinels in that group.

**The primary group name is not:**

- A Redis key, prefix, or logical database index.
- A DNS hostname that automatically resolves to the primary.
- A fixed IP.
- The address of Sentinel itself.
- A list of replica addresses.

Crucially, when the primary is replaced after failover, the **group name stays the same**, while the returned endpoint can change:

```text
mymaster at T0 -> 10.0.1.10:6379
mymaster at T1 -> 10.0.1.20:6379
```

The Java service keeps `masterName=mymaster`, yet requires a client that refreshes the endpoint.

### 3.1. One Sentinel can track multiple groups

```conf
sentinel monitor learning-cache 10.0.1.10 6379 2
sentinel monitor session-store 10.0.2.10 6379 2
```

Sentinel can manage multiple groups; `SENTINEL get-master-addr-by-name learning-cache` and `... session-store` are two separate queries. Clients must never pick an arbitrary group just because it looks `up`.

### 3.2. Names must match across Sentinels

In an HA deployment, Sentinels managing the same group need consistent configuration and discovery info. If one Sentinel configures `cache-primary` and another names the same group `redis-main`, a Java client using one `masterName` can get "no such master" when switching Sentinel endpoints.

During deployment, test `get-master-addr-by-name` from **every Sentinel bootstrap endpoint**, not just one.

## 4. Core Command: SENTINEL get-master-addr-by-name

Syntax on the **Sentinel process**:

```text
SENTINEL get-master-addr-by-name <master-name>
```

Lab example:

```bash
redis-cli -h 127.0.0.1 -p 26379 SENTINEL get-master-addr-by-name mymaster
```

RESP array response with **two elements**:

```text
1) "127.0.0.1"
2) "16379"
```

Meaning: at response time, Sentinel identifies the primary of group `mymaster` at `127.0.0.1:16379`.

### 4.1. The reply is an address, not a health guarantee

That output **does not prove**:

- The primary is currently reachable from the Java host.
- The primary already had all prior writes applied by replicas.
- Every Sentinel has converged on the same result.
- The endpoint will not change immediately after the response.
- That port has ACL/TLS credentials matching the application.

Example of a race:

```text
T1 Client queries Sentinel -> primary A
T2 Sentinel starts/completes failover -> primary B
T3 Client tries SET on A -> timeout or READONLY
T4 Client must re-query Sentinel and connect to B
```

This is a normal **topology race** in distributed systems. Thus discovery must pair with **reconnect/refresh on errors**, rather than calling once at startup and keeping that host forever.

### 4.2. Handling nil, errors, or unreachable addresses

The client must handle each case distinctly:

1. **Group name not found:** wrong `masterName` or Sentinel does not know the group; never fall back to a random Redis instance.
2. **Sentinel unreachable:** try other bootstrap Sentinels with timeout/backoff.
3. **Sentinel returns invalid host/port:** alert on config/discovery; do not guess an endpoint.
4. **Endpoint received but data-node connection fails:** refresh topology, check role and networking/TLS/ACL.
5. **Old endpoint became a replica:** avoid continuing writes; handle `READONLY` per client policy.

Specific null/nil replies or Redis errors depend on situation, protocol, and client library. Never parse the reply array assuming two elements are always present.

### 4.3. Do not use PING to identify the primary

`PING` can return `PONG` from both primaries and replicas. That only reflects whether a Redis process answers, not its role:

```text
PING primary -> PONG
PING replica -> PONG
```

If you need to confirm role on a data endpoint in a runbook, run:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO replication
```

Note: `ROLE` is also a point-in-time snapshot. A Redis node returning `master` can still switch roles before the subsequent SET. Clients must handle errors and failover rather than building absolute guarantees from one check.

## 5. Why Configure Multiple Sentinel Bootstrap Endpoints?

When an application knows only:

```properties
sentinel.host=10.0.0.11
sentinel.port=26379
```

losing the Sentinel at `10.0.0.11` **breaks primary discovery**, even while the Redis data plane and other Sentinels remain healthy. This is a single point of failure in **client configuration**.

A better configuration:

```properties
redis.sentinel.master=mymaster
redis.sentinel.nodes=10.0.0.11:26379,10.0.0.12:26379,10.0.0.13:26379
```

These addresses are examples only; in production use real topology addresses. Clients should try reachable Sentinels sequentially or concurrently under control, avoiding tying everything to the first endpoint.

### 5.1. Multiple Sentinels do not mean multiple Redis primaries

```text
Sentinel S1 ─┐
Sentinel S2 ─┼── monitors group "mymaster" ── Redis primary P
Sentinel S3 ─┘                               ├── Replica R1
                                             └── Replica R2
```

Three Sentinels increase monitoring/coordination and discovery resilience, yet there is still **one elected primary** for that group. Clients must not round-robin writes across Redis replicas merely because multiple Sentinels exist.

### 5.2. Why are three Sentinels across distinct failure domains common?

Sentinel requires **quorum** to confirm objective down and an **authorized majority of Sentinels** to elect a failover leader under its algorithm. With three Sentinels across three independent machines/failure zones, the system can tolerate losing one Sentinel and still retain two communicating Sentinels.

Example with quorum=2:

| Sentinels communicating | Can proceed with failover? |
|---|---|
| S1, S2, S3 | Yes if other conditions are met |
| S1, S2 | May have 2/3 majority and quorum 2 |
| Only S1 | Lacks quorum/majority to fail over alone |

**Do not think three Sentinel processes on one VM equal three failure domains of HA.** If that VM dies, all three die together. A local lab can run like that to learn the API, yet it does not model production availability.

### 5.3. Does a client only need to reach one Sentinel for discovery?

For a **single discovery query**, a client can fetch an endpoint from **one Sentinel holding valid info**. Yet **automatic failover authority** is governed by Sentinel quorum/majority in the coordination cluster.

These are two separate dimensions:

- **Client reachability:** at least one Sentinel responds.
- **Failover authority:** sufficient quorum + majority for Sentinels to agree and elect a leader.

A client can query a responding Sentinel while the Sentinel cluster lacks majority to fail over. Do not treat a successful `get-master-addr-by-name` call as proof that Sentinel HA is fully intact.

## 6. Useful SENTINEL Commands to Inspect Discovery

Execute **on the Sentinel port**, e.g., `-p 26379`, not the Redis primary `-p 16379`:

```bash
redis-cli -p 26379 SENTINEL masters
redis-cli -p 26379 SENTINEL master mymaster
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

| Command | Returned data | When to use |
|---|---|---|
| `SENTINEL masters` | Info on primary groups monitored by Sentinel | Detect wrong group names or missing configs |
| `SENTINEL master mymaster` | Detailed primary group record, flags, address, epoch... | Inspect Sentinel's view |
| `SENTINEL get-master-addr-by-name mymaster` | Current primary host/port endpoint known | Client discovery |
| `SENTINEL replicas mymaster` | Known replicas and related state | Investigate failover candidates/replica health |
| `SENTINEL sentinels mymaster` | Peer Sentinels known for the group | Verify peer discovery |
| `SENTINEL ckquorum mymaster` | Check ability to reach quorum/majority per Sentinel info | Diagnose failover capability |

`master` or `replicas` info may be returned as RESP arrays or field–value maps depending on Redis/protocol/client. **Do not write custom Java parsers relying on element positions** when your library already provides Sentinel topology abstractions.

### 6.1. Compare results across every Sentinel

With three Sentinels:

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
```

If results differ briefly right during failover, that can be Sentinel convergence time. If discrepancies **persist**, check:

- Do all Sentinels actually watch the same master name?
- Is the network between Sentinels partitioned?
- Are quorum/peer discovery working properly?
- Is any Sentinel running a stale config/state?
- Are advertised endpoints reachable from all zones?

Do not let the client implement "pick the most common address out of 3 results and force primary" without understanding failover epochs and Sentinel mechanics: inventing a custom election algorithm in client code is dangerous.

### 6.2. The returned address changes while the master name stays fixed

```text
T0:
  get-master-addr-by-name mymaster -> [10.0.1.10,6379]

T1: primary 10.0.1.10 fails; Sentinel failover

T2:
  get-master-addr-by-name mymaster -> [10.0.1.20,6379]
```

Clients should hold **one logical target** and update data connections for that target. Manually changing hardcoded hosts across every service increases recovery time and risks leaving an instance pointing to the wrong node.

## 7. Discover Once, or Rediscover Continuously?

Applications must handle a **continuous lifecycle**, not a single DNS lookup at startup.

```mermaid
flowchart TD
    A["Application start"] --> B["Connect to bootstrap Sentinel"]
    B --> C{"Any Sentinel reachable?"}
    C -- No --> D["Backoff + try another Sentinel"]
    D --> B
    C -- Yes --> E["GET-MASTER-ADDR-BY-NAME mymaster"]
    E --> F{"Valid endpoint?"}
    F -- No --> D
    F -- Yes --> G["Connect to indicated data node"]
    G --> H{"Connection/auth/role valid?"}
    H -- No --> I["Close/evict stale connection"]
    I --> D
    H -- Yes --> J["Serve GET/SET per policy"]
    J --> K{"READONLY, disconnect, timeout, failover event?"}
    K -- Yes --> I
    K -- No --> J
```

### 7.1. When should the client refresh topology?

- At startup or when no valid data connection exists.
- When the primary connection disconnects or handshake/auth fails.
- When a write returns `READONLY` because the endpoint became a replica.
- When the client receives Sentinel `+switch-master`, if the library listens for it.
- When the library detects the old primary is unreachable/role changed.
- When periodic checks show cached topology is too old per application policy.

**A `+switch-master` event is a useful signal, not the sole condition** to refresh. If the Sentinel listener disconnected right when the event fired, the client will miss it; active failure detection is also required.

### 7.2. Refreshing must not assume the prior command never ran

Redis may have executed `INCR` or `XADD` before the client lost connection without receiving the reply. After refreshing, retrying that command can create **duplicate side effects**.

```text
T1  Java sends HINCRBY score:42 1 to primary A
T2  A increments successfully
T3  Network returning reply breaks
T4  Sentinel failover / client switches to primary B
T5  Java auto-retries HINCRBY score:42 1

=> Can increment twice or leave unexpected state.
```

Use a **request ID, idempotency ledger, unique constraint, or transactional source** if an event must be processed once per business semantics. Redis Sentinel does not deduplicate on behalf of the application.

### 7.3. The old endpoint may still answer PING and GET

After failover, the old Redis primary can be reconfigured as a replica and still answer `PING PONG` or `GET`. Thus a "TCP open" health check is insufficient for choosing where to send writes.

If a client is not Sentinel-aware, it must at minimum:

1. Discover the address via Sentinel.
2. Verify role and manage connection lifecycle.
3. Catch `READONLY`/disconnects.
4. Refresh from Sentinel and retry per retry policy.

In production, **prefer a maintained, tested Sentinel-aware client** rather than writing all this logic from scratch.

## 8. What Does Failover Change in the Client's Path?

Suppose initial topology:

```text
Sentinel S1/S2/S3  --> mymaster = A:6379
Redis A            --> primary
Redis B            --> replica of A
Redis C            --> replica of A
Java client        --> data connection to A
```

When A stops responding, Sentinel processes detect subjective down then objective down, satisfy quorum/majority, select an eligible replica, and promote it to primary. B is selected in this example:

```text
Before failure:                  After successful failover:
   Java -> A (primary)              Java -> B (new primary)
           |                                 |
           +---> B (replica)                 +---> C (replica)
           +---> C (replica)

Sentinel "mymaster": A:6379  -> B:6379
```

### 8.1. Transition time windows

| Phase | Sentinel view | Application behavior |
|---|---|---|
| Steady before failure | Primary A | Connected to A, writes succeed |
| A stops responding | One/some Sentinels suspect A failed | Timeouts, network errors; no unilateral promotion |
| Sentinels agree A down | Selecting new primary | Discovery may not yet return a usable endpoint |
| B is promoted | Topology reconfiguring | Some clients still hold connections to A |
| Sentinels converge on B | `get-master-addr-by-name` returns B | Clients refresh, connect to B |
| B serves stably | Primary B | Clients recover, verify data and retry policy |

**No single instant** guarantees every Sentinel, replica, and Java service observes the new topology simultaneously. Control-plane convergence and data replication have finite latency depending on load/network.

### 8.2. +switch-master is a notification, not an event log

Sentinel publishes events such as `+switch-master` via its own Pub/Sub mechanism; this can **prompt an immediate refresh**. Conceptual payload example:

```text
mymaster 10.0.1.10 6379 10.0.1.20 6379
```

In order:

1. Primary group name.
2. Old primary host.
3. Old primary port.
4. New primary host.
5. New primary port.

Operationally, a listener can `SUBSCRIBE +switch-master` **on Sentinel**, yet it has no replay history if the client goes offline. In Java, **do not merely swap the address inside a callback without re-validating connections**: let a Sentinel-aware client manage topology, stale connections, and error responses.

### 8.3. What happens to in-flight commands?

There is no guarantee every command in-flight during failover will finish on B. A connection to A may:

- time out before the command arrives;
- send the command, yet remain unprocessed;
- have the command processed by A, yet lose the reply;
- succeed on A without the change replicating to B in time.

Therefore, after failover, clients cannot assume "retrying is safe." A read-only `GET` can usually be retried when the system accepts that level of freshness; an `INCR`, `HINCRBY`, `XADD`, or side-effecting transaction needs **idempotency and reconciliation**.

### 8.4. Sentinel cannot fix every split-brain instantly

A network partition can allow old primary A and new primary B to coexist from different perspectives temporarily. Sentinel does not turn Redis into a conflict-free multi-primary store. Critical systems must:

- have clients pick the right primary per converged topology;
- restrict critical transactions during network partitions;
- avoid old routers/proxies continuing to forward writes to A;
- consider write guards such as `min-replicas-to-write` to narrow risk;
- reconcile data/side effects against an authoritative source.

## 9. Three Connection Types Java Must Distinguish

A Sentinel-backed system typically involves:

```text
1) Sentinel discovery connection
      Java -> sentinel-A/B/C:26379
      SENTINEL get-master-addr-by-name, topology events

2) Redis primary data connection
      Java -> current-primary:6379
      GET / SET / HSET / XADD / EVAL

3) Optional Redis replica data connection
      Java -> replica:6379
      Read traffic only when application accepts stale data
```

### 9.1. Difference between Sentinel URI and Redis URI

Client libraries may support dedicated URI/syntax for Sentinel. For example, a **logical connection** to `mymaster` using a bootstrap Sentinel list differs from a direct connection `redis://10.0.1.10:6379`.

Initial endpoint declaration syntax alone is not enough; verify whether the Java library supports:

- locating the new primary after failover;
- closing/reconnecting stale sockets;
- failing discovery over to another Sentinel;
- managing authentication to both **Sentinels** and **Redis data nodes**;
- validating TLS certificates and advertised hostnames;
- read-preference policies if reading replicas;
- timeouts/retries, topology refresh, and callback threads.

**Never equate "a Redis client can connect to the Sentinel port" with "the Redis client manages Sentinel failover."** Those are two different capabilities.

### 9.2. Sentinel and primary may require separate credentials

Example:

```text
Sentinel control-plane:
   host=sentinel-1.internal
   port=26379
   user=app-discovery
   auth=sentinel-credentials

Redis data-plane:
   host=current-primary.internal
   port=6379
   user=app-redis-data
   auth=redis-credentials
```

These are **illustrative values**; never put real secrets into docs/commands.

Java libraries need both credential sets when ACL/TLS is required. Passing only the Redis password to Sentinel (or vice versa) can trigger `NOAUTH`, `WRONGPASS`, or data-node connection failures after receiving host/port.

### 9.3. Sentinel ACL is not permission to write Redis data keys

The Sentinel service returns topology via `SENTINEL ...` commands. An account permitted to read topology does not prove it can `SET` on the primary. Conversely, a Redis account allowed GET/SET does not automatically have Sentinel admin rights.

**Least-privilege principle:** applications typically only need topology discovery and business data commands; they do not need rights to run `SENTINEL FAILOVER`, `SENTINEL RESET`, `CONFIG SET`, or alter monitor config.

## 10. Java Lettuce: Connecting by Logical Master Name

Lettuce provides Sentinel support. In Lettuce versions featuring `RedisURI.Builder.sentinel(...)`, an application can declare the group name and endpoint list **once**, letting the library actively manage connections instead of hardcoding a primary IP.

### 10.1. Minimal Java example without passwords in a lab

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

public final class LettuceSentinelDiscoveryDemo {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .sentinel("127.0.0.1", 26379, "mymaster")
                .withSentinel("127.0.0.1", 26380)
                .withSentinel("127.0.0.1", 26381)
                .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            // Client uses logical master mymaster to locate Redis data node.
            String reply = connection.sync().set(
                    "lab:sentinel:course:42", "published");
            System.out.println("SET reply = " + reply);

            String value = connection.sync().get(
                    "lab:sentinel:course:42");
            System.out.println("Current value = " + value);
        } finally {
            client.shutdown();
        }
    }
}
```

**Prerequisites:** The lab must run a Redis primary/replicas and three Sentinels on the right ports monitoring group `mymaster`. Methods/signatures above reflect Lettuce versions supporting the Sentinel builder; verify your exact dependency and reconnection settings. If your library version uses different overloads, follow that version's documentation rather than copying blindly.

**Note:** the example only performs one successful GET/SET, which does not prove mid-command failover is safe or writes are never lost. Test failover via the integration test below.

### 10.2. Sentinel credentials and Redis credentials

In secure environments, never hardcode secret literals in Java:

```java
// Configuration pseudocode, not mandatory Lettuce methods:
SentinelSettings settings = config.loadSentinelSettings();
settings.masterName();         // "mymaster"
settings.sentinelEndpoints();  // 3 endpoints
settings.sentinelAuth();       // credentials from Secret Manager
settings.redisDataAuth();      // separate credentials from Secret Manager
settings.useTls();             // enable TLS when deployment requires
```

*`SentinelSettings` is a project-defined model.* How ACL username/password is set for Sentinel vs. Redis data connections varies by Lettuce version; check docs/contracts instead of guessing setter names.

If Sentinel returns a hostname valid only inside a VPC, the application must run on a network that can resolve/reach that hostname. TLS certificates must match names/CAs trusted by the client; never disable hostname verification just to bypass failover errors.

### 10.3. Retries must be classified by command

| Situation | Suggested handling |
|---|---|
| `GET` timeout | Client refreshes/reconnects, bounded retry if business allows |
| `SET key value` same value (state-idempotent) | Can retry per policy; still check TTL/side effects |
| `INCR` timeout | **Do not** retry unconditionally; may already have incremented |
| `XADD` timeout | Needs event ID/dedup and source of truth; retry can create duplicate entries |
| `READONLY` on data endpoint | Endpoint is no longer writable; refresh primary |
| Sentinel `NOAUTH` | Fix credentials, do not spam retries |
| Wrong `mymaster` name | Config error; do not fall back to random Redis |
| All Sentinels unreachable | Fail discovery, backoff, and report degraded state |

Even repeating `SET key value` can refresh a TTL or overwrite a newer value set by a concurrent writer; "idempotent" must evaluate **full business semantics**, not just command name.

### 10.4. Risks with connection pools and stale connections

A pool can retain a socket to old primary A even after Sentinel switched to B. If the pool/framework does not detect topology changes, new requests borrow a stale connection and hit `READONLY`/timeouts.

Before go-live, verify:

1. Does the client observe topology change notifications?
2. How are borrowed in-flight connections handled?
3. Are old connections evicted?
4. Does the pool automatically reconnect to B, or keep trying A?
5. On timeout, does the framework replay commands automatically or report errors?
6. Are metrics emitted for failovers and active connections per endpoint?

**Never increase retry counts to infinity**: non-idempotent requests can be duplicated and outages prolonged by a retry storm.

## 11. Java Jedis: Using JedisSentinelPool

If the application uses Jedis, a common pattern is specifying the master name and Sentinel list, then borrowing connections via `JedisSentinelPool`:

```java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public final class JedisSentinelDiscoveryDemo {
    public static void main(String[] args) {
        Set<String> sentinelEndpoints = Set.of(
                "127.0.0.1:26379",
                "127.0.0.1:26380",
                "127.0.0.1:26381");

        try (JedisSentinelPool pool =
                     new JedisSentinelPool("mymaster", sentinelEndpoints)) {
            try (Jedis jedis = pool.getResource()) {
                jedis.set("lab:sentinel:course:42", "published");
                System.out.println(
                        jedis.get("lab:sentinel:course:42"));
            }
        }
    }
}
```

**Prerequisites:** A Jedis version providing this constructor and lab Redis/Sentinels requiring no credentials. ACL, TLS, pool timeout configuration, and APIs vary across Jedis versions; check your project library. `Set.of` requires Java 9+.

### 11.1. Role of the pool during failover

JedisSentinelPool is designed to discover the current master and manage the pool when topology changes via Sentinel. However, that does not mean **every in-flight command** automatically succeeds or safely retries:

- A resource already borrowed from the pool may hold a socket to old A.
- When A fails, commands can time out.
- The client must return/close the resource properly; the pool creates new connections to the updated endpoint per its version's mechanism.
- The application must still separate idempotent vs. non-idempotent requests when retrying.

In production, measure the duration from the Sentinel event until the pool actually sends a successful write to B.

### 11.2. Distinguish SentinelPool from Cluster clients

`JedisSentinelPool` fits a primary–replica group managed by Sentinel. If Redis is partitioned by slots across multiple primaries, use the Cluster client mechanism per Jedis docs. Never take one Sentinel master name and route all keys of a Redis Cluster to a single node.

## 12. Java Spring Data Redis: Why Must the Logical Master Name Be in Config?

In Spring Boot/Spring Data Redis systems, configuration typically declares the Sentinel group:

```yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - 127.0.0.1:26379
          - 127.0.0.1:26380
          - 127.0.0.1:26381
```

**Examples for Spring Boot 3.x** typically use the `spring.data.redis` prefix. In older Spring Boot lines, properties may sit under `spring.redis`; **verify your actual framework version** and how password/user/SSL are configured. Do not simultaneously hardcode standalone `spring.data.redis.host` if the framework prioritizes the wrong mode.

### 12.1. Items to verify when using RedisTemplate

- Is the connection factory built from **Sentinel configuration**, or using a fixed standalone host?
- Does the pool hold connections to old A after failover?
- Which connections do scripts/transactions use?
- How are interrupted `MULTI/EXEC` or `WATCH` commands handled mid-failover?
- Are Redis timeouts automatically retried by another framework layer?
- Does the health indicator only PING, or verify the Redis primary read/write path?

Simply adding YAML and seeing the application start **is not** a successful failover test. Test an actual primary switch in a lab.

### 12.2. Reading replicas with Spring/Lettuce

Some Lettuce configurations support read preferences targeting replicas. This does not make a replica into a primary or guarantee read-your-writes:

```text
POST /course -> HSET on primary B
GET /course  -> read replica C

C may not yet have the just-written update.
```

When data is needed immediately after a write, choose the primary or a version fence. Sentinel helps find **where to write**, and does not automatically decide required freshness for every business read.

## 13. Lab: Two Replicas and Three Sentinels on Localhost

This lab demonstrates **primary discovery and endpoint changes after failover**. All servers run on one machine solely to learn the protocol, **not creating three independent failure domains**. Never run these steps on Redis holding production data.

### 13.1. Port map

```text
Redis data nodes:
  Redis A: 127.0.0.1:16379 (initial primary)
  Redis B: 127.0.0.1:16380 (initial replica)
  Redis C: 127.0.0.1:16381 (initial replica)

Sentinel processes:
  S1: 127.0.0.1:26379
  S2: 127.0.0.1:26380
  S3: 127.0.0.1:26381

Group name: mymaster
Quorum: 2
```

Avoid running two servers on the same port and never reuse any existing Redis data directory.

### 13.2. Create lab directories (executed by learner during self-study)

```bash
mkdir -p /tmp/redis-sentinel-lab/redis-a
mkdir -p /tmp/redis-sentinel-lab/redis-b
mkdir -p /tmp/redis-sentinel-lab/redis-c
mkdir -p /tmp/redis-sentinel-lab/s1
mkdir -p /tmp/redis-sentinel-lab/s2
mkdir -p /tmp/redis-sentinel-lab/s3
```

Paths are for Linux/macOS/WSL. On other OSes, substitute six separate directories created with write permissions. **Never use persistence directories of any real server.**

### 13.3. Start three Redis data instances

In three separate terminals:

```bash
# Terminal A: primary
redis-server --port 16379 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-sentinel-lab/redis-a --save "" --appendonly no
```

```bash
# Terminal B: replica of 16379
redis-server --port 16380 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-sentinel-lab/redis-b --save "" --appendonly no --replicaof 127.0.0.1 16379
```

```bash
# Terminal C: replica of 16379
redis-server --port 16381 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-sentinel-lab/redis-c --save "" --appendonly no --replicaof 127.0.0.1 16379
```

`--save "" --appendonly no` creates a **temporary lab** only. They disable standard persistence for easier cleanup and **are unsuitable for production**. Redis may still create temporary artifacts for replication depending on mechanism.

Check roles:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
redis-cli -p 16381 ROLE
```

Expect 16379 to be `master`; 16380 and 16381 to be `slave` per legacy protocol field naming. Continue only when replica sync/links are healthy:

```bash
redis-cli -p 16380 INFO replication
redis-cli -p 16381 INFO replication
```

### 13.4. Configure three Sentinels

Sentinel requires a **writable configuration file** because Sentinel persists/rewrites topology state and updated parameters. Learners create **separate** config files inside the three `s1/s2/s3` directories.

File `/tmp/redis-sentinel-lab/s1/sentinel.conf`:

```conf
port 26379
bind 127.0.0.1
protected-mode yes
dir /tmp/redis-sentinel-lab/s1
sentinel monitor mymaster 127.0.0.1 16379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

File `/tmp/redis-sentinel-lab/s2/sentinel.conf` has similar content except:

```conf
port 26380
bind 127.0.0.1
protected-mode yes
dir /tmp/redis-sentinel-lab/s2
sentinel monitor mymaster 127.0.0.1 16379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

File `/tmp/redis-sentinel-lab/s3/sentinel.conf`:

```conf
port 26381
bind 127.0.0.1
protected-mode yes
dir /tmp/redis-sentinel-lab/s3
sentinel monitor mymaster 127.0.0.1 16379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

**Do not copy Sentinel S1's file verbatim to run three processes in the same place** without changing ports, directories, and metadata rewritten by Sentinel. Each Sentinel must have its own writable config while monitoring the same group `mymaster`.

### 13.5. Start the Sentinels

In three new terminals:

```bash
redis-server /tmp/redis-sentinel-lab/s1/sentinel.conf --sentinel
```

```bash
redis-server /tmp/redis-sentinel-lab/s2/sentinel.conf --sentinel
```

```bash
redis-server /tmp/redis-sentinel-lab/s3/sentinel.conf --sentinel
```

You may use the `redis-sentinel` executable with the config file depending on your distribution. If a process fails to start, check file writability, port conflicts, Redis version, and network permissions; **never modify production servers to fix lab errors**.

### 13.6. Discover the endpoint from each Sentinel

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

When everything is stable, each Sentinel can return `127.0.0.1:16379`. Before testing failover, confirm Sentinels know peers and replicas, quorum is sufficient, and data on replicas has synced.

### 13.7. Write a baseline value to track

```bash
redis-cli -p 16379 SET lab:sentinel:before healthy
redis-cli -p 16380 GET lab:sentinel:before
redis-cli -p 16381 GET lab:sentinel:before
```

Replica reads can have a tiny delay due to asynchronous replication. If GET misses initially, check links and wait within budget; do not treat reading one single key as proof all data is durable.

### 13.8. Test failover on your own lab server

In **Terminal A running the Redis primary 16379 you just created**, stop the lab process with **Ctrl+C**. Never run `SHUTDOWN` or `FLUSHALL` on a server unless you have explicitly confirmed it is your lab instance.

Monitor state over time:

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 16380 ROLE
redis-cli -p 16381 ROLE
```

When conditions are met, Sentinel can promote either 16380 **or** 16381 as the new primary. Do not hardcode "it will definitely be 16380": the algorithm considers availability, replication lag, priority, offset, and other factors.

Run discovery queries repeatedly across intervals to observe transitions. **Do not** make clients/apps `sleep` exactly 10 seconds and assume failover finished; actual timing can differ from `down-after-milliseconds` due to detection, leader election, sync, and network.

### 13.9. Verify the client after failover

A Java application with a Sentinel-aware client:

1. Must not stick to Redis A:16379 permanently because of initial bootstrap config.
2. Must discover the new endpoint for `mymaster`.
3. Once the new data connection is ready, can run `SET lab:sentinel:after reconnected`.
4. Read back from the new primary; inspect behavior of commands that were in-flight when A died.
5. If a command failed with timeout/READONLY, classify retries rather than replaying every write automatically.

This tests the **client path**. One Sentinel returning the new endpoint is not enough to consider the Java client working; observe an actual data write on the new primary.

### 13.10. Clean up the lab safely

Shut down only the terminals/processes you started, checking ports before stopping. Avoid restarting old Redis A without understanding what role Sentinel will assign it; upon rejoining, it can be reconfigured as a replica and its old dataset overwritten.

Because persistence is off in the lab, temporary data may vanish when processes terminate. **Never use this topology to practice critical data durability workflows.**

## 14. How to Watch Sentinel Events on Primary Changes

Sentinel emits event notifications such as:

```text
+sdown
-sdown
+odown
-odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
```

Exact event names depend on scenario/version. A listener can subscribe to specific channels to speed up topology reaction:

```bash
# Run in a separate terminal, connecting TO SENTINEL:
redis-cli -p 26379 SUBSCRIBE +switch-master
```

Another terminal can inspect logs and query discovery. In `redis-cli` subscribe mode, press Ctrl+C to exit.

### 14.1. Events to understand accurately

| Event | General meaning | What should the client do? |
|---|---|---|
| `+sdown` | Single Sentinel suspects instance down | Log/alert; do not treat failover as done |
| `+odown` | Sentinel group judges primary objectively down | Monitor failover; do not pick primary yourself |
| `+try-failover` | Sentinel starts attempting failover | Prepare error handling |
| `+promoted-slave` | A replica was promoted in the workflow | Do not assume all clients have switched yet |
| `+switch-master` | Sentinel recognizes primary switch from old address to new | Refresh topology, verify data connections |

**Never equate `+sdown` with `+switch-master`**. One Sentinel may suspect the server is down without quorum being reached; switching primary in the client on `+sdown` causes bad decisions.

### 14.2. Events are hints, queries are reconciliation

Event subscribers can go offline, disconnect, or drop messages. Therefore:

```text
Receive +switch-master:
  -> prompt Sentinel-aware client to refresh topology
  -> do not trust a single payload alone; verify endpoint/role

Missed event:
  -> READONLY/timeout connection errors or health poll
  -> refresh via Sentinel even without seeing +switch-master
```

Do not treat Pub/Sub events as a durable audit trail or replacement for full failover handling logic.

## 15. Discovery in Topologies with NAT, Docker, Kubernetes, and TLS

One of the hardest bugs to spot is **Sentinel returning a Redis endpoint Java cannot connect to**, even though everything works on the Sentinel machine itself.

### 15.1. 127.0.0.1 is not a shared address across machines

In a lab where every process shares one host:

```text
SENTINEL get-master-addr-by-name mymaster -> ["127.0.0.1", "16379"]
```

In Docker:

```text
Java container A: 127.0.0.1 = Java container A
Redis container B: 127.0.0.1 = Redis container B
```

If Sentinel returns `127.0.0.1`, Java in container A connects to itself instead of Redis B. **Successfully querying Sentinel does not prove the returned address is reachable from the client.**

### 15.2. Advertised addresses and hostnames

Sentinel/Redis provide options to advertise addresses/ports, such as:

- `sentinel announce-ip` / `sentinel announce-port` when Sentinel must advertise an address differing from its local interface.
- `replica-announce-ip` / `replica-announce-port` when replicas must advertise reachable addresses to primary/Sentinel.
- Hostname support settings like `resolve-hostnames`, `announce-hostnames` per compatible Redis/Sentinel version.

**Do not set options randomly just because connections fail.** Clarify three address layers:

1. Can clients reach the **bootstrap Sentinels**?
2. Can Sentinels talk to **each other** and to Redis nodes?
3. Is the **Redis data endpoint returned by Sentinel** reachable from Java and matching TLS certificates?

NAT/port-forwarding can leave internal Sentinel addresses valid for Sentinels yet invalid for external clients; design service discovery and network policies carefully.

### 15.3. Common Kubernetes pitfalls

An individual pod hostname can change when the pod is replaced; a generic Service may load-balance across **primaries and replicas together**, causing writes to land on a replica by mistake. If using Kubernetes:

- Provide appropriate service discovery for Sentinels and Redis data nodes.
- Never let a Kubernetes Service randomly serve replicas to an app needing a primary.
- Separate stable DNS/announce addresses from ephemeral pod IPs.
- Ensure Sentinels can communicate and discover peers over real topology.
- Test rolling updates, rescheduling, network partitions, and Sentinel failover.

Managed Redis may already expose a "primary" endpoint kept updated by its own platform; in that case follow the **managed service's integration contract** rather than forcing Java through Sentinel manually.

### 15.4. ACLs and TLS across two network hops

```text
Hop 1: Java --> Sentinel
  - Sentinel port, auth, and Sentinel TLS

Hop 2: Java --> current Redis data node
  - Redis port, ACL, and Redis TLS
```

On a dev machine sharing localhost without passwords, both hops can work effortlessly. Production typically requires:

- Separate credentials, never putting literal secrets in source code.
- CA and hostname verification.
- TLS certificates carrying names valid **after failover**, not just for the initial primary.
- Firewall rules covering all primary candidates and necessary Sentinel endpoints.
- Secret rotation that does not trap clients on old connections.

If firewalls are opened from Java only to initial primary A, failover to B may succeed inside Sentinel yet leave Java **unable to reach the new primary**. Test this from the start, not during an incident.

## 16. Discovery Differs from Health, Readiness, and Business Consistency

A simplistic health API:

```text
GET /health
  -> PING Sentinel = PONG
  -> return READY
```

is unreliable for an app that must write to Redis. Sentinel is online, yet the returned primary endpoint may suffer bad networking, missing ACLs, or a read-only data node.

### 16.1. Separating readiness levels

| Level | Question | How to measure |
|---|---|---|
| Sentinel reachability | Does at least one Sentinel answer? | Sentinel connection/auth |
| Topology discovery | Can `mymaster` resolve to an endpoint? | `get-master-addr-by-name` |
| Data reachability | Can Java connect to that endpoint? | TCP/TLS/auth on data node |
| Primary role | Does the endpoint currently have primary role? | ROLE/INFO; still handle races |
| Write path | Do app writes reach the right primary? | Controlled probe or error telemetry |
| Replica health | Are replicas keeping up? | INFO replication, offsets/lag |
| Business state | Does data satisfy required consistency? | Version fence, source of truth, SLO |

Avoid issuing a new `SET` on every health probe every second without a dedicated TTL and namespace: that creates write load/key churn. One option is probing role/connection plus low-frequency **synthetic writes** on a short-TTL lab key with scoped permissions.

### 16.2. Readiness while failover is incomplete

During a failover window, Sentinel is reachable yet no writable data connection to a primary exists. The application should report **degraded/not-ready for the write path**, apply backpressure and budgeted retries, rather than returning 200 OK to every request just because SENTINEL PING succeeds.

If Redis cache is optional, the service can continue serving degraded with DB fallback. If Redis is a hard dependency, requests should fail fast or queue with bounds per policy. No single availability rule fits every product.

### 16.3. Role snapshot does not equal strong consistency

Even when primary `ROLE` returns `master` and `SENTINEL get-master-addr-by-name` returns that same endpoint, asynchronous replication can leave the latest data absent from a replica promoted in a subsequent failure.

Sentinel solves **primary discovery and failover coordination**, not serializable transactions or RPO=0.

## 17. Role of Replication in Choosing the New Primary

Sentinel selects a replica as the new primary using signals such as **connection health, replica priority, replication offset, and candidate exclusion rules**. What client developers must note:

- Promoted replica B did not necessarily receive *every* write that returned `OK` to clients on A.
- An unhealthy replica may be skipped even if it answers `PING PONG`.
- A newly joined replica needs time for full/partial sync and should not be assumed ready immediately.
- Failover involves role switching, reconfiguring remaining replicas, and Sentinel convergence; none of these are instantaneous.

### 17.1. WAIT does not turn Sentinel into zero-data-loss HA

Redis provides:

```text
WAIT numreplicas timeout
```

allowing a client to wait for a number of replicas to acknowledge up to the replication offset of prior writes on **the same Redis client connection**. Logical example:

```text
Connection to primary A:
  SET lab:sentinel:record 123
  WAIT 1 1000
```

If WAIT returns 1, at least one replica acknowledged the corresponding data per Redis mechanics. Yet:

- It does not prove data was fsynced on the replica.
- It does not dictate which replica Sentinel will promote.
- It does not guarantee zero write loss across all failover scenarios.
- It does not combine Redis and external databases into an atomic transaction.
- It does not allow clients to retry `INCR` arbitrarily after a timeout.

For high durability, evaluate RDB/AOF persistence, backups, topology, `WAITAOF` on supported versions, primary data sources, and RPO/RTO instead of relying on a single WAIT reply.

### 17.2. Testing must not equate availability with durability

In a lab, you might run SET, stop A, see B promoted, and still read the value with GET. Succeeding **once** does not prove no data-loss window exists. To measure risk, test under write load, replication lag, network partitions, failover timing, persistence, and idempotency.

### 17.3. When should you have a database fallback?

If Redis is primarily a cache:

```text
Redis primary failover in progress
    |
    +--> Java reads DB source of truth
    +--> returns stale/limited response per policy
    +--> after Redis recovers, rewarms cache
```

If Redis holds high-correctness state like transaction quotas, do not fall back to a cached snapshot and keep writing as if nothing happened. Route responsibility back to the proper ledger/database or designed workflow to avoid two sources of truth.

## 18. Troubleshooting Matrix: Why Sentinel Returns a Primary Yet Java Still Errors?

| Symptom | Possible cause | Check / resolution |
|---|---|---|
| `get-master-addr-by-name` returns nothing | Wrong master name or Sentinel not monitoring | `SENTINEL masters` on each Sentinel |
| One Sentinel differs from two peers | Failover converging, partition, or stale Sentinel | Compare `SENTINEL master`, flags, logs/epoch |
| Sentinel query works yet Java connect fails | Wrong announced endpoint/NAT/firewall | Test connecting **from the Java host**, not just the Sentinel host |
| Redis `PING` OK yet `SET` returns `READONLY` | Client still points to replica/old primary | Sentinel-aware reconnect, check `ROLE` |
| Java keeps sending to old primary after failover | Pool holds stale sockets or refresh disabled | Test pool topology handling, evict stale connections |
| Only 1/3 Sentinels reachable | Discovery may work yet failover majority is lacking | Check `SENTINEL ckquorum` and peer networking |
| Quorum exists yet no new primary chosen | No eligible replica due to lag/priority/network | `SENTINEL replicas`, replica INFO, Sentinel logs |
| Java callback gets `+switch-master` yet writes fail | Data node not ready, wrong DNS/TLS/ACL | Inspect both control plane and data plane |
| Redis primary TLS fails | Certificate does not match new hostname | Check CA/SNI/hostname verification on all candidate nodes |
| `NOAUTH` on port 26379 | Missing Sentinel credentials | Configure separate Sentinel auth |
| `NOAUTH` on port 6379 | Missing Redis data credentials | Configure separate data-plane auth |
| Retries increment counter twice | Command ran before timeout | Idempotency keys, no auto-replay of non-idempotent ops |
| Read sees old value after failover | Promoted replica lacked latest write | RPO/reconciliation/source of truth |
| App reads primary yet data is still behind | Earlier write was lost across failover | Do not confuse role correctness with durability |
| Client uses Cluster mode for Sentinel | Confused two topology types | Use Sentinel-aware client for Sentinel deployments |
| Sentinel peers do not see each other | Wrong ACL/network/announce-port | `SENTINEL sentinels`, peer config/addresses |
| `SENTINEL` commands on 6379 fail | Connected to data server, not Sentinel | Connect to port 26379 or configured Sentinel port |
| Sentinel restart loses state | Config unwritable / non-persistent volume | Sentinel config file, storage/permissions, peer discovery |

### 18.1. Minimal runbook when the app loses write capability

1. **Determine scope:** single Java instance or whole cluster; incident timestamp; is a failover underway?
2. **Query Sentinel:** run `get-master-addr-by-name` on more than one endpoint; verify group name.
3. **Check role:** from where Java runs, connect to the indicated endpoint and confirm `ROLE`/`INFO replication`.
4. **Check connectivity:** DNS, TLS, ACL, routing, and firewalls to all primary candidates.
5. **Check client:** does the connection factory/pool refresh topology, evict stale sockets, and bound retries?
6. **Classify commands:** idempotent GET/SET policy differs from INCR/XADD or business side effects.
7. **Verify recovery:** confirm a successful write on the new primary, not just PING.
8. **Reconcile:** inspect writes at risk of loss/duplication in the failover window; settle against source of truth.

Never use `SENTINEL FAILOVER` or `REPLICAOF NO ONE` as step one of a runbook. Those are **topology-changing operations** that can create extra primaries and diverge data before failure conditions are understood.

## 19. Observing Discovery Latency and Real Recovery Time

A Sentinel-backed system can take seconds or longer from primary failure until the app successfully sends a write to the new primary. Do not judge HA by `down-after-milliseconds` alone.

### 19.1. Milestones to measure

```text
t0  Primary A stops serving writes
t1  Sentinel suspects A down (+sdown)
t2  Sentinel confirms objective down (+odown)
t3  Replica B is promoted
t4  Sentinel publishes +switch-master
t5  Java client learns topology changed
t6  Java connects and writes successfully on primary B
```

You can define:

\[
\text{SentinelFailoverTime}=t_4-t_0
\]

\[
\text{ClientRecoveryTime}=t_6-t_0
\]

\[
\text{PostSwitchClientDelay}=t_6-t_4
\]

These metrics are **measured from telemetry timestamps**, not numbers Sentinel automatically outputs. Synchronize clock sources when collecting across hosts, and separate test timings from production incidents.

### 19.2. Why is client recovery slower than Sentinel switch?

- Java connection pool still holds endpoint A.
- TLS handshake/new connection setup takes time.
- First bootstrap Sentinel is dead; client tries the second endpoint.
- Backoff/circuit breaker blocks new requests.
- Endpoint B advertised by Sentinel is blocked by firewall rules.
- Application only refreshes topology periodically instead of reacting to events/errors.
- Retry queue spikes under concurrent requests.

Therefore a dashboard showing only "Sentinel failover completed in 10 seconds" does not reflect application downtime. Measure **until the first successful write request** and when error rates actually normalize.

### 19.3. Suggested metrics for Java applications

```text
redis_sentinel_discovery_attempts_total{result="success|error"}
redis_sentinel_discovery_duration_seconds
redis_sentinel_primary_changes_total{master_name="mymaster"}
redis_data_connect_failures_total{reason="timeout|tls|auth|read_only"}
redis_write_retry_total{operation_class="idempotent|non_idempotent"}
redis_write_unknown_outcome_total
redis_sentinel_unreachable_endpoints
redis_primary_endpoint_changes_total
redis_data_write_success_after_failover_seconds
```

*These are suggested application metric names, not built-in Redis series.* Never attach labels with credentials, user IDs, or unbounded request IDs to Prometheus metrics to avoid leaks and cardinality explosions.

### 19.4. Metrics on Redis/Sentinel

On Sentinel:

```bash
redis-cli -p 26379 SENTINEL master mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

On primary/replicas:

```bash
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
redis-cli -p 16381 INFO replication
```

Track roles, master link status, replication offsets, replica lag, backlog, sdown/odown states, and failover counts. Never read `INFO` fields from port 16379 after failover assuming it is still primary; **original port 16379 may be offline or now a replica**.

## 20. Designing Retries, Idempotency, and Valid Fallbacks

Good discovery cannot rescue a business operation with bad retry logic. Consider two examples:

### 20.1. GET: usually safe to retry after rediscovering the primary

```java
// Pseudocode: not a Lettuce/Jedis built-in function.
String getFreshWithRetry(String key) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            return redisPrimary.get(key);
        } catch (TransientRedisFailure ex) {
            sentinelClient.refreshPrimary();
            backoffWithJitter(attempt);
        }
    }
    throw new ServiceUnavailableException();
}
```

Names like `TransientRedisFailure`, `sentinelClient`, and `backoffWithJitter` are project-defined concepts, not built-in APIs. For reads, retries still need **deadlines and consistency policies**; if data may come from a lagging replica or a new primary missing old writes, post-retry results may differ from expectations.

### 20.2. INCR: never blindly retry on timeout

```text
T1: Java sends INCR lessons:42:views to A
T2: A increments counter 100 -> 101
T3: Reply lost, Java times out
T4: Failover to B
T5: Java retries INCR -> can become 102
```

If view counts are only approximate statistics, occasional double counts might be acceptable if explicitly documented as a business property. If this is billable usage or quota, blind retries are unacceptable: use **idempotency keys + an exact/durable source**.

### 20.3. Is SET idempotent or not?

```text
SET cache:42 "v7"
```

Repeating may produce the same value if no concurrent writes occur. However:

```text
SET cache:42 "v7" EX 60
```

Retrying can **extend the TTL**, and if another writer updated `v8` in between, retrying `v7` can overwrite the newer state. An operation is idempotent only when evaluating **value/version/TTL/concurrent writers**.

To enforce version control, use conditional commands or scripts checking expected versions atomically. That is domain logic, not something Sentinel handles.

### 20.4. Fallback is not picking any random Redis node

Anti-patterns:

```text
Sentinel unreachable -> pick nearest replica and SET          // WRONG
READONLY             -> send write to another random node    // WRONG
Timeout on INCR      -> retry until it succeeds              // WRONG
No primary           -> still return "transaction succeeded" // WRONG
```

Proper handling:

- If Redis is cache: read DB/controlled stale fallback, update cache later.
- If Redis is mandatory for writes: fail fast/503 or bounded queue per SLA.
- If data involves money/inventory: use an authoritative transaction ledger; never switch writes to a local replica.
- If client loses all Sentinels: try alternate bootstrap endpoints, back off, report degraded; never self-promote Redis.

### 20.5. Stop-the-world retry storm

After failover, hundreds of API instances can simultaneously try reconnecting to Sentinels, connecting to B, and retrying identical requests. This causes:

- connection spikes on Sentinels;
- overloading Redis B right as it is promoted;
- more timeouts triggering further retries;
- risk of duplicated side effects.

Mitigations: exponential backoff + jitter, retry caps, circuit breakers, connection rate limits, fallback on cache GETs, and never unconditionally replaying non-idempotent operations.

## 21. Exercises with Guiding Answers

Practice in the **self-created Redis lab environment from Section 13**, never touching active production Redis. Role-switching exercises apply only to lab processes you own; never run administrative intervention commands on production Redis.

### Exercise 1 — Discover the primary via Sentinel

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
```

**Requirement:** explain the two returned elements; is this Sentinel's address or the data node's?

**Answer:** host/port of the Redis primary currently reported by Sentinel for group `mymaster`; the command goes to Sentinel, yet the reply is used to connect to the **Redis data node**.

### Exercise 2 — Distinguish ports 26379 and 16379

```text
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 16379 SET lab:sentinel:exercise two
```

**Requirement:** why should you not send SET to port 26379? Why can calling SENTINEL on 16379 fail?

**Answer:** Sentinel is the control plane, while primary Redis is the data plane. The two endpoints expose different commands and ACLs.

### Exercise 3 — Logical name stays unchanged after failover

```text
T0: mymaster = Redis A (16379)
T1: Redis A down, Sentinel promotes Redis B (16380)
T2: mymaster = Redis B (16380)
```

**Requirement:** must Java change `masterName`?

**Answer:** no. Keep `mymaster`, refresh the endpoint, and update data connections per the new topology. That is the purpose of a logical master name.

### Exercise 4 — Three Sentinels, Java configures only one

S1 loses network, S2 and S3 stay up; Java has only S1's address.

**Requirement:** can Redis and Sentinels still fail over? Can Java perform discovery?

**Answer:** Sentinel quorum/majority can still suffice to fail over, yet Java knowing only S1 cannot discover the primary while S1 is unreachable. Configure multiple bootstrap endpoints.

### Exercise 5 — Quorum differs from client reachability

Three Sentinels with quorum=2. Only S1 is reachable from Java, and S1 also cannot reach S2/S3.

**Requirement:** can S1 still return an endpoint? Does S1 have authority to elect a new primary itself?

**Answer:** S1 may still return a topology view (possibly stale), yet lacking quorum/majority prevents normal failover. Discovery reachability differs from failover authority.

### Exercise 6 — Check address convergence

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
```

**Requirement:** if Sentinels return different endpoints for a few seconds right after failover, is that necessarily a bug?

**Answer:** it can be a convergence window; if prolonged, check network, epoch, role, masterName, and stale Sentinels; never self-elect a primary by majority in Java.

### Exercise 7 — READONLY after failover

Java holds a connection to Redis A; A has become a replica and SET returns READONLY.

**Requirement:** is the fault in the data key or client topology?

**Answer:** primarily the write connection points to the wrong role. The client must refresh primary via Sentinel, open new connections, and determine whether the failed command has an unknown outcome before retrying.

### Exercise 8 — Timeout after INCR

Redis incremented the counter 5 → 6, yet the reply was lost.

**Requirement:** can Java blindly retry INCR after connecting to the new primary?

**Answer:** do not retry unconditionally; it could increment again or the earlier write could be lost across failover. Require idempotency/reconciliation per business contract.

### Exercise 9 — Compare PING, ROLE, and discovery

Suppose on A:

```text
PING -> PONG
ROLE -> slave
```

while Sentinel reports the primary is B.

**Requirement:** where should GET/SET commands go?

**Answer:** writes go to B via a Sentinel-aware client; GET can target B for fresh data or a replica if stale reads are acceptable. PING does not verify role.

### Exercise 10 — Watch +switch-master

```bash
redis-cli -p 26379 SUBSCRIBE +switch-master
```

**Requirement:** if the Java listener disconnects right during failover, can this event replay the primary change later?

**Answer:** no. Sentinel Pub/Sub events have no durable history; refresh topology on connection errors/READONLY or polling instead of relying solely on Pub/Sub.

### Exercise 11 — Java Lettuce chooses the right logical master

A developer wrote:

```java
RedisClient.create("redis://127.0.0.1:16379");
```

**Requirement:** replace with `RedisURI.Builder.sentinel(...)` using master name `mymaster` and Sentinels 26379, 26380, 26381. Explain why a hardcoded data host fails failover requirements.

**Answer:** configure the builder as in Section 10.1 and call `connect()` with the Sentinel-aware URI; test rediscovery and reconnect when A is replaced by B. A hardcoded host does not update when the primary changes.

### Exercise 12 — Jedis connection pool after failover

Suppose `JedisSentinelPool` handed out a resource pointing to old A right during failover.

**Requirement:** can you keep that resource forever and reuse it for SET? Does the pool guarantee zero failed requests?

**Answer:** no. The client/pool must detect the new topology and create connections to B, yet in-flight commands can still fail. Close resources properly in lifecycle blocks, configure timeouts, and retry per command semantics.

### Exercise 13 — Sentinel returns Docker localhost address

Redis is in container B, Java in container A. Sentinel returns:

```text
["127.0.0.1", "6379"]
```

**Requirement:** where does that address point from Java A? How do you fix the design?

**Answer:** it points to A itself, not B. Use reachable hostnames/services/IPs and announced addresses, verifying routing/ACL/TLS from Java's network namespace.

### Exercise 14 — Sentinel and data nodes have two credential sets

Client connects to Sentinel cleanly yet connecting to the primary returns `NOAUTH`.

**Requirement:** where should you inspect?

**Answer:** data connections use the Redis primary's credentials/ACL. Sentinel control-plane credentials do not automatically grant data-plane access. Keep secrets out of source/logs.

### Exercise 15 — Why does the app stay in outage despite Sentinel?

Sentinel takes 8 seconds to promote B; Java's pool takes another 22 seconds to notice the dead A socket and refresh.

**Requirement:** calculate total time from primary A failure until the app sends a successful write (assuming no other steps).

**Answer:** roughly 30 seconds. An 8-second Sentinel failover time does not equal an 8-second client recovery time; measure client connections/pools too.

### Exercise 16 — Replication lag and write loss

Java sends `INCR views:42` to A and gets OK. A dies before B receives the write. Sentinel promotes B.

**Requirement:** is B guaranteed to hold the new value?

**Answer:** no; Redis replication is asynchronous by default. Sentinel does not prove RPO=0 or replay lost changes. Use persistence, replication policy, and source logs/idempotency as required.

### Exercise 17 — Testing multiple Sentinels in one VM

A lab runs three Sentinel processes on one laptop.

**Requirement:** is this HA tolerating laptop failure? Does quorum=2 solve losing the entire host?

**Answer:** no. Quorum and majority cannot overcome all three Sentinels sharing one failure domain. Production must distribute Sentinels across independent hosts/zones.

### Exercise 18 — Diagnosing mis-selected Redis Cluster

A dataset uses 4 primaries across hash slots, yet Java uses Sentinel master name `mymaster` to route all commands.

**Requirement:** what is wrong?

**Answer:** confusing a Sentinel-managed primary–replica group with Redis Cluster. Use a cluster-aware client supporting slot maps, `MOVED`, and `ASK` instead of routing all keys through one primary discovery endpoint.

### Exercise 19 — Self-evaluating health checks

A health probe only runs `redis-cli -p 26379 PING` and returns 200.

**Requirement:** name at least three cases where the app still cannot write to Redis despite Sentinel answering PONG.

**Answer:** failover not yet finished, primary endpoint unreachable from Java, wrong Redis ACL/TLS, connection pool holding old read-only sockets, or system lacking replicas/majority. Health checks must evaluate both discovery and the data write path.

### Exercise 20 — Build a verifiable recovery runbook

**Capstone exercise:** design a test with three Sentinels, two replicas, and one Java client. Disconnect A while the client runs 500 GET/s and a set of writes carrying request IDs.

**Requirements:**

1. Record T0 primary loss, T1 Sentinel `+sdown`, T2 `+odown`, T3 `+switch-master`, T4 Java write success.
2. Check `SENTINEL get-master-addr-by-name` on all three Sentinels before/after.
3. Confirm `ROLE` on the new endpoint.
4. Count timeouts, READONLYs, reconnects, pool evictions, and 503s.
5. Reconcile write requests with unknown outcomes instead of auto-retrying unconditionally.
6. Report client recovery time, observed RPO, retried commands, and recovery steps.

**Guiding answer:** success is not just B becoming primary, but **the client discovering the right new endpoint, writing successfully per policy, creating zero duplicate side effects, and clearly knowing durability limits**.

## 22. Self-Check Questions

1. Why should a Java client not pin the Redis primary IP in a Sentinel-backed system?
2. Does Sentinel belong to the control plane or the data plane?
3. Does `SENTINEL get-master-addr-by-name` run on the Redis primary port or the Sentinel port?
4. Which fields make up the reply of `get-master-addr-by-name`?
5. Is `mymaster` a DNS hostname, a Redis key, or a logical group name?
6. Does the logical name change after failover?
7. Can one Sentinel monitor multiple primary groups?
8. Do three bootstrap Sentinels mean three Redis primaries exist for the same group?
9. Why does configuring only one Sentinel still leave a single point of failure?
10. What is the difference between **one Sentinel responding** and **having quorum/majority for failover**?
11. What is the role of the quorum parameter in `sentinel monitor mymaster host port 2`?
12. Does Quorum=2 guarantee data replicated to 2 replicas?
13. Which command lists replicas known by Sentinel for a master group?
14. Which command lists discovered peer Sentinels?
15. What does `SENTINEL ckquorum` help diagnose?
16. Why can discovery outputs differ across Sentinels right after failover?
17. Why does `PING PONG` from a data node not prove it is still the primary?
18. Can a just-returned primary address expire mere milliseconds later?
19. What must a Java client do when a data node returns `READONLY`?
20. How does `+sdown` differ from `+odown` and `+switch-master`?
21. Should a client promote a replica itself upon seeing `+sdown`?
22. Does the Redis Pub/Sub event `+switch-master` retain history for replay after reconnect?
23. Why must clients refresh on socket errors even without receiving a Sentinel event?
24. Why can sharing the same ACL password for Sentinel and the data plane be wrong?
25. What is the difference between client authentication to Sentinel and `sentinel auth-user/auth-pass` used by Sentinel?
26. If Sentinel returns `127.0.0.1` inside Docker, what might the problem be?
27. Must primary B's TLS certificate be valid after failover?
28. Why can a Kubernetes Service load-balancing both primary and replicas cause misdirected app writes?
29. Why does Spring `RedisTemplate` not provide automatic failover if its connection factory is still standalone?
30. When Java times out after `INCR`, is an unconditional retry safe?
31. Can a `GET` after reconnect return an old value or miss a write ACKed by primary A?
32. Does Sentinel handle idempotency, deduplication, or transactions for Java clients?
33. When can a database fallback be used during a Redis outage?
34. Is Redis Sentinel used to route Redis Cluster hash slots?
35. Why are three Sentinels on the same VM not three failure domains?
36. Besides Sentinel failover duration, what application duration must be measured?
37. Does `WAIT 1 1000` prove the replica selected as new primary definitely has that write?
38. When Sentinel can locate the primary yet the data write path is down, what should readiness reflect?
39. Why should `SENTINEL FAILOVER` not be the first diagnostic command in production?
40. What conditions confirm a Java client recovered from failover in an integration test?

## 23. Sentinel-Aware Client Implementation Checklist

| Item | Verification question |
|---|---|
| **Master name** | Matches the group name in `sentinel monitor` on all Sentinels? |
| **Bootstrap** | Multiple independent Sentinel endpoints configured, not just one? |
| **Quorum** | Sentinel cluster retains quorum and majority when one node is lost? |
| **Failure domains** | Sentinel processes distributed across real machines/zones? |
| **Discovery** | Uses `get-master-addr-by-name` / Sentinel-aware library? |
| **Data connection** | GET/SET sent to Redis node, not Sentinel port? |
| **Refresh** | Reacts to READONLY, timeouts, disconnects, +switch-master? |
| **Pool** | Stale connections closed/evicted; new connections target the right primary? |
| **Retry** | Separates reads, idempotent writes, and non-idempotent writes? |
| **Timing** | Timeout/backoff/jitter/circuit breaker aligned with SLO? |
| **Consistency** | Read-your-writes / stale-replica policy defined? |
| **Durability** | RPO/RTO, persistence, replication, backups tested? |
| **Endpoint** | DNS/NAT/announce address reachable from app after failover? |
| **TLS** | CA/hostname/certs valid across all primary candidates? |
| **ACL** | Sentinel and Redis data credentials/permissions distinct? |
| **Security** | No hardcoded secrets; Sentinel admin permissions restricted? |
| **Framework** | Spring/Lettuce/Jedis configured in Sentinel mode matching dependency version? |
| **Lab** | Real running failover test executed, not just steady-state PING/GET? |
| **Metrics** | Tracks client recovery, timeouts, READONLY, stale connections, unknown write outcomes? |
| **Reconcile** | Reconciles lost or duplicated transactions/side effects across failover? |

### 23.1. Pre-production test acceptance checklist

```text
[ ] Every Sentinel returns the same master name in steady state
[ ] Master endpoint queryable from at least two Sentinels
[ ] New data endpoint reachable from all Java service instances
[ ] App separates Sentinel auth and Redis data auth
[ ] App stops sending writes to replicas once topology converges
[ ] Pool discards stale connections after failover
[ ] Retries have deadlines, backoff, and never endlessly replay non-idempotent ops
[ ] Tested lost-reply-after-write scenarios
[ ] Metrics/client recovery time and alerts configured
[ ] Reconciliation and backup plans exist if a write is lost
```

## 24. Summary

| Question | Principle |
|---|---|
| How to find the primary? | Query Sentinel with `SENTINEL get-master-addr-by-name mymaster` |
| Which address is stable? | **Logical master name**, not necessarily primary host/port |
| How many Sentinels to declare? | Multiple bootstrap endpoints distributed across independent failure domains |
| Is one answering Sentinel full HA? | No, failover still requires quorum/majority |
| Where do GET/SET go? | Discovered Redis data node, never to Sentinel |
| What if primary changes mid-request? | Timeouts/READONLY can happen; refresh/reconnect/retry per policy |
| Need to listen to +switch-master? | Helpful, yet optional when client refreshes on errors; events are non-durable |
| What should Java use? | Lettuce/Jedis/Spring Data Redis in **Sentinel-aware** mode |
| Can INCR retry after timeout? | Never blindly retry; require idempotency |
| Does Sentinel guarantee zero write loss? | No; Redis replication is normally asynchronous |
| Does Redis Cluster use this master name? | No, Cluster requires a slot-aware client |
| What is a proper health check? | Verify discovery, data connection/role, write path, and business state |
| Is Sentinel a backup? | No, persistence/backups/restores are still required |

**Core message:** When Redis Sentinel manages failover, applications must not treat the primary's IP as a constant. Configure the **logical master name and multiple Sentinel bootstrap endpoints**, letting a **Sentinel-aware client** discover the primary, manage data connections, detect topology changes, drop stale connections, and recover after failover. However, **discovering the right primary does not mean every write is durable or retries are safe**; manage unknown-outcome errors, idempotency, replica lag, and reconciliation per business needs.

### Official Redis and Client References

- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — monitoring, quorum, failover, discovery, and client apps.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — primary–replica data and asynchronous limits.
- [SENTINEL GET-MASTER-ADDR-BY-NAME](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/) — look up primary host/port by logical name.
- [SENTINEL MASTER](https://redis.io/docs/latest/commands/sentinel-master/) and [SENTINEL MASTERS](https://redis.io/docs/latest/commands/sentinel-masters/) — group info.
- [SENTINEL REPLICAS](https://redis.io/docs/latest/commands/sentinel-replicas/) and [SENTINEL SENTINELS](https://redis.io/docs/latest/commands/sentinel-sentinels/) — peer topology.
- [SENTINEL CKQUORUM](https://redis.io/docs/latest/commands/sentinel-ckquorum/) — check quorum/majority.
- [ROLE](https://redis.io/docs/latest/commands/role/) and [INFO](https://redis.io/docs/latest/commands/info/) — check data-node roles.
- [WAIT](https://redis.io/docs/latest/commands/wait/) — wait for replication ACKs, not a substitute for durability.
- [Lettuce Redis client](https://redis.io/docs/latest/develop/clients/lettuce/) — Java client and connections.
- [Jedis Redis client](https://redis.io/docs/latest/develop/clients/jedis/) — Java client and pooling.
- [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) — non-durable subscription semantics for `+switch-master` events.
