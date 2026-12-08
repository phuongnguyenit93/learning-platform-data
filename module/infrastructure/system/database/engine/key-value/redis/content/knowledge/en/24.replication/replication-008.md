# Requiring a Minimum Number of Replicas Before Accepting Writes

Redis is commonly deployed in a **primary–replica** model: the primary processes write commands and propagates changes to one or more replicas. This scales read capacity and sets the foundation for failover, yet Redis replication is fundamentally **asynchronous**. The primary can return `OK` to a client before a replica receives the change; if the primary fails at that exact moment, a write the application considered successful can still be lost.

Redis provides two configuration parameters to **narrow the window where writes continue without enough available replicas**:

```text
min-replicas-to-write <N>
min-replicas-max-lag <M>
```

When enabled, the primary **accepts write commands** only if at least `N` replicas are connected and have recently acknowledged replication status within `M` seconds. This mechanism is particularly useful to stop a network-isolated old primary from continuing to accept writes for a long time. However, it **is not per-command synchronous replication**, **is not quorum consensus**, and **does not guarantee every acknowledged write survives every failover**.

This lesson belongs to the **Replication** chapter of the Redis module. We will cover how Redis tracks replicas, setting write-gate thresholds, interpreting `NOREPLICAS` errors and metrics, trading availability against data safety, coordinating with `WAIT`/`WAITAOF`, Java application examples, and operational scenarios with Sentinel/Cluster.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why **replica count** and **replica lag** determine whether a Redis primary accepts writes.
- Configure `min-replicas-to-write` and `min-replicas-max-lag` via `redis.conf` or `CONFIG SET` in authorized environments.
- Distinguish a **connected replica**, an **eligible (good) replica**, and a **replica that has acknowledged a specific write**.
- Predict when a primary returns `NOREPLICAS`, when writes can resume, and why reads can still work.
- Analyze the trade-off between **write availability** and limiting data loss during network partitions.
- Compare the global minimum threshold with `WAIT` and `WAITAOF` on **the write's exact connection**.
- Read `INFO replication`, `ROLE`, `CONFIG GET`, and related monitoring signals.
- Design Java error handling when replicas are missing without breaking idempotency or blindly retrying.
- Test replica loss, lag exceeding threshold, reconnect, failover, and Redis Cluster scenarios.
- Build a controlled write-recovery runbook instead of reflexively disabling safety gates.

## 2. Redis Replication Model and the Data-Loss Window

In a typical configuration:

```mermaid
flowchart LR
    C["Write client"] -->|"SET / HSET / INCR"| P["Redis primary"]
    P -->|"Replication stream"| R1["Replica A"]
    P -->|"Replication stream"| R2["Replica B"]
    R1 -->|"Periodic replication offset ACKs"| P
    R2 -->|"Periodic replication offset ACKs"| P
```

A write command follows a logical sequence:

1. Client sends `SET order:101 paid` to primary.
2. Primary applies the change in memory.
3. Primary returns the write command reply normally.
4. Primary propagates commands/effects via the replication stream to replicas.
5. Replicas process the stream and periodically report their processed position via **replication offset**.

Replication transmission and client replies may happen close together or interleave in real time, yet **the primary by default does not wait for each replica to ACK a write before returning `OK` to the client**.

### 2.1. Why Can an ACKed Write Be Lost After Failover?

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Old primary
    participant R as Replica
    participant F as Failover controller
    C->>P: SET k v2
    P-->>C: OK
    Note over P,R: v2 has not reached replica yet
    P--xR: Link lost / primary dies
    F->>R: Promote replica
    Note over R: Replica may still hold v1
    C->>R: GET k
    R-->>C: v1 or stale value
```

This is a consequence of asynchronous replication, not a bug in `GET`. Even when a system has multiple replicas, without waiting for corresponding ACKs or if all up-to-date replicas lose that update, failover can lose data.

### 2.2. Replica Thresholds Only Bound Write Duration When Replicas Stop Responding

When a primary gets isolated from its replicas, Redis can keep accepting writes **during the interval before it detects a lack of eligible replicas**. Enabling the threshold causes it to stop accepting writes once the condition fails.

That is why Redis describes this as a **best-effort data-safety mechanism**: it shrinks the potential divergence window without erasing all risk of losing writes that already succeeded.

## 3. The Two Primary Configuration Parameters

In `redis.conf`:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

This is the example used by Redis documentation. Meaning:

| Parameter | Example | Meaning |
| --- | ---: | --- |
| `min-replicas-to-write` | `1` | Requires at least **1 eligible replica** for primary to continue accepting writes |
| `min-replicas-max-lag` | `10` | A replica must have a recent replication ACK/reply within the 10-second threshold |

If a primary has two replicas, yet both lose network or fail to ACK within the threshold window, the primary rejects write commands subject to this check.

### 3.1. Decision Rule

Conceptualized as:

```text
good_replicas = number of connected, online replicas
                with ACK recent enough per min-replicas-max-lag

if min-replicas-to-write > 0
   and good_replicas < min-replicas-to-write:
       reject writes with NOREPLICAS
else:
       accept writes according to other Redis checks
