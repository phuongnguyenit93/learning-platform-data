# Detecting Missing Slots, Failed Nodes, and Invalid Cluster States in Redis Cluster

## 1. Problem Statement and Learning Objectives

Redis Cluster helps systems scale data and traffic by **distributing keys across multiple primaries**, while using replicas to support failover. In real operations, a Redis node running and answering `PONG` does not always mean **the whole cluster** is healthy. A node can still answer `PING` while its `CLUSTER INFO` reports:

```text
cluster_state:fail
```

When a Java application calls `GET` or `SET`, it may receive:

```text
CLUSTERDOWN The cluster is down
```

or some keys stay readable while other keys fail. To resolve this properly, you must distinguish **unassigned slots**, **slots with an owner whose node is failing**, **network partitions isolating a node from the majority of primaries**, and **topology changes where the client retains a stale slot map**. Each scenario calls for a different fix; applying the wrong remediation can lose data.

This lesson sits in the **Redis Cluster** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, linking key naming, replication, persistence, Java clients, and performance diagnostics.

After this lesson, you can:

1. Explain why Redis Cluster must map **16,384 hash slots**, from `0` to `16383`, onto primaries.
2. Read `cluster_state`, `cluster_slots_assigned`, `cluster_slots_ok`, `cluster_slots_pfail`, and `cluster_slots_fail` accurately.
3. Distinguish **unassigned slots**, `PFAIL`, `FAIL`, disconnects, and client routing bugs.
4. Use `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`/`CLUSTER SLOTS`, and `redis-cli --cluster check` to isolate issues.
5. Understand `CLUSTERDOWN`, `MOVED`, `ASK`, `TRYAGAIN`, and `CROSSSLOT` without lumping them all as "the cluster died."
6. Understand failover and differences among **living node**, **slot has owner**, **servable slot**, and **cluster has primary majority**.
7. Build a runbook of **gather evidence → classify → recover → verify → reconcile**.
8. Write a Java/Jedis health probe monitoring per-node status without executing topology-mutating commands.
9. Design integration tests for invalid states in an **isolated** Redis Cluster without breaking user-facing infrastructure.

> **Principle:** never run `CLUSTER ADDSLOTS`, `CLUSTER DELSLOTS`, `CLUSTER SETSLOT`, `CLUSTER FAILOVER`, `CLUSTER RESET`, or `redis-cli --cluster fix` in production just to "turn the cluster green." First identify **which node truly holds which slots and data**, because a wrong control command can lose data accessibility or create conflicting ownership.

## 2. Recap of Hash Slots and Redis Cluster Architecture

Redis Cluster divides data into **16,384 slots**. Key names map to slots using the basic formula:

\[
\operatorname{slot}(key)
=
\operatorname{CRC16}_{\mathrm{XMODEM}}(key)\bmod 16384
\]

With a valid **hash tag** inside the key name, Redis uses the substring inside the first matching brace pair instead of the entire name.

```text
                        16,384 hash slots
                     0               16383
                     |-------------------|
                           |
              +------------+-------------+
              |            |             |
       Primary A       Primary B      Primary C
       slots 0-5460    5461-10922    10923-16383
              |            |             |
          Replica A     Replica B     Replica C
```

Assigned slot numbers in the diagram are a **valid example**:

- Primary A: 0 through 5460 → 5,461 slots.
- Primary B: 5461 through 10922 → 5,462 slots.
- Primary C: 10923 through 16383 → 5,461 slots.
- Total 16,384 slots, zero gaps.

In a healthy Cluster, each slot has **one effective owning primary** at steady state. One primary can serve thousands of slots, and a replica holds a copy of its tracked primary's data, yet **a replica does not automatically become primary** simply because its slot-owning node disconnects.

### 2.1. A Slot Is a Distribution Unit, Not a Redis Key

One slot can hold thousands of Redis keys or zero keys. Having no data in a slot **does not allow leaving that slot unassigned** when configuration requires full coverage.

Example:

```redis
CLUSTER KEYSLOT demo:cluster:{order42}:status
CLUSTER KEYSLOT demo:cluster:{order42}:total
```

Both keys share tag `order42` and thus share a slot, though that slot may currently contain 0, 2, or many other keys. `CLUSTER KEYSLOT` computes **the slot from the key name**—it does not prove that slot currently has a living primary.

### 2.2. Frequently Confused Concepts

| Concept | Exact meaning |
| --- | --- |
| **Assigned slot** | Slot recorded as assigned to a primary in the observing node's topology |
| **Unassigned slot** | Slot not assigned to any primary in that topology |
| **Healthy slot** | Slot assigned to a node not marked `PFAIL`/`FAIL` from the observing view |
| **Failed slot** | Slot belonging to a node marked `FAIL` |
| **PFAIL slot** | Slot belonging to a node marked possibly failing, not yet confirmed `FAIL` |
| **Cluster state** | Cluster servability status as judged by the **queried node** |
| **Client slot map** | Routing table cached by the client, which can become stale |
| **Replica** | Data copy of a primary; owns no slots unless validly promoted |

Crucially, **assigned slot** does not equal **servable slot**. When a primary crashes, its slots can **remain assigned to that node** in topology while unavailable until recovery or replica promotion.

## 3. Four Root Causes Making a Cluster Invalid

When a node reports `cluster_state:fail`, do not jump to "missing slots." `CLUSTER INFO` documentation describes the main condition groups:

1. **Some slots are unassigned** to any node.
2. **Some slots belong to a node in `FAIL` state**.
3. **The node cannot reach the majority of primaries** needed for cluster continuity.
4. During topology/failover transitions, these conditions can appear **briefly** on a subset of nodes.

```text
         CLUSTER INFO -> cluster_state:fail
                             |
             +---------------+---------------+
             |               |               |
        Empty slots     Slot owner     Lost primary
       assigned<16384    is FAIL         majority
             |               |               |
      Ownership error   Node/data loss   Partition/quorum
             |               |               |
       Check slot map   Check replicas   Check cluster bus
       and migration    /failover        networking
```

**Identical `CLUSTERDOWN` symptoms with different root causes** require different runbooks.

### 3.1. Missing Slots Differ from a Dead Node

For example, `cluster_slots_assigned:16284` means **100 slots are unassigned** per the queried node. Conversely, if `cluster_slots_assigned:16384` and `cluster_slots_fail:5461`, all slots **are still assigned**; 5,461 slots belong to a node marked FAIL.

### 3.2. Losing Primary Majority Does Not Require Unassigned Slots

During a partition, a node on the **primary minority** side can transition to non-serving state even while holding a full slot mapping. Never deduce failure cause from `cluster_slots_assigned` alone.

### 3.3. Verify from Multiple Perspectives

`CLUSTER INFO` and `CLUSTER NODES` represent the **view of the queried node**, especially when gossip or cluster bus links are disrupted. Two nodes may report differing states briefly.

During an incident, collect data from **multiple reachable primaries**, use a shared timestamp, and never overwrite topology evidence before understanding the situation.

## 4. CLUSTER INFO: The First Health Dashboard

Inspection command:

```redis
CLUSTER INFO
```

**Illustrative** healthy cluster output:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:6
cluster_my_epoch:2
cluster_stats_messages_sent:1483972
cluster_stats_messages_received:1483968
```

### 4.1. Meaning of Important Fields

| Field | Meaning and interpretation |
| --- | --- |
| `cluster_state` | `ok` if the node judges the cluster servable per policy; `fail` if a critical health condition fails |
| `cluster_slots_assigned` | Number of slots assigned to some node; normal full state is **16384** |
| `cluster_slots_ok` | Slots assigned to nodes neither `PFAIL` nor `FAIL` |
| `cluster_slots_pfail` | Slots tied to `PFAIL` nodes from this perspective |
| `cluster_slots_fail` | Slots tied to `FAIL` nodes |
| `cluster_known_nodes` | Known nodes, including some still in `HANDSHAKE` |
| `cluster_size` | Number of **primaries serving at least one slot**, not total nodes |
| `cluster_current_epoch` | Logical epoch of known cluster node info |
| `cluster_my_epoch` | Epoch of the node or relevant primary per cluster semantics |
| `cluster_stats_messages_sent` | Count of cluster bus messages sent |
| `cluster_stats_messages_received` | Count of cluster bus messages received |

Some versions return extra fields like `total_cluster_links_buffer_limit_exceeded` and additional counters. **Never build a rigid parser expecting only the exact lines in the example.**

### 4.2. A Helpful Invariant

From `CLUSTER INFO`'s view, slot groups break down as:

\[
cluster\_slots\_assigned =
cluster\_slots\_ok +
cluster\_slots\_pfail +
cluster\_slots\_fail
\]

In a normal snapshot, the sum of the three categories aligns with assigned slots. This is a numerical sanity check, **not a substitute** for verifying which node owns each slot.

To find unassigned slot counts:

\[
unassigned = 16384 - cluster\_slots\_assigned
\]

If `unassigned > 0`, investigate the slot map; never assume missing slots "lost their keys."

### 4.3. Why cluster_known_nodes Is Not Healthy Primary Count

A typical cluster has 3 primaries and 3 replicas, making `cluster_known_nodes:6` and `cluster_size:3` normal. Yet `known_nodes:6` **does not prove** all 6 nodes are online or 3 replicas are following the right primaries.

Nodes in `handshake` state may also be included in known nodes. Inspect `CLUSTER NODES` and `CLUSTER SHARDS` for roles/health.

### 4.4. cluster_state:ok Does Not Mean Zero Business Errors

A cluster can report `ok` while slot-serving primaries still run, even though:

- A replica went offline, weakening HA.
- Redis RDB/AOF persistence failed.
- One shard is overloaded, timing out requests.
- Clients hold stale slot maps and hit repeated `MOVED`s.
- Redis has ACL/TLS issues or connection exhaustion.

Health checks must therefore combine **slot coverage**, **replica availability**, **persistence**, **latency**, and **request outcomes**.

## 5. CLUSTER INFO Example: Missing Slots

Suppose a misconfiguration leaves slots 10000..10099 unowned:

```text
cluster_state:fail
cluster_slots_assigned:16284
cluster_slots_ok:16284
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
```

Interpretation:

- **100 slots are unassigned**.
- **Assigned** slots belong to nodes that are not `PFAIL`/`FAIL`.
- Cluster can still report `fail` because coverage is incomplete under full-coverage policy.
- Nothing in this output proves any node died.
- Inspect the slot map to find the exact **100 missing slot numbers**.

### 5.1. Finding Missing Slots via CLUSTER SHARDS or CLUSTER SLOTS

On Redis 7.0+:

```redis
CLUSTER SHARDS
```

On versions using older interfaces:

```redis
CLUSTER SLOTS
```

Both commands list **assigned slot ranges**; in a broken topology, they fail to cover all 0..16383.

Illustrative mostly contiguous ranges:

```text
Primary A:   0-5460
Primary B:   5461-9999
Primary C:   10100-16383

