# Primary, Replica, Cluster Bus, and Node States in Redis Cluster

## 1. What Problem Does Redis Cluster Solve?

A single Redis server can serve key–value data extremely fast, yet **its entire keyspace and write load** are bounded by the resources of one machine. Replication with Sentinel helps promote a primary during failures, yet **does not partition the keyspace so multiple primaries can handle distinct sets of keys**.

**Redis Cluster** both partitions data by **hash slot** and allows each primary to have replicas to recover when a primary fails. It fits a Java platform needing to store caches, sessions, counters, Hashes, Sets, Sorted Sets, and Redis Streams when data volume or load exceeds the capacity or availability requirements of a single Redis primary.

Three key ideas:

- **Primary (master):** a node owning one or more hash slots and handling write operations for keys in those slots.
- **Replica:** copies the data of **one specific primary** to assist recovery when the primary is lost; not a full copy of the entire cluster.
- **Cluster bus:** the communication channel **between Redis Cluster nodes** to exchange membership, state, slot configuration, and failover coordination; not the port Java uses to send `GET`/`SET`.

Redis Cluster does not use Redis Sentinel as its default coordinator. Cluster nodes have their own built-in failure detection and failover election mechanisms.

**Expected outcomes after this lesson:** you can read primary/replica topologies, understand why a key belongs to exactly one hash slot, distinguish data ports from the cluster bus, explain flags `master`, `slave`, `myself`, `fail?`, `fail`, `handshake`, read `CLUSTER NODES`, `CLUSTER INFO`, `CLUSTER SHARDS`, test failover, and integrate a Java client safely.

## 2. A Cluster Diagram with Three Primaries and Three Replicas

Example test cluster with three primaries A/B/C and three replicas A1/B1/C1:

```text
                            Redis Cluster
                            16384 hash slots
          ┌─────────────────────────────────────────────────────┐
          │                                                     │
          │  Primary A         Primary B          Primary C     │
          │  :7000             :7001              :7002         │
          │  slots 0–5460      slots 5461–10922   10923–16383  │
          │      │                 │                  │          │
          │      │ async replica   │ async replica    │ async    │
          │      ▼                 ▼                  ▼          │
          │  Replica A1        Replica B1         Replica C1    │
          │  :7003             :7004              :7005         │
          │                                                     │
          │  Bus links: PING/PONG, gossip, config update,       │
          │             FAIL reports, failover election        │
          └─────────────────────────────────────────────────────┘

Java RedisClusterClient -> key -> hash slot -> right primary
                            |
                            +-- cluster bus is not a data API
```

The three primaries own **disjoint sets of slots**. Replicas follow their respective primaries and receive data via replication. If B fails and election conditions are met, B1 can be promoted to serve the slots previously owned by B.

Note: ports and slot distributions in the diagram are illustrative only; running everything on a single host is a **lab setup** and does not provide host-level fault tolerance. Production must spread nodes across machines/zones and real resource limits.

### Where Does Data Live?

A key like `course:42` maps to a hash slot. **The primary responsible for that slot** stores the key's data; that primary's replicas copy data from the primary. A node C that does not own A's slots must not be viewed as holding a complete copy of A's data.

From the application's perspective, namespaces are still Redis keys; Cluster only changes **routing, partitioning, multi-key limits, and failover handling**. Redis Cluster does not create an atomic distributed transaction for operations spanning multiple primaries.

## 3. Hash Slots: Determining Which Primary Owns a Key

Redis Cluster has **16,384 hash slots**, numbered from `0` to `16383`. In principle:

```text
hashSlot(key) = CRC16(key) mod 16384
```

Unless the key uses a valid **hash tag**, the hash algorithm takes the full key name. Whichever Redis node currently owns the hash slot serves the corresponding key.

Example when connecting to **a Cluster-enabled data node**:

```redis
CLUSTER KEYSLOT course:42
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{42}:total
```

The two keys `cart:{42}:items` and `cart:{42}:total` share the `{42}` segment so they share the **same hash slot**, which is useful when a multi-key operation must run on one primary.

### What Do Hash Tags Mean?

When a key name contains a valid curly-brace pair with non-empty inner content, such as `{tenant42}`, Redis hashes only **the content inside the braces**:

```text
session:{tenant42}:user-a
session:{tenant42}:user-b
queue:{video}:ready
queue:{video}:processing
```

Both `session:{tenant42}:...` keys are in the same slot; both `queue:{video}:...` keys are also in the same slot, though not necessarily in the same slot as the session group.

**Trade-off:** hash tags enable same-slot multi-key operations, yet putting every key under `{all}` concentrates everything onto **one primary**, negating load partitioning. Use tags only for key sets **genuinely needing atomicity or co-migration**.

### One Primary Can Hold Many Slots

One primary can own thousands of slots; each slot can hold many keys. **A slot is not equivalent to a key, a logical database, or a replica**. When adding a new primary, the cluster can migrate a portion of slots to the new node; applications use cluster-aware clients to route to the new location.

## 4. Primary Role: Where Slot Writes Are Handled

A primary (still referred to as **master** in many Redis commands/status fields) is responsible for:

1. Receiving read/write requests for keys belonging to assigned slots.
2. Executing Redis commands per each data type's semantics.
3. Propagating changes to attached replicas via replication.
4. Participating in cluster bus exchanges and decisions.
5. Participating in failover elections, confirming new slot/config ownership.

For instance, when a client hits the wrong primary, instead of silently executing on a key it does not own, Redis may respond:

```text
-MOVED <slot> <host>:<port>
```

