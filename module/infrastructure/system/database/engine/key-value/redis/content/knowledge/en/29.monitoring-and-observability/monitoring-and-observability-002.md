# ROLE, CLIENT LIST, and Connection Checking in Redis

A Java application reports `READONLY` errors even while Redis still returns `PONG`; a Redis primary has thousands of connections yet only a few requests per second; or after a failover, some workers write to the new primary while others remain connected to the old node. These situations are hard to diagnose if you only ask, **"Is Redis still alive?"**

Redis provides multiple observability layers, two of the most useful being **`ROLE`** and **`CLIENT LIST`**:

- **`ROLE`** reports the **replication role of the Redis process being queried**: primary, replica, or Sentinel; the response also includes certain replication progress details.
- **`CLIENT LIST`** provides a **snapshot of client connections to that exact Redis process**, including address, connection age, idle time, state, recent command, and buffer statistics depending on version.

Combining them with `PING`, `INFO clients`, `INFO replication`, `INFO stats`, network/TLS/ACL checks, and Java client metrics helps distinguish **lost connectivity**, **node role changes**, **replica lag**, **connection pool exhaustion**, **blocked clients**, **slow subscribers**, and **genuine server overload**.

This lesson belongs to the **Monitoring and Observability** chapter in the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, covering Redis as a key–value system with String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, and Java clients. The content focuses on **safe** observation and diagnosis, without automatically modifying configurations or disrupting production clients.

**After this lesson, you can:**

1. Read and interpret `ROLE` responses for primary, replica, and Sentinel nodes.
2. Distinguish `ROLE` from `INFO replication`, especially during full synchronization or active failover.
3. Read `CLIENT LIST`, understanding `id`, `addr`, `name`, `age`, `idle`, `flags`, `cmd`, `qbuf`, `omem`, `sub`, and supported filters.
4. Use `PING` and appropriately authorized checks to distinguish liveness, connectivity, authentication, and readiness.
5. Diagnose connection leaks, pool exhaustion, blocked commands, slow Pub/Sub consumers, and replication links.
6. Build a Java probe using Lettuce without leaking sensitive data or turning health checks into heavy load.
7. Design dashboards, alerts, runbooks, and labs to verify behavior when a node changes roles.

## 1. Three Operational Questions Not to Conflate

Before running commands, clarify exactly what you need to know.

| Question | Suggested Tool | Limitation |
| --- | --- | --- |
| Is this Redis process currently primary or replica? | `ROLE`, `INFO replication` | Does not by itself prove the entire cluster's data has converged |
| Who is connected to this process? | `CLIENT LIST`, `INFO clients` | Shows only connections **to the queried node** |
| Can the endpoint serve business traffic yet? | `PING`, role/replication, safe test commands, client metrics | `PONG` does not guarantee writes hit the right primary or data is complete |

A process can be **alive** yet not **ready**. It may be loading a dataset, acting as a non-writable replica, undergoing failover, or facing an exhausted Java connection pool.

```mermaid
flowchart TD
    APP["Java service observes Redis error"] --> N{"Can TCP/TLS connection open?"}
    N -->|"No"| NET["Investigate DNS, network, port, TLS, maxclients"]
    N -->|"Yes"| AUTH{"Do auth and PING succeed?"}
    AUTH -->|"No"| ACL["Check ACL, endpoint, loading, server response"]
    AUTH -->|"Yes"| ROLE["ROLE / INFO replication"]
    ROLE --> CL["INFO clients / CLIENT LIST"]
    CL --> READY{"Correct role, sync, slots, and workload readiness?"}
    READY -->|"Yes"| OK["Serve requests per SLO"]
    READY -->|"No"| FIX["Reconcile topology, client pool, lag, and data"]
```

This is a **conceptual diagnostic flow**: Redis may reject some commands during loading, ACLs may restrict observability commands, and the actual investigation order depends on the incident type.

## 2. Starting with the Right Endpoint

Simple Redis CLI checks:

```bash
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16379 ROLE
redis-cli -h 127.0.0.1 -p 16379 INFO replication
redis-cli -h 127.0.0.1 -p 16379 INFO clients
```

**Before interpreting output**, verify which node `127.0.0.1:16379` actually is. Inside a container, `127.0.0.1` of a Java pod is not necessarily Redis; a service or proxy port is not necessarily the data server process port. Redis Cluster has multiple primaries; Sentinel uses its own coordination port.

### 2.1. Endpoints to Distinguish

| Connection Target | Example | How to Read the Result |
| --- | --- | --- |
| Redis standalone primary | `redis-primary:6379` | `ROLE` is typically `master` |
| Redis replica | `redis-replica:6379` | `ROLE` is typically `slave` |
| Sentinel process | `sentinel-1:26379` | `ROLE` can be `sentinel` |
| Redis Cluster node | `redis-node-a:6379` | `ROLE` is that node's role, not the whole Cluster |
| Proxy/managed endpoint | `redis-service:6379` | Endpoint may route to a backend; check how the provider implements it |

Hostnames are **illustrative**, not real hosts to run against. During an incident, record **the actual connected address, node ID if available, and measurement timestamp** to avoid mixing snapshots across nodes.

