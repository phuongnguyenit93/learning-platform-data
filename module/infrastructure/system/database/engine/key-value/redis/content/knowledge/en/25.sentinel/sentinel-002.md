# Monitoring Primaries, Replicas, and Peer Sentinels in Redis

A Java service using Redis can run fine with a single primary, but what happens if the primary stops responding while thousands of learners are logging in or accessing lessons? Simply adding a replica is not enough: the application also needs to know **which primary is currently valid**, whether replicas are keeping up, and when to coordinate a role switch. **Redis Sentinel** provides **monitoring, notification, configuration discovery, and failover coordination** for a Redis primary–replica model without Redis Cluster.

This lesson focuses on one specific task: **how does Sentinel monitor primaries, replicas, and peer Sentinels?** We will distinguish network signals from data status, explain `SDOWN`/`ODOWN`, quorum, vote majority, replica and peer Sentinel discovery via Redis, read the commands `SENTINEL MASTER`, `SENTINEL REPLICAS`, `SENTINEL SENTINELS`, `SENTINEL CKQUORUM`, and `INFO sentinel`, and then practice on five independent Redis containers.

The content belongs to the **Sentinel** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, connecting to replication, caching, Java clients, networking, and performance diagnostics. After this lesson, you should know **who a Sentinel is monitoring**, **why it suspects the primary is dead**, **whether other Sentinels agree**, **whether a replica is suitable for reads or as a failover candidate**, and **what to observe when the environment changes**.

**Key principle:** Sentinel monitors and coordinates **availability**, and does not automatically turn asynchronous Redis replication into synchronous transactions or guarantee zero data loss.

## 1. Topology: Sentinel Is Neither a Primary Nor a Replica

Consider a Redis deployment:

```mermaid
flowchart TD
    J["Java application"] -->|"Query current primary"| S1["Sentinel S1 :26379"]
    J -->|"SET / INCR / GET"| P["Redis primary :6379"]
    P -->|"Replication stream"| R1["Replica R1 :6379"]
    P -->|"Replication stream"| R2["Replica R2 :6379"]
    S1 -.->|"PING / INFO"| P
    S1 -.->|"PING / INFO"| R1
    S1 -.->|"PING / INFO"| R2
    S1 <-.->|"HELLO / consensus check"| S2["Sentinel S2 :26379"]
    S1 <-.->|"HELLO / consensus check"| S3["Sentinel S3 :26379"]
```

| Component | Role | Common port |
| --- | --- | --- |
| Redis primary | Accepts and executes write commands; sends replication stream | `6379` |
| Redis replica | Receives stream from primary, often serves reads | `6379` |
| Redis Sentinel | Monitors Redis nodes, exchanges state, decides/coordinates failover, provides primary discovery | `26379` |
| Java client | Sends data commands to Redis; queries Sentinel to locate primary when needed | Per connection |

**Sentinel is a Redis process running in Sentinel mode**, not a replica with a special name. You do not store business keys with `SET` on the Sentinel port and expect them to replicate to the primary; data queries must be sent to Redis data nodes.

One Sentinel can monitor **multiple different primary group names**. Each group is identified by a logical name such as `learning-primary`; from there, Sentinel discovers the replicas and peer Sentinels associated with that group.

## 2. What Problems Does Sentinel Solve and Not Solve?

Four frequently used capabilities:

1. **Monitoring:** periodically checks whether the primary, replicas, and peer Sentinels are reachable.
2. **Notification:** emits events when roles, reachability, or consensus state change.
3. **Automatic failover:** when conditions are met, Sentinels coordinate to select a replica as the new primary.
4. **Configuration provider:** clients can query the primary address currently recognized by Sentinel.

Things **Sentinel does not guarantee on its own**:

- Default Redis replication remains **asynchronous**; the primary can acknowledge a write before a replica receives it.
- Sentinel is **not** a proxy load balancer that automatically migrates all open TCP connections to the new primary.
- Sentinel does **not** create backups, prevent operators from accidentally deleting keys, or replace AOF/RDB.
- Sentinel does **not** solve cross-Redis–PostgreSQL transactions, exactly-once delivery, or idempotency.
- A healthy network `PING` result **does not prove replica data has caught up to the offset**.
- Running three Sentinels **on the same physical machine** does not provide fault tolerance against losing that machine.

For Redis Cluster, topology and failover coordination differ from Sentinel. Do not deploy both just to add "multiple layers of protection" without understanding their roles and system support.

## 3. Declaring the Monitored Primary and Quorum

In a Sentinel configuration file, a common declaration is:

```conf
port 26379
sentinel monitor learning-primary 10.0.0.10 6379 2
sentinel down-after-milliseconds learning-primary 10000
sentinel failover-timeout learning-primary 60000
sentinel parallel-syncs learning-primary 1
```

These are **illustrative values**: the IP `10.0.0.10` must be replaced with the actual primary address, with appropriate port, permissions, and network security settings. The name `learning-primary` is the **primary group name** used by clients for discovery and does not have to match a Docker hostname or DNS name.

Syntax:

```text
sentinel monitor <master-name> <primary-ip-or-hostname> <port> <quorum>
```

Meaning of each parameter:

