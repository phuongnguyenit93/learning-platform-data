# Adding Nodes, Resharding Slots, and Migrating Data in Redis Cluster

When a Redis Cluster is running low on RAM or a group of primaries is handling excessive requests, simply **adding a Redis instance** does not automatically spread data out. Redis Cluster routes keys by **hash slot**; a newly joined primary normally **owns zero slots**, so it carries no data load until a **resharding** or **rebalancing** operation occurs. During migration, applications can still read and write, yet must properly handle transient states such as `ASK`, `MOVED`, and certain retryable errors.

This lesson explains the full sequence of operations:

1. **Add node:** introduce a new Redis node into Cluster topology, verifying cluster bus connectivity and membership.
2. **Reshard/rebalance:** transfer ownership of some of the **16,384 hash slots** from existing primaries to the new primary.
3. **Key migration:** move keys belonging to migrating slots, coordinate `MIGRATING` / `IMPORTING` states, then finalize ownership and update client routing.
4. **Post-change validation:** verify slot coverage, data, replicas, latency, resources, and recovery capability if an operation is interrupted.

This topic belongs to the **Redis Cluster** chapter of the Redis module for system development and operations: key/hash tag design, String/Hash/Set/Sorted Set/Streams, TTLs, replication, transactions, Lua, Java clients, and performance diagnostics. This guide teaches mechanisms and controlled operations, not a blanket runbook authorizing direct production changes without approval.

> **Version scope:** Procedures using `redis-cli --cluster add-node/reshard/rebalance` and `CLUSTER SETSLOT` states apply across many Redis Cluster versions, including Redis 7.x used in the lab. Redis Open Source 8.4 adds **atomic slot migration** via `CLUSTER MIGRATION`; that is a distinct feature and must not be assumed present on Redis 7.x. Before operating, verify the versions of Redis server, `redis-cli`, and the Java driver.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the relationship among **keys, hash tags, hash slots, primaries, and replicas**.
2. State why adding a new primary with **0 slots** does not automatically distribute data.
3. Distinguish `CLUSTER MEET`, `redis-cli --cluster add-node`, `reshard`, `rebalance`, and `CLUSTER REPLICATE`.
4. Describe the slot-migration phases using `IMPORTING`, `MIGRATING`, `MIGRATE`, and `CLUSTER SETSLOT ... NODE`.
5. Explain when clients receive `ASK` instead of `MOVED`, and why `TRYAGAIN` occurs when multiple same-slot keys are mid-transfer.
6. Assess impacts on TTLs, multi-key commands, transactions, Lua scripts, and Redis Cluster clients during resharding.
7. Choose how many slots to move and understand why **balancing slot counts does not guarantee balanced RAM/QPS**.
8. Prepare resource and monitoring checklists to prevent migration from overloading primaries/replicas.
9. Use `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`, `CLUSTER KEYSLOT`, `CLUSTER COUNTKEYSINSLOT`, and Cluster Manager for inspection.
10. Practice a Docker lab with 3 primaries, 3 replicas, and 1 new primary; create data, move slots, read back, and inspect topology.
11. Use a Java Lettuce cluster-aware client with topology refresh, avoiding hardcoded slot-to-node maps.
12. Build recovery plans for interrupted migrations, large keys, low RAM, or persistent client errors.

## 2. Foundation: 16,384 Hash Slots

Redis Cluster divides the keyspace into **16,384 slots**, numbered **0 to 16383**. Under standard routing:

\[
\operatorname{slot}(\text{key})
=\operatorname{CRC16}(\text{key})\bmod 16384
\]

Each slot has one **primary owner** at a time per Cluster configuration. Replicas do not independently own separate slots; they replicate data from their primary and can be promoted if the primary fails.

Example:

```text
Primary A: slots    0–5460        (5461 slots)
Primary B: slots 5461–10922       (5462 slots)
Primary C: slots 10923–16383      (5461 slots)

Total: 5461 + 5462 + 5461 = 16384 slots
```

These ranges are an illustrative model, not a state guaranteed by every `--cluster create` run. Real Redis instances may assign different ranges.

### 2.1. A Slot Is Not a Separate Physical Shard

One slot can hold **0, 1, or very many keys**. Redis does not create 16,384 separate databases; a slot is a routing unit grouping **keys** so ownership can shift to another primary.

Example:

```bash
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT user:42:profile
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT user:42:settings
```

Both keys can land in different slots despite sharing the `user:42:` prefix.

### 2.2. Hash Tags: Intentionally Placing Multiple Keys in One Slot

If a key name contains a valid curly-brace pair with non-empty content, Redis computes the slot from the substring inside the hash tag:

```text
order:{1001}:state
order:{1001}:events
order:{1001}:lock
```

These three keys share a slot because they share tag `{1001}`. That enables multi-key commands like `MGET`, `RENAME`, or transactions within the same Cluster scope if other constraints hold.

**Trade-off:** forcing all system keys into one tag like `{global}` creates a **hot slot**, preventing additional primaries from spreading that tag's load. Never design hash tags solely to bypass `CROSSSLOT` while ignoring scalability.

### 2.3. Node ID and Config Epoch

- **Node ID:** identifier of a Redis Cluster node, typically displayed in `CLUSTER NODES` or `CLUSTER MYID`. Not an IP or hostname.
- **Config epoch:** configuration generation metadata helping the Cluster resolve and propagate slot ownership.
- **Node address:** endpoint used for connections and gossip, which can change in containers/VMs.
- **Slot owner:** the primary assigned a slot by the Cluster, not a replica holding a copy of keys.

When resharding, ownership must be transferred by **destination node ID**, not simply by copying keys to an IP and editing client configs.

## 3. Four Operations Commonly Confused

| Operation | Goal | Moves keys immediately? | Notes |
| --- | --- | --- | --- |
| `CLUSTER MEET ip port` | Introduce a node into membership/gossip | **No** | Assigns no slots, does not guarantee desired role |
| `redis-cli --cluster add-node` | Add a new node via Cluster Manager | **Does not auto-balance data** | A new primary starts with 0 slots |
| `redis-cli --cluster reshard` | Move **specific slots** from source to target | **Yes**, for keys in those slots | Supports interactive or parameterized flags |
| `redis-cli --cluster rebalance` | Redistribute slot counts toward target balance | **Yes** | Balances slot count, unaware of real RAM/QPS |
| `CLUSTER REPLICATE node-id` | Make/set a node as replica of a primary | Receives data via replication, owns no slots | Unlike resharding |
| `CLUSTER SETSLOT` | Control per-slot state/ownership | Alone **does not move keys** | Must coordinate migration in exact order |

Two common scaling goals:

**Scaling data capacity:** add a **slot-owning primary** and migrate a portion of slots/keys to it.

**Increasing redundancy:** add a **replica** to an existing primary. Replicas raise resilience and can serve reads per policy, yet do not raise the write capacity of a primary shard.