### 2.2. Redis CLI Can Open a New Connection on Each Invocation

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 CLIENT LIST
```

These are typically **two independent connections**. Between the two commands, the node may change roles or another connection may close. Do not combine the two outputs as an atomic system-wide snapshot.

## 3. ROLE: Checking the Redis Process Role

`ROLE` reads replication role information from the **server receiving the command**; it takes no key arguments and does not redirect to a primary.

```redis
ROLE
```

Main possible leading values:

- `master`: the node is currently a **primary** in modern terminology.
- `slave`: the node is currently a **replica**; the historical protocol response string may still be `slave`.
- `sentinel`: the Redis process is running in **Sentinel mode**.

**Do not misunderstand:** `ROLE` is **not a command to change roles**. It is not equivalent to `REPLICAOF`, `CLUSTER FAILOVER`, or `SENTINEL FAILOVER`.

### 3.1. Why Do Responses Still Use master/slave Names?

Some Redis protocol interfaces and statistical fields retain historical keywords such as `master`/`slave`, even though modern lesson explanations use **primary/replica**. When writing parsers, handle the **actual protocol values** returned by your Redis version rather than assuming the server must return `replica` instead of `slave`.

## 4. Reading ROLE on a Primary

The `ROLE` response on a primary is a nested structure similar to:

```text
[
  "master",
  125000,
  [
    ["192.0.2.21", "6380", 124980],
    ["192.0.2.22", "6381", 125000]
  ]
]
```

**This is a human-readable illustrative representation**, not the literal formatting `redis-cli` always prints. Addresses use documentation IP ranges, not your real hosts.

| Component | Meaning |
| --- | --- |
| `"master"` | Queried Redis process is currently a primary |
| `125000` | Primary replication offset, illustrative example |
| Inner list | Replicas known to the primary in its replication/connection view |
| Address and port | Replica connection from the primary's perspective |
| Replica offset | Replication progress recorded by the primary for that replica |

### 4.1. Offset Is Not Key Count or Command Count

The replication offset represents a **position in the replication stream**, not the number of `SET` calls, keys, or free bytes in the AOF. A single large change can advance the offset significantly; read commands do not advance the offset like replicated writes.

Do not interpret `125000 - 124980 = 20` as "the replica is missing exactly 20 keys."

### 4.2. Do Not Infer Full Durability from ROLE

A replica offset close to the primary helps assess replication progress. However, `ROLE` does not prove:

- That the replica has fsynced its AOF.
- That every write ACKed to clients will survive any failover.
- That backup/restore can complete successfully.
- That a given replica will be selected for promotion after a partition.

Evaluating RPO/RTO requires other mechanisms and tests combining `INFO persistence`, replication metrics, and data reconciliation.

## 5. Reading ROLE on a Replica

On a replica, `ROLE` returns a structure similar to:

```text
[
  "slave",
  "192.0.2.10",
  6379,
  "connected",
  124980
]
```

| Component | Meaning |
| --- | --- |
| `"slave"` | Node is currently a replica |
| IP/port | Primary that the replica is configured to follow |
| `"connected"` | Status of the replication link in the current response |
| Offset | Replication progress reported by the replica at that instant |

The link state can differ from `connected` while the replica is initializing, reconnecting, or performing a full sync. Exact status strings depend on the Redis version.

### 5.1. A Connected Replica Is Not Necessarily Caught Up

A replica can have an active link to the primary while holding a lower offset and still applying backlog updates. Therefore, `ROLE` reporting `slave` and `connected` is **not sufficient** to shift all read traffic onto the replica.

Inspect further:

```bash
redis-cli -p 16380 INFO replication
redis-cli -p 16380 INFO persistence
```

Useful indicators include `master_link_status`, `master_sync_in_progress`, replication offsets, and recent I/O timestamps when provided by your version.

### 5.2. Replicas Are Not Default Write Targets

If Java sends `SET` to a read-only replica, Redis can return:

```text
READONLY You can't write against a read only replica.
```

**This does not mean Redis is dead.** Check endpoints, client routing, and failovers. Do not "fix" it by forcing replicas to accept writes in production without understanding the topology.

## 6. ROLE When Connected to Sentinel

Redis Sentinel is the monitoring/failover control-plane process; if `ROLE` is allowed on the Sentinel port, the response starts with `sentinel` and lists monitored master names:

```text
[
  "sentinel",
  ["mymaster"]
]
```

Do not compare Sentinel's output to a Redis primary/replica's dataset role:

- Sentinel **does not store the application dataset** like a Redis primary.
- Sentinel does not become the data primary when elected as failover leader.
- To find the current primary for `mymaster`, query the Sentinel API.

```bash
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
```

Sentinel results reflect **the view at query time**; during failover, one Sentinel may converge more slowly than another. Use a vetted Sentinel-aware client rather than fetching the master address once at Java startup and caching it forever.

## 7. How ROLE Differs from INFO replication

`ROLE` is convenient when you want a quick check of the role and key progress fields in a relatively compact structure. `INFO replication` provides **richer diagnostic details**, formatted as text `field:value` pairs.

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO replication
```

Sample `INFO replication` output on a primary:

```text
# Replication
role:master
connected_slaves:2
slave0:ip=192.0.2.21,port=6380,state=online,offset=124980,lag=1
slave1:ip=192.0.2.22,port=6381,state=online,offset=125000,lag=0
master_repl_offset:125000
```

This sample is a **fictional example**. Field names may use historical `slave` terminology and vary by version/role.

### 7.1. Choosing the Right Output for Each Question

| Question | Preferred Option |
| --- | --- |
| Is this node primary or replica? | `ROLE` or `INFO replication` |
| Is the replica doing a full sync? | `INFO replication` on the replica |
| How many replicas are connected? | `INFO replication` on the primary |
| What is each replica's offset/lag? | `INFO replication` and `ROLE` combined |
| Which primary owns a key's slot? | `CLUSTER SHARDS`/`CLUSTER SLOTS`, not just `ROLE` |
| Which phase is a Sentinel failover in? | `SENTINEL MASTER`/events, not just `ROLE` |

### 7.2. Point-in-Time Snapshots Are Not Permanent Truth

`ROLE` returning `master` at 10:00:00 does not guarantee the node is still primary at 10:00:05. After failover, an old connection may point to a node that switched from primary to replica. Applications must **handle role changes and reconnect**, rather than caching a single `ROLE` result indefinitely as topology truth.

## 8. CLIENT LIST: Snapshot of Connections to One Redis Process

`CLIENT LIST` returns the list of **current connections** to the Redis process receiving the command:

```redis
CLIENT LIST
```

The output usually has **one line per client**, containing multiple `field=value` pairs.

Abbreviated example:

```text
id=17 addr=192.0.2.30:55301 laddr=192.0.2.10:6379 name=orders-api age=720 idle=3 flags=N db=0 sub=0 psub=0 multi=-1 qbuf=0 omem=0 cmd=get user=app resp=3
id=18 addr=192.0.2.31:55210 laddr=192.0.2.10:6379 name=stream-worker age=402 idle=40 flags=b db=0 sub=0 psub=0 multi=-1 qbuf=0 omem=0 cmd=xreadgroup user=worker resp=3
```

These lines are **simplified examples**, not production metrics, and omit other fields modern Redis can return. Field names, flags, extensions, and displayed commands vary by version.

### 8.1. What CLIENT LIST Cannot Tell You

- Does not show full **HTTP request IDs** or Java stack traces.
- Does not list connections to **other nodes** in a Redis Cluster.
- Does not keep a history of closed connections.
- Cannot distinguish two users behind the same proxy or NAT.
- Does not by itself prove a connection is serving valid business requests.
- Does not show whether a Redis key's data has been fsynced.

If a connection closed before the command ran, `CLIENT LIST` cannot reconstruct its past existence.

## 9. CLIENT LIST: Identification and Lifecycle Fields

| Field | Primary Meaning | Safe Usage |
| --- | --- | --- |
| `id` | Redis-assigned connection ID | Correlate snapshots within a connection's lifetime |
| `addr` | Client-side address/port seen by Redis | May be a proxy/NAT, not necessarily the actual JVM host |
| `laddr` | Server-side local address the connection arrived on | Helps distinguish listeners/network paths when present |
| `name` | Optional client name | Assign stable service/role names without PII |
| `age` | Connection lifetime, usually in seconds | Distinguish rapid churn from long-lived connections |
| `idle` | Seconds since Redis recorded activity on the connection | Do not assume a connection is broken solely from high idle time |
| `fd` | Server file descriptor if displayed | Investigate FD limits, not as a client ID |
| `user` | ACL user associated with the connection if displayed | Detect wrong accounts/permissions, not passwords |
| `db` | Logical database of the connection | In Redis Cluster, typically only database 0 |
| `resp` | RESP protocol version used by the connection | Verify RESP2/RESP3 and client behavior |

**Note:** `id` and `fd` are different concepts. `id` belongs to the Redis connection; a file descriptor is an OS resource that can be reused after a socket closes.

### 9.1. High age Is Often Healthy for Connection Pools

A Java pool with connections alive for many hours can be completely healthy if those connections are properly reused. Do not alert on "age too high" as proof of a connection leak; leaks require analyzing connection **count, reuse, and release behavior**.

### 9.2. High idle Can Be Normal

