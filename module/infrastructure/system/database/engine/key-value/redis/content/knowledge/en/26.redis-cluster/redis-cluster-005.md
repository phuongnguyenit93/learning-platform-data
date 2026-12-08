# MOVED, ASK, and Client Routing Behavior in Redis Cluster

## 1. The Problem: Same Key Returns Data Sometimes and Redirect Errors Other Times

In standalone Redis, a Java client usually connects to a single Redis address and sends `GET`, `SET`, `HGET`, `SADD`, or `ZADD`. Moving to **Redis Cluster**, data is spread across multiple primaries by **hash slot**. Clients must know which primary should receive each command.

Suppose an e-learning platform has keys:

~~~text
app:{course42}:lesson:101     -> String holding lesson state
app:{course42}:views          -> String view counter
app:{course42}:participants   -> Set of students
app:{course77}:lessons        -> Hash holding another course's info
~~~

While adding nodes or rebalancing the cluster, the slot containing `app:{course42}:lesson:101` may move from primary A to primary B. A client holding an outdated slot table sends a command to A and receives a protocol error reply like:

~~~text
-MOVED 12830 10.0.0.12:6379
~~~

Or while the slot is still mid-migration:

~~~text
-ASK 12830 10.0.0.12:6379
~~~

Both replies look similar because both carry a slot and target endpoint, yet **their semantics differ**:

- `MOVED`: the current node no longer owns the slot according to its routing table. The client should send the command to the designated node and **update or refresh its slot map**.
- `ASK`: the source node is migrating keys in the slot to the target node. The client should forward **the current command** to the target accompanied by `ASKING`, without **permanently changing** slot ownership based on ASK.

Treating `ASK` like `MOVED` causes the client to overwrite its slot map prematurely and trigger unnecessary redirect loops during resharding. Ignoring `MOVED` causes the application to keep hitting the wrong node forever.

This lesson belongs to the **Redis Cluster** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. It connects key/hash tag design, TTLs, Strings/Hashes/Sets/Sorted Sets/Streams, transactions, Lua/Functions, replication, Java clients, and performance diagnostics. No additional special notes are required.

### Expected Outcomes

After this lesson, you can:

1. Explain the **16,384 hash slots** mechanism, key mapping formula, and role of hash tags.
2. Distinguish `MOVED`, `ASK`, `ASKING`, and the client's slot cache.
3. Describe the `MIGRATING` state on source and `IMPORTING` state on destination during slot transfer.
4. Know when to update the slot map vs. when to redirect a single command.
5. Understand related errors such as `CROSSSLOT`, `TRYAGAIN`, `CLUSTERDOWN`, and connection errors.
6. Use `redis-cli -c` to observe automatic redirection and inspect state via read-only Cluster commands.
7. Choose suitable Java clients/JedisCluster and bound retries when slot maps change.
8. Analyze pipelining, transactions, Lua scripts, replica reads, and failover behavior.
9. Design monitoring, security, and resharding exercises in a lab environment.
10. Avoid mistaking redirects for exactly-once or data durability guarantees.

## 2. Redis Cluster Routes by 16,384 Hash Slots

### 2.1. Slot Is the Data Partitioning Unit

Redis Cluster splits the keyspace into **16,384 slots**, numbered from `0` to `16383`. Each slot is assigned to one primary in the cluster's slot table (except during incomplete setup or failures).

Illustrative example, **not your environment's actual slot allocation**:

~~~text
Redis primary A: slots 0–5500
Redis primary B: slots 5501–11000
Redis primary C: slots 11001–16383

Redis replica A': replicates A
Redis replica B': replicates B
Redis replica C': replicates C
~~~

Replicas hold copies of their respective primary's data and do not accept client writes by default like primaries.

### 2.2. Hash Slot Formula

For ordinary keys, Redis Cluster computes:

\[
\operatorname{slot}(k)=\operatorname{CRC16}(k)\bmod 16384.
\]

The CRC16 function is specified by Redis Cluster over the key's raw bytes. The result does not depend on Java's `String.hashCode()` or the number of primaries; thus when adding nodes, Redis **moves slot ownership** instead of changing the key hashing algorithm.

If a key contains a valid **hash tag** inside curly braces, Redis calculates the slot from the selected tag rather than the full key name.

~~~text
app:{course42}:lesson:101
app:{course42}:participants
app:{course42}:views
      ^--------^
       same hash tag -> same hash slot
~~~

Key rule: Redis uses the substring inside **the first valid curly-brace pair with non-empty content** per key hash tag rules. Never assume any arbitrary `{...}` pair in a key gets selected.

### 2.3. Why Are Hash Tags Useful?

A script or transaction needing to access two keys of the same course usually requires the same slot:

~~~redis
MGET app:{course42}:lesson:101 app:{course42}:views
~~~

Since both keys share hash tag `course42`, they share a slot so the multi-key command can execute on one shard if other cluster conditions hold.

Conversely:

~~~redis
MGET app:{course42}:views app:{course77}:views
~~~

Two different hash tags **typically** yield two different slots; when slots differ, Redis reports `CROSSSLOT`. Identical hash tags guarantee keys share a slot, whereas distinct hash tags do not strictly prove different slots because CRC16 modulo results can collide.

**Trade-off:** tying **every** key to one global tag like `{all}` puts the entire dataset into a single slot, creating a hotspot and destroying Cluster load distribution.

### 2.4. Inspecting Slots via Redis

On a cluster node with appropriate ACLs:

~~~redis
CLUSTER KEYSLOT app:{course42}:lesson:101
CLUSTER KEYSLOT app:{course42}:participants
CLUSTER KEYSLOT app:{course77}:views
~~~

The first two commands must yield the same slot. The third may yield a different slot. Never hardcode assumed slots in code; inspect using actual keys.

Mapping inspection commands:

~~~redis
CLUSTER SLOTS
CLUSTER SHARDS
CLUSTER NODES
CLUSTER INFO
~~~

`CLUSTER SLOTS` provides slot ranges and corresponding node endpoints, long used by clients. `CLUSTER SHARDS` appears in modern Redis versions and returns more structured shard/node information. `CLUSTER NODES` aids diagnosing node IDs, flags, epochs, links, and slot states. Command availability and exact formats depend on Redis version.

## 3. Slot Map Inside the Redis Client

### 3.1. The Routing Table Is a Metadata Cache

A Redis Cluster-aware client typically maintains a conceptual table:

~~~text
slot 0–5500         -> primary A at 10.0.0.11:6379
slot 5501–11000     -> primary B at 10.0.0.12:6379
slot 11001–16383    -> primary C at 10.0.0.13:6379
~~~

Entries above are examples. The client:

1. Receives a key from the application.
2. Computes the slot via CRC16/hash tag.
3. Looks up the slot map to pick a node.
4. Sends the command over the appropriate connection.
5. Receives data or a redirect error.
6. When topology changes, refreshes the slot map or updates the relevant entry.
7. Caps redirects/retries to avoid infinite loops.

Some clients maintain a **per-slot mapping**; others optimize with range/shard topologies. Do not couple application logic to one library's internal structure; what matters is correct routing semantics.

### 3.2. Startup/Bootstrap

At startup, a Cluster client is usually configured with one or more **seed nodes**. They serve as entry points for cluster discovery, not a guarantee that all commands always go to those seeds.

The client queries a reachable node via `CLUSTER SLOTS` or `CLUSTER SHARDS`, builds its topology, and opens connections to relevant primaries/replicas. Afterward it adapts via redirects and the library's refresh mechanism.

Because a seed node might go down or change IP, production should provide multiple independent seed endpoints and proper connection policies. A seed list **is not a permanently fixed slot map**.

### 3.3. Why Does a Slot Map Become Stale?

- `resharding` occurs: slots move from primary A to B.
- Primary failover: A's replica becomes the new primary.
- Nodes added/removed; topology propagation has not yet converged.
- Long-lived applications fail to refresh metadata.
- Cluster nodes briefly disagree on configuration epochs.
- Network or NAT returns unreachable endpoints.