A **cluster-aware client** reaches out to the primary owning that slot (and updates topology if needed). Never assume `GET` on any primary reads the same key or holds the same data.

**A primary is not the sole primary of the entire Cluster.** In the section 2 diagram, A, B, and C are all primaries, each serving **different slots**.

### What About a Primary Without Replicas?

Cluster can still assign slots to a primary without replicas, but if that primary dies, the cluster **has no replica of those slots to promote**, hurting resilience and risking unavailability of part of the keyspace. A replica-less configuration may suit labs or loss-tolerant workloads, **not as a default HA setup**.

## 5. Replica Role: Replicating Per Primary, Not Across the Whole Cluster

A replica follows **one primary** and receives a copy of data belonging to the slots managed by that primary. A replica can change which primary it follows when the Cluster reconfigures or fails over. In legacy Redis outputs, the replica role may still appear as `slave`.

```text
Primary A (slots 0–5460)
       |
       +---- Replica A1
       |
       +---- Replica A2

Primary B (slots 5461–10922)
       |
       +---- Replica B1
```

**Replicas are not automatic write substitutes for a primary**: Redis Cluster coordinates elections/failover, configuration updates, and node roles before promoting a replica.

### Reading from Replicas

Some clients can use replicas for **reads** to offload primaries. On a Redis Cluster connection to a replica, the `READONLY` command permits read operations matching slots of the primary the replica follows.

```redis
READONLY
GET course:42
```

The example commands above must run on a **connection properly routed to the replica holding that slot**. Otherwise, you get a redirect or error depending on actual topology/role.

**Risk:** replication is largely asynchronous. A replica can lag behind its primary, especially under slow networks or write-heavy primaries. Never use replica reads to make inventory decisions, check freshly revoked permissions, or enforce strict read-your-writes if business logic cannot tolerate stale data.

### Do Replicas Consume Extra Memory?

Yes. A replica retains a copy of its **corresponding primary's** dataset, along with its own memory structures and overhead. Three primaries with one replica each usually require significantly more total RAM to store copies than having no replicas. Replica count is a trade-off among resilience, cost, and replication traffic.

## 6. How Redis Cluster Differs from Sentinel

Both mechanisms automate primary promotion, yet their data models differ:

| Feature | Redis Sentinel | Redis Cluster |
| --- | --- | --- |
| Keyspace | Usually one primary–replica group for **one unsharded keyspace**. | Splits keyspace across 16,384 slots, multiple primaries. |
| Failover | Coordinated by Sentinel processes. | Handled by **Cluster nodes** using cluster bus and elections. |
| Client role | Discovers current primary of a named group. | Computes slots, routes, updates topology, handles `MOVED`/`ASK`. |
| Replica scope | Replicas of the group's primary. | Replicas of **one primary/slot group**. |
| Multi-key | Keys on the same primary typically face no slot constraint. | Multi-key/transactions/scripts generally require **same slot**. |
| Sharding | Not built-in. | Yes. |
| Sentinel required? | It is the Sentinel architecture. | **No**. |

Do not tack Sentinel onto Cluster just for "elections." Cluster already has its own failure detection and failover mechanisms.

## 7. Cluster Bus: Internal Channel Between Nodes

Redis Cluster has **two important network channels**:

- **Data/client port**: where Redis clients send RESP commands like `GET`, `SET`, `CLUSTER INFO`.
- **Cluster bus port**: where Redis nodes exchange **dedicated binary packets** of the Cluster.

In a typical config using data port `7000`, the default bus port is `17000` (data port + 10000). For data port `6379`, the default bus port is `16379`. On versions allowing it, a custom bus port can be configured; inspect the actual deployment parameters.

```text
Node A                            Node B
Data port 7000                    Data port 7001
Bus port  17000 <----------------> Bus port 17001
     ^                                ^
     | Java GET/SET                   | Java GET/SET
     |                                |
     +------ gossip via BUS ----------+

Java clients do not use the cluster bus to run data commands.
```

### What Travels Over the Cluster Bus?

- Node health check `PING`/`PONG` packets (distinct from client `PING` commands despite sharing the name).
- **Gossip**: sharing known nodes, addresses, states, and topology.
- Failure suspicions and confirmed `FAIL` reports.
- Configuration info, epoch changes, slot distributions, and roles.
- Failover election messages.
- Other internal state/broadcast data required by Cluster features, depending on version.

**The cluster bus is not a Redis Pub/Sub channel for applications**, nor is it a RESP protocol where `GET` can be sent. If a firewall opens data ports but blocks bus ports, Java may still open TCP connections to a Redis node while nodes **cannot properly gossip/agree/fail over**.

### Ports and Network Paths in Production

Each node needs bidirectional communication with other Cluster nodes per network policies and deployment mode. If using TLS for Cluster, client and cluster bus channel settings must be compatible with Redis server, certificates, and version choices; **do not assume encrypting port 6379 automatically encrypts the cluster bus**.

Restrict network access to required sources/destinations; never expose the cluster bus to the public Internet.

## 8. Gossip and Asynchronous Topology Updates

Cluster nodes communicate directly over the bus. Each node tracks peers and carries state information inside periodic check packets.

Example:

```text
T0: Primary B stops responding to Node A
T1: A flags B with signs of failure
T2: A gossips to C
T3: C forms its own assessment and receives the report
T4: Cluster meets conditions to mark FAIL
T5: Replica B1 can request a failover election
T6: B1 is promoted and owns B's slots
```

All nodes do not necessarily learn the new state **at the exact same microsecond**. For a brief window, two nodes can return different topologies. That is why Java clients must **handle redirects and refresh topology**, rather than freezing the slot table at startup.

