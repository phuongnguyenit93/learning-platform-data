# Replica Reads, READONLY, and Consistency Trade-Offs in Redis Cluster

> **Chapter:** Redis Cluster  
> **Service:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Focus:** Reading data from replicas via `READONLY`, returning to default routing via `READWRITE`, hash slot–primary–replica relationships, `MOVED`/`ASK` handling, asynchronous replication, stale reads, read-after-write, lag/failover, Java Jedis strategies, and production operations.  
> **Context:** Redis is an in-memory key–value system with String, Hash, Set, Sorted Set, Streams, TTL, and persistence; Redis Cluster partitions data and replicates to boost availability. This lesson explains **trading data freshness for read throughput**, without mistaking Replica Reads for a strong consistency protocol.

An e-commerce system uses Redis Cluster to store product prices, catalog caches, and inventory counts. As traffic climbs, instead of sending every `GET` to primaries, the application considers reading from replicas to share load. Redis Cluster supports this via the **`READONLY` command on a connection connected directly to a replica**. Yet immediately after primary `SET price 250` returns OK, a replica may still hold price `200` briefly due to **asynchronous replication**. Thus choosing "faster reads" can cause APIs to serve stale data.

```mermaid
sequenceDiagram
    participant A as Java client A
    participant P as Slot's Primary
    participant R as Primary's Replica
    participant B as Java client B
    A->>R: READONLY (on this exact connection)
    R-->>A: OK
    A->>R: GET product:{101}:price
    R-->>A: "200"
    B->>P: SET product:{101}:price "250"
    P-->>B: OK
    Note over P,R: Async replication hasn't caught up yet
    A->>R: GET product:{101}:price
    R-->>A: "200" (stale)
    P-->>R: Replication update
    A->>R: GET product:{101}:price
    R-->>A: "250"
```

Redis replica reads **do not become synchronous** just because a client sends `READONLY`. That command tells Redis Cluster the client **accepts potentially stale data** and wants to read from an eligible replica. There is no promise a replica matches the primary at all times, nor an absolute upper bound of "lag at most N milliseconds" across all failures.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the architecture of hash slots, primaries, replicas, and read scaling goals.
2. Distinguish `READONLY`/`READWRITE` from `replica-read-only`.
3. Understand `READONLY` is a **per-connection** state, not enabled cluster-wide permanently.
4. Identify which replica serves a key based on slot and corresponding primary.
5. Know when a replica returns data vs. when it returns `MOVED`.
6. Distinguish `MOVED` (slot owner address changed) from `ASK` (temporary redirect during resharding).
7. Analyze stale reads, read-your-writes, and unguaranteed consistency semantics.
8. Understand `WAIT`/`WAITAOF` reduce risks without turning replica reads into strong consistency.
9. Design primary-only, replica-preferred, or replica-only strategies per business needs.
10. Evaluate latency, read scaling, CPU/network, replica lag, and failover.
11. Configure Java Jedis for Cluster, distinguishing `READONLY` support from actual routing policies.
12. Monitor `CLUSTER SHARDS`, `CLUSTER SLOTS`, `INFO replication`, `ROLE`, and topology events.
13. Run safe practice labs on a dedicated Redis Cluster without disrupting shared infrastructure.
14. Identify unsuitable cases: permissions, balances, payments, and inventory changes needing strong read-after-write.

## 2. Redis Cluster Partitions Keys Across 16,384 Hash Slots

Redis Cluster does not distribute keys randomly across nodes. Every key maps to one of **16,384 hash slots**, numbered `0` to `16383`, via CRC16 and hash tag rules.

```text
slot(key) = CRC16(hash-input) mod 16384
```

Normally hash-input is the full key; with a valid `{...}` hash tag, Redis uses the tag substring.

```text
product:{101}:price
product:{101}:stock
product:{101}:name

Same hash tag {101} -> same slot.
```

Example Redis Cluster:

```mermaid
flowchart LR
    C["Cluster-aware client"] --> P1["Primary P1: slots 0–5460"]
    C --> P2["Primary P2: slots 5461–10922"]
    C --> P3["Primary P3: slots 10923–16383"]
    P1 -->|"Async replication"| R1["Replica R1"]
    P2 -->|"Async replication"| R2["Replica R2"]
    P3 -->|"Async replication"| R3["Replica R3"]
```

Each replica follows one **primary** and keeps copies of keys belonging to the slots that primary owns. Having a replica of P1 does not mean that replica holds keys sitting on P2 or P3.

### 2.1. Why Scale Reads?

Suppose P1 handles 50,000 GETs/sec alongside writes for a slot group. If the workload is mostly reads and tolerates eventual consistency, some requests can go to R1.

Potential benefits:
- Reduce read QPS and CPU load on P1.
- Spread network egress of read commands.
- Increase total serving capacity for read-heavy workloads.
- Reserve primaries for hot writes and reads needing the freshest values.

Limitations:
- Each replica consumes extra RAM matching copied data and adds replication traffic.
- Replicas must still apply the write stream, handle TTL/evictions, and possibly persistence.
- Replica reads can be stale or fail during resharding/failover.
- Adding replicas does not **linearly scale infinitely**; primary bottlenecks, networking, client pools, or hot keys remain.

## 3. How Does a Redis Cluster Replica Handle GET by Default?

When a client sends a key-based command to a Redis Cluster replica, **by default the replica returns a redirect to the primary holding the hash slot**, even for read commands.

Conceptual flow:

```text
Client -> Replica R1: GET product:{101}:price
R1 -> Client: -MOVED <slot> <primary-address>
Client -> Primary P1: GET product:{101}:price
P1 -> Client: "250"
```

This keeps clients on the **authoritative** routing path instead of silently reading stale replicas without explicitly opting into that consistency trade-off.

Redis Cluster **does not automatically proxy every command across nodes**. A node returns a redirect so **the client** connects to the right node. Cluster-aware clients handle this automatically, whereas raw clients must handle the reply.

### 3.1. redis-cli -c Can Hide Redirects

`redis-cli -c` automatically follows `MOVED`/`ASK`. Thus connecting to a replica port in cluster CLI mode may silently fetch `GET` results from **another primary** without you realizing it.

When experimenting with `READONLY`, open a **direct connection without `-c`** to the target replica. Record the serving port/node to tell "replica answered locally" apart from "CLI followed a redirect to the primary."

## 4. READONLY: Enabling Replica Reads on One Connection

Syntax:

```redis
READONLY
```

`READONLY` has existed since Redis Open Source 3.0 for **Redis Cluster replicas**. Sending it on a connection to a replica tells Redis the client accepts **potentially stale** data and wishes to read from an eligible replica rather than always redirecting to the primary.