A new node added as a replica rather than a primary typically needs no `reshard`; conversely, a new primary with 0 slots bears no write load from existing data.

## 4. From Three Primaries to Four Primaries: Before and After

Suppose a Redis Cluster has 3 primaries A/B/C, each with one replica and full slot coverage.

```mermaid
flowchart LR
    subgraph Before["Before scaling out"]
      A["Primary A<br/>~5461 slots"]
      B["Primary B<br/>~5462 slots"]
      C["Primary C<br/>~5461 slots"]
    end
    D["New Primary D<br/>0 slots"]
    A -->|"Reshard part of slots"| D
    B -->|"Reshard part of slots"| D
    C -->|"Reshard part of slots"| D
    D --> After["After completion<br/>D holds slots and keys"]
```

If the goal is splitting **slot counts evenly** across four primaries:

\[
16384 / 4 = 4096\ \text{slots/primary}
\]

We can move roughly 4,096 slots in total to primary D. However:

- **Does not mean splitting RAM into four equal parts**.
- One slot may hold millions of keys or very few keys.
- One "hot" hash tag can overload one primary even when it holds fewer slots.
- When adding a replica for D, you also need RAM/network for the second copy of the data.

**Adding a node and redistributing slots are two separate phases.** This is a crucial point in scaling plans.

## 5. Preflight Before Adding a Node

Before making changes on a live cluster, verify:

1. **Cluster health:** `cluster_state:ok`, all 16,384 slots assigned; no stuck `MIGRATING`/`IMPORTING` slots from an earlier run.
2. **Primary/replica:** roles, replicas per primary, replication lag, failover readiness.
3. **Capacity:** RAM headroom, CPU, disk (if persistence enabled), network, and buffer headroom for migration.
4. **Topology:** new node runs a compatible Redis version, has cluster mode enabled, and advertises the right address.
5. **Connectivity:** client ports and **cluster bus ports** are open between nodes.
6. **Security:** ACL/TLS, firewalls, credentials, and Cluster Manager permissions.
7. **Workload:** peak QPS, command latency, hot keys, big keys, write/expiration rates.
8. **Clients:** applications use clients supporting `MOVED`/`ASK` and topology refresh.
9. **Change window:** assigned monitors, stop conditions, rollback plan, and planned slot count.
10. **Durability:** verified backups/restores; replication and resharding never replace backups.

### 5.1. Cluster Bus Is Not the Client Port

A Redis Cluster node usually needs:

- **Client port**, e.g., 6379.
- **Cluster bus port**, typically client port + 10000 by default, e.g., 16379.

These ports must be reachable **between Redis nodes**. On Kubernetes, Docker, NAT, or cloud firewalls, opening 6379 while forgetting the bus port keeps nodes from joining/gossiping cleanly.

Addresses announced by Redis must also be usable by **Java clients**. A node announcing an IP reachable only within an internal container network causes external cluster clients to receive `MOVED` to an unreachable endpoint.

### 5.2. New Node Must Be Clean and Free of Old Cluster Configs

A node preparing to join should be a **fresh/empty** Cluster-mode Redis instance not owning slots in another cluster. Redis saves cluster state in the file configured by `cluster-config-file` (often `nodes.conf`). This file is **managed by Redis**, not a place to manually copy node lists.

Never reuse an uncleaned `nodes.conf` or data volume from an old node: it may carry stale node IDs, owner/slot metadata, and data incompatible with the target cluster.

## 6. Collecting a Baseline Before Making Changes

On a seed node with admin access:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -h 127.0.0.1 -p 7000 CLUSTER NODES
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SLOTS
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SHARDS
redis-cli --cluster check 127.0.0.1:7000
```

`CLUSTER SHARDS` exists in Redis 7.0+ and provides structured shard/replica topology helpful to clients and operators. On older versions, `CLUSTER SLOTS`/`CLUSTER NODES` remain standard choices.

Record:

```text
cluster_state
cluster_slots_assigned
cluster_slots_ok
cluster_slots_pfail
cluster_slots_fail
cluster_known_nodes
cluster_size
node-id + role + address + slot ranges
replication link/offset
per-node used_memory / used_memory_rss
per-node instantaneous_ops_per_sec
Java p95/p99 request latency and timeout count
```

Do not mistake `cluster_size` for total container count; this field reflects the number of primaries actively serving slots per Redis Cluster definition.

**Observation note:** `DBSIZE` or a `SCAN` on one Redis node reflects only **that node's** keyspace. Redis Cluster has no default single `DBSIZE` summing all 16,384 slots across every primary.

## 7. Adding an Empty Primary with Cluster Manager

A new Cluster-mode Redis node, say `10.20.0.17:6379`, can be added with:

```bash
redis-cli --cluster add-node 10.20.0.17:6379 10.20.0.11:6379
```

Here:

- `10.20.0.17:6379` is the **new node**, empty and reachable.
- `10.20.0.11:6379` is an **existing cluster node** used as the discovery entry point.
- `--cluster add-node` performs membership/gossip addition via Cluster Manager.
- Upon joining, the new node defaults to primary yet **owns zero slots** until slots are assigned/resharded.

Addresses above are illustrative only; never copy directly into production.

### 7.1. Verifying After add-node

```bash
redis-cli -h 10.20.0.11 -p 6379 CLUSTER NODES
redis-cli -h 10.20.0.17 -p 6379 CLUSTER MYID
redis-cli --cluster check 10.20.0.11:6379
```

Verify the new node appears in membership, connected, valid role, owns 0 slots, and has no `fail`/`pfail` flags. Peers may need a moment for gossip to converge.

**Do not conclude write capacity has scaled just because `cluster_known_nodes` increased by 1.** While node D has 0 slots, most traffic for existing keys still goes to A/B/C.

### 7.2. CLUSTER MEET vs. add-node

Low-level membership can be invoked via:

```redis
CLUSTER MEET 10.20.0.17 6379
```

However, `CLUSTER MEET` only introduces nodes for gossip/discovery; it **does not move slots or data**, configure replica topology, or run safety checks like Cluster Manager.

In routine operations, prefer `redis-cli --cluster add-node` to reduce manual steps.

## 8. Reshard: Moving Some Slots to the New Primary

**Resharding** means **choosing which slots change owners** and moving keys in those slots to the target primary.

Interactive invocation:

```bash
redis-cli --cluster reshard 10.20.0.11:6379
```

Cluster Manager may prompt for:

1. **Number of slots to move**, e.g., 1000.
2. **Target node ID**, e.g., the new primary D's node ID.
3. **Source node ID(s)** (one node or multiple sources), with an option to draw from all primaries.
4. Plan confirmation before starting migration.

This runs while clients continue reading and writing, yet commands are not guaranteed unaffected. Monitor `ASK`, `TRYAGAIN`, routing retries, network, and latency.

### 8.1. Reshard Is Not Copying an RDB File

Redis does not copy a whole `dump.rdb` from A to D and flip owners. In traditional resharding, the tool:

- Sets a specific slot to **MIGRATING** on the source.
- Sets that slot to **IMPORTING** on the destination.
- Transfers individual **keys in that slot** to the destination.
- Once finished, updates slot ownership and lets metadata propagate.

Thus moving 100 slots tells nothing exact about byte volume: 100 slots could be empty or hold massive keys.

### 8.2. Reshard Does Not Mean "Add a Target Primary and Everything Runs Automatically"

A new node can stay at 0 slots as long as desired. Redis Cluster never forces automatic slot redistribution merely upon seeing a new primary join.

This design lets administrators **control the scope and cost** of data transfer rather than silently pulling gigabytes over the network during peak traffic.

### 8.3. Reshard vs. Rebalancing

`reshard` focuses on a **specific slot-transfer plan** toward a target node. `rebalance` aims to bring **slot counts** across primaries toward a balanced target per tool rules and weights if specified.

Both trigger underlying key migrations, yet differ in operator control.

## 9. Non-Interactive Reshard: Specifying Source, Target, and Slot Count

Once structure is verified and exact node IDs are known:

```bash
redis-cli --cluster reshard 10.20.0.11:6379 \
  --cluster-from <SOURCE_NODE_ID> \
  --cluster-to <DEST_NODE_ID> \
  --cluster-slots 500 \
  --cluster-yes