Idle administrative connections, standby pool connections, or subscribers waiting between messages can have high idle times. `idle=3600` alone is **not sufficient** reason to run `CLIENT KILL`.

## 10. CLIENT LIST: State and Command Fields

| Field | Interpretation |
| --- | --- |
| `flags` | Flags indicating connection state/type, e.g., normal, blocked, Pub/Sub, replication |
| `cmd` | Most recent command Redis recorded on the connection |
| `multi` | Number of queued commands in a transaction, or indicator of not being in `MULTI`, depending on version |
| `sub` | Number of channel subscriptions |
| `psub` | Number of pattern subscriptions |
| `ssub` | Number of shard channel subscriptions when supported |
| `redir` | Connection ID for client-side caching tracking redirect if used |
| `events` | I/O event interest state per Redis internals |

### 10.1. Common Flags

Redis versions may use:

- `N`: normal connection, no special flags.
- `b`: client blocked waiting on a blocking operation.
- `P`: Pub/Sub connection.
- `S` or `M`: connection related to replication per Redis conventions.

**Never write a parser relying on a single flag character without checking the Redis version and documentation**. Flag lists can expand or change, and multiple flags can appear together.

### 10.2. cmd Is Not a Full Command History

A line showing `cmd=get` only indicates the last command the server recorded on that connection. It does **not** prove the client only ran `GET`, reveal the payload, prove `GET` succeeded, or replace an audit log.

### 10.3. Pub/Sub Connections Have Distinct Behavior

A subscriber connection may show `sub>0` or `psub>0` and high idle time while waiting for messages. If the subscriber consumes slowly, Redis output buffers can grow. Do not kill a subscriber merely because it is not sending `GET`/`SET`.

## 11. CLIENT LIST: Query Buffer and Output Buffer

Common memory/buffer fields:

| Field | General Interpretation |
| --- | --- |
| `qbuf` | Query/input buffer memory currently used |
| `qbuf-free` | Free space remaining in the query buffer |
| `argv-mem` | Memory associated with argument vectors if reported |
| `obl` | Fixed output buffer length |
| `oll` | Output list length |
| `omem` | Output buffer memory |
| `tot-mem` | Total memory attributed to the client when supported |

### 11.1. Large omem Can Warn of a Slow Reply Consumer

Suppose Redis publishes Pub/Sub messages continuously while a Java subscriber reads too slowly. Unsent replies accumulate in the connection's **output buffers**. If this exceeds Redis's configured limit, Redis can **disconnect the client** to protect memory.

```text
Fast publisher
         |
         v
Subscriber's Redis output buffer grows
         |
         v
Client fails to keep up / slow network
         |
         +--> Risk of disconnect when buffer limit is reached
```

A single high `omem` snapshot **does not prove a Java bug**: correlate with throughput, network, reply size, JVM CPU/GC, and changes over time.

### 11.2. High qbuf Can Suggest Large or Unprocessed Requests

If the input buffer is large, inspect:

- Excessively deep pipelining.
- Very large request payloads.
- Server busy executing heavy commands.
- Client sending faster than Redis drains temporarily.

Do not assume high `qbuf` is an attack; inspect ACL users, origin, command patterns, and safe metrics.

### 11.3. Client Memory Is Not Key Memory

`INFO memory` and `INFO clients` help distinguish dataset size from client buffer overhead. A Redis process with a small dataset can still have high RSS due to output buffers, replication buffers, fragmentation, and background tasks.

## 12. CLIENT LIST TYPE and ID: Narrowing Observation Scope

Some Redis versions support filtering:

```redis
CLIENT LIST TYPE normal
CLIENT LIST TYPE pubsub
CLIENT LIST TYPE master
CLIENT LIST TYPE replica
```

And in supported versions:

```text
CLIENT LIST ID 17
```

**Check `COMMAND INFO CLIENT` or your version's documentation** before relying on `TYPE`/`ID` syntax. Tokens, connection types, or filter support can vary across versions and implementations.

### 12.1. TYPE Does Not Mean Key Data Type

`TYPE pubsub` refers to the **connection type**, not Pub/Sub key types. `TYPE replica` filters replication-related connections on that server; it does not mean the server itself is a replica—a primary node holds connections to its replicas.

### 12.2. CLIENT LIST Runs Per Node

In a three-primary Cluster where each node has 200 normal connections, running `CLIENT LIST TYPE normal` on one primary does **not** return 600 lines for the whole cluster. Observe all nodes via centralized monitoring or query each authorized node and label with node ID/role when aggregating.

## 13. Naming Connections to Simplify Java Debugging

An unnamed Java connection easily blends in with hundreds of other connections. Redis supports:

```redis
CLIENT SETNAME orders-api-reader
CLIENT GETNAME
CLIENT ID
```

`CLIENT SETNAME` applies to the **current connection**. A pool with multiple connections **must manage naming across each connection's lifecycle** if you want all of them named.

### 13.1. Useful Naming Conventions

```text
orders-api-read
orders-api-write
orders-stream-consumer
inventory-cache-worker
redis-observer
```

Names should be stable per service/role, optionally adding shard/instance **if needed and without causing high cardinality**. Never include access tokens, emails, phone numbers, personal request IDs, or secrets in connection names.

### 13.2. name Is Not a Security Identity

Any authorized client can set the same name as another client. Use `name` for observability support, **never** as proof of an authenticated request origin; rely on ACLs, TLS/network policies, and application tracing for security.

### 13.3. Names Can Be Lost on Reconnect

If an old socket closes and Lettuce opens a new socket, the previous name will not persist automatically unless the library/setup reapplies it. A missing name in `CLIENT LIST` after failover can signal a need to check client initialization/reconnect hooks.

## 14. Layer-by-Layer Connection Checks: TCP, TLS, ACL, Redis

"Cannot connect to Redis" can originate at several layers:

```mermaid
flowchart TD
    A["Java application -> Redis endpoint"] --> B["DNS / IP / network route"]
    B --> C["TCP 3-way handshake / port"]
    C --> D["TLS handshake if TLS enabled"]
    D --> E["Redis ACL / AUTH"]
    E --> F["PING / Redis protocol"]
    F --> G["ROLE / INFO / app command"]
    G --> H["Business readiness"]
```

A failure at an earlier layer prevents verifying subsequent layers. For example, a TCP timeout **does not prove Redis ACLs are wrong**; `NOAUTH` means socket and protocol reached Redis, but authentication has not succeeded.

### 14.1. Basic Check Commands

```bash
# In a Redis lab or authorized endpoint.
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16379 ECHO "health-probe"
```

`PING` normally returns `PONG`. For ACL-enabled Redis, use an authorized observer account. Do not equate `PONG` with "application data has recovered."

### 14.2. When Redis Uses Username/Password

```bash
# Redis CLI supports this option in matching versions.
redis-cli -h redis.example.internal -p 6379 \
  --user observer --askpass PING
```

The domain name is illustrative only. `--askpass` avoids typing passwords into command text. Do not embed secrets in `redis://user:password@host` inside logs or public docs; if a URI carries secrets in code, protect it appropriately.

### 14.3. When TLS Is Enabled on the Endpoint

```bash
redis-cli --tls --cacert /path/to/ca.pem \
  -h redis.example.internal -p 6379 \
  --user observer --askpass PING
```