```redis
READONLY
GET product:{101}:price
HGET product:{101}:metadata category
TTL product:{101}:price
```

The example above **works only on a replica following the primary for those keys' slot**. If the replica does not follow that slot, Redis still redirects. `READONLY` does not let a replica read keys belonging to any other shard.

### 4.1. READONLY Does Not Fix Topology Automatically

Sending `READONLY`:
- Does not turn the replica into a primary.
- Does not flush data immediately from primary to replica.
- Does not create a consistent multi-key snapshot.
- Does not accelerate the replication stream.
- Does not pick the best replica by lag/QPS.
- Does not alter the mode of **other connections** in a pool.

It only changes **how that single connection is allowed to serve read commands from a matching replica**.

### 4.2. READONLY Is Connection-Scoped State

```text
Connection A -> replica R1: READONLY -> GET key can serve locally on R1
Connection B -> replica R1: GET key    -> default behavior, may return MOVED
```

A newly opened connection after reconnect **does not inherit** READONLY state from an old connection. With pooling, a connection returned to a pool might retain READONLY mode for the next borrower; software must manage connection state and command routing explicitly.

### 4.3. Response

If supported and successful:

```text
OK
```

`OK` confirms the connection switched into read-only routing mode; **it does not confirm the replica caught up to its primary** or carries the latest data.

## 5. READWRITE: Returning to Default Routing

Syntax:

```redis
READWRITE
```

`READWRITE` clears READONLY on the **calling connection** to restore default Redis Cluster behavior: the replica redirects key-based commands back to the owning primary when appropriate.

Example:

```redis
READONLY
GET product:{101}:price
READWRITE
GET product:{101}:price
```

After `READWRITE`, the next `GET` to the replica can return `MOVED` to the primary, per default behavior.

### 5.1. READWRITE Does Not Make a Replica Writable

A dangerous misconception: "`READWRITE` on a replica means I can `SET` directly on the replica." **False.**

- `READWRITE` only resets the connection's routing flag.
- Ordinary Redis replicas run with `replica-read-only yes` and hold no write authority for hash slots.
- Writes must go to the **current primary** via cluster-aware routing.
- Never disable `replica-read-only` to treat a replica as a primary. Local writes on a replica outside HA workflows get wiped during resyncs.

### 5.2. READONLY Is Not an ACL Security Control

Despite the name READONLY, it is not a "user allowed only GET" account rule across nodes. It is a Redis Cluster **connection mode**. True account permissions belong in Redis ACLs, key patterns, and network/TLS controls.

If a client sends a write to an ACL-permitted primary, having previously called `READONLY` on a replica never blocks that account from writing across the system.

## 6. Three Kinds of "Read-Only" to Distinguish

| Concept | Where does it live? | Purpose | Guarantees freshest data? |
| --- | --- | --- | --- |
| `READONLY` | **Connection** flag in Redis Cluster | Permits reads on an eligible replica | No |
| `READWRITE` | **Connection** flag in Redis Cluster | Restores default redirect behavior | No |
| `replica-read-only yes` | **Replica server** setting | Blocks client writes on replica during replication | No |
| Redis ACL read permissions | **Identity/user** permissions | Blocks write commands/out-of-scope keys | No |
| `EVAL_RO`/`FCALL_RO` | **Command/script** contract | Forbids script from mutating data | No |
| Read-only app endpoint | Business API semantics | Performs no business mutations | Depends on routing policy |

**Note:** a read-only ACL user can call `READONLY` yet remains bound by ACL key/command restrictions. A write-capable client calling `READONLY` does not lose write rights globally.

## 7. Picking the Right Replica by Hash Slot

Every key maps to a slot; each slot has an authoritative primary, and replicas follow that primary.

Commands for inspecting topology:

```redis
CLUSTER KEYSLOT product:{101}:price
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER NODES
```

- `CLUSTER KEYSLOT`: computes the key's hash slot.
- `CLUSTER SHARDS` (Redis 7.0+): describes slot groups, primaries, replicas, and node health for client discovery.
- `CLUSTER SLOTS`: returns slot–node mappings including primary/replicas; newer versions prefer `CLUSTER SHARDS` when supported.
- `CLUSTER NODES`: node IDs, roles, links, and slots/migration details.

### 7.1. Illustrative Example

```text
Slot 4123 -> Primary P1 (10.0.0.10:7000)
             Replica R1 (10.0.0.11:7001)

Slot 10023 -> Primary P2 (10.0.0.12:7002)
              Replica R2 (10.0.0.13:7003)
```

If `product:{101}:price` hashes to slot 4123, connect to R1 and send `READONLY`. Sending the same command to R2 **does not make** R2 fetch from R1; R2 returns `MOVED` pointing to primary P1.

### 7.2. Redis Cluster Has No Database 1, 2, 3 via SELECT

Redis Cluster uses database index `0` and forbids `SELECT` to isolate tenants as in standalone Redis. Replica read routing relies on slots, key namespaces, and ACLs; there is no `SELECT 2` to switch shards.

### 7.3. Hash Tags and Multi-Key Reads

```redis
MGET product:{101}:price product:{101}:currency
```

Both keys share a hash tag and slot, allowing a multi-key command per Cluster rules. However:

```redis
MGET product:{101}:price product:{102}:price
```

may return `CROSSSLOT` if the two hash slots differ. **READONLY does not solve CROSSSLOT**. High-level clients might split calls and merge answers, yet those are separate operations, **not an atomic cross-shard snapshot**.

## 8. When Does a Replica Return MOVED Even After READONLY?

Per Redis documentation: a connection in READONLY mode skips redirects only when the key belongs to slots of the **primary the replica believes it is following**.

Two common cases still redirect:

1. Client asks for a key in another shard where this replica **does not** replicate that slot's primary.
2. Cluster **resharded**/changed topology; the replica no longer tracks the primary serving that slot.

```text
Client -> R1: READONLY
Client -> R1: GET key_in_P2_slot
R1 -> Client: -MOVED <slot> <correct-primary-address>
```

`READONLY` does not "disable slot checks" or turn R1 into a global Cluster key-value store.

### 8.1. MOVED Requires Updating the Slot Map

On receiving `MOVED`, a cluster-aware client should:
1. Verify the reply and update routing toward the authoritative node.
2. Refresh the slot map when needed (`CLUSTER SHARDS`/`CLUSTER SLOTS`).
3. Retry within deadline/retry budgets.
4. If replica reads are still desired, pick a replica of the **new primary** and enable READONLY on the connection to that replica.