| Parameter | Meaning | Common mistake |
| --- | --- | --- |
| `learning-primary` | Logical name of the monitored Redis group | Java queries the wrong name and cannot find the primary |
| Address/port | Starting point for Sentinel to locate the primary | Incorrect DNS/NAT preventing Sentinel from connecting |
| `quorum 2` | Number of Sentinels that must agree the primary is down to reach objective down | Thinking quorum is the number of replicas |
| `down-after-milliseconds 10000` | Threshold before a primary/node is considered unresponsive | Setting too low, causing false judgments on slow networks |
| `failover-timeout 60000` | Timing parameter related to failover phases/retries | Misinterpreting as guaranteed failover completion time |
| `parallel-syncs 1` | Number of replicas allowed to resync with the new primary concurrently during a failover phase | Mistaking for client connection count to replicas |

**The Sentinel configuration file must be writable by Sentinel itself.** Sentinel updates information about replicas, peers, epochs, and the new primary in the configuration file during operation. A read-only config file can prevent Sentinel from functioning properly or persisting state across topology changes.

### What is the minimum number of Sentinels?

In production, a common setup is **at least three Sentinels across three independent failure domains**, such as three different machines or zones, with quorum 2. Three Sentinel processes on one host are only for labs, **not production HA**.

Do not set quorum equal to the number of replicas: **quorum is the number of Sentinels confirming the primary's down state**, not the number of Redis data copies.

## 4. Sentinel Gathers Information via PING, INFO, and HELLO

Sentinel does not inspect nodes only once at startup. It continuously probes nodes and exchanges information.

| Mechanism | Target | Key information | Typical cadence |
| --- | --- | --- | --- |
| `PING` | Primary, replicas, other Sentinels | Whether the node responds validly; detects unstable connections | Roughly every second |
| `INFO` | Redis primary and replicas | Role, upstream, replica list, replication fields | Roughly every few to ten seconds depending on state |
| `__sentinel__:hello` channel | Redis primary/replicas and Sentinels watching the same master | Sentinel introduction, config, address/epoch, and peer discovery | Periodic, typically every few seconds |
| Sentinel peer protocol | Peer Sentinels | Queries down assessments, coordinates leader election/failover | When consensus and coordination are needed |

The intervals above are **rough guidance to understand the system**, not an exact scheduling SLA. Exact cadences depend on Redis version, connection state, event loop, and load.

```mermaid
flowchart TD
    S["Sentinel S1"] -->|"PING"| P["Primary"]
    S -->|"INFO"| P
    P -->|"INFO: replicas / role"| S
    S -->|"HELLO via Redis pub/sub"| H["__sentinel__:hello"]
    H -->|"Peer discovery"| S2["Sentinel S2"]
    S2 -->|"PING / down judgment info"| S
```

### What does a successful PING mean?

A valid response indicates **the endpoint is answering**, and does not guarantee:

- the node has the expected primary role;
- the replica has received all new data;
- the node's AOF has been `fsync`ed;
- a Java request sent to that node will succeed for every command;
- all other Sentinels see that same node.

You must combine **PING + role + INFO replication + peer Sentinels' views** for operational assessment.

## 5. Monitoring the Primary: Liveness Signals and SDOWN