```

This is an **explanatory model**. Redis evaluates this on the primary using replica state and internal refresh cycles; do not treat the pseudocode above as a millisecond-exact contract for check ordering.

### 3.2. min-replicas-to-write = 0

```conf
min-replicas-to-write 0
```

A value of `0` **disables the minimum replica count constraint**. The primary does not reject writes solely because good replicas fell below a threshold; other causes like ACLs, `READONLY`, `OOM`, persistence errors, or Redis settings can still fail writes.

Never treat `0` as a "cure-all for write errors" without understanding the trade-off: it allows the primary to continue taking writes when **no up-to-date copy remains**, raising post-failover data-loss risk.

### 3.3. min-replicas-max-lag Is Measured in Seconds

```conf
min-replicas-max-lag 10
```

The `10` is **seconds**, not milliseconds and not the number of lagging commands.

Redis replicas periodically send ACKs to the primary reporting the replication stream position processed. The primary tracks the **timestamp of the latest ACK** to determine whether the replica is recent enough. `lag` here reflects **response age**, not a direct check of "on how many disks this specific write sits" or "how many entries behind the primary this replica is."

**Do not mechanically apply a 10-second threshold to every system.** Too small a threshold triggers false rejections under network/CPU jitter; too large lets an old primary keep taking writes longer during a partition.

### 3.4. A Recent ACK Does Not Mean the Offset Has Fully Caught Up

A replica can send a recent ACK while its replication offset still trails the primary due to transmission bottlenecks. `min-replicas-max-lag` checks **recency of responses**, not whether every replica already has the offset of **the command about to execute**.

If an app must know whether **a write just sent on its connection** reached replicas, consider `WAIT` after the write rather than relying solely on the global gate.

## 4. How Does a "Good Replica" Differ from a "Connected Replica"?

`connected_slaves:2` in `INFO replication` says **two listed replicas are connected** to the primary; it does not automatically ensure both finished syncing, have fresh ACKs, and count as eligible.

Different states:

| State | Eligible as Good Replica? | Why |
| --- | --- | --- |
| Replica online, fresh ACK | Yes | Meets minimum criteria |
| Replica disconnected | No | Primary receives no fresh ACKs |
| Replica just connected, full syncing | Not necessarily | Not yet ready/online per replication check |
| Replica online yet ACK stale | No | Exceeds `min-replicas-max-lag` |
| Replica ACK fresh yet offset trails primary | May count | Threshold does not wait for ACKs per new write |
| Replica serving slightly stale reads | Insufficient info | Read serving and good-replica eligibility are distinct concepts |

### 4.1. Why Not Use connected_slaves as the Final Answer?

Consider:

```redis
INFO replication
```

**Illustrative** sample output:

```text
# Replication
role:master
connected_slaves:2
slave0:ip=10.0.0.21,port=6380,state=online,offset=102400,lag=1
slave1:ip=10.0.0.22,port=6381,state=online,offset=99700,lag=12
master_repl_offset:103000
```

Assuming `min-replicas-max-lag 10`:

- `slave0` has `lag=1` second, qualifying as a fresh ACK.
- `slave1` has `lag=12` seconds, **failing** the 10-second threshold.
- Even though `connected_slaves=2`, here only **one** replica satisfies the lag condition.

With `min-replicas-to-write 1`, the primary keeps accepting writes; with `min-replicas-to-write 2`, it rejects writes due to insufficient eligible replicas.

**Do not treat illustrative tables as real test results:** those offsets, IPs, and lags are hypothetical. Production checks must also consider link status, initial sync, failover, and metric freshness.

### 4.2. Time Since Last ACK and Offset Gap Are Two Different Measurements

- `slaveN:...lag=...` in primary output indicates seconds since the last ACK reply.
- `master_repl_offset` and `slaveN:...offset=...` show replication stream positions.
- **Offset gap** is stream bytes, not business events or seconds behind.
- Timely ACKs with a widening offset gap can still warrant replication throughput alerts; minimum-replica gates do not cure every type of lag.

## 5. Configuring with redis.conf and CONFIG

### 5.1. Persistent Configuration in redis.conf

In the configuration file of a Redis instance serving as primary:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

In Redis managed via systemd, Docker, Kubernetes, or managed cloud services, the true configuration source may be a ConfigMap, Helm values, CLI flags, service policies, or provider parameters. **Never edit an unused `redis.conf` file** thinking the running process changed.

Verify on the live node:

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Expected output after applying the example config:

```text
min-replicas-to-write
1
min-replicas-max-lag
10
```

### 5.2. Runtime Changes with CONFIG SET

In an **authorized test Redis**, you can run:

```redis
CONFIG SET min-replicas-to-write 1
CONFIG SET min-replicas-max-lag 10
```

`CONFIG SET` applies settings at runtime and **does not automatically ensure persistence across restarts**. For durable changes, update the deployment-managed config source or use `CONFIG REWRITE` where permitted and appropriate.

**Never run `CONFIG SET` on a production primary just for a lab exercise**: changing thresholds can immediately halt application writes and break dependent services.

### 5.3. Ordered Rollout Procedure

A safer rollout sequence:

1. Inventory primaries, replicas, sites/availability zones, and Sentinel/Cluster status.
2. Read `INFO replication` on each primary; verify online replicas and ACK recency.
3. Measure normal ACK intervals, jitter, full resync duration, and network health.
4. Pick `N` and `M` matched to data goals and SLAs—not merely provisioned node counts.
5. Configure alerts before or alongside enabling the gate.
6. Test in staging, deliberately disconnecting replicas to verify behavior.
7. Roll out under a change plan with an explicit config rollback path.
8. Verify parameters across **every node eligible to become primary after failover**.

### 5.4. Legacy Parameter Names

Older Redis docs/configs may show `min-slaves-to-write` or `min-slaves-max-lag`. Modern guides use **`min-replicas-to-write`** and **`min-replicas-max-lag`**. When upgrading, check compatibility against your running Redis version rather than mixing old/new names blindly.

## 6. When Does the Primary Return NOREPLICAS?

When the minimum good-replicas condition is unmet, the Redis primary rejects constrained write commands with a typical error:

```text
(error) NOREPLICAS Not enough good replicas to write.
```

This is an **intentional data-safety protection error**, not a syntax error in `SET` or a missing Redis key.

### 6.1. One-Replica Example

Configuration:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

When replica A is connected and sending ACKs steadily, the primary accepts:

```redis
SET demo:replication:order:101 paid
```

If A loses connection or fails to ACK for too long, the primary transitions to having zero good replicas. Once the shortfall is detected:

```redis
SET demo:replication:order:102 paid
```

receives `NOREPLICAS`. That write **was not accepted** at that moment.

### 6.2. READs Can Still Work

When the primary rejects writes due to insufficient good replicas, read commands such as:

```redis
GET demo:replication:order:101
INFO replication
PING
```

can continue executing per normal rules and permissions. **The system is in degraded write mode, not necessarily completely down.**

However, a replica serving reads may return stale data due to lag, and other commands carry their own constraints. Do not conclude "everything reads fine" from `PING` alone.

### 6.3. NOREPLICAS vs. READONLY, OOM, and MISCONF

| Error / Symptom | Typical Meaning | Investigation Path |
| --- | --- | --- |
| `NOREPLICAS` | Primary lacks enough good replicas per config | `INFO replication`, links, lag, N/M |
| `READONLY` | Client sent write to read-only replica | Routing / role / client failover |
| `OOM command not allowed` | Memory limit and write command | `INFO memory`, `maxmemory` |
| `MISCONF` (RDB-related) | Redis cannot persist as configured | `INFO persistence`, disk/permissions |
| Timeout / connection reset | No reply within wait window | Network, server; write state **may be unknown** |

Because recovery differs for each, Java must distinguish error codes rather than treating every exception as "Redis unavailable."

## 7. N/M Scenario Table and Trade-Offs

Assume every replica in the example is online and lag numbers represent **measurement snapshots**.

| Replica A Lag | Replica B Lag | N | M (sec) | Good Replicas | Can Primary Accept Writes? |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1s | 2s | 1 | 10 | 2 | Yes |
| 1s | 12s | 1 | 10 | 1 | Yes |
| 1s | 12s | 2 | 10 | 1 | **No** |
| Disconnected | 2s | 1 | 10 | 1 | Yes |
| Disconnected | 12s | 1 | 10 | 0 | **No** |
| Disconnected | Disconnected | 0 | 10 | 0 | Constraint disabled |
| 1s | 2s | 3 | 10 | 2 | **No** |

**Never interpret good replica counts as consensus votes.** This is a health/ACK gate for accepting writes, not a quorum commit in a Raft-style consensus system.

### 7.1. Does a Larger N Increase Safety or Reduce Availability?

Suppose a primary has **two replicas**:

- `N=1`: writes continue when one replica is lost; safer than zero replicas, though asynchronous replication risk remains.
- `N=2`: requires both replicas healthy; if either lags, writes halt → **lower write availability**.
- `N=0`: disables this mechanism; primary accepts writes even when no replica responds.

No value of `N` is **optimal for all workloads**. The trade-off lies between **continuous write availability when one replica fails** and **limiting the risk of writes existing solely on the primary**.

### 7.2. Choosing Small vs. Large M

- Small `M`: detects unresponsive replicas sooner; more prone to false write rejections from network jitter, GC/CPU pauses, or resyncs.
- Large `M`: reduces false alarms from brief blips, yet lets an isolated primary accept writes longer when replicas are genuinely gone.

`M=10` is a learning starting point, not a universal recommendation for financial transactions or every network topology.

### 7.3. Setting N Higher Than Actual Replica Count

Setting `min-replicas-to-write 3` on a system with at most two replicas configures the primary to **never qualify to accept writes** while the gate is active. Do not mistake this setting for "use three if three exist, otherwise scale down automatically."

## 8. Timeline During a Network Partition

Suppose primary P has one replica R, configured with `N=1, M=10`:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary P
    participant R as Replica R
    C->>P: SET k v1
    P-->>C: OK
    P->>R: Replication stream
    R-->>P: ACK offset
    Note over P,R: Network partition begins
    C->>P: SET k v2 (while prior ACK is still fresh)
    P-->>C: May return OK
    Note over P: M seconds pass with no new ACK
    C->>P: SET k v3
    P-->>C: NOREPLICAS
```