Gap: 10000-10099
```

**Never rely on querying random keys to spot missing slots.** Parse inclusive ranges, mark all 16,384 slots, and list those missing.

### 5.2. CLUSTER KEYSLOT Does Not Confirm a Slot Has a Live Owner

```redis
CLUSTER KEYSLOT demo:cluster:foo
```

The command only computes the key's slot from its name bytes. It still returns an integer even if that slot **is currently unassigned**.

To verify slot ownership, inspect `CLUSTER SHARDS`/`SLOTS` or `CLUSTER NODES`. When testing a missing slot with a key, verify that the chosen key actually hashes to the target slot—never invent a name and guess.

### 5.3. Why Empty Slots Affect Even Non-Existent Keys

Redis Cluster routes by **slot**, not by whether a key currently exists inside the slot. If a slot lacks an owner, applications cannot safely create or read keys mapping to it through normal cluster mechanics.

In other words, "that slot holds no keys so it doesn't need assigning" is a wrong understanding of Redis Cluster configuration.

## 6. CLUSTER INFO Example: Slot-Holding Primary Is FAIL

Suppose primary A serves slots 0..5460, yet A is marked `FAIL` with no replica promoted yet:

```text
cluster_state:fail
cluster_slots_assigned:16384
cluster_slots_ok:10923
cluster_slots_pfail:0
cluster_slots_fail:5461
cluster_known_nodes:6
cluster_size:3
```

Interpretation:

- All **16,384 slots remain assigned** in topology.
- **5,461 slots** belong to a `FAIL` primary and are currently unavailable.
- Full `cluster_slots_assigned` **does not** prove the Cluster is healthy.
- `cluster_slots_fail > 0` is a priority alert requiring investigation.

### 6.1. Why Not Arbitrarily Assign Slots to Another Primary?

If A still holds data during a transient network interruption, forcing A's slots onto B **does not move keys/values**. Clients will read `nil` from the misassigned node and write conflicting new data against A.

The right response is investigating A, its replica, safe failover capability, and **official recovery/resharding procedures**—never running `CLUSTER SETSLOT` or `ADDSLOTS` to make metrics look pretty.

### 6.2. When Can the Cluster Recover?

- A recovers network/process health and rejoins cleanly per topology.
- An eligible replica wins election as primary, taking slot ownership from A.
- Network/cluster bus connectivity heals so primaries regain quorum.
- A controlled slot mapping fix finishes.

Afterward, verify `cluster_slots_ok:16384` and all ranges/owners, rather than merely seeing one client `GET` succeed.

## 7. PFAIL and FAIL: Two Levels of Node Failure Detection

Redis Cluster uses heartbeats/gossip and failure detection to identify unresponsive nodes.

### 7.1. PFAIL — Possible Failure

A node marks a peer `PFAIL` when unable to contact it for longer than `cluster-node-timeout`.

In `CLUSTER NODES`, this flag is usually written:

```text
fail?
```

This is a **local assessment** from the responding node's view. PFAIL can stem from:

- Genuine node crash.
- Blocked firewall or cluster bus.
- Temporary network drop between two nodes.
- Long CPU/OS pause missing heartbeats.
- Wrong announced address.
- Temporary network partition.

`PFAIL` **does not necessarily mean the node is permanently dead**.

### 7.2. FAIL — Confirmed Failure

Redis Cluster upgrades `PFAIL` to `FAIL` upon collecting enough failure reports from a **majority of primaries** within a valid time window. When a node confirms FAIL, it broadcasts FAIL to all reachable peers.

In `CLUSTER NODES`, the flag is:

```text
fail
```

This is a critical signal because it can trigger **replica election and failover**.

### 7.3. Do Not Mistake Quorum Failure Detection for Synchronous Transactions

A majority of primaries agreeing a peer is unreachable is purely **failure detection and failover coordination**. It does not mean:

- Replicas hold every write ACKed by the old primary.
- Network partitions cannot happen.
- Business commits are persisted to disk.
- Redis Cluster is a linearizable consensus database.

Separate **availability**, **replication safety**, **fencing**, and **business durability**.

### 7.4. PFAIL Nodes Can Still Serve Slots

A node marked PFAIL by another node may **not yet be promoted to FAIL**. Redis notes slots on a PFAIL node can continue serving normally depending on topology and client connectivity.

Hence `cluster_slots_pfail > 0` warns you to inspect networking and potential impending FAIL, rather than automatically meaning the whole cluster is down.

### 7.5. FAIL Flags Can Persist After TCP Reconnects

A FAIL flag does not immediately clear just because a node answers `PONG`. Redis clears FAIL under specific rules depending on role, slot state, and timing. In production, let the cluster algorithm and controlled recovery handle clearing rather than running risky config commands without knowing ownership.

## 8. CLUSTER NODES: Reading Topology and Node States Accurately

Command:

```redis
CLUSTER NODES
```

Output contains lines describing each node, including **node ID**, **address**, **flags**, **master ID**, ping/pong timestamps, **config epoch**, link state, and slots/ranges.

**Simplified** example with illustrative IDs/addresses:

```text
aaa111 127.0.0.1:7000@17000 myself,master - 0 0 3 connected 0-5460
bbb222 127.0.0.1:7001@17001 master - 0 0 4 connected 5461-10922
ccc333 127.0.0.1:7002@17002 master - 0 0 5 connected 10923-16383
ddd444 127.0.0.1:7003@17003 slave aaa111 0 0 3 connected
eee555 127.0.0.1:7004@17004 slave bbb222 0 0 4 connected
fff666 127.0.0.1:7005@17005 slave ccc333 0 0 5 connected
```

**Real node IDs are much longer** than in the table, and ping/pong/epoch values change dynamically. Use the snippet to understand formatting, not as parser test input without validating against real outputs.

### 8.1. Flags to Recognize

| Flag | Meaning |
| --- | --- |
| `myself` | The node answering the client |
| `master` | Node is a primary |
| `slave` | Node is a replica (protocol retains legacy term) |
| `fail?` | Node marked `PFAIL` |
| `fail` | Node marked `FAIL` |
| `handshake` | Node mid-handshake/joining |
| `noaddr` | Node lacks a usable address |
| `nofailover` | Replica will not attempt auto-failover |
| `noflags` | No specific flags present in that field |

### 8.2. disconnected Does Not Mean fail

The `link-state` field can be:

```text
connected
disconnected
```

`disconnected` reflects the **cluster bus link from the responding node** to that peer. It does not by itself prove a majority of primaries marked the node `FAIL`.

Read **both flags**, ping/pong times, and other nodes' views. A Redis node can also remain alive answering `PING` on the client port while **cluster bus links fail**, triggering `PFAIL`/`FAIL`.

### 8.3. config-epoch and Slot Ownership

`config-epoch` helps Redis Cluster converge when nodes disagree on ownership. If two primaries claim the same slot, the higher epoch wins per protocol rules.

Never edit `config-epoch` or swap owners manually without knowing the data state. "Making topology agree" does not mean the primary with the higher epoch holds the most complete business data.

### 8.4. Reading Inclusive Slot Ranges

In `CLUSTER NODES`:

```text
0-5460
5461-10922
10923-16383
```

Both endpoints **are inclusive**. Being off by one in checks causes false missing-slot or duplicate-slot reports.

If a node holds non-contiguous ranges, multiple ranges or single slot numbers appear. Never assume each primary always holds exactly one range.

### 8.5. Migration States in CLUSTER NODES

During resharding, a node may display annotations:

```text
[1234->-target-node-id]
[1234-<-source-node-id]
```

- `->-`: slot **migrating** out of source node.
- `-<-`: slot **importing** into destination node.
- This is **local** information on the queried node.

Migration annotations are **not** unassigned slots and do not mean the cluster broke. Still, if migration stalls, `ASK`, `TRYAGAIN`, and temporary multi-key command errors can occur.

## 9. CLUSTER SHARDS and CLUSTER SLOTS: Inspecting the Slot Map

### 9.1. CLUSTER SHARDS (Redis 7.0+)

```redis
CLUSTER SHARDS
```

A structured topology interface describing **shards** with:

- `slots`: start–end pairs, **inclusive** at both ends.
- `nodes`: list of associated primaries/replicas.
- Node metadata such as `id`, `endpoint`, `ip`, `port`, `role`, `replication-offset`, and `health` depending on version/output.

Node `health` can be:

```text
online
failed
loading
```

This signal helps clients avoid routing requests to unready nodes.

### 9.2. CLUSTER SLOTS

```redis
CLUSTER SLOTS
```

Returns slot ranges and serving nodes. Still useful for older clients/versions, though modern Redis prefers `CLUSTER SHARDS` for richer metadata.

### 9.3. Finding Missing Slot Ranges from Ranges

Suppose topology reports:

```text
0-5460
5461-8999
9100-16383
```

The gap is **9000..9099**, totaling **100 slots**. A verification algorithm should:

1. Collect assigned sets/ranges from output.
2. Verify all bounds lie within `[0,16383]`.
3. Count how many primary-announced owners cover each slot.
4. Slots with **0 owners** → unassigned.
5. Slots with **conflicting multiple owners** → investigate config epochs/converging topology.
6. Never assign ownership without verifying old data locations and migration state.

Parsing ranges from **a single responding node** does not prove peers agree; during partitions, compare across multiple primaries.

### 9.4. Separating Missing Slots from Failed Nodes

A topology covering `0..16383` can still be **unusable** if one range's primary owner is `FAIL`.

Conversely, a cluster missing 100 slots may still have all six nodes online. **Slot coverage** and **node reachability** must be measured separately.

## 10. redis-cli --cluster check: Automated CLI Verification

In an environment with Cluster access:

```bash
redis-cli --cluster check 127.0.0.1:7000
```

This checks topology, slot coverage, and certain distribution/ownership issues supported by the tool.

On a healthy cluster, expect a summary line like:

```text
[OK] All 16384 slots covered.
```

On a broken cluster, the tool reports missing slots, inconsistent node configs, or open migration/coverage issues.

### 10.1. Do Not Treat [OK] as Full System Certification

A slot check does not prove:

- RDB/AOF on every node is writing cleanly.
- Replicas are caught up and intact.
- Java requests meet latency SLOs.
- No keys have malformed schemas.
- An ACKed write survives every failover.

Combine app metrics, persistence, replica lag, and network monitoring.

### 10.2. Distinguish check from fix

```text
redis-cli --cluster check ...   # Read-only check
redis-cli --cluster fix ...     # Can mutate cluster state
```

**Never run `--cluster fix` as a read-only diagnostic.** It can alter topology/slot ownership per tool heuristics; before running it, prepare backups, a plan, authorization, data reconciliation, and rollback.

### 10.3. Check Across Multiple Primaries When Suspecting Partitions

`--cluster check` from one vantage point can miss the full picture if it cannot reach a partitioned group. Collect `CLUSTER INFO`/`NODES` directly from reachable primaries on each network side.

## 11. CLUSTERDOWN and Accompanying Errors

Not all Redis errors share the same cause:

| Error | Core meaning | Response path |
| --- | --- | --- |
| `CLUSTERDOWN The cluster is down` | Node considers Cluster failed per policy and refuses service | Inspect `CLUSTER INFO` for coverage/FAIL/majority causes |
| `CLUSTERDOWN Hash slot not served` | Specific slot lacks a valid serving path | Locate slot owner and current topology |
| `MOVED slot host:port` | Slot owned by another node vs. receiver | Cluster-aware client updates slot map and reroutes |
| `ASK slot host:port` | Temporary redirect while slot migrates | Client sends `ASKING` per protocol, not permanent MOVED |
| `TRYAGAIN` | Operation temporarily blocked, often mid-migration | Bounded retry/backoff after checking safety |
| `CROSSSLOT` | Multi-key command references **multiple slots** | Fix keys/hash tags or split operation |
| `READONLY` | Write sent to replica by mistake | Client locates current primary |
| `NOREPLICAS` | Primary policy requires healthy replicas not met | Check replication and fail-closed config |
| `MISCONF` | Config/persistence error blocking writes | Check `INFO persistence`, logs, exact error text |
| Timeout | Reply not received in time | Never assume command didn't run; check topology, network, idempotency |

### 11.1. MOVED Is Not Cluster Down

Example:

```text
Client sends GET foo to Primary A
Slot owner for foo is Primary B
Primary A returns MOVED <slot> <B>
```

Once the client refreshes its slot map, the request succeeds. This commonly happens **after resharding/failover** while a client uses stale routing.

Never change slot ownership whenever `MOVED` appears. First verify **cluster-aware client** behavior and topology maps.

### 11.2. ASK and TRYAGAIN During Resharding

While a slot migrates, keys may split across source and destination. `ASK` temporarily directs the client where the key lives or goes; `TRYAGAIN` arises when multi-key commands cannot execute consistently on one node yet.

This is **not necessarily missing slots or dead nodes**. Check migrating/importing annotations in `CLUSTER NODES` and resharding logs.

### 11.3. Timeouts and Idempotency

If an app sends `INCR` and loses the response, the command may already have executed. Retrying verbatim can double-increment the counter. Especially during failover, outcomes may be **unknown**, or a write on the old primary may vanish on the new primary.

Use request IDs, idempotency markers, and authoritative reconciliation per business requirements. For critical domains like payments, Redis Cluster does not replace an appropriate transactional store.

## 12. cluster-require-full-coverage: Full Slots or Partial Serving?

Redis Cluster configuration:

```conf
cluster-require-full-coverage yes
```

Typically defaults to `yes` in Redis Open Source Cluster.

### 12.1. When yes

If any slice of the keyspace **stops being served** due to missing owners or failed primaries without replacement, the cluster switches `cluster_state:fail` and rejects normal requests to avoid operating with incomplete data.

Advantage: prevents apps from mistaking partial results for the full dataset.

Cost: an outage in a subset of slots impacts requests even for unrelated slots.

### 12.2. When no

```conf
cluster-require-full-coverage no
```

Redis keeps serving slots **still having available owners**, while requests to uncovered slots error.

This fits workloads tolerating **partial availability**, yet risks:

- APIs returning incomplete data without noticing one shard is down.
- Analytics undercounting orders/users in failed slots.
- Cross-shard workflows partially updating.
- Breaking assumptions of "queried the whole dataset."
- False-green service health checks if a probe pings only one key.

### 12.3. no Does Not Eliminate Majority Loss Risk

Depending on the partition, a node cut off from the **primary majority** may still mark Cluster down. `cluster-require-full-coverage no` does not mean Cluster accepts writes in every partition.

### 12.4. Never Flip This Impulsively Mid-Incident

Inspect setting:

```redis
CONFIG GET cluster-require-full-coverage
```

Switching to `no` is a **product/SLO decision** about partial results, not a command to repair slot ownership or data.

If an environment produces comprehensive financial reports, partial availability can be worse than failing fast because it silently produces incomplete figures.

## 13. cluster-allow-reads-when-down: Keep Reading While Cluster Fails?

Redis Cluster configuration:

```conf
cluster-allow-reads-when-down no
```

Under standard configs, when Cluster is marked failed, nodes reject traffic rather than merely blocking writes.

If set to:

```conf
cluster-allow-reads-when-down yes
```

nodes may permit certain **read-only** commands while Cluster is failed; writes remain rejected in fail state.

### 13.1. Do Not Treat This as a Consistency Guarantee

While Cluster is failed:
- Nodes may hold **stale values**, especially if topology/failover hasn't converged.
- Some keys may be unavailable.
- Replica reads, if permitted, remain potentially stale.
- No global snapshot or cross-shard consistency guarantee exists.

Therefore enable reads-when-down only when business logic tolerates incomplete/stale data and includes clear warnings/reconciliation.

### 13.2. Two Flags Serving Distinct Goals

| Flag | Goal | Cannot do |
| --- | --- | --- |
| `cluster-require-full-coverage no` | Keep serving available slots despite incomplete coverage | Does not fix unowned slots; does not create majority |
| `cluster-allow-reads-when-down yes` | Allow reads during Cluster failed state | Does not provide write availability or fresh reads |
| `cluster-node-timeout` | Baseline timeout for unresponsive peer detection and timers | Does not directly fix networking or ownership |

Never assume from their names that these flags are interchangeable or can be flipped together just to "keep the service green."

## 14. cluster-node-timeout and Failing-Node Detection

Example configuration:

```conf
cluster-node-timeout 15000
```

Value is in **milliseconds**.

This key parameter governs detecting unreachable nodes. Redis uses it alongside heartbeats/gossip and internal checks to transition a node from normal to `PFAIL`, and potentially to `FAIL` once a majority of primaries confirms.

### 14.1. Timeout Is Not a Fixed Failover Duration

Never assume `cluster-node-timeout=15000` guarantees "failover definitely completes in 15 seconds."

Additional steps occur:
- Peers exchange PING/PONG.
- Local PFAIL assessment.
- Failure reports spread via gossip.
- Majority of primaries confirms FAIL.
- Eligible replica starts election.
- New epoch voted, promotion, slot ownership broadcast.
- Clients refresh topology and reconnect.

Actual duration grows with network conditions, I/O, machine load, and replica eligibility.

### 14.2. Too Short Causes False Positives

If the timeout is set too low relative to network RTT, VM/GC pauses, CPU spikes, or cluster bus congestion, healthy nodes may get flagged PFAIL/FAIL unnecessarily, triggering unwanted failovers.

### 14.3. Too Long Prolongs Outages

If set too high, Cluster reacts slowly when a node truly crashes, stretching client timeouts and outage recovery times.

Never tweak timeout in production to "work around" a firewalled connection. Fix networking/endpoints and evaluate SLOs first.

## 15. Cluster Bus: Node Answers PONG Yet Cluster Remains FAIL

Redis Cluster relies on **node-to-node cluster bus** connections separate from client connections.

```text
             Java client
                 |
          Client data port
                 |
                 v
           Redis Primary A
                 |
         Cluster bus / gossip
                 |
           Redis Primary B
                 |
           Redis Primary C