Never hardcode "on MOVED, just retry R1" as that causes loops, extra latency, and hides topology bugs.

## 9. How Does ASK During Resharding Differ from MOVED?

During slot migration, Redis Cluster can return two redirect types:

| Redirect | Practical meaning | What should the client do? |
| --- | --- | --- |
| `MOVED slot host:port` | Slot belongs to another node in the routing table | Reroute, update slot map |
| `ASK slot host:port` | **Temporary** redirect during migrating/importing | Send `ASKING` on target connection then the **command**; do not permanently update slot map from ASK |
| `TRYAGAIN` | Resharding/split-key state prevents safe immediate execution | Bounded retry with backoff; never assume success |
| `CROSSSLOT` | Disallowed multi-slot multi-key command | Fix key design or split workflow |

Illustrative example:

```text
Client -> source node: GET product:{101}:price
Source -> Client: -ASK 4123 10.0.0.20:7004
Client -> 10.0.0.20:7004: ASKING
Client -> 10.0.0.20:7004: GET product:{101}:price
```

`ASKING` is **temporary for the next command on that connection**, unlike `READONLY` which is a replica serving mode. Never use `READONLY` instead of `ASKING`. During resharding, replica read routing adds complexity; update topology and weigh freshness vs. availability.

### 9.1. Do Not Retry Infinitely

If a client sees sustained `MOVED`/`ASK`/`TRYAGAIN`:
- Audit slot map, redirect counts, and Cluster incidents.
- Enforce deadlines and backoff instead of infinite loops.
- Check side-effecting commands (in case a write ran yet the reply dropped).
- Log node/slot/attempts without exposing sensitive payloads.

## 10. Why Can Replica Reads Be Stale?

Redis Cluster uses **asynchronous replication** between primary and replicas. A primary can accept a write, return `OK`, and only afterward ship the change stream to replicas.

```text
t0  P holds cart:{u1}:count=2, R also =2.
t1  Client W: INCR cart:{u1}:count on P.
t2  P returns 3 to W.
t3  Client R: READONLY + GET on R -> 2.
t4  Replication stream reaches R, applies count=3.
t5  Client R: GET on R -> 3.
```

This is **normal** under eventual consistency, not necessarily a bug.

### 10.1. Causes of Prolonged Staleness

- Network latency or packet loss between primary and replica.
- High replica CPU from heavy reads, Lua/Functions, or disk/persistence I/O.
- Ongoing full resynchronization due to insufficient backlog.
- Replica recently reconnected and still catching up.
- Heavy write streams on the primary.
- Failover, resharding, or clients still hitting an old node.
- Replica isolated from primary yet still reachable by some clients.

### 10.2. No Default Staleness SLA

`READONLY` takes no `maxLag=50ms` parameter, does not measure per-key freshness, and never blocks until a replica catches up. If the app needs bounded staleness, you must **implement and verify your own policy** (routing fallback, version/offset fences, replica health checks).

`INFO replication` reports offsets and lag, yet **never proves** a specific just-written key has already arrived on the replica serving a given request.

## 11. Consistency Levels for Redis Reads

| Semantics | Explanation | Default READONLY replica read? |
| --- | --- | --- |
| Eventual consistency | Once settled and caught up, replicas converge toward primary | Yes, under normal operation |
| Read-your-writes | Client just wrote X, subsequent read always sees X | **Not guaranteed** |
| Monotonic reads | After seeing version 5, subsequent reads never regress to version 4 | **Not guaranteed** across replica switches/failovers |
| Linearizability | Reads after write completion reflect real-time order | **Not guaranteed** |
| Multi-key/shard snapshot consistency | Multiple keys reflect one transactional snapshot | **Not guaranteed** |
| Post-failover durability | ACKed writes definitely survive on the new primary | **Not guaranteed** by replica reads |

### 11.1. Non-Monotonic Reads from Switching Replicas

```text
T1: R1 already received version 5.
T2: Client reads R1, gets v5.
T3: Load balancer routes same client to R2, still at v4.
T4: Client reads R2, gets v4.
```

The app saw **v5 and then regressed to v4**. This risk exists even when both nodes look like healthy replicas. If UIs or permissions cannot allow version regressions, use stickiness plus version guards/fallbacks.

### 11.2. Reading Across Multiple Slots Is Not a Transaction

Reading from P1 and R2 on two different shards reflects different points in time. Redis Cluster offers no "cluster-wide READONLY at timestamp T" command.

## 12. Read-After-Write: The Most Important Example

An API performs:

```text
PUT /products/101/price -> SET price=250 on primary -> OK
GET /products/101      -> READONLY replica -> 200
```

To the user, the second GET returns the **old price** even though PUT succeeded. To preserve read-your-writes for a user request/session, consider:

1. **Primary-only** for reads immediately following a write.
2. **Sticky-to-primary** for a bounded session/window; note this is not absolute across failovers.
3. **Minimum version/offset fence**: store version alongside value, verify replica meets threshold; if not, fall back to primary.
4. Use replicas only for data with explicitly acceptable staleness.
5. For critical business decisions, use an authoritative database with required consistency.

### 12.1. Primary-Only Does Not Prevent Every Kind of Data Loss

Reading the current primary avoids normal P-to-R replication lag. Yet if the primary just failed over to an older replica, ACKed writes from the old primary **may be gone**. Thus "read primary" improves everyday freshness, **not absolute ACID/durability across failovers**.

### 12.2. Never Use sleep(100ms) as Proof

```java
writer.set(key, "250");
Thread.sleep(100);
String value = replica.get(key);
```

This is a **heuristic delay** that might pass in demos yet fail under 500 ms lag or network partitions. If business correctness demands freshness, use verifiable conditions, deadlines, and fallbacks.

## 13. Does WAIT Make READONLY Replicas Consistent?

`WAIT numreplicas timeout` waits for a number of replicas to ACK processing of the replication stream up to prior writes **on the same connection** to the primary.

```redis
SET product:{101}:price "250"
WAIT 1 1000
```

If `WAIT 1 1000` returns `1`, at least one replica ACKed up to that write's offset. Still:

- A primary may have **multiple replicas**.
- The replica a client reads **might not** be the one that ACKed.
- Replicas can disconnect or fail over after ACKing.
- Replication ACK does not mean AOF fsync completed.
- Clients might route GET to a lagging replica or changed shard.
- `WAIT` returning fewer than requested **does not roll back the write** on the primary.

Therefore **`WAIT 1` is not a global read barrier for every replica**.

### 13.1. WAIT Must Share the Connection