### Config Epochs Coordinate Changes

Redis Cluster uses **configuration epochs** to order updates to configuration/slot ownership. Epochs are part of the pragmatic consensus mechanism when slots or primaries change, helping the cluster determine which slot information is newer during conflicts.

Do not treat `config-epoch` as a wall-clock timestamp or application data transaction ID. It serves **topology**, not RPO/RTO or record versioning.

## 9. Node Identity: IDs Outlast Network Addresses

A Redis Cluster node has a long **node ID** stored in Cluster configuration state. IP addresses/ports can change upon redeployment or failover, yet **node ID** is how the Cluster identifies members across many commands/workflows.

Abbreviated output example, illustrating structure only:

```text
a1b2... 10.0.0.11:7000@17000 myself,master - 0 0 1 connected 0-5460
c3d4... 10.0.0.12:7001@17001 master - 0 0 2 connected 5461-10922
e5f6... 10.0.0.13:7002@17002 master - 0 0 3 connected 10923-16383
f7a8... 10.0.0.14:7003@17003 slave a1b2... 0 0 1 connected
```

The IDs above are shortened for readability and **are not copy-pasteable outputs for admin operations**. In real Redis, full node IDs are generated and used by the protocol.

**Node ID differs from hash slot ID.** Node ID identifies a member machine; slot ID identifies a slice of the keyspace; one node can hold many slots.

## 10. CLUSTER NODES: Reading the Node, Role, and Status Map

On a **Redis Cluster data node**:

```redis
CLUSTER NODES
```

Each line represents a Cluster node known to the queried node. Standard format:

```text
<node-id> <ip:port@bus-port> <flags> <master-id>
<ping-sent> <pong-recv> <config-epoch> <link-state> [slots...]
```

| Column | Meaning | Common pitfall |
| --- | --- | --- |
| `node-id` | Cluster member identifier. | Not a Redis key or hash slot. |
| `ip:port@bus-port` | Data/client and cluster bus addresses (may include extra hostname info). | Data port differs from bus port. |
| `flags` | Role, status, local flags like `myself`, `master`, `slave`, `fail?`, `fail`. | A node can have **multiple comma-separated flags**. |
| `master-id` | Node ID of the primary the replica follows; `-` if none. | Do not assume a replica copies the entire cluster. |
| `ping-sent` | Timestamp of last PING/check from the queried node. | Not single-request latency or time since app write. |
| `pong-recv` | Timestamp of last received reply. | Values can vary per observing node. |
| `config-epoch` | Configuration/slot owner version associated with the node. | Not a business event Unix timestamp. |
| `link-state` | Cluster link state, usually `connected` or `disconnected`. | Does not prove `GET` succeeds or data is complete. |
| `slots` | Slots assigned to a primary; may show migration markers during resharding. | Replicas do not directly own slots like primaries. |

A line with `myself,master` means the **queried** node recognizes itself as a primary. A line with `slave <master-id>` indicates a replica following the master with that ID.

One node may return different results from another during failover or network partitions; to diagnose, query **multiple data nodes**, not just one.

## 11. Node Flags: master, slave, myself, fail?, fail

Key flags from `CLUSTER NODES`:

| Flag | Meaning |
| --- | --- |
| `myself` | The node on this line is the node returning `CLUSTER NODES`. |
| `master` | Node is a primary according to the queried node's topology view. |
| `slave` | Node is a replica following another master. The legacy name may still appear in output. |
| `fail?` | Node is **PFAIL (possibly failing)**: suspected unresponsive from the observing node's view. |
| `fail` | Node is marked **FAIL** by the Cluster's failure detection mechanism. |
| `handshake` | New node currently in handshake/member discovery. |
| `noaddr` | Node has no valid reachable address yet. |
| `nofailover` | Flag indicating non-participation in automatic failover, depending on config/version. |

`fail?` **does not equal `fail`**. A node may enter PFAIL during a brief network blip and recover when replies arrive. FAIL is a stronger confirmation based on failure report exchanges and Cluster criteria.

Do not confuse `link-state disconnected` with `FAIL`: link-state reflects the bus connection from the observer's view, whereas FAIL belongs to the cluster state machine. Both help diagnose issues, yet neither replaces checking full topology and data.

## 12. PFAIL and FAIL: From Suspicion to Confirmation

Redis Cluster detects failures via periodic checks and timeouts:

1. A node fails to receive a timely reply from a peer within a window tied to `cluster-node-timeout`.
2. It may mark the peer **PFAIL**, a **local** assessment.
3. Primaries exchange failure reports over the cluster bus.
4. When confirmation conditions are met (including a **majority of slot-holding primaries** per Cluster rules), a primary can mark that node **FAIL** and broadcast the FAIL state.
5. If the FAIL node is a primary with eligible replicas, its replicas can enter failover election.

```text
Node A sees B slow
       |
       v
A: B = PFAIL
       |
   Gossip + reports
       |
  Reached majority of voting primaries
       |
       v
B = FAIL -> broadcast in Cluster
       |
       +-- Healthy replica exists: consider failover
       |
       +-- No replica: slots lack a replacement primary
```

**Caution:** "a peer is PFAIL" does not prove B has completely crashed. Maybe the bus path is congested or node A has a network issue. Confirming FAIL across multiple primaries reduces the risk of acting on a single node's view.

### How Does CLUSTER NODE TIMEOUT Affect This?

Example configuration:

```conf
cluster-node-timeout 15000
```

The 15,000 ms value is an **internal parameter affecting failure detection and related mechanisms**, **not a 15-second RTO guarantee**. Recovery time also includes gossip, election, promotion, client refresh/reconnect, and application recovery.