Note:

- Write `v2` **can be accepted** before the previous ACK ages out; if the replica is promoted without `v2`, that change can be lost.
- When `v3` receives `NOREPLICAS`, that write is rejected by the gate before being accepted on the primary.
- When the network heals and sufficient good ACKs resume, the primary can accept writes again — **which does not automatically reconcile conflicting histories across primaries**.
- If Sentinel/Cluster already switched roles, applications must switch to the right endpoint rather than continuing to write to the old primary just because TCP stays open.

### 8.1. Why Does This Condition Not Prevent Split-Brain Completely?

In Sentinel-managed failover, one network partition might still reach old primary P while the other promotes a new primary. Redis does not use N/M thresholds to implement a **per-write consensus protocol**; the old primary can still return `OK` within its recent ACK window or under asymmetric partition scenarios.

When topology heals, the old primary's diverged branch may be discarded to resync from the new primary; some writes clients saw succeed are still lost. Therefore, the gate only **reduces duration and blast radius**, never promising zero data loss.

## 9. WAIT: Distinct from the Minimum-Replicas Gate

If an application needs to wait for **commands already sent over the same connection** to be confirmed by replicas up to a specific replication offset, Redis provides:

```redis
WAIT numreplicas timeout
```

Example:

```redis
SET demo:replication:payment:101 captured
WAIT 1 1000
```

**Both commands must go over the exact same client connection** so `WAIT` tracks the connection's prior writes. `WAIT 1 1000` asks to wait up to 1,000 milliseconds for at least one replica to confirm the replication offset covering those writes.

### 9.1. WAIT Results

`WAIT` returns an **integer** equal to the number of replicas that ACKed, even on timeout:

```text
SET -> OK
WAIT 1 1000 -> 1     # met requirement of one replica ACK
```

Or:

```text
SET -> OK
WAIT 1 1000 -> 0     # insufficient replica ACKs before deadline
```

`WAIT` returning `0` **does not prove `SET` was canceled or rolled back**. `SET` may already have applied on the primary; replicas may simply be slow, missing ACKs, or un-updated.

### 9.2. How Does the Global Threshold Differ from WAIT?

| Characteristic | `min-replicas-to-write` + `max-lag` | `WAIT` |
| --- | --- | --- |
| Configured where | Primary/server | Called by client after writes |
| Scope | Blocks accepting writes based on replica health | Waits for offset ACK of **prior writes on connection** |
| Waits per write before primary replies to write? | **No** | Client explicitly waits after write |
| Criterion | Number of online/fresh-ACK replicas | Number of replicas that ACKed required offset |
| Result when unmet | Write returns `NOREPLICAS` | `WAIT` returns **actual ACK count** on timeout |
| Rolls back prior write when replicas lack? | Write rejected at gate before acceptance | **No** |
| Guarantees AOF fsync? | No | **No** |
| Strong consistency / consensus? | No | No |

### 9.3. Do Not Place WAIT Inside MULTI or Lua Expecting It to Block

When `WAIT` is called in a non-blocking context such as `MULTI` or Lua/Functions, Redis does not wait normally; it immediately returns whatever ACK count currently exists per corresponding semantics (broadly enforced across non-blocking contexts since Redis 7.0).

Instead of:

```redis
MULTI
SET demo:k v
WAIT 1 1000
EXEC
```

thinking the transaction waits for ACKs inside, execute `WAIT` **after `EXEC` on the same connection**, checking both each `EXEC` result and `WAIT`'s replica count.

### 9.4. WAIT Timeout Is Also a Tricky Business State

Suppose the app requires 2 replicas:

```redis
SET demo:replication:task:41 done
WAIT 2 2000
```

If `WAIT` returns `1`, the write may exist on the primary and one replica. The app should record **desired replication acknowledgement level not met**, rather than blindly resending `SET`/`INCR` as if the initial write never ran.

Especially with `INCR`, `LPUSH`, `XADD`, or point deductions, blind retries cause duplicate effects. Use operation IDs, idempotency, or reconciliation against an authoritative store.

## 10. WAITAOF: Waiting for Durable AOF Writes, Not Just Replication ACKs

Since Redis **7.2**, `WAITAOF` can wait for writes on the current connection to be **fsynced to AOF** on local Redis and/or a number of replicas:

```redis
WAITAOF numlocal numreplicas timeout
```

Parameters:

| Parameter | Domain / Unit | Meaning |
| --- | --- | --- |
| `numlocal` | `0` or `1` | Whether local Redis must fsync prior writes to AOF |
| `numreplicas` | Non-negative integer | Number of replicas required to confirm AOF fsync |
| `timeout` | Milliseconds | Maximum wait time; `0` means unlimited |

Example targeting fsync only on an AOF-enabled primary:

```redis
SET demo:replication:aof:101 v1
WAITAOF 1 0 2000
```

`WAITAOF` replies with a **two-integer array**, for example:

```text
1) (integer) 1   # local Redis fsynced
2) (integer) 0   # replicas fsynced
```

To require AOF on both primary and **one** replica:

```redis
SET demo:replication:aof:102 v2
WAITAOF 1 1 2000
```

For this request, `[1,1]` indicates both targets were met; `[1,0]` indicates local fsynced while the one-replica requirement timed out.

### 10.1. Prerequisites

- `WAITAOF` is available only on supported Redis versions, starting at Redis 7.2.0.
- Never call it on a replica expecting it to act like a primary.
- `numlocal=1` requires local Redis to have **AOF enabled**, otherwise Redis rejects it.
- Must use **the same connection** as the awaited writes, like `WAIT`.
- When called in non-blocking contexts like `MULTI`/scripts, Redis does not wait normally.
- Even when meeting targets, `WAITAOF` **does not create strong consensus** and does not eliminate all failover data loss.

### 10.2. Comparing the Three Protection Layers

| Tool | What Is Checked / Awaited? | Auto-Rollback If Unmet? | Limits |
| --- | --- | --- | --- |
| `min-replicas-to-write` + `max-lag` | Sufficient good replicas **before accepting write** | Write rejected when gate unmet | Does not wait for offset ACK on new write |
| `WAIT` | Replicas ACKed offset containing connection's prior writes | No | ACK does not mean AOF fsynced |
| `WAITAOF` | Local/replicas confirmed AOF fsync of prior writes | No | Insufficient for consensus / zero-loss failover |

**Latency note:** `WAITAOF` can wait on disk and replicas, so measure workload P95/P99 if applied to every write. Never set `timeout=0` on low-latency API paths that could hang indefinitely if a replica goes offline.

### 10.3. Do Not Confuse WAITAOF with BGSAVE