Redis uses **redirect responses** so clients recover from stale slot tables without querying topology on every command.

### 3.4. Distinguishing Redirects from Regular Command Errors

An error reply starting with `-MOVED` or `-ASK` (in raw RESP notation) signals the client may need to **switch nodes to execute the command**. Errors like `WRONGTYPE` or `NOAUTH` are not slot redirects; blindly switching nodes will not fix them.

Similarly, `CROSSSLOT` involves the set of keys in **one command**, which retrying on another node cannot fix. `TRYAGAIN` during migration may need a short bounded wait and retry, unlike updating the slot map.

## 4. MOVED: Notification of Slot Owner Change

### 4.1. Response Format

Illustrative example:

~~~text
-MOVED 12830 10.0.0.12:6379
~~~

This means the responding node indicates **slot 12830** should be handled by the node at endpoint `10.0.0.12:6379`. In RESP, this is a structured error reply; Redis CLI may omit the leading minus sign depending on formatting.

**Never assume a lesson key definitely maps to slot 12830**. The specific slot in the example is purely syntactic; obtain your lab key's slot with `CLUSTER KEYSLOT`.

### 4.2. When Does MOVED Occur?

Typical scenario:

1. Slot S originally belongs to A.
2. Admin/cluster tooling finishes moving slot S to B.
3. Client still caches `S→A`.
4. Client sends `GET keyS` to A.
5. A replies `MOVED S B`.
6. Client retries the command at B, updates `S→B`, and may refresh cluster topology.

MOVED can also occur when a client bootstraps against a node not owning the slot or after primary roles change due to failover.

### 4.3. What Must the Client Do?

~~~text
on MOVED(slot, target):
    verify redirect has valid structure
    note that current slot map may be stale
    update slot entry or refresh topology per client policy
    resend command to target
    do not send ASKING merely because it is MOVED
    bound redirect count and keep diagnostic info
~~~

**MOVED is a more durable signal of slot ownership than ASK**, yet while topology is converging, clients should still allow cluster view refreshes per library strategy. Never hardcode a MOVED target as a permanent static DNS entry.

### 4.4. Why Should MOVED Not Be Ignored?

If Java code uses a standalone client:

~~~text
send GET keyS to A
receive MOVED S B
throw error to user
next request -> again send GET keyS to A
~~~

the app can fail endlessly even though data exists on B. A Cluster-aware client **reroutes and updates its mapping**, preventing application errors.

### 4.5. Does MOVED Guarantee the Command Did Not Run?

When MOVED is returned as a **redirect error for a command sent to the wrong node**, the responding node did not execute that command as a successful key write. However, **never conflate this with a network timeout**: if a connection drops after Redis received a command on the valid node, the client cannot know whether it ran.

Redirect retries therefore differ from post-timeout retries in certainty. Non-idempotent operations like `INCR`, `DECR`, `LPUSH`, `XADD` still require idempotency/reconciliation rules when outcomes are unknown.

## 5. ASK: Temporary Forwarding During Resharding

### 5.1. Response Format

~~~text
-ASK 12830 10.0.0.12:6379
~~~

This reply says: **for the current command**, try sending it to node B, though slot S has not yet permanently transferred ownership to B in official topology.

### 5.2. Why Is ASK Needed?

Redis Cluster can migrate a slot from A to B **without taking the whole slot offline**. Mid-transfer, some keys in slot S already live on B while others remain on A. For a period, the official slot map still lists A as owner.

If the client permanently updated `S→B` immediately upon seeing `ASK`, the next command accessing an unmoved key would go to B by mistake. Therefore `ASK` is a **temporary per-command redirect**, not an instruction to alter cached slot ownership.

### 5.3. Mandatory ASKING Sequence

Upon receiving `ASK S B`, a Cluster client must:

1. Open or reuse a connection to target node B.
2. On **that exact connection**, send `ASKING`.
3. Immediately send the **original command** after `ASKING` on that connection.
4. Receive the command result.
5. Keep slot map `S→A` (do not switch to B solely from ASK).

~~~text
Client                     Source A                   Target B
  | GET keyS                    |                           |
  |---------------------------->|                           |
  |     ASK S TargetB           |                           |
  |<----------------------------|                           |
  |                                                         |
  | ASKING                                                  |
  |-------------------------------------------------------->|
  |                  OK                                     |
  |<--------------------------------------------------------|
  | GET keyS                                                |
  |-------------------------------------------------------->|
  |             value / response                            |
  |<--------------------------------------------------------|
  |
  | Future commands: still route via current slot map A
  | (until MOVED or topology refresh occurs)
~~~

**ASKING is not authentication**, not a permanent registration, and does not make node B the slot's owning primary.

### 5.4. Why Must It Share the Same Connection?

Redis treats `ASKING` as a **one-shot connection flag** allowing the next command on an IMPORTING node to operate on a slot it does not officially own yet.

Wrong:

~~~text
Connection 1 → B: ASKING
Connection 2 → B: GET keyS
~~~

Connection 2 does not inherit the ASKING flag. With connection pools, ensure `ASKING` and the target command execute **on the same connection, in exact order, without interleaving commands from other threads**.

Specifically, a hand-rolled client calling `ASKING` through a connection manager and then `GET` via a shared pool can hit `MOVED` loops or read the wrong node.

### 5.5. ASKING Applies Only to the Very Next Command

`ASKING` is designed to permit the immediately following operation on an importing node, not grant blanket access for all future commands. Never "enable ASKING" at bootstrap and treat node B as the slot's primary for the whole session.

Cluster-aware clients typically send `ASKING` automatically when handling ASK. When the Java library already handles it properly, application code **should not manually prepend ASKING** to commands.

### 5.6. ASK Must Not Permanently Update the Slot Map

A flawed algorithm:

~~~text
if error == MOVED or error == ASK:
    slotMap[slot] = target
    retry(command, target)
~~~

This snippet **omits `ASKING`** and **corrupts the slot map** on ASK.

Correct form:

~~~text
if error == MOVED:
    slotMap[slot] = target   // or refresh full topology
    retry command at target

if error == ASK:
    keep existing slotMap
    on target connection: ASKING
    then retry the same command immediately on that connection
~~~

Slot states can evolve rapidly, so all retries must still be bounded and classify newly arising errors.

## 6. MIGRATING and IMPORTING: The Mechanism Behind ASK

### 6.1. Two States Across Two Nodes

While slot S moves from A to B, Cluster administration sets:

- A (source) into **`MIGRATING`** state for slot S toward B.
- B (destination) into **`IMPORTING`** state for slot S from A.

During this phase, **official slot ownership may still stay with A**, while individual keys move gradually to B.

~~~text
Before migration:
  A owns slot S: key1, key2, key3
  B: does not own slot S

During migration:
  A owns slot S, state MIGRATING to B:
    key2, key3 remain on A
  B state IMPORTING from A:
    key1 has moved to B

After finalization:
  B owns slot S: key1, key2, key3
  A no longer owns slot S
~~~

This is a conceptual model, not a timing or per-key transfer guarantee across all versions.

### 6.2. What Does the Source Node Return While MIGRATING?

If a client sends a single-key command for slot S to A:

- **Key still on A:** A processes the command locally.
- **Key moved, no longer on A:** A returns **`ASK S B`** so the client tries B.
- **Slot ownership already finalized to B:** A returns **`MOVED S B`** as a normal owner change.

Thus within the same slot S, two keys can experience different behavior during migration.

### 6.3. How Does the IMPORTING Destination Node Respond?

B is not yet the official owner of slot S in the Cluster table. If a client sends `GET keyS` directly to B **without ASKING**, B may return `MOVED` pointing back to the topology owner (A), even if the key already resides on B.

When B receives `ASKING` on a connection followed by the command, it allows operations on the importing slot to be processed on B during migration.