Sentinel checks the primary at its known address/port. If the node fails to return a valid response within `down-after-milliseconds`, Sentinel can mark it **SDOWN — Subjectively Down** (down according to **that Sentinel's local judgment**).

```text
S1 PING primary -> timeout
S1 PING primary -> timeout
... exceeds down-after-milliseconds ...
S1 marks primary: s_down

However:
S2 may still reach the primary.
S3 may still reach the primary.
```

One Sentinel seeing the primary down **is not enough** to conclude the primary is truly dead. For example, only the network path between S1 and the primary might be broken, while Java and S2 continue writing normally.

### What does down-after-milliseconds measure?

`sentinel down-after-milliseconds learning-primary 10000` represents a threshold of roughly **10 seconds** without receiving an acceptable response. This is not replica lag in milliseconds, not data TTL, and does not mean "failover is guaranteed to complete after 10 seconds."

Too low a threshold causes false detections when:

- Redis or the OS experiences CPU pauses/GC/stop-the-world stalls from surrounding infrastructure;
- the network has packet loss or temporary latency spikes;
- the primary is blocked by long scripts/commands;
- Sentinel or the node is under heavy load and the event loop cannot keep up.

Too high a threshold delays detecting a real outage. The choice must be based on latency, jitter, connectivity, load, and the application's recovery time objectives.

## 6. Monitoring Replicas: Discovery, Link State, and Candidacy

Sentinel **does not necessarily require manual configuration of every replica**. It can discover replicas through `INFO` from the primary and continue monitoring them.

```text
Primary INFO replication:
  connected_slaves:2
  slave0:ip=10.0.0.11,port=6379,...
  slave1:ip=10.0.0.12,port=6379,...

Sentinel learns of two additional replicas to monitor,
checking their roles, connectivity, and sync state.
```

Sentinel needs to know about each replica:

1. **Is it still reachable?** `PING` or response timing.
2. **Which primary is it following?** `INFO replication`, upstream hostname/port.
3. **Is it performing a full synchronization?** Sync status.
4. **What are its replication offset and link status?** From `INFO` and node observation.
5. **Is it eligible as a failover candidate?** Reachability, data freshness, priority, and leader selection conditions.

A replica with `master_link_status:up` **does not automatically satisfy read-your-writes**. It can still lag by some bytes in the replication stream. Likewise, Sentinel knowing a replica exists does not prove that replica holds a complete snapshot at every moment.

### How Sentinel inspects replicas

On the Sentinel port:

```redis
SENTINEL REPLICAS learning-primary
```

This command returns the list and metadata of replicas that Sentinel **currently knows** for the master group. Fields may include `name`, `ip`, `port`, `flags`, `master-link-status`, `slave-priority`, and `slave-repl-offset`, depending on version.

### Does a disconnected replica make the primary ODOWN?

**No.** ODOWN is an objective judgment used for the **monitored primary** after reaching quorum; replicas and peer Sentinels can be marked down locally by a Sentinel, but they do not go through the same ODOWN/leader-election workflow reserved for the primary.

That is why you can see a replica marked `s_down` in `SENTINEL REPLICAS` while the primary stays up with no failover occurring.

## 7. How Does Sentinel Monitor Other Sentinels?

Sentinels monitoring the same master group can **discover each other automatically** by periodically publishing messages on the Redis `__sentinel__:hello` channel of the primary/replicas. They use metadata in hello messages to learn each peer's Sentinel ID, address, port, epoch, and view of the current configuration.

```text
S1 ---- publish HELLO ---> Redis primary/replica
S2 <--- receive HELLO ---- Redis primary/replica

S2 learns S1's address/ID.
S2 also publishes HELLO so S1 discovers S2.
S3 joins -> other Sentinels gradually discover it through exchanges.
```

Because of this, a new Sentinel typically only needs to be configured with **the primary to monitor**, rather than manually listing every other Sentinel. After an exchange interval, it can see its peers.

### Conditions for proper discovery

- Sentinel can connect to the primary or replicas sharing the hello channel.
- Peers advertise addresses/ports **reachable from one another**.
- DNS/IP/port/TLS and auth/ACL are configured consistently.
- Sentinels actually monitor **the same master group** from compatible perspectives.
- Network paths are not broken by NAT/Kubernetes routing that renders advertised addresses unusable.

In Docker, Kubernetes, or multi-layered networks, Sentinel may advertise a **container IP** or port unreachable from outside. In that case, peer discovery or client discovery can fail even when processes still answer `PING` inside containers.

### Commands to inspect peer Sentinels

```redis
SENTINEL SENTINELS learning-primary
SENTINEL MYID
```

`SENTINEL SENTINELS` returns **the other Sentinels known by the queried Sentinel**, excluding itself. `SENTINEL MYID` displays the ID of the queried Sentinel. With three healthy Sentinels, querying S1 typically shows **two peers** once discovery converges.

Do not interpret "S1 knows S2" as "S2 and S1 always communicate well" or "S2 is voting in agreement"—check pings, flags, epochs, and link status.

## 8. SDOWN, ODOWN, and Quorum: Three Sentinels Can Disagree

**SDOWN** is an **individual** Sentinel's judgment that a node has been unresponsive long enough. **ODOWN — Objectively Down** is an assessment that the **primary** is down according to a **quorum** of Sentinels.

```mermaid
flowchart TD
    A["Sentinel S1 receives no response from primary"] --> B{"Exceeded down-after-milliseconds?"}
    B -->|"No"| C["Continue monitoring"]
    B -->|"Yes"| D["S1: SDOWN"]
    D --> E["Query peer Sentinels"]
    E --> F{"Sentinels judging primary down meet quorum?"}
    F -->|"No"| G["S1 may remain SDOWN, not yet ODOWN"]
    F -->|"Yes"| H["Primary ODOWN according to S1"]
    H --> I["Check leader election / majority vote conditions for failover"]
```

Example with three Sentinels **S1, S2, S3**, `quorum=2`:

| Perspective | Assessment | Eligible for ODOWN? |
| --- | --- | --- |
| Only S1 sees primary unresponsive | S1: SDOWN; S2/S3 still see up | **Not yet** |
| S1 and S2 both see primary down | At least 2 down assessments | **ODOWN possible** |
| S1, S2, S3 all see down | Quorum 2 met | **ODOWN possible** |
| Only S1 lost network to primary while S2/S3 stay connected | S1's isolated network fault | Should not rush to switch primary |

Quorum is a **count of opinions** needed for an objective assessment, not a percentage of data nodes and not the number of replicas that have caught up.

### ODOWN does not guarantee failover success

ODOWN is a condition related to Sentinels confirming the primary is down. **To perform a failover**, Sentinel also needs **authorization from a majority of Sentinels** in an epoch, an eligible replica, and sufficient network connectivity.

Therefore, you can see ODOWN without failover progressing due to failure to elect a leader, lost peers, lack of eligible replicas, or connection errors. Do not equate a `+odown` event with "the new primary is ready."

## 9. Quorum Differs from Majority Vote to Elect a Leader

This is an important consideration when designing the **number of Sentinels**:

| Known Sentinels | Configured quorum | Opinions sufficient for ODOWN | Minimum majority for failover authorization |
| ---: | ---: | ---: | ---: |
| 3 | 2 | 2 | 2 |
| 5 | 2 | 2 | 3 |
| 5 | 3 | 3 | 3 |
| 5 | 4 | 4 | 3, but must still meet the quorum condition |

For example, **five Sentinels, quorum=2**: two Sentinels agreeing the primary is down can suffice for ODOWN from the relevant perspective, **but two votes do not meet the 3/5 majority to authorize a failover**. A safe design must satisfy **both quorum and leader election mechanics**; a low quorum does not bypass the majority requirement.

### Why is an odd number of Sentinels recommended?

Three or five Sentinels distributed across multiple hosts/zones help avoid tie votes during a partition incident. Using two Sentinels with quorum 2 means losing one Sentinel can leave the system **without enough quorum or majority**, making automatic failover difficult.

### What question does CKQUORUM answer?

```redis
SENTINEL CKQUORUM learning-primary
```

This command checks whether the queried Sentinel has enough available Sentinels to reach the **quorum and majority required for failover** under its current config and view. It can report `OK` or an error regarding the number of usable Sentinels.

**CKQUORUM OK does not mean the primary is down, does not mean failover just succeeded, and does not prove replicas have fsynced data.**

## 10. Essential Sentinel Commands When Monitoring

The following commands are sent to the **Sentinel port**, e.g., `redis-cli -p 26379`, not the Redis data node port `6379`:

```redis
PING
INFO sentinel
SENTINEL MASTERS
SENTINEL MASTER learning-primary
SENTINEL REPLICAS learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
SENTINEL CKQUORUM learning-primary
SENTINEL MYID
```

| Command | Question answered |
| --- | --- |
| `INFO sentinel` | How many master groups is Sentinel monitoring, and what is the overall status? |
| `SENTINEL MASTERS` | Which primary groups does this Sentinel know? |
| `SENTINEL MASTER name` | How does Sentinel currently assess a specific primary? |
| `SENTINEL REPLICAS name` | Which replicas are known, and what is each replica's state/metadata? |
| `SENTINEL SENTINELS name` | Which peer Sentinels are known? |
| `SENTINEL GET-MASTER-ADDR-BY-NAME name` | What primary address does the queried Sentinel currently recognize? |
| `SENTINEL CKQUORUM name` | Is it possible to reach quorum and failover authorization? |
| `SENTINEL MYID` | What is the ID of the queried Sentinel? |

### A note on perspective

**These commands return the queried Sentinel's view at that moment.** During a network partition or right after a topology change, S1 and S2 may return different results. To investigate, collect data **from multiple Sentinels**, noting source node and measurement timestamp, rather than taking a single result and assuming cluster-wide consensus.

`SENTINEL GET-MASTER-ADDR-BY-NAME` helps clients **discover the endpoint**; it is not a proxy that automatically redirects existing Java TCP connections attached to the old primary over to the new primary.

## 11. Reading SENTINEL MASTER and INFO sentinel

`SENTINEL MASTER learning-primary` returns a field–value structure describing the master group. Fields you may encounter:

| Field | Meaning when monitoring |
| --- | --- |
| `name` | Logical master name |
| `ip`, `port` | Primary endpoint Sentinel currently believes is correct |
| `flags` | Role/state indicators such as master, s_down, o_down, disconnected |
| `num-slaves` | Number of replicas Sentinel knows |
| `num-other-sentinels` | Number of peer Sentinels known (excluding itself) |
| `quorum` | Configured ODOWN threshold |
| `down-after-milliseconds` | Suspected-down threshold |
| `failover-timeout` | Failover timing parameter |
| `parallel-syncs` | Concurrent resync limit after promotion |
| `config-epoch` | Master configuration version/milestone across changes |
| `last-ok-ping-reply` / `last-ping-reply` | Connection probe timing info, depending on version output |

`flags` can contain **multiple comma-separated flags**. Do not write alerts matching the entire string literally against `"s_down"` and miss `"master,s_down,disconnected"`.

### Illustrative INFO sentinel

```text
# Sentinel
sentinel_masters:1
sentinel_tilt:0
sentinel_running_scripts:0
sentinel_scripts_queue_length:0
master0:name=learning-primary,status=ok,address=10.0.0.10:6379,slaves=2,sentinels=3
```

This is an **example**, not a fixed output. Fields may vary by Redis version.

- `sentinel_masters` is the number of master groups this Sentinel monitors.
- `master0:...sentinels=3` may reflect the total Sentinels from the node's view, whereas `num-other-sentinels` in `SENTINEL MASTER` typically **excludes itself**.
- `status=ok` does not replace checking replica offsets and application health.
- `sentinel_tilt` relates to the safety state when Sentinel suspects system clock/scheduler anomalies.

When you need to evaluate replication lag, query the **Redis data nodes** with `INFO replication`; `INFO sentinel` only shows Sentinel's orchestration/monitoring perspective.

## 12. Sentinel Events via Pub/Sub and Logs

Sentinel emits events so monitoring tools can track state changes. Important events:

| Event | Approximate meaning | Observation action |
| --- | --- | --- |
| `+sdown` | A Sentinel marked a node down per its local view | Identify the node and Sentinel perspective |
| `-sdown` | SDOWN judgment cleared | Check network stability, not just one recovery |
| `+odown` | Primary reached ODOWN per quorum | Check leader election and replica status |
| `-odown` | ODOWN state cleared | Verify current primary role |
| `+switch-master` | Sentinel recorded switching the monitored master to a new endpoint | Update topology, verify client reconnect |
| `+sentinel` | New Sentinel discovered | Verify peer, address, and quorum |
| `+slave` | Replica discovered | Check role and link/offset |
| `+tilt` / `-tilt` | Sentinel entered/exited TILT mode | Investigate clock, scheduler, host pauses |

Exact channels/events and payloads depend on version. In a **lab** environment, you can open a separate connection to the Sentinel port:

```redis
PSUBSCRIBE +sdown -sdown +odown -odown +switch-master +sentinel
```

Because `PSUBSCRIBE` keeps the connection in Pub/Sub receive mode, use **a separate CLI session**; do not keep sending `SENTINEL MASTER` on the subscribed session expecting normal command behavior.

**Do not treat Pub/Sub events as a durable event log.** If a listener is offline while an event is published, the event can be lost; upon reconnecting, you must **re-read current state via `SENTINEL MASTER`/`REPLICAS`/`SENTINELS`**, not just wait for the next event.

### What else to check in logs?

- Sentinel ID, master group, endpoints, and old/new states.
- Repeated `+sdown`/`+odown` flaps appearing and disappearing.
- Peer discovery or changes in known Sentinel count.
- DNS, auth, timeout, clock, TILT, and config-rewrite errors.
- Leader election/replica selection phases if an actual failover occurs.

In production, avoid overly broad debug logging if it could capture sensitive network/metadata details. Use a log collector that preserves timestamps, source nodes, and appropriate retention.

## 13. Network Partitions: Sentinels Can See Different Worlds

Suppose primary P is still running, but **the network between P and S1/S2 breaks**. Sentinels S1/S2 may stop receiving PINGs and mark SDOWN; if quorum is met, they can mark P as ODOWN. Meanwhile, clients on another network can still reach primary P.

```text
Network A:  S1, S2, replica R
               X  lost path to P
Network B:  primary P, a group of clients

S1/S2: P appears down
Clients in Network B: P may still be running
```

Sentinel helps elect a new primary under election rules, but **cannot physically shut down the old primary when the two sides cannot communicate**. An isolated old primary can continue accepting writes if applications still send commands to it without other safeguards.

### Operational consequences

1. Do not hardcode the primary endpoint in Java when using Sentinel.
2. Consider `min-replicas-to-write` / `min-replicas-max-lag` to restrict certain writes when the primary loses too many replicas, but **do not treat this as an absolute consensus guarantee**.
3. After failover, check the **write path to the new primary**, retries/idempotency, and unreplicated changes.
4. Monitor replica offsets, replication links, and read routing.
5. Evaluate client behavior in each network partition alongside Sentinel topology, not just an isolated `PING`.

### TILT: when Sentinel suspects clock or scheduler anomalies

Sentinel has a **TILT** mechanism to restrict sensitive decisions when it detects abnormal time or scheduler behavior. TILT can occur after host pauses, clock jumps, or severe system overload. When `+tilt` or `sentinel_tilt:1` appears, investigate time, resources, and the environment rather than assuming Sentinel simply "stopped monitoring."

Do not alter system clocks or run `docker pause` on production nodes to reproduce this state.

## 14. How Should Java Clients Use Sentinel Discovery?

Instead of configuring only one Redis primary endpoint:

```text
redis.host=10.0.0.10
redis.port=6379
```

the application can configure:

```text
master-name=learning-primary
sentinels=sentinel-a:26379,sentinel-b:26379,sentinel-c:26379
```

A Sentinel-aware Java client queries Sentinel to locate the current primary, then connects directly to the appropriate Redis data node. During a failover, the client needs to detect endpoint changes and manage its connection pool accordingly.

### Jedis SentinelPool: guiding example

```java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public class RedisSentinelExample {
    public static void main(String[] args) {
        Set<String> sentinelAddresses = Set.of(
            "sentinel-a.example.internal:26379",
            "sentinel-b.example.internal:26379",
            "sentinel-c.example.internal:26379"
        );

        try (JedisSentinelPool pool =
                 new JedisSentinelPool("learning-primary", sentinelAddresses)) {
            try (Jedis jedis = pool.getResource()) {
                jedis.set("lab:sentinel:lesson:status", "ready");
                System.out.println(jedis.get("lab:sentinel:lesson:status"));
            }
        }
    }
}
```

The example uses the familiar Jedis SentinelPool API style; **constructor signatures, auth/TLS, timeouts, and failover behavior depend on the Jedis version**, so match your actual dependency. The DNS names in the code are **internal placeholders**, not public endpoints or host-accessible Docker lab endpoints.

### Errors Java must still handle

| Situation | Required behavior |
| --- | --- |
| One Sentinel stops responding | Try the other configured Sentinels with bounded timeouts and retries |
| Sentinel returns a new primary | Invalidate stale connections, obtain connections to the new primary |
| Write times out right during failover | Unknown whether command executed; require idempotency/reconciliation |
| Promoted replica lacks the latest writes | ACKed writes on old primary may be lost due to async replication |
| DNS/address advertised by Sentinel is unroutable from Java | Fix announce/NAT/service discovery; do not just raise timeouts |
| Client reads from replica for the wrong purpose | Define read-routing policy based on business consistency requirements |

**A Sentinel-aware client does not provide distributed transactions or exactly-once semantics.** If Java retries `INCR` or `XADD` after a timeout, mechanisms are needed to avoid duplicating side effects. If an API must confirm seat counts, access permissions, or payment status, do not decide solely from a potentially stale replica.

## 15. DNS, NAT, Auth, and Persistent Sentinel Configuration

A system may look healthy inside the same Docker network yet fail when Java connects across a host or Kubernetes:

```text
Inside Docker:
  Sentinel S1 knows primary as 172.18.0.2:6379

From Java outside Docker network:
  172.18.0.2 is unroutable

SENTINEL GET-MASTER-ADDR-BY-NAME returns an endpoint valid to S1,
but unusable from Java outside the network.
```

Factors to verify:

- Configure `sentinel announce-ip` / `sentinel announce-port` and corresponding hostname options per Redis version.
- If using hostnames instead of IPs in `sentinel monitor`, verify `sentinel resolve-hostnames` and proper internal DNS.
- Do replicas advertise reachable addresses (`replica-announce-ip` / `replica-announce-port` options when needed)?
- Can Sentinel talk to the primary, replicas, **and peer Sentinels** over the right networks, ports, and TLS?
- Can the Java client connect to **both** the Sentinels **and** the primary returned by Sentinel?
- Are ACLs/passwords between Sentinel and Redis data nodes consistent; Sentinel is no reason to disable production auth.
- Does the Sentinel config file have write permission, persistent storage, and a redeployment process that does not wipe configuration/permissions?

Commands in an authorized environment:

```redis
SENTINEL MASTER learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

Verify that the returned IP/port is **actually reachable from Java's perspective**. Do not expose unauthenticated Redis on the Internet just to make Sentinel discovery work.

## 16. Observability and Alerting: Cover All Three Targets

A Sentinel dashboard should be organized into three groups:

| Target | Metric / signal | Question during an alert |
| --- | --- | --- |
| Primary | `SENTINEL MASTER` flags, endpoint, config epoch | Which node is primary? Is there SDOWN/ODOWN? |
| Primary | `INFO replication` on Redis data node | Are enough replicas connected? Is replication offset advancing? |
| Replica | `SENTINEL REPLICAS` flags, upstream, priority | Is the replica connected and eligible for failover? |
| Replica | `INFO replication` link/offset, sync progress | Is the replica stale or doing a full sync? |
| Sentinel peers | `SENTINEL SENTINELS` count, flags, ping | Are peers missing or misconfigured in announce addresses? |
| Sentinel peers | `SENTINEL CKQUORUM` | Are quorum and majority sufficient for failover? |
| Sentinel process | `INFO sentinel`, TILT, config write logs | Is Sentinel itself operating normally? |
| Java client | Redis command failures, reconnects, discovered primary | Has the application moved to the new primary? |

### Practical alerts

1. **Critical:** `CKQUORUM` fails from most observation points across multiple cycles.
2. **Critical:** Sentinel cannot locate a primary or Java cannot write to the current primary.
3. **Warning/Critical:** Frequent `SDOWN` or unexpected `ODOWN`.
4. **Warning:** Visible Sentinel peer count drops, or multiple peers report disconnected.
5. **Warning:** Replica link down, prolonged full sync, or continuously growing offset gap.
6. **Warning:** `sentinel_tilt` appears; unstable clock/scheduler.
7. **Warning:** DNS, auth, TLS errors, or Sentinel failing to write config.
8. **Critical:** The role/primary endpoint Java actually uses does not match topology after failover.

**Do not alert solely on `PING`.** Sentinel may be alive yet lack quorum; Redis may still answer PONG while replicas hold stale data; and a Java client may still cling to an old connection after `+switch-master`.

### Distinguish point-in-time signals from trends

`SENTINEL SENTINELS` may temporarily miss peers right after a new Sentinel boots before hello discovery finishes. Do not trigger severe alerts solely because the first snapshot shows fewer than two peers; use a time window, inspect peers from multiple Sentinels, and distinguish **initial startup** from **losing a peer in steady state**.

## 17. Lab: One Primary, One Replica, and Three Sentinels

This lab uses **five containers** on **one private Docker network**. This is a learning environment and **does not achieve physical HA** because all containers may reside on one Docker host. The commands below are for learners to run themselves; **none were executed while authoring this document**.

### Step A — Initialize Redis primary and replica

On a machine with Docker and a POSIX/Bash-compatible shell:

```bash
docker pull redis:7.4
docker network create redis-sentinel-lab-net
docker run --name redis-sentinel-primary-lab --rm --network redis-sentinel-lab-net -d redis:7.4 redis-server --appendonly no --save ""
docker run --name redis-sentinel-replica-lab --rm --network redis-sentinel-lab-net -d redis:7.4 redis-server --replicaof redis-sentinel-primary-lab 6379 --appendonly no --save ""
docker exec redis-sentinel-primary-lab redis-cli PING
docker exec redis-sentinel-replica-lab redis-cli INFO replication
```

Do not publish Redis ports to the host. `--appendonly no --save ""` intentionally disables persistence **for the lab only**, since this exercise focuses on monitoring rather than data recovery. Do not copy this configuration to production Redis holding important data.

### Step B — Start the first Sentinel

Sentinel needs a **writable** configuration file. The command below creates an isolated `/tmp/sentinel.conf` inside the container, enables hostname resolution for Docker DNS, and monitors `learning-primary` with quorum 2:

```bash
docker run --name redis-sentinel-1-lab --rm --network redis-sentinel-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-primary-lab 6379 2" "sentinel down-after-milliseconds learning-primary 10000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker exec redis-sentinel-1-lab redis-cli -p 26379 PING
```

`sentinel resolve-hostnames yes` is used in the lab to accept the Redis primary hostname on the Docker network; check feature and option compatibility for your exact Redis version. Files in `/tmp` **do not survive container deletion**, which is fine for a lab but not for production.

### Step C — Start two additional independent Sentinels

```bash
docker run --name redis-sentinel-2-lab --rm --network redis-sentinel-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-primary-lab 6379 2" "sentinel down-after-milliseconds learning-primary 10000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker run --name redis-sentinel-3-lab --rm --network redis-sentinel-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-primary-lab 6379 2" "sentinel down-after-milliseconds learning-primary 10000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker exec redis-sentinel-2-lab redis-cli -p 26379 PING
docker exec redis-sentinel-3-lab redis-cli -p 26379 PING
```

Three independent Sentinels in three containers, though on the same host. Verify all processes started cleanly before continuing; if a Sentinel fails to start, run `docker logs redis-sentinel-1-lab` and check DNS, config file permissions, and syntax.

### Step D — Inspect primary, replica, and peer Sentinels

```bash
docker exec redis-sentinel-1-lab redis-cli -p 26379 INFO sentinel
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

Once peer discovery converges, **expected observations**:

- `SENTINEL MASTER` confirms group `learning-primary` and the primary endpoint.
- `SENTINEL REPLICAS` sees at least one replica.
- `SENTINEL SENTINELS` on S1 sees **two peer Sentinels** S2/S3.
- `CKQUORUM` succeeds with 3 Sentinels, quorum 2.
- `GET-MASTER-ADDR-BY-NAME` returns the endpoint currently recognized by Sentinel as primary.

If you just created the containers and S1 sees only one or zero peers, re-check after Sentinels finish exchanging information; do not modify `quorum` just to get an `OK` output before discovery completes.

### Step E — Compare perspectives across multiple Sentinels

```bash
docker exec redis-sentinel-2-lab redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-2-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-3-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-primary-lab redis-cli INFO replication
docker exec redis-sentinel-replica-lab redis-cli INFO replication
```

Record a table of which peers, primary endpoint, and replicas each of the three Sentinels knows. Distinguish Sentinel info from actual `INFO replication` on the Redis data nodes.

### Step F — Observe an unresponsive replica (optional, lab only)

Pause the **replica** in the lab environment so the primary is unaffected:

```bash
docker pause redis-sentinel-replica-lab
```

After passing the lab's configured detection threshold, check:

```bash
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
```

**Expected:** the replica may be marked `s_down` or disconnected, but the primary stays healthy so **there is no primary ODOWN caused solely by pausing the replica**. Then recover:

```bash
docker unpause redis-sentinel-replica-lab
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL REPLICAS learning-primary
```

If your Docker environment does not support pause or measurement timing differs, intermediate results may vary. Never pause containers holding real data.

### Step G — Observe losing one peer Sentinel (optional, lab only)

Pause S3:

```bash
docker pause redis-sentinel-3-lab
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
```

Once Sentinels notice S3 is unresponsive, S1/S2 can still reach **quorum 2 and majority 2/3**, but the system has **lost redundancy** against one more failure. Do not treat a `CKQUORUM OK` result as proof the cluster can tolerate any fault.

Restore S3 and verify peers:

```bash
docker unpause redis-sentinel-3-lab
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-3-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
```

**Do not stop the primary in this basic lab**: the goal is observing monitoring. When practicing real failover, use a dedicated exercise with steps to verify data loss, fencing, and endpoint changes.

### Step H — Clean up within the lab scope

If optional containers are still `paused`, `unpause` them before stopping for clean teardown.

```bash
docker stop redis-sentinel-3-lab
docker stop redis-sentinel-2-lab
docker stop redis-sentinel-1-lab
docker stop redis-sentinel-replica-lab
docker stop redis-sentinel-primary-lab
docker network rm redis-sentinel-lab-net
```

Stop/remove only containers and networks **you created yourself**; do not run `FLUSHALL`/`FLUSHDB`, delete volumes of other apps, or test failover by cutting production connections.

## 18. Incident Diagnostics: From Symptom to Question

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| `SENTINEL MASTER` does not show the master group | Wrong logical name or Sentinel is not monitoring that group | `sentinel monitor` config, `SENTINEL MASTERS` |
| `SENTINEL REPLICAS` is empty | Primary has no replicas, link down, or INFO not received yet | `INFO replication` on primary, discovery timing |
| S1 sees only one peer while running three Sentinels | HELLO has not converged, DNS/NAT, mismatched master group config | `SENTINEL SENTINELS` from multiple nodes, HELLO logs |
| `CKQUORUM` reports insufficient | Too few usable Sentinels / lacking majority | Quorum, peer flags, inter-Sentinel network |
| `+sdown` without `+odown` | Only one Sentinel sees down, quorum not met | Cross-check peer Sentinels and primary |
| Primary `+odown` without failover | Insufficient majority votes, no eligible replica, connection error | Event/epoch/replica flags, Sentinel logs |
| Replica is `s_down` while primary stays up | Replica unresponsive, does not affect primary ODOWN condition | `SENTINEL REPLICAS`, `INFO replication` |
| Java cannot connect to primary returned by Sentinel | IP/hostname/port not routable from Java | DNS/NAT/announce and returned endpoint |
| Java still writes to old primary after `+switch-master` | Client pins IP or pool did not switch endpoint | Sentinel-aware discovery, reconnect, and fencing |
| `INFO sentinel` shows `sentinel_tilt:1` | Abnormal host clock/scheduler, pause/heavy load | TILT logs, CPU, clock/NTP |
| Sentinel restart forgets peers or endpoints | Config not rewritten/persisted | Config file permissions, persistent volume, startup args |
| Two Sentinels return different primaries | Active network partition or unconverged topology update | Epoch, logs, multiple perspectives, failover state |
| Sentinel healthy yet replica reads are stale | Async replication / replica lag | `INFO replication` offset and read routing |
| One peer lost but `CKQUORUM` still OK | Still meets quorum/majority but reduced redundancy | Track live peer count and failure domains |
| Continuous `+sdown`/`-sdown` events | Network jitter, low timeout, overload | RTT, CPU, `down-after-milliseconds` |

**Do not fix by raising timeouts indefinitely or blindly lowering quorum.** Some errors come from DNS/ACL/advertised addresses; others stem from real CPU/network issues or applications lacking failover support. Changing quorum can weaken safety policies without fixing the root cause.

## 19. Operational Checklist and Practical Scenarios

### Pre-production deployment checklist

1. Distribute **at least three Sentinels** across distinct failure domains when architecture requires HA.
2. Configure logical master name, address/port, quorum, and `down-after-milliseconds` based on real network metrics.
3. Verify **both quorum and majority**, not just how many Sentinels were started.
4. Ensure Sentinel reaches primary, replicas, and peers; HELLO discovery converges.
5. Ensure the Sentinel config file is writable, on persistent storage, with proper deploy/backup mechanisms.
6. Secure access with auth/ACL/TLS; do not expose data/Sentinel ports to the Internet.
7. Verify advertised IPs/hostnames are reachable from peer Sentinels **and Java**.
8. Monitor primary flags, replica flags/link/offset, Sentinel peer health, `CKQUORUM`, and TILT.
9. Log `+sdown`, `+odown`, `+switch-master` events, but **always re-read current state after reconnect**.
10. Use a Sentinel-aware Java client with proper reconnect/timeouts and test failover.
11. Do not equate failover with zero-data-loss guarantees; evaluate AOF, replica lag, and RPO/RTO.
12. Create playbooks for network partitions, old primaries, clients writing to wrong endpoints, and data reconciliation.

### Scenario A: One Sentinel loses network to the primary

S1 reports `s_down`, while S2/S3 still see the primary responding. With quorum 2, S1 lacks consensus to conclude ODOWN. Action: inspect the network path **from S1**; do not manually trigger failover from a single alert.

### Scenario B: A replica disconnects for 20 seconds

Sentinel may report the replica `s_down`; the primary stays up and Java keeps writing. Action: inspect link/offset and catch-up once the replica returns; **do not** treat a replica down as primary ODOWN.

### Scenario C: Five Sentinels, quorum 2, only two Sentinels can communicate

Two Sentinels can meet the ODOWN evaluation threshold but lack the 3/5 majority to elect a leader. Action: restore real connectivity/quorum and inspect known Sentinel counts; do not rush to lower parameters to "force failover."

### Scenario D: After failover, Java still connects to the old IP

`SENTINEL GET-MASTER-ADDR-BY-NAME` on most Sentinels already returns the new endpoint, yet one application instance retains its old pool. Action: switch endpoint via Sentinel-aware driver and recreate failed connections; reconcile timed-out requests.

### Scenario E: Docker Sentinels discover peers, Java from host cannot reach primary

The primary address returned by Sentinel may only route inside the Docker network. Action: inspect announce address and DNS/routing **from the host running Java**, rather than blaming quorum.

## 20. Self-Check Questions

1. How does Sentinel differ in role from Redis primaries and replicas? Should business keys be written to Sentinel port 26379?
2. Is quorum in `sentinel monitor ... 2` a count of Sentinels, replicas, or clients?
3. Why are at least three Sentinels across independent failure domains usually better than three Sentinels on one machine?
4. What different targets do `PING`, `INFO`, and `__sentinel__:hello` help Sentinel monitor?
5. Why does a primary answering `PING` not prove its replicas have caught up?
6. How does `SDOWN` judged by one Sentinel differ from `ODOWN` in conditions and scope?
7. Does a replica marked `s_down` automatically cause the primary to become ODOWN?
8. With three Sentinels and quorum 2, if only S1 cannot reach the primary while S2/S3 connect fine, how should you interpret it?
9. With five Sentinels and quorum 2, why are two down assessments insufficient for a leader-coordinated failover?
10. Does `SENTINEL SENTINELS learning-primary` include the queried Sentinel itself?
11. Does `SENTINEL CKQUORUM` returning OK mean a new primary was elected and no data was lost?
12. Why does `GET-MASTER-ADDR-BY-NAME` not automatically move existing Java connections to the new node?
13. Do Redis Sentinel Pub/Sub events guarantee delivery to a listener disconnected for 30 seconds?
14. Right after Sentinel starts up, why might the discovered peer count not be complete immediately?
15. How does `SENTINEL MASTER` differ from `INFO replication` on a Redis data node?
16. What symptom can occur if Sentinel advertises a Docker IP unroutable from a JVM on the host?
17. When connectivity to one peer Sentinel is lost while quorum remains met, can the cluster be considered free of HA risk?
18. Why can Sentinel not guarantee zero loss of writes ACKed on the old primary during an async failover?
19. Name three metrics for the primary, three signals for replicas, and three signals for peer Sentinels that a dashboard should track.
20. When the primary is judged ODOWN but no replica is suitable to promote, what should an operator inspect?

**Key takeaways:** Redis Sentinel monitors **primaries, replicas, and peer Sentinels** using connectivity probes, role/replication info, and HELLO exchanges. It distinguishes **local SDOWN** from **primary ODOWN when quorum is met**. Quorum to judge the primary down **differs** from the vote majority required for leader/failover authorization. `SENTINEL MASTER`, `REPLICAS`, `SENTINELS`, `CKQUORUM`, `GET-MASTER-ADDR-BY-NAME`, and `INFO sentinel` help inspect each perspective; monitoring replication offsets on data nodes adds visibility into data freshness. In Java deployments, handle discovery, reconnects, DNS/NAT, retries, and potential data loss from asynchronous replication; **Sentinel does not replace backups, fsync, or business transactions**.

### Official References

- [Redis Sentinel — monitoring, SDOWN/ODOWN, quorum, and failover](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis replication — primary, replicas, and replication stream](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [INFO — Redis/Sentinel statistics and status](https://redis.io/docs/latest/commands/info/).
- [ROLE — identifying primary and replicas](https://redis.io/docs/latest/commands/role/).
- [Redis persistence — limits of durable data guarantees](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
