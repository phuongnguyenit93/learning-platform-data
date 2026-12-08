# Creating a Cluster and Inspecting Slot Allocation

## 1. Why Create a Redis Cluster?

Redis can run as a standalone server, a primary with replicas, or a **Redis Cluster** splitting data across multiple primaries. When dataset size, request volume, or availability needs outgrow a single node, Cluster provides **sharding via hash slots** combined with replicas and failover within the same topology.

Example of a Java application using Redis for shopping carts, sessions, profile caches, and counters:

~~~text
Java service
    |
    v
Redis Cluster
    +-- Primary A: a set of hash slots --> Replica A'
    +-- Primary B: a set of hash slots --> Replica B'
    +-- Primary C: a set of hash slots --> Replica C'
~~~

In this lesson, the goal is not merely running the cluster creation command successfully. Learners must verify that **all 16,384 hash slots are assigned**, identify which node owns which slots, distinguish replicas from primaries, and test whether Redis Cluster routes keys properly. A cluster reporting `cluster_state:ok` is a helpful condition, yet insufficient to conclude that actual data or load is evenly balanced.

### Learning Objectives

After this lesson, you can:

1. Explain a Redis Cluster diagram with primaries, replicas, the cluster bus, and **16,384 slots**.
2. Create a six-node Redis lab consisting of three primaries, each with one replica.
3. Use `redis-cli --cluster create`, `--cluster check`, and `CLUSTER INFO`, `NODES`, `SHARDS`, `SLOTS`, `KEYSLOT`.
4. Distinguish **slot allocation** from **actual key count, RAM usage, and traffic distribution**.
5. Understand slot computation from CRC16 and hash tags `{...}`, and recognize `CROSSSLOT`, `MOVED`, and `ASK` errors.
6. Verify slot coverage, replica mapping, Redis node IDs, and link status after restarts.
7. Write a Java Lettuce cluster-aware client and recognize common design mistakes.
8. Prepare checklists for deployment, network security, monitoring, and hands-on testing in an **isolated lab**.

## 2. Redis Cluster Partitions Data Using 16,384 Hash Slots

Unlike standalone Redis holding the entire keyspace in one instance, Cluster maps every key to an integer slot in the range:

\[
0\leq \operatorname{slot}(key)\leq 16383.
\]

Total number of slots:

\[
2^{14}=16\,384.
\]

Each hash slot is assigned to **one primary responsible for serving keys in that slot** during a steady cluster state. Replicas copy their primary's data to assist recovery.

~~~text
0                                                           16383
|-----------------|-------------------|----------------------|
|  Primary A      |   Primary B       |   Primary C          |
|  slot range A   |   slot range B    |   slot range C       |
|-----------------|-------------------|----------------------|
    Replica A'         Replica B'            Replica C'
~~~

The slot segments in the diagram are illustrative only. A primary does not have to own **a single contiguous range**; after resharding, it can own multiple non-contiguous ranges.

### Concepts Not to Confuse

- **A slot is not a key.** One slot can hold 0, 1, or very many keys.
- **A slot is not a replica.** A replica copies a primary; it does not receive an independent slot set to serve writes.
- **A slot is not a logical database.** Redis Cluster typically uses only DB 0; `SELECT` to other DBs is not a key-partitioning mechanism.
- **A slot is not a disk or physical partition.** Redis distributes keys via the logical slot → primary mapping.

## 3. How Are Keys Mapped to Slots?

For a key without a special hash tag, Redis Cluster computes:

\[
\operatorname{slot}(key)
=\operatorname{CRC16}(key)\bmod16384.
\]

Here, the hashed input is **the byte sequence of the key name**, not the value content. Thus `cart:42` and `cart:43` may land in two different slots; adding a large value to a key does not change its slot.

### Hash Tags: An Important Exception

Redis Cluster supports syntax enclosing a substring in curly braces:

~~~text
cart:{customer42}:meta
cart:{customer42}:items
~~~

With a valid hash tag, Redis hashes **`customer42`** instead of the entire key name, placing both keys in the same slot:

\[
\operatorname{slot}(\texttt{cart:\{customer42\}:meta})
=\operatorname{slot}(\texttt{cart:\{customer42\}:items}).
\]

This is especially useful when needing multi-key operations or Lua/Functions requiring keys to share the **same slot**.

**Do not attach the same tag to all keys** like `{all}` if you want sharding: all such keys will land in **a single slot**, creating a hotspot despite having multiple primaries.

## 4. Six-Node Lab Topology: Three Primaries and Three Replicas

A common hands-on setup:

| Component | Lab Redis node | Role after cluster creation |
|---|---|---|
| Redis 1 | `127.0.0.1:7000` | One of three primaries or replicas per assignment |
| Redis 2 | `127.0.0.1:7001` | One of three primaries or replicas per assignment |
| Redis 3 | `127.0.0.1:7002` | One of three primaries or replicas per assignment |
| Redis 4 | `127.0.0.1:7003` | One of three primaries or replicas per assignment |
| Redis 5 | `127.0.0.1:7004` | One of three primaries or replicas per assignment |
| Redis 6 | `127.0.0.1:7005` | One of three primaries or replicas per assignment |

After running cluster create with `--cluster-replicas 1`, the tool will attempt to assign **three primaries and one replica per primary**. **Do not hardcode** an assumption that "7000–7002 are definitely primaries" in code or runbooks: always read the actual mapping from `CLUSTER NODES` / `CLUSTER SHARDS`.

### Why Not Just Two Servers?

A two-server lab does not adequately represent a Redis Cluster with multiple primaries owning slots and handling failover. With six instances on **a single machine**, learners can observe sharding and replication, yet **have no tolerance against losing the entire machine**. Production must spread nodes and replicas across appropriate failure domains.

## 5. Two Port Types: Data and Cluster Bus

A Redis Cluster node needs a **client channel** and a **cluster bus channel** to communicate internally with peers.

With a default/chosen data port of `7000`, in standard configs the default bus port is:

\[
7000+10000=17000.
\]

Lab example:

| Client port | Default bus port |
|---:|---:|
| 7000 | 17000 |
| 7001 | 17001 |
| 7002 | 17002 |
| 7003 | 17003 |
| 7004 | 17004 |
| 7005 | 17005 |

The bus port can be configured separately using appropriate Cluster settings. Do not treat adding 10,000 as an invariant when a node uses a custom bus port.

### Network Warnings

- Clients (Java apps, `redis-cli`) access the data port.
- Redis nodes must communicate over **bus ports** and announced endpoints.
- Open **only the necessary ports** between nodes/applications.
- Never expose the cluster bus or Redis data port to the public Internet.
- Redis Cluster with NAT, Docker port mapping, or Kubernetes requires accurate announce IP/port configuration.

A node may answer `PING` on its data port yet **fail to form a stable cluster** if bus ports are blocked by a firewall.

## 6. Prerequisites Before Starting the Lab

The examples below target **a Linux/WSL machine or POSIX environment with `redis-server` and `redis-cli` installed**, using six loopback ports.

Prerequisites:

1. Ports `7000..7005` and `17000..17005` are not occupied by other services.
2. Each Redis instance uses a **separate data directory**.
3. No instance holds data that must be preserved.
4. Redis version supports Redis Cluster and compatible `redis-cli --cluster` tooling.
5. Permissions to create directories, write RDB/AOF/nodes config, and open loopback ports.
6. Sufficient RAM/disk for six Redis processes.
7. Never use production addresses or mount volumes holding real keys into the lab.

**Safety scope:** this lesson describes commands for learners to run on a **private Redis lab**. Never run `--cluster create` or reset/reshard commands against a Redis instance serving a live application.

## 7. Each Node Must Have Its Own redis.conf and Data Path

Sample configuration for node 7000:

~~~conf
port 7000
bind 127.0.0.1
protected-mode yes

cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 5000
cluster-announce-ip 127.0.0.1
cluster-announce-port 7000
cluster-announce-bus-port 17000