This prevents ordinary clients from prematurely treating B as slot owner before migration officially finishes.

### 6.4. Why Must Keys Move Intact?

Cluster resharding typically transfers data key-by-key via supported mechanisms, moving payloads and corresponding TTLs. During transfer, applications must tolerate temporary redirects and avoid hardcoding assumptions that "the whole slot is already on B."

However, Redis Cluster **does not turn multi-key operations** into distributed transactions across A and B. Operations requiring multiple same-slot keys may still receive transient errors when those keys sit on **two different nodes** mid-migration.

### 6.5. Finalizing Migration

Once keys are moved via the resharding mechanism and slot ownership is updated, nodes broadcast the new slot owner. Clients still holding stale slot tables then encounter `MOVED` to update long-term routing.

**ASK is the bridge during key transfer; MOVED is the topology ownership change signal.**

## 7. Comparison Table: MOVED vs. ASK

| Criterion | MOVED | ASK |
|---|---|---|
| Meaning | Slot belongs to another node from responder's view | This command should temporarily go to the importing node |
| Common cause | Stale slot map, ownership change, failover | Key moved during active resharding |
| Target node | Node considered the new owner | Node currently importing the key/slot |
| Send `ASKING`? | **No**, not just for MOVED | **Yes**, immediately before the command on the same connection |
| Update cached slot owner? | **Yes**, or refresh topology | **No**, not solely from ASK |
| Scope | Future slot routing guidance | Current command redirect |
| After retry | Subsequent commands use updated slot map | Subsequent commands keep using old owner until MOVED |
| Proof of lost data? | No | No |
| Confirmation write succeeded? | No | No |
| Can repeat multiple times? | Yes, if topology hasn't converged / stale map | Yes, while key migration continues |

Both are **protocol-level redirect errors**, not business errors that end users should ever see. A capable Cluster client handles them at the driver layer.


## 8. How Clients Handle Redirects

### 8.1. Standard Path of a Single-Key Command

General flow:

~~~mermaid
flowchart TD
    A["Application calls GET key"] --> B["Client computes CRC16 and slot"]
    B --> C["Lookup slot cache, pick connection/node"]
    C --> D["Send command"]
    D --> E{"Response?"}
    E -- "Success" --> F["Return data to application"]
    E -- "MOVED slot target" --> G["Update or refresh slot mapping"]
    G --> H["Retry at target within redirect budget"]
    H --> D
    E -- "ASK slot target" --> I["Connect to target, send ASKING"]
    I --> J["Resend command on same connection"]
    J --> K{"Target response"}
    K -- "Success" --> F
    K -- "Redirect/temporary error" --> L["Classify and retry within limits"]
    L --> D
    E -- "TRYAGAIN" --> M["Brief wait, check retry budget"]
    M --> D
    E -- "CROSSSLOT / permission / type error" --> N["Return proper error, fix design or config"]
    E -- "Transport timeout" --> O["Execution outcome may be unknown"]
~~~

This diagram illustrates **client-tier logic**. In practice, clients maintain per-node connection pools, refresh topology asynchronously, and execute retries according to library version policies.

### 8.2. Pseudocode Routing Algorithm

~~~text
function executeClusterCommand(command, keys):
    slot = computeSlot(keys)
    if keys span multiple slots and command requires same slot:
        fail CROSSSLOT at application/design level

    budget = configuredRedirectLimit
    route = slotCache.getOwner(slot)

    while budget > 0:
        budget -= 1

        try:
            reply = send(command, route)
            return reply

        catch MOVED(slotFromReply, target):
            slotCache.update(slotFromReply, target)
            scheduleTopologyRefreshIfNeeded()
            route = target
            continue

        catch ASK(slotFromReply, target):
            on one exclusive connection to target:
                send ASKING
                reply = send(command immediately after ASKING)
            return handleReplyWithBoundedRedirects(reply)
            // DO NOT switch slotCache[slot] to target due to ASK.

        catch TRYAGAIN:
            wait short bounded backoff
            route = chooseRouteFromCurrentSlotCache()
            continue

        catch TRANSPORT_TIMEOUT:
            return UNCERTAIN_OUTCOME
            // Retries must respect business idempotency.

    fail TOO_MANY_REDIRECTIONS
~~~

This is **pseudocode**, not copy-pasteable Java implementation code. Production clients require exact loop/exception handling, resource management, and thread synchronization.

### 8.3. Easy Mistakes When Implementing a Custom Client

- Using `String.hashCode()` instead of Redis Cluster CRC16.
- Ignoring valid hash tags inside key names.
- Treating initial slot owners as immutable forever.
- Merging `MOVED` and `ASK` into the same slot-map update branch.
- Sending `ASKING` on a different connection than the command.
- Treating `ASKING` as a persistent session flag.
- Failing to bound redirect counts and reconnect loops.
- Retrying `INCR`/`XADD` after timeouts without idempotency.
- Reading stale replica data as if it were the latest primary read.
- Using a shared connection where threads interleave between `ASKING` and the command.
- Resolving unreachable endpoints due to NAT/container/announce configs.
- Failing to handle missing ACL/TLS permissions when redirected to a new node.

