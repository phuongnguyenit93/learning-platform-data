# Terminology: Instance, Keyspace, Client, Shard, and Replica in Redis

When starting with Redis, phrases like "clients connect to an instance", "keys reside in the keyspace", "Cluster splits data into shards", or "replicas sync with the primary" are easy to confuse. These five terms describe **five distinct aspects** of the same system: where Redis runs, the dataset it manages, who uses the data, how data is partitioned, and how copies are maintained.

This lesson belongs to the **Redis Overview** section, establishing the groundwork for studying key design, caching, TTL, persistence, replication, clustering, Java clients, and performance diagnostics. The Cluster descriptions below primarily follow the **Redis OSS Cluster** model.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

- Accurately explain `instance`, `keyspace`, `client`, `shard`, and `replica`, and show how they relate to one another.
- Distinguish **instance vs. physical host**, **keyspace vs. data type**, **shard vs. replica**, and **client vs. connection**.
- Describe the path of a read/write request in standalone Redis, replication, and Redis Cluster.
- Understand the 16,384 hash-slot distribution rule in Redis Cluster and why a multi-key command may be restricted.
- Use `INFO`, `CLIENT LIST`, `DBSIZE`, `ROLE`, and `CLUSTER` commands to inspect these concepts in practice.

## 2. The Big Picture

| Term | Question It Answers | Brief Explanation |
| --- | --- | --- |
| **Instance** | **Where and under what configuration** is Redis running? | A running Redis server process managing its own memory, connections, and dataset. |
| **Keyspace** | Which **keys** exist within the scope of the data being examined? | The collection of keys and values in a logical Redis database; at the instance level, note an instance can contain multiple logical databases. |
| **Client** | **Who** is sending commands to Redis? | An application, library, or tool speaking the Redis protocol; usually over one or more network connections. |
| **Shard** | **Where is data partitioned** to scale capacity and write load? | A subset of keys assigned to a single primary under a sharding mechanism. |
| **Replica** | **Where are copies** of the data kept? | A Redis instance receiving replicated data from a primary, typically asynchronously. |

A quick mental model:

- **Instance** is a place where Redis executes.
- **Keyspace** is the keys stored and accessible per database inside that execution environment.
- **Client** is the party sending read/write commands.
- **Shard** is one slice of the system's data when keys are divided across multiple primaries.
- **Replica** is an instance holding a copy of a primary's data.

Not every Redis deployment has shards or replicas. A standalone deployment can have just **one instance**, one client application, and keys in the default database.

## 3. Instance — A Running Redis Server

A **Redis instance** typically refers to **a single Redis server process** launched with its own configuration and state. It has its own memory, client connection list, stored keys, persistence mode, and replication role.

Example:

```text
Java Application
     |
     | TCP / RESP
     v
redis-server (instance A)
  - access address: redis-a.example:6379
  - configuration and memory resources
  - logical database (e.g., db0)
  - data: session:abc, user:42, stats:visits...
```

The address and port above are illustrative. A single virtual or physical machine **can run multiple Redis instances** on different ports/configurations; an instance can also run inside a container. Therefore:

- **An instance is not synonymous with a physical host** or the entire operating system host.
- **An instance is not synonymous with a Cluster**: a Cluster consists of multiple coordinating Redis instances.
- In Redis Cluster documentation, the word **node** is commonly used for an instance participating in the Cluster. A node can hold either a primary or replica role.

Parameters such as `maxmemory`, eviction policy, persistence, and connection count govern an instance's behavior. For example, when an instance runs out of memory under its configured policy, keys belonging to different features sharing that instance can all be affected.

### 3.1. Inspecting an Instance