```

In many Redis Cluster deployments, the cluster bus port traditionally defaults to **data port + 10000**, though explicit ports can be set via `cluster-port`/announce settings depending on version and setup.

### 15.1. Opening Only Client Ports Is Insufficient

If a client runs:

```redis
PING
```

and receives:

```text
PONG
```

that proves only that the **client–Redis process path** worked at that instant. The Redis node may still be unable to reach other primaries over the cluster bus, causing PFAIL/FAIL or majority loss.

### 15.2. Network Layers to Inspect

- Firewalls between Redis nodes.
- Actual cluster bus port, not just assuming data port + 10000.
- NAT/container advertised IPs and ports.
- Announced DNS/hostnames if used.
- Security Groups / Kubernetes NetworkPolicies.
- TLS / cluster bus TLS per config and version.
- Whether load balancers break node-to-node protocols.
- Connection limits, NIC errors, packet loss, latency.

When a group of nodes in one AZ/subnet enters PFAIL simultaneously, check for a network partition before assuming every Redis process crashed at once.

### 15.3. Never Measure Peer Connectivity from One Host

A probe running from host A to host B does not prove **B can talk to C**. Failover and gossip depend on connectivity among Redis nodes themselves; inspect **actual peer-to-peer paths**.

## 16. Primary Majority and Failover Capability

Redis Cluster needs to **reach a majority of primaries** to coordinate key decisions and prevent two partitioned sides from taking writes indefinitely.

Example with three primaries P1/P2/P3:

```text
Before partition:
  P1 <----> P2 <----> P3
   |         |         |
  R1        R2        R3