Setting the timeout too low when the network has jitter, GC pauses, or disk stalls can trigger false positives and unnecessary failovers. Setting it too high slows failure detection. Size it according to your failure domain and actual SLOs.

## 13. CLUSTER INFO: Cluster-Wide Status From One Node's View

```redis
CLUSTER INFO
```

Key-value text response, illustrative example:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:8
cluster_my_epoch:2
```

| Field | How to read it? |
| --- | --- |
| `cluster_state:ok/fail` | Cluster readiness as viewed by the queried node and relevant policies. |
| `cluster_slots_assigned` | Number of slots assigned to nodes. Full Cluster target is usually 16,384. |
| `cluster_slots_ok` | Slots in servable condition per Cluster criteria. |
| `cluster_slots_pfail` | Slots linked to a primary showing PFAIL signs per reporting. |
| `cluster_slots_fail` | Slots linked to a FAIL state per reporting. |
| `cluster_known_nodes` | Total nodes known to the queried node, including primaries and replicas. |
| `cluster_size` | Number of **primaries serving slots**, not total Redis processes. |
| `cluster_current_epoch` | Current configuration epoch of the Cluster as observed by the node. |
| `cluster_my_epoch` | Epoch associated with the queried node. |

**A 6-node Cluster reporting `cluster_size:3` is completely normal** when 3 primaries hold slots and 3 replicas replicate them. Do not raise an alarm because this number is not 6.

`cluster_state:ok` **does not prove data is durable on disk**, all replicas are caught up, or Java API p99 meets SLO. Combine `CLUSTER INFO` with `INFO replication`, `INFO persistence`, application metrics, and controlled fault injection.

### Full Coverage

Redis Cluster has a `cluster-require-full-coverage` setting (enabled by default in many deployments). When full coverage is required, if any slots lack an active primary, **the entire Cluster may reject most data operations** rather than only failing the missing slots.

Disabling full coverage can allow **healthy slots to keep serving requests** in certain scenarios, yet **does not make missing slots available** and introduces consistency/partial-outage risks that the application must handle. This is an architectural decision requiring testing and sign-off, not a quick "fix cluster_state:fail trick" in production.

## 14. CLUSTER SHARDS, CLUSTER SLOTS, and CLUSTER REPLICAS

To see which primary owns which slots and which replicas exist:

```redis
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER REPLICAS <full-primary-node-id>
```

**Notes:**

- `CLUSTER SHARDS` (Redis 7.0+) returns slot distributions, each shard's nodes, and related metadata. This is the recommended API for client/topology discovery on modern Redis versions.
- `CLUSTER SLOTS` is an older command with broad compatibility; on modern versions consider migrating to `CLUSTER SHARDS` as client support permits.
- `CLUSTER REPLICAS <node-id>` lists replicas of a specified primary; the node ID must be the **full identifier** obtained from the Cluster, not an abbreviated ID from a diagram.
- Do not hardcode a fixed text parser for `CLUSTER SHARDS`: RESP2/RESP3 and Java libraries may represent nested arrays/maps differently.
- Returned metadata reflects topology at the **moment of query**; during resharding/failover, clients must refresh it.

### What Is a Shard?

In Redis Cluster, a **shard** generally refers to **one primary and its replicas**, serving a set of hash slots. Do not treat a "shard" as a different file or database index.

```text
Shard 1
  primary A -> slots 0..5460
  replica A1
  replica A2

Shard 2
  primary B -> slots 5461..10922
  replica B1
```

When a replica is promoted, that shard continues serving **the same set of slots** (unless slot ownership is changed independently).

## 15. CLUSTER LINKS: Inspecting Cluster Bus Connections

In Redis 7.0+, you can inspect cluster bus links:

```redis
CLUSTER LINKS
```

This command returns bus connections maintained by **the queried node**, including connection direction and buffer/connection metrics depending on version. It is **not** a list of Java connections sending GET/SET.

Combine with:

```redis
CLUSTER NODES
CLUSTER LINKS
CLUSTER INFO
INFO clients
INFO stats
```

### When Data Ports Are Open Yet Cluster Reports Errors

Lab scenario:

```text
Java -> TCP 7000 succeeds
Node A -> Node B's bus 17001 blocked by firewall
Node A -> CLUSTER NODES: B disconnected or fail?
Cluster INFO: PFAIL/FAIL slots after failure spreads
```

Possible causes:

1. Firewall has not opened **bus ports**, even though data ports are open.
2. Node advertises wrong addresses due to Docker/NAT.
3. Incompatible TLS cluster bus/peer certificates.
4. Packet loss, jitter, or CPU/pauses delaying gossip.
5. Node crashed/restarted, or persisted Cluster config on volume was improperly altered.

**Do not** conclude "Redis GET is broken" without checking both network paths and primary states. In production, monitor link flaps, I/O errors, packet loss, reconnects, and timeouts.

## 16. Internal Redis Cluster Failover: Replica Replaces Primary

Suppose B holds slots `5461–10922` and replica B1 is healthy.

```text
Primary B       Replica B1       Primary A/C
    |                |               |
    X crashes        |               |
                     |<-- FAIL gossip|
                     |               |
                 wait/election       |
                     |<-- votes ------|
                     |               |
                B1 promoted          |
                     |               |
          takes B's slots            |
                     |               |
          Java refreshes mapping ---> B1