```text
Connection A: SET key v2
Connection A: WAIT 1 1000        -> bound to A's write.

Connection B: WAIT 1 1000        -> NOT automatically bound to A's write.
```

With pools, keep both commands on the **same physical connection to the slot's primary**. Calling a random `WAIT` through a Cluster client after writes went to multiple primaries **does not confirm all shards ACKed**.

### 13.2. Version-Checked Reads on a Specific Replica

A stronger per-aggregate strategy:

```text
Primary SETs value + version=42 atomically in same aggregate/slot.
Client wants to GET from R1.
R1 returns version>=42? -> Safe to use per version contract.
R1 version<42? -> Fall back to primary or return "not yet synced".
```

Store the version **atomically** with the value when required by app logic, respecting key/slot design, races, and failovers. Client-generated timestamps do not guarantee ordering across concurrent writers.

## 14. WAITAOF, Persistence, and Limiting Data Loss

Redis 7.2+ provides `WAITAOF numlocal numreplicas timeout` to wait for specified nodes to fsync writes to AOF per command contract. It differs from `WAIT` (replication ACK).

```redis
WAITAOF 1 1 1000
```

Requirements: AOF enabled and version support on counted nodes, same connection to the writing primary, checking both returned local and replica fsync counts.

**WAITAOF does not force every replica GET to immediately see the update.** It mainly raises write **durability** confirmation. Replica reads need separate **freshness semantics** and routing.

### 14.1. Persistence Is Not Replication

- **RDB** saves point-in-time snapshots.
- **AOF** logs write operations per fsync policy.
- **Replication** streams state/changes across nodes.
- **READONLY** only switches per-connection read permission on a Cluster replica.

Enabling both AOF and RDB never turns replica reads into linearizable reads. Never conflate durability, availability, and consistency.

## 15. When to Read Primary vs. When to Read Replica

| Data category | Acceptable staleness | Recommendation |
| --- | --- | --- |
| Static catalog, product names/descriptions | A few seconds may be fine | Replica-preferred with fallback/metrics |
| Infrequently updated course catalog | Bounded staleness tolerable | Replica if SLO allows |
| Safe feature-flag configs | Depends on toggle risk | Primary or replica with version fence |
| Aggregated analytics dashboards | Delay acceptable | Replica, display data timestamp |
| Search autocomplete cache | Staleness usually fine | Replica/read scaling |
| Stock counts at checkout | Staleness risks overselling | Decrement/verify on primary/DB transaction |
| Revoked sessions, access permissions | Staleness causes security holes | Primary/source of truth, fail-closed |
| Balances, payments, ledgers | No staleness tolerable for decisions | Authoritative transactional database |
| Lock ownership/leases | Staleness breaks mutual exclusion | Never decide from stale replicas |
| UI display counters | Temporary drift tolerable | Replica per product needs |
| Critical job/queue state | Depends on at-least-once/ack rules | Prefer primary and idempotency |

### 15.1. Splitting Endpoints

An API might specify:
- `GET /catalog`: replica-preferred.
- `PUT /catalog/item`: primary-only.
- `GET /catalog/item?consistent=true`: primary-only or fenced.
- `POST /checkout`: authoritative store/transaction, never relying on stale replica inventory.

This is an **API contract**; Redis clients cannot infer consistency semantics from HTTP verbs automatically.

## 16. READONLY and replica-serve-stale-data on Link Loss

A Redis replica can temporarily lose its link to its primary. Server parameter `replica-serve-stale-data` governs whether it serves stale data while replication is down.

```redis
CONFIG GET replica-serve-stale-data
CONFIG GET replica-read-only
```

Yet inside **Redis Cluster**, cluster state/slot coverage/failover rules also apply. Therefore sending `READONLY` does **not guarantee a replica always answers GET** under every disconnected, `fail`, or `CLUSTERDOWN` state.

### 16.1. Two Independent Check Layers

1. **Replica readiness:** is master link up? full sync running? data age?
2. **Cluster routing/health:** does the node still believe it serves that slot? does cluster state allow commands? did the slot migrate?

A node holding stale values in RAM may still return redirects or errors if its role/slot state disagrees. Never treat `READONLY` as a way to "bypass Cluster down."

### 16.2. When Serving Stale Despite Link Loss Is Acceptable

Some read-only content systems tolerate brief stale data during outages. If chosen, enforce:
- Maximum staleness window per contract.
- Telemetry on last-sync age.
- Clear distinction between system error and deleted data.
- Safeguards preventing stale auth/payment/permission reads.
- Tested Cluster config and Redis version behavior beforehand.

## 17. Redis Cluster Failover Changes Both Roles and Slot Routing

When a primary fails, Redis Cluster promotes a replica (if majority/election rules pass) and peers update slot maps.

```text
Before:
P1 owns slot S; R1 follows P1; client reads R1 via READONLY.

After failover:
R1 becomes the new primary owning slot S.
Old P1 may rejoin as a replica.
Other replicas may reconfigure.
```

Then:
- An existing `READONLY` connection to R1 no longer means "reading from a replica."
- Connections to old P1 may get redirects/READONLY errors.
- Node IDs/roles and slot maps shift; old addresses cannot stay pinned.
- Writes ACKed by P1 not yet shipped to R1 **can be lost** when R1 promotes.

### 17.1. Never Inspect Only IP Addresses

Topology must track **node ID, role, master ID, and slot ownership**. One host/port does not define a permanent role after promotion. `CLUSTER SHARDS`/`ROLE`/`INFO` confirm real roles.

### 17.2. Choose Safety Over Load Balancing During Failover

During failover/topology churn, applications can temporarily **prefer primary-only reads** or fail closed on sensitive endpoints until new topology settles. Never force stale replica reads just to keep QPS charts flat.

## 18. Redis Cluster Resharding and "Stale Replicas"

When an operator moves hash slots from primary P1 to P2, keys and slot ownership shift. A replica of P1 used to serve those keys, yet once the slot moves to P2, clients reading R1 via READONLY **must stop treating R1 as valid**.

Cluster-aware clients must:
1. Handle `MOVED` or `ASK`.
2. Refresh topology when needed.
3. Identify new primary P2 and P2's replicas.
4. Set READONLY on connections to the selected new replica.
5. Check appropriate freshness conditions.
6. Avoid infinite retries to nodes that lost the slot.

### 18.1. Multi-Key During Resharding

A same-slot multi-key command can still encounter `TRYAGAIN` while its keys sit split across source and destination mid-migration. `READONLY` neither guarantees multi-key success nor provides cross-shard snapshot consistency.