`WAITAOF` relates to **AOF fsync**; it does not trigger an RDB snapshot via `BGSAVE`. Nor is it `WAIT` "with a longer name." If an app uses RDB only without AOF, requesting local fsync via `WAITAOF 1 ...` is invalid.

## 11. Sentinel: Limiting Writes on an Isolated Primary

Redis Sentinel detects failures, monitors primaries, and orchestrates failover per Sentinel quorum/policy. **Sentinel quorum** governs health/failover decisions; it **differs** from `min-replicas-to-write`, which a Redis primary checks when accepting writes.

Example topology:

```mermaid
flowchart TB
    A["Java application"] --> P["Primary P"]
    P --> R1["Replica R1"]
    P --> R2["Replica R2"]
    S1["Sentinel S1"] -.-> P
    S2["Sentinel S2"] -.-> P
    S3["Sentinel S3"] -.-> P
    S1 -.-> R1
    S2 -.-> R2
```

### 11.1. Partitions Make Both Sides See Different Views

Suppose network partition A holds old primary P and some clients, while partition B holds Sentinels and an eligible replica. Briefly:

- Clients in A keep sending writes to P.
- Sentinels in B may drive failover to R1.
- P does not yet know roles changed and can still return `OK` while the write gate holds.
- When the network heals, P normally becomes a replica of the new primary and updates exclusive to P can be discarded.

`min-replicas-to-write 1` and `min-replicas-max-lag 10` help P **stop accepting writes** once old replica ACKs expire, shrinking the duration an isolated primary stays writable.

### 11.2. Why Is This Only a Mitigation?

The N/M threshold does not solve:

- The window before ACK loss is detected.
- Asymmetric network paths or complex topologies.
- One replica still ACKing the old primary while another group promotes a new primary.
- Writes acknowledged earlier that had not reached the elected replica.
- Clients failing to discover the new primary promptly after failover.

Therefore, never describe Redis + Sentinel as a strong quorum-commit database simply because `min-replicas-to-write` and Sentinels are present.

### 11.3. After Failover, Inspect Thresholds on the New Primary

When a replica is promoted, it becomes the writable primary. Operators must verify:

```redis
INFO replication
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Ensure parameters are configured **consistently across all nodes eligible for promotion**, not merely on the initial primary at deployment time. Too high an `N` on a newly promoted primary can render the whole cluster **unwritable right after failover** while remaining replicas are still re-pointing or full resyncing.

## 12. Redis Cluster: Thresholds Apply per Primary/Shard

Redis Cluster distributes keys by **hash slot** across multiple primaries. Each primary can have its own replicas.

```mermaid
flowchart TB
    C["Cluster client"] -->|"hash slots group A"| P1["Primary P1"]
    C -->|"hash slots group B"| P2["Primary P2"]
    P1 --> R1["Replica P1-R1"]
    P2 --> R2["Replica P2-R1"]
```

If P1 has `min-replicas-to-write 1` and R1 stops ACKing, P1 can reject writes for keys in P1's slots. Meanwhile P2 continues accepting writes normally if P2's replicas qualify.

### 12.1. There Is No Cluster-Wide "Good N"

- Each primary evaluates only replicas **in its own replication topology**.
- `min-replicas-to-write 1` on P1 does not let P1 count a replica belonging to P2.
- `INFO replication` must be read on **the primary owning the relevant slot**.
- Cluster-aware clients route and retry across topology updates, yet cannot turn P2's replica into a copy of P1's slots.

### 12.2. Re-Check After Promotion or Resharding

When Cluster switches primaries or replicas sync data, good replica counts can shift temporarily. Setting `N` equal to the theoretical replica count with zero headroom during syncs can cause wider write rejections than intended.

Consider together:

- Acceptable data-loss boundaries.
- Replicas per shard and failure domains.
- Tolerance for losing one or two replicas.
- Full sync duration, partial sync, and replication backlog.
- Configuration on promotable nodes.
- Monitoring `NOREPLICAS` per shard, not just one endpoint.

### 12.3. WAIT in Redis Cluster Needs the Exact Connection to the Exact Primary

`WAIT` tracks prior writes **on the same connection**. In Cluster, if a Java API sends a write through a cluster client wrapper and then calls `WAIT` on another connection or primary, that call **does not automatically wait for the preceding write**.

Some Java Redis clients omit `WAIT` or `WAITAOF` on cluster-level APIs because there is no single cluster-wide replication offset. Check your library and how to access **the connection/node owning the write**; never build an ungrounded "cluster-wide WAIT" abstraction.

## 13. Different Types of Lag Must Be Measured Separately

The word "lag" can refer to several distinct metrics:

| Practical Name | Measured By | Meaning |
| --- | --- | --- |
| ACK recency / `slaveN lag` | Seconds since replica's last ACK in primary's `INFO replication` | Directly evaluated against `max-lag` threshold |
| Offset gap | `master_repl_offset - slaveN.offset` within same replication history | Uncaught-up stream bytes; not seconds |
| Client-observed read staleness | Reading key/version across primary and replica | How stale replica data is in business terms |
| Network RTT | Ping/network telemetry | Packet transit time; not equal to ACK recency |
| Full sync duration | Replication metrics/logs | Time needed to load initial snapshot |
| AOF fsync lag | Persistence/`WAITAOF` metrics | How far writes are persisted to disk |

### 13.1. Replica ACKs Every Second Do Not Mean N/M Runs to the Millisecond

Redis replicas send ACKs periodically, and the primary evaluates thresholds over time. Real systems have scheduling, network jitter, and internal check loops.

**Never write tests** asserting "disconnect replica at T=0, and at exactly T=10,000 ms the first write must return `NOREPLICAS`." Measure transitions within an acceptable window and verify actual state rather than pinning tests to exact milliseconds.

### 13.2. A Replica Sending Fresh ACKs Can Still Be Megabytes Behind

Suppose:

```text
Primary master_repl_offset:       8,000,000
Replica A offset:                 7,100,000
Replica A lag:                    1 sec
```

The replica still ACKs recently yet trails by 900,000 bytes. `min-replicas-max-lag 10` does not require matching offsets. If offset gap grows continuously, investigate network bandwidth, CPU, disk/I/O, write throughput, and backlog.

`WAIT` helps verify how many replicas received a specific write, yet still does not create strong consistency across failovers.

## 14. Java Jedis: Writing and Waiting for ACKs on the Same Connection

Example using `Jedis.waitReplicas(int replicas, long timeout)` supported in many Jedis versions. Since `WAIT` relies on the **connection's replication offset**, the program keeps the exact same `Jedis` object to send `SET` and then wait.

```java
import redis.clients.jedis.Jedis;