Use proper CA/certificates, hostname verification, and deployment network policies. Never pass `--insecure` just to turn a health check "green" and treat it as a valid production test.

### 14.4. TCP Success Does Not Prove Redis Protocol Success

An open port can still fail due to server overload, TLS mismatch, locked ACLs, `maxclients` saturation, or dataset loading. Verify from the TCP layer all the way to Redis commands rather than stopping at "port open."

## 15. Troubleshooting Table for Common Connection Errors

| Symptom | Suspected Direction | What to Verify |
| --- | --- | --- |
| `Connection refused` | No listener on host/port; immediately rejected | Correct endpoint, Redis process, port mapping/firewall |
| Connect timeout | Network path/route/firewall or unresponsive server | DNS, TCP, network policy, proxy |
| TLS handshake failure | Mismatched TLS mode/cert/CA/SNI | Both ends' config, certificate validity |
| `NOAUTH` | Unauthenticated | ACL user/credentials for the connection path |
| `WRONGPASS` | Authentication failed | Username/password, secret rotation |
| `NOPERM` | Authenticated but lacking command/key permission | ACL categories, key patterns, observer account |
| `LOADING` | Redis is loading its dataset | Logs, `INFO persistence`/loading if permitted |
| `READONLY` | Writing to a replica or a node that changed role | `ROLE`/`INFO replication`, client routing |
| `MOVED` | Cluster slot owned by another node | Cluster topology refresh |
| `ASK` | Temporary redirect during slot migration | Driver handling `ASKING`/migration |
| `TRYAGAIN` | Temporary condition, possibly during resharding | Bounded retry and outcome evaluation |
| Max clients reached | Connection/file descriptor limit | `maxclients`, `connected_clients`, OS FDs |
| `OOM` reply | Write rejected by memory policy | `INFO memory`, `maxmemory-policy` |
| Lost reply after write | Network/reconnect mid-flight | **UNKNOWN outcome**, idempotency/reconciliation |

**Never** treat every error with blind infinite retries. `NOPERM` and `WRONGPASS` require fixing permissions, `CROSSSLOT` requires fixing key design, and `READONLY` requires refreshing role/routing.

## 16. INFO clients: Aggregate Picture Before Inspecting Individual Sockets

`CLIENT LIST` can be very long when thousands of connections exist. Start with `INFO clients` for aggregate counters:

```bash
redis-cli -p 16379 INFO clients
```

Commonly useful fields:

| Field | Interpretation Hint |
| --- | --- |
| `connected_clients` | Current client connections reported by Redis |
| `blocked_clients` | Clients waiting on blocking operations |
| `maxclients` or `CONFIG GET maxclients` | Configured client connection limit |
| `client_recent_max_input_buffer` | Recent high input buffer size |
| `client_recent_max_output_buffer` | Recent high output buffer size |
| `tracking_clients` | Connections using client-side caching/tracking if supported |
| `pubsub_clients` | Pub/Sub client count when provided by version |

Not every Redis version exposes every field. Managed Redis services may restrict certain `INFO`/`CONFIG` commands; missing fields do not mean the server lacks those mechanisms.

### 16.1. connected_clients Rising Continuously: Possible Causes

Possible causes include:

- Application creates a new connection per HTTP request and never closes it.
- Pool opens more connections due to higher concurrency or autoscaling.
- Reconnect storm after a network glitch or failover.
- A service fails to release borrowed connections.
- A load generator is running.
- A proxy or connection management layer altered lifecycle behavior.

**Do not conclude there is a connection leak from a single count increase.** Examine time series, deployment count, connection age, idle distribution, and JVM pool metrics.

### 16.2. Which Part Is Redis vs. Which Part Is the Application?

Rising `connected_clients` shows Redis sees many client sockets. It does not explain why a Java thread is waiting on a pool. Correlate server metrics with:

- Pool active/idle/pending borrow counts if provided by the driver/pool.
- TCP connection and reconnect counts.
- Java thread dumps / async pending commands.
- Replica/Cluster node counts and service instance counts.

## 17. INFO stats: New Connections and Rejected Connections

```bash
redis-cli -p 16379 INFO stats
```

Useful counters:

- `total_connections_received`: total connections accepted since process start, per Redis stats.
- `rejected_connections`: connections rejected under Redis conditions such as reaching the limit.
- `total_commands_processed`: number of Redis commands processed.
- `instantaneous_ops_per_sec`: Redis's current ops/s estimate.
- `total_error_replies`: if supported, helps track aggregate error replies.

### 17.1. Measuring by Delta

```text
new_connections_during_window =
  total_connections_received(t2)
  - total_connections_received(t1)

rejections_during_window =
  rejected_connections(t2)
  - rejected_connections(t1)
```

If Redis restarts, counters reset; collectors must track `uptime_in_seconds`/process identity so negative differences are not misread as harmless.

### 17.2. Signs of Connection Churn

A system with `connected_clients` steady around 500 yet `total_connections_received` growing by tens of thousands per minute is rapidly opening and closing connections. This adds TCP/TLS/auth overhead and can raise latency even when `CLIENT LIST` snapshots look modest.

Conversely, thousands of long-lived connections can be normal for your instance/pool footprint if capacity and limits are explicitly sized.

## 18. blocked_clients: Blocking Does Not Always Mean Redis Is Bottlenecked

Redis supports legitimate blocking commands:

```redis
BLPOP jobs:queue 0
BRPOP jobs:queue 0
XREAD BLOCK 30000 STREAMS jobs:events $
XREADGROUP GROUP workers consumer-1 BLOCK 30000 STREAMS jobs:events >
```

A Redis client waiting for an item or message via a blocking command counts toward `blocked_clients` and carries a flag like `b` in `CLIENT LIST`.

**This can be completely normal operation.** A Streams consumer blocking 30 seconds for events does not mean Redis is slow or Java threads are deadlocked.

### 18.1. When Is blocked_clients Concerning?

- Blocked client count grows unboundedly compared to expected worker count.
- Workers open a new connection for every blocking call without reuse.
- Blocking commands use wrong timeouts without cancellation or shutdown paths.
- Producers stopped sending data, increasing business backlog.
- Non-blocking traffic in the same pool starves because all connections are held by blocking consumers.

### 18.2. Dedicate Separate Connections for Consumers

In Java, consider isolating connections/pools for `BLPOP`/`XREADGROUP BLOCK` away from latency-sensitive `GET`/`SET` paths, depending on your Redis library's model. Blocking operations can tie up connection resources; exact behavior varies across Lettuce, Jedis, and other drivers.

### 18.3. Do Not Run CLIENT UNBLOCK Casually

`CLIENT UNBLOCK` is an administrative command that wakes a blocked client, altering application execution flow. Never run it just to lower `blocked_clients` on a dashboard. First verify whether the connection is a legitimate consumer or genuinely stuck.

## 19. Slow Clients and Output Buffers: When Receivers Fall Behind

A Redis process can execute `PUBLISH` very fast while a Java subscriber processes messages slowly. Unsent reply data can accumulate in the connection's **output buffers**.

### 19.1. Signals to Watch

```bash
redis-cli -p 16379 CLIENT LIST TYPE pubsub
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO memory
```