## 19. Java Jedis: Using RedisClusterClient for Core Routing

Modern Jedis includes `RedisClusterClient` for Redis Cluster; this is a far better baseline than computing slots manually and chasing `MOVED` on a static connection.

Java example using modern Jedis API:

```java
import java.util.Set;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClusterClient;

public final class ClusterPrimaryExample {
    public static void main(String[] args) {
        Set<HostAndPort> seeds = Set.of(
                new HostAndPort("127.0.0.1", 7000),
                new HostAndPort("127.0.0.1", 7001),
                new HostAndPort("127.0.0.1", 7002)
        );

        // Use a LAB Redis Cluster; production needs TLS, ACLs, timeouts,
        // host mapping, and secrets loaded from secure config.
        try (RedisClusterClient cluster = RedisClusterClient.create(seeds)) {
            String key = "lab:cluster:009:{sku17}:price";
            cluster.set(key, "250");           // Routes to slot's primary.
            System.out.println(cluster.get(key));
        }
    }
}
```

**Purpose:** demonstrates *cluster-aware routing*. This code **does not prove replica reads happened**; calling `cluster.get` with default settings normally routes to primaries. You must configure replica read routing policies per client/version and verify which node actually serves reads.

### 19.1. Builder READONLY Flag Does Not Automatically Equal Replica Load Balancing

Jedis provides `DefaultJedisClientConfig.Builder.readOnlyForRedisClusterReplicas()` in current releases. That flag controls sending `READONLY` when opening connections to Redis Cluster replicas.

**Crucial point:** enabling READONLY on connections is a **technical prerequisite**, while choosing replicas, load-balancing reads, and classifying commands belong to the **routing policy/client API**. Never assume setting that flag automatically sends every `RedisClusterClient.get` to a replica instead of a primary.

```java
import redis.clients.jedis.DefaultJedisClientConfig;

var config = DefaultJedisClientConfig.builder()
        .readOnlyForRedisClusterReplicas()
        .build();

// Pass config into the RedisClusterClient builder per your exact
// Jedis version and chosen replica routing policy.
// Config alone does not configure replica read routing for commands.
```

Check your exact dependency/client API (Jedis 7.2+ offers `RedisClusterClient`; older APIs use `JedisCluster`) and verify with `MONITOR` in a Redis lab or per-node metrics to prove reads actually hit replicas.

### 19.2. When Needing to Read a Specific Replica

In a **lab** you can use direct CLI connections and `READONLY` (section 25), or lower-level Jedis connections per your library API. In production:
- Prefer libraries with topology-driven replica selection.
- Never pin `host:7003` statically when resharding/failover can flip roles.
- Separate **read policies** from **write policies**.
- Define primary fallbacks and staleness thresholds.
- Test reconnects and pooling because the READONLY flag lives per physical connection.

### 19.3. Connection Pools and Mode Leakage

If an application shares one pool:
- Request A turns READONLY on for connection C.
- Returns C to the pool.
- Request B borrows C for a write or strongly fresh read.

B must never assume C sits in default routing mode. Even when libraries track state, good design cleanly separates pools/strategies by request type or resets state via `READWRITE` where appropriate. More importantly, **never** use `READWRITE` thinking it makes a replica writable.

## 20. Client Read-Node Selection Strategies

| Strategy | Read routing | Benefit | Risk |
| --- | --- | --- | --- |
| Primary-only | Always to slot's primary | Best freshness under normal replication | Primary bears all read load |
| Replica-only | Picks same-shard replica | Scales reads | Stale reads, unavailable if replicas die |
| Replica-preferred | Prefers healthy replica, falls back to primary | Spreads load + preserves availability | Fallback needs policy, may be non-monotonic |
| Primary-preferred | Primary default, replica when needed | Better staleness control | Harder to measure replica usage |
| Latency-based | Picks lowest-RTT node | Optimizes network latency | Low RTT says nothing about data freshness |
| Lag-aware | Reads replicas within lag cap | Less staleness than random | Lag metric is not a per-key guarantee |
| Session-affinity | Pins reads to a replica/primary per session | Cuts non-monotonic reads in steady state | Failover/lag still breaks guarantees |

### 20.1. Replica-Preferred Needs Sensible Fallback

Decision logic example:

```text
if request.requireStrongFreshness:
    return readPrimaryOrAuthoritativeDB(key)

replica = findHealthyReplica(slot(key))
if replica == none:
    return readPrimary(key)

if replicaLagAbovePolicy(replica):
    return readPrimary(key)

try:
    return readReplicaWithREADONLY(replica, key)
catch MOVED/ASK:
    refreshTopology()
    retryWithinBudgetOrFallback()
catch network error:
    fallbackPrimaryWithinBudget()
```

This is **pseudocode**, not Jedis SDK API. It offers **best-effort freshness**; if read-your-writes must be proven, add version/offset fences or read the primary/source of truth.

### 20.2. Fallback Can Shift Traffic Dramatically

When replicas lag or lose links simultaneously, all requests falling back to primaries can unleash a **thundering herd**, overloading primaries right during an incident. Apply circuit breakers, concurrency limits, backoff, caching, and load shedding per SLOs.

## 21. Cluster Replica Reads vs. CLIENT TRACKING

Two read-optimization approaches:

| Property | Redis Cluster replica reads | Client-side caching / `CLIENT TRACKING` |
| --- | --- | --- |
| Value fetched from | Redis replica over network | Java process RAM on cache hit |
| Goal | Spread QPS across primary–replicas | Eliminate network RTT to Redis |
| Stale data? | Possible due to async replication | Possible due to delayed/lost invalidations |
| Activation mechanism | `READONLY` and routing policy | `CLIENT TRACKING`/RESP3 push + cache library |
| Extra RAM spent where | Redis replica nodes | JVM/app instances |
| Multi-key consistency | No shared snapshot | No shared snapshot |
| Failover handling | Refresh cluster topology, replica map | Flush/re-register cache tracking |
| Replaces authoritative primary reads? | Not for strict consistency needs | Not for strict consistency needs |

Never confuse `READONLY` (a Cluster command) with `CLIENT TRACKING ON` (invalidation notifications). Both speed up read-heavy workloads with distinct risks.

## 22. Observability: Measuring Real Lag, Routing, and Staleness

Metrics to track:

| Metric | Measured where? | Purpose |
| --- | --- | --- |
| Primary/replica roles | `CLUSTER SHARDS`, `CLUSTER NODES`, `ROLE` | Know who owns slots and who replicates |
| `master_link_status` | `INFO replication` on replica | Primary link up/down |
| `master_sync_in_progress` | `INFO replication` on replica | Is full sync running? |
| `master_repl_offset` | `INFO replication` on primary | Primary change-stream position |
| `slaveN.offset` / `lag` | `INFO replication` on primary | Estimate replication gap |
| Replica `slave_repl_offset` | `INFO replication` on replica | Offset processed by replica |
| Route split: primary vs. replica | Client instrumentation | Confirm load is actually offloaded |
| Replica stale samples / version gap | App versioned reads | Measure business data freshness |
| `MOVED`/`ASK`/`TRYAGAIN` counts | Client metrics | Topology churn/resharding |
| Per-target GET p50/p95/p99 | Tracing/JVM metrics | Real latency |
| Per-node CPU/network/ops | Redis exporter | Read spread and pressure |
| Pool used/wait/reconnects | Jedis metrics | Saturation/connection churn |
| Failover/slot migration counts | Cluster events/logs | Risk of reading stale nodes |
| `WAIT`/`WAITAOF` shortfalls | API metrics | Unmet write-safety confirmations |

### 22.1. Offsets Must Share Replication History

Subtracting primary and replica offsets only makes sense when they share replication ID/history. After failover/PSYNC, check `master_replid` and topology; never subtract numbers across two shards and claim a replica lags by N commands.

### 22.2. lag=0 Does Not Guarantee Freshness

A `lag=0` field usually reflects the age of the last ACK in seconds, never proving **a SET issued 3 milliseconds ago has reached the replica**. To verify a write, use barriers/versions/primary routing per policy rather than trusting "lag 0."

### 22.3. Benchmark Both Source and Destination

When enabling replica reads, measure:
- Total GET QPS on primaries before/after.
- Total GET QPS on each replica before/after.
- p95/p99 latency and error rates.
- Data sizes, hot-key skew, and GC.
- Whether replication lag grows when replicas simultaneously serve reads and apply writes.
- Observed staleness by request/business version, not just synthetic load.

## 23. Security, ACLs, and Sensitive Data

`READONLY` never replaces authorization:

- TLS for Java→Redis connections on untrusted networks.
- ACLs restricting commands and key patterns per tenant/service.
- Never expose replicas directly to the Internet just because they are "read-only."
- Never use stale replica reads for token revocation or access-grant checks unless policy permits.
- Never place sensitive data inside key names or logs.
- Never let end users supply arbitrary Redis replica host/port values in APIs.
- Never set `CONFIG SET replica-read-only no` to "fix" routing errors.
- Never open global admin permissions just to force `READONLY` on managed services.

### 23.1. Redis Cloud / Redis Software Limitations

Per current Redis compatibility documentation, **Cluster `READONLY` and `READWRITE` commands are not directly supported in standard Redis Cloud/Redis Software and Active-Active deployments**. This is a key product difference from self-managed Redis Open Source Cluster.

If using a managed service:
- Review the provider's documented read endpoint / replica-read mechanism.
- Never rely on Redis Open Source `redis-cli READONLY` to assume compatibility.
- Verify provider APIs, routing, consistency, and topology.
- Never try bypassing proxies/ACLs to send blocked commands.

**This lesson's `READONLY` material applies directly to Redis Open Source Cluster** (or verified compatible systems), not automatically to every product bearing the Redis name.

## 24. Real-World Errors and Remediation

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Replica returns `MOVED` on `GET` | READONLY not enabled on that connection | Enable READONLY on that connection if using replica reads |
| Still `MOVED` after READONLY | Key in another shard/slot or resharded | Update slot map and pick new primary's replica |
| `ASK` during resharding | Slot migrating/importing | Send ASKING on target connection + command, keep slot map |
| `TRYAGAIN` | Key mid-transfer/split state | Bounded retry/backoff, inspect reshard |
| `CROSSSLOT` | Multi-key keys in different hash slots | Tag by aggregate or split requests |
| `READONLY You can't write...` | Write hit replica or role changed | Send write to primary, refresh topology |
| `CLUSTERDOWN` | Cluster state/coverage unready | Check slots/nodes/quorum; never bypass blindly |
| Stale replica GET right after SET | Async replication | Primary read/version fence or accept staleness |
| GET result version went backward | Routed from fresher R1 to staler R2 | Session fence, primary read, or lag-aware routing |
| Prolonged stale `GET` | Link down, sync/backlog/CPU pressure | `INFO replication`, fail back to primary per policy |
| Failover lost ACKed write | Old primary ACKed before promoted replica got it | RPO, persistence, idempotency/DB |
| Java still hits primaries despite READONLY | Client flag set without replica routing policy | Verify routing policy and node metrics |
| Client retains READONLY across pool reuse | Per-connection state unmanaged | Separate pools/reset READWRITE/recreate |
| Managed Redis reports unknown/unsupported | Product lacks READONLY support | Use provider's mechanism |
| High replica CPU worsens lag | Read traffic exceeds replica capacity | Rate limit, scale capacity, controlled primary fallback |
| Primary fallback triggers load spike | Replicas dropped together | Circuit breakers and load shedding |
| Stale permission/auth data | Using replicas for critical auth | Primary/source of truth or fail-closed |

## 25. Safe Practice: Verifying READONLY on a Cluster Lab

**Prerequisites:** an **isolated learning** Redis Open Source Cluster with at least one primary and matching replica; learner may write keys prefixed `lab:cluster:009:`. Ports `7000–7005` for six nodes are common **illustrative examples**. Never kill nodes, run `CLUSTER FAILOVER`, `CLUSTER ADDSLOTS`, or reshard production.

### 25.1. Inspect Topology

On a Cluster lab node:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SHARDS
redis-cli -h 127.0.0.1 -p 7000 CLUSTER NODES
```

If Redis is older than 7.0 without `CLUSTER SHARDS`, run:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SLOTS
```

Identify the **primary P** owning the demo key's slot and the **replica R following P**. Never assume port `7003` is always `7000`'s replica; post-failover topology can differ.

### 25.2. Create a Demo Key via Cluster-Aware CLI

```bash
redis-cli -c -h 127.0.0.1 -p 7000 SET 'lab:cluster:009:{sku17}:price' 200
redis-cli -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT 'lab:cluster:009:{sku17}:price'
```

`-c` follows redirects so writes reach the right primary. `CLUSTER KEYSLOT` returns an integer 0..16383; cross-reference it with `CLUSTER SHARDS` to locate exact replica R.

### 25.3. Observe Replica Returning MOVED by Default

Open a terminal connected **directly** to R (substitute host/port from step 25.1):