**Recommendation:** in Java, prefer a Redis Cluster-aware client (such as JedisCluster or Lettuce's Cluster support) that already implements the protocol, slot map, and redirects rather than hand-rolling a RESP router.

### 8.4. Why Bound Redirects and Topology Refreshes?

An unstable network or continuous resharding can produce chains like:

~~~text
A → MOVED B → MOVED C → MOVED B → ...
~~~

Without driver limits, requests can hang indefinitely, causing retry storms and hammering the cluster. You must:

1. Cap redirects per command.
2. Cap total request deadline.
3. Refresh topology sensibly—never call `CLUSTER SLOTS` on every error from every thread.
4. Apply backoff/jitter on connection/temporary errors.
5. Emit metrics and sampled logs for diagnostics.
6. Return clear errors to the application once limits are exceeded instead of retrying forever.

A single `MOVED` can be followed immediately and succeed; **do not always sleep long** before normal redirects. Backoff makes more sense for repeated/transient failure loops, per policy.

## 9. redis-cli: Automatic Redirection vs. Manual Operation

### 9.1. Plain redis-cli vs. Cluster-Aware Mode

In a lab Redis Cluster with primaries on ports `7000`, `7001`, `7002`:

~~~bash
redis-cli -h 127.0.0.1 -p 7000
~~~

This mode sends commands strictly to the connected node. If the key does not belong to that node, you see `MOVED`.

With the cluster redirect flag:

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000
~~~

`redis-cli -c` automatically handles common Cluster redirection responses at the CLI level, hopping to the designated node. It is a great learning and debugging tool, **not a reason for Java apps to use standalone clients and manually jump connections arbitrarily**.

**Note:** endpoints/ports above are lab examples. If the cluster runs in Docker or Kubernetes, the addresses advertised in `MOVED`/`ASK` must actually be reachable from where the CLI runs.

### 9.2. Experiment: Observing MOVED

On the lab cluster:

~~~redis
CLUSTER KEYSLOT app:{course42}:lesson:101
CLUSTER SLOTS
~~~

From the output, identify the primary owning the key's slot. Then, in `redis-cli` **without `-c`**, connect to a primary **not owning the slot** and run:

~~~redis
GET app:{course42}:lesson:101
~~~

You will see a response like:

~~~text
(error) MOVED <actual-slot> <right-primary-ip>:<port>
~~~

The line above is a **template**; `<actual-slot>` is a placeholder, not a guessable constant. Connecting to the true owner and running `GET` returns the existing value or nil if absent.

Repeat with `redis-cli -c` to watch the CLI follow the redirect. On some versions, the CLI prints a notice showing the slot/node it redirected to.

### 9.3. Experiment: Simulating ASK

`ASK` appears when a slot is mid-migration and the source needs to forward a command to the importing node. Simply running `GET` on the wrong node does not produce ASK; a non-owner normally returns MOVED.

If a lab has been set up to start resharding slot S from A to B:

~~~text
A: slot S in MIGRATING state to B
B: slot S in IMPORTING state from A
Some keys of S are on B, some have not moved yet
~~~

From a standalone client connected to A, accessing a **key already on B** returns:

~~~text
(error) ASK <S> <endpoint-B>
~~~

In a manual client, connect to **B** and run sequentially on the same connection:

~~~redis
ASKING
GET app:{course42}:lesson:101
~~~

This tests the `ASKING` mechanism, provided you pick an **actual migrating key/slot**—do not pick an illustrative key/slot and expect ASK. Once resharding finishes, A returns MOVED instead of ASK.

**Never induce migration state in production** just to observe ASK. `CLUSTER SETSLOT` and resharding tools are topology-mutating admin commands requiring a lab, backups, and dedicated runbooks.

### 9.4. Observing MIGRATING/IMPORTING in CLUSTER NODES

In a lab, `CLUSTER NODES` can show slot states on nodes using notation like:

~~~text
[12830->-targetNodeId]   # on source: MIGRATING to target
[12830-<-sourceNodeId]   # on target: IMPORTING from source
~~~

Slot and Node ID above are illustrative. Exact formatting depends on output and version. This notation distinguishes an ongoing key migration from a completed slot owner switch.

Never rely on `CLUSTER NODES` from **a single node** as proof the whole cluster has converged mid-change; cross-check relevant peers.

### 9.5. CLUSTER GETKEYSINSLOT in the Lab

An administrative tool can run:

~~~text
CLUSTER GETKEYSINSLOT <slot> <count>
~~~

to inspect sample keys in a slot on the queried node during resharding. The line above is a syntax template—do not execute placeholders literally.

This is not advice to scan all production keys; huge key sets/hot slots can create significant load. Use only with proper authorization when migration diagnostics genuinely require it.

### 9.6. Do Not Confuse Admin Commands with Read-Only Commands

| Command | Role | Safety scope |
|---|---|---|
| `CLUSTER KEYSLOT key` | Compute key's slot | Normally read-only/diagnostics |
| `CLUSTER SLOTS` / `SHARDS` | View topology | Read metadata |
| `CLUSTER NODES` | View node/slot state | Read metadata |
| `CLUSTER INFO` | View summary status | Read metadata |
| `CLUSTER GETKEYSINSLOT` | List keys in slot on node | Read-only, mind resource cost |
| `CLUSTER SETSLOT` | Change slot state or owner | **Mutates topology, runbook only** |
| `CLUSTER ADDSLOTS` / `DELSLOTS` | Assign or unassign slots | **Mutates topology** |
| `redis-cli --cluster reshard` | Slot/key migration workflow | **Admin operation**, never run casually |

## 10. Related Errors That Are Not MOVED/ASK

### 10.1. CROSSSLOT — Multi-Key Command Not Sharing a Slot

Example:

~~~redis
MGET app:{course42}:views app:{course77}:views
~~~

If both keys belong to different slots, Redis Cluster typically replies:

~~~text
-CROSSSLOT Keys in request don't hash to the same slot
~~~

There is no single target endpoint to redirect all keys to. **Switching connections will not merge two hash slots into one.**

Remediation:

- Design keys needing multi-key operations with the same hash tag.
- For independent keys, split into single-key commands and assemble results in the app (mind consistency).
- Never try using `MULTI/EXEC`, Lua, or `ASKING` to force cross-slot transactions.
- Avoid forcing all data into one global tag just for occasional `MGET`s.

### 10.2. TRYAGAIN — Transient State During Slot Transfer

In certain resharding states, a multi-key command requires the same slot, yet keys of that slot are **split across source and destination**; Redis may report:

~~~text
-TRYAGAIN Multiple keys request during rehashing of slot
~~~

Exact wording depends on scenario/version.

How to handle:

1. Verify keys actually share the **same slot** (not CROSSSLOT).
2. Recognize the cluster is transferring slots; check logs/slot state if permitted.
3. Bounded retry with short delay and jitter; never loop infinitely.
4. If retries still fail, return an appropriate transient error, emit metrics, and escalate.
5. If the app needs strong multi-key transactions during migration windows, consider rescheduling operations or reshard windows.

`TRYAGAIN` must not be treated as a signal to permanently update the slot map. Nor should every `TRYAGAIN` be assumed to stem from resharding without context.

### 10.3. CLUSTERDOWN — Cluster Cannot Serve Requests

You may see responses like:

~~~text
-CLUSTERDOWN The cluster is down
~~~

This condition means the cluster cannot serve requests per configuration (e.g., slot assignment/majority or failover state), **not merely that a slot moved to node B**. Check `CLUSTER INFO`, primaries/replicas, and network errors; blind retries or node hopping will not fix the root cause.

`cluster-require-full-coverage` affects whether the cluster serves when slots are missing; actual behavior depends on version/config and network—never fix it by hardcoding one node.

### 10.4. READONLY — Client Sent a Write to a Replica

If an app sends a write to a replica, it may receive:

~~~text
-READONLY You can't write against a read only replica.
~~~

This is unlike `MOVED`. Check routing to the primary per topology and post-failover state. Never turn `READONLY` errors into `READWRITE` calls to force replicas to accept writes: replicas must respect replication/role semantics.

### 10.5. WRONGTYPE, NOSCRIPT, NOPERM, and Network Errors

| Error | Explanation | Action |
|---|---|---|
| `WRONGTYPE` | Key holds wrong data type for command | Fix schema/key, do not auto-redirect |
| `NOSCRIPT` | Node lacks script source for SHA | Reload source per client/script policy |
| `NOPERM` | Missing ACL permissions for command/key | Fix policy properly; avoid retry storms |
| `NOAUTH` | Unauthenticated | Verify credentials/connection |
| TLS failure | Connection/certificate/hostname error | Fix TLS, never disable validation |
| Network timeout | Command may or may not have run | Treat outcome as uncertain, apply idempotency |
| Connection reset | Node/failover/network dropped | Rediscover, bounded reconnect |
| `MOVED` | Different slot owner | Reroute/update slot map |
| `ASK` | Temporary redirect | `ASKING` + command, keep slot map |

### 10.6. Retryable Errors Do Not Mean the Command Never Executed

Classify carefully:

- **MOVED/ASK returned as command errors:** node returned a redirect reply without completing the command on that node.
- **Timeout after sending command:** impossible to tell whether the server received/executed the command.
- **Error after partial writes in script/transaction:** Redis does not roll back earlier writes on runtime error.
- **Failover:** a write ACKed by the old primary may not have reached the new replica.

Specifically, `INCR`, `DECR`, `LPUSH`, `XADD`, and `SADD` have different retry semantics. `SADD` on the same member is usually idempotent for membership, whereas `INCR` is not. Multi-key business workflows need higher-level consistency design.

## 11. Java/JedisCluster: Let the Driver Manage the Slot Map

### 11.1. Do Not Use Standalone Jedis for Cluster Without Understanding Redirects

Error-prone code pattern:

~~~java
import redis.clients.jedis.Jedis;

public final class WrongRoutingExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 7000)) {
            // When the key belongs to another node, this may receive MOVED.
            String value = jedis.get("app:{course42}:lesson:101");
            System.out.println(value);
        }
    }
}
~~~

In standalone mode, a single connection lacks full Cluster slot-routing responsibility. Exact exception behavior depends on Jedis version and config.

### 11.2. Java Sample Using JedisCluster

A familiar API across many Jedis versions:

~~~java
import java.util.Set;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisCluster;