```

Tokens `<SOURCE_NODE_ID>` and `<DEST_NODE_ID>` are **placeholders**, not commands to execute verbatim.

`--cluster-yes` skips manual confirmation. In production, use it only after:

- Verifying actual source/target IDs via `CLUSTER NODES`.
- Validating the planned slot count plus associated keys/risks.
- Securing a maintenance window or live-load execution plan.
- Checking the entire command and estimating resource usage.
- Establishing metrics/stop conditions with an on-call operator.

If unsure, use **interactive mode** or inspect flags supported by your `redis-cli --cluster help`. Never assume `--cluster-yes` is safe because "Redis will figure it out."

### 9.1. Drawing Slots from Multiple Sources

Some Cluster Manager versions support `--cluster-from all`, drawing slots across eligible primaries to move to the target. This avoids pulling all slots strictly from A.

Still, inspect the exact slot counts taken from each source in the printed plan. Never treat "all" as a final guarantee of equal RAM and QPS.

### 9.2. When to Move in Small Batches

Instead of moving 4,096 slots at once, transfer in batches of a few hundred slots depending on data size:

```text
Batch 1: 300 slots
  -> check cluster, error rate, p99, memory
Batch 2: 300 slots
  -> check again
...
```

300 is only an example; slots vary widely in byte size, so inspect big keys/hot keys first. If a batch spikes p99 or pushes output buffers past thresholds, shrink batches or pause per runbook.

## 10. Rebalance: Redistributing Slot Counts Across Primaries

Cluster Manager supports:

```bash
redis-cli --cluster rebalance 10.20.0.11:6379
```

To include empty primaries, depending on Redis CLI version:

```bash
redis-cli --cluster rebalance 10.20.0.11:6379 \
  --cluster-use-empty-masters
```

Check `redis-cli --cluster help` on your **actual CLI binary** because flag names and behavior vary across versions.

### 10.1. What Does Rebalance Optimize?

Usually the tool targets balanced **slot counts** per owner, optionally honoring primary **weights**. It **does not know that a 2 GiB Hash outweighs a 16-byte String**, nor that one hot key handles 100,000 req/s.

Suppose 4 primaries each hold 4,096 slots, yet memory looks like:

| Primary | Slot count | Used memory | Characteristics |
| --- | ---: | ---: | --- |
| A | 4096 | 18 GiB | Many large Hashes |
| B | 4096 | 9 GiB | Mostly small Strings |
| C | 4096 | 12 GiB | Many Sets and Streams |
| D | 4096 | 5 GiB | Newly scaled out |

**These are not real Redis measurements.** They illustrate that equal slot counts are only a **starting point**, not proof of balanced load.

### 10.2. When Rebalancing Cannot Fix a Hot Key

If one key `cart:{tenant42}:events` is hot and most QPS hits its slot, moving that slot to D only **relocates the hotspot** rather than splitting one key's load across multiple primaries.

Scaling a hot key may require:

- Changing the data model/partition key per business rules.
- Splitting data across multiple keys/tags if consistency allows.
- Offloading reads via client caching or suitable read mechanisms.
- Partitioning write aggregation/rate limits into narrower scopes.
- Measuring impact on replicas and persistence as well.

**Do not choose slot-count rebalancing when the root cause is a single hot key.**

## 11. Inside a Slot Migration: MIGRATING and IMPORTING

Take slot `8391` currently owned by primary A and moving to primary D.

```mermaid
sequenceDiagram
    participant CLI as Cluster Manager
    participant D as Destination D
    participant A as Source A
    participant App as Cluster-aware client
    CLI->>D: CLUSTER SETSLOT 8391 IMPORTING A_ID
    CLI->>A: CLUSTER SETSLOT 8391 MIGRATING D_ID
    App->>A: GET key in slot 8391
    alt Key still on A
      A-->>App: Returns normal result
    else Key no longer on A
      A-->>App: ASK 8391 D
      App->>D: ASKING then GET key
      D-->>App: Returns result
    end
    CLI->>A: CLUSTER GETKEYSINSLOT 8391 ...
    CLI->>A: MIGRATE key to D
    CLI->>D: CLUSTER SETSLOT 8391 NODE D_ID
    CLI->>A: CLUSTER SETSLOT 8391 NODE D_ID
    Note over A,D: New owner metadata propagates
```

### 11.1. Why Set IMPORTING on Destination First?

The destination must be ready to accept temporary redirected requests before the source starts returning `ASK`. If the source enters MIGRATING too early, clients may be sent to D before D accepts `ASKING` requests.

`CLUSTER SETSLOT` documentation specifies **setting destination IMPORTING first, source MIGRATING second**; the finalization step also requires proper ordering between destination and source.

### 11.2. MIGRATING on Source

While A owns the slot in MIGRATING state:

- Commands accessing a **key still on A** execute locally on A.
- If the key **is not on A**, A typically returns `ASK` so the client sends a single request to D.
- For multi-key same-slot commands, if **only some keys remain on A**, Redis returns `TRYAGAIN`; clients must wait until those keys finish moving and retry per policy.

### 11.3. IMPORTING on Destination

D does not officially own the slot yet and therefore **does not handle normal requests** for that slot. For commands redirected via `ASK`, the client sends `ASKING` before the command so D accepts the operation while IMPORTING.

This stops clients with wrong mappings from writing to D prematurely and creating two inconsistent copies of keys across two nodes.

## 12. How Do ASK, MOVED, and TRYAGAIN Differ?

| Response | When does it usually occur? | What must the client do? |
| --- | --- | --- |
| `MOVED slot address` | Slot has another owner relative to queried node | Retry on new owner, update/refresh slot routing |
| `ASK slot address` | Slot is migrating; this request must go temporarily to target | Send `ASKING` then command to target; **do not permanently alter slot map from ASK** |
| `TRYAGAIN` | Key split mid-migration prevents safe immediate execution | Bounded retry with backoff; alert if prolonged |
| `CROSSSLOT` | Multi-key command references keys in **different slots** | Fix key/hash tag design; never blindly retry |
| `CLUSTERDOWN` | Cluster state fails serving criteria | Check coverage/primaries/failover; never spam infinite retries |

### 12.1. Single ASK Example

```text
Client slot map: 8391 -> A