After partition:
  Group A: P1, R1        Group B: P2, P3, R2, R3
        1/3                    2/3
      minority               majority
```

On the minority side, Redis Cluster transitions to `cluster_state:fail` and stops serving traffic once it detects majority loss.

On the majority side, if P1 is confirmed FAIL yet R1 cannot be elected because R1 sits partitioned with P1, P1's slots still lack an available owner. With `cluster-require-full-coverage yes`, **the majority side can also become unavailable cluster-wide** due to missing slots.

### 16.1. Majority Is Not Enough Without an Eligible Replica

Having a majority of primaries alive cannot replace P1 by itself. There must be an eligible replica for P1's slots, or P1 must recover; otherwise those slots stay unserved.

### 16.2. Availability After Failover

When replica R1 on the majority side is validly promoted:
- R1 becomes the new primary for P1's slots.
- Cluster updates epoch/ownership.
- Peers learn new topology via gossip.
- Clients receive `MOVED` for keys formerly on P1.
- A brief disruption occurs before all primaries and clients converge.

Never run `CLUSTER FAILOVER TAKEOVER` to force a minority-side replica into primary, unless executing a very specific recovery plan with full awareness of split-brain/data-loss risks.

### 16.3. ACKed Data Can Still Be Lost

Redis replication is asynchronous by default. An old primary may have returned `OK` to a write right before failing, before the promoted replica received it. Failover can drop ACKed writes.

Mechanisms like `WAIT`/`WAITAOF` raise safety margins under specific conditions and versions, yet **do not turn Redis Cluster into a strongly consistent system** or eliminate data loss completely.

## 17. Resharding and Temporary Inconsistent Ownership

Resharding moves slots from a source primary to a target primary. Mid-transfer, Redis uses migrating/importing states, `ASK` redirects, and updates ownership once keys finish moving properly.

```text
Before:
   Slot 8000 -> Primary A

Migrating:
   A (migrating) ----- keys -----> B (importing)
   ASK redirects for selected requests

After:
   Slot 8000 -> Primary B
   MOVED redirects for clients with stale slot maps
```

### 17.1. Importing/Migrating Does Not Mean Missing Slots

While a slot transfers, source stays the valid official owner while destination handles requests via `ASKING` for keys as moved per protocol. Never claim "slot has no owner" merely upon seeing migration annotations.

### 17.2. An Interrupted Reshard Can Cause Persistent Errors

If interrupted mid-way:
- Some keys sit on destination.
- Some keys stay on source.
- Clients hit frequent `ASK` or `TRYAGAIN`.
- Ranges/epochs may fail to converge cleanly.
- Check tools warn of open slots or incomplete migrations.

**Never run scripts reassigning owners blindly** before checking how data sits on both sides. You need a completion or rollback plan backed by key inventory, backups, and verification.

### 17.3. Why Can Same-Slot MGET Temporarily Error?

Mid-reshard, two keys sharing the **same slot** may temporarily sit on two different nodes. A same-slot `MGET` can return `TRYAGAIN` rather than executing inconsistently.

This differs from `CROSSSLOT` (keys belonging to **different slots** by key naming/layout).

## 18. Non-Destructive Diagnostics: Six Verification Layers

A solid runbook puts **observation before mutation**. For a Redis Cluster incident, check six layers:

```text
Layer 1: Application
  Timeouts, CLUSTERDOWN, MOVED, error rates, affected keys
                  |
                  v
Layer 2: Cluster health
  CLUSTER INFO, slots assigned/ok/pfail/fail
                  |
                  v
Layer 3: Slot ownership
  CLUSTER SHARDS/SLOTS, CLUSTER NODES, ranges
                  |
                  v
Layer 4: Redis processes / network
  ROLE, INFO replication, PING, cluster bus, routing
                  |
                  v
Layer 5: Persistence / resources
  INFO persistence, memory, disk, CPU, OOM, logs
                  |
                  v
Layer 6: Recovery and verification
  restore connectivity/failover/migration, then cross-check