These examples assume a standalone Redis serving on port `6379` on the practice machine:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO memory
redis-cli -h 127.0.0.1 -p 6379 INFO replication
```

- `PING` checks connectivity; normally returns `PONG` if connection and permissions are valid.
- `INFO server` provides Redis server details such as version and process characteristics.
- `INFO memory` provides memory metrics.
- `INFO replication` reports the replication role and related information.

`INFO` describes **the instance to which the command was sent**. If you inspect another node in a Cluster, metrics and key counts can differ.

## 4. Keyspace — The Space of Keys

Redis stores data in **key → value** pairs. Values can have types such as String, Hash, List, Set, Sorted Set, Stream, etc. **Keyspace** is the collection of keys manageable/queryable within the scope of a logical Redis database. Keyspace is not an additional data type like Hash or Stream.

Example in database `0`:

```text
Keyspace (database 0)
├── session:abc           -> String
├── user:42               -> Hash
├── users:online          -> Set
├── leaderboard:weekly    -> Sorted Set
└── stream:orders         -> Stream
```

Each key name identifies **one typed value** inside its database. Colons `:` in key names are an **application convention**, creating neither directories nor isolated namespaces inside Redis. Keys `user:42` and `user:42:cart` are two independent keys.

### 4.1. Logical Databases and Keyspace Scope

In standalone Redis, configuration can enable multiple logical databases, usually numbered `0`, `1`, `2`, etc. Redis defaults to 16 logical databases in common configurations, though that count can be changed.

- New connections normally start in database `0`.
- The command `SELECT 1` switches **the current connection's database** to database `1`, if that database exists.
- The exact same key name string can exist in database `0` and database `1` with two different values.
- Logical databases still share resources and configuration of **the same instance**; they are not a tenant isolation mechanism or an independent security boundary.

**Redis OSS Cluster only supports database `0` and does not allow switching to other databases via `SELECT`.** Consequently, in Cluster setups, applications typically separate key groups via naming conventions like `app:users:42`.

### 4.2. Inspecting the Keyspace Without Listing Every Key

```bash
redis-cli -p 6379 SET session:abc "user:42" EX 600
redis-cli -p 6379 HSET user:42 name "Linh" tier "gold"
redis-cli -p 6379 TYPE user:42

redis-cli -p 6379 INFO keyspace
redis-cli -p 6379 DBSIZE
redis-cli -p 6379 --scan --pattern 'user:*'
```

Explanation:

- `TYPE user:42` returns `hash` because that key's value has type Hash.
- `INFO keyspace` typically includes lines like `db0:keys=...,expires=...,avg_ttl=...` for databases currently holding keys. These are statistics on **the queried instance**, not an automatic sum across all nodes.
- `DBSIZE` returns the number of keys in **the selected database of the connection to that instance**.
- `redis-cli --scan --pattern 'user:*'` iterates keys in batches using `SCAN`. When data changes during iteration, the result must not be treated as a consistent snapshot; a key may also appear multiple times.

In Redis Cluster, a `SCAN` command sent to one node only scans keys currently residing on **that node**. To gather statistics or scan across the whole Cluster, all relevant primaries/shards must be checked.

> **TTL and keyspace:** `SET ... EX 600` sets a key's lifetime. Keys can disappear due to expiration or deletion. Therefore, the key count and set of keys in the keyspace change over time; "written once" does not mean a key lasts forever.

### 4.3. Avoid Confusing "Keyspace" with "Keyspace Notifications"

Redis has a **keyspace notifications** feature to broadcast Pub/Sub notifications for certain events like key modifications or expirations when configured. This is an **event-observation feature**, distinct from keyspace itself as the collection of keys. Pub/Sub notifications are not a durable event log for replay when a client disconnects.

## 5. Client — The Command Sender and Its Connections

A **Redis client** can be:

- The `redis-cli` command-line tool.
- A Java application using a Redis client library (e.g., Lettuce or Jedis).
- A Node.js, Python, Go, etc. service connecting to Redis.

Clients send commands via the Redis protocol (RESP) over configured connections; the Redis server executes the commands and returns results.

```mermaid
sequenceDiagram
    participant App as Application / client
    participant Redis as Redis instance
    App->>Redis: SET session:abc "user:42" EX 600
    Redis-->>App: OK
    App->>Redis: GET session:abc
    Redis-->>App: "user:42"