GET order:{1001}:state on A
A -> -ASK 8391 D:6379

Client sends temporary request to D:
  ASKING
  GET order:{1001}:state

Client keeps slot map 8391 -> A
until MOVED or a reliable topology refresh arrives.
```

This **differs from `MOVED`**: `MOVED` states the slot routes to a new configured owner; `ASK` is a temporary redirect **for the current command** mid-migration.

### 12.2. Cluster-Aware Clients Are a Practical Requirement

`redis-cli -c` follows redirects; Java clients like Lettuce Cluster should do the same. Using a standalone Redis client pinned to one static IP during resharding causes continuous `MOVED` errors or failures.

**Never** catch redirect error strings crudely and manually open low-reliability host/port sockets; rely on a proven Cluster-aware library.

### 12.3. Retries Must Respect Idempotency

If a `GET` hits a redirect, retrying usually causes no write side effects. However, for `INCR`, `LPUSH`, `ZINCRBY`, or side-effecting scripts, after a timeout where execution status is unknown, blind retries can duplicate effects.

Distinguish clearly:

- **Server returned `ASK`/`MOVED` before executing the command:** the library can safely reroute per protocol.
- **Network timeout after sending a write:** cannot conclude the write did not run; requires idempotency and business reconciliation.

## 13. Key Migration: How Is Data Moved?

Under traditional mechanics, admin tools typically run:

1. Select a slot to transfer.
2. `CLUSTER GETKEYSINSLOT slot count` on source to fetch a batch of keys in the slot.
3. `MIGRATE` those selected keys to destination.
4. Repeat until source holds no more keys in that slot.
5. Finalize slot ownership with `CLUSTER SETSLOT ... NODE`.

### 13.1. Illustrative Low-Level Commands

**Never run the block below verbatim.** Substitute real slots, node IDs, addresses, and check real states; Cluster Manager is normally safer.

```text
# On destination D: allow importing slot 8391 from A
CLUSTER SETSLOT 8391 IMPORTING <A_NODE_ID>

# On source A: prepare migrating slot 8391 to D
CLUSTER SETSLOT 8391 MIGRATING <D_NODE_ID>

# On source A: pick keys in the slot
CLUSTER GETKEYSINSLOT 8391 10

# On source A: transfer fetched keys (replace with real keys)
MIGRATE <DEST_IP> 6379 "" 0 5000 KEYS <KEY_1> <KEY_2>

# Once all keys are transferred:
# UPDATE OWNER ON DESTINATION FIRST
CLUSTER SETSLOT 8391 NODE <D_NODE_ID>
# Then update source and other peers appropriately
CLUSTER SETSLOT 8391 NODE <D_NODE_ID>
```

**Why does ownership update order matter?** Destination must claim ownership before source yields the slot to avoid a window with no owner if destination fails. That is why operators should never cobble together quick SETSLOT + MIGRATE scripts without understanding the state machine.

### 13.2. What Does MIGRATE Do?

`MIGRATE` transfers key contents from source Redis to destination Redis; mechanically it serializes via `DUMP`, restores via `RESTORE` on target, and deletes the source key on transfer success.

Syntax example:

```text
MIGRATE destination-host 6379 "" 0 5000 KEYS some-key another-key
```

Meaning:

- Empty string `""` in the key position when passing `KEYS` for multiple keys.
- `0` is destination DB index; Redis Cluster uses **database 0**.
- `5000` is transfer timeout in **milliseconds**, not a promise the entire batch finishes within 5 seconds.
- Omitting `COPY` means keys are **moved** rather than kept on source.
- Using `REPLACE` overwrites destination keys, making it especially dangerous without proper diagnosis.

### 13.3. TTLs and Data Types

`MIGRATE` transfers **key contents** via Redis serialization, not just String text. Strings, Hashes, Sets, Sorted Sets, Lists, Streams, and supported structures transfer with corresponding metadata.

A key with an expiration does not lose its TTL just by changing primary. However, **TTLs keep counting down with wall-clock time**; during or after migration, keys can expire normally. Never write a test asserting "PTTL before equals exact PTTL after" because time has elapsed.

### 13.4. Disconnecting During MIGRATE

`MIGRATE` can return `IOERR` on network or reply failure. Per command docs, on I/O/timeout errors a key **may exist on both source and destination**, or only on source. Therefore:

- Never assume "MIGRATE errored so zero keys transferred."
- Never run mass `REPLACE` to mask errors.
- Inspect both source and destination nodes, slot states, ownership, and actual data.
- Proceed only per the runbook for your specific version/tooling.

Normally `redis-cli --cluster reshard` orchestrates low-level steps and error checks more reliably than custom scripts, yet **no tool replaces backups and monitoring**.

## 14. Moving Slots with Multiple Keys: Business Constraints

Resharding operates at the **slot unit**, not a single key.

### 14.1. Keys Sharing a Hash Tag Move Together with the Slot

```text
cart:{u42}:items
cart:{u42}:total
cart:{u42}:lock
```

All three keys share one slot. Moving that slot requires moving every key in the slot—you cannot move `cart:{u42}:items` while leaving the other two permanently on another primary under the final slot ownership.

### 14.2. Multi-Key Commands While a Slot Is Migrating

A command like:

```redis
MGET cart:{u42}:total cart:{u42}:lock
```

is valid per the **same-slot** rule. Yet inside the resharding window, one key may already sit on destination while the other sits on source. Redis may reply `TRYAGAIN` so the client waits for settled state instead of executing wrongly across two nodes.

Applications must:

- Retry `TRYAGAIN` with **limits and backoff**.
- Track error rates by slot/batch.
- Set request deadlines aligned with requirements.
- Verify safe replay if transactions carry critical side effects.

### 14.3. MULTI/EXEC, WATCH, and Lua Scripts

In Redis Cluster, multi-key transactions/scripts require keys to be declared and belong to **the same slot**. When that exact slot is moving, anticipate:

- ASK/MOVED changing where commands go.
- Temporary retries on certain multi-key operations.
- Connection/transaction state like `WATCH`/`MULTI` belongs to the active node/connection; you cannot "lift an already-queued transaction" to another primary.
- Multi-key Lua scripts must declare keys via `KEYS`, never dynamically build keys from `ARGV`.

**Never assume sharing a hash tag means transactions can never error during resharding.** Same-slot is essential, yet transient migration states still require handling.

### 14.4. Resharding Does Not Create Distributed Transactions

Moving data to a new primary does not turn Redis Cluster into a cross-slot transactional database. If key X and key Y sit in different slots, `MULTI/EXEC` or an ordinary Lua script does not make them an atomic transaction.

Design separate data models or cross-shard workflows if business requirements truly demand them.

## 15. Adding a Node as a Replica Instead of a Primary

When the goal is redundancy, no slot needs to move to the new replica.

Example:

```bash
redis-cli --cluster add-node 10.20.0.18:6379 10.20.0.11:6379 \
  --cluster-slave \
  --cluster-master-id <EXISTING_PRIMARY_NODE_ID>