On supported versions, compare `omem`, `obl`, `oll`, and `tot-mem` across snapshots. If a connection's output buffer grows steadily, examine:

1. Publisher rate versus subscriber processing speed.
2. Network RTT/bandwidth between Redis and the client.
3. JVM CPU/GC pauses or backpressure.
4. Message payload sizes and subscription count.
5. Output buffer limits configured per client class.

### 19.2. client-output-buffer-limit Is a Safeguard, Not Free Bandwidth

Redis provides `client-output-buffer-limit` for applicable client classes. When an output buffer exceeds its threshold, Redis may close the connection to protect server memory.

A subscriber disconnected for hitting buffer limits can **miss Pub/Sub messages** while offline. For events requiring reliable delivery, Redis Streams with ACK/recovery or a durable broker is safer than plain Pub/Sub.

### 19.3. Do Not Use MONITOR as the Default Way to Inspect Slow Clients

`MONITOR` can generate massive output, add server overhead, and expose sensitive payloads. Do not run `MONITOR` long-term in production just to inspect a few connections. Prefer `INFO`/`CLIENT LIST`, metrics, and Java traces.

## 20. Observing Replication Connections

A Redis primary keeps connections dedicated to replicating to replicas. Do not mistake them for leaked HTTP clients:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO replication
redis-cli -p 16379 CLIENT LIST
```

### 20.1. Why Does a Replica Consume Output Buffer Memory?

The primary must stream replication updates to replicas. If a replica or its network link is slow:

- Replication lag can grow.
- Related buffers/backlog usage can grow.
- The replica may require partial or full resync if the link breaks.
- Primary memory pressure and throughput can be impacted.

`CLIENT LIST` helps inspect the socket, while **`INFO replication` is the right tool** for offsets/lag, replica states, and backlog. Never read `omem` alone and conclude "the replica definitely lost data."

### 20.2. Replication Offset Does Not Show Which Keys Are Missing

Between primary and replica, an offset difference is a stream position difference, not a key count. Verifying business data correctness requires protocol-appropriate tests/reconciliation, not just a byte threshold.

### 20.3. WAIT Does Not Turn ROLE into a Durability Check

`WAIT` blocks until replicas ACK the replication offset of prior writes on **that same client connection**. `ROLE`, by contrast, only reports node state and progress as a snapshot; it neither confirms a specific Java operation nor proves AOF fsync.

## 21. Redis Sentinel: Verifying the Right Primary After Failover

With Redis Sentinel, clients may query multiple Sentinel endpoints to locate the primary for the logical name `mymaster`:

```bash
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26380 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26381 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Then verify `ROLE`/`INFO replication` **directly on the new Redis node**. If the client remains connected to the old primary (now a replica), writes can return `READONLY`.

### 21.1. A Failover Has Multiple Milestones

```text
Sentinel detects primary issue
       |
       v
SDOWN / ODOWN / leader election
       |
       v
Replica promoted -> ROLE changes
       |
       v
Sentinel publishes new primary address
       |
       v
Java client reconnects / refreshes endpoint
       |
       v
Business readiness and successful requests resume
```

**ROLE changing to master does not prove all Java clients are serving again.** Measure when requests actually succeed after reconnect and reconcile writes with uncertain outcomes.

### 21.2. Do Not Force Roles Manually During Diagnosis

`REPLICAOF NO ONE` and `SENTINEL FAILOVER` are **topology-modifying** operations, not inspection commands. During network partitions, uncontrolled changes can create split-brain or data divergence. Inspect with `ROLE` and read-only APIs first; change roles only under an approved runbook.

## 22. Redis Cluster: ROLE Is Per Node, Not Cluster-Wide

In Redis Cluster, primaries own different hash slots. `ROLE` on a node returns **that node's** role; `CLIENT LIST` on that node only shows connections to that node.

```mermaid
flowchart LR
    J["Java Cluster-aware client"] --> A["Primary A: slots owned by A"]
    J --> B["Primary B: slots owned by B"]
    J --> C["Primary C: slots owned by C"]
    A --> RA["Replica A1"]
    B --> RB["Replica B1"]
    C --> RC["Replica C1"]
    A -.-> LA["ROLE + CLIENT LIST on A"]
    B -.-> LB["ROLE + CLIENT LIST on B"]
    C -.-> LC["ROLE + CLIENT LIST on C"]
```

### 22.1. Verifying Actual Topology

```bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
```

On supported versions:

```bash
redis-cli -c -p 7000 CLUSTER SHARDS
```

`CLUSTER SHARDS`/`CLUSTER SLOTS` show slot owners. `CLUSTER INFO` reports cluster health. Do not use `ROLE` alone to determine which primary owns `user:{42}:profile`.

### 22.2. MOVED, ASK, and READONLY Mean Different Things

- `MOVED`: slot is owned by another node; the client must update topology/routing.
- `ASK`: temporary redirect during slot migration; the client must handle `ASKING` properly.
- `READONLY`: usually a write sent to a replica or non-writable node.

When a command has an UNKNOWN outcome due to a network timeout, retries must respect idempotency; never treat a redirect or reconnect as proof the earlier command did not execute.

### 22.3. Aggregate Metrics per Primary

A Cluster with 10,000 total connections where 8,000 hit one primary may suffer from routing imbalance or hot slots. Dashboards should include node ID, role, shard/slot-owner, and workload labels rather than showing only **a single total connection count**.

## 23. Java Lettuce: Connecting, ROLE, and INFO in One Probe

The following example demonstrates connecting to **a specific Redis standalone/node** with Lettuce and reading observability signals. It performs no business writes and changes no server configuration.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConnectionInspection {
    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://127.0.0.1:16379");
        try (StatefulRedisConnection<String, String> conn =
                 client.connect()) {
            RedisCommands<String, String> commands = conn.sync();

            commands.clientSetname("redis-observer");
            String pong = commands.ping();
            Object role = commands.role();
            String clientInfo = commands.info("clients");
            String replicationInfo = commands.info("replication");

            System.out.println("PING=" + pong);
            System.out.println("ROLE=" + role);

            // Lab only. In production, parse required fields
            // and export metrics; do not dump full INFO/CLIENT LIST.
            System.out.println(clientInfo);
            System.out.println(replicationInfo);
        } finally {
            client.shutdown();
        }
    }
}
```

**Limitations and notes:**

- Requires a Lettuce dependency compatible with these APIs; test against your project's actual version.
- The endpoint, auth, and TLS setup above are **for lab use only**; production must use secure secrets/configuration.
- `ROLE` returns a data structure; **never** hardcode `toString()` parsing of the Java object for production use.
- `INFO`/`CLIENT SETNAME` may be restricted by ACLs or managed services.
- This code does not automatically handle Sentinel/Cluster failover. In Cluster mode, query and evaluate each node per topology.
- A single successful `PING` does **not** guarantee the system meets SLOs or that data has been fully recovered.

### 23.1. CLIENT LIST from Java

When client APIs and ACLs allow it, `CLIENT LIST` can be invoked through Lettuce or Spring Data Redis. However, the output contains IPs, connection names, ACL users, and operational details: **do not log the raw list in production** or expose raw `addr`/`name` as high-cardinality metric labels.

Extract only diagnostic aggregates—such as connection totals per authorized role/service or high output buffers—and run a dedicated observer collector with least-privilege permissions.

### 23.2. A Debug Connection Is Not the Failing Application Connection

A Java probe opens a **new connection**. It may `PING` successfully while an existing service connection is broken or pointing to an old node. To diagnose real pool issues, instrument **driver connection lifecycle**, timeouts, and actual request routing rather than relying solely on a standalone `RedisClient`.

## 24. Readiness Pattern: From PONG to Workload Suitability

**Liveness** asks whether the process is still running. **Readiness** asks whether the instance should receive the current class of traffic.

### 24.1. A Practical Check Flow

```text
connectivityCheck():
    verify DNS / TCP / TLS / ACL
    if failed -> NOT_READY

    send PING with finite timeout
    if invalid -> NOT_READY

    read ROLE and INFO replication if authorized
    if workload requires writes and endpoint is replica -> NOT_READY
    if replica read workload is not sufficiently synced -> NOT_READY

    if LOADING or transitioning topology -> NOT_READY
    if Cluster slots required and slot coverage unhealthy -> NOT_READY
    if required index/function not ready -> NOT_READY

    verify safe, authorized application conditions
    return READY