```

### 18.1. Layer 1 — Gather Application Signals

First answer:

- Do errors hit **every key** or just a specific key/slot group?
- Are only writes failing or GETs too?
- Is one service/client failing or all of them?
- Did `MOVED`/`ASK`/`TRYAGAIN` spike after a topology event?
- Was there a recent Java client deploy, TLS cert change, or firewall update?
- Did errors begin before or after resharding/failover?
- Do timed-out requests carry uncertain write side effects?

If only one client logs `MOVED` while peers run cleanly, never rush to alter the Redis cluster.

### 18.2. Layer 2 — CLUSTER INFO Across Multiple Primaries

Read `CLUSTER INFO` from at least two reachable nodes, ideally every primary:

```redis
CLUSTER INFO
```

Record **together**:
- Host/port/node ID.
- Observation timestamp.
- `cluster_state`.
- `cluster_slots_assigned`, `cluster_slots_ok`, `cluster_slots_pfail`, `cluster_slots_fail`.
- `cluster_known_nodes`, `cluster_size`, `cluster_current_epoch`.

If two nodes report different states, that is **investigative evidence**—never treat one random node as the sole truth.

### 18.3. Layer 3 — Compare Ranges and Roles

```redis
CLUSTER NODES
CLUSTER SHARDS
```

On older Redis lacking `CLUSTER SHARDS`, use `CLUSTER SLOTS`.

Verify:
- Do ranges cover 0..16383?
- Are any slot numbers missing?
- Do two nodes claim ownership of the same slot?
- Do primaries show `fail?` or `fail` flags?
- Which replicas follow any failing primary?
- Are there unfinished `migrating`/`importing` annotations?
- Do config epochs and node IDs agree across primaries?

### 18.4. Layer 4 — Check Connectivity and Replication

On each accessible Redis node:

```redis
PING
ROLE
INFO replication
```

`PING` may succeed while `ROLE`/cluster gossip is broken. On replicas check `master_link_status` and sync state; on primaries inspect connected replica counts and offsets.

Combine with system logs to check node-to-node cluster bus links. Never alter slot ownership solely because a link shows `disconnected`.

### 18.5. Layer 5 — Check Resources and Persistence

```redis
INFO persistence
INFO memory
INFO stats
```

Look for:
- RDB/AOF failures and `MISCONF`.
- OOM/process restarts or insufficient RAM for `fork()`.
- Full or read-only disks.
- CPU saturation delaying heartbeats.
- File descriptor/connection exhaustion.
- Inter-node packet loss or timeouts.

These faults frequently **trigger PFAIL/FAIL as secondary symptoms**.

### 18.6. Layer 6 — Recover and Verify

Only after accurate classification, choose to:
- Repair firewalls/routing/cluster bus.
- Restart nodes while protecting existing data safely.
- Execute approved replication/failover recovery.
- Complete or roll back interrupted resharding.
- Assign truly unassigned slots per ownership plans and data location.
- Restore lost majority.
- Refresh client slot maps or discovery settings.

Upon recovery, verify **every slot and primary**, never just one passing `GET`.

## 19. CLUSTER INFO Matrix: Reading Metrics Without Over-Inferring

The rows below are **illustrative scenarios**, not live data from a real cluster:

| Scenario | State | Assigned | OK | PFAIL | FAIL | First assessment |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| A — Healthy | `ok` | 16384 | 16384 | 0 | 0 | Full slots, zero PFAIL/FAIL nodes from this view |
| B — 100 slots missing | `fail` | 16284 | 16284 | 0 | 0 | Unassigned slots exist |
| C — Primary FAIL | `fail` | 16384 | 10923 | 0 | 5461 | A primary holding 5,461 slots is marked FAIL |
| D — Temporary PFAIL | Possibly `ok` | 16384 | 10923 | 5461 | 0 | One primary suspected unreachable |
| E — Majority lost | `fail` | 16384 | May still be high | Varies | Varies | Check partition/quorum, not just slots |
| F — Partial coverage | Possibly `ok` if policy permits | 16284 | 16284 | 0 | 0 | Does not mean missing slots are reachable |

### 19.1. Why Doesn't PFAIL Always Cause cluster_state:fail?

PFAIL is a node's **suspicion**; Redis has not yet confirmed it via failure reports from a majority of primaries. PFAIL slots are not automatically FAIL slots. Still, clients may time out hitting the suspected node, so never ignore the alert.

### 19.2. Why Are 16,384 Assigned Slots Insufficient for Health?

Assigned only means **an owner record exists**, not that the owner is reachable/healthy. In scenario C, all slots are assigned while 5,461 sit on a FAIL primary.

### 19.3. Why Can state=fail Occur Alongside High slots_ok?

A node stranded in a minority partition cut off from majority marks the cluster failed due to **network partition/quorum**. Its cached topology may still list full assigned slots or only recent PFAILs.

### 19.4. Numbers Shift Over Time

`CLUSTER INFO` is a point-in-time **snapshot**. During failover, nodes briefly disagree; never compare two snapshots taken seconds apart and assume an arithmetic bug.

## 20. CLI Practice A — Inspecting a Healthy Cluster

Use only a provided test cluster with read access for admin commands:

```bash
redis-cli -c -h 127.0.0.1 -p 7000
```

Inside CLI:

```redis
PING
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
```

On Redis older than 7.0, replace `CLUSTER SHARDS` with:

```redis
CLUSTER SLOTS
```

### 20.1. Expected Results

- `PING` returns `PONG`.
- `CLUSTER INFO` returns `cluster_state:ok`.
- `cluster_slots_assigned:16384`.
- `cluster_slots_ok:16384`.
- `cluster_slots_pfail:0`, `cluster_slots_fail:0`.
- `CLUSTER SHARDS` describes gap-free ranges spanning 0..16383.
- Primaries/replicas match expected topology.

### 20.2. Never Judge from One Signal

Even when `PING` and `GET` succeed, deliberately ask: "**How many slots** did I actually check?" Querying one key verifies only one path, **not all 16,384 slots**.

## 21. CLI Practice B — Inspecting the Slot Map Read-Only

Run from a shell with `redis-cli`:

```bash
redis-cli --cluster check 127.0.0.1:7000
```

Read output and note:

1. Are all 16,384 slots reported covered?
2. Any warnings for open slots/importing/migrating?
3. How many primaries actually hold slots?
4. Any unreachable nodes or topology inconsistencies?
5. Does output here match another primary?

### 21.1. If Warnings Appear, Do Not Immediately Hit "fix"

In the exercises below, **only analyze output**. Do not run:

```text
redis-cli --cluster fix ...
redis-cli --cluster reshard ...
redis-cli --cluster rebalance ...
```

unless a dedicated admin lab explicitly authorizes it, backups are confirmed, and a clear recovery guide is provided.

### 21.2. Using CLUSTER KEYSLOT to Identify Affected Keys

If Java logs an error on key:

```text
prod:shop:order:{order42}:state
```

you can check:

```redis
CLUSTER KEYSLOT prod:shop:order:{order42}:state
```

Then map the **returned slot number** in `CLUSTER SHARDS`/`NODES` to find the primary/replica and ownership status.

Never guess which slot `order42` maps to without running the command or a proper CRC16 function.

## 22. Practice Classifying PFAIL and FAIL

Suppose `CLUSTER NODES` shows this illustrative output:

```text
aaa111 10.0.0.11:7000@17000 master - 0 0 3 connected 0-5460
bbb222 10.0.0.12:7000@17000 master,fail? - 0 0 4 disconnected 5461-10922
ccc333 10.0.0.13:7000@17000 master - 0 0 5 connected 10923-16383
```

Questions:
- Which node is suspected unreachable?
- Which slot range does it hold?
- Does `fail?` mean failover already completed?
- Should peers be queried to see if they agree?
- If replication includes replica B, what state is it in?

Later, if the flag transitions to:

```text
master,fail
```

describe what happens next: gossiped failure reports, primary majority confirmation, replica election if eligible, ownership switch, and client redirects.

### 22.1. Checking Failure Reports

Redis Cluster supports:

```redis
CLUSTER COUNT-FAILURE-REPORTS <node-id>
```

Replace `<node-id>` with the full ID of the target node. It returns **the number of unexpired failure reports the queried node holds from peers**. It **excludes the queried node's own assessment**.

This aids debugging, rather than serving as a sole predictor of exact failover timing.

### 22.2. Why "0 reports" Does Not Prove a Node Is Healthy

Failure reports have a **finite lifetime** (per protocol, typically tied to twice the node timeout), and results depend on which node is asked. A freshly disconnected node or a partition blocking gossip can report 0 even during an active outage.

Combine `CLUSTER NODES`, `CLUSTER INFO`, node logs, and cluster bus checks.

## 23. Paper Exercise: Simulating Missing Slots

No need to break a real topology. Suppose `CLUSTER SHARDS` from a node returns:

```text
Primary A: 0-5460
Primary B: 5461-9999
Primary C: 10100-16383
```

Calculate:
- What is total assigned?
- Which range is missing?
- Can we conclude primary B died?
- Must `cluster_slots_fail` be greater than 0?
- Under `cluster-require-full-coverage yes`, what happens to requests?

**Solution:**

- Missing range is `10000..10099`.
- Missing slot count = `10099 - 10000 + 1 = 100`.
- Assigned count = `16384 - 100 = 16284`.
- No evidence any node died; it may just be incomplete slot mapping.
- `cluster_slots_fail` can still be 0.
- Cluster can be marked `fail` due to insufficient coverage.

**What never to do:** blindly run `CLUSTER ADDSLOTS 10000 ... 10099` on an arbitrary primary without checking old data/key ownership. This is not just filling blanks in a spreadsheet.

## 24. Paper Exercise: Simulating a Failed Node

Initial topology:

```text
P1: 0-5460        Replica R1
P2: 5461-10922    Replica R2
P3: 10923-16383   Replica R3
```

Suppose P2 crashes while R2 stays healthy and reaches a majority of primaries.

### 24.1. Pre-Failover Phase

- `CLUSTER NODES` on peers flags P2 `fail?`, then `fail`.
- Slots `5461..10922` temporarily fail to serve.
- With full coverage required, `cluster_state` can switch to fail.
- Clients may see timeouts or CLUSTERDOWN.

### 24.2. Post-Valid-Failover Phase

- R2 wins election and promotes to new primary.
- Ownership of `5461..10922` shifts to R2.
- `cluster_slots_ok` returns to 16384.
- `cluster_slots_fail` drops to 0 once topology converges.
- Stale clients get `MOVED` and refresh slot maps.

### 24.3. What Else Must Be Verified?

- Does Replica R2 actually hold sufficiently fresh data per SLA?
- Did writes right before P2's crash replicate?
- Are RDB/AOF on Replica R2 healthy?
- Do timed-out clients hold uncertain write outcomes?
- When old P2 returns, is it cleanly reconfigured as a replica?
- Did business requests use idempotency?

A cluster flipping from fail back to ok **does not guarantee zero ACKed data loss** during failover.

## 25. Failure Scenario: Split-Brain Network Partition

Suppose three primaries and replicas split into two sides:

```text
Group A: P1, R1              Group B: P2, P3, R2, R3
         1/3                         2/3 primaries
       minority                    majority