appendonly yes
dir /path/to/redis-cluster-lab/7000
logfile /path/to/redis-cluster-lab/7000/redis.log
daemonize yes
~~~

**Replace** `/path/to/...` with a real local path and repeat the configuration for each port.

### Why Separate Directories?

Each node must maintain:

- `nodes.conf` managed automatically by Redis, storing node IDs and cluster state.
- Separate AOF/RDB persistence, avoiding overwriting other nodes' files.
- Separate logs to identify which node hit an error.

If six instances write the same `nodes.conf` or AOF into one directory, cluster state and data can overwrite each other and conflict.

### Do Not Hand-Edit nodes.conf

`cluster-config-file nodes.conf` **is not a user-edited config file**. Redis manages it whenever a node meets peers, receives slots, changes roles, or updates topology. Set parameters in `redis.conf`, use supported Cluster commands, and preserve node metadata across restarts.

## 8. Creating Six Configurations in a Linux/WSL Lab

The Bash snippet below creates lab directories and config files at `$HOME/redis-cluster-lab`, then starts six Redis processes **on loopback**. Read carefully and run only when those ports hold no data needing protection.

~~~bash
set -eu
base="$HOME/redis-cluster-lab"
mkdir -p "$base"

for port in 7000 7001 7002 7003 7004 7005; do
  dir="$base/$port"
  bus=$((port + 10000))
  mkdir -p "$dir"

  cat > "$dir/redis.conf" <<EOF
port $port
bind 127.0.0.1
protected-mode yes
daemonize yes
cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 5000
cluster-announce-ip 127.0.0.1
cluster-announce-port $port
cluster-announce-bus-port $bus
appendonly yes
dir "$dir"
logfile "$dir/redis.log"
EOF

  redis-server "$dir/redis.conf"
done
~~~

Check the six processes:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  echo "checking $port:"
  redis-cli -h 127.0.0.1 -p "$port" PING
done
~~~

If all return `PONG`, the processes are listening. **Yet that does not mean the cluster is formed**, since at this point they are Cluster-enabled Redis nodes with no slots assigned.

### Notes on WSL, Docker, and Multi-Host Setups

Loopback `127.0.0.1` works when all six Redis processes share one network namespace. If each node runs in its own container/pod, `127.0.0.1` points to **that container itself** and cannot advertise reachable addresses to peers. In that case, use an internal network, mutually reachable announce IPs/ports, and appropriate deployment setup; never copy a localhost script verbatim and expect Cluster to run across containers.

## 9. Creating the Cluster with redis-cli --cluster create

When all six Redis nodes are empty, run:

~~~bash
redis-cli --cluster create \
  127.0.0.1:7000 \
  127.0.0.1:7001 \
  127.0.0.1:7002 \
  127.0.0.1:7003 \
  127.0.0.1:7004 \
  127.0.0.1:7005 \
  --cluster-replicas 1
~~~

The tool typically:

1. Checks that nodes are eligible to form a cluster without conflicting config/data.
2. Groups them into **three primaries** and assigns replicas.
3. Distributes all **16,384 slots** across the primaries.
4. Introduces nodes to each other and establishes topology.
5. Prints the assignment plan and prompts for confirmation.
6. Re-checks the final state once nodes converge.

Read the output before typing `yes`. Depending on the tool/version, `--cluster-yes` can auto-confirm, yet **should not** be used when manually checking an unverified environment.

### Do Not Run create on Nodes Already Holding Data

Never use the cluster create command to "upgrade in place" a production Redis storing keys. Moving from standalone to Cluster is a **planned migration**, not a `--cluster create` command run casually on instances with real data.

## 10. Confirming the Cluster Covers All 16,384 Slots

On a lab node:

~~~bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
~~~

A healthy result usually looks like:

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
~~~

### Meaning of Each Field

| Field | Interpretation |
|---|---|
| `cluster_state:ok` | The node considers the cluster ready by its own evaluation |
| `cluster_slots_assigned` | Number of slots assigned an owner |
| `cluster_slots_ok` | Number of slots considered operating normally |
| `cluster_slots_pfail` | Number of slots tied to nodes suspected of failure |
| `cluster_slots_fail` | Number of slots tied to failed nodes |
| `cluster_known_nodes` | Total Redis nodes known in topology |
| `cluster_size` | Number of primaries serving slots per cluster evaluation |

For the six-node lab, the target is `16384 assigned`, `16384 ok`, `0 pfail/fail`, `6 known nodes`, `3 size`. However, **this is sample data**, not fixed values for every moment: during failover or resharding, fields may temporarily change.

## 11. Verifying with redis-cli --cluster check

~~~bash
redis-cli --cluster check 127.0.0.1:7000
~~~

The tool connects and reads cluster metadata, showing:

- Current primaries and replicas.
- Slot ranges owned by each primary.
- Slot coverage status.
- Any conflicting/mismatched states or migrating slots.
- A summary like **all 16384 slots covered** if the cluster is fully assigned.

**Do not infer backward** from `cluster_state:ok` alone that every node is serving Java requests over SSL/ACL properly, that data is evenly balanced, or that replica lag is 0. `--cluster check` mainly verifies Cluster structural validity and slot allocation within the tool's scope.

### Tip When Results Differ Between Nodes

If querying `CLUSTER INFO` on 7000 and 7001 temporarily yields different results, check whether the cluster is converging, has a network partition, has blocked cluster bus links, or nodes have not discovered all peers yet. Never run `CLUSTER RESET HARD` to "resync" production nodes.

## 12. CLUSTER NODES: Inspecting Roles, Slots, and Links

~~~bash
redis-cli -p 7000 CLUSTER NODES
~~~

Each line generally has the format:

~~~text
<node-id> <endpoint> <flags> <master-id> <ping> <pong> <epoch> <link-state> [slots...]
~~~

Simulated, abbreviated example:

~~~text
nodeA 127.0.0.1:7000@17000 myself,master - ... connected 0-5460
nodeB 127.0.0.1:7001@17001 master - ... connected 5461-10922
nodeC 127.0.0.1:7002@17002 master - ... connected 10923-16383
nodeD 127.0.0.1:7003@17003 slave nodeA ... connected
nodeE 127.0.0.1:7004@17004 slave nodeB ... connected
nodeF 127.0.0.1:7005@17005 slave nodeC ... connected
~~~

Tokens like `nodeA`/`nodeB` are **placeholders**; real node IDs are generated strings from Redis. Slot ranges are also one illustrative split, not a fixed assignment rule by port number.

### How to Read It

- `myself`: the node to which the command was sent.
- `master`: primary.
- `slave`/replica: copy of the primary whose ID appears in the master ID column.
- `connected`: cluster link status.
- `fail?`, `fail`, or other flags: node is suspected/marked failed.
- `0-5460`: example of a slot range owned by a primary.
- `@17000`: announced cluster bus port formatted per version/endpoint.

Do not parse `CLUSTER NODES` with a naive `split(" ")` assuming a fixed field/slot-range count. For application topology discovery, use a cluster-aware client or `CLUSTER SHARDS` instead of writing a custom production parser.

## 13. Even Slot Allocation: Math for Cross-Checking

With three primaries:

\[
\frac{16384}{3}=5461\text{ remainder }1.
\]

A **nearly even** split can be:

| Hypothetical primary | Illustrative slot range | Slot count |
|---|---|---:|
| A | 0–5460 | 5,461 |
| B | 5461–10922 | 5,462 |
| C | 10923–16383 | 5,461 |
| Total | 0–16383 | **16,384** |

Do not miscount inclusive endpoints. The number of slots in `a..b` is:

\[
b-a+1.
\]

For instance, 0 through 5460 contains **5,461 slots**, not 5,460.

### Must Every Primary Have Exactly 5,461 Slots?

No. When a cluster is resharded or nodes are added/removed, slot counts can diverge significantly. Slot balance also depends on operational goals; do not manually adjust mappings just because two primaries differ by one slot.