```

This is **design pseudocode**. Not every health request needs to run `ROLE`/`INFO`; use caching and sensible metric intervals to avoid creating pointless monitoring load.

### 24.2. Do Not Use a TTL Key as a Simple Readiness Marker

A `GET health:ready` returning `null` may mean the key expired or was evicted, not that Redis lost data. If you need a data invariant, choose a marker/source with an explicit lifecycle and contract; never use `SET health:ok` as a default liveness check because it mutates the dataset and can trigger OOM or replication traffic.

### 24.3. Reading from Replicas Has Specific Requirements

Replica readiness depends on the workload:

| Workload | What Is Needed Beyond PONG? |
| --- | --- |
| Eventual-consistency cache | Replica online, lag within acceptable bounds |
| Strict read-your-write | Read from primary or use another consistency mechanism |
| Streams consumer | Stream/group exists, pending recovery, worker lease/idempotency |
| Redis Cluster client | Slot routing, reachable primary, redirect/failover behavior |
| Search/Vector index | Index/function/module ready, representative query succeeds |

No single `PING` check covers every readiness requirement.

## 25. Connection Pools: Distinguishing Normal Scaling from Leaks

A Java service scaling out instances during autoscaling can substantially increase total `connected_clients`. Do not automatically label that a leak.

### 25.1. Example Expected Connection Calculation

Illustrative **example**:

```text
12 Java service instances
Each instance has a pool of max 16 connections to one Redis node
Max from these pools: 12 × 16 = 192 connections
```

This is merely an **estimate based on assumed settings**, excluding observers, Sentinel, replicas, cluster connections, dedicated blocking-worker connections, or Lettuce's multiplexing behavior (which does not necessarily hold a 16-connection pool). Never treat 192 as a real limit without measuring.

### 25.2. More Reliable Signs of a Leak

- `connected_clients` grows steadily **while instance count and traffic are flat**.
- Many connections share the same name/ACL user, are newly created continuously, and have low `age`.
- Java active pool count grows without dropping, and pending borrowers increase.
- `maxclients` errors or OS file descriptor counts rise.
- After workload finishes, connections do not return to the pooling contract baseline.

### 25.3. What to Do When Approaching maxclients

1. Track `connected_clients` and `total_connections_received` over time.
2. Check `CONFIG GET maxclients` with an authorized account.
3. Compare against OS file descriptor limits and listener configs.
4. Identify which service creates connections via `name`, ACL `user`, and tracing.
5. Fix connection lifecycle, pooling, reconnect loops, or autoscaling behavior.
6. Adjust `maxclients` only after evaluating resource headroom and security.

Raising `maxclients` without fixing a connection leak merely shifts the bottleneck to RAM or file descriptors.

## 26. Combined Monitoring Approach: Dashboards and Alerts

Group metrics by **node/role/shard**, not just global totals.

| Category | Metric/Event | Why It Matters |
| --- | --- | --- |
| Connectivity | Successful `PING`, connect failures, TLS/auth failures | Distinguishes network from Redis protocol |
| Role | Current role, role changes | Detects failovers and stale endpoints |
| Replication | Link status, lag/offset, sync-in-progress | Assesses replica readiness |
| Connections | `connected_clients`, new connections/s | Capacity and connection churn |
| Rejections | `rejected_connections`/s | Near `maxclients` or rejection conditions |
| Blocked | `blocked_clients` | Tracks blocking consumers and pool starvation |
| Buffers | Client output/input memory, high-water marks | Slow consumers and memory pressure |
| Commands | ops/s, errors/s, command latency | Performance and error classes |
| Persistence | loading, AOF/RDB last status | Startup/failover and durability |
| Application | Pool pending, reconnect rate, HTTP p99 | Real user impact |
| Business | Unknown writes, pending reconciliation | Protects correctness after network faults |

### 26.1. Conditional Alert Examples

Do not apply hardcoded thresholds across every Redis deployment. **Alert ideas**:

- `connected_clients / maxclients` enters a danger zone **and** continues rising.
- `rejected_connections` delta > 0 across consecutive windows.
- A subscriber group's output buffer grows steadily alongside disconnects.
- Replica link down or lag exceeds the read workload's SLO.
- Unexpected role change or abnormal Cluster slot coverage.
- Java reconnect storms accompanied by rising API error rates.

Exact thresholds and durations must come from your capacity tests and baselines to avoid noisy alerts during valid deployments or scaling events.

### 26.2. Why Not Poll CLIENT LIST Every Second on Large Clusters?

Fetching thousands or tens of thousands of connections adds noticeable CPU, network, and log volume, and raises the risk of exposing IPs, users, and sensitive metadata. Use `INFO clients` for frequent metric polling, and reserve `CLIENT LIST` for **targeted investigation** or bounded sampling.

## 27. Runbook: Java Reports READONLY After Failover

**Symptom:** Write API returns `READONLY`, yet `PING` still returns `PONG`.

1. Identify the Redis endpoint that **the Java connection is actually using**; record timestamp and node ID if available.
2. Run `ROLE` on that node. If it is `slave`, that explains the write rejection.
3. Check `INFO replication` to identify the new primary or replication link.
4. For Sentinel, query multiple Sentinel endpoints with `SENTINEL GET-MASTER-ADDR-BY-NAME`; for Cluster, check `CLUSTER SHARDS`/topology.
5. Verify whether Lettuce/Jedis has Sentinel/Cluster-aware mode enabled, refreshes topology, and reconnects.
6. Compare old/new connection pools using Java metrics; ensure stale sockets pointing to the old role are discarded.
7. Evaluate writes whose replies were lost during failover: use idempotency/reconciliation—never blindly retry `INCR`/`XADD`.
8. Verify API reads/writes actually return to READY and error rates normalize.

**Do not:** force a replica to accept writes or manually run `REPLICAOF NO ONE` just to clear `READONLY`. Modifying topology recklessly can cause data divergence.

## 28. Runbook: connected_clients Rises Rapidly, Java Timeouts

**Symptom:** Service experiences intermittent timeouts; `INFO clients` shows rising connected clients, and `CLIENT LIST` shows many new connections.

1. Track `INFO clients`/`INFO stats` over time to compute new connections/s and rejections/s.
2. Check `CONFIG GET maxclients`, OS FD limits, and cgroup memory.
3. Use `CLIENT LIST` with appropriate filters to inspect `name`, `user`, `addr`, and `age` of the connections.
4. Verify whether a recent deployment, autoscaling event, load test, or reconnect storm occurred.
5. Inspect the Java connection pool: active, idle, borrow wait, release behavior, connection creation, and retries.
6. If one Cluster node accumulates connections, check slots/hot keys, topology, and routing.
7. If output buffers are growing, inspect slow subscribers/replicas rather than assuming only a pool leak.
8. Throttle/limit reconnects and fix lifecycle bugs; adjust capacity only after identifying root cause.
9. Verify `rejected_connections` and p99 drop, and connection counts return to baseline.

**Do not:** run `CLIENT KILL TYPE normal` or `CLIENT PAUSE` in production just to lower counts; those commands can fail business requests and trigger worse reconnect storms.

## 29. Runbook: blocked_clients Rises While Redis Still Returns PONG

**Symptom:** `blocked_clients` increases continuously while Redis command CPU remains low.

1. Read `CLIENT LIST` to inspect `flags`/`cmd`; check whether `BLPOP`, `XREAD`, or `XREADGROUP` connections belong to legitimate workers.
2. Check producer/consumer counts, consumer groups, and Stream lag/backlog/PEL if using Streams.
3. Review blocking timeouts and Java shutdown/cancellation handling.
4. Separate connection budgets for blocking consumers from latency-sensitive `GET`/`SET`.
5. If no new events are arriving, blocked connections **may be working by design**, not a server deadlock.
6. If orphaned connections without owners remain, follow a documented connection-management procedure with verified ID/owner details and clear intervention policy.

Never interpret `blocked_clients=100` as "100 Redis server threads are locked." Redis blocking commands represent client/protocol waiting, not 100 concurrent CPU-bound server tasks.

## 30. Isolated Lab: ROLE and CLIENT LIST on Standalone Redis

This lab is strictly for hands-on practice on a personal machine/VM with Docker and Redis CLI. **Do not run configuration or deletion commands in production**, and do not create extra files in the module workspace being authored.

### 30.1. Start Local Lab Redis

```bash
docker run -d --name redis-observe-002 \
  -p 127.0.0.1:16379:6379 \
  redis:7.4 redis-server \
    --appendonly no --save ""