```

### 25.1. Minority Group

P1 loses contact with the primary majority. After the protocol timeout/conditions, it switches to `cluster_state:fail` and rejects commands to avoid serving abnormally during the partition.

### 25.2. Majority Group

P2/P3 confirm P1 `FAIL`. However, because R1 is trapped on P1's side, no eligible replica sits on the majority side to replace P1. P1's slots lack a serving path.

Under `cluster-require-full-coverage yes`, the majority side **also stops serving normal requests** despite holding a majority of primaries.

### 25.3. What if R1 Sits on the Majority Side?

When P1's replica is eligible and wins majority votes, R1 promotes to take over P1's slots, restoring service on the majority side.

You must still assess **replication lag and lost ACKed writes**.

### 25.4. Never Force Both Halves into Two Live Clusters

Never run `CLUSTER RESET`, `FAILOVER TAKEOVER`, or manually tweak config epochs to "let both halves run" without split-brain prevention and reconciliation plans. For transactional data, correctness may require pausing writes until topology unifies.

## 26. Java/Jedis: Health Probe Observing CLUSTER INFO

Monitoring via `PING` alone is insufficient. A probe should fetch `CLUSTER INFO` from **every monitored node** and check explicit invariants.

Java example using Jedis against an authorized Redis Cluster endpoint. `Jedis.clusterInfo()` is illustrated for Jedis versions supporting it; verify your project's exact version and TLS/auth setup.

```java
import java.util.HashMap;
import java.util.Map;

import redis.clients.jedis.Jedis;

public final class RedisClusterHealthProbe {
    public record ClusterHealth(
            String state,
            int assigned,
            int healthy,
            int pfail,
            int fail,
            int knownNodes,
            int primaryCount) {

        public boolean fullyHealthy() {
            return "ok".equals(state)
                    && assigned == 16384
                    && healthy == 16384
                    && pfail == 0
                    && fail == 0;
        }

        public int unassigned() {
            return 16384 - assigned;
        }
    }

    private static Map<String, String> parse(String info) {
        Map<String, String> result = new HashMap<>();
        for (String line : info.split("\\r?\\n")) {
            if (line.isBlank()) {
                continue;
            }
            int idx = line.indexOf(':');
            if (idx > 0) {
                result.put(line.substring(0, idx), line.substring(idx + 1));
            }
        }
        return result;
    }

    private static int requiredInt(Map<String, String> info, String key) {
        String raw = info.get(key);
        if (raw == null) {
            throw new IllegalStateException("Missing metric: " + key);
        }
        return Integer.parseInt(raw);
    }

    private static ClusterHealth read(Jedis jedis) {
        Map<String, String> info = parse(jedis.clusterInfo());
        String state = info.getOrDefault("cluster_state", "unknown");

        return new ClusterHealth(
            state,
            requiredInt(info, "cluster_slots_assigned"),
            requiredInt(info, "cluster_slots_ok"),
            requiredInt(info, "cluster_slots_pfail"),
            requiredInt(info, "cluster_slots_fail"),
            requiredInt(info, "cluster_known_nodes"),
            requiredInt(info, "cluster_size")
        );
    }

    public static void main(String[] args) {
        // Authorized lab endpoint only.
        try (Jedis jedis = new Jedis("127.0.0.1", 7000)) {
            ClusterHealth h = read(jedis);

            System.out.println("state      = " + h.state());
            System.out.println("assigned   = " + h.assigned());
            System.out.println("unassigned = " + h.unassigned());
            System.out.println("healthy    = " + h.healthy());
            System.out.println("pfail      = " + h.pfail());
            System.out.println("fail       = " + h.fail());
            System.out.println("nodes      = " + h.knownNodes());
            System.out.println("primaries  = " + h.primaryCount());

            if (!h.fullyHealthy()) {
                System.err.println(
                    "Redis Cluster degraded or incomplete: investigate");
            }
        }
    }
}
```

### 26.1. fullyHealthy Is a Probe Condition, Not Every SLO

`fullyHealthy()` above is intentionally **strict**: true only when all slots are assigned, zero PFAIL/FAIL exist, and the node reports `ok`.

This checks **topology health**, not:
- Sufficient replicas per primary.
- Healthy AOF/RDB persistence.
- Non-saturated disk/memory/CPU.
- Per-shard read/write latency.
- Whether business logic tolerates partial availability.

Under `cluster-require-full-coverage no`, a Cluster can still serve **partially** when `fullyHealthy()` returns false. Separate "degraded" from "unavailable" instead of turning everything into 503.

### 26.2. Querying One Endpoint Is Not Enough

`Jedis` in the example connects **directly to one node** and does not aggregate every primary's view.

For production monitoring:
- Safely discover topology/seed endpoints.
- Collect `CLUSTER INFO` from all relevant primaries/replicas.
- Record timestamps and endpoints per sample.
- Compare slot maps/epochs across primaries.
- Alert when one node sees `fail` while another sees `ok`, indicating a possible partition.
- Never poll one node behind a load balancer and treat it as a whole-cluster check.

### 26.3. Using Read-Only Results for App Decisions

If only one replica failed while all slots keep serving, raise a degraded-HA alert without blocking traffic.

Conversely, if critical slots are unassigned or have a FAIL owner, transition the app into an **intentional degraded mode** rather than serving partial data as complete.

`CLUSTER INFO` is an input to orchestration; never mutate slot ownership inside a health check.

## 27. Java Client: Handling Topology Errors and Retries

A cluster-aware client (such as Jedis Cluster or Lettuce Cluster) should:
1. Initialize topology from seed nodes.
2. Learn slot→primary and replica mappings.
3. Route commands to the right node.
4. Follow `MOVED` to update the slot map when owners shift.
5. Follow temporary `ASK` during migration.
6. Use bounded backoff retries for transient errors like `TRYAGAIN`.
7. Classify `CLUSTERDOWN` and check cluster state before long retries.
8. Never blindly retry **non-idempotent** writes after timeouts.

### 27.1. Request-Handling Pseudocode

```java
// Pseudocode illustrating policy, not full compile-ready Jedis API.
Response executeRedis(Command command, Request request) {
    try {
        return clusterAwareClient.execute(command);
    } catch (CrossSlotException e) {
        // Key model bug; retries will not help.
        throw new BadKeyLayoutException(e);
    } catch (ClusterDownException e) {
        // Cluster down: trip circuit breaker and report degraded.
        metrics.clusterDown.increment();
        throw new DependencyUnavailableException(e);
    } catch (MovedOrAskException e) {
        // Cluster-aware clients normally handle redirects inside
        // the driver with a bounded redirect count.
        throw new RetryThroughClusterClientException(e);
    } catch (ConnectionTimeoutException e) {
        // Uncertain whether Redis executed the write command.
        // Only retry if the request has idempotency/reconciliation.
        return recoverUsingRequestId(request);
    }
}
```

Exception classes in the **pseudocode** are conceptual names, not compilable Jedis classes. Use your dependency's real exception hierarchy and distinguish socket errors, Redis replies, and sent requests.

### 27.2. Never Embed Cluster-Repair Commands in Request Paths

A failing `GET` API must never automatically execute:
- `CLUSTER SETSLOT`.
- `CLUSTER MEET`.
- `CLUSTER FAILOVER`.
- `redis-cli --cluster fix`.

Those belong to **authorized admin runbooks** and risk corrupting topology. HTTP handlers lack enough context to perform safe recovery.

### 27.3. Clients Must Reach Announced Endpoints

If Redis Cluster returns `MOVED 1234 10.10.0.5:7000` yet Java cannot reach that endpoint due to NAT/Kubernetes routing/TLS, the client loops on errors even while Redis is healthy.

Verify announce addresses, DNS/hostnames, and connectivity from application subnets to every Cluster data node.

## 28. Monitoring and Alerting by Severity

| Signal | Suggested severity | What to classify |
| --- | --- | --- |
| `cluster_state:fail` | High | Missing slots, failed owner, or lost majority |
| `cluster_slots_assigned < 16384` | High | Unassigned slots exist |
| `cluster_slots_fail > 0` | High | Slots belong to a FAIL node |
| `cluster_slots_pfail > 0` | Early warning | Suspected network/node trouble |
| Sudden drop in `cluster_known_nodes` | Medium/High | Topology membership or network change |
| Unexpected `cluster_size` change | Medium/High | Primary stopped holding slots / failover / reshard |
| Sustained `MOVED` bursts | Medium | Stale client slot cache or topology churn |
| `TRYAGAIN` spike during migration | Medium/High | Prolonged resharding, keys split across source/target |
| Client `CLUSTERDOWN` error rate | High | Direct user request impact |
| Cluster bus link `disconnected` | Early warning | Node-to-node network, announce, firewall |
| Missing or lagging replica | Medium/High | Degraded failover readiness / RPO |
| RDB/AOF failures | High | Risk of losing persistent data |
| Unreachable announced address | High for affected clients | Clients cannot reach owner after redirect |

### 28.1. Count Slots, Not Just Nodes

If a primary holding 5,000 slots goes FAIL, its impact must not be weighted the same as a non-slot-owning replica going FAIL.

Alerting should track:
- Unassigned slot count.
- FAIL/PFAIL slot counts.
- Slot-serving primary count.
- Healthy replicas per primary.
- Request error rates by slot/primary.
- Duration topology stays failed.
- Post-failover data reconciliation results.

### 28.2. Alerts Must Be Actionable

A vague "Redis cluster unhealthy" alert is insufficient. Include:

```text
Environment: production
Cluster: shop-redis-cluster
Observer node: redis-primary-2
Timestamp: 2026-11-29T09:15:00+07:00