```

High-level steps:

1. Primaries detect B's failure, gossip, and mark B **FAIL** when conditions are met.
2. An eligible replica of B seeks failover authorization.
3. Voting primaries decide via **majority vote** and valid epoch.
4. A replica wins and converts to primary; the cluster updates **slot ownership/config epoch**.
5. Cluster-aware Java clients receive redirects/refresh topology and route relevant requests to the new primary.
6. When the old node returns, it must sync/reconfigure under the new topology; do not assume the old node automatically resumes primary ownership of its former slots.

**Replicas can only fail over when the cluster retains enough voting primaries and an eligible replica.** If a network partition leaves one side without a majority of primaries, that side cannot guarantee failover like the majority side.

### Replica Eligibility and Data Freshness

A replica may be disqualified from elections if it is too far behind its primary, per Cluster config and version. Parameters like `cluster-replica-validity-factor` govern replica selection; reckless tuning can promote overly stale replicas and drop ACKed writes.

Do not lower these thresholds in production just to "force failover at all costs." **Availability** and **data freshness** are a trade-off defined by RTO/RPO.

### Primary Lost Without Eligible Replicas

If shard B loses its primary and has no eligible replica, B's slots have nothing to serve them. The full-coverage policy determines the blast radius; Cluster cannot reconstruct data from primaries A/C because **A/C do not hold copies of B's slots**.

## 17. Failover Does Not Guarantee Zero Data Loss

Replication is typically **asynchronous**. A primary can return ACK to Java before the replica receives the write command:

```text
T1 Java -> B: INCR lab:views:42
T2 B increments counter; Java receives ACK
T3 B crashes before B1 receives update
T4 Cluster promotes B1
T5 B1 may miss the increment ACKed at T2
```

This is a case where **observed RPO** can be non-zero even when Cluster promotion succeeds. Replicas sync data per policy, which does not imply every ACKed write survived.

Risk-reduction measures include:

- Considering `min-replicas-to-write` / `min-replicas-max-lag` per SLO and workload.
- Using `WAIT` / `WAITAOF` if Redis version/deployment supports them and business logic needs extra confirmation; check **actual return values**.
- Persisting critical data in an appropriately durable source of truth; Redis can hold cache/derived state.
- Generating `operationId` and idempotency for operations that may be retried or reprocessed.
- Running failover drills with **an ACKed write log independent of Redis** to measure real RPO.

**Do not** assume `WAIT` makes replication strictly synchronous or guarantees the chosen replica becomes primary. Monitor replication lag and restore outcomes across failure scenarios.

## 18. Client Routing: MOVED, ASK, and Slot Tables

Redis Cluster requires clients capable of slot-based routing. A typical flow:

```text
Client wants SET cart:{42}:items ...
          |
          v
hashSlot("cart:{42}:items")
          |
          v
Look up slot owner in topology cache
          |
          +---- Right node: receive normal reply
          |
          +---- MOVED: update owner and send to designated node
          |
          +---- ASK: temporarily route to target, send ASKING before command
```

### MOVED — Persistent Redirection

```text
-MOVED 1234 10.0.0.12:7001
```

Means the queried server is no longer/not the owner of slot 1234, and the client should send the command to the designated node while refreshing its slot map per client policy. **Never hardcode ports** based on examples if the real Cluster uses hostnames, TLS, or custom announce configs.

### ASK — Temporary Redirection During Resharding

```text
-ASK 1234 10.0.0.13:7002
```

While a slot is migrating (e.g., migrating/importing states), the source node can return ASK so the client sends **this specific invocation** to the destination node, typically requiring `ASKING` on that connection before the request. This is **not** a signal to permanently change the slot owner in the client's map.

### redis-cli Cluster Support

```bash
redis-cli -c -h 127.0.0.1 -p 7000 GET cart:{42}:items
redis-cli -c -h 127.0.0.1 -p 7000 SET cart:{42}:items "demo"
```

The `-c` flag lets redis-cli follow Cluster redirects. In Java, choose `RedisClusterClient`/a cluster-aware client; never write an unbounded redirect loop without count/time limits.

### Timeout Is Not MOVED

A write command may **already have run** when a client loses the reply during failover. Never blindly resend `INCR` or `XADD ... *`, as that can duplicate counts/events. Explicit redirects and unknown outcomes are distinct error categories.

## 19. Multi-Key Operations and Atomicity Scope

In standard Redis Cluster usage, many multi-key commands, transactions, and scripts/functions require involved keys to belong to **the same hash slot**, aside from specific commands implemented with special semantics.

```redis
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{42}:total
```

When two keys share a slot, related multi-key operations can be designed:

```redis
MULTI
HSET cart:{42}:items sku-9 2
INCRBY cart:{42}:total 200
EXEC
```

This example illustrates only the **same-slot** constraint. Do not assume all checkout business rules are protected: validation, transaction semantics, idempotency, and external database synchronization are still required.

If keys belong to different slots, Redis may return:

```text
-CROSSSLOT Keys in request don't hash to the same slot
```

This is a **key/operation design error**, not a transient network glitch to retry forever. Rename keys, organize appropriate hash tags, or split the workflow into units with clear consistency contracts.

### Transactions Do Not Run Across Multiple Primaries

A Redis transaction or Lua/Function on one node does not form a distributed ACID transaction spanning slots across primaries. When business logic must coordinate carts, inventory, and payments across different sources, use an authoritative data source, outbox/saga, or suitable business partitioning.

## 20. Lab Configuration for Redis Cluster Nodes

Example for **one test node** on data port 7000:

```conf
port 7000
cluster-enabled yes
cluster-config-file nodes-7000.conf
cluster-node-timeout 15000