## 14. CLUSTER SHARDS: Structured Topology View

On Redis versions supporting `CLUSTER SHARDS`, on one node:

~~~redis
CLUSTER SHARDS
~~~

The output structures **shards**, each containing:

- One or more slot ranges.
- Nodes belonging to the shard.
- Node ID, primary/replica role, endpoint/port, and related status.

### Why Know SHARDS?

- Clearly separates **slot ranges** from **primary + replicas** groupings.
- Useful when building modern cluster observability tooling.
- Machine-readable format is cleaner than inferring everything from `CLUSTER NODES` strings.

In Redis 7+, `CLUSTER SHARDS` is the primary interface for clients to fetch topology. On older Redis versions, this command may not exist; use `CLUSTER SLOTS` and `CLUSTER NODES` as supported.

### Do Not Confuse Replicas with Independent Slot Owners

When a shard has one primary and one replica, **the slot range belongs to the primary**; the replica copies data for failover/reads per policy. Counting a replica as an additional slot-owning primary leads to wrong total slot conclusions.

## 15. CLUSTER SLOTS: Listing Slot Ranges

~~~redis
CLUSTER SLOTS
~~~

Returns slot ranges along with primary and corresponding replica endpoints. Semantic illustration:

~~~text
startSlot endSlot primaryEndpoint replicaEndpoint ...
0         5460     nodeA           nodeD
5461      10922    nodeB           nodeE
10923     16383    nodeC           nodeF
~~~

The real output is a RESP structure (nested arrays), not an exact text table like above. `CLUSTER SLOTS` is widely supported and still useful, though newer versions prefer `CLUSTER SHARDS` for richer topology metadata.

### Checking Coverage by Ranges

1. Collect all ranges owned by primaries.
2. Verify every slot **0..16383** has exactly one owner in steady state.
3. No gaps or invalid overlaps.
4. Verify replicas belong to the intended primaries.

During resharding, some slots may show `migrating`/`importing`; do not enforce "strict static state" during controlled transitions.

## 16. CLUSTER KEYSLOT: Verifying Where a Key Lands

Commands:

~~~redis
CLUSTER KEYSLOT "lab:cluster:cart:42"
CLUSTER KEYSLOT "lab:cluster:cart:43"
~~~

return an integer in `0..16383`. To see **where the key actually routes**, take the returned slot and look it up in `CLUSTER SHARDS` / `CLUSTER SLOTS`.

### Testing Hash Tags

~~~redis
CLUSTER KEYSLOT "lab:cart:{42}:meta"
CLUSTER KEYSLOT "lab:cart:{42}:items"
CLUSTER KEYSLOT "lab:cart:{99}:meta"
~~~

The first two commands **must return the same slot** when hash tag `{42}` is parsed validly. The key with `{99}` usually gets a different slot, though always verify with the command instead of guessing from the digits `99`.

**Do not confuse CLUSTER KEYSLOT with asking whether the key exists.** The command hashes the key name; even if the key has never been created, it still returns the expected slot.

## 17. redis-cli -c: Redirecting to the Slot-Owning Primary

Connect to any node:

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000 SET lab:cluster:demo "hello"
redis-cli -c -h 127.0.0.1 -p 7000 GET lab:cluster:demo
~~~

Depending on the slot of `lab:cluster:demo`, primary 7000 may **not be the owner**. With `-c` enabled, `redis-cli` handles `MOVED`/`ASK` redirections appropriately in Redis Cluster.

Without cluster mode:

~~~bash
redis-cli -h 127.0.0.1 -p 7000 GET lab:cluster:demo
~~~

if the key belongs to another node, you may see:

~~~text
(error) MOVED <slot> <host>:<port>
~~~

**This is not key corruption or Redis losing data.** It tells the client to send the command to the node owning the slot.

### Practical Conditions

The endpoint Redis returns in `MOVED` must be reachable from the client. A cluster running under Docker/NAT with wrong announce IPs can cause `redis-cli -c` to receive the right redirect yet fail to reach the target address.

## 18. CROSSSLOT: Constrained Multi-Key Operations

Two keys in different hash slots usually cannot participate in an **atomic multi-key** Redis Cluster operation on one node.

~~~redis
MGET lab:cart:{42}:meta lab:cart:{99}:meta
~~~

If both keys map to **two different slots**, the server may return:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

Some cluster-aware clients offer **scatter/gather** features for certain independent read/write operations by splitting them into multiple commands; that is a client feature and **does not make a cross-slot MGET atomic on Redis**.

### Fixing When Business Logic Needs Keys in the Same Slot

~~~redis
MGET lab:cart:{42}:meta lab:cart:{42}:items
~~~

Both keys share hash tag `{42}` so they share a slot. In this example, values must be Strings for `MGET` to return meaningful results, and remember missing keys return nil per element.

Do not lump all carts into one tag `{cart}`; a single hot slot will prevent other nodes from sharing the load.

## 19. Lua/Functions and Transactions Must Also Respect Slots

Mechanisms such as:

~~~redis
MULTI
SET cart:{42}:meta "active"
SET cart:{42}:counter "1"
EXEC
~~~

or Lua scripts taking multiple `KEYS` require all involved keys to be placed in the right slot when running on Redis Cluster.

A script:

~~~lua
local a = redis.call("GET", KEYS[1])
local b = redis.call("GET", KEYS[2])
return {a, b}
~~~

called with:

~~~text
KEYS[1] = lab:cart:{42}:meta
KEYS[2] = lab:cart:{42}:counter
~~~

satisfies the same-slot condition. Never hide key names in `ARGV` and concatenate key names inside Lua to "bypass" routing checks; Redis needs to know the key scope for Cluster to function properly.

### Do Not Use Hash Tags to Bypass Resource Limits

Hash tags group **keys that truly must be operated on together** into one slot. They do not make the server run distributed transactions across shards, nor guarantee that the slot's load is balanced.

## 20. Slot Allocation Differs from Actual Key Distribution

Suppose three primaries have nearly identical slot counts:

~~~text
Primary A: 5,461 slots
Primary B: 5,462 slots
Primary C: 5,461 slots
~~~

Yet the dataset might be:

~~~text
Primary A: 1,000,000 keys, mostly large values
Primary B:    50,000 keys, small values
Primary C:    30,000 keys, small values
~~~

Why?

- Key counts per slot vary with input distribution.
- A few large keys or **hot keys** dominate RAM/QPS.
- Hash tags accidentally funnel many keys into few slots.
- Access patterns, TTLs, and evictions differ.
- Slot allocation balances **slot count**, without automatically measuring per-key cost.

**Key takeaway:** seeing `cluster_slots_assigned:16384` and ~5,461 slots per primary **does not prove** memory, key counts, or CPU/QPS are balanced.

## 21. Inspecting Capacity and Load on Each Primary

On **each node actually holding the primary role**, use appropriate inspection commands:

~~~redis
INFO memory
INFO keyspace
INFO stats
INFO commandstats
DBSIZE
ROLE
~~~

Understand that:

- `DBSIZE` on a Cluster node reports the keyspace of **the queried node**, not the sum across all shards.
- `INFO keyspace` and `INFO memory` reveal local key counts and RAM.
- `INFO commandstats` provides node-level command stats, not a substitute for end-to-end latency metrics.
- Replicas may report similar key counts to their primary, yet must not be counted as an **independent data shard** when summing total dataset size.

A dashboard can sum metrics from **primaries** to estimate Cluster totals, provided it handles failover/resharding to avoid **double-counting replicas** or counting demoted nodes.

## 22. Counting Keys in a Hash Slot

Redis provides:

~~~redis
CLUSTER COUNTKEYSINSLOT <slot>
~~~

Example after finding the slot:

~~~redis
CLUSTER KEYSLOT lab:cart:{42}:meta
~~~

Suppose the **illustrative** output is `1234`; then send to **the node owning slot 1234**:

~~~redis
CLUSTER COUNTKEYSINSLOT 1234
~~~

This returns the local key count in that slot on the queried node. If sent to a node not owning the slot, the result may not reflect Cluster key count for that slot. Identify the owner via `CLUSTER SHARDS`/`NODES` first.

### Fetching Sample Keys in a Slot for Diagnostics

~~~redis
CLUSTER GETKEYSINSLOT 1234 10
~~~

This command returns **at most 10 keys** in slot 1234 from the queried node; it is not a stable pagination cursor over all keys. Use only for appropriate diagnostics/coordination, avoiding embedding it in unbounded application scan workflows.

### High Slot Count Does Not Mean Few Keys

A single slot can hold hundreds of thousands of keys if an application uses a shared hash tag. Thus when measuring a "hot slot," inspect **key count, RAM, bytes/value, QPS/latency, and workload profile** together.

## 23. CLUSTER INFO ok Can Still Hide Business Risks

A cluster may report:

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
~~~

yet still suffer from:

- One primary hitting 90% CPU or RAM from a hot key.
- Replica lag, unsafe for stale-sensitive reads.
- Java clients routing wrongly due to stale slot maps or unreachable announce IPs.
- Credentials/TLS valid on only some nodes.
- ACKed writes potentially lost after failover due to async replication.
- Cross-slot multi-key transactions returning `CROSSSLOT`.
- An app handling timeouts by retrying `INCR`, causing double counting.

### Multi-Layer Verification

**Cluster layer:** 16,384 slots covered, proper roles/replicas, healthy cluster bus and node flags.

**Data layer:** test keys route properly, appropriate types/TTLs/persistence.

**Application layer:** Java cluster-aware client reads/writes through redirects, handles retries/idempotency.

**Operations layer:** CPU/RAM/network/replica lag have headroom, alerts and backup/DR are ready.

## 24. Verifying Replicas: Which Replica Follows Which Primary?

Cluster is not just about splitting slots. With `--cluster-replicas 1`, verify each primary has a replica, rather than merely seeing six processes running.

On one node:

~~~redis
CLUSTER NODES
CLUSTER SHARDS
~~~

On each instance:

~~~redis
ROLE
INFO replication
~~~

For a replica in Cluster, you may see:

~~~text
role:slave
master_host:127.0.0.1
master_port:7001
master_link_status:up
master_sync_in_progress:0
~~~

Field names `master_*` and `slave_*` remain in Redis outputs across many versions even though this lesson calls them **primary/replica**.

### Confirm Three Things

1. Every primary has an appropriate replica.
2. Each replica has a **stable link** to the right primary.
3. Replicas have finished initial sync and caught up sufficiently before being used for reads or failover.

In a six-Redis single-host lab, losing the host **loses both primaries and replicas**. A replica on the same machine only simulates topology/failover at the process level, not true multi-machine HA.

## 25. Why Check Node IDs Instead of Just Ports?

Every Redis Cluster node has a **node ID** bound to its cluster state. In `CLUSTER NODES`, node ID is critical to:

- Know which primary owns which slots.
- Identify which node ID a replica follows.
- Recognize an existing node after a restart.
- Perform controlled slot/reshard/failover administration.

### Normal Restarts

If a node restarts with its **proper directory/`nodes.conf`**, it keeps its identity and cluster metadata needed to rejoin. Deleting `nodes.conf` arbitrarily before restart can give the node a new identity, disrupting topology and requiring special rejoin steps.

**Do not treat an IP/port change as an automatic identity change**. Node ID and announced address are separate concepts.

### Warning

Never hand-edit node IDs inside `nodes.conf`. To replace a node, change hosts, or reset a Cluster member, follow the proper add/remove node procedure and ensure slot/replica ownership is handled cleanly.

## 26. cluster_state:fail When Slots Are Incomplete

A cluster without full owners covering `0..16383` may fail to serve fully, depending on coverage config and node health.

Example:

~~~text
cluster_state:fail
cluster_slots_assigned:10923
cluster_slots_ok:10923
cluster_size:2
~~~

This is an **error state example**, not the normal output of cluster creation. It occurs when only part of the slots are assigned or the primary owning remaining slots is unavailable.

### Step-by-Step Troubleshooting

1. Check `CLUSTER INFO` across nodes.
2. Check `CLUSTER NODES` to see which slots/primaries are missing.
3. Check cluster bus/networking and membership.
4. Check if slot-owning nodes have failed or not yet converged.
5. If newly created, verify `redis-cli --cluster create` completed.
6. If post-failure, evaluate replica promotability and available data.

**Never** blindly run `CLUSTER ADDSLOTS` on an arbitrary node just to "hit 16,384" in production. Slot ownership must match existing data, history, replicas, and coordinated topology.

## 27. Role of cluster-require-full-coverage

Redis Cluster has a setting requiring **all slots to have coverage** for the cluster to continue serving:

~~~conf
cluster-require-full-coverage yes
~~~

When full coverage is enabled, missing slots/nodes can make the cluster refuse many requests to prevent inconsistent behavior. Some deployments set `no` to allow healthy slots to keep serving during an outage.

### Trade-Offs

| Policy | Potential benefit | Risk |
|---|---|---|
| Require full coverage | Clear fail-fast when the cluster lacks full slots | Can reduce availability even for healthy slots |
| Do not require full coverage | Healthy subset of slots keeps serving | App may see partial success, complicating multi-key workflows |

Do not toggle this policy just to dodge investigating why a node disconnected. You must know how your application handles **partial availability** and per-slot errors.

## 28. "node not empty" Error When Creating a Cluster

`redis-cli --cluster create` normally requires participating nodes to be clean, especially free of conflicting data or slot ownership.

If you encounter an error like:

~~~text
Node ... is not empty
~~~

check:

- Has the node previously belonged to another cluster?
- Does the node hold keys in DB 0?
- Does `nodes.conf` hold old slot/node membership?
- Is the AOF/RDB directory loading data from an old lab?
- Are you accidentally pointing at a production Redis or one managed by another service?

### Safe Resolution

If you genuinely need a **fresh lab**, the cleanest method is using **fresh instances with clean data directories**, dedicated ports, and clean configs. Never run `FLUSHALL` or `CLUSTER RESET HARD` on a node whose data ownership is uncertain. Resetting a cluster can wipe metadata/identity and cause outages if the node is a live member.

## 29. Nodes Failing to Handshake Over the Cluster Bus

A familiar Docker or multi-host scenario:

~~~text
Java / redis-cli -> data port: PONG
Node A          -> Node B cluster bus: connection refused/timeout
Cluster state   -> fail or fails to converge
~~~

Causes:

- Bus port is not open or not published/routed properly.
- `cluster-announce-ip` returns an address valid only to the node itself.
- Nodes on different subnets cannot reach the announced IP.
- Host firewall/ACL or cloud security group blocks connections.
- Port mapping for data port does not match announced bus port.
- Inconsistent TLS/cluster bus encryption config.

### Verification Principle

Test connectivity **from each node to its peers** over the exact network paths Redis uses, not just TCP from an operator's laptop to port 7000. Getting `PING` on the data port **does not** confirm the cluster bus works.

Never open all Redis ports to the public Internet to troubleshoot. Use private networks and minimize exposure.

## 30. Adding a New Node Differs from Creating a Cluster from Scratch

Once a cluster is running, adding a primary does **not automatically move 1/4 of the slots** to it.

The workflow typically involves:

1. Starting the new node with Cluster config and a clean directory.
2. Adding the node to membership, e.g., using `redis-cli --cluster add-node` where appropriate.
3. If added as a primary, running **controlled resharding/slot moves** so it actually owns data.
4. If a replica is needed, attaching the node to a target primary using supported tooling/topology.
5. Re-checking `CLUSTER SHARDS`, `CLUSTER INFO`, and before/after memory and load.

### Lab-Level Command Example

~~~text
redis-cli --cluster add-node <new-host:new-port> <existing-host:existing-port>
redis-cli --cluster reshard <existing-host:existing-port>
~~~