public final class ReplicationWaitExample {
    public static void main(String[] args) {
        String key = "demo:replication:java:order:101";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Must be connected directly to the right primary.
            String result = jedis.set(key, "paid");
            if (!"OK".equals(result)) {
                throw new IllegalStateException("Unexpected SET result");
            }

            // Redis WAIT 1 1500: same connection that ran SET.
            long acknowledged = jedis.waitReplicas(1, 1500L);
            if (acknowledged < 1L) {
                // SET may HAVE EXECUTED. Never re-run SET/INCR blindly.
                throw new IllegalStateException(
                    "Write accepted; replica ACK target not reached");
            }

            System.out.println(
                "SET accepted; acknowledged replicas=" + acknowledged);
        }
    }
}
```

Key takeaways:

- `SET` runs on primary; `WAIT` is a **separate post-write check**.
- If `SET` returns `NOREPLICAS`, Java throws before reaching `WAIT` in this flow.
- If `WAIT` returns less than target, that **does not roll back `SET`**.
- On timeout/network loss during `SET` or `WAIT`, write execution state may be **unknown from the app's perspective**.
- Never reuse a connection interleaved by other threads; lease a dedicated connection for any logical operation needing contiguous connection context.

This example uses unauthenticated localhost solely for learning. Production needs Sentinel/Cluster discovery, TLS, authentication, timeouts, pooling, retry policies, and monitoring. Verify your project's Jedis version API before use.

### 14.1. Separating NOREPLICAS from Unknown Outcomes

A basic approach:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisDataException;

public final class SafeWriteGateExample {

    public static enum WriteOutcome {
        ACCEPTED,
        REJECTED_INSUFFICIENT_REPLICAS
    }

    public WriteOutcome updateState(String key, String value) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.set(key, value);
            return WriteOutcome.ACCEPTED;
        } catch (JedisDataException e) {
            // Classify only explicit write-gate rejections returned by Redis.
            String message = e.getMessage();
            if (message != null && message.startsWith("NOREPLICAS")) {
                return WriteOutcome.REJECTED_INSUFFICIENT_REPLICAS;
            }
            throw e;
        }
    }
}
```

This is a simple example of **classifying explicit Redis server error replies**, not a complete failover/retry implementation. Libraries/proxies can wrap messages differently; production code should rely on your chosen client's error codes/exception taxonomy rather than parsing arbitrary untyped text.

Specifically:

- `NOREPLICAS`: Redis **returned the write-gate rejection**, so the app knows the call was not accepted under the gate rule.
- **Lost reply/timeout**: cannot conclude the write never ran; never classify this into `REJECTED_INSUFFICIENT_REPLICAS`.
- If a business API returns HTTP `503 Service Unavailable` due to insufficient replicas, clients need controlled retries and request IDs for non-idempotent operations.
- Never alter Redis config inside an exception handler just to "boost success rate."

### 14.2. Why Not Use Connection Pools Carelessly with WAIT?

Conceptually wrong:

```text
connection A: SET k v
connection A returned to pool
connection B: WAIT 1 1500
```

`WAIT` on B does not necessarily track the replication offset from `SET` on A because Redis scopes write offsets per connection.

Proper approach: borrow a single connection, send writes, send `WAIT`/`WAITAOF`, check results, and only then return the connection to the pool. With managed Cluster clients, verify whether the API guarantees same-node/same-connection affinity.

### 14.3. Java Should Treat ACK Counts as a Quality Level, Not a Retry Trigger

An application-level result can distinguish:

```text
WRITE_REJECTED_NOREPLICAS
WRITE_APPLIED_ACK_TARGET_REACHED
WRITE_APPLIED_ACK_TARGET_NOT_REACHED
WRITE_OUTCOME_UNKNOWN_TRANSPORT
```

In systems requiring certainty, operation IDs and ledgers may need durable storage for reconciliation; never turn a timeout directly into a fresh side-effecting write.

## 15. When Availability Outweighs Replication Safety

Not all Redis data requires the same policy:

| Data | When Replicas Are Lost, What Should Win? | Suggestion |
| --- | --- | --- |
| Rebuildable cache | Write availability/latency | May omit min-replicas if cache loss causes no wrong data |
| Partially recoverable sessions/carts | Depends on SLA and UX risk | Weigh N/M, persistence, and re-login/recovery flows |
| Non-strict analytics counters | Tolerates minor data loss | Weigh halting writes vs. losing events |
| Business-impacting quotas/points | Needs stronger safety | Needs authoritative DB/ledger beyond async replication |
| Payments/invoices needing exact accuracy | Never rely on Redis replication alone as payment proof | Transactional database and durable ledger |

The N/M threshold is a data-safety tool, yet shifts some **data-loss** risk into **write unavailability**. Choices must reflect business SLOs/RPOs, not merely configuration names that sound safer.

### 15.1. Appropriate API Response Patterns

When the backend hits `NOREPLICAS`:

- Log errors with correlation ID, Redis shard, good replica count, and lag state.
- Return a service-temporarily-unwritable status; never fake success replies.
- Never silently write to a read-only replica or another primary that does not own the key.
- For events deferrable to later processing, persist them into a durable queue/outbox capable of ordered/ID-based retries.
- Enable **degraded mode** only if explicitly designed, e.g., skipping cache invalidation or falling back to the primary database.

An application can keep serving reads while the Redis write gate blocks, while reporting accurate business status without misleading users into thinking changes were saved.

### 15.2. Should You Lower N During an Incident?

Lowering `min-replicas-to-write` or disabling it with `0` can **restore write acceptance**, at the cost of accepting writes without up-to-date copies. This makes sense only if on-call engineers clearly understand:

1. Which data is affected and allowed RPO.
2. Whether the primary has independent persistence active.
3. Whether Sentinel/Cluster could fail over to a staler replica.
4. How many copies are lost and estimated recovery time.
5. Whether backups/outbox/replay from another source of truth exist.

Never auto-lower the gate via cron/jobs when `NOREPLICAS` occurs. If the system requires **zero lost transactions**, blocking writes may be the safer state.

## 16. Metrics to Monitor on Primary and Replicas

Enabling `min-replicas-to-write` without metrics/alerts leaves ops blind when the app starts hitting `NOREPLICAS`.

### 16.1. On the Primary

```redis
INFO replication
INFO stats
INFO memory
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Key metrics to watch:

| Metric | Purpose | Note |
| --- | --- | --- |
| `role` | Verify endpoint is truly primary | Role can change across failovers |
| `connected_slaves` | Listed replicas | **Not always equal to good replica count** |
| `slaveN.state` | Online, syncing, or other state | Non-online replicas may not qualify |
| `slaveN.lag` | ACK age in seconds | Compare to `min-replicas-max-lag` |
| `slaveN.offset` | Stream offset ACKed by replica | Compare to `master_repl_offset` |
| `master_repl_offset` | Current primary offset | Not a timestamp |
| `repl_backlog_size` | Configured replication backlog size | Crucial for partial resync |
| `sync_full` / `sync_partial_ok` / `sync_partial_err` | Full/partial sync rates by version | Repeated full syncs cause lag |
| `min-replicas-to-write` | Write gate N | Can differ across nodes |
| `min-replicas-max-lag` | Write gate M (seconds) | Not milliseconds |
| Application `NOREPLICAS` rate | Rate of rejected writes | Redis may not expose counters for every error type |

### 16.2. On the Replica

```redis
INFO replication
ROLE
```

Common fields on a replica:

```text
role:slave
master_host:10.0.0.10
master_port:6379
master_link_status:up
master_last_io_seconds_ago:1
master_sync_in_progress:0
slave_repl_offset:...
slave_read_repl_offset:...
```

`slave` still appears in protocol/metric names for backwards compatibility even though modern docs say **replica**. Never rename `role:slave` to `role:replica` in parsers without checking your exact Redis version's output.

During investigation:

- `master_link_status:down`: replica cannot maintain its link to primary.
- `master_sync_in_progress:1`: replica is syncing dataset from primary.
- High `master_last_io_seconds_ago`: may indicate connectivity/traffic issues.
- Large or growing offset gap: replication cannot keep up.

A replica reporting link `up` **does not prove the primary accepts writes**: N may exceed available replicas or other replicas may be lagging.

### 16.3. Early Alerts Before NOREPLICAS

Example primary with two replicas, N=2, M=10:

```text
Warning:
  replica A lag approaches 7 seconds
  or replica B loses link