```

`--cluster-slave` is a historical flag name in some CLI versions, though the role is now called **replica**. Omitting `--cluster-master-id` lets Cluster Manager pick a primary using its own heuristics; do not rely on that if topology demands a replica on a specific shard.

There is also the low-level Redis command:

```redis
CLUSTER REPLICATE <PRIMARY_NODE_ID>
```

Use only after verifying node eligibility, and understand replication may trigger a full sync of that primary's dataset.

### 15.1. Scaling Primaries Requires Planning New Replicas

A new primary holding slots with **zero replicas** is a single point of failure for those slots. If it dies with no eligible replica to promote, its slots risk unavailability.

Production scaling plans should therefore include:

1. Add primary.
2. Assign/transfer slots.
3. Add or reassign an appropriate replica for the new primary (in SLA-appropriate order).
4. Wait for replication link/offset to catch up.
5. Verify topology fault tolerance and failure-domain placement.

Real workflows may prefer attaching replicas **before** moving large amounts of data onto the new primary to shrink the zero-redundancy window; coordinate based on resources and data state.

## 16. Performance and Resource Impact of Resharding

Resharding transfers data over the network and consumes CPU/RAM on both source and destination. Even a slot small in **key count** may hold a huge Hash or Stream.

### 16.1. Common Load Sources

| Load source | Impact | What to monitor |
| --- | --- | --- |
| Serializing/restoring large keys | Migration command latency, CPU | p95/p99, SLOWLOG, big key sizes |
| Source → dest network | Higher inter-node bandwidth | Throughput, saturation, RTT |
| RAM on destination | New dataset + buffers | used_memory, maxmemory, evictions |
| Source RAM after move | May not drop immediately per allocator RSS | used_memory, used_memory_rss, fragmentation |
| Node RDB/AOF | Disk/IO, COW if snapshots run concurrently | AOF/RDB status, fork time |
| Source/dest replication | Extra stream traffic to replicas | Link/offset/lag |
| Client ASK/MOVED retries | Extra round trips | Retry counts, request latency |
| Hot slot | Workload shifts onto new primary | ops/s, CPU, hot keys |
| Oversized batches | Commands/migrations hold resources too long | Request timeouts, output buffers |

**Do not** expect source primary RSS to drop immediately by exact moved key bytes; allocators and fragmentation may retain pages.

### 16.2. Measure Bytes, Not Just Slot Counts

A basic planning estimate:

\[
\text{estimated data bytes to move}
\approx
\sum_{\text{selected slot }s}
\sum_{\text{key }k\in s}
\operatorname{size}(k)
\]

Note that `MEMORY USAGE` measures Redis RAM for a key and **does not match exact network serialization bytes during migration**. These figures help sequence batches, though real measurements remain necessary.

### 16.3. Caution with Large Keys and Module Data Types

Very large keys can block Redis's command thread during transfer. For module types (RedisJSON, RediSearch/vector in Redis Stack), verify module/version compatibility and Cluster migration serialization support on both source and destination.

**Never** assume every module key migrates cleanly simply because lab Strings succeeded. Test module compatibility and metadata/indexes before production.

## 17. Monitoring Before, During, and After Migration

### 17.1. Cluster Topology and Slot Coverage

```bash
redis-cli -h 10.20.0.11 -p 6379 CLUSTER INFO
redis-cli -h 10.20.0.11 -p 6379 CLUSTER NODES
redis-cli -h 10.20.0.11 -p 6379 CLUSTER SHARDS
redis-cli --cluster check 10.20.0.11:6379
```

Key checks:

- `cluster_state:ok` when topology meets serving requirements.
- `cluster_slots_assigned:16384` and healthy `cluster_slots_ok`.
- No unexpectedly unowned slots or conflicting owners.
- No leftover migrating/importing states once migration completes.
- New primary received expected slot counts.
- Replica assignments and links/offsets remain stable.

### 17.2. Inspecting Keys in a Slot

```bash
redis-cli -h 10.20.0.11 -p 6379 CLUSTER KEYSLOT 'cart:{u42}:items'
redis-cli -h 10.20.0.11 -p 6379 CLUSTER COUNTKEYSINSLOT 8391
redis-cli -h 10.20.0.11 -p 6379 CLUSTER GETKEYSINSLOT 8391 10
```

The latter two commands are meaningful **on the node holding those keys/slot**; never treat an arbitrary node's output as Cluster-wide slot counts. During resharding, source and destination may temporarily each hold part of the keys.

Never run `KEYS *` in production to inventory the Cluster. When inventory is needed, use per-node `SCAN` or bounded slot distribution tools; remember `SCAN` on one node does not scan all primaries.

### 17.3. Redis and Java Performance

```bash
redis-cli -h 10.20.0.11 -p 6379 INFO memory
redis-cli -h 10.20.0.11 -p 6379 INFO cpu
redis-cli -h 10.20.0.11 -p 6379 INFO stats
redis-cli -h 10.20.0.11 -p 6379 INFO replication
redis-cli -h 10.20.0.11 -p 6379 SLOWLOG GET 10
redis-cli -h 10.20.0.11 -p 6379 LATENCY LATEST
```

Measure **across all relevant primaries/replicas**, not just the seed node. Also track on the application side:

- p50/p95/p99 latency and HTTP errors.
- `MOVED`/`ASK`/`TRYAGAIN`/`CROSSSLOT` counts.
- Timeouts, connection errors, reconnects.
- Inter-node bytes/s.
- Replica lag, full/partial resyncs.
- Used memory, evictions, and CPU per shard.
- Business transaction outcomes after retries.

`SLOWLOG` does not measure total network time; Java p99 must be collected at the real client/endpoint.

## 18. Java Lettuce: Routing When Slots Change Owners

Java applications must connect with a **Redis Cluster client**, never a standalone `RedisClient` pinned to a single primary.

Java 17/Lettuce example (seed URI must be reachable from the Java host):

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

import java.time.Duration;

public final class ClusterReshardReadDemo {
    public static void main(String[] args) {
        RedisURI seed = RedisURI.create(
                "redis://redis-cluster-seed.internal:6379");

        RedisClusterClient client = RedisClusterClient.create(seed);

        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enableAllAdaptiveRefreshTriggers()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .build();

        client.setOptions(ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build());

        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                    connection.sync();

            String key = "demo:cluster:java:profile:{user42}";
            redis.set(key, "version-1");
            System.out.println("Before/after reshard: " + redis.get(key));

            // Reshard in the lab runs from a separate admin terminal.
            // The same Cluster-aware client/connection keeps routing the key
            // once topology refreshes and valid redirections complete.
        } finally {
            client.shutdown();
        }
    }
}
```