public final class ClusterRoutingDemo {
    public static void main(String[] args) throws Exception {
        Set<HostAndPort> seeds = Set.of(
            new HostAndPort("127.0.0.1", 7000),
            new HostAndPort("127.0.0.1", 7001),
            new HostAndPort("127.0.0.1", 7002)
        );

        try (JedisCluster cluster = new JedisCluster(seeds)) {
            String key = "app:{course42}:views";

            cluster.set(key, "0");

            long first = cluster.incr(key);
            long second = cluster.incr(key);

            String actual = cluster.get(key);
            System.out.println(first + ", " + second + ", " + actual);
        }
    }
}
~~~

Output on a healthy cluster with no concurrent writers:

~~~text
1, 2, 2
~~~

JedisCluster uses Cluster mechanisms to route commands by slot and follow redirects within API/version capabilities.

**Sample limitations:**

- Requires an initialized Cluster lab whose nodes are genuinely reachable from the Java process.
- `HostAndPort`/`JedisCluster` constructors and retry/pool options can differ across Jedis versions; check project dependencies.
- Production needs timeouts, connection pools, ACL/TLS, DNS, and dedicated resources.
- Never use `127.0.0.1` in containers if Redis advertises unreachable IPs.
- Never embed credentials in code.
- Cluster-aware drivers handle redirects, yet **do not automatically make business writes exactly-once**.

### 11.3. Keys and Hash Tags in Java

~~~java
String courseId = "course42";
String lessonKey = "app:{" + courseId + "}:lesson:101";
String viewsKey = "app:{" + courseId + "}:views";
String membersKey = "app:{" + courseId + "}:participants";
~~~

Keys sharing the tag land in the same slot. However, external `courseId` input must be validated so it cannot break tag structure (e.g., `{` or `}`) or cross tenant namespaces. For untrusted data, use normalized internal IDs rather than concatenating arbitrary user strings into key names.

### 11.4. Do Not Catch Redirect Exceptions in Controllers to Switch Nodes Manually

A Java controller might try logic like:

~~~text
try:
    return cluster.get(key)
catch MOVED:
    open new Redis connection to parsed IP
    return get(key)
~~~

With JedisCluster, that **duplicates driver work**, easily drops TLS/ACL settings, bypasses pools, and misses ASK handling. Let the driver manage routing while configuring retry limits and emitting metrics at the application boundary.

When the driver repeatedly reports exceeded max redirects, investigate cluster topology, announced endpoints, resharding, and connectivity—**never** just raise the redirect limit indefinitely.

### 11.5. Java Exceptions to Classify

Depending on Jedis version, errors may surface as cluster redirection exceptions, connection exceptions, or protocol errors. Do not hardcode string parsing on `MOVED` exception messages as a stable API if the library exposes typed exceptions.

Handling categories:

1. **Driver-handled redirects:** not business errors.
2. **Transient connection issues:** bounded retry with explicit budget.
3. **Auth/config errors:** alert and fix configuration.
4. **Data/schema errors:** fix application or data, do not retry.
5. **Uncertain write outcomes:** idempotency and reconciliation.

### 11.6. Another Client: Lettuce Cluster

Lettuce in the Java ecosystem also provides Redis Cluster mode and topology refresh mechanisms. It can be used with Spring Data Redis depending on your stack.

Similar principles apply:

- Use Cluster-aware connections/APIs.
- Bootstrap from multiple seed endpoints.
- Configure topology refresh and adaptive refresh appropriate for your version.
- Never mix a standalone client connection assuming cluster-wide routing.
- Mind thread safety, connection pooling, pipelining, and timeout semantics.
- Test MOVED/ASK/failover in a lab before production rollout.

Never copy option/method names from one client version to another without checking your actual dependency API.

## 12. Pipelining, Batching, and Multi-Key Commands in Cluster

### 12.1. Per-Node Pipelining and Result Ordering

Pipelining sends multiple commands on one connection without waiting for each reply, yet in Cluster keys may belong to **multiple primaries**.

Example:

~~~text
GET app:{course42}:views   -> slot X -> primary A
GET app:{course77}:views   -> slot Y -> primary B
INCR app:{course99}:views  -> slot Z -> primary C
~~~

A Cluster-aware client can group/batch by node or open multiple connections, tracking responses and mapping order back to original requests.

Do not assume `Pipeline` on a standalone Jedis connection routes keys across Cluster automatically. Depending on the library, Cluster pipelining support and limits vary.

### 12.2. Redirects Occurring Mid-Batch

If a slot moves while a batch was sent to A, individual commands may:

- Execute successfully on A before the move.
- Return MOVED or ASK.
- Encounter TRYAGAIN during migration.
- Time out, leaving outcomes unknown.

Therefore **never blindly retry an entire batch** if non-idempotent write commands may have executed. Track per-command outcomes/IDs, distinguish redirect replies from timeouts, and design idempotency.

### 12.3. Same-Slot Multi-Key Commands While Migrating

An operation:

~~~redis
MGET app:{course42}:lesson:101 app:{course42}:views
~~~

is valid by slot equality. Yet when key1 is on B and key2 remains on A, Redis may return a transient error like `TRYAGAIN` instead of executing across two nodes.

Design implications:

- Same slot is a **crucial condition**, yet during active migration, multi-key availability can suffer brief interruptions.
- Never use infinite retries to mask prolonged resharding campaigns.
- Consider throttling load or scheduling reshards during off-peak multi-key windows.
- Monitor `TRYAGAIN`/redirection rates before and after resharding.

### 12.4. Replacing Multi-Key with Multiple Single-Key Commands Has Trade-Offs

If data sits in two slots, Java can send two separate `GET` calls and merge results. Yet those commands **do not read from a cross-shard atomic snapshot**; data can change between calls.

For workflows needing strict multi-key invariants, choose proper boundaries, co-locate data in the same slot, or use an authoritative transactional store—never swap `MGET` for two `GET`s and claim equivalence.


## 13. Transactions, Lua, and Functions During Slot Migration

### 13.1. MULTI/EXEC Is Not a Multi-Shard Transaction

A Redis transaction groups commands per Redis semantics, yet Redis Cluster **does not support atomic transactions spanning multiple slots** like a distributed database with two-phase commit.

Properly slotted example:

~~~redis
MULTI
DECR app:{course42}:remaining
SADD app:{course42}:participants user42
EXEC
~~~

Both keys use tag `course42` and share a slot. Still, this transaction **is not necessarily business-safe** without checking capacity and prior registration; `MULTI/EXEC` has no client-side branching based on `QUEUED` results.

During slot migration, clients must also handle redirects and transient states. Never assume every transaction runs uninterrupted throughout every millisecond of resharding.

### 13.2. WATCH and Connection-Bound State

`WATCH`, `MULTI`, and `EXEC` hold state on **the same Redis connection**. If a client switches connections mid-flow upon receiving a redirect, WATCH state does not transfer.

Invalid logic example:

~~~text
Connection A:
  WATCH keyS
  GET keyS

Resharding:
  Redis returns MOVED/ASK to B

Connection B:
  MULTI
  SET keyS newValue
  EXEC

Wrong: WATCH on A does not guard the transaction on B.
~~~

Cluster-aware clients/libraries may impose limits on transactions during slot migration; check your API and design retries **from the beginning** on the right connection/owner when needed. Never run half of an old transaction on a new node and call it an atomic CAS.

### 13.3. EVAL/EVALSHA and KEYS

Lua scripts must explicitly declare all keys they access:

~~~lua
-- KEYS[1] = app:{course42}:remaining
-- KEYS[2] = app:{course42}:participants
-- ARGV[1] = userId
local current = tonumber(redis.call('GET', KEYS[1]))
if not current or current <= 0 then
  return 0
end
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
  return 2
end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1
~~~

This sample only illustrates conditional flow; validate data types and preconditions before writing to reduce runtime errors mid-write. Redis Lua **does not roll back** prior writes if a later line errors.

In Cluster, keys accessed by a script must satisfy Redis slot/routing constraints. Never pass dynamic key names in `ARGV` and concatenate them to touch other nodes/slots.

### 13.4. EVALSHA After Redirect Can Hit NOSCRIPT