Placeholders above must be replaced with lab endpoints. The `reshard` command usually prompts interactively for target node ID, slot count, sources, and transfer choices. **Never** run in production without capacity planning, rollback plans, and timing controls.

### Why Slots Can Be Unbalanced After Scale-Out

The new node initially owns **0 slots**. `cluster_known_nodes` rises, yet `cluster_size` or slot distribution does not change as desired. Re-checking slot ownership after adding a node is therefore mandatory.

## 31. Resharding: Moving Slots Means Moving Keys

When moving a slot from primary A to primary B, Redis must move keys belonging to that slot and update cluster metadata. During transfer, the slot can be in states:

- `MIGRATING` on the source node.
- `IMPORTING` on the destination node.

Clients may receive `ASK` redirects during the transition window, in addition to `MOVED` for official slot owner updates.

~~~mermaid
flowchart LR
  J["Cluster-aware Java client"] --> A["Primary A: slot 5000 migrating"]
  A -->|"ASK for a moved key"| B["Primary B: slot 5000 importing"]
  A -.->|"Once completed, owner B"| C["MOVED/slot map B"]
  B --> C
~~~

The diagram illustrates the concept and does not exhaustively depict every moved/unmoved key redirect case.

### Difference Between MOVED and ASK

| Redirect | Meaning | Client action |
|---|---|---|
| `MOVED slot host:port` | Slot has another owner under current topology | Send to designated node, update slot map |
| `ASK slot host:port` | **Temporary** redirect during migration | Send `ASKING` to target node before the command, do not treat as permanent owner change |

Cluster-aware clients handle these details automatically; applications should not build custom routers via regex matching Redis error strings when Lettuce/Jedis Cluster is available.

## 32. Java Lettuce: Creating RedisClusterClient

Java applications should use a **cluster-aware client**, not a standalone `RedisClient` pinned to port 7000 hoping every key works.

Example with Lettuce and a Redis Cluster lab:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

import java.time.Duration;
import java.util.List;