# Consider persistence per lab RPO/RTO goals.
appendonly yes
```

Another node can use data port `7001` with **its own cluster-config-file**, never sharing the same file in the same directory. A six-node lab uses ports:

```text
Primary candidates / Cluster data nodes:
127.0.0.1:7000
127.0.0.1:7001
127.0.0.1:7002
127.0.0.1:7003
127.0.0.1:7004
127.0.0.1:7005

Default bus ports:
17000, 17001, 17002, 17003, 17004, 17005
```

**Do not assert beforehand that node 7000 will definitely be primary for slots 0..5460 after auto-creating the cluster:** the create tool chooses roles/slot layouts by topology, so inspect `CLUSTER NODES` and `CLUSTER SHARDS` after creation.

### nodes.conf Differs from redis.conf

`cluster-config-file` such as `nodes-7000.conf` is a **Cluster metadata file maintained automatically by Redis**, containing node IDs, membership, roles, epochs, slot ownership, and related state. It is **not** a normal configuration file for operators to hand-edit. Each node needs a writable runtime directory and **its own file**.

Improperly deleting or reusing metadata can give a node a new ID, cause config conflicts, corrupt topology, or require rejoining the cluster. Only reset/forget/migrate nodes via official Cluster runbooks; never edit the file in a text editor while the service runs.

### Enabling AOF Alone Does Not Guarantee Failover Safety

AOF/RDB apply per Redis data node and environment backups. Cluster still involves async replication, network partitions, and timeouts. Never treat `appendonly yes` as a guarantee all writes survive every failure mode.

### Creating a New Cluster in a Completely Isolated Environment

When six Redis nodes are **empty of data, belong to no other Cluster, and run strictly in an authorized lab**, you can run the orchestration command:

```bash
redis-cli --cluster create   127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002   127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005   --cluster-replicas 1
```

This command **configures/creates a cluster**—it is not read-only. Never run it on production, nodes holding important data, or hosts belonging to another Cluster. In Windows PowerShell, line continuation syntax differs from Bash; enter it on a single line or use proper PowerShell syntax.

Then verify:

```bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
redis-cli --cluster check 127.0.0.1:7000
```

## 21. Java Lettuce: RedisClusterClient Instead of Plain RedisClient

Java Lettuce example against a **Cluster lab**:

```java
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