**Key points:**

1. `redis-cluster-seed.internal` is a placeholder; **replace with an actual endpoint** reachable from Java's network.
2. Client must be able to reach node addresses **announced** by the Cluster; a reachable seed alone fails if `MOVED` points to an unreachable private IP.
3. Adaptive/periodic topology refresh updates the slot map on resharding or failover, yet does not eliminate all errors/timeouts.
4. A `redis.set` may succeed even if the reply is lost; never blindly retry non-idempotent operations after network timeouts.
5. Multi-key commands must still obey slots; Cluster clients do not turn cross-slot `MGET` into **an atomic cross-node operation**.
6. Reuse the client/connection across the application lifecycle instead of instantiating a new cluster client per request.
7. Verify builder APIs and options against **your exact Lettuce version**, as auto-routing/retry support and option names can vary.

### 18.1. Testing Concurrency During Resharding

A solid integration test:

- Uses a fixed key set spread across many slots.
- Workers read/write with operation IDs and versions, recording error codes.
- Admin shifts slots in small batches.
- Workers verify all keys stay readable and versions never regress from faulty retries.
- Measures tail latency/timeouts during and after transfer.
- Also exercises same-slot transactions/scripts encountering migration.
- After Cluster convergence, scans sample keys to separate routing errors from lost data.

Do not measure only QPS and assume correctness holds; for `INCR`/`LPUSH`, reconcile duplicate effects on timeouts.

## 19. Docker Lab: Creating a 3-Primary + 3-Replica Cluster

This lab uses a Docker bridge network and Redis `7.4`, **without publishing client ports to the host**. All Cluster commands run inside containers so nodes announce IPs reachable by sibling containers on the same network.

**Warning:** examples disable protected mode and persistence strictly for convenience on an **isolated private Docker network**. Never use this config on Internet-facing Redis or real data. Requires Docker CLI and image pull access.

### 19.1. Create the Isolated Network

```bash
docker network create redis-reshard-lab
```

### 19.2. Start Six Redis Cluster Nodes

In a Bash shell:

```bash
for n in 0 1 2 3 4 5; do
  docker run -d \
    --name "redis-c$n" \
    --network redis-reshard-lab \
    redis:7.4 redis-server \
    --port 6379 \
    --cluster-enabled yes \
    --cluster-config-file nodes.conf \
    --cluster-node-timeout 5000 \
    --appendonly no \
    --save "" \
    --protected-mode no
done
```

Because each container gets its own IP on the Docker network, all can use port `6379` internally; the cluster bus uses each node's default port (typically `16379`).

### 19.3. Create the 3-Primary + 3-Replica Cluster

```bash
docker exec redis-c0 redis-cli --cluster create \
  redis-c0:6379 redis-c1:6379 redis-c2:6379 \
  redis-c3:6379 redis-c4:6379 redis-c5:6379 \
  --cluster-replicas 1 --cluster-yes
```

Verify:

```bash
docker exec redis-c0 redis-cli CLUSTER INFO
docker exec redis-c0 redis-cli CLUSTER NODES
docker exec redis-c0 redis-cli --cluster check redis-c0:6379
```

Expected: 16,384 slots assigned, 3 slot-owning primaries and 3 replicas, all nodes connected. Exact replica assignments are chosen by the tool; **never assume `redis-c3` follows `redis-c0`** without checking `CLUSTER NODES`.

If cluster create fails due to network/announce errors, never blindly re-run on nodes that already persisted partial state. Inspect Docker network, logs, Redis roles, and cluster metadata files.

### 19.4. Write Test Data via Cluster-Aware CLI

```bash
docker exec redis-c0 redis-cli -c SET 'demo:cluster:user:{42}:name' Linh
docker exec redis-c0 redis-cli -c HSET 'demo:cluster:user:{42}:profile' tier gold
docker exec redis-c0 redis-cli -c SET 'demo:cluster:user:100' first
docker exec redis-c0 redis-cli -c GET 'demo:cluster:user:{42}:name'
docker exec redis-c0 redis-cli -c CLUSTER KEYSLOT 'demo:cluster:user:{42}:name'
docker exec redis-c0 redis-cli -c CLUSTER KEYSLOT 'demo:cluster:user:{42}:profile'
```

Both keys tagged `{42}` yield identical slots. `redis-cli -c` follows `MOVED`/`ASK` to reach the right node.

Optionally populate a few hundred sample String keys so many slots hold data:

```bash
for n in $(seq 1 300); do
  docker exec redis-c0 redis-cli -c SET \
    "demo:cluster:sample:$n" "value-$n" >/dev/null
done
```

This is a shell script for the learner's machine, not executed automatically by the lesson. With 300 pseudo-random keys, not every slot selected for migration is guaranteed to contain a key.

## 20. Docker Lab: Adding a Seventh Node as Primary and Moving Slots

### 20.1. Create the New Node, Not Yet Joined to Cluster

```bash
docker run -d \
  --name redis-c6 \
  --network redis-reshard-lab \
  redis:7.4 redis-server \
  --port 6379 \
  --cluster-enabled yes \
  --cluster-config-file nodes.conf \
  --cluster-node-timeout 5000 \
  --appendonly no \
  --save "" \
  --protected-mode no
```

### 20.2. Add Node with Cluster Manager

```bash
docker exec redis-c0 redis-cli --cluster add-node \
  redis-c6:6379 redis-c0:6379
```

Verify on c0 and the new node:

```bash
docker exec redis-c0 redis-cli CLUSTER NODES
docker exec redis-c6 redis-cli CLUSTER MYID
docker exec redis-c6 redis-cli CLUSTER INFO
docker exec redis-c0 redis-cli --cluster check redis-c0:6379
```

After adding, `redis-c6` joins as a primary with **0 slots**. `cluster_state:ok` does not mean the new node already holds data.

### 20.3. Move 1,000 Slots to the New Primary

Fetch the **actual** node ID in Bash:

```bash
DEST_ID=$(docker exec redis-c6 redis-cli CLUSTER MYID)
echo "$DEST_ID"
```

On the lab Cluster (after verifying metadata):

```bash
docker exec redis-c0 redis-cli --cluster reshard \
  redis-c0:6379 \
  --cluster-from all \
  --cluster-to "$DEST_ID" \
  --cluster-slots 1000 \
  --cluster-yes
```