```bash
redis-cli -h <REPLICA_HOST> -p <REPLICA_PORT>
```

In that terminal, **before enabling READONLY**:

```redis
ROLE
GET lab:cluster:009:{sku17}:price
```

If R truly replicates the primary holding that key, GET returns `MOVED <slot> <primary>`. If CLI auto-follows redirects, confirm you **omitted `-c`** for this experiment.

### 25.4. Enable READONLY on That Exact R Terminal

```redis
READONLY
GET lab:cluster:009:{sku17}:price
```

Expect `READONLY` to return `OK`; `GET` returns `200` from the replica once R applied the write. If R hasn't synced yet, output differs; check `INFO replication` and node role.

**Do not** treat this as proof that R immediately holds every write.

### 25.5. Update Price from Another Primary Terminal

In write terminal W:

```bash
redis-cli -c -h 127.0.0.1 -p 7000 SET 'lab:cluster:009:{sku17}:price' 250
```

In R terminal with READONLY active:

```redis
GET lab:cluster:009:{sku17}:price
```

Usually you soon see `250` once replication catches up. Reading immediately after the write can still return `200`; failing to reproduce staleness in an idle lab **never proves Cluster replication is synchronous**.

### 25.6. Return to READWRITE

On **the same R terminal**:

```redis
READWRITE
GET lab:cluster:009:{sku17}:price
```

Expect `READWRITE` to return `OK`; `GET` on the replica reverts to default redirect behavior. This neither turns R into a primary nor grants write permissions.

### 25.7. Test Another Shard

If a key belongs to another primary P2 ≠ P, in R's terminal:

```redis
READONLY
GET lab:cluster:009:{other}:value
```

If `{other}` lands in a slot outside R's primary's group, you receive a redirect—not R serving the whole cluster. Check slots first rather than guessing from the name `other` that it hits P2.

### 25.8. Read Replication Status

On primary P and replica R:

```redis
ROLE
INFO replication
```

Record:
- `master_link_status` on R.
- `master_sync_in_progress` on R.
- `master_repl_offset` of P.
- Replica offset/lag and matching replication ID.

Never convert offset deltas into milliseconds using an unfounded formula.

### 25.9. Clean Up Keys in the Cluster Lab

Using cluster-aware CLI on any primary:

```bash
redis-cli -c -h 127.0.0.1 -p 7000 UNLINK 'lab:cluster:009:{sku17}:price'
```

If you created extra demo keys, delete only keys you own. **Never** run `FLUSHALL`, `FLUSHDB`, `CLUSTER RESET`, or any failover commands to clean up.

## 26. Benchmarking Primary vs. Replica Reads

A valid benchmark uses a representative workload:
- Realistic read/write ratio and hot-key distribution.
- Realistic String/Hash/Set sizes and TTLs.
- RTT between Java and each Redis node.
- Replicas per primary and connection counts.
- Data mutation rate / replication throughput.
- Fallback behavior when replicas lag or become unavailable.
- Acceptable user-facing read freshness.
- p50/p95/p99 latency **plus** stale read rate.

### 26.1. Suggested A/B Experiment

| Phase | Routing | What to capture |
| --- | --- | --- |
| A | 100% GET primary | Baseline node QPS/CPU/p99 |
| B | 70% GET replica, 30% primary | QPS, p99, and stale ratio |
| C | Replica-preferred with lag cap | Fallback rate/lag/p99 |
| D | Simulated replica disconnect/reshard in isolated staging | Error rate, fallback, and correctness |

Never trigger failovers/partitions on shared Clusters just for Phase D; use isolated staging/chaos labs with operational approval.

### 26.2. When Are Replica Reads Not Worth the Complexity?

If most reads are read-once or data mutates rapidly, the overhead of:
- Replication bandwidth,
- Extra Redis nodes and TLS connections,
- Routing/fallback logic,
- Monitoring and staleness handling,

can outweigh primary read QPS savings. Measure technical ROI rather than adding replicas blindly as a "best practice."

## 27. Practical Design Scenarios

### 27.1. Product Price Catalog

High catalog views, infrequent price edits. A few seconds of staleness is fine on listing pages, yet **checkout must read the authoritative price** before creating orders. Use replica-preferred for UI reads and primary/DB transactions for financial flows.

### 27.2. Sessions and Token Revocation

Token gets revoked on primary while replica holds the old state during replication lag. If the auth gateway reads replicas, invalid requests can slip through. For security-critical checks, use primary/source-of-truth reads or proper revocation validation; never treat READONLY as a security tool.

### 27.3. Concurrent Inventory Reservation

Two shoppers check out simultaneously, each reading `stock=1` from two replicas. Both believe stock remains. Success decisions must execute via an **atomic conditional operation on primary/DB**, such as a Lua script, conditional transaction, or database inventory authority. Replica reads can display **preliminary availability**, never serve as locking primitives.

### 27.4. Analytics Dashboards

Querying replicas to offload primaries makes sense when dashboards note "data updated as of ..." or tolerate delay. If dashboards drive urgent operational decisions needing real-time accuracy, evaluate explicit freshness SLOs.

### 27.5. Job Queues / Redis Streams

Consumers reading a replica may miss new stream entries briefly, and `XREADGROUP`/`XACK` mutate consumer-group state rather than being pure read-only operations. For reliable queue delivery and ACKs, stick to primaries per Streams semantics; never shift Streams traffic onto replicas just for extra throughput.

## 28. Self-Check Questions

**Q1.** How many hash slots does Redis Cluster have, and how are keys mapped to slots?

**Q2.** Why does a replica return `MOVED` for `GET` by default?

**Q3.** Does `READONLY` change server role or only connection mode? Is it cluster-wide?

**Q4.** Does `READWRITE` on a replica allow clients to `SET` directly onto the replica? Why?

**Q5.** How does `READONLY` differ from `replica-read-only yes`?

**Q6.** A client sent READONLY to R1, yet the key belongs to P2/R2. What happens?

**Q7.** Distinguish `MOVED`, `ASK`, `ASKING`, and `TRYAGAIN`.

**Q8.** Does `READONLY` let two cross-slot keys run `MGET` atomically?

**Q9.** Why can `GET` on a replica return an old value right after `SET` on primary returned OK?

**Q10.** Are read-your-writes and monotonic reads guaranteed when an app switches across multiple replicas?

**Q11.** Does `WAIT 1 1000` returning 1 guarantee every replica received the write?

**Q12.** What does `WAITAOF` improve? Does it force replica GETs to see the newest write?

**Q13.** Why is `lag=0` in `INFO replication` not proof of strict freshness for a key just written?