```

Distinguish between **client application** and **client connection**:

- One application can open **multiple connections** (pools, dedicated Pub/Sub connections, blocking connections, or connections to multiple nodes).
- Each connection maintains its own state, such as the active database in standalone mode, protocol mode, or other connection states.
- In Redis Cluster, a Cluster-aware client library may maintain connections to **multiple nodes**, route commands by hash slot, and handle redirect responses.

To inspect connections to an instance:

```bash
redis-cli -p 6379 CLIENT LIST
redis-cli -p 6379 INFO clients
```

`CLIENT LIST` displays connections known to the Redis instance (address, connection age, state, etc.). `INFO clients` gives aggregate client statistics. In environments with ACLs, inspection commands require corresponding permissions.

### 5.1. Why Does the Client Concept Matter?

Suppose application A just wrote `SET product:9:stock 12` to the primary, and immediately reads from a replica. If the replica has not yet received the change, the client may see a stale value. This is a **read-routing and consistency issue**, not a data-type error or a different keyspace.

Similarly, if one client runs `SELECT 1` in standalone mode while another connection in the pool remains on database `0`, they will see different sets of keys. Database selection must be managed consistently according to how the client library operates.

## 6. Shard — Data Partitioned for Horizontal Scaling

**Sharding** divides a system's keyset into **partitions** stored across multiple primaries. Each such slice is a **shard**. Sharding primarily serves capacity scaling and write/load distribution; it differs from replication, which duplicates the same data.

Illustration:

```text
Application keyset
   |
   +-- shard A (primary A): a subset of keys
   |
   +-- shard B (primary B): another subset of keys
   |
   +-- shard C (primary C): remaining keys
```

### 6.1. Hash Slots in Redis OSS Cluster

Redis OSS Cluster organizes its partitioning space into **16,384 hash slots**, numbered `0` through `16383`. Each key maps to a hash slot via a hash of the key; in principle:

```text
hash_slot = CRC16(key) mod 16384
```

In practice, **hash tag** rules can cause only a portion of the key name to enter the hash function. Hash slots are assigned to **primaries** in the Cluster. A primary's shard is the portion of data tied to the slots that primary owns.

Illustrative assignment example:

| Primary | Hash Slots Owned by Primary |
| --- | --- |
| A | `0–5460` |
| B | `5461–10922` |
| C | `10923–16383` |

This is just one possible split. Resharding can migrate slots and their corresponding keys from one primary to another. **A slot is a logical partitioning unit**, not a separate Redis process.

### 6.2. Hash Tags Keep Related Keys in the Same Slot

When a key name contains a valid pair of curly braces with non-empty content, Redis Cluster uses the substring inside the braces as a **hash tag** to compute the slot. For example:

```text
cart:{user42}:items
cart:{user42}:total
profile:{user42}
```

All three keys share the hash tag `user42`, so they map to **the same hash slot** despite having different prefixes/suffixes. This is useful when operations require multiple keys in the same slot.

Verification:

```bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{user42}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{user42}:total'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'profile:{user42}'
```

When sent to a valid Redis Cluster, all three commands return the same slot number. Port `7000` is merely an example port for a practice Cluster node.

**Point to remember:** multi-key commands in Redis Cluster generally require keys to reside in the same hash slot; otherwise they fail with an error like `CROSSSLOT`. Even two keys "on the same primary" but in different slots may not qualify for a multi-key command. Hash tags solve the need to co-locate specific key groups in one slot, though reusing one tag for too many keys can cause uneven load distribution.

### 6.3. How Does a Client Route to the Right Shard?

A Cluster-aware client typically computes a key's hash slot, looks up the slot → primary map, and sends the request to the appropriate node. While Cluster topology changes or slots migrate, a node may reply with a `MOVED` or `ASK` redirect. Clients must handle these responses; depending on the case, `ASK` relates to an ongoing slot migration phase.

`redis-cli -c` is an example of a client capable of following Cluster redirects. When using a Java library, enable/initialize Redis Cluster mode per the library's documentation instead of treating the Cluster as a fixed standalone endpoint.

## 7. Replica — Copies of Data from a Primary

A **replica** is a Redis instance receiving replicated data from a **primary**. In standard replication mode, the primary handles writes; replicas receive changes from the primary and may serve some read queries depending on configuration.

```mermaid
flowchart LR
    W["Write client"] --> P["Primary instance"]
    P -->|"Replication"| R1["Replica 1"]
    P -->|"Replication"| R2["Replica 2"]
    Q["Read client"] -->|"Read primary or replica<br/>per consistency needs"| P
    Q -.-> R1