public class RedisClusterSlotsDemo {
    public static void main(String[] args) {
        List<RedisURI> seeds = List.of(
            RedisURI.create("redis://127.0.0.1:7000"),
            RedisURI.create("redis://127.0.0.1:7001"),
            RedisURI.create("redis://127.0.0.1:7002")
        );

        RedisClusterClient client = RedisClusterClient.create(seeds);
        ClusterTopologyRefreshOptions refresh =
            ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();
        client.setOptions(
            ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build()
        );

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                connection.sync();

            String keyA = "lab:cart:{42}:meta";
            String keyB = "lab:cart:{42}:items";

            redis.set(keyA, "active");
            redis.set(keyB, "3");

            System.out.println(redis.get(keyA)); // active
            System.out.println(redis.get(keyB)); // 3
            System.out.println(redis.mget(keyA, keyB));
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Takeaways from the Example

- Configuring **multiple seeds** improves startup topology discovery resilience.
- Lettuce tracks slot ownership and routes commands to the appropriate node.
- `enablePeriodicRefresh` and adaptive refresh reduce stale slot maps during failover/resharding.
- Keys `{42}` intentionally share a slot; multi-key commands can execute server-side when other contracts hold.
- Never hardcode replica or primary roles by lab port after cluster creation.

**Note:** APIs/options and reconnect behavior depend on the Lettuce version; production needs ACLs, TLS, timeouts, backpressure, and retry/idempotency policies. This code is a learning sample, not benchmark or failover-hardened.

## 33. Checking Connections and Permissions After Redirect

A cluster-aware client can receive a valid `MOVED` yet fail to connect to the target if:

- Advertised internal addresses are unreachable from the JVM.
- The target node lacks matching TLS/ACL settings.
- Password/username differs across nodes.
- Cluster topology refresh fails to update added/removed nodes.
- Hostname verification mismatches certificates.
- Firewall opens 7000 while other primaries listen on 7001/7002.

### Java Client Checklist

1. Discovery from seed nodes has permission to read topology.
2. Client can connect to **every primary** keys may route to.
3. Client handles `MOVED`/`ASK` and topology refreshes.
4. ACLs and TLS are valid across all advertised endpoints.
5. During failover, writes are not sent indefinitely to a replica.
6. Timeouts never prove an earlier command failed to run.
7. `CROSSSLOT` errors are classified as key-design bugs, never retried indefinitely.

Never disable authentication on target nodes just because Java fails on redirects.

## 34. Redis Cluster Can Lose ACKed Writes During Failover

Cluster has replicas, yet normal replication remains **asynchronous**:

~~~text
T0 Client SET x 42 -> Primary A returns OK
T1 A has not yet replicated x=42 to Replica A'
T2 A dies
T3 A' is promoted to serve A's slots
T4 Client GET x from A' -> may see old value or nil
~~~

Slot coverage can return to 100%, yet the most recent ACKed data may be lost.

### Related Limitations

- `WAIT` waits for replication offset ACKs from a number of replicas, which does not equal fsyncing every node.
- `WAITAOF` on supporting Redis versions waits for AOF fsync acknowledgments, yet still is not an absolute distributed transaction.
- Redis Cluster failover and quorum rules aid HA, but do not replace an authoritative data store when committed data cannot be lost.
- When a client times out after `INCR` or `XADD *`, retries can produce duplicate side effects if the first attempt succeeded.

Cluster should be viewed as a **sharded HA system with specific consistency constraints**, not a distributed database supporting cross-shard ACID transactions.

## 35. Placing Replicas Across Failure Domains

In a six-node lab on one machine:

~~~text
Host H:
  primaries A/B/C
  replicas A'/B'/C'
~~~

If **Host H loses power**, all nodes vanish. The cluster has no HA against host loss.

A realistic design should place:

- A primary and its replica on **different hosts**.
- Across availability zones/racks to minimize common-mode failures.
- Monitor inter-zone network costs and replication latency.
- Ensure enough active nodes/primaries remain for Cluster readiness.
- Avoid putting all replicas on a single host just because it has spare CPU.

**Replicas reduce the risk of losing a Redis process/host when placed properly**, yet are not immutable backups; accidental key deletions or bad data still replicate.

## 36. Cluster and Persistence: What Does It Protect?

Each primary/replica can configure its own RDB/AOF and volume. In the lab:

~~~conf
appendonly yes
~~~

was enabled to observe persistence, yet enabling AOF **does not** turn cluster creation into a backup/restore solution.

Essential elements:

- Durable disks/volumes on nodes.
- Appropriate AOF/RDB and fsync intervals.
- Independent backups with restore drills.
- Defined RPO/RTO per failure domain.
- Monitoring of replication lag and disk/CoW memory.
- When backing up multiple shards, understand the risk that snapshots are **not taken at a single cluster-wide point in time**.

Never treat a `dump.rdb` from primary A as a backup of the whole Redis Cluster. It holds only that node's slice of keys per its slot ownership and state at snapshot time.

## 37. Checking Each Node After Restart in the Lab

To verify node rejoin after restart, test only in the lab:

1. Write several test keys across different slots.
2. Confirm `CLUSTER INFO` is healthy and snapshot `CLUSTER NODES` state.
3. Stop **one replica** cleanly, never all nodes at once.
4. Restart it with the **same data directory, config, and `nodes.conf`**.
5. Check node ID, replication link, and synchronization.
6. Read back the test keys.

Only then consider testing controlled failover—never use learning exercises as a reason to break a shared cluster.

### Why Do nodes.conf and Volumes Matter?

If a restart changes a node's ID, wipes persisted data, or announces a different address, the cluster may not recognize it as the previous member. A service process restarting successfully does not guarantee its topology is right.

### What to Check After Restart

~~~redis
CLUSTER INFO
CLUSTER NODES
ROLE
INFO replication
INFO persistence
~~~

Specifically check whether a former replica still follows the **right primary** and whether it is triggering a load-heavy full resync.

## 38. CLUSTER INFO Fields for Monitoring

Besides the basic fields in section 10, Cluster may report:

~~~text
cluster_current_epoch
cluster_my_epoch
cluster_stats_messages_sent
cluster_stats_messages_received
cluster_stats_messages_ping_sent
cluster_stats_messages_pong_received
...
~~~

Field names, units, and detail vary across Redis versions. **Config epochs** establish recency/slot ownership within Cluster; never use epochs as application transaction numbers.

### Minimum Metrics for Dashboards

| Category | What to observe |
|---|---|
| Slot coverage | Assigned/OK/PFAIL/FAIL |
| Membership | Known nodes, primary/replica counts, fail flags |
| Cluster bus | Link state, message traffic, and network errors |
| Per-primary load | CPU, memory, key count, ops/s, latency |
| Replication | Offset gap, link status, full/partial sync |
| Client routing | `MOVED`, `ASK`, `CROSSSLOT`, timeouts |
| Persistence | RDB/AOF status, disk capacity |
| Application | p95/p99 latency, error rate, retries, cache hit |

Never rely solely on cluster-wide averages: one hot primary can spike latency for a subset of the keyspace while others sit idle.

## 39. Redis Cluster Errors Are Not Always Slot Errors

| Symptom | Possibility | How to verify |
|---|---|---|
| `CLUSTERDOWN Hash slot not served` | Slot owner unavailable or insufficient coverage | `CLUSTER INFO`/`NODES`, bus/network |
| `MOVED` | Client queried a non-owner node | Use `redis-cli -c` or cluster-aware Java |
| `ASK` | Slot/key mid-migration | Inspect migrating/importing, client ASKING |
| `CROSSSLOT` | Multi-key command spans different slots | `CLUSTER KEYSLOT`, hash tags |
| `ERR This instance has cluster support disabled` | Node lacks `cluster-enabled yes` | Check instance config |
| `READONLY` | Write sent to replica | Route writes to primary |
| Cluster bus timeout | Bus port/announce IP/firewall | Test connectivity between Redis nodes |
| "Node is not empty" on create | Leftover keys/slots/metadata | Use fresh lab instances, do not reset blindly |
| `NOAUTH`/`NOPERM` | Wrong auth/ACL, including redirected nodes | Check permission configs |
| Client fails to connect to redirect target | Redis advertises unreachable address | Fix announce/network topology |
| One node hot despite even slots | Hot key/hash tag/data skew | Analyze RAM/CPU/ops and key schema |

**Method:** classify whether the issue lies in **cluster topology**, **network**, **key design**, **client routing**, or **persistence/auth** before adjusting configs. No single reset command fixes every root cause.

## 40. Designing Keys to Avoid Hot Slots

Suppose an application uses:

~~~text
cache:{all}:product:1
cache:{all}:product:2
cache:{all}:product:3
...
~~~

All share hash tag `{all}`, landing in one slot; even with 16,384 slots evenly split, this creates a **hot shard**.

An alternative for independent keys:

~~~text
cache:product:1
cache:product:2
cache:product:3
...
~~~

CRC16 hashes the full key name, giving keys the chance to distribute across slots. When multiple keys of the **same entity** must participate in an atomic operation, tag **per entity**:

~~~text
cart:{user:42}:meta
cart:{user:42}:items
cart:{user:42}:version
cart:{user:43}:meta
cart:{user:43}:items
~~~

User 42's keys share a slot; user 43 usually lands in another slot. A **hot user** is still possible: all data of a single oversized entity cannot be split automatically when hash tags intentionally co-locate it.

## 41. Choosing Between Co-Location and Distribution

This is a design trade-off:

| Goal | Key choice | Trade-off |
|---|---|---|
| Scatter per-product cache | Independent keys, no shared tag | Multi-key product groups hard to update atomically |
| Multi-key transaction within one cart | Tag `{cartId}` | One hot cart concentrates on one slot |
| Increment global counter | Single key or dedicated design | One hot key does not scale out automatically |
| Increment independent counters | Sharded counters/buckets by design | Reads must aggregate totals and manage consistency |
| Scatter a huge tenant | Partition by entity/bucket | Cannot run cross-slot multi-key commands |

Do not pick a hash tag just because it "looks structured": it directly determines data placement. Conversely, do not omit hash tags if business logic **requires** atomic multi-key execution in Redis Cluster.

## 42. Re-Checking Slots After Renaming Keys

A key-name refactor can silently change slots:

~~~text
Before:
  order:{42}:status
  order:{42}:items

After:
  order:42:status
  order:42:items
~~~

After refactoring, the two keys are **no longer guaranteed to share a slot**. If the app runs Lua, `MULTI/EXEC`, or multi-key `MGET` on them, `CROSSSLOT` errors may start appearing after deploy.

### Migration Lessons

- Write `CLUSTER KEYSLOT` tests for key groups needing co-location.
- Treat key renames as **changing the data distribution schema**, not just swapping prefixes.
- Plan migration/TTL/backfill, since Redis will not perform cross-slot renames as a guaranteed transaction.
- When moving across slots, handle atomicity/consistency at the application layer if Redis lacks the primitive.

One small key-naming test can prevent major deployment outages when moving from standalone Redis to Redis Cluster.

## 43. Practice A — Checking Six Nodes Before Create

In the **Redis lab**:

~~~bash
for p in 7000 7001 7002 7003 7004 7005; do
  redis-cli -h 127.0.0.1 -p "$p" PING
  redis-cli -h 127.0.0.1 -p "$p" CLUSTER INFO
done
~~~

**Question:** do six `PONG` replies prove all slots are assigned?

**Answer:** not yet. `PING` only proves the data endpoints respond, whereas `CLUSTER INFO` before create shows the cluster lacks slots or a valid topology. You must run create and check coverage and routing afterward.

### Completion Criteria

- Six Redis instances created from six separate directories.
- No overlapping data/bus ports.
- No preserved data residing in any target nodes.
- Cluster state readable from each instance.

## 44. Practice B — Creating a Three-Primary, Three-Replica Cluster

~~~bash
redis-cli --cluster create \
  127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 \
  127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 \
  --cluster-replicas 1
~~~

**Questions:**

1. How many primaries own slots?
2. How many replicas?
3. What must total Cluster slots equal?

**Expected answers:** three primaries, three replicas; **16,384 slots** total. Exact port mapping depends on the tool's assignment and environment; verify real output with `CLUSTER SHARDS`.

### If Create Fails to Complete

Never manually add slots to an uncertain cluster. Inspect output, confirm each node is empty, verify configs and bus connectivity; to retry cleanly in the lab, use fresh instances/paths after identifying the root cause.

## 45. Practice C — Confirming Coverage

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli --cluster check 127.0.0.1:7000
~~~

**Question:** which fields suffice for a basic coverage check?

**Expected answer:**

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
~~~

`redis-cli --cluster check` should report no invalid slot gaps/overlaps and confirm all 16,384 slots. During active topology transitions, evaluate transient states rather than hardcoding "any single fail means delete the cluster."

## 46. Practice D — Counting Slots from Range Endpoints

Suppose `CLUSTER SHARDS` shows three ranges:

~~~text
A: 0..5460
B: 5461..10922
C: 10923..16383
~~~

**Task:** calculate slot count per primary and confirm no gaps/overlaps.

**Answer:**

\[
\begin{aligned}
A &= 5460-0+1=5461,\\
B &= 10922-5461+1=5462,\\
C &= 16383-10923+1=5461,\\
\mathrm{Total} &= 16384.
\end{aligned}
\]

Range A ends at 5460; B starts right at 5461; C starts right after 10922. This is **one valid example**, not a claim every create produces these exact ranges.

## 47. Practice E — Checking Slots of Hash-Tagged Keys

~~~redis
CLUSTER KEYSLOT lab:user:{42}:profile
CLUSTER KEYSLOT lab:user:{42}:settings
CLUSTER KEYSLOT lab:user:{43}:profile
~~~

**Question:** which results are guaranteed to be equal?

**Answer:** the first two keys share hash tag `{42}` so their slots match. Key `{43}` usually differs; check the actual output, since finite slots mean different tags **can theoretically collide modulo 16384**.

**Lesson:** hash tags provide **intentional co-location**, not a globally unique slot identifier dedicated to one user.

## 48. Practice F — MOVED Error and redis-cli -c

1. Pick a test key `lab:cluster:moved:demo`.
2. Compute its slot:

~~~redis
CLUSTER KEYSLOT lab:cluster:moved:demo
~~~

3. Use `CLUSTER SHARDS` to find the primary owning that slot.
4. Send GET from **a different node** using plain `redis-cli`.
5. Send the same command with `redis-cli -c`.

Example:

~~~bash
redis-cli -p 7000 GET lab:cluster:moved:demo
redis-cli -c -p 7000 GET lab:cluster:moved:demo
~~~

**Answer:** if 7000 does not own the slot, the non-cluster-aware call returns `MOVED`; the call with `-c` redirects to the endpoint in the response. If 7000 happens to be the owner, no `MOVED` occurs; pick another node to reproduce.

## 49. Practice G — CROSSSLOT and Fixing via Hash Tags

On the lab cluster:

~~~redis
CLUSTER KEYSLOT lab:cart:{42}:meta
CLUSTER KEYSLOT lab:cart:{99}:meta
~~~

If slots differ, run:

~~~redis
MGET lab:cart:{42}:meta lab:cart:{99}:meta
~~~

**Expectation:** Redis server rejects it with `CROSSSLOT`. Change to:

~~~redis
MGET lab:cart:{42}:meta lab:cart:{42}:items
~~~

**Expectation:** no cross-slot error when routed to the owning primary (using `redis-cli -c` to route). Keys may not exist yet so values can be nil; that is not a Cluster error.

**Lesson:** fix with a **valid key schema**, not by retrying the same cross-slot command.

## 50. Practice H — Inspecting Slot Owner and Key Count

Create a few keys sharing a tag:

~~~redis
SET lab:cart:{42}:meta active
SET lab:cart:{42}:items "sku-1,sku-2"
SET lab:cart:{42}:version "7"
~~~

To avoid `MOVED`, use `redis-cli -c` or connect directly to the primary owning the slot.

Then:

~~~redis
CLUSTER KEYSLOT lab:cart:{42}:meta
~~~

Suppose it returns `S`; substitute `S` with the **actual slot number**, then query **on the primary owning S**:

~~~text
CLUSTER COUNTKEYSINSLOT S
CLUSTER GETKEYSINSLOT S 10
~~~

**Question:** does counting at least three keys mean slot S is the only slot in Redis Cluster?

**Answer:** no. That is only one of 16,384 slots; many keys can share a slot via hash tags, while other slots sit on different primaries.

## 51. Practice I — Equal Slot Counts Yet Skewed Memory

Suppose:

| Primary | Slot count | Key count | Used memory |
|---|---:|---:|---:|
| A | 5,461 | 950,000 | 11 GiB |
| B | 5,462 | 40,000 | 0.8 GiB |
| C | 5,461 | 35,000 | 0.7 GiB |

**Question:** is the Cluster sufficiently balanced in RAM?

**Answer:** no. Slot counts look balanced, yet actual sizes, key counts, and load distribution are skewed. Check hot keys/hash tags, payload sizes, TTL/eviction, and ops/s. Consider key schema fixes, splitting hot keys, metric-driven resharding, and capacity planning; never assume slot-count rebalancing automatically solves data skew.

## 52. Practice J — Reading Cluster Topology After Restart

In the lab:

1. Record `CLUSTER NODES`, node IDs, roles, and slot map.
2. Stop **one replica** via an authorized lab procedure.
3. Restart with the **same config/data directory**.
4. Inspect `CLUSTER INFO`, `ROLE`, `INFO replication`.
5. Compare ID/role/primary link against pre-restart state.

**Question:** if the node restarts with a new ID because `nodes.conf` was lost, can we conclude "Redis preserves topology automatically"?

**Answer:** no. Preserving metadata and correct file paths is part of the Redis Cluster lifecycle. Never delete `nodes.conf` to induce faults in a shared environment.

## 53. Practice K — Java Client Connecting via Seed Nodes

The application uses `RedisClusterClient` as in section 32.

**Tasks:**

1. Configure three lab Redis Cluster seeds.
2. Write two keys sharing a hash tag via `SET`.
3. Read them via `GET` and `MGET`.
4. Verify slots with `CLUSTER KEYSLOT` from redis-cli.
5. Explain why port 7000 must not be hardcoded for every key.

**Answer:** a cluster-aware client fetches topology and routes commands to owner nodes; hash tags ensure the two demo keys share a slot. A standalone client pinned to 7000 receives `MOVED` when a slot belongs to another primary.

## 54. Practice L — Networking Design When Containerizing

Suppose:

~~~text
Container A: 172.20.0.2:7000, bus 17000
Container B: 172.20.0.3:7001, bus 17001
Container C: 172.20.0.4:7002, bus 17002
~~~

A learner maps data ports to the Windows host yet sets `cluster-announce-ip 127.0.0.1` inside **each container**.

**Question:** why do peer nodes fail to connect after `CLUSTER MEET`, or why does Java receive `MOVED` pointing to an unreachable address?

**Answer:** each container has its own network namespace; `127.0.0.1` points back to that container itself, not to peers. You must publish/announce endpoints routable among nodes and from clients per topology, with matching data/bus ports and security. Never open every port to the Internet as a workaround.

## 55. Practice M — Reviewing a Scale-Out Plan

Initial cluster:

~~~text
3 primaries, 3 replicas
16,384 slots fully covered
~~~

You add a new primary to membership.

**Questions:**

1. Does the new node automatically take ~1/4 of the slots?
2. How does the new node actually begin sharing workload?
3. What must be verified after resharding?

**Answer:** it does not automatically hold slots immediately after add-node. You must plan a **reshard** from existing primaries, monitor migration/ASK/MOVED, re-verify 16,384 slot coverage, node mapping, memory/ops, and client latency. Adding a replica copies an existing primary instead of creating an independent slot owner.

## 56. Practice N — Slot Coverage Does Not Mean Resilience

Suppose all six Redis nodes sit on **one physical machine**. `CLUSTER INFO` reports:

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_known_nodes:6
~~~

**Question:** if the machine loses power, can Redis Cluster still serve?

**Answer:** no. All six processes share one failure domain, so a host failure takes them all down. For production HA, place primaries/replicas across independent hosts/zones with proper networking/replication, persistence, and DR/backups. `cluster_state:ok` is not an infrastructure fault-tolerance certificate.

## 57. Quick Verification Workflow After Creating a Cluster

**Step 1.** Check `PING` on each node's data port to verify processes are alive.

**Step 2.** Run:

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli --cluster check 127.0.0.1:7000
~~~

Confirm 16,384 total slots and zero failed slots in steady state.

**Step 3.** Inspect:

~~~bash
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
~~~

Confirm three primaries and three replicas, accurate mappings, and cluster links connected.

**Step 4.** Write/read a demo key via a cluster-aware client:

~~~bash
redis-cli -c -p 7000 SET lab:cluster:health ok
redis-cli -c -p 7000 GET lab:cluster:health
~~~

**Step 5.** Verify a same-tag key pair:

~~~bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cart:{42}:meta'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cart:{42}:items'
~~~

Both slots must match.

**Step 6.** Compare `INFO memory`, `INFO keyspace`, and `DBSIZE` across primaries. Never judge RAM/QPS balance from slot counts alone.

**Step 7.** Inspect `INFO replication`, replica links/lag, and persistence state. Never treat a Cluster as ready if client routing works while all replicas have broken links.

## 58. Safely Stopping the Lab and Reusing Configs

Once done learning, shut down the six Redis instances **on the lab machine**, rather than killing processes arbitrarily by name:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  redis-cli -h 127.0.0.1 -p "$port" SHUTDOWN
done
~~~

This stops the corresponding Redis processes; never run if ports belong to other instances or hold live data. To restart the same cluster:

~~~bash
base="$HOME/redis-cluster-lab"
for port in 7000 7001 7002 7003 7004 7005; do
  redis-server "$base/$port/redis.conf"
done
~~~

**Never re-run `redis-cli --cluster create`** against existing data/`nodes.conf` of an already-formed cluster. That is a **new cluster creation** step, not a routine restart. After restarting, verify node IDs, slot coverage, roles, and replication instead of only PING.

### Starting Over from Scratch

Only recreate from scratch on **empty lab** Redis nodes whose old data you definitely do not need. Use fresh paths/ports or a controlled lab-only reset procedure. Never delete directories holding AOF/RDB/`nodes.conf` of instances not verified as test environments.

## 59. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Six Redis PONGs mean the cluster is healthy." | PONG only proves endpoints respond; membership, slots, and bus still need checking. |
| "Redis Cluster creates 16,385 slots, from 0 to 16384." | There are **16,384 slots**, indexed **0..16383**. |
| "Every Redis instance owns an equal share of slots." | Only **primaries** own slots; replicas follow primaries. |
| "A replica is an independent data shard." | A replica copies primary data, adding no new slot ownership. |
| "--cluster-replicas 1 always survives a machine loss." | If all nodes sit on one machine, host failure destroys everything. |
| "Data port 7000 alone lets Cluster build topology." | Cluster bus and valid announced endpoints are also needed. |
| "cluster-announce-ip 127.0.0.1 works across containers." | Each container's loopback is isolated. |
| "nodes.conf is a config file so I can edit it by hand." | It is Cluster metadata managed by Redis. |
| "CLUSTER INFO ok means RAM is evenly balanced." | Slot coverage differs from key/size/QPS distribution. |
| "5461 slots means 5461 keys." | A slot can be empty or hold many keys. |
| "Two keys with the same prefix share a slot." | CRC16 hashes the key name; only valid hash tags enforce co-location. |
| "Two different tags guarantee different slots." | CRC16 modulo 16384 can collide; verify with KEYSLOT. |
| "Hash tag {all} scales better." | It funnels all tagged keys into one slot, potentially creating a hotspot. |
| "MGET on two cross-slot keys is a client network error." | That is a server-side `CROSSSLOT` multi-key constraint. |
| "redis-cli -c creates cluster-wide transactions." | `-c` only follows redirects; it adds no atomicity. |
| "MOVED means Redis lost the key." | MOVED simply indicates the slot's current owner node. |
| "Both ASK and MOVED permanently update the slot map." | ASK is temporary during migration; MOVED reflects ownership. |
| "Adding a primary auto-rebalances slots immediately." | Usually requires resharding to transfer actual slots to the new primary. |
| "Cluster state ok means no writes can be lost on failover." | Replication is usually async; latest writes can be lost. |
| "Replicas always read data as fresh as the primary." | Replica lag causes stale reads. |
| "One RDB on one primary backs up the entire cluster." | Each primary holds only the keyspace slice of its owned slots. |
| "Losing nodes.conf does not affect identity." | Node ID/topology metadata can reset, complicating rejoin. |
| "READONLY is fixed by allowing writes on replicas." | Writes must route to a valid primary. |
| "Cluster-aware Java clients skip security on redirect targets." | ACL/TLS/network access is needed for all routed endpoints. |
| "CROSSSLOT fixes itself after enough retries." | Requires fixing key design or operation grouping. |

## 60. Checklist Before Deploying Redis Cluster to Production

- [ ] Is sharding truly necessary, or is standalone + replication sufficient?
- [ ] Confirmed Redis version/feature compatibility with the Java client?
- [ ] Primary/replica topology aligns with RPO/RTO and failure domains?
- [ ] Data ports and cluster bus ports properly configured and firewalled?
- [ ] All nodes advertise endpoints **routable from peers and clients**?
- [ ] Redis protected by private networks, ACLs, and TLS per deployment policy?
- [ ] Each node has its own data directory/volume, `nodes.conf`, and persistence?
- [ ] No shared AOF/RDB/nodes.conf files across multiple Redis instances?
- [ ] Ran `redis-cli --cluster check` and verified 16,384 slot coverage?
- [ ] Checked `CLUSTER INFO` and `CLUSTER NODES` across multiple nodes?
- [ ] Inspected `CLUSTER SHARDS`/`SLOTS` to verify primary/replica mapping?
- [ ] Verified hash slots for key pairs used in multi-key/Lua operations?
- [ ] Avoided overly broad hash tags that create hot slots?
- [ ] Measured RAM/key count/CPU/QPS per primary, not just slot counts?
- [ ] Understood `cluster-require-full-coverage` policy and app partial-failure handling?
- [ ] Distinguished `MOVED`, `ASK`, and `CROSSSLOT` in logging/retries?
- [ ] Java uses RedisClusterClient/JedisCluster or a suitable cluster-aware client?
- [ ] Java configured with multiple seeds, topology refresh, and bounded timeouts/backoff?
- [ ] Retries for `INCR`/`XADD`/scripts protected by idempotency/reconciliation when outcome is unknown?
- [ ] Replicas placed in separate failure domains from primaries for real HA?
- [ ] Monitoring configured for replication links/offsets/failovers and persistence status?
- [ ] Backup/restore drills cover the **whole cluster**, not a single shard?
- [ ] Capacity plan ensures full resyncs/resharding do not overload Redis?
- [ ] Runbooks exist for adding nodes, resharding, rolling restarts, and rollbacks?
- [ ] Tested client routing after failover in an isolated environment?
- [ ] Accounted for cross-zone costs, networking, and Cluster latency boundaries?

## 61. Summary

Creating a Redis Cluster means configuring **multiple primaries sharing 16,384 hash slots** alongside replicas to distribute data, scale serving capacity, and support failover. In a six-node lab, `redis-cli --cluster create ... --cluster-replicas 1` forms three primaries with three replicas. Afterward, essential checks include `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`/`SLOTS`, and `redis-cli --cluster check`, specifically confirming **all 16,384 slots are covered with zero failed slots in steady state**.

However, **slot allocation does not guarantee even workload distribution**. One primary can use far more RAM/CPU due to hot keys, hash tags, or large values despite holding similar slot counts. `CLUSTER KEYSLOT` verifies where a key maps, `{...}` hash tags keep co-dependent keys in one slot, and `CROSSSLOT` reminds us Redis Cluster does not automatically execute cross-shard transactions. `MOVED`/`ASK` are routing/topology signals handled by cluster-aware clients rather than data errors.

In production, also verify **cluster bus, announce addresses, ACL/TLS, persistence, replica placement, client discovery, and failover resilience**. Because Redis Cluster uses asynchronous replication by default, it does not guarantee zero write loss on crashes. Operational discipline means **creating clusters cleanly, verifying both slots and data, measuring per-primary load, bounding topology changes, preparing backups/restores, and testing clients through failovers**.

## References

- [Redis — Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — Cluster architecture, hash slots, cluster creation, and scaling.
- [Redis — CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/) — slot coverage, node count, cluster state.
- [Redis — CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/) — node ID, role, cluster bus, and slot owners.
- [Redis — CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/) — shard and replica topology.
- [Redis — CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/) — slot ranges and endpoints.
- [Redis — CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/) — computing hash slots for key names.
- [Redis — CLUSTER COUNTKEYSINSLOT](https://redis.io/docs/latest/commands/cluster-countkeysinslot/) and [GETKEYSINSLOT](https://redis.io/docs/latest/commands/cluster-getkeysinslot/) — inspecting keys by slot on a node.
- [Redis — CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/) — role switching in Cluster.
- [Redis — Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — primary/replica synchronization and HA limits.