public class RedisClusterTopologyExample {
    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
                "redis://127.0.0.1:7000");

        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            var redis = connection.sync();

            String profile = "lab:cluster:{42}:profile";
            String counter = "lab:cluster:{42}:views";

            redis.set(profile, "active");
            long views = redis.incr(counter);

            System.out.println("Profile = " + redis.get(profile));
            System.out.println("Views = " + views);
        } finally {
            client.shutdown();
        }
    }
}
```

**Explanation:**

- Use `RedisClusterClient` so the client computes slots, queries topology, and handles Cluster redirects.
- Seed endpoint `127.0.0.1:7000` is only an entry point; production should configure multiple seed nodes and topology refresh rather than relying on a single address.
- `{42}` places both keys in the same slot; however, **the example code does not create a transaction**, so `SET` and `INCR` remain independent calls.
- When a primary changes, the client must refresh topology, reconnect, and handle exceptions and deadlines; **never** blindly retry `INCR` if sent with a lost reply.
- If using TLS/ACL, configure authentication/routing properly for **all endpoints advertised by the Cluster**.

### Refreshing Topology in Real Applications

Lettuce offers options such as **periodic topology refresh** and **adaptive refresh on redirect/connection events** depending on version. Configure them after checking actual dependency APIs, cap refresh frequency, and monitor topology update counts. Do not assume builder names or defaults match across all Lettuce releases.

### Reading from Replicas

To optimize reads, some clients support `ReadFrom.REPLICA_PREFERRED` or equivalent settings. This **changes read consistency**: replicas can lag. Use only for stale-tolerant workloads, measure replication lag, and handle role switches.

## 22. Cluster Failure Detection and Redis Streams

A Redis Stream is a **Redis key**; a Stream key also belongs to exactly one hash slot. If `orders:{tenant42}:events` belongs to primary B, then B's replicas copy that Stream and its metadata per replication/persistence mechanisms.

After B fails over, inspect:

```redis
CLUSTER KEYSLOT orders:{tenant42}:events
XINFO STREAM orders:{tenant42}:events
XINFO GROUPS orders:{tenant42}:events
```

Depending on permissions/endpoints, check pending entries:

```redis
XPENDING orders:{tenant42}:events group:billing
```

**This is an example group name**: `XPENDING` only succeeds when the Stream and group exist. Groups, pending entries, and event payloads face risks of lag or loss of unreplicated/unpersisted writes, so never conclude a queue is healthy solely from `cluster_state:ok`.

Java worker applications must recover connections, keep consumer groups going, claim un-ACKed tasks, and use idempotency to avoid duplicate side effects. If processing messages across multiple shards/Streams, design per-shard/group consumers or proper orchestration—do not expect a single XREADGROUP across all primaries to share a transaction.

## 23. Networking, Containers, and NAT: Wrong Addresses Prevent Cluster Startup

In Docker/Kubernetes, data nodes may advertise internal addresses routable only inside one network namespace. Example:

```text
Node advertises: 172.18.0.4:7000@17000
Java on another host: cannot route to 172.18.0.4
=> redis-cli -c / Java client receives MOVED yet fails to connect
```

Items to verify:

- Both data ports and bus ports **must be reachable** among nodes per Cluster rules.
- Advertised addresses/hostnames must be reachable from relevant clients and peers.
- Depending on Redis version, `cluster-announce-ip`, `cluster-announce-port`, `cluster-announce-bus-port`, or hostname announcement settings must match the deployment.
- NAT/container port mapping can break the `bus port = data port + 10000` assumption unless announce/port settings are adjusted.
- TLS between nodes and clients must match the ports/protocols peers use.
- Node IDs and `nodes.conf` need persistent storage per Kubernetes/volume design; never share runtime files across multiple pods.

**Never run a production Redis Cluster as multiple containers on a single VM and call it host-level HA.** That is a lab model to observe routing; a host failure will still take down every node at once.

## 24. Observing and Alerting on Node States

| Metric / tool | Meaning | How to use |
| --- | --- | --- |
| `CLUSTER INFO cluster_state` | Whether node sees Cluster ok/fail | Alert on sustained fail, verify across multiple nodes |
| `cluster_slots_assigned/ok/pfail/fail` | Slot coverage and status | Alert on missing/FAIL slots, distinguish topology changes |
| `cluster_known_nodes` | Number of known nodes | Detect nodes dropping out of cluster |
| `cluster_size` | Number of primaries holding slots | Do not confuse with total cluster node count |
| `CLUSTER NODES flags` | `master/slave/fail?/fail/handshake` | Diagnose roles, links, and node errors |
| `CLUSTER LINKS` | Cluster bus links and related state | Investigate bus disconnects, buffers, network/TLS |
| `INFO replication` | Replica lag/role/link | Gauge failover readiness |
| `INFO persistence` | AOF/RDB/save/rewrite state | Connect RPO/backup to HA |
| CPU, RAM, disk, network | Bottlenecks, latency, eviction, packet loss | Separate true node failure from overload |
| Java client redirects/reconnects | MOVED/ASK, timeouts, topology refresh | Measure real impact on the application |
| API p95/p99, error rate | Business readiness | Ultimate SLO indicator |

### Diagnosing by Symptom

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Node shows `fail?` | Missed PONG within timeout, network jitter, pause | `CLUSTER NODES` across nodes, bus connectivity |
| Node shows `fail` | FAIL threshold met | Failover election, eligible replica, epoch |
| Stuck in `handshake` | Node has not completed discovery/gossip | Ports, announce IP, ACL/TLS, node ID |
| Data port works, bus `disconnected` | Firewall/TLS/routing on bus port | Check bus and `CLUSTER LINKS` |
| `cluster_state:fail` | Missing/down slots or coverage policy | `CLUSTER INFO`, slot layout, node flags |
| Repeated MOVED after failover | Stale client slot map, topology refresh error | Cluster-aware client, advertised addresses |
| ASK during reshard | Slot is migrating | Check migrating/importing, migration progress |
| CROSSSLOT | Multi-key keys in different hash slots | Hash tags/key design, do not blindly retry |
| Promoted replica lost writes | Replication lag before failover | Check RPO against external ACK ledger, idempotency |
| Cluster has enough nodes yet missing slots | Some slots unassigned/lack primary | Check ownership, topology repair runbook |
| Old node rejoins abnormally | Divergent metadata/epoch/role | Do not hand-edit `nodes.conf`, verify cluster membership |

## 25. Failover Drills and Measuring RTO/RPO

**Only perform fault injection on authorized lab/staging Redis Clusters.** Never run `DEBUG SEGFAULT`, kill nodes, block bus ports, or run `CLUSTER FAILOVER` on production/shared clusters "just to see."

### Controlled Lab Drill

A replica can request a coordinated role switch via:

```redis
CLUSTER FAILOVER
```

Run this command **on an eligible replica** to request a coordinated failover per Redis Cluster mechanics. There are `FORCE`/`TAKEOVER` modes carrying higher split-brain/data-loss risks; **do not use arbitrarily**—they are reserved for special operational emergencies.

A valid measurement drill:

1. Use `CLUSTER NODES` and `CLUSTER SHARDS` to confirm primaries/replicas.
2. Issue ordered write markers and record ACKs in a **data source independent** of Redis.
3. Record T0 when inducing the fault per an approved runbook.
4. Track PFAIL → FAIL (as applicable), election, promotion, and config epoch.
5. Measure Redis data readiness, Java client reconnect, and API/worker return to target latency/throughput.
6. After promotion, verify **every ACKed write before the incident**, not just the final ID.
7. Reconcile Streams, groups/pending, TTLs, and external side effects.
8. Summarize observed RTO/RPO, connection errors, MOVED/ASK, duplicate retries, and recommendations.

### Target vs. Measured Results

```text
Target RTO: 30 s
T0 primary fails
T1 FAIL observed             11 s
T2 replica promoted          17 s
T3 Java reconnects           23 s
T4 API business-ready        35 s
=> Observed business RTO = 35 s, MISSED target

ACKed writes: 1000
Recovered and verified: 999
=> Lost ACKed writes: 1 (time-based RPO measured separately from ACK timestamps)
```

These numbers are **illustrative** and do not represent real Redis performance. One test run does not prove an SLA; repeat across scenarios and record hardware, network, and replication lag conditions in full.

## 26. Hands-On Exercises

### Exercise A — Reading Roles and Slot Ownership

On a six-node Cluster lab:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
```

Record a table for each node: ID, endpoint, bus port, flags, master-id, slot range, link-state. Explain why `cluster_known_nodes:6` and `cluster_size:3` do not contradict each other.

### Exercise B — Hash Slots, Same-Slot, and CROSSSLOT

```redis
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{42}:total
CLUSTER KEYSLOT cart:{77}:items
```

Predict which two keys share a slot. Run a valid multi-key operation on the two keys sharing a hash tag; test a cross-slot multi-key operation in the lab and explain `CROSSSLOT`. Why shouldn't all keys be put in `{all}`?