```

`redis:7.4` is an illustrative tag for Redis 7.x, not a claim that it is the latest version. Because the lab disables persistence, restarting it loses test data.

Verify:

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO replication
```

### 30.2. A Named Client and ID

Open a separate interactive session:

```bash
redis-cli -p 16379
```

Inside the session:

```redis
CLIENT SETNAME lab-reader
CLIENT GETNAME
CLIENT ID
PING
GET lab:obs:002:key
```

Open another terminal and run:

```bash
redis-cli -p 16379 CLIENT LIST
redis-cli -p 16379 INFO clients
```

Find the connection with `name=lab-reader` and compare `id`, `age`, `idle`, and `cmd`. When the `lab-reader` session closes, that connection disappears from a subsequent `CLIENT LIST` snapshot.

### 30.3. Observing a Legitimate Blocked Client

Open another terminal:

```bash
redis-cli -p 16379 XREAD BLOCK 30000 \
  STREAMS lab:obs:002:events '$'
```

During the 30-second wait for an event, in another terminal run:

```bash
redis-cli -p 16379 INFO clients
redis-cli -p 16379 CLIENT LIST
```

You should see `blocked_clients` and flag `b` reflect the blocked client until `XREAD` completes. Results depend on timing, other lab clients, and Redis version. To produce an event:

```bash
redis-cli -p 16379 XADD lab:obs:002:events '*' type CREATED id evt1
```

After the client receives the message or times out, observe `blocked_clients` drop. **Do not use `CLIENT UNBLOCK`** before understanding blocking behavior in a real environment.

### 30.4. Observing a Pub/Sub Connection

Open a subscriber terminal:

```bash
redis-cli -p 16379 SUBSCRIBE lab:obs:002:channel
```

In another terminal:

```bash
redis-cli -p 16379 CLIENT LIST TYPE pubsub
redis-cli -p 16379 PUBLISH lab:obs:002:channel hello
```

Observe the Pub/Sub connection, `sub`, and subscriber behavior when a message arrives. Close the subscriber and `PUBLISH` again to see that Pub/Sub does not replay messages for offline clients.

### 30.5. Clean Up Only Lab Resources

```bash
docker stop redis-observe-002
docker rm redis-observe-002
```

Run this only when certain you created the container and it holds only test data. Never run `FLUSHALL` or `CLIENT KILL` on shared Redis instances to "clean up" a lab.

## 31. Optional Lab: Primary and Replica

To observe differences between primary and replica `ROLE`, use an isolated Docker network when permitted:

```bash
docker network create redis-role-lab

docker run -d --name redis-role-primary \
  --network redis-role-lab \
  -p 127.0.0.1:16381:6379 \
  redis:7.4 redis-server --appendonly no --save ""

docker run -d --name redis-role-replica \
  --network redis-role-lab \
  -p 127.0.0.1:16382:6379 \
  redis:7.4 redis-server \
    --replicaof redis-role-primary 6379 \
    --appendonly no --save ""
```

Verify:

```bash
redis-cli -p 16381 ROLE
redis-cli -p 16382 ROLE
redis-cli -p 16381 INFO replication
redis-cli -p 16382 INFO replication
redis-cli -p 16381 CLIENT LIST
```

On the primary, `ROLE` is expected to return `master` with the corresponding replica list. On the replica, it should return `slave`, the primary address, and the link status after synchronization.

**Note:** there is no Sentinel in this lab, so **there is no automatic failover**; it is strictly for observing replication. Do not stop the primary expecting the replica to promote itself. Clean up when finished:

```bash
docker stop redis-role-replica redis-role-primary
docker rm redis-role-replica redis-role-primary
docker network rm redis-role-lab
```

Delete only the lab network and containers, never touching production resources.

## 32. Safety and Security Checklist for Connection Observation

`CLIENT LIST` can expose IP addresses, service names, ACL users, recent commands, and sensitive operational metadata. Dashboards and debug reports must enforce:

1. **Least-privilege observer accounts**, never unconditional root/admin credentials.
2. **TLS/auth** per policy; no plaintext over untrusted networks.
3. **Never log passwords, access tokens, raw PII**, or entire `CLIENT LIST` dumps into shared logs.
4. Do not use client IPs, raw connection IDs, or Redis keys as unbounded metric labels.
5. Use aggregated `INFO` for polling, and `CLIENT LIST` for targeted investigations.
6. Do not run `MONITOR` long-term without evaluating overhead and security.
7. Never run `CLIENT KILL`, `CLIENT PAUSE`, `CONFIG SET`, or `REPLICAOF` as an "observation" step.
8. Record timestamp, node ID, role, Redis version, and endpoint when sharing evidence.
9. Restrict retention and read permissions for logs containing internal topology details.
10. Separate **node-specific** results from **cluster-wide** conclusions to avoid misinterpretation.