```

Key points:

1. **A replica holds a copy of the primary it follows**, without creating a new data partition.
2. Replication is normally **asynchronous**: a primary can return success for a write command before replicas receive the change. Therefore, reading from a replica may observe stale data.
3. When a primary fails, a replica **can be promoted** to primary via an appropriate orchestration mechanism (such as Sentinel in non-Cluster deployments, or Redis Cluster failover). Simply having a replica does not mean automatic failover is configured.
4. Replication **does not replace persistence or backups**. Accidental deletions or bad updates on the primary can also replicate to replicas. During failover, some writes not yet propagated to the replica can be lost.

### 7.1. Distinguishing Shard and Replica

| Aspect | Shard | Replica |
| --- | --- | --- |
| Primary purpose | **Partition** data to increase capacity and distribute write load | **Replicate** data to improve availability and potentially scale reads |
| Data across nodes | Shards hold **different subsets of keys** | Replicas follow the **same logical dataset** as their primary, possibly with lag |
| Impact on total unique keys | Distributes unique keys across shards | Does not increase the system's count of unique logical keys |
| When a primary fails | Shard has no active primary until failover occurs | An eligible replica can be promoted if failover is configured |
| Considerations | Slots, routing, load distribution, multi-key commands | Replication lag, loss of unreplicated writes, read consistency |

Inspect the replication state of **one node** using:

```bash
redis-cli -p 6379 ROLE
redis-cli -p 6379 INFO replication
```

Outputs differ depending on whether the node is acting as a primary or replica. For instance, `INFO replication` typically lists role and upstream/downstream connection status. Do not assume an instance is a separate shard merely because it has replicas.

## 8. Combining All Five Concepts into a Redis Cluster Architecture

The following diagram illustrates a Redis Cluster consisting of **three shards**. Each shard has one primary instance and one replica instance; the client must know how to connect and route within the Cluster.

```mermaid
flowchart TB
    C["Java Application<br/>Redis Cluster-aware client"]
    C --> P1
    C --> P2
    C --> P3
    subgraph A["Shard A · group of hash slots"]
        P1["Primary A<br/>Redis instance"] -->|"replication"| R1["Replica A<br/>Redis instance"]
    end
    subgraph B["Shard B · group of hash slots"]
        P2["Primary B<br/>Redis instance"] -->|"replication"| R2["Replica B<br/>Redis instance"]
    end
    subgraph D["Shard C · group of hash slots"]
        P3["Primary C<br/>Redis instance"] -->|"replication"| R3["Replica C<br/>Redis instance"]
    end