cluster_state: fail
slots_assigned: 16384
slots_ok: 10923
slots_pfail: 0
slots_fail: 5461

Suspected owner: primary-1 (flag=fail)
Replica availability: investigate
Cluster bus links: investigate
Action: follow node-failure/failover runbook
```

Values above are **sample data**; never substitute for real observations. Never put secrets or sensitive data into alert messages.

## 29. Recovery Runbook: Classify Before Touching Topology

### Step 1 — Record Symptoms and Blast Radius

- When did the alert start?
- Are GETs, SETs, or both failing?
- Some slots or the whole keyspace?
- Which clients are failing, and from which network zones?
- Any recent deploys, cert rotations, network policy updates, or resharding/failovers?

If write timeouts or failovers occurred, flag **uncertain outcomes** for business reconciliation rather than immediately replaying everything.

### Step 2 — Collect Read-Only Data from Multiple Nodes

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
ROLE
INFO replication
INFO persistence
```

On older Redis, replace `CLUSTER SHARDS` with `CLUSTER SLOTS`.

Run `redis-cli --cluster check` if available. Save timestamps, endpoints, and outputs from each read.

### Step 3 — Calculate Slot Coverage and Locate Broken Owners

- `16384 - cluster_slots_assigned` = unassigned slots.
- `cluster_slots_fail` = slots on FAIL nodes.
- `cluster_slots_pfail` = slots on PFAIL nodes.
- `cluster_slots_ok` estimates slots whose owners are neither PFAIL nor FAIL.
- `CLUSTER NODES`/`SHARDS` pinpoint **the exact node** responsible for broken ranges.

Never rely on a single `cluster_state` value to decide data moves.

### Step 4 — Branch by Failure Type

**Branch A: Slots are genuinely unassigned.**

- Verify missing ranges and cluster creation/reshard history.
- Check whether those slots' data sits on an old node or mid-migration.
- Inspect slot ownership across primaries, config epochs, and backups.
- Plan reassignment to the right owner only after locating data and weighing risks.
- Never blindly assign gaps to an empty primary just to restore `ok`.

**Branch B: Slots assigned, yet owner node is FAIL.**

- Inspect Redis process, cluster bus, CPU/memory/disk, and connectivity.
- Check whether the owner's replica can win failover election.
- If failover occurred, verify the new owner and refreshed client slot maps.
- If failover cannot proceed, restore the old node or recover from backups via approved processes.

**Branch C: Majority unreachable / network partition.**

- Map which network groups can still communicate.
- Inspect firewalls, routes, announce endpoints, and cluster bus.
- Never force minority partitions into independent writable clusters.
- Consider pausing workflows unable to tolerate divergent data.
- Once networking heals, monitor cluster convergence and uncertain writes.

**Branch D: Interrupted resharding.**

- Identify source/destination, migrating/importing slots, and moved keys.
- Follow the official migration/reshard runbook with backups and rollback prepared.
- Never manually edit config epochs or clear migration states unverified.
- Afterward, confirm zero unwanted open slots remain.

**Branch E: Cluster is healthy, yet clients fail routing.**

- Check `MOVED`/`ASK`, client version, seed nodes, and slot cache.
- Inspect TLS/ACL/NAT/announce addresses.
- Refresh topology or reconnect with a cluster-aware client.
- Never touch Redis data or slot ownership when the bug is client-side.

### Step 5 — Execute Approved Recovery

Only perform admin-approved topology/data mutations with:

1. Confirmed root cause and scope.
2. Required data copies/backups.
3. Plan preventing slot ownership conflicts.
4. Client reconnection plan post-failover.
5. Rollback plan if recovery fails mid-way.
6. Designated owner tracking RPO/RTO and business impact.

If actual data diverged, fixing the cluster map is not enough: run **business reconciliation**.