**Q14.** Does a replica disconnected from its master always serve GETs under READONLY?

**Q15.** Why must roles and slot maps be refreshed after failover/resharding?

**Q16.** What is the difference between `READONLY` and `CLIENT TRACKING`?

**Q17.** Does enabling Jedis `readOnlyForRedisClusterReplicas()` prove every GET routes to a replica?

**Q18.** When replica-preferred falls back en masse to primaries, what operational risk arises?

**Q19.** Why can reading replicas for stock/payment decisions cause business bugs?

**Q20.** Can Redis Cloud/Software use `READONLY`/`READWRITE` directly like Redis Open Source Cluster?

**Q21.** Which metrics verify that replica reads are genuinely beneficial and safe?

**Q22.** Why can `redis-cli -c` cause READONLY experiments to be misunderstood?

**Q23.** What does hash tag `{sku17}` do, and does it make data fresher?

**Q24.** Why can an ACKed write still be lost after failover even when a client read it from the old primary?

### Suggested Answers

1. 16,384 slots, CRC16/hash tag modulo 16,384.
2. Replicas default to redirecting toward the slot's authoritative primary.
3. Connection mode only; does not change role or affect other connections.
4. No; replicas still lack write authority, and `replica-read-only`/cluster routing remain in force.
5. Connection routing hint vs. server-level write protection.
6. Redirects toward the appropriate node because R1 does not follow that slot's primary.
7. MOVED updates slot owner map; ASK is temporary redirect; ASKING flags the redirected call; TRYAGAIN requires bounded retry.
8. No; CROSSSLOT and multi-shard consistency are not resolved by READONLY.
9. Asynchronous replication.
10. No; R2 can lag further behind R1 even in the same shard.
11. No; only one replica ACKed, not necessarily the replica being read.
12. Confirms AOF fsync per contract; does not force replica GETs to stay fresh.
13. Lag usually measures last ACK age in seconds, not a per-write barrier.
14. No; depends on `replica-serve-stale-data`, cluster state, role/slot state, and version.
15. Slots/roles can change, making old connections stale routes.
16. Network replica reads vs. JVM local cache with invalidations.
17. Not yet; must verify the routing policy actually picks replicas.
18. Thundering herd/primary overload; needs rate limiting/circuit breakers.
19. Stale data causes overselling or payment decisions on outdated state.
20. Per current compatibility docs, those products do not support the commands directly like OSS Cluster; use provider-specific features.
21. Per-node QPS/CPU/p99, replica lag/stale-rate, fallback/error/MOVED counts, RAM/network cost.
22. CLI auto-follows MOVED, so GET may actually be answered by the primary.
23. Groups related keys into one slot; does not alter replication consistency.
24. Primary may ACK before the promoted replica receives the write; failover can drop it.

## 29. Pre-Production Checklist

| Area | Condition to verify | Evidence |
| --- | --- | --- |
| Cluster layout | Right primary/replica per slot | `CLUSTER SHARDS`, `CLUSTER NODES` |
| Workload | Read-heavy, known hot keys and p99 baseline | Load profile |
| Consistency | APIs classified by allowed staleness | Business requirements |
| Routing | Client actually sends reads to right-shard replicas | Per-node command metrics |
| Connection state | READONLY set per physical connection properly | Integration & reconnect tests |
| Read policy | Clear primary-only, replica-preferred/fallback rules | Code review / feature flags |
| Lag | Alert thresholds and fallback configured | `INFO replication`, version checks |
| Failover | Topology, role, and slot ownership refresh | Chaos staging tests |
| Resharding | MOVED/ASK/TRYAGAIN handled with bounds | Migration integration tests |
| ACLs | Secure key/command patterns and TLS | Security review |
| Managed product | Verify READONLY command support | Provider compatibility docs |
| Java Jedis | Version, RedisClusterClient, replica routing API | Dependency + tests |
| Memory | Replicas have RAM and network/CPU to sync | Host metrics |
| Staleness | Measure observed stale ratio and freshness | Business version metrics |
| Durability | AOF/RDB/WAIT/WAITAOF not confused with replica freshness | Runbook/RPO review |
| Recovery | Idempotency for timeouts and unknown write results | Failure tests |
| Rollback | Can revert to primary-only if data issues appear | Feature flag and playbook |

## 30. References

- [Redis READONLY — enabling replica reads in Redis Cluster](https://redis.io/docs/latest/commands/readonly/)
- [Redis READWRITE — resetting connection READONLY flag](https://redis.io/docs/latest/commands/readwrite/)
- [Redis Cluster specification — hash slots, redirects, scaling reads from replicas](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis CLUSTER SHARDS — shard/primary/replica topology](https://redis.io/docs/latest/commands/cluster-shards/)
- [Redis CLUSTER SLOTS — slot mapping](https://redis.io/docs/latest/commands/cluster-slots/)
- [Redis CLUSTER KEYSLOT — key-to-slot](https://redis.io/docs/latest/commands/cluster-keyslot/)
- [Redis MOVED redirect and ASKING](https://redis.io/docs/latest/commands/asking/)
- [Redis replication — async, replica lag, and data safety](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT — wait for replica ACKs](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF — AOF fsync confirmation](https://redis.io/docs/latest/commands/waitaof/)
- [Redis INFO — replication metrics](https://redis.io/docs/latest/commands/info/)
- [Redis ROLE — primary/replica role](https://redis.io/docs/latest/commands/role/)
- [Redis Jedis guide — Java client and RedisClusterClient](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Jedis connect — cluster configuration](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Jedis 8.0.1 RedisClusterClient API](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/RedisClusterClient.html)
- [Jedis 8.0.1 Builder — readOnlyForRedisClusterReplicas](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/DefaultJedisClientConfig.Builder.html)
- [Redis client-side caching — CLIENT TRACKING](https://redis.io/docs/latest/develop/use/client-side-caching/)

**Remember:** in **Redis Open Source Cluster**, `READONLY` lets **one connection** read from a replica of the primary owning a hash slot, accepting **potentially stale** data. `READWRITE` merely returns the connection to default routing—**it never makes a replica writable**. A replica still returns `MOVED` when keys belong to another shard or topology changed; `ASK`/`TRYAGAIN` require dedicated handling during resharding. **Asynchronous replication does not guarantee read-your-writes, monotonic reads, or linearizability**; `WAIT`/`WAITAOF` mitigate risks within ACK/fsync scope without guaranteeing strict freshness across all replicas. Safe operations require **business-aligned read policies, Cluster-aware routing, lag/failover verification, monitoring, ACLs, bounded fallbacks, and idempotency**.