```

Interpreting the diagram:

- **6 instances:** 3 instances acting as primaries and 3 instances acting as replicas.
- **3 shards:** 3 slices of the Cluster-wide logical keyspace, each managed by one primary.
- **3 replicas:** each replica copies the data of its corresponding primary; they are not 3 additional shards.
- **1 client application:** the application can maintain multiple connections across the instances.
- **Keyspace:** the application's keys are distributed across the 3 primaries by hash slot; counted logically, copies on replicas do not count as new application keys.

In Redis Cluster, distinguish two ways the word "keyspace" is used:

- **At the node/instance level**, keyspace stats commands report the portion of keys residing on the queried node.
- **At the application/Cluster level**, we usually refer to the full set of logical keys across the entire system, distributed over multiple primaries.

If a client sends `GET cart:{user42}:items`, the result is fetched from the node serving the corresponding slot. If that primary fails and failover succeeds, an eligible replica can take over the primary role; slot ownership and client routing endpoints may then update.

> The diagram depicts **logical relationships**. Placing instances across separate machines/zones, replica counts, failover policies, and memory limits must be decided according to actual deployment requirements.

### 8.1. Inspecting Redis Cluster

On a Redis Cluster node configured for practice:

```bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{user42}:items'
```

- `CLUSTER INFO` reports the overall Cluster state known to that node, including slots and nodes.
- `CLUSTER NODES` lists nodes, roles, connection info, and assigned slots.
- `CLUSTER SLOTS` returns the mapping of slot ranges to serving nodes; helpful for visualizing shards.
- `CLUSTER KEYSLOT` computes the slot for a key name; helpful for verifying hash-tag conventions.

`CLUSTER` commands target nodes running in Redis Cluster mode; they do not apply directly to a standalone Redis instance without Cluster enabled.

## 9. Practical Scenario: Online Store

Suppose an e-commerce application has these keys:

```text
session:tokenA                -> String, 15-minute TTL
user:42                      -> Hash, user profile
cart:{42}:items              -> Hash, items in cart
cart:{42}:discount           -> String, discount code or amount
inventory:product:9          -> String, stock count
leaderboard:weekly           -> Sorted Set, accumulated points
stream:orders                -> Stream, order events
```

Connecting each concept:

- **Client:** the Java service using a Redis library to send `GET`, `HSET`, `INCR`, `XADD`, etc.
- **Instance:** an individual Redis server managing memory, connections, and its assigned data.
- **Keyspace:** active key names such as `session:tokenA`, `user:42`, etc.; keys with TTL can expire.
- **Shard:** in Redis Cluster, these keys are distributed by hash slot across primaries. Keys `cart:{42}:items` and `cart:{42}:discount` are intentionally placed in the same slot using tag `42`.
- **Replica:** copies of each primary that can serve reads or be promoted on failover, though they may not yet have the latest updates.

This leads to two key design questions:

**1. "To scale product catalog data across multiple nodes, what do we add?"** If the current bottleneck is capacity or write load on a single primary, **sharding** splits data across multiple primaries. Adding replicas to a single primary does not increase the unique key capacity that primary can hold.

**2. "To increase fault tolerance when a primary stops, what do we add?"** Design **replicas combined with a failover mechanism**. You must verify acceptable data-loss limits because asynchronous replication and persistence carry distinct semantics.

For example, a "read-your-own-writes" requirement for inventory or payment status may require reading from the primary and designing consistency flows at the application layer; you cannot assume replicas always reflect the latest write.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "One physical host equals one Redis instance." | One host can run multiple instances; the same applies inside containers. |
| "An instance is always a shard." | An instance can stand alone, be the primary of a shard, or be a replica. |
| "Keyspace is a Hash containing all keys." | Keyspace is simply the set of keys within the database/node scope; each key has its own value type. |
| "The `:` character creates a security namespace." | It is a naming convention; it does not grant permissions or isolate data. |
| "`SELECT 1` is how data is separated in Redis Cluster." | Redis OSS Cluster uses only database `0`; Cluster partitions via hash slots. |
| "One client always corresponds to exactly one connection." | An application or client library can manage multiple connections and multiple nodes. |
| "Replicas store half the data to save RAM." | Replicas copy the dataset of the primary they follow, not a different partition. |
| "Having replicas means all writes are safe and reads are always up to date." | Replication is typically asynchronous; durability and read freshness are separate concerns. |
| "`DBSIZE` on a Cluster node counts the entire Cluster." | It reflects the key count of the database/node being queried, not an automatic total across all primaries. |
| "Two keys on the same primary can definitely use any multi-key command." | In Redis Cluster, many multi-key commands require keys to share the same **hash slot**, not merely the same primary. |

## 11. Self-Check

**Question 1.** Two Redis instances run on the same physical machine, listening on ports `6379` and `6380` respectively. Is this one or two instances?

**Answer:** Two instances. The physical machine is a hosting resource, not the unit defining an instance.

**Question 2.** Standalone Redis has `user:42` in database `0`. A client selects database `1` and `GET user:42` returns `nil`. Does this mean data in database `0` was deleted?

**Answer:** No. Logical database `1` has its own keyspace. Changing `SELECT` on one connection does not switch other connections.

**Question 3.** A Cluster has three primaries, each with two replicas. How many instances and how many shards are there in total?

**Answer:** **9 instances** (3 primaries + 6 replicas) and **3 shards**. The six replicas are six copies across the three shards, not six additional unique key partitions.

**Question 4.** `SET x 5` succeeds on the primary, then `GET x` from a replica returns `4`. Which term explains this phenomenon?

**Answer:** **Replica lag** due to asynchronous replication; consider how clients route reads and consistency requirements.

**Question 5.** Two keys `order:{42}:last` and `cart:{42}:items` fall into the same slot. What does this guarantee?

**Answer:** They are hashed using the same hash tag `42`, so they share the same **hash slot**. They will reside on whichever primary owns that slot, even if the slot migrates to another primary. Being in the same slot satisfies one key-placement prerequisite, though it does not by itself guarantee every business operation is correct or atomic.

## 12. Takeaways for Studying Further Redis Topics

When reading Redis architectures or logs, ask in order:

1. **Which instance** is handling the command and what is its role?
2. **Which key** in the keyspace/database is being manipulated, with what type and TTL?
3. **Which client, over which connection** is reading or writing?
4. If using Cluster, **which hash slot and shard** does the key belong to?
5. If replication is present, **which replica** follows the primary, and could sync lag affect read results or recovery?

These five questions help pinpoint whether an issue lies in key and data-type design, client connections, load distribution, or data replication. They also serve as the foundation for learning Redis caching, transactions, replication, clustering, Java clients, and performance diagnostics in upcoming lessons.