### Step 6 — Verify All Post-Recovery Conditions

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO replication
INFO persistence
```

Confirm:
- `cluster_state:ok` across primaries.
- `cluster_slots_assigned:16384`.
- `cluster_slots_ok:16384` and `pfail=0`, `fail=0` when targeting full health.
- Zero unexpected slot gaps or overlaps.
- Replicas follow the right primaries with healthy syncs.
- Client connectivity to announced endpoints works.
- No lingering `CLUSTERDOWN`/`TRYAGAIN` errors.
- Synthetic reads/writes on **authorized test keys** succeed.
- Business data and earlier timed-out writes reconciled.

### Step 7 — Root-Cause Analysis and Prevention

- Why did the node fail? Disk, OOM, network, config, rolling update?
- Why couldn't the replica fail over if one existed?
- Were unassigned slots left behind by an unfinished reshard?
- Are cluster bus/NAT rules verified automatically before changes?
- Do clients cache stale slot maps for too long?
- Is per-primary and per-slot monitoring active?
- Has failover/restore been tested practically in an isolated environment?

## 30. Distinguishing L4, L7, and Business Health Checks

A Redis process can sit in this state:

```text
TCP port open
PING -> PONG
CLUSTER INFO -> cluster_state:fail
SET -> CLUSTERDOWN
```

Health checks therefore need multiple layers:

| Layer | Check | Detects | Misses |
| --- | --- | --- | --- |
| TCP/L4 | Connect to port | Reachable process/network | Slot coverage, per-key availability |
| Redis command | `PING` | Redis answers simple commands | Cluster state/slot map |
| Cluster control | `CLUSTER INFO` | Node-level state and slot counts | Some client/persistence issues |
| Topology | `CLUSTER SHARDS`/`NODES` | Owner ranges, node flags | End-to-end business correctness |
| Synthetic request | Read/write test keys across slots | Real data-path servability | Does not prove every key is intact |
| Business invariant | Order/event/idempotency checks | Business impact of incidents | Does not replace infra health |

### 30.1. Align Readiness with Application Policy

A cache tolerating partial availability may stay ready while the cluster is degraded. A transactional API needing all slots may choose **fail closed** when the cluster is incomplete.

Never configure readiness as "just `PING`" everywhere, yet also avoid auto-restarting every app pod just because one replica went PFAIL (which triggers cascading failures). Define clear degraded-mode policies.

### 30.2. Never Run Cluster-Mutating Commands in Readiness Probes

Health probes must be **read-only**. Automatically invoking `CLUSTER MEET`/`FAILOVER`/`RESET` on failed readiness makes recovery harder and destroys initial forensic evidence.

## 31. App Scenario: One Order Group Errors While Another Remains Readable

An e-commerce system stores orders by tag:

```text
prod:shop:order:{order42}:state
prod:shop:order:{order43}:state
prod:shop:order:{order44}:state
```

Suppose `order42`'s slot sits on primary A, `order43`'s on primary B, and `order44`'s on primary C (hypothetical).

### 31.1. Symptoms

- API fetching `order42` errors with `CLUSTERDOWN` or timeout.
- API for `order43` succeeds under partial-coverage mode.
- UI shows "order42 not found" if Java catches exceptions and returns `null`.
- Dashboards undercount orders because one shard stopped serving.

### 31.2. Mistake to Avoid

**Wrong:**

```java
try {
    return redis.get(orderKey);
} catch (Exception error) {
    return null; // Turns a cluster outage into "order does not exist."
}
```

This makes an infrastructure outage look identical to "no order exists."

### 31.3. Better Handling Policy

Separate:

- **Key absent in a healthy cluster:** genuine `not found`.
- **CLUSTERDOWN/owner unavailable:** return dependency/unavailable error (e.g., HTTP 503 per API contract).
- **Timeout after write:** outcome unknown; needs idempotency/reconciliation.
- **Stale replica read:** for sensitive state, read primary or authoritative source.
- **Partial coverage:** never present cross-shard aggregations as complete totals without an explicit "partial" flag.

For payments or fulfillment, Redis can act as a read model/cache while an authoritative store holds durable transactions.

### 31.4. Post-Recovery: Don't Just Test One GET

Verify:
1. Java clients route cleanly to the new owner.
2. `cluster_slots_ok` recovered across primaries.
3. New owner's replicas are active.
4. Timed-out orders exist at the right version.
5. Side-effecting events/transactions are reconciled.
6. Zero double processing from non-idempotent retries.

## 32. Common Design and Diagnostic Mistakes

| Mistake | Consequence | Proper understanding/fix |
| --- | --- | --- |
| "`PING` returned PONG so cluster is healthy." | Misses `cluster_state:fail` | Check `CLUSTER INFO` and slot map |
| "`cluster_slots_assigned=16384` means zero errors." | Misses `FAIL` owners | Check `slots_ok/pfail/fail` |
| "`cluster_slots_fail=0` means no issues." | May still have missing slots or lost majority | Check assigned, state, and networking |
| "`PFAIL` equals `FAIL`." | Misdiagnoses failover | PFAIL is suspicion, FAIL is confirmed |
| "`disconnected` node is definitely dead." | Confuses cluster bus fault with process crash | Inspect peer views and logs |
| "One replica dying downs the whole cluster." | Over-diagnosis | Replicas don't own slots; check primary coverage |
| "Primary majority guarantees all slots work." | Misses failed primary lacking eligible replica | Check failover and slot owners |
| "Empty slots don't need assignment." | Cannot create new keys in those slots | All slots need owners per policy |
| "Off-by-one on inclusive ranges." | False slot-gap alerts | Count both endpoints inclusively |
| "`CLUSTER KEYSLOT` returned N so slot N is healthy." | Confuses hashing with topology | Inspect SHARDS/SLOTS |
| "`MOVED` means a dead node." | Unnecessary Redis intervention | Refresh client slot map |
| "`ASK` is permanent new ownership." | Broken routing during reshard | ASK is temporary only |
| "`TRYAGAIN` equals `CROSSSLOT`." | Wrong retries/key edits | Separate migration transient from key layout |
| "`cluster-require-full-coverage no` fixes errors." | Silent partial results | It is purely an availability trade-off |
| "`cluster-allow-reads-when-down yes` gives strong reads." | Reads may be stale/missing | Reading while down adds no consistency |
| "Calling `CLUSTER SETSLOT` clears alerts." | Wrong owner without migrating data | Change topology only via runbooks |
| "Running `redis-cli --cluster fix` as a check." | Uncontrolled cluster mutations | Separate read-only check from mutating fix |
| "One passing test GET means all slots work." | Misses per-shard outages | Test full slot map and synthetic keys |
| "Changing `cluster-node-timeout` fixes firewalls." | Network fault persists | Fix networking/announce configs first |
| "Writing to replica after failover." | `READONLY` or divergent data | Cluster-aware clients locate the primary |
| "Retrying `INCR` endlessly on timeout." | Double counts | Use idempotency and reconciliation |
| "One primary's `CLUSTER INFO` speaks for everyone." | Misses network partitions | Poll multiple nodes with timestamps |
| "Healthy RDB/AOF means healthy slot map." | Two independent layers | Monitor persistence and cluster state separately |
| "Cluster guarantees ACKed writes survive failovers." | Data loss around crash time | Evaluate async replication/`WAIT`/`WAITAOF` and source of truth |

## 33. Production Checklist: Detecting and Resolving Invalid Clusters

1. **Understand 16,384 hash slots?** Every slot 0..16383 has a valid planned owner.
2. **Monitor `cluster_state` across multiple primaries?** Never just behind one load-balanced endpoint.
3. **Alert on `assigned < 16384`?** Indicates unassigned slots.
4. **Alert on `slots_fail > 0`?** Owners of those slots are FAIL.
5. **Early warning on `slots_pfail > 0`?** Check networking and heartbeats.
6. **Compare `slots_ok` vs. `assigned`?** Understand slot breakdown.
7. **Monitor `CLUSTER NODES` flags?** `fail?`, `fail`, `handshake`, `noaddr`, `disconnected`.
8. **Check `CLUSTER SHARDS`?** Redis 7+; fall back to `CLUSTER SLOTS` on older versions.
9. **Detect range gaps/overlaps?** Inclusive endpoint math.
10. **Check replicas per primary?** Don't just count `cluster_known_nodes`.
11. **Verify real cluster bus connectivity?** Firewalls, NAT, DNS, announced endpoints.
12. **Explicit `node-timeout` policy?** Neither hair-trigger nor sluggish.
13. **Understand majority?** Minority stops serving during partitions.
14. **Explicit full-coverage policy?** Decide intentionally whether partial availability is acceptable.
15. **Understand reads-when-down?** Never mistake stale reads for complete data.
16. **Classify `CLUSTERDOWN`/`MOVED`/`ASK`/`TRYAGAIN`/`CROSSSLOT`?** Never apply one retry strategy to all.
17. **Retry caps and circuit breakers?** Prevent retry storms during outages.
18. **Write idempotency?** Timeouts/failovers yield unknown outcomes.
19. **Authoritative store for critical data?** Redis Cluster never replaces financial transactions.
20. **Protect admin commands?** App services shouldn't mutate slot ownership.
21. **Backups before recovery?** Never assign slots blindly onto empty nodes.
22. **Inspect migration state?** Distinguish open migrating slots from unassigned slots.
23. **Runbook for FAIL nodes?** Check replicas, failover, recovery, and ACKed data.
24. **Runbook for slot gaps?** Verify ownership, key locations, and reshard history.
25. **Check data loss post-failover?** Reconcile orders/events/versions.
26. **Test multi-slot servability?** Not just `PING` or one key.
27. **Monitor persistence metrics?** Track each node's RDB/AOF individually.
28. **Log topology changes?** Epochs, node IDs, slot maps, MOVED, client reconnects.
29. **Safe partition testing?** Strictly in isolated labs.
30. **Rollback plan before mutations?** Covers new owners, data, and client routing.

## 34. Self-Assessment Questions

1. How many slots does Redis Cluster have, and what formula maps keys to slots?
2. Why isn't `cluster_slots_assigned=16384` enough to prove the Cluster is healthy?
3. If `cluster_slots_assigned=16284`, how many slots are unassigned?
4. With `cluster_slots_fail=5461`, what does that say about assigned slots?
5. How does `cluster_slots_pfail` differ from `cluster_slots_fail`?
6. Through what mechanism is `PFAIL` confirmed as `FAIL`?
7. Why might `CLUSTER NODES` show `disconnected` without the node being dead?
8. Does `cluster_size` count slot-serving primaries or total primaries+replicas?
9. When can `cluster_state` be fail despite a complete slot map?
10. Which Redis version introduced `CLUSTER SHARDS`?
11. Why must ranges in `CLUSTER SLOTS` count both endpoints inclusively?
12. Does `CLUSTER KEYSLOT` confirm a slot has a living owner?
13. How do `redis-cli --cluster check` and `--cluster fix` differ?
14. How do `MOVED` and `ASK` differ?
15. Why can a same-slot MGET still receive `TRYAGAIN` during resharding?
16. Does `CROSSSLOT` mean the Cluster is down?
17. When a slot-holding primary goes FAIL without an eligible replica, can the majority side replace it automatically?
18. What does `cluster-require-full-coverage no` change?
19. Does `cluster-allow-reads-when-down yes` guarantee fresh reads?
20. When a node answers PONG yet throws CLUSTERDOWN, what do you inspect first?
21. Why can retrying `INCR` after a timeout be wrong?
22. Why is assigning orphaned slots to an arbitrary primary dangerous?
23. If only one primary reports fail, why should you query other primaries?
24. Does a successful recovery guarantee zero ACKed writes were lost during failover?
25. How would you build per-slot alerts and runbooks to prevent business data loss?

## 35. Official References

- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): 16,384 slots, hash tags, gossip, PFAIL/FAIL, failover, epochs, and availability limits.
- Redis — [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/): `cluster_state`, `cluster_slots_assigned`, `cluster_slots_ok`, `cluster_slots_pfail`, `cluster_slots_fail`.
- Redis — [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/): node flags, link state, ownership, and migrating/importing annotations.
- Redis — [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/): structured topology and per-node health in Redis 7+.
- Redis — [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/): mapping slot ranges to primary/replicas.
- Redis — [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/): determining a key's hash slot.
- Redis — [CLUSTER COUNT-FAILURE-REPORTS](https://redis.io/docs/latest/commands/cluster-count-failure-reports/): inspecting gossip failure reports.
- Redis — [CLUSTERDOWN error](https://redis.io/docs/latest/develop/reference/errors/common/clusterdown/): checking cluster state, slot coverage, and availability flags.
- Redis — [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): cluster setup, `redis-cli --cluster check`, slot migration, cluster configs, and client routing.
- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): async replication, failover, and lost-ACKed-write risk.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): AOF/RDB, backups, and data recovery.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): connecting, client APIs, and Java Redis integration.

**Conclusion:** when Redis Cluster reports errors, never conclude "a node died" solely from `PING` or `cluster_state:fail`. Distinguish **unassigned slots**, **owners marked `PFAIL`/`FAIL`**, **nodes lacking majority**, and **clients holding stale topologies** using `CLUSTER INFO`, `CLUSTER NODES`, and `CLUSTER SHARDS`. `assigned=16384` alone does not guarantee servable slots; `cluster-require-full-coverage no` is merely a partial-availability policy, not a data repair tool. Recovery must rest on **evidence of ownership, replicas, networking, replication, and persistence**, executed via controlled admin runbooks, followed by verifying all 16,384 slots and reconciling business data post-failover.