Critical:
  good replicas < 2
  or application begins receiving NOREPLICAS

Incident:
  primary unwritable longer than SLO
  or failover occurred with confirmed data loss
```

The `7 seconds` alert threshold is purely illustrative—warning **before** M=10—not a Redis default. Set thresholds per environment jitter and M size.

### 16.4. Never Treat a One-Second Snapshot as Long-Term Truth

`INFO replication` reflects state at the exact query moment. Between scrapes, replicas can connect/drop or ACKs can delay.

Store time-series history including N/M, per-replica `lag`, offset gaps, `NOREPLICAS` errors, and failover timestamps. A single snapshot rarely explains a write error from 30 seconds prior.

## 17. Runbook When the System Returns NOREPLICAS

An incident response workflow in seven steps:

### Step 1 — Separate Server Rejections from Network Errors

Check application logs:

```text
requestId = req-3005
operation = reserveInventory
redisError = NOREPLICAS Not enough good replicas to write.
redisNode = redis-primary-A
```

Seeing `NOREPLICAS` from Redis means a **structured error reply**. Seeing only a timeout must not be classified as `NOREPLICAS` or assumed not to have written.

### Step 2 — Verify Role and Configuration

On the node receiving writes from the app:

```redis
INFO replication
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Check:

- Is this the current primary for the key/shard?
- Are N/M at expected values or drifted?
- How many replicas are online, and are their ACKs recent?

### Step 3 — Inspect Missing or Lagging Replicas

On each replica:

```redis
INFO replication
ROLE
```

Check primary connection, resync progress, CPU, memory, disk, network, replication backlog, and auth/ACL error logs. A replica failing to authenticate due to a wrong `masterauth` password also costs you a good replica.

### Step 4 — Check for Failover or Partition

With Sentinel, inspect failure-detection events, promotions, primary changes, and Sentinel quorum state. With Redis Cluster, inspect slot/role topology with cluster admin tools—never manually promote via `REPLICAOF NO ONE` when managed by an orchestrator.

### Step 5 — Recover Replicas or Network First

Prioritize fixing:

- Crashed, OOM-killed, or unstarted replica processes.
- Network/firewall/security groups between primary and replicas.
- Disk capacity/IOPS throttling the replica.
- Replication ACL permissions/passwords.
- DNS/NAT/announce addresses routing replicas to wrong endpoints.
- Prolonged full resyncs due to large datasets or small backlogs.

Wait until replicas return online and send fresh ACKs to qualify as good replicas—not merely when TCP port 6379 opens.

### Step 6 — Evaluate Whether Degraded-Write Mode Is Needed

If replica recovery will take long and the business cannot wait, accountable owners may **conditionally approve** lowering N on affected primaries.

Before acting, document:

1. Data-loss risk if the primary dies or fails over.
2. Duration of exception and target time to restore the gate.
3. Which data types are impacted.
4. Whether backups/ledgers/outbox can reconstruct changes.
5. Who approved and who owns post-incident reconciliation.

### Step 7 — Verify and Restore Standard Settings

Once replicas recover:

- Inspect `INFO replication`, confirming good replicas >= N.
- Run a **non-business test write** on an authorized test key through a real Java flow.
- Confirm replicas catch up offsets; use `WAIT`/`WAITAOF` if SLA requires.
- Confirm application stops receiving `NOREPLICAS`.
- Reconcile failed/unknown-outcome requests.
- If N was temporarily lowered, **restore the target value and verify across all primaries**.

## 18. Lab: Configuring Two Replicas and Testing the Write Gate

Steps below apply strictly to an **isolated test Redis**; disconnecting replicas, modifying `CONFIG`, or inducing partitions **must never be done directly on production**.

Assume:

```text
Test primary P: port 6379
Test replica R1: port 6380
Test replica R2: port 6381
```

Replicas are attached to P via bootstrap/test tooling. When creating a temporary topology in an authorized lab, the replication setup command is typically:

```redis
REPLICAOF 127.0.0.1 6379
```

This command **must run on the test replica**, never on a production primary. Changing upstream can cause a replica to resync and replace its prior dataset; avoid running it on instances holding data to keep.

### 18.1. Read Baseline State

On P:

```redis
INFO replication
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Ensure `connected_slaves` shows R1/R2 and `slave0`/`slave1` lines report `state=online` with small ACK lag. If a replica is full syncing, wait until online before testing writes.

### 18.2. Configure N=2, M=10

On **test P**:

```redis
CONFIG SET min-replicas-to-write 2
CONFIG SET min-replicas-max-lag 10
```

Write demo key:

```redis
SET demo:replication:lab:1 alive
```

When both R1 and R2 are good, the command succeeds.

### 18.3. Disconnect One Replica

In the test environment, use your orchestrator (Docker Compose/test harness or service manager) to **pause R2** or simulate network loss between P and R2. Do not run destructive network commands on production hosts.

After the replica state misses the threshold and P updates its view:

```redis
INFO replication
SET demo:replication:lab:2 should-be-rejected
```

Expected once the shortfall is detected: `SET` is rejected with `NOREPLICAS` because N=2 yet only one good replica remains.

**Timing note:** rejection may not happen in the exact millisecond R2 disconnects. The primary must observe ACK expiration per M and its internal check loop.

### 18.4. Change N=1 on Test Redis

In the authorized test environment:

```redis
CONFIG SET min-replicas-to-write 1
SET demo:replication:lab:3 accepted-with-one-good-replica
```

If R1 remains online with fresh ACKs, the write succeeds. This clearly illustrates the trade-off: lowering N permits writes with fewer replicas while reducing redundancy.

### 18.5. Disconnect Both Replicas

If R1 also stops ACKing, once the primary updates its state:

```redis
SET demo:replication:lab:4 should-be-rejected
GET demo:replication:lab:1
```

`SET` is rejected with N=1 and zero good replicas. `GET` can still return existing data written on the primary.

### 18.6. Restore Connectivity and Verify Resumption

Restart the test replicas and wait for sync completion. Once enough good replicas exist, Redis resumes accepting writes per configured thresholds.

```redis
INFO replication
SET demo:replication:lab:5 recovered
```

You do not need to restart the primary just for the write gate to re-evaluate after good replicas return.

### 18.7. Test WAIT on the Same Connection

In an **interactive `redis-cli` holding one connection** to P:

```redis
SET demo:replication:lab:6 version-2
WAIT 1 2000
```

Check the returned ACK count. To wait for two replicas:

```redis
WAIT 2 2000
```

If only one replica is ready, the latter returns `1` after timeout without undoing `SET`.

### 18.8. Restore Configuration After the Lab

Record baseline N/M before testing and **restore the exact original values** when done. Never assume every test Redis defaults to `0`/`10`: specific setups may vary. If managed via configuration tooling, restore through the managed source to avoid drift.

## 19. Concurrent Application Error Handling Scenarios

### 19.1. Two Workers Updating Inventory Simultaneously

Suppose stock=2 and two workers run:

```redis
DECR inventory:sku-1
```

`DECR` is atomic on valid integer keys, yet if the primary blocks writes via `NOREPLICAS`, **the decrement itself is rejected** and does not automatically queue until replicas recover.

If worker A gets `NOREPLICAS` while B gets `OK` during a state transition, outcome depends on **arrival timing** at the primary. Applications must trust actual per-call replies, never assuming both succeeded or failed merely because they ran closely together.

Additionally, `DECR` alone does not prevent negative numbers. If business logic requires non-negative stock, add explicit atomic check-and-update logic (e.g., a well-designed Lua script/Function), independent of the write gate.

### 19.2. NOREPLICAS Is Not a Write Queue

Redis does not buffer writes rejected by `NOREPLICAS` to replay once replicas recover. Therefore an app must never do:

```text
SET order:1 paid  -> NOREPLICAS
return HTTP 200 "payment saved"
```

Instead:

- Return an accurate transient error when the request was not accepted.
- If the business must retain the request, persist it into a **durable, reliable queue/outbox** for replay once Redis recovers.
- Attach an operation ID to prevent duplicates during replay.
- Never use a non-durable in-memory retry queue while claiming zero event loss.

### 19.3. NOREPLICAS Inside Transactions/Lua

Write-gate controls can impact write contexts like transactions and scripting; how Redis checks command flags, transaction states, and errors can vary by operation type and version. Never architect around assumptions like:

```text
MULTI already QUEUED -> all writes will definitely execute
Lua already started -> all writes definitely bypass min-replicas
```

For multi-step logic, test exact commands against your Redis version, check `EXEC`/callback outputs, and distinguish pre-execution rejection from runtime errors. Remember also that **Redis transactions and Lua have no automatic rollback once earlier writes succeed and a later command errors**.

### 19.4. Conditional Retries

| Scenario | How Should Retries Work? |
| --- | --- |
| Explicit `NOREPLICAS` received | Wait for good replicas / degraded-mode approval; bounded retries knowing request was rejected |
| `WAIT` returned below target | Never repeat write merely for missing ACKs; track write as already applied |
| Timeout after sending `INCR` | Outcome unknown; verify via operation ID/ledger |
| Failed due to routing to read-only replica | Discover current primary and retry per client policy |
| Failover in progress | Re-discover topology, verify outcome, and enforce idempotency |
| API returned success yet durability uncertain | Use `WAIT`/`WAITAOF` or durable store; never confuse success with consensus |

## 20. Choosing N/M Based on Product Requirements

Consider three system profiles:

**System A — Hot-key cache**: dataset rebuildable from PostgreSQL; losing a slice of cache on failover is acceptable. This system can prioritize write availability without setting N too high.

**System B — UX-impacting sessions**: losing sessions forces users to re-login, incurring support cost. This system may choose N=1 and monitor lag to lower session-loss risk.

**System C — Business quota deductions**: operations need auditing, must never double-deduct on retry, and require reconciliation. This system should not rely solely on `min-replicas-to-write`; it needs ledgers/idempotency/transactions at an authoritative store, optionally supplemented with `WAIT`/`WAITAOF` for critical Redis mutations.

### 20.1. Pre-Decision Analysis Table

| Question | Why It Matters |
| --- | --- |
| If primary dies, how many seconds of writes can be lost? | Determines practical RPO |
| How many physical replicas exist per primary? | N cannot exceed topology capacity |
| Are replicas on the same host, same AZ, or cross-AZ? | N copies in one failure domain may not cut risk enough |
| When one replica goes down, may the system stop writing? | Availability SLO |
| How long does full sync take? | High N can block writes throughout recovery |
| What is normal replica ACK jitter? | Guides M to avoid false rejections |
| Do writes have non-idempotent side effects? | Retries need request IDs or ledgers |
| How are AOF/RDB and failover configured? | Replication does not equal durability |
| Are writes multi-shard? | Need N checked per primary and proper write routing |
| Does another data source exist to rebuild from? | Determines whether losing Redis writes is tolerable |

### 20.2. Estimating Fault Tolerance by Replica Count

One primary with 3 replicas:

- N=1: writes continue even if **2 replicas fail eligibility**, as long as 1 remains good.
- N=2: writes continue even if **1 replica fails eligibility**, as long as 2 remain good.
- N=3: writes succeed only when **all 3** are good.

This is fault tolerance **for the write-gate check**, not consensus quorum, and does not assert a given client write reached each replica the instant primary accepted it.

## 21. Common Misconceptions

| Myth | Reality |
| --- | --- |
| "N=1 means every write waits for 1 replica ACK before OK." | N/M checks replica eligibility, not per-write ACKs |
| "A connected replica is definitely a good replica." | Replica may be syncing, lagging, or not yet online |
| "M=10 means replica is at most 10 commands behind." | M measures **seconds since last ACK**, not command count |
| "Fresh ACK means replica caught up to primary's offset." | Replica can still have an offset gap |
| "N=2 means Redis uses quorum consensus." | Not a Raft/Paxos consensus protocol |
| "When replicas lack, Redis queues writes until ready." | Redis returns `NOREPLICAS`, never queuing writes for replay |
| "SET hitting NOREPLICAS means Redis is totally down." | Redis can still serve reads and inspection commands |
| "Setting N=0 is always safe." | Disables protection when replicas fall behind |
| "`WAIT 2 1000` returning 1 means SET rolled back." | SET may have succeeded; WAIT returns actual ACK count |
| "`WAIT` confirms replicas fsynced AOF." | WAIT only waits for replication offset ACKs |
| "`WAITAOF` is `BGSAVE`." | WAITAOF waits for AOF fsync, not RDB snapshots |
| "Successful `WAITAOF` guarantees zero-loss failover." | Does not create strong consistency or consensus |
| "Sentinel quorum is `min-replicas-to-write`." | Two mechanisms solving different problems |
| "Redis Cluster has one cluster-wide N/M." | Each primary evaluates only its own replicas |
| "`CONFIG SET` always survives restart." | Needs durable config source / `CONFIG REWRITE` as appropriate |
| "Replica `lag=1s` means data is stale by exactly 1 second." | `lag` is ACK age; app staleness must be measured separately |
| "On timeout, just resend `INCR`." | Can increment twice if first write executed |

## 22. Exercises and Review Questions

### Exercise 1 — Minimum Threshold

Configuration:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Primary has one online replica with `lag=2` seconds. Can writes be accepted?

**Answer:** Yes, provided other Redis checks pass; the replica's ACK is recent enough to qualify.

### Exercise 2 — Replica Lag

Primary has two replicas, `lag=1` and `lag=15` seconds; N=2, M=10. Write outcome?

**Answer:** Fewer than two good replicas; primary returns `NOREPLICAS` for gated writes.

### Exercise 3 — Connected Is Not Enough

`INFO replication` reports `connected_slaves:2`. Can we guarantee N=2 will accept writes?

**Answer:** No. Must inspect online state and ACK lag of each replica.

### Exercise 4 — Unit of M

Does `min-replicas-max-lag 10` mean 10 ms, 10 seconds, or 10 commands?

**Answer:** 10 **seconds**.

### Exercise 5 — Disabling the Constraint

What does `min-replicas-to-write 0` do?

**Answer:** Disables the minimum good-replicas write gate; does not bypass ACL/OOM/`READONLY`/persistence errors.

### Exercise 6 — Partition Window

Replica loses connectivity at T0, right after sending an ACK to primary. With M=10, can a client still get `OK` for a write in the first second after T0?

**Answer:** Yes, while the primary still considers the replica eligible. That is why N/M reduces risk rather than guaranteeing zero loss.

### Exercise 7 — WAIT

After `SET k v`, `WAIT 2 1000` returns `1`. Was `SET` canceled?

**Answer:** No. `SET` may have applied; only one replica ACKed before timeout.

### Exercise 8 — Connection

Java sends `SET` on connection A and `WAIT` on connection B. Does `WAIT` confirm the write on A?

**Answer:** No. Redis tracks write replication offsets per connection.

### Exercise 9 — Minimum Replicas vs. WAIT

N=1, M=10. Primary has one replica with a fresh ACK that has not yet received the newest write. Can the primary return `OK` for the new write before that replica processes it?

**Answer:** Yes. Because N/M checks general replica eligibility rather than waiting on per-write ACKs.

### Exercise 10 — WAITAOF

`WAITAOF 1 1 2000` returns `[1, 0]`. Was the requirement met?

**Answer:** No. Local Redis fsynced, yet zero replicas confirmed AOF fsync up to the requested offset.

### Exercise 11 — WAITAOF Without AOF Enabled

Server has AOF off; application calls `WAITAOF 1 0 1000`. Is this valid?

**Answer:** No; requesting local fsync when local AOF is absent is invalid and Redis rejects it.

### Exercise 12 — Sentinel Quorum

A Sentinel group needs quorum 2 to agree primary failed. Does that mean every write requires 2 replica ACKs?

**Answer:** No. Sentinel quorum governs failure detection/failover, distinct from minimum-replicas gates and `WAIT`.

### Exercise 13 — Cluster

P1 and P2 are two Cluster primaries. P1 has zero good replicas while P2 has two good replicas. With N=1 on both, can keys in P1's slots write using P2's replicas?

**Answer:** No. P1 evaluates only its own replicas for the write gate.

### Exercise 14 — HTTP/API

An app calls `INCR`, hits a network timeout, and does not know if the command ran. Should it retry infinitely to "ensure success"?

**Answer:** No. It may have incremented before the reply dropped; use idempotency or check an authoritative source.

### Exercise 15 — Cost of High N

Primary has two replicas configured with N=2. One replica drops for 30 minutes. What happens?

**Answer:** Primary can reject writes for the duration lacking two good replicas, even while one replica remains and reads still work. This is the availability trade-off.

### Exercise 16 — Recovering from NOREPLICAS

`NOREPLICAS` occurs because a replica lost networking. What steps should precede lowering N?

**Answer:** Inspect roles, N/M, `INFO replication`, ACK lag, replica links, sync state, network, CPU/IO, and failover status; prioritize restoring replicas or links before considering an exception.

### Exercise 17 — Offset Gap

Primary offset 8,000,000, replica offset 7,100,000, replica lag 1s. Does `lag=1s` prove all recent writes reached the replica?

**Answer:** No. Replica ACKed recently yet still trails by 900,000 stream bytes.

### Exercise 18 — Choosing a Policy

A Redis instance serves solely as a rebuildable cache, and the app prioritizes uptime over preserving cache across failover. Is N=2 mandatory?

**Answer:** No. N depends on data and SLO/RPO; for a cache backed by an authoritative DB, lower N or disabling the gate may fit after risk review.

## 23. Minimum-Replicas Policy Implementation Checklist

- [ ] Identified Redis primary/replica topology, Redis version, and true config source.
- [ ] Understood replication is asynchronous by default and primary can return `OK` before replicas.
- [ ] Defined business RPO/SLO; never treating N/M as consensus or per-write synchronous replication.
- [ ] Chosen `min-replicas-to-write` no larger than operationally maintainable replica count.
- [ ] Chosen `min-replicas-max-lag` in **seconds**, accounting for jitter and failure-detection needs.
- [ ] Checked `connected_slaves` **and** individual replica state/ACK lag, not total connections alone.
- [ ] Tracked `master_repl_offset` minus `slaveN.offset` separately from ACK recency.
- [ ] Verified N/M across all primaries and nodes promotable after failover.
- [ ] For Redis Cluster, set up monitoring per **shard/primary**.
- [ ] Understood `NOREPLICAS` is a write-rejection gate, never queuing rejected writes automatically.
- [ ] Application distinguishes `NOREPLICAS` from `READONLY`, `OOM`, `MISCONF`, and timeouts.
- [ ] Never retries non-idempotent writes with unknown outcomes blindly on timeout.
- [ ] When using `WAIT`, executes write and `WAIT` on the **same connection**; checks returned ACK count.
- [ ] Never expects `WAIT` to fsync AOF or roll back executed writes.
- [ ] If using `WAITAOF`, verified Redis >=7.2, AOF enabled, and parses both local/replica counts.
- [ ] Verified Java/Sentinel/Cluster APIs preserve `WAIT` affinity on the write-owning node.
- [ ] Built dashboards for good-replica health, lag, offsets, `NOREPLICAS` rate, and failover timeline.
- [ ] Configured early alerts when replica count nears N or ACK lag nears M.
- [ ] Tested losing one replica, losing both, reconnecting, and recovering in isolated test Redis.
- [ ] Tested full sync/resync, primary promotion, client reconnects, and config drift.
- [ ] Governed `CONFIG SET` permissions and durable configuration persistence across restarts.
- [ ] Prohibited auto-disabling min-replicas constraints to hide errors without explicit RPO approval.
- [ ] Documented `NOREPLICAS` runbook: verify, fix replicas, restore gate, reconcile failed requests.
- [ ] For money/quotas/critical events, implemented idempotency and durable sources outside replication gates.

**Key takeaway:** `min-replicas-to-write N` and `min-replicas-max-lag M` instruct a Redis primary to **accept writes only when at least N eligible replicas have sent recent ACKs within M seconds**. When unmet, the primary returns `NOREPLICAS` to reduce the risk of continuing writes on an isolated primary without reliable copies. This is a **replica-health protection gate, not a guarantee that every write is replicated, fsynced, or quorum-committed**. To wait on specific writes, use `WAIT`/`WAITAOF` properly on the same connection; for critical business integrity, pair with idempotency, persistence, failover planning, and reconciliation.

## References

- [Redis — Replication: allow writes only with N attached replicas](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis — NOREPLICAS: insufficient good replicas and investigation](https://redis.io/docs/latest/develop/reference/errors/common/noreplicas/)
- [Redis — Sentinel: network partitions, failover, and min-replicas mitigation](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis — WAIT: waiting for replication offset ACKs on the same connection](https://redis.io/docs/latest/commands/wait/)
- [Redis — WAITAOF: waiting for local and replica fsync (Redis 7.2+)](https://redis.io/docs/latest/commands/waitaof/)
- [Redis — CONFIG GET: reading runtime configuration parameters](https://redis.io/docs/latest/commands/config-get/)
- [Redis — CONFIG SET: updating runtime parameters](https://redis.io/docs/latest/commands/config-set/)
- [Redis — INFO: role, replica, and replication offset metrics](https://redis.io/docs/latest/commands/info/)
- [Redis — ROLE: replication role of a Redis instance](https://redis.io/docs/latest/commands/role/)
- [Redis — Redis Cluster specification and failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Jedis — waitReplicas and waitAOF in ServerCommands API](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/commands/ServerCommands.html)