### Exercise C — Distinguishing Data Port and Bus Port

For nodes `7000`–`7005`, list default bus ports and inspect `CLUSTER NODES` / `CLUSTER LINKS`. Design a firewall matrix covering Java→data ports and node↔bus ports. If bus ports are blocked while data ports stay open, what symptoms do you expect?

**Do not block ports on a shared cluster**; simulate only in an isolated lab.

### Exercise D — PFAIL, FAIL, and Promotion Process

Draw the state machine:

```text
Healthy -> PFAIL (local suspicion) -> FAIL (cluster confirmation)
                                 |
                                 +-> Replica + majority: failover
                                 +-> Otherwise: slot outage/cluster degradation
```

Explain why a 15-second timeout does not equal a 15-second business RTO; distinguish `fail?` from `fail` and explain the role of the majority of slot-holding primaries.

### Exercise E — Routing During Resharding

Suppose the client believes A holds slot 1200, while the Cluster is moving the slot to B:

- When is `ASK` returned vs. `MOVED`?
- Why is `ASKING` not a signal to permanently modify the slot map?
- Why must the Java client bound redirects, and what should it do when a write's reply is lost?
- Can `CROSSSLOT` be resolved by adding more retries?

### Exercise F — Designing a Cluster for a Learning Platform

The application has 20 Java services, multiple tenants, Redis Hashes for profiles, Sorted Sets for rankings, and per-tenant Streams.

1. Propose key patterns and hash tags for key sets genuinely requiring multi-key operations.
2. Choose primary/replica counts based on RAM/load, not mechanically from tenant counts.
3. Place replicas in appropriate failure domains so a primary and its replica do not fail together.
4. Configure cluster-aware clients with multiple seed nodes, topology refresh, timeouts, and idempotency.
5. Define monitoring for slot coverage, node flags, bus links, replication lag, and RTO/RPO.
6. Explain how to handle a Stream shard losing its primary when its replica lags.
7. Outline backup/restore plans for losing an entire zone, not just single-node failover.

## 27. Self-Assessment Questions

1. How many hash slots does Redis Cluster have, and what is their purpose?
2. How does a primary differ from a replica in slot ownership and write authority?
3. Does a replica hold a copy of the entire Cluster?
4. Why doesn't Redis Cluster need Sentinel to elect failovers?
5. How does hash tag `{42}` help multi-key operations?
6. What benefit is lost by putting all keys into `{all}`?
7. What types of information travel over the cluster bus?
8. Why does a node need both a data port and a bus port?
9. What is the default bus port for data port 7000?
10. What does `CLUSTER NODES` return, and what does `myself` mean?
11. Can the `slave` flag still appear in output?
12. How do `fail?` and `fail` differ in error confirmation level?
13. Why does `disconnected` not automatically mean a node is FAIL?
14. How does `cluster_known_nodes` differ from `cluster_size`?
15. How does `cluster_slots_assigned` differ from `cluster_slots_ok`?
16. When a primary has no living replicas, what happens to its slots?
17. Redis Cluster failover elections require a majority of which nodes?
18. Why is config epoch related to topology rather than a business timestamp?
19. How does `CLUSTER SHARDS` differ from `CLUSTER SLOTS` in purpose and version?
20. Is `CLUSTER LINKS` used to inspect client traffic or the cluster bus?
21. How does MOVED differ from ASK during slot migration?
22. Why do Java clients need RedisClusterClient instead of a fixed primary IP?
23. What consistency risk do replica reads introduce?
24. Can writes already ACKed by a primary be lost after promotion?
25. Why is `cluster_node_timeout` not equal to RTO?
26. Does Cluster make cross-primary transactions ACID?
27. When should Redis Cluster be used over Sentinel, and when is sharding unnecessary?
28. Why must `nodes.conf` metadata be writable and separate per node?
29. Is opening data ports sufficient if bus ports are blocked by a firewall?
30. What evidence should measure RPO/RTO for a Java application?

## 28. Conclusion

**Redis Cluster combines data partitioning with per-shard self-recovery.** **Primaries** own sets of hash slots, while **replicas** copy data from a specific primary and can be promoted when eligible. The **cluster bus** is the internal inter-node channel for gossip, failure detection, slot configuration, and failover; Java clients still send data through the **data port**.

To read Cluster status accurately, use `CLUSTER NODES` to analyze node IDs, roles, `fail?`/`fail`/`handshake`, master-id, and link-state; use `CLUSTER INFO` for slot coverage and Cluster health, `CLUSTER SHARDS` for primary/replica topology, and `CLUSTER LINKS` to diagnose the cluster bus. When slots/roles change, a **cluster-aware Java client** must handle `MOVED`/`ASK`, topology refreshes, reconnects, and writes with uncertain outcomes.

Cluster does not automatically provide cross-slot transactions, strong consistency on replica reads, or **zero data loss** across failovers. You must measure replication lag, backups/persistence, RPO/RTO, choose hash tags intentionally, and place primaries/replicas in appropriate failure domains. Only when the data model, network, Java client, and recovery procedures align does Cluster genuinely deliver higher throughput and availability.

### References

- Redis Docs — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): slots, gossip, node failure detection, failover, consistency.
- Redis Docs — [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): operating Redis Cluster and topologies.
- Redis command reference — [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/), [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/).
- Redis command reference — [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/), [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/), [CLUSTER LINKS](https://redis.io/docs/latest/commands/cluster-links/).
- Redis command reference — [CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/), [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/), [READONLY](https://redis.io/docs/latest/commands/readonly/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