A script SHA loaded on A **is not guaranteed** to exist in B's script cache. When `EVALSHA` routes to B after MOVED/ASK, it may hit `NOSCRIPT`.

The client/script layer must retain the **source** to reload on the destination node, or deploy Redis Functions properly. Never treat `NOSCRIPT` as data loss, and never blindly trigger source fallback after an ambiguous timeout without checking business side-effect semantics.

### 13.5. Redis Functions Must Also Exist on the Target Node

In Redis 7+ with Functions, `FCALL` invokes a function deployed on the node. A library present on A is not automatically present on every primary shard. After resharding, node B needs the same library/function version to serve migrated keys.

Cluster Function deployment workflows must ensure all primaries can serve compatible traffic, including new nodes, failovers, and rolling upgrades. `MOVED`/`ASK` **do not transport Function source code** to destination nodes for the application.

### 13.6. Atomic Script Execution Does Not Prevent TRYAGAIN

If a script/transaction needs two same-slot keys temporarily split across nodes during migration, Redis rejects execution instead of running a cross-node transaction.

Therefore:

- Designing keys with shared hash tags is necessary but insufficient for continuous *availability* through every reshard stage.
- You may need controlled rebalancing, bounded retries, and avoiding sensitive multi-key ops during migration windows.
- Never "fix" `TRYAGAIN` by splitting a script into two commands on two nodes and pretending the result is atomic.

## 14. Reading from Replicas: READONLY and Staleness

### 14.1. Replicas Can Serve Reads When Configured

Some Redis Cluster clients support read preferences targeting replicas. For a replica to let a Cluster client read keys belonging to its primary's slots, the protocol provides `READONLY` on that connection.

Illustrative example:

~~~redis
READONLY
GET app:{course42}:lesson:101
~~~

On a replica of the right shard with proper config/permissions, `READONLY` enables local reads instead of redirecting everything to the primary. `READWRITE` restores normal read/write routing mode on the connection.

Never send `READONLY` indiscriminately from an arbitrary standalone client assuming that node holds all Cluster keys.

### 14.2. Replica Reads Do Not Guarantee Fresh Data

Redis replication is typically asynchronous. Thus even with valid slot routing and read permissions:

~~~text
T0: Primary A receives SET lesson:101 published
T1: App reads replica A' before change replicates
T2: Replica A' returns stale value
~~~

MOVED/ASK do not fix replica lag. When business logic requires read-your-writes or stronger consistency, enforce read preferences, primary reads, and reconciliation.

### 14.3. Combined Redirect and Replica Scenarios

- Replica fails over to primary: topology/role changes, client must refresh.
- Client reads a replica of the wrong shard: may be redirected to the announced owner/endpoint.
- Slot rebalancing: key moves to another shard, stale read topology hits MOVED/ASK.
- Client held `READONLY` state on an old connection: when opening a new connection, never assume old connection flags carry over.

Avoid assuming a `READONLY` reply or redirect proves zero replication lag. Those belong to **routing/control plane** vs. **data freshness**.

## 15. Failover, Endpoint Announcements, and Transport Security

### 15.1. MOVED Can Also Occur After Failover

Suppose primary A owns slot S and replica A' follows A. When A fails, the cluster promotes A' to new primary. Clients caching `S→A` encounter connection errors, refresh topology, and move to A'.

Once a new primary owns the slot, MOVED can be returned by peers holding newer cluster state. Yet **there is no guarantee clients always see MOVED before connection errors** when the old primary dies. Handle networking, topology refresh, role transitions, and redirects together.

### 15.2. Configuration Epochs and Slot Convergence

Redis Cluster uses metadata/epochs to coordinate slot ownership changes and failovers. Briefly during topology transitions, nodes may hold slightly inconsistent mappings.

Therefore:

- A MOVED response is useful routing info from the responding node.
- After repeated MOVEDs, trigger a topology refresh rather than chasing individual redirects forever.
- Driver cluster info is a cache that can go stale.
- Never manually alter node/slot metadata or run `CLUSTER SETSLOT` just because Java saw redirects.
- Inspect `CLUSTER NODES`/`CLUSTER SHARDS` across relevant nodes when verifying convergence.

### 15.3. MOVED/ASK Addresses Must Be Reachable from Clients

A very common Docker, Kubernetes, or NAT issue:

~~~text
Client connects to seed 203.0.113.10:7000 successfully
Seed returns MOVED slot 10.10.0.5:6379
Client outside the network cannot reach 10.10.0.5
→ Bootstrap OK, yet commands time out after redirect.
~~~

This is an **endpoint reachability/announce configuration** issue, not Redis miscomputing CRC16. Configure proper announced addresses or client-supported address mapping/translation. Always test from the application's actual network namespace.

### 15.4. Cluster Bus Is Not an Application Command Port

Redis Cluster uses an internal inter-node channel (the **cluster bus**) alongside the client protocol port. Typically the bus port relates to the client port, though it can be configured separately.

Never send `GET`/`ASKING` to the cluster bus port; that violates protocol. With misconfigured firewalls, seed nodes may be reachable from the app while Redis nodes cannot talk to each other to sustain cluster membership/failover.

### 15.5. ACL and TLS After Redirect

When a client connects to node B after MOVED or ASK:

- B must permit connections from the app network.
- B's TLS mode/certificate must match policy and pass client verification.
- Redis ACL user/credentials must be valid on B.
- Key patterns and command permissions must allow the operation.
- Never trust redirects pointing outside configured cluster trust/network boundaries without validation.

With custom clients, parsing redirects and blindly connecting to arbitrary targets introduces security risks. Prefer standard libraries with consistent endpoints, certificates, credentials, and timeouts.

### 15.6. Do Not Turn Credential Errors into Retry Storms

If node B rejects requests with `NOAUTH` or `NOPERM`, retrying `ASKING`/`GET` hundreds of times per second fixes nothing. Classify configuration errors, alert, and fix ACL/TLS through proper change processes.

Never embed passwords in key names, exception logs, or log raw Redis URIs containing credentials into telemetry.

## 16. Monitoring MOVED, ASK, and Slot Redistribution

### 16.1. Client-Side Metrics

| Suggested metric | Interpretation | When spiking abnormally |
|---|---|---|
| `cluster_moved_total` | MOVED responses received by client | Stale slot cache, topology change/failover |
| `cluster_ask_total` | ASK responses | Ongoing resharding or stalled migration |
| `cluster_tryagain_total` | Commands hitting TRYAGAIN | Migration and multi-key contention |
| `cluster_crossslot_total` | Commands failing CROSSSLOT | Wrong key/command design |
| `cluster_redirect_limit_total` | Exceeded max allowed redirects | Topology churn, unreachable endpoint |
| `cluster_topology_refresh_total` | Metadata refresh count | Possible refresh storm |
| `cluster_node_connect_failures` | Failed connecting after routing | Network, announce config, TLS/ACL |
| `cluster_command_timeout_total` | Commands timing out | Load, failover, connection issue |
| `cluster_asking_errors` | ASKING or post-ASKING command errors | Client protocol, importing state |
| `cluster_redis_readonly_errors` | Writes sent to replica | Stale role/routing |
| `cluster_client_p95_p99_latency` | Application tail latency | Redirects, pool waits, or server load |

Metric names are **suggestions**; libraries may not expose all directly. Use instrumentation wrappers, tracing, and structured logs without logging sensitive payloads.

### 16.2. Server-Side Diagnostic Commands

With appropriate ACL permissions:

~~~redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SLOTS
CLUSTER SHARDS
CLUSTER KEYSLOT app:{course42}:views
INFO replication
INFO commandstats
INFO clients
SLOWLOG GET 10
LATENCY LATEST
~~~

Interpretation:

- `CLUSTER INFO`: cluster state, slot counts, version-dependent stats.
- `CLUSTER NODES`: node identity/flags, slot ranges, migration state.
- `CLUSTER SLOTS/SHARDS`: topology from the queried node's perspective.
- `CLUSTER KEYSLOT`: verify key slot and hash tag.
- `INFO replication`: node role and replica lag.
- `INFO commandstats`: command frequency/cost; does not replace client redirect metrics.
- `SLOWLOG`: server-side execution time; excludes full RTT or pool wait time.
- `LATENCY LATEST`: latency spike events when latency monitor is configured.

### 16.3. Distinguishing Normal Behavior from Incidents

A brief burst of `MOVED` after reshard/failover is completely normal while client caches converge and latency stabilizes. `ASK` is expected while a slot migrates.

However, the following warrant alarms:

- Persistent MOVED for hours without maintenance or topology changes.
- Prolonged ASK due to a stuck slot migration.
- Rising TRYAGAIN causing transactions/multi-key requests to time out.
- Clients exhausting redirect budgets or bouncing across nodes.
- Drivers receiving endpoints unreachable from the app's network namespace.
- Cluster state FAIL or incomplete slot coverage.
- Wrong key counts or business values after failover or topology shifts.

### 16.4. Incident Timeline to Capture

A thorough report captures timestamps:

~~~text
09:00  Started resharding slot S from A to B
09:01  ask_total rose for migrated keys
09:03  Some multi-key requests hit TRYAGAIN
09:05  Slot S ownership transferred to B
09:05  moved_total spiked then dropped as clients refreshed
09:06  p99 returned to normal baseline
~~~

This timeline is illustrative; use real cluster measurements. If `MOVED` never drops, compare cluster topology, client cache policies, and endpoint reachability.

## 17. Data Reliability: Redirects Are Not Durability Confirmations

### 17.1. Separating Two Failure Types

- **Routing error:** client sends a command to the wrong node, gets MOVED/ASK, and routes to the right node.
- **Unknown write outcome:** client sends a command to the authoritative node yet loses the reply due to timeout/failover.

The first can be retried by the driver after redirect per semantics. The second demands **business idempotency decisions**; never assume missing reply means the write never executed.

### 17.2. Double-Increment Example

~~~text
T0  Client sends INCR app:{course42}:views to primary A
T1  A increments counter and sends async replication
T2  Client times out before receiving reply
T3  Client refreshes topology, retries INCR on new owner
T4  Counter may increment twice, or initial write may be lost on failover
~~~

Depending on replication state, a timeout alone cannot tell whether a retry is safe. If a counter tied to an event ID requires exactly-once semantics, use idempotency keys/protocols and reconcile against the source of truth.

### 17.3. Redirection and Persistence Are Independent

`MOVED` and `ASK` say nothing about AOF fsync, RDB snapshots, or how many replicas received a write. Standard Redis Cluster replication stays asynchronous; a primary can accept a write and crash before replicas receive it.

Design RPO/RTO with persistence, replica topology, backups, reconciliation, and authoritative stores. Never describe a client following MOVED as a "zero data loss" guarantee.

### 17.4. TTL and Key Migration

When Redis transfers a key during resharding, TTL is preserved per Redis migration semantics. Nonetheless, a key **can still expire** while a client is observing or retrying.

For example, `GET keyS` returning nil after an `ASK` does not prove migration lost the key; TTL may have expired, the key may have been deleted, or the request used another key. Check state, timing, and metrics before hastily touching cluster topology.

### 17.5. Streams, Lists, and Non-Idempotent Commands

When using `XADD` to emit events, `LPUSH` to enqueue jobs, or `INCR` to bump counters, retrying after timeouts risks duplicates. For durable processing, Redis Streams with entry IDs/consumer groups, outbox/inbox, and request IDs aid recovery, yet **do not automatically guarantee exactly-once across database/Redis**.

Never treat an `XADD` routed cleanly after MOVED as proof the event survives every failover. Routing and durability must be verified separately.


## 18. Hands-On Exercises: MOVED, ASK, and Redis Cluster Routing

**Environment:** an **isolated lab/staging** Redis Cluster with multiple primaries and, if needed, one replica per primary. Read-only exercises can run on a test cluster; reshard/failover exercises that mutate topology **must never run in production**. Never run `FLUSHALL`, `CLUSTER SETSLOT`, `CLUSTER ADDSLOTS`, or `redis-cli --cluster reshard` on a shared system just to practice.

### Exercise 1 — Hash Slots and Same Tags

Use:

~~~redis
CLUSTER KEYSLOT app:{course42}:lesson:101
CLUSTER KEYSLOT app:{course42}:views
CLUSTER KEYSLOT app:{course42}:participants
CLUSTER KEYSLOT app:{course77}:lesson:101
~~~

**Tasks:**

1. Prove the three `course42` keys share a slot.
2. Explain why Java `String.hashCode()` is not equivalent to Redis CRC16.
3. Determine whether different hash tags can coincidentally share a slot.
4. State the risk of placing all courses under `{global}`.

### Exercise 2 — Sketching the Slot Map

Suppose there are three primaries:

~~~text
A: 0–5500
B: 5501–11000
C: 11001–16383
~~~

**Task:** diagram `key → hash slot → primary`. Explain why adding nodes moves **slot ownership** rather than altering CRC16 when N nodes change.

### Exercise 3 — Observing MOVED with Plain redis-cli

1. Connect to a Cluster lab node using `redis-cli` without `-c`.
2. Use `CLUSTER KEYSLOT` to find a key's slot.
3. Use `CLUSTER SLOTS` to identify which node owns that slot.
4. From a node not owning that slot, send `GET` for the key.
5. Record `MOVED slot endpoint` and verify the designated owner.

**Task:** explain why Redis does not silently proxy the GET from node A to node B over the current connection and instead returns a redirect to the client.

### Exercise 4 — Observing Automatic Redirects with redis-cli -c

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000
~~~

In the lab CLI, run `GET` on a key owned by another node.

**Task:** compare with Exercise 3. What responsibility did CLI `-c` take over? Why cannot we assume every Redis client library is Cluster-aware by default?

### Exercise 5 — ASK During Migration

Use a lab environment with properly coordinated resharding, placing slot S into MIGRATING on A and IMPORTING on B. You do not need to run admin commands manually if a lab script or cluster operator sets it up.

**Tasks:**

1. Verify slot state via `CLUSTER NODES` output.
2. Distinguish a moved key from a key still on A.
3. Observe an ASK redirect from A to B.
4. On **a single connection to B**, send `ASKING` followed by the corresponding command.
5. Explain why `slotCache[S]=B` is not updated from ASK alone.

### Exercise 6 — ASKING on the Wrong Connection

Suppose:

~~~text
conn1 to B: ASKING
conn2 to B: GET keyS
~~~

**Task:** predict why a redirect may occur instead of data, and describe how to fix it by ensuring `ASKING` and the command run on the same connection, in order, with no intervening commands.

### Exercise 7 — MOVED After Slot Transfer Completes

When slot S finishes resharding to B, keep a client with stale slot map `S→A`.

**Task:** contrast the resulting MOVED reply against earlier ASK replies, describe updating the slot cache/refreshing topology, and explain why `ASKING` is unnecessary on MOVED.

### Exercise 8 — CROSSSLOT and Shared Hash Tags

Try (in lab):

~~~redis
MGET app:{course42}:views app:{course77}:views
MGET app:{course42}:views app:{course42}:lesson:101
~~~

**Task:** check each key's slot and explain what causes CROSSSLOT. State why switching primaries or sending ASKING cannot create a two-slot transaction.

### Exercise 9 — Multi-Key During Rehashing

Design a scenario where two keys of the **same slot** sit across two nodes mid-migration.

**Task:** explain why a multi-key command can receive `TRYAGAIN`, how to do bounded retries, and why a transaction must not be split into two non-atomic commands.

### Exercise 10 — Java/JedisCluster

Run `ClusterRoutingDemo` against real Redis Cluster lab seeds. Verify `SET`, `INCR`, and `GET` before and after moving a slot in the lab.