### 32.1. Observation Must Not Make Things Worse

When Redis has tens of thousands of connections and output buffers near limits, polling `CLIENT LIST` continuously and dumping everything to logs adds significant load. Start with aggregate metrics, limit detailed query frequency, and target only the relevant node.

## 33. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`PING` returning `PONG` means the service is ready for writes." | It could be a replica or lack business readiness |
| "`ROLE` changes a node into primary." | `ROLE` is read-only |
| "`ROLE=master` means Redis fsynced every write." | Role is distinct from durability |
| "`ROLE=slave` means the process is dead." | The node is acting as a replica |
| "`ROLE` returning `master` on one node means the Cluster is healthy." | It only reflects the queried node |
| "The Sentinel leader is the Redis primary." | Sentinel coordinates; a Redis replica gets promoted |
| "A replication offset difference of 100 means 100 missing keys." | Offsets measure stream position |
| "A connected replica is caught up." | Must inspect lag and sync state |
| "`CLIENT LIST` lists every client across the Cluster." | Only connections to the queried node |
| "`CLIENT LIST` is a history of all connections." | It is a current snapshot only |
| "`CLIENT id` is the OS file descriptor." | `id` differs from `fd` |
| "Large `age` means a connection leak." | Long-lived pool connections can be normal |
| "Large `idle` means a broken socket." | Could be an idle pool connection or subscriber |
| "`flags=b` means Redis CPU is blocked." | Blocking commands can be intentional by design |
| "`cmd=get` proves every prior command was `GET`." | Only indicates a recent command |
| "`addr` is always the JVM's real IP." | It may be a proxy or NAT address |
| "`name` is a trusted authentication identity." | Client name is optional and not authentication |
| "High `omem` in `CLIENT LIST` is definitely a Redis bug." | Could be a slow subscriber or slow network |
| "Low `connected_clients` means no connection churn." | Connections could be opening and closing rapidly |
| "`maxclients` errors just need a higher limit." | Must inspect FDs, RAM, and leaks |
| "`NOAUTH` means TCP cannot connect." | TCP/protocol reached Redis; authentication is required |
| "`READONLY` only needs a retry on the same connection." | Connection may point to an old node after failover |
| "`CLIENT KILL` is a harmless inspection command." | It drops client connections with business impact |
| "`MONITOR` is always safe to leave on." | Can be heavy and leak payloads |
| "`INFO clients` completely replaces `CLIENT LIST`." | Aggregate metrics omit per-connection detail |
| "`CLIENT LIST` completely replaces `INFO replication`." | Replication state and lag need dedicated inspection |
| "A new `RedisClient` probe returning `PONG` proves the old service pool is healthy." | The probe opens a separate connection |
| "Cluster `MOVED` is the same as `READONLY`." | Slot redirect differs from read-only role |
| "If `PONG` succeeds, retrying `INCR` indefinitely is safe." | Previous write outcome may be `UNKNOWN` |

## 34. Review Questions and Practice Exercises

1. What question does `ROLE` answer? Does it change a Redis node's role?
2. What are the three common leading values of `ROLE`? Which historical response name still appears?
3. On a primary, what information can `ROLE` return besides the string `master`?
4. How does the replication offset differ from key count or command count?
5. On a replica, what do the primary address and link state help diagnose?
6. If a replica reports `connected` yet still lags, does `ROLE` prove it is ready for strict read-after-write?
7. When querying `ROLE` on Sentinel, why should the output not be interpreted as a Redis dataset server's role?
8. When failover occurs, why does `ROLE` at time t1 not guarantee the role at time t2?
9. Which node does `CLIENT LIST` read from? Can it list clients on other Cluster nodes?
10. Distinguish `id`, `fd`, `addr`, and `laddr` in `CLIENT LIST`.
11. Why might `addr` belong to a NAT/proxy rather than the failing JVM?
12. How does a large `age` differ in meaning from a large `idle`?
13. Is a connection with `flags=b` and `cmd=xreadgroup` necessarily an error?
14. What do `sub`, `psub`, and `ssub` indicate?
15. How do `qbuf` and `omem` differ in data direction?
16. If a Pub/Sub subscriber's `omem` grows continuously, which three causes would you check?
17. Why does `cmd=get` not replace a full audit log?
18. Does `CLIENT LIST TYPE pubsub` refer to Redis key data types?
19. How does `CLIENT SETNAME` help debug Java pools, and why can names disappear after a reconnect?
20. Why can a client name never replace ACL authentication?
21. How does a successful `PING` differ from Java workload readiness?
22. Outline the steps to distinguish TCP failure, TLS failure, `NOAUTH`, and `NOPERM`.
23. When does `READONLY` appear after a Sentinel failover, and what should be done?
24. In Redis Cluster, why are `CLUSTER SHARDS`/`CLUSTER SLOTS` needed in addition to `ROLE`?
25. How does `connected_clients` differ from `total_connections_received`?
26. Analyze a scenario where `connected_clients` stays steady while `total_connections_received` grows rapidly.
27. Which signals are more reliable than high `age` for detecting a connection leak?
28. Under what scenario can `blocked_clients` rise while the system is completely healthy?
29. Why should `CLIENT UNBLOCK` not be run solely to improve a dashboard?
30. When `rejected_connections` rises, which configs and resources must be inspected?
31. A Redis process uses high RAM despite a small dataset: how can `CLIENT LIST` help investigate?
32. A Java probe opens a new connection and receives `PONG`; why does that not prove the service's connection pool is healthy?
33. Name three JVM metrics that should be paired with `INFO clients`.
34. Why must role and connection counts be measured **per primary** in Redis Cluster?
35. Design an alert combining `connected_clients`, `maxclients`, `rejected_connections`, and reconnect rate.
36. Why should you avoid polling the full `CLIENT LIST` every second in production with tens of thousands of connections?
37. Set up a two-node Redis lab: observe `ROLE` on primary and replica, then cross-check with `INFO replication`.
38. Set up an `XREAD BLOCK` lab and compare `blocked_clients` before, during, and after the command.
39. Design a runbook to handle Java `READONLY` after failover without manually forcing roles.
40. Design a runbook for rapidly growing Pub/Sub output buffers, considering message loss and Streams.
41. Identify the limitations of `ROLE`/`CLIENT LIST` when assessing RPO/RTO and the outcome of a timed-out write.
42. Build readiness checklists for an eventual-consistency cache reader service versus a business-data writer service; how do the two checklists differ?

**Key Takeaway:** `ROLE` answers **which role this Redis process currently holds**, while `CLIENT LIST` answers **which connections are currently attached to that exact process at query time**. `ROLE` does not trigger failover, and replication offsets do not guarantee fsync; `CLIENT LIST` is neither a full history nor a Cluster-wide list. Combine `PING` with `INFO replication`, `INFO clients`, `INFO stats`, client buffers, and Java metrics to distinguish network/TLS/ACL errors, node role changes, replica lag, connection churn/leaks, blocked consumers, and slow subscribers. Observe by exact node/role/shard, classify timed-out writes as `UNKNOWN`, and define readiness by business requirements; **never treat `PONG`, `ROLE=master`, or low `connected_clients` as proof of full system recovery**.