The command draws from eligible source primaries and moves 1,000 slots to D. This is a **targeted lab**; in production never use `--cluster-yes` to bypass review.

**Result explanation:** the new node now owns slots and can receive part of the keys. Redis still has **16,384 slots** total, not 17,384. Changing owners **never alters how any key's slot is computed**.

### 20.4. Verify Data and Slot Ownership After Resharding

```bash
docker exec redis-c0 redis-cli --cluster check redis-c0:6379
docker exec redis-c0 redis-cli CLUSTER INFO
docker exec redis-c0 redis-cli CLUSTER NODES
docker exec redis-c6 redis-cli CLUSTER NODES

docker exec redis-c0 redis-cli -c GET 'demo:cluster:user:{42}:name'
docker exec redis-c0 redis-cli -c HGET 'demo:cluster:user:{42}:profile' tier
docker exec redis-c0 redis-cli -c GET 'demo:cluster:user:100'
```

Sample keys may sit in moved or unmoved slots; either way, after a clean reshard, cluster-aware reads work and no data is "lost" simply from switching primaries.

### 20.5. Optional Rebalance to Even Out Slots Further

To distribute slots nearly evenly across all 4 primaries instead of just 1,000 slots:

```bash
docker exec redis-c0 redis-cli --cluster rebalance \
  redis-c0:6379 --cluster-use-empty-masters
```

**This is a second mutation**, not required to demonstrate resharding. Run only when the lab has headroom and you are ready to move many more slots.

Expect roughly **4,096 slots per primary** if the CLI algorithm has no custom weights and the Cluster meets criteria. Equal slot counts still do not guarantee equal RAM/QPS.

### 20.6. Clean Up the Lab Environment

Delete only **lab containers/networks you created**:

```bash
docker rm -f redis-c0 redis-c1 redis-c2 redis-c3 redis-c4 redis-c5 redis-c6
docker network rm redis-reshard-lab
```

Never run `FLUSHALL`/`CLUSTER RESET HARD` on production or any shared Cluster.

## 21. Interrupted Migration: Proper Recovery Instead of Blind "Fixes"

Suppose Cluster Manager halts mid-transfer of slot 8391, leaving source MIGRATING and destination IMPORTING. Clients see elevated ASK/TRYAGAIN, and `CLUSTER NODES` prints markers like:

```text
[8391->-<destination-node-id>]   on source
[8391-<-<source-node-id>]        on destination
```

These markers indicate an incomplete migration; never casually assume the destination owns the slot.

### 21.1. Recovery Principles

1. **Halt overlapping topology changes.** Never start another rebalance before understanding the stalled one.
2. Capture primary states, node IDs, current owner, epochs, and slots in IMPORTING/MIGRATING.
3. Determine which keys remain on source, which keys sit on destination, and actual routing state.
4. Inspect I/O errors, auth, network, disk/RAM, Redis logs, and tool versions.
5. Choose to **complete the migration** or **revert to the previous owner** per conditional runbook—never prematurely flip slot ownership to NODE while keys remain on source.
6. Afterward, run Cluster Manager check, verify slot coverage, and read sample keys through a Cluster-aware client.
7. Verify application error rates and replica catch-up.

### 21.2. Why `CLUSTER SETSLOT STABLE` Is Not a Magic Fix-All

`STABLE` clears MIGRATING/IMPORTING flags for a slot on a node. It **does not move remaining keys**, check whether copies conflict across nodes, or resolve slot ownership decisions.

Similarly, `redis-cli --cluster fix` can **mutate cluster metadata**—it is not a harmless read-only check. Run it only when you know the exact fault, took a baseline, hold backups, and reviewed tool prompts.

### 21.3. Rolling Back a Slot Distribution

Once a reshard **has completed**, rolling back is not an instant undo. You normally must **reshard in reverse**, moving slots and keys from D back to A/B/C per a new plan.

Never treat `CLUSTER FORGET` or deleting the target container as a rollback. Removing D while it owns slots breaks data/slot availability. To remove a primary, you must **migrate all slots off it first** before removing the node.

## 22. Multi-Primary Scenario: Does Adding a Node Reduce Load?

Suppose a Cluster has three primaries:

| Node | Slots | Used memory | QPS | Issue |
| --- | ---: | ---: | ---: | --- |
| A | 5461 | 26 GiB | 60,000 | Near maxmemory, many hot keys |
| B | 5462 | 10 GiB | 20,000 | Plenty of headroom |
| C | 5461 | 12 GiB | 15,000 | Fairly steady |

Adding D and rebalancing equal slot counts:

- D may receive slots from A/B/C.
- D may receive mostly **empty or light slots**, failing to lower A's RAM enough.
- If A's hot key stays on A, A's QPS barely drops.

### 22.1. What Is a Better Plan?

1. **Measure hot keys and sizes:** which keys cause A's heat/RAM usage?
2. Identify their slots and whether related same-hash-tag keys must move together.
3. Selectively move large/hot independent slots to D if appropriate.
4. Monitor **memory, CPU, p99, and network** on both A and D.
5. If a single key is too hot, redesign the data model/sharding in the app rather than merely shifting slots.

**Conclusion:** slots are the operational unit of movement, whereas **the unit generating load** may be a key group or a single huge key.

## 23. Self-Check Exercises with Answers

**Q1.** A Cluster has 16,384 slots and three primaries. Does adding a fourth primary raise the slot count to 21,845?

**Answer:** No. Total slots are always **16,384**. Adding a primary **redistributes ownership** of existing slots; a new node starts with 0 slots.

**Q2.** Do `CLUSTER MEET` and `redis-cli --cluster reshard` perform the same task?

**Answer:** No. `MEET` introduces nodes into cluster membership, while `reshard` transfers slots and their keys to a new owner.

**Q3.** Why doesn't a new primary with 0 slots automatically reduce QPS on the three existing primaries?

**Answer:** Existing keys still hash to slots owned by the three original primaries. Until ownership moves, data requests route identically as before.

**Q4.** Under traditional Redis Cluster, a slot is MIGRATING on A. A key is absent on A. What response can the client receive?

**Answer:** Usually `ASK` pointing to destination; the client sends `ASKING` then the command to D, without permanently updating its slot map from ASK.

**Q5.** How does `MOVED` differ from `ASK`?

**Answer:** `MOVED` indicates permanent new topology ownership to refresh slot routing; `ASK` is a temporary per-request redirect during migration.

**Q6.** Two keys share a slot, yet one sits on source and the other on destination mid-migration. What can a multi-key command receive?

**Answer:** It may receive `TRYAGAIN` because the keys are not yet in a co-located processing state. Use bounded retries/backoff and verify idempotency.

**Q7.** A key has a 60-second TTL. After migration, must it wait a fresh 60 seconds from zero to expire?

**Answer:** Never assume TTL resets on slot transfer. Expiration continues counting down; verify `PTTL` accounts for elapsed time and note keys may expire mid-operation.