**Task:** observe refreshes/routing, confirming the app never parses MOVED strings manually. Analyze driver behavior if the target node advertises an unreachable address.

### Exercise 11 — Timeout vs. MOVED

A client calls `INCR`; two scenarios:

~~~text
A. Node returns MOVED, client reroutes.
B. Primary executes INCR then network reply is lost.
~~~

**Task:** explain why A has an explicit redirect response while B has an unknown outcome. Design duplicate-increment protection using eventId when business logic requires exactly-once behavior.

### Exercise 12 — EVALSHA Switching Nodes

Client ran `SCRIPT LOAD` for a Lua script on A, the key's slot moves to B, then client calls `EVALSHA` on the new owner.

**Task:** explain the possibility of `NOSCRIPT` on B, retaining script source and reloading on the right node. If using Functions, outline how to ensure function libraries exist on all primaries.

### Exercise 13 — Reading from a Replica

A client reads a replica via `READONLY`, yet the replica lags 200 ms behind its primary.

**Task:** explain why MOVED/ASK cannot fix stale data; propose read preferences for UI caching vs. checking remaining seat capacity.

### Exercise 14 — Post-Failover Error Analysis

Suppose primary A dies, replica A' is promoted, yet clients retain stale caches and Java logs timeouts/`READONLY`/redirects for several seconds.

**Task:** separate topology, connection, and data consistency issues; propose metrics to watch, driver reconnect behavior, and requests requiring reconciliation.

### Exercise 15 — Redis Cluster on Docker/Kubernetes

Bootstrap succeeds via seed, yet `MOVED` points to a private IP unreachable from the app.

**Task:** identify this as an endpoint announce/network issue; build a checklist covering DNS, cluster-announce, ports, TLS, and routing. Do not "fix" by raising max redirects infinitely.

### Exercise 16 — End-to-End Integration Test Design

Create 1,000 lab keys spread across slots, issue valid reads/writes while resharding one slot in a test procedure. Capture metrics:

~~~text
MOVED count, ASK count, TRYAGAIN count
Redirect limit errors, topology refresh count
p50 / p95 / p99 client latency
Connection failures / timeouts
Data invariant violations
~~~

**PASS criteria:** completed operations return valid results; zero infinite redirect loops, zero lost/double writes caused by improper app retries, and invariants verified against an appropriate data source.

## 19. Self-Check Questions

1. How many hash slots does Redis Cluster have, and how are they numbered?
2. Which portion of a key does the CRC16 modulo 16384 formula hash?
3. Which multi-key scenarios do hash tags solve?
4. Do two different hash tags necessarily map to two different slots?
5. How do `CLUSTER KEYSLOT`, `CLUSTER SLOTS`, and `CLUSTER SHARDS` serve different purposes?
6. Is a Cluster client's slot map static config or a cache that can become stale?
7. Why might a client receive `MOVED` after resharding finishes?
8. What does `-MOVED 12830 B:6379` mean?
9. After MOVED, how should the client update its slot map?
10. Why shouldn't `ASKING` be sent merely on encountering MOVED?
11. What short-term meaning does `ASK` carry while a slot migrates?
12. Why must a client **not** permanently update slot ownership from ASK alone?
13. Which node and connection must receive `ASKING`?
14. What goes wrong if `ASKING` runs on conn1 while GET runs on conn2?
15. How do `MIGRATING` on source and `IMPORTING` on destination differ?
16. During migration, why can A handle key1 yet return ASK for key2 in the same slot?
17. Under what condition after finalization does A return MOVED instead of ASK?
18. Why does an IMPORTING node B not automatically become the official slot owner?
19. How does `redis-cli -c` differ from plain redis-cli?
20. Why can CROSSSLOT never be fixed merely by changing node IPs?
21. When can TRYAGAIN appear during slot rehashing?
2. Why does CLUSTERDOWN not mean a simple MOVED redirect?
23. What does JedisCluster provide that a standalone Jedis connection lacks by default?
24. How can misusing a connection pool break the ASKING protocol?
25. If a client simulates cross-slot `MGET` with two separate GETs, is there an atomic snapshot?
26. Can WATCH/MULTI/EXEC automatically carry state across two connections upon redirect?
27. What issues can Lua/EVALSHA and Redis Functions face when moving to a new node?
28. Does a replica read with READONLY guarantee the newest value?
29. How does Redis Cluster failover affect slot caches and role/node routing?
30. When a MOVED/ASK target is unreachable from a Kubernetes pod, which config needs checking?
31. Why can retrying `INCR` after a timeout cause a double write?
32. Can we claim no data was lost just because the client handled MOVED cleanly?
33. Why do ASK metrics rise during resharding while MOVED rises when slot owners shift?
34. Should you call `CLUSTER SETSLOT` in production to "fix" an app's MOVED errors?
35. What criteria prove a client recovers cleanly after resharding/failover?

## 20. Summary and Redirect Handling Checklist

| Symptom or requirement | Meaning | Appropriate action |
|---|---|---|
| `MOVED slot target` | Slot owner points to another node | Reroute, update/refresh slot map |
| `ASK slot target` | Command temporarily goes to importing node | `ASKING` then command on **same connection**; keep slot map |
| `CROSSSLOT` | Keys in command belong to different slots | Fix key design/command, do not auto-redirect |
| `TRYAGAIN` | Temporary state during migration or similar | Bounded retry, inspect resharding |
| `CLUSTERDOWN` | Cluster not ready per configuration | Check cluster health/slots/nodes |
| `READONLY` on write | Write sent to replica | Refresh primary routing/roles |
| `NOSCRIPT` on target node | Script cache lacks SHA | Reload source or deploy Functions |
| Network timeout | Command may or may not have run | Do not blindly retry non-idempotent ops |
| Continuous MOVED | Stale slot cache or broken topology/endpoint | Refresh map, investigate cluster state |
| Abnormally prolonged ASK | Migration may be stuck | Check MIGRATING/IMPORTING and runbook |
| Bootstrap OK yet redirect times out | Announced endpoint unreachable | Check network, NAT, TLS, DNS |
| Replica returns stale state | Replication lag | Define read preferences, reconcile |

### Checklist Before Deploying the Java Client to Production

- [ ] Use a Cluster-aware driver tested with your current Redis/Jedis/Lettuce version.
- [ ] Bootstrap from multiple valid seed endpoints.
- [ ] Compute and route slots accurately, supporting hash tags.
- [ ] MOVED updates/refreshes topology; ASK sends ASKING on the exact connection without permanently changing slot ownership.
- [ ] Enforce redirect budgets, connect timeouts, command timeouts, and topology refresh limits to avoid storms.
- [ ] ACLs/TLS/endpoints of **all target primaries/replicas** are reachable from the application.
- [ ] Keys needing multi-key operations are designed in the same slot.
- [ ] Explicit handling for TRYAGAIN, CROSSSLOT, CLUSTERDOWN, and connection errors.
- [ ] Non-idempotent retries protected by business idempotency/reconciliation.
- [ ] Scripts/Functions deployed to nodes that may receive keys after migration.
- [ ] Monitor MOVED/ASK counts, p95/p99, topology refreshes, and retry failures.
- [ ] Tested resharding, failover, and endpoint discovery in a lab environment.
- [ ] Defined RPO/RTO and post-failover Redis state reconciliation.

**Remember:** Redis Cluster uses **16,384 hash slots**, while clients hold a **routing table that can go stale**. `MOVED` instructs updating/refreshing the slot owner. `ASK` directs only **the current command** to an importing node and requires `ASKING` immediately before the command on **the same connection**; never update the slot map solely on ASK. During resharding or failover, drivers must handle bounded redirects and refresh topology. **Correct routing does not guarantee durability or exactly-once execution**: timeouts, replica lag, multi-key migration, and cross-slot transaction limits still require application-layer design.