**Q8.** Does giving four primaries 4,096 slots each equalize RAM and QPS across them?

**Answer:** No. Key counts, sizes, and hotness vary unevenly across slots.

**Q9.** If `MIGRATE` hits `IOERR`, can we conclude the key definitely remains only on source?

**Answer:** No. Per command semantics, on I/O/timeout errors the key may exist on both source and destination or only on source; inspect and reconcile before retrying.

**Q10.** When adding a replica to an existing primary, do you need to reshard slots to that replica?

**Answer:** No. Replicas copy data from their primary and do not independently own slots while acting as replicas.

**Q11.** Should `redis-cli --cluster fix` run automatically whenever an app gets MOVED errors?

**Answer:** No. MOVED is normal during topology updates; fix mutates metadata, so diagnose root cause, take baselines, and follow runbooks.

**Q12.** After a successful reshard, is immediately deleting the new slot-owning primary a valid rollback?

**Answer:** No. You must migrate slots/keys off the node before removing it, or run appropriate failover/recovery. Deleting a node still owning slots causes unavailability.

**Q13.** If Java cannot reach the IPs returned by `CLUSTER SLOTS`, is configuring a reachable seed sufficient?

**Answer:** No. Cluster-aware clients must reach the announced node endpoints, because redirected requests go to other primaries after migration.

**Q14.** Can a cross-slot `MGET` succeed by retrying on the same node?

**Answer:** No. `CROSSSLOT` is a hash-slot constraint, not a transient network error. Redesign keys/hash tags or split reads while accounting for consistency differences.

**Q15.** Redis 8.4 introduced atomic slot migration. Can that command be used in a Redis 7.4 lab?

**Answer:** No. `CLUSTER MIGRATION` is a newer version feature; 7.4 labs use the traditional `redis-cli --cluster reshard` workflow.

## 24. Note on Redis 8.4: Atomic Slot Migration

Traditional Redis Cluster versions (including Redis 7.x) move keys via MIGRATING/IMPORTING states analyzed in this lesson. Redis Open Source **8.4** adds **`CLUSTER MIGRATION`** to support atomic slot migration under a newer mechanism.

New implementation mechanics can differ markedly in orchestration, task monitoring, and slot handoff timing, so:

- Never mechanically apply manual SETSLOT/MIGRATE steps to workflows using the new `CLUSTER MIGRATION`.
- Verify feature availability against your real Redis server/CLI/managed service.
- Check version-specific docs for status/cancellation and failure cases.
- Do not equate "atomic slot migration" with cross-slot distributed transactions or zero RPO across failovers.

The Docker lab intentionally uses Redis 7.4 to illustrate **classic ASK/MOVED and key-transfer mechanics**, essential foundations for reading logs and metrics on many existing Redis Clusters.

## 25. Production Rollout Checklist

Before adding a primary or resharding in a Java/Redis system:

1. **Understand the goal:** lacking RAM, CPU, network, or just replicas? Do not add a primary if the issue is a single hot key.
2. **Baseline:** record topology, owners, 16,384 slot coverage, replica lag, and error rates.
3. **Compatibility:** server/CLI/driver/modules all support required migration flows.
4. **Connectivity:** new node has clear client ports and cluster bus ports, with announce addresses routable from Java.
5. **Security:** ACL/TLS/credentials and Cluster Manager access prepared.
6. **Node hygiene:** new node is empty without leftover `nodes.conf`/data from another cluster.
7. **Backup:** tested restore copies exist; never treat replicas as the sole backup.
8. **Capacity:** target has sufficient RAM/CPU/disk/network for incoming data and replicas.
9. **Reshard plan:** source, destination, node IDs, and slot counts reviewed and approved.
10. **Batching:** size slot/key batches to real byte footprint; avoid giant batches.
11. **Client routing:** Cluster-aware, handling ASK/MOVED/TRYAGAIN and topology refresh.
12. **Consistency:** same-slot multi-key/Lua/transactions tested for concurrency and retries.
13. **Idempotency:** non-idempotent writes never blindly retried after timeouts.
14. **Monitoring:** p95/p99, Redis CPU/memory, output buffers, replica lag, network.
15. **Replicas:** new primary gets redundancy in a separate failure domain per SLA.
16. **Stop conditions:** clear thresholds to halt on timeouts/latency/memory/errors.
17. **Interrupted migration:** runbook for stuck slot states, keys on both nodes, `IOERR`.
18. **Post-change:** `--cluster check`, CLUSTER INFO/NODES/SHARDS, key sampling, replica health.
19. **Rollback:** reverse-reshard plan and never deleting nodes still owning slots.
20. **Documentation:** save node IDs, slot ranges, timestamps, before/after metrics, versions, operators.
21. **Testing:** simulate concurrent load with GET/SET, multi-key commands, Lua, and transactions.
22. **Managed services:** check whether your provider exposes Cluster Manager directly; many platforms require their own scaling APIs.

## 26. Takeaways

- **Redis Cluster always has 16,384 hash slots.** Adding a primary adds capacity to receive existing slots, never extra slots.
- **`add-node` does not auto-balance data.** A new primary stays at 0 slots until resharding or rebalancing.
- **`reshard` moves chosen slots; `rebalance` targets slot-count distribution.** Both transfer keys and spend CPU/RAM/network.
- **MIGRATING on source and IMPORTING on destination** enable live resharding with client redirections during transfer.
- **`ASK` is a one-request temporary redirect; `MOVED` signals a new slot owner.** Clients must never treat them identically.
- **`MIGRATE` moves key values and metadata**, though I/O errors can leave keys on source and/or destination; verify and reconcile.
- **Same slot is key for multi-key operations**, yet mid-transfer may raise `TRYAGAIN`; `CROSSSLOT` cannot be fixed by retries.
- **Equal slot counts do not mean equal load.** Hot keys, big keys, hash tags, memory, and QPS determine real load.
- **Redis Cluster clients must track topology changes**, handle redirects, and reach announced endpoints.
- **New primaries need replicas for HA.** A 0-replica primary reduces fault tolerance for slots moved onto it.
- **Resharding does not replace backups, failover strategy, or idempotency.** Write timeouts still yield uncertain outcomes.
- **Redis 8.4 atomic slot migration differs from classic mechanisms**, so always consult docs for your exact running version.

A successful node addition is measured not by "spinning up one more container," but by **slots and data moving cleanly to the new owner, apps continuing to route and process correctly, sufficient replicas remaining healthy, resource budgets holding, and every required key staying accessible after topology converges**.

### Redis References

- [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [CLUSTER SETSLOT command](https://redis.io/docs/latest/commands/cluster-setslot/)
- [CLUSTER NODES command](https://redis.io/docs/latest/commands/cluster-nodes/)
- [MIGRATE command](https://redis.io/docs/latest/commands/migrate/)
- [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/)
- [CLUSTER MIGRATION, Redis 8.4](https://redis.io/docs/latest/commands/cluster-migration/)
