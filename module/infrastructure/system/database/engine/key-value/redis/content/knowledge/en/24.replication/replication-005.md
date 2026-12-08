# Reading from Replicas and Consistency Limits in Redis

## 1. Lesson Objectives and Real-World Problem

In Redis, **replication** allows one or more **replicas** to maintain copies of data from a **primary**. This enables applications to scale read requests, reduce load on the primary, and support redundancy/failover workflows. However, when a Java service writes to the primary and immediately reads from a replica, the result is sometimes a **stale value or missing key**.

This is not a random bug in the `GET` command. Redis replication is **asynchronous** by default: the primary can reply that a write succeeded before replicas receive and apply the change. That delay produces phenomena such as *stale reads*, lack of *read-your-writes*, and varying results when a router switches among multiple replicas.

This lesson belongs to the **Replication** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module — covering Redis from Strings, Hashes, Sets, Sorted Sets, and Streams to TTL, persistence, clustering, Java clients, and performance diagnostics.

After this lesson, you will be able to:

1. Explain the **primary–replica** topology and data synchronization flow.
2. Distinguish the **latest value on the primary** from the **potentially lagging copy on a replica**.
3. State the exact limits of *eventual consistency*, *read-after-write*, *monotonic reads*, and data durability across failovers.
4. Use `ROLE`, `INFO replication`, and `REPLICAOF` in a controlled practice environment.
5. Read from replicas directly or via Redis Cluster `READONLY`, understanding routing conditions and `READWRITE`.
6. Use `WAIT` and `WAITAOF` properly without advertising them as strongly consistent transactions.
7. Define read-routing policies based on data criticality, latency, and traffic.
8. Write Java/Jedis and Lettuce examples, and test replica lag, failover, and queries that must not be stale.
9. Monitor replication lag and handle `READONLY`, `MASTERDOWN`, `NOREPLICAS`, and reconnect scenarios.

> **Key principle:** Replicas provide read scaling but can return stale data. Even when using `WAIT`, `WAITAOF`, or primary reads, applications must still evaluate failover, persistence, and source-of-truth limits against business requirements.

## 2. Primary–Replica Architecture and Write/Read Flows

A Redis primary handles write commands such as `SET`, `HSET`, `INCR`, and `XADD`. Replicas receive the change stream from the primary to maintain an in-memory copy and may use separate persistence depending on configuration.

```text
                        Java services
                      /       |        \
                    write    read       read
                     |        |          |
                     v        v          v
                 +---------+ +---------+ +---------+
                 | Primary | | Replica | | Replica |
                 |  P      | |   R1    | |   R2    |
                 +---------+ +---------+ +---------+
                     |            ^          ^
                     | replication|          |
                     +------------+----------+
                     (asynchronous change propagation)

    P processes SET first; R1 and R2 may observe
    that SET at different points in time.
```

### 2.1. A Primary Can Have Multiple Replicas

Example:

- `P` receives write commands and serves as the source of the replication stream.
- `R1` serves a portion of dashboard read requests.
- `R2` serves a portion of catalog read requests.
- If a failover occurs, an eligible replica may be promoted as the new primary, depending on Redis Sentinel or Redis Cluster.

**Do not treat all replicas as identical at every instant.** They can differ in latency, networking, synchronization progress, deployment zone, and when they receive changes.

### 2.2. Replicas Are Normally Read-Only

In typical Redis deployments, replicas have `replica-read-only yes` configured. Read commands like `GET`, `HGET`, and `ZRANGE` can run on a replica, while data-mutating commands like `SET` are rejected:

```text
(error) READONLY You can't write against a read only replica.
```

Never disable `replica-read-only` just so the application can write "conveniently." Local writes outside the replica model do not become official writes on the primary and can be wiped/overwritten upon resynchronization.

### 2.3. Replication Is Not Sharding

| Property | Replication | Sharding / Redis Cluster |
| --- | --- | --- |
| Goal | Copies of the same dataset/slot | Distributes portions of data across multiple primaries |
| Redis key | Present on primary and its replicas | A key belongs to one hash slot; slot owned by a primary |
| Write scaling | Replicas do not become independent write primaries | Multiple primaries handle different slots |
| Read scaling | Can offload reads to replicas | Can use multiple primaries and replicas |
| Risk | Stale reads and sync lag | Routing/`MOVED`/`ASK`/`CROSSSLOT`, plus replica lag |

In Redis Cluster, **each primary owns a group of slots and has replicas for that group**. Any single replica does not hold every key across the entire cluster.

## 3. Redis Replication Is Asynchronous by Default

A sequence of events:

```text
T0: Primary holds order:42 = PENDING
    Replica holds order:42 = PENDING

T1: Client A -> Primary: SET order:42 PAID
T2: Primary writes to RAM, returns OK to Client A

T3: Client A -> Replica: GET order:42
    Replica has not received change -> "PENDING"

T4: Replica receives and applies update from primary

T5: Client A -> Replica: GET order:42
    Replica returns "PAID"
```

Under normal conditions, when the replication link is healthy and changes remain in synced history, the replica **converges** toward the primary's data. However, there is no hard deadline like "every replica updates within exactly N milliseconds."

### 3.1. What Does Primary Returning OK Confirm?

For a typical write command, `OK` indicates the primary executed the command at the Redis level at that moment. It **does not implicitly confirm**:

- All replicas have applied the command.
- The specific replica the client is about to read already sees the new data.
- The value has been fsynced to AOF or exists in the latest RDB.
- The value is guaranteed not to be lost after failover.
- Another service has received an event and completed business processing.

### 3.2. Replicas Can Receive Data at Different Times

Suppose the primary writes in order `v1 → v2 → v3`.

```text
Primary:  v3
Replica1: v3
Replica2: v1
Replica3: v2
```

A load balancer reading arbitrarily across three replicas could return:

```text
Request 1 -> Replica1 -> v3
Request 2 -> Replica2 -> v1
Request 3 -> Replica3 -> v2
```

This creates the impression of data "going backward in time" even though each individual replica is advancing along its own sync stream. To guarantee **monotonic reads** at the application session level, use proper routing and version checks—not merely replica reads.

### 3.3. Replica Lag Is Not Just Network Latency

Contributing factors include:

- Network RTT and bandwidth between primary and replica.
- Rate at which the primary produces the replication stream.
- Replica CPU and memory, heavy commands/scripts.
- I/O and persistence such as AOF/RDB.
- Full resynchronization or partial resynchronization.
- Disconnects, failovers, retries, and topology changes.
- Read load on the replica and connection congestion.

**Replication lag is not a constant guaranteed by configuration.** It must be measured with metrics and tests under realistic workloads.

## 4. Consistency Levels to Distinguish

| Concept | Meaning | Default Redis Replica |
| --- | --- | --- |
| Eventual convergence | When network/replication are stable, replicas gradually catch up to primary | Achievable during normal operation |
| Read-your-writes | The exact client that just wrote reads its own new write | **Not guaranteed** if switched to a lagging replica |
| Monotonic reads | A client never reads an older state after reading a newer state | **Not guaranteed** when switching replicas |
| Bounded staleness | Value is no older than a specified time/version bound | **No hard SLA by default** |
| Linearizability | Reads/writes appear to occur atomically in real time across the system | **Not guaranteed by replication alone** |
| Durable acknowledged write | ACKed write survives all committed failures | **Not implicitly guaranteed** |
| Strong transactional consistency | Multiple objects satisfy broad atomic/consistency invariants | Not created simply by adding a replica |

### 4.1. Eventual Consistency Does Not Mean Always Seeing the Latest Value

Under healthy conditions, replicas catch up. However, during prolonged disconnects, failovers, or replicas restored from old state, applications may observe temporary anomalies or lose updates ACKed by an old primary.

Therefore, merely saying "Redis replicas are eventually consistent" is **insufficient** for a business contract. You must state assumptions regarding link stability, potential loss of ACKed data, failover policy, and stale read tolerance.

### 4.2. Read-After-Write Requires Considering the Exact Path

```text
Client -> SET key newValue -> Primary P: OK
Client -> GET key          -> Replica R: oldValue
```

When a service requires reading **its own write immediately**, a pragmatic solution is **reading from the primary** for that sequential flow. You cannot rely on `SET` returning OK and then letting a load balancer pick an arbitrary replica.

### 4.3. Reading from the Primary Is Not an Absolute Promise Either

Reading from the current primary avoids **replication lag between primary and replicas** during normal operation. Yet if a failover occurs right after a write, the new primary might lack some changes from the old primary.

Thus, "read primary" is a choice for **better freshness on sensitive read paths** in a stable topology, not proof that Redis provides linearizability across every failover.

## 5. Business Examples: Cache, Session, Inventory, and Orders

Each data category has a different tolerance for staleness.

| Use Case | If Replica Lags 1–2 Seconds | Recommended Strategy |
| --- | --- | --- |
| Infrequently changing product catalog | May be acceptable depending on UX | Read replica, TTL/cache, error handling |
| Approximate view counts | Usually acceptable | Replica for dashboards/analytics |
| Homepage top-products display | Acceptable if not driving financial decisions | Replica read with periodic updates |
| Order status right after payment | Risks wrongly showing "unpaid" | Read primary or enforce version freshness |
| Inventory count for order placement | Can oversell if stale read used to check | Decide/write atomically on primary |
| Wallet balance / reward points of monetary value | Stale info can cause wrong decisions | Authoritative transactional source, consistent read policy |
| Session just logged out / permissions revoked | Stale replica may still allow access | Check primary or strong revocation mechanism |
| Non-urgent feature flag config | Tolerates delay | Replica if SLA is defined |

**Never use stale data for irreversible decisions.** A system might read inventory from a replica to display "estimated stock available," yet must verify and decrement stock on the primary atomically upon checkout confirmation.

## 6. Configuring and Inspecting Replicas in Standalone Redis

A replica can be configured to follow a primary using `REPLICAOF` (legacy command: `SLAVEOF`).

Illustrative lab topology:

```text
Primary P  -> 127.0.0.1:6379
Replica R  -> 127.0.0.1:6380
```

On the **replica instance in an isolated lab environment**, an operator can configure:

```redis
REPLICAOF 127.0.0.1 6379
```

**Warning:** `REPLICAOF` is an administrative command that changes role and can cause the instance's dataset to be synced/replaced with the primary's. **Never run it on production** or a replica holding data you need to keep just to test a lesson.

### 6.1. Viewing Role via ROLE

On each instance, run:

```redis
ROLE
```

The primary reply has role `master` along with replication offset and replica info. The replica reply has role `slave` (protocol/metric names may still use legacy terminology), primary address, link state, and offset.

**Do not infer role solely from a hostname like `redis-replica`**: after failover, roles can swap.

### 6.2. Viewing INFO replication on the Primary

```redis
INFO replication
```

Common fields on the primary:

| Field | Meaning |
| --- | --- |
| `role:master` | Instance is currently primary |
| `connected_slaves` | Number of replicas tracked as connected by primary |
| `master_repl_offset` | Current offset of the replication stream |
| `slave0:ip=...,port=...,state=...,offset=...,lag=...` | Information about a replica known to the primary |
| `repl_backlog_active` | Backlog enabling partial resync |
| `repl_backlog_size` | Configured backlog size |
| `repl_backlog_histlen` | Data currently held in backlog |

**Note:** the `lag` field in replica info on the primary usually describes time since the most recent interaction/ACK, **not exact seconds of lag per key**.

### 6.3. Viewing INFO replication on the Replica

```redis
INFO replication
```

Common fields:

| Field | Meaning |
| --- | --- |
| `role:slave` | Node is a replica |
| `master_host` / `master_port` | Address of primary the replica is configured to follow |
| `master_link_status` | `up`/`down` status of the replication link |
| `master_last_io_seconds_ago` | Seconds since last I/O with primary |
| `master_sync_in_progress` | Whether a full synchronization is currently running |
| `slave_repl_offset` | Offset processed by replica |
| `slave_read_repl_offset` / `slave_repl_offset` | Some versions expose read vs. applied offset separately; do not assume all versions have both |

Exact fields can vary across Redis versions; always rely on your running instance's output.

### 6.4. Never Draw Absolute Conclusions from Non-Simultaneous Offsets

If you fetch `master_repl_offset` on the primary at T1 and `slave_repl_offset` on the replica at T2, the difference is affected by **sampling skew** and continuously arriving data.

You can track **approximate byte lag** using matching offsets within the same replication stream, yet offsets alone cannot tell you "how many milliseconds behind" or "how many records missing." Especially after full sync or failover, evaluate replication ID and topology.

## 7. Full Sync, Partial Sync, and Staleness Potential

### 7.1. When a New Replica Starts

The replica connects to the primary and requests sync. If it cannot continue from an existing replication history, Redis performs **full resynchronization**: transferring an RDB snapshot (or equivalent depending on version and config), then applying changes occurring during sync.

```text
New replica
    |
    | PSYNC
    v
Primary
    |
    | Full sync: snapshot + subsequent changes
    v
Replica catches up to primary
    |
    v
Ready to serve reads per operational policy
```

During full sync, do not assume the replica already holds the **latest state** or is even ready to serve all read requests.

### 7.2. Partial Resynchronization

If the connection briefly drops, the replica can reconnect and request the missing replication stream segment from the primary's **backlog**. When history and replication ID remain compatible, Redis can avoid a full sync.

If the backlog is insufficient or topology/replication history changed such that partial sync is invalid, the replica must full sync.

### 7.3. Benefits and Limits of the Backlog

The replication backlog helps **resume the replication stream** after brief disconnects. It is **not** an application event log for clients to `GET` missed states, and cannot guarantee every replica recovers from arbitrary downtime.

A lagging replica may serve stale reads or temporarily refuse reads depending on `replica-serve-stale-data`.

## 8. replica-read-only and replica-serve-stale-data

These two settings address **two different questions**:

| Setting | Question |
| --- | --- |
| `replica-read-only yes` | Are clients allowed to write data directly to the replica? |
| `replica-serve-stale-data yes/no` | When a replica loses its primary link or is syncing, may it serve potentially stale data? |

### 8.1. replica-read-only

```redis
CONFIG GET replica-read-only
```

Standard setting:

```conf
replica-read-only yes
```

If a client attempts:

```redis
SET demo:replica:test "new"
```

directly on a read-only replica, it receives a `READONLY` error. This differs from the argumentless `READONLY` command in Redis Cluster used to **enable reads on a replica**; similar names, different meanings.

### 8.2. replica-serve-stale-data

```redis
CONFIG GET replica-serve-stale-data
```

If set to `yes`, the replica may continue returning stale data during certain disconnected or syncing states. If set to `no`, many data read commands are rejected during those states instead of returning stale state; diagnostic/admin commands permitted by Redis remain usable.

A common error is:

```text
MASTERDOWN Link with MASTER is down and replica-serve-stale-data is set to 'no'.
```

**Do not conclude that `replica-serve-stale-data no` guarantees absolute read freshness.** It mainly controls serving when the link/sync is unhealthy; a normally connected replica can still lag behind the primary due to asynchronous replication.

### 8.3. Choosing Based on Risk Level

- Non-critical cache data may accept stale reads when the primary link temporarily drops.
- Auth/permission-revocation data requires strict evaluation: serving stale data can violate security policy.
- Monitoring systems often prefer explicit errors when data is untrustworthy rather than serving stale values as fresh.
- Any runtime config change requires authorization, SLA review, and operational procedures; never `CONFIG SET` casually in production.

## 9. Reading Replicas on Redis Cluster with READONLY

In Redis Cluster, a replica only holds data for the slots served by its primary. By default, clients sending queries to a slot replica are redirected back to the primary.

The command:

```redis
READONLY
```

places the **current connection** into a mode allowing read queries on a Redis Cluster replica, where the client accepts **potentially stale data**.

### 9.1. Cluster Lab Example

Suppose:

- A primary owns the slot for key `demo:replica:{acct42}:balance`.
- Replica R belongs to that primary at `127.0.0.1:7003`.
- Client connects directly to R.

```redis
ROLE
READONLY
GET demo:replica:{acct42}:balance
```

If the key truly belongs to the slot group served by replica R, `GET` can be served by R. If the key belongs to another primary's slot or the cluster resharded, Redis can return `MOVED` so the client routes accurately.

**Never** assume port `7003` is always a replica: check `ROLE` and the test Cluster's slot map.

### 9.2. What Does READWRITE Change?

```redis
READWRITE
```

This command **clears the connection's READONLY state** under the Redis Cluster protocol. It **does not turn a replica into a primary**, does not grant write permission on the replica, and does not override `replica-read-only yes`.

When a client is in the default `READWRITE` mode yet connects to a replica, queries may be redirected back to the slot's primary.

### 9.3. READONLY Applies Only Per Connection

After reconnects or when a pool provides another connection, the application **must not assume** the `READONLY` flag from an old connection persists. Use a cluster-aware client with a supported read preference or ensure new connections are configured properly.

### 9.4. Multi-Key Commands Remain Subject to Hash-Slot Rules

`READONLY` does not let you freely run `MGET` across keys in different hash slots in standard Redis Cluster. Redis still enforces multi-key co-location rules:

```redis
MGET demo:replica:{acct42}:a demo:replica:{acct42}:b
```

Both keys share the same hash tag and can be read on the right slot replica if the client has `READONLY` enabled and the replica is eligible. If keys fall into different slots, the command can still fail with `CROSSSLOT`.

## 10. Reading Replicas in Redis Sentinel and Standalone

With **Redis Sentinel**, Sentinels monitor primary/replicas and handle discovery and failover. Sentinel **does not automatically make a stale value on a replica fresh**.

An application usually has two needs:

- Route **writes** and **consistency-sensitive reads** to the current primary.
- Route **stale-tolerant reads** to a healthy, topology-valid replica.

### 10.1. Fixed Endpoints Can Fail After Failover

Suppose an app writes directly to `redis-a:6379`. After failover, node A may become a replica; the same `SET` command will return:

```text
READONLY You can't write against a read only replica.
```

This usually signals **the client is sending writes to a node whose role changed**, not a reason to enable writes on replicas.

Use a Sentinel-aware client or topology-updating service discovery; never hardcode the primary host forever in production.

### 10.2. Sentinel Discovery Does Not Replace Consistency Policy

Connecting to the freshest replica Sentinel sees can help read scaling, yet Sentinel **does not provide a consistent snapshot across replicas** or pin a user session to an observed offset.

The system must maintain its own freshness policy and fallback conditions to the primary when replicas fall short.

## 11. WAIT: Waiting for Replicas to Acknowledge Prior Writes

Redis provides the command:

```redis
WAIT numreplicas timeout
```

- `numreplicas`: minimum number of replicas to wait for acknowledgement.
- `timeout`: maximum wait milliseconds; `0` means wait indefinitely, which should be avoided in production requests without safeguards.
- Returns the number of replicas that **ACKed the corresponding replication offset** for preceding writes on **the same client connection**.

Example on **the same connection to the primary**:

```redis
SET demo:replica:{acct42}:balance 150
WAIT 1 1000
```

If at least one replica acknowledges the write within 1 second, `WAIT` can return:

```text
(integer) 1
```

If it times out or insufficient replicas are available, the result may be `0` or fewer than requested.

### 11.1. The Return Value Must Be Checked

A buggy pattern:

```text
SET -> OK
WAIT 2 1000 -> (integer) 1

Application: "replicated to 2 replicas, success"
```

Correct pattern:

```text
SET -> OK
WAIT 2 1000 -> 1

Application: only 1 replica ACKed within timeout.
Policy must handle result < 2 (alert,
reconciliation, or unconfirmed state).
```

`WAIT` **does not cancel/roll back** the `SET` if ACKs fall short. The write on the primary may have already completed before `WAIT` expired; you cannot simply retry `SET`/`INCR` as if the command never ran.

### 11.2. Why Does Same Connection Matter?

`WAIT` relies on the offset of the client's **prior write commands on the same connection**. If:

1. Service sends `INCR` via connection A to primary P.
2. Pool hands out connection B and calls `WAIT`.
3. Connection B does not hold those writes in its waiting context.

then `WAIT`'s result on B **is not proof** that the write on A reached the required number of replicas.

With Redis Cluster, also ensure `WAIT` executes on the **exact primary owning the written slot**, since `WAIT` is keyless and routers do not pick a slot automatically. Do not call a generic cluster API assuming the client always routes `WAIT` to the right primary.

### 11.3. Does WAIT Guarantee an Immediate Subsequent Replica Read Is Fresh?

**No, if you only know "some replica" ACKed.** Suppose R1 and R2 exist:

```text
P writes v2
R1 receives v2 and ACKs
R2 still holds v1
WAIT 1 1000 -> 1
App reads from R2 -> v1
```

`WAIT 1` indicates at least **one** eligible replica ACKed; it does not guarantee that an **arbitrary replica picked by a load balancer** has caught up. If the app must read from a copy at a guaranteed offset, design replica selection/verification instead of treating `WAIT` as magic that makes every `GET` fresh.

### 11.4. WAIT Does Not Create Strong Consistency or Absolute Durability

Redis emphasizes that `WAIT` **does not make the system a strongly consistent store**. Replicas may have received/applied changes in RAM without fsyncing to disk; failovers can still lose some writes depending on persistence, topology, and failure timing.

### 11.5. Do Not Put WAIT Inside Scripts/MULTI Expecting It to Block

In non-blocking contexts such as a **Lua script** or `MULTI`, `WAIT` does not behave as a normal blocking wait; it may return the currently known ACK count without blocking until timeout.

If a workflow needs to wait for replication ACKs, place `WAIT` after write operations complete, on **the exact connection/primary** ensured by the client.

## 12. WAITAOF: Waiting for AOF fsync Under Suitable Conditions

Redis 7.2+ provides the command:

```redis
WAITAOF numlocal numreplicas timeout
```

Unlike `WAIT`, which only waits for replication offset ACKs, `WAITAOF` requires confirmation that prior writes on the connection have been **fsynced to AOF** on the local primary and/or the requested number of replicas.

Parameters:

| Parameter | Meaning |
| --- | --- |
| `numlocal` | `0` or `1`: whether to require AOF fsync on local primary |
| `numreplicas` | Number of replicas required to confirm AOF fsync |
| `timeout` | Maximum wait time, milliseconds |

Example in an environment with suitable AOF enabled:

```redis
SET demo:replica:{acct42}:balance 180
WAITAOF 1 1 1000
```

The response has **two integers**: local fsync confirmation count and replica fsync confirmation count.

```text
1) (integer) 1
2) (integer) 1
```

This is merely illustrative output when both conditions succeed. On timeout, returned values can be lower than requested.

### 12.1. Limits of WAITAOF

- `WAITAOF` is only available in Redis 7.2 and later.
- `numlocal=1` requires local Redis to have **AOF enabled**.
- Never call `WAITAOF` on a replica; it is used on the primary.
- Like `WAIT`, do not expect normal blocking inside non-blocking contexts like Lua/`MULTI`.
- Check **both returned integers** against target thresholds.
- AOF fsync increases data safety yet **does not create strongly consistent transactions** across failovers, multiple primaries, or systems outside Redis.

### 12.2. Is WAITAOF Mandatory for Every GET?

No. `WAITAOF` is an option for **write durability** against certain failures, not a command to make all replicas instantly fresh on reads.

If an app needs to read a state it just wrote, choose the read source and check versions/constraints of the business flow. Do not treat replica fsync as a blind routing mechanism.

## 13. min-replicas-to-write: Restricting Writes When Replicas Are Unhealthy

Redis has two settings commonly paired together:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

This example instructs the primary to keep accepting certain write commands only when it judges there is at least **one healthy replica**, meaning one that sent a replication ACK recently within roughly 10 seconds per Redis's assessment.

This is an **approximate operational safety policy**, distinct from forcing every `SET` to wait for replica confirmation before returning OK.

### 13.1. Distinct Effects of These Settings

| Setting | Purpose |
| --- | --- |
| `min-replicas-to-write` | Minimum replicas deemed eligible for primary to accept writes |
| `min-replicas-max-lag` | Recent-ACK time threshold for Redis to judge a replica healthy |
| `WAIT 1 1000` | On exact primary/connection, wait up to 1 second for confirmation of prior writes |
| `WAITAOF 1 1 1000` | Wait for AOF fsync confirmation per policy on Redis 7.2+ |

### 13.2. When Insufficient Replicas Exist

If healthy replicas fall below the configured threshold, the primary can reject write commands with an error like:

```text
NOREPLICAS Not enough good replicas to write.
```

At this point, the primary **is not necessarily dead** and keys are not necessarily lost. This can be intentional fail-closed behavior per replication policy. Never lower `min-replicas-to-write` to restore writes without evaluating data-loss risk and the root cause of the replication failure.

### 13.3. What min-replicas-to-write Cannot Do

- Does not guarantee a **just-sent write** was ACKed by enough specific replicas.
- Does not guarantee any arbitrary replica a client reads holds **the newest value**.
- Does not convert asynchronous replication into a consensus protocol.
- Does not guarantee every OK write survives failover.
- Cannot enforce exact per-key staleness SLAs using ACK `lag` alone.

Hence, `min-replicas-to-write`, `WAIT`, and read policies must be designed to **complement each other** rather than treating one setting as sufficient.

### 13.4. Reading Configuration Non-Destructively

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

These are read-only configuration inspection commands that may require admin privileges. Never run `CONFIG SET` on production Redis just for an exercise.

## 14. Failover: A Replica Can Become Primary with Stale Data

One of the greatest risks of asynchronous replication is **losing writes already acknowledged by the old primary** when failover happens at an unfortunate moment.

```text
T0: P has balance=100, R has balance=100

T1: Client -> P: SET balance 150
T2: P returns OK to client
T3: P fails before R receives value=150

T4: Sentinel/Cluster promotes R to primary
T5: Client reads new primary -> balance=100
```

**Consequence:** Redis may resume operating after failover, yet some writes near the failure **may not exist on the new primary**.

### 14.1. With Multiple Replicas, Failover Still Must Pick Well

If R1 caught up to a newer offset than R2, monitoring/orchestration may prefer an eligible replica depending on conditions. However, never assume the failover algorithm **always** selects a copy holding every write just ACKed to the client, or that a replica that ACKed `WAIT` is always promoted.

Evaluate failover timing, network states, replication offsets, AOF, and the exact Sentinel/Cluster version's election rules.

### 14.2. After Failover, Replication Direction Changes

```text
Before:
  P -> R1, R2

After:
  R1 promoted -> new primary
  Old P upon return -> may become replica of R1
  R2 -> syncs from new primary
```

A client using a static hostname may keep sending writes to the demoted node and receive `READONLY`. If reads still hit the old node, observed data can jump when that node resynchronizes.

Use Sentinel-aware or Cluster-aware clients with error/timeout handling and topology refresh.

### 14.3. Distinction from Durability

- **Replication ACK:** a replica received/applied the replication stream up to the corresponding offset.
- **AOF fsync ACK:** data confirmed fsynced per `WAITAOF` criteria.
- **RDB snapshot:** state present at a successful snapshot checkpoint, excluding subsequent writes.
- **Application commit:** application's own rules and data sources, potentially including databases outside Redis.

These levels are not equivalent. Never treat a replica read as proof that a financial transaction was durably committed.

## 15. A Replica Can Return Missing or Differently Expired Data

Stale reads are not merely "old numbers." Replicas can exhibit these observable states:

| Current Primary | Lagging Replica | Symptom |
| --- | --- | --- |
| `SET k v1` just created key | Lacks `k` | `GET k` returns nil |
| `HSET user:42 status active` | Hash missing new field | `HGET` returns nil/old value |
| `DEL session:42` | Replica still holds pre-change data | Session check unsafe if relying solely on replica |
| `ZADD score ...` | Sorted Set lacks new score | Leaderboard omits recent update |
| `XADD events ...` | Stream lacks new entry | Replica `XREAD` misses event |
| `EXPIRE`/TTL change | Expiration metadata may not be fully synced per replication progress | Remaining TTL may not match primary's latest view |

For TTL, Redis has internal rules around expiration/replicas and receiving delete commands from the primary; do not assume all read paths see a simple synchronized TTL timeline. **Security or payment decisions must rely on a trusted source with appropriate guarantees**, not a stale replica.

### 15.1. Security Reads: Logout and Permission Revocation

Suppose the primary deleted a user session token, yet a replica has not caught up. An authentication system reading tokens from the replica can temporarily treat the old session as valid.

Therefore, if **immediate revocation** is required, never read solely from replicas lacking freshness bounds. Options include:

- Read primary for sensitive authentication checks.
- Use short-lived tokens with server-side version/revocation checks.
- Apply a stronger state store and sync mechanism per SLA.
- Implement a fail-closed strategy when current state cannot be verified.

### 15.2. Streams and Consumer Groups

Reading a Stream with `XREAD` on a replica may miss recent entries. Meanwhile, `XREADGROUP` mutates consumer group / pending entry state and should not be treated as a pure read suited for read-only replicas. For flows **needing ACK/retry**, operate consumer groups against the primary/broker topology and designed durability workflow.

## 16. Choosing Read Policies Based on Business Requirements

A Java application does not need a single global "where to read" setting. Operations can be categorized by sensitivity:

| Read Policy | Target | Suitable For | Limitations |
| --- | --- | --- | --- |
| `PRIMARY_ONLY` | Current primary | Immediate read-after-write, session/revocation, critical decisions | Increases primary load; does not eliminate all failover loss risk |
| `REPLICA_PREFERRED` | Prefer replica, may fall back to primary | Catalog, dashboard, stale-tolerant data | Replication lag; fallback does not create uniform freshness |
| `REPLICA_ONLY` | Eligible replicas | Batch reporting / non-critical reads | Can fail if no replicas available; stale results |
| `PRIMARY_AFTER_WRITE` | Pin reads to primary after a write | Confirmation pages, sequential requests | Pin duration is heuristic; needs session/state |
| `VERSION_VALIDATED` | Read replica, validate expected version | UI/APIs carrying version metadata | Needs proper version verification and retry/fallback |

### 16.1. PRIMARY_AFTER_WRITE: Session-Scoped "Stick to Primary"

After a user updates their profile, subsequent requests in the same session can be pinned to read from the primary for a brief window.

```text
POST /profile -> write primary -> OK
GET /profile  -> read primary  -> sees new value

After expected replica catch-up window:
GET /profile  -> may read replica
```

**Drawback:** "pin for 2 seconds" does not prove every replica syncs within 2 seconds. Under sustained lag, switching back to a replica can still surface stale values. Stricter policies verify offsets/versions rather than relying solely on a timer.

### 16.2. VERSION_VALIDATED: Using Data Version Numbers

On update, the application stores:

```text
profile:{u42}
  name = "An"
  version = 18
```

The write response returns `version=18`. Subsequent reads require at least version 18:

1. Read replica.
2. If read version `>=18`, use it per version contract.
3. If replica returns version `17` or key is absent, fall back to primary or report freshness temporarily unmet.
4. Never serve a lower version as the latest answer.

**Warning:** the version must increment accurately within the atomic write operation and must not regress across failover. Standalone Redis replication **does not guarantee a version from an old primary survives failover**. If zero regression is mandatory, pair with an authoritative durable source.

### 16.3. Do Not Use Local Caches to Amplify Staleness

Local caches have their own TTL, versioning, or invalidation; reading a stale replica and caching it locally for a long period **amplifies** the observable error window. Use reasonable TTLs and post-failover refresh/reconciliation paths.

### 16.4. Do Not Enable Replica Reads for Every Command

A cluster-aware client routes read-only commands to replicas based on command flags/metadata. Never arbitrarily send `MULTI`, write scripts, `XREADGROUP`, or commands with side effects to replicas expecting them to work.

## 17. Java/Jedis: Direct Primary and Replica Read Demo

The following code applies only to **standalone Redis or a well-known lab primary–replica pair**. It does not automatically handle Sentinel/Cluster failover.

```java
import redis.clients.jedis.Jedis;

public final class RedisReplicaReadDemo {
    public static void main(String[] args) {
        String key = "demo:replication:lab:profile:42";

        // Both endpoints are lab examples ONLY.
        try (Jedis primary = new Jedis("127.0.0.1", 6379);
             Jedis replica = new Jedis("127.0.0.1", 6380)) {

            primary.set(key, "version-1");
            String valueFromPrimary = primary.get(key);
            String valueFromReplica = replica.get(key);

            System.out.println("Primary: " + valueFromPrimary);
            System.out.println("Replica: " + valueFromReplica);

            primary.set(key, "version-2");
            String immediate = replica.get(key);
            System.out.println("Replica right after write: " + immediate);

            // Because replication is asynchronous, the value read
            // at a given moment may be stale or fresh.
        }
    }
}
```

### 17.1. Why Might the Demo Never "Catch Lag"?

If both Redis instances run on the same host with a healthy network, replication can catch up **very fast**. You might observe the replica always returning `version-2`. That **does not prove** the application guarantees read-after-write.

To test staleness cleanly, use fault injection or introduce delay on the replication link in an **isolated lab environment**. Never disrupt networking or pause production primary/replicas just to "see the error."

### 17.2. Writing on Primary, Reading on Another Client Path

This snippet omits `WAIT` because Jedis versions expose distinct APIs/overloads. If adding `WAIT`, make sure it targets the **exact primary and exact connection that sent the write**, and verify the replica ACK count before acting.

### 17.3. Production Requires Discovery and Credentials

Do not hardcode `localhost` in production services. Configure:
- TLS/ACL connections.
- Timeouts and connection pools.
- Endpoint discovery from Sentinel/Cluster.
- Post-failover routing policies.
- Read preferences per request type.
- Metrics distinguishing primary vs. replica reads.

## 18. Java/Lettuce Cluster: Configuring Read Preferences

In Lettuce, a cluster-aware connection can set `ReadFrom` to select where read commands go:

```java
import io.lettuce.core.ReadFrom;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

public final class LettuceReplicaRoutingDemo {
    public static void main(String[] args) {
        RedisClusterClient client =
            RedisClusterClient.create("redis://127.0.0.1:7000");

        StatefulRedisClusterConnection<String, String> primaryPath =
            client.connect();
        StatefulRedisClusterConnection<String, String> replicaPath =
            client.connect();

        try {
            // Default connection normally reads from primary.
            // This read preference may fall back to primary.
            replicaPath.setReadFrom(ReadFrom.REPLICA_PREFERRED);

            RedisAdvancedClusterCommands<String, String> writer =
                primaryPath.sync();
            RedisAdvancedClusterCommands<String, String> reader =
                replicaPath.sync();

            String key = "demo:replication:{acct42}:balance";

            writer.set(key, "180");
            String primaryValue = writer.get(key);
            String preferredReplicaValue = reader.get(key);

            System.out.println("Primary read = " + primaryValue);
            System.out.println("Read preference result = "
                + preferredReplicaValue);
        } finally {
            replicaPath.close();
            primaryPath.close();
            client.shutdown();
        }
    }
}
```

### 18.1. Meaning of REPLICA_PREFERRED

`ReadFrom.REPLICA_PREFERRED` means **prefer replicas when available**, not a guarantee that it will **always** read from a replica. When replicas are unavailable, the client can fall back to the primary per policy.

Thus, always getting fresh results in tests might happen because:
- The replica caught up very fast; or
- The client fell back to the primary; or
- The topology has few nodes; or
- The client/version does not apply read preferences the way you assumed.

To conclude definitively, inspect which endpoint served the request, topology, and connection metrics.

### 18.2. Selecting Upstream for Freshness-Critical Reads

The `primaryPath` connection in the example uses default routing to the primary for normal reads/writes. If a client/connection changed its read preference, reconfigure it via library APIs and ensure a **primary-only** path is truly used for sensitive requests.

Never accept a `readFrom=replica` parameter from end users across APIs without server-controlled policy.

### 18.3. Cluster Clients Must Refresh Topology

During slot resharding or failover, clients must handle `MOVED`/`ASK`, refresh topology, and track replica membership. Mid-transition, a read request can fail, retry, or see stale state; proper error handling does not mean "since the client found a replica, the value is always fresh."

### 18.4. Verify Your Actual Dependency

`RedisClusterClient`, `StatefulRedisClusterConnection`, and `ReadFrom` are shown for modern Lettuce lines. Before compiling a real project, confirm the exact version, package, SSL/auth mechanisms, event loop, and timeout settings of your dependency.

## 19. Designing a Java API Around Consistency Requirements

Instead of configuring "every GET hits a replica," a service can declare consistency levels at the **business layer**.

Conceptual example:

```java
public enum ReadConsistency {
    PRIMARY_REQUIRED,
    STALE_ACCEPTABLE,
    MIN_VERSION_REQUIRED
}

public record ReadRequest(
    String entityId,
    ReadConsistency consistency,
    Long minVersion
) {}
```

In the service:

```java
public final class ProfileReadService {
    private final ProfileReader primary;
    private final ProfileReader replica;

    public ProfileReadService(ProfileReader primary,
                              ProfileReader replica) {
        this.primary = primary;
        this.replica = replica;
    }

    public Profile load(ReadRequest request) {
        return switch (request.consistency()) {
            case PRIMARY_REQUIRED -> primary.read(request.entityId());
            case STALE_ACCEPTABLE -> replica.read(request.entityId());
            case MIN_VERSION_REQUIRED -> {
                if (request.minVersion() == null) {
                    throw new IllegalArgumentException(
                        "minVersion is required");
                }
                Profile candidate = replica.read(request.entityId());
                if (candidate != null
                        && candidate.version() >= request.minVersion()) {
                    yield candidate;
                }

                Profile fallback = primary.read(request.entityId());
                if (fallback == null
                        || fallback.version() < request.minVersion()) {
                    throw new IllegalStateException(
                        "Required version is unavailable");
                }
                yield fallback;
            }
        };
    }

    public interface ProfileReader {
        Profile read(String entityId);
    }

    public record Profile(String id, String name, long version) {}
}
```

This is a **policy pattern**, not a complete Redis client. `ProfileReader` adapters must:
- Query the right topology.
- Parse data safely.
- Apply appropriate timeouts/backoff.
- Distinguish missing keys from connection/`READONLY` errors.
- Never turn replica errors into fake default values.
- Ensure `version` increments atomically at the write source.

### 19.1. Not Every Request Gets Strong Consistency

`PRIMARY_REQUIRED` in the example means **read from the current primary**; it does not prove an event persisted across a strongly consistent quorum. The policy name expresses routing intent, not a claim of cross-failover transactional guarantees in Redis.

### 19.2. When the Minimum Version No Longer Exists

If a client was returned `version=18`, yet after failover the new primary holds only `17`, a min-version request must **report that the requirement cannot be satisfied** or consult a more reliable source of truth. Never silently return version 17 and treat it as satisfying the constraint.

## 20. Testing Replica Reads and Lag: Mandatory Cases

A test suite needs **two or more independent connections** and a realistic replication topology. Lab tests should be isolated from production infrastructure.

### 20.1. Test Matrix

| Scenario | Setup | Invariant / Outcome to Verify |
| --- | --- | --- |
| Normal read | Primary and replica link healthy | Replica can read replicated data |
| Immediate read-after-write | Write P and read R immediately | May be stale or fresh; do not require staleness to appear |
| Primary read-after-write | Write P then read P | Usually sees write just executed in stable topology |
| Replication link loss | Fault injection in lab only | R may be stale or error depending on config |
| `replica-serve-stale-data no` | On lab replica with link down | Data reads may return `MASTERDOWN` instead of stale values |
| `WAIT 1 1000` | P has healthy replica | Check ACK count, not merely command invocation |
| WAIT short on replicas | P demands more replicas than available | Returns count smaller than requested on timeout |
| WAITAOF | AOF enabled, supported version | Verify both local/replica fsync counts |
| Min replicas | Policy active on lab primary, replica disconnected | Write commands may return `NOREPLICAS` |
| Redis Cluster READONLY | Connect to slot's replica | Reads right keys; READONLY connection still rejects writes |
| Failover | Sentinel/Cluster lab test | Client refreshes role, never pinned to old node |
| Reader switches R1 -> R2 | Two replicas with different lag | May observe non-monotonic reads |
| Replica full sync | Spin up new replica in lab | Observe sync; do not treat as complete read copy |
| Client retry after timeout | Write then lose reply | Idempotency/reconciliation, never blindly increment again |

### 20.2. Never Equate "Test Saw No Staleness" with "Staleness Cannot Happen"

On a local machine, Redis replication can be fast enough that every read sees the latest data. This is not proof that `REPLICA_PREFERRED` guarantees read-your-writes.

Proper testing includes:
- Reading and writing over **distinct connections**.
- Verifying the endpoint's role.
- Confirming requests actually hit the replica rather than falling back.
- Using lab fault injection to reproduce lag intentionally.
- Observing metrics and results instead of relying on fixed sleeps.
- Keeping strict "must see latest value" assertions on primary paths or version-validation logic.

### 20.3. Monotonic Version Test

Suppose R1 is caught up with primary and R2 lags:

```text
Client observes version 12 from R1
Router switches read to R2
R2 returns version 10
```

If the app requires non-regressing reads, verify `version >= lastSeenVersion` and fall back/wait/error per policy. Never treat `version 10` as valid merely because `GET` returned a well-formed string.

### 20.4. Failover and ACKed Data Test

In a Redis Cluster/Sentinel lab:
1. Write a sequence of versions to the primary.
2. Record responses and offsets.
3. Trigger a failover **in the lab only**.
4. Inspect the new primary and surviving data.
5. Re-test the application through a topology-aware client.
6. Measure differences between normal writes and writes paired with `WAIT`/`WAITAOF` per configuration.
7. Never conclude from one passing run that zero data loss holds under every failure mode.

## 21. Observability: How to Measure Replication Lag?

On primaries and replicas, useful commands include:

```redis
ROLE
INFO replication
INFO persistence
INFO stats
```

### 21.1. Metrics to Track

| Metric | Purpose | Limitations |
| --- | --- | --- |
| `master_link_status` | Whether replica has healthy replication link | Link `up` does not mean lag equals 0 |
| `master_last_io_seconds_ago` | Detect prolonged absence of primary I/O | Does not directly measure per-key freshness |
| `master_sync_in_progress` | Detect replica undergoing full sync | Insufficient to prove catch-up |
| `master_repl_offset` | Replication position on primary | Byte offset, not timestamp |
| `slave_repl_offset` | Position processed by replica | Must compare with matching history and timestamp |
| `connected_slaves` | Connected replicas from primary's view | Does not prove new writes were ACKed |
| `lag` in `slaveN` | ACK/last interaction delay | Not seconds of staleness of a key |
| `rdb_last_bgsave_status`, `aof_last_write_status` | Per-node persistence health | Does not replace replication metrics |
| `READONLY`/`NOREPLICAS` rate | Routing/failover/write-gate signals | Must correlate with topology and logs |
| `WAIT` timeout/insufficient ACK | Ability to meet replication criteria | Does not roll back succeeded writes |

### 21.2. Do Not Treat Byte Offsets as Millisecond Latency

If primary offset = 1,000,000 and replica offset = 995,000, the 5,000 gap is **bytes in the replication stream** (given compatible offset/history assumptions), not "replica is 5,000 ms behind."

Time-based lag can be estimated via timestamped heartbeat markers verified at replicas in a lab, though results depend on clock sync and query paths. Best practice combines **application-measured lag** with `INFO` and infrastructure signals.

### 21.3. Metrics Differ per Node

A Redis Cluster has many primaries and replicas. Calling `INFO replication` on one node only reports that node's perspective; a single `master_link_status:up` does not mean "zero lag across the entire cluster."

Monitoring must discover current topology and scrape each relevant node/replica.

## 22. Diagnosing Common Replica Read Errors

| Error / Symptom | Possible Cause | Inspection Step |
| --- | --- | --- |
| `READONLY You can't write...` | Client sent write to replica after failover/bad routing | `ROLE`, topology, primary endpoint |
| `MASTERDOWN` | Replica lost primary link and stale serving disabled | `INFO replication`, `replica-serve-stale-data` |
| `NOREPLICAS` | Primary enforces minimum healthy replicas policy | `min-replicas-to-write`, `min-replicas-max-lag` |
| `MOVED` | Key sent to node not owning slot | Cluster-aware client refreshes slot map |
| `ASK` | Slot is migrating | Client handles temporary redirect |
| `TRYAGAIN` | Cluster temporarily rejects op during migration | Retry with bounded backoff |
| Replica returns nil | Data not arrived yet, syncing, or wrong node/DB | `ROLE`, key slot, INFO |
| Replica returns stale value | Replication lag or read router switched replicas | Offsets, link, app version |
| Read succeeds yet some fields missing | Data written across multiple ops/batches; replica lagging or non-atomic write | Check transactions/scripts and version |
| Some writes lost after failover | Old primary ACKed before new primary received state | Persistence, offsets, failover logs |
| WAIT returns few ACKs | Replica offline/lagging, timeout too short | WAIT return count, replica topology |
| WAITAOF fails | Older Redis, wrong replica target, local AOF off | Redis version, INFO persistence |
| GET succeeds yet service throws business error | Consistency policy unmet | Min version, fallback, retries |

### 22.1. Do Not Fix READONLY by Making Replicas Writable

If the system mistakenly writes to a replica, fix **routing and discovery**. Disabling `replica-read-only` does not propagate writes back to the primary and leads to inconsistent data.

### 22.2. Do Not Fix NOREPLICAS by Immediately Disabling the Policy

If a primary rejects writes due to insufficient healthy replicas, first inspect:
- Network links and replica health.
- Resources, persistence, latency, and full resyncs.
- Policy timeout/lag thresholds.
- Data criticality and SLOs.

Modify write policies only after risk sign-off from accountable owners.

## 23. Redis CLI Exercises: Identifying Staleness and Read Routing

Exercises use a **real lab Redis with primary + replica**. Endpoints are illustrative; verify `ROLE` before running. Never run `REPLICAOF` or `CONFIG SET` on production.

### Exercise 1 — Confirm Topology

On primary:

```redis
ROLE
INFO replication
```

On replica:

```redis
ROLE
INFO replication
```

**Expected:** primary reports `role:master`, replica reports `role:slave`; if link is healthy, replica shows `master_link_status:up`.

### Exercise 2 — Write on Primary, Read on Replica

On primary:

```redis
SET demo:replication:lab:item "v1"
```

On replica:

```redis
GET demo:replication:lab:item
```

Then on primary:

```redis
SET demo:replication:lab:item "v2"
```

Immediately read again on replica. **Expected:** replica eventually converges to `v2` if replication is healthy, though it may already see `v2` immediately and miss stale `v1` in a specific run.

### Exercise 3 — WAIT on Same Primary Connection

On **the same terminal connection to the primary**, run:

```redis
SET demo:replication:lab:item "v3"
WAIT 1 1000
```

**Expected:** `WAIT` returns the ACK count within the timeout. Record the result and explain why it **does not** prove every replica saw `v3`.

### Exercise 4 — WAIT with Insufficient Replicas

If the lab has only one replica:

```redis
SET demo:replication:lab:item "v4"
WAIT 2 1000
```

**Expected:** result less than 2 when only one replica confirms; `WAIT` does not roll back `SET`.

### Exercise 5 — WAITAOF When Supported

Run only if Redis >= 7.2 and **AOF is enabled** per policy:

```redis
SET demo:replication:lab:item "v5"
WAITAOF 1 0 1000
```

**Expected:** two integers returned; the first reflects local AOF fsync. If AOF is off, do not force `numlocal=1` as a trick; the precondition is unmet.

### Exercise 6 — Redis Cluster READONLY

On the **right slot replica** in a Cluster lab:

```redis
ROLE
READONLY
GET demo:replication:{acct42}:balance
READWRITE
```

**Expected:** while in `READONLY`, the replica can return data for its primary's slots. `READWRITE` only resets the connection flag; it does not allow writes on the replica.

### Exercise 7 — Practice with Session Logout

Suppose primary deletes:

```redis
DEL demo:replication:lab:session:42
```

Immediately check the replica. **Expected:** never rely on a single observation of nil or key presence to prove replicas are always fresh enough for auth. Document the policy: "session revocation must be verified against a source meeting required consistency."

### Exercise 8 — Inspect Protection Settings

```redis
CONFIG GET replica-read-only
CONFIG GET replica-serve-stale-data
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
```

Explain how each policy relates to stale reads or fail-closed behavior. Do not modify settings in a shared lab.

### Exercise 9 — Calculating "Lag" from Measurements

Given sample:
- Primary offset = 1001000 at T1.
- Replica offset = 1000900 at T2.
- `master_last_io_seconds_ago` = 1.

**Question:** can we conclude the replica lags by exactly 100 ms? **Answer:** no; offset gap is in bytes at different sample times, and `last_io` does not directly measure key staleness.

### Exercise 10 — Designing Immediate Read-After-Update

When a user updates their profile, the API must return the newly written data. Choose primary reads or min-version validation, clearly explaining when replica reads are allowed and what happens if min-version cannot be satisfied after failover.

## 24. Design Scenario: Order Status Page After Payment

A payment service writes status:

```text
order:42
  status=PAID
  version=8
```

Right after the write succeeds, the browser calls the order-details API. The service reads from a lagging replica and returns:

```text
status=PENDING
version=7
```

The user sees the order still unpaid and might click pay again.

### 24.1. Approaches to Avoid

- Increasing `Thread.sleep(200)` and assuming the replica definitely caught up.
- Calling `WAIT 1` and reading from an arbitrary replica in a multi-replica pool without checking which replica ACKed.
- Re-writing the payment state when `GET` returns `PENDING`.
- Disabling `replica-read-only` so all instances accept writes.
- Using long TTLs for stale status caches with only Pub/Sub invalidation and no fallback.
- Treating `PUBLISH` as proof of payment completion across all systems.

### 24.2. Safer Handling Approach

1. Payment carries an **idempotency key** and a write source with proper transactional guarantees (usually a transactional database outside Redis).
2. After commit, the API returns `orderId` and the written `version`.
3. Immediate follow-up reads require **at least version 8**.
4. Read path prefers primary, or reads replica and falls back if a lower version is seen.
5. If post-failover primary holds only version 7, the API reports **freshness unmet / uncertain status** and reconciles against the source of truth rather than creating a new transaction.
6. For long-term dashboards, less sensitive views can read replicas once a staleness SLA is defined.
7. Logs/metrics record where reads served from and why fallbacks occurred.

### 24.3. Boundary Between Redis and Payment Systems

Redis replication does not replace bank transactions, payment gateways, or an order database. When financial correctness is required, Redis state can act as a **cache/read model**, while the source of truth maintains proper transactions, outbox, audit trails, and idempotency.

## 25. Common Mistakes

| Mistake | Consequence | Accurate Understanding |
| --- | --- | --- |
| Replicas always hold latest values | Read-after-write sees old data | Replication is async by default |
| Successful replica GET means fresh data | Serves stale data undetected | Enforce policy/version/lag checks |
| Replica link up means lag = 0 | Ignores catch-up backlog | Healthy link doesn't prove instant sync |
| Primary OK means fsynced and fully replicated | Data loss after crash/failover | Consider WAIT, WAITAOF, persistence, and SLA |
| WAIT 1 means every replica updated | Reading R2 returns old data | Only at least 1 replica ACKed |
| WAIT timeout means SET rolled back | Retrying causes duplicates | SET may already have executed |
| WAIT called on another connection | Waits on wrong replication offset | Pin exact primary and connection |
| WAIT in Lua/MULTI always blocks | Fails to meet wait threshold | Call outside non-blocking contexts |
| WAITAOF = strong consistency | Overpromising guarantees | Fsync improves safety, not consensus |
| min-replicas-to-write = synchronous replication | Assumes every write is replicated | Checks approximate replica health/lag only |
| ReadFrom.REPLICA_PREFERRED always reads replica | Misleading benchmark conclusions | May fall back to primary |
| READWRITE on replica allows SET | `READONLY` still occurs | READWRITE only resets Cluster connection flag |
| replica-serve-stale-data no = all reads fresh | Stale reads still occur on healthy links | Only controls serving when link/sync unhealthy |
| Sentinel creates consistent snapshots | Switching replicas causes version regression | Must enforce version/read policies |
| Replication offset is lag time | Wrong alerts | Offset measures bytes, not milliseconds |
| Having many replicas = zero data loss | Failover elects lagging copy | Design proper persistence/failover |
| Write script on replica is a fast write trick | Runtime error / READONLY | Replicas are read-only; scripts must truly be read-only |
| Reading replica for permission revocation checks | Decisions based on stale state | Use fresh source or fail-closed |
| XREADGROUP is like GET and runs on any replica | Consumer group state errors | Separate pure reads from side-effect commands |
| Code retries READONLY infinitely | Never finds new primary | Refresh topology and cap retries |

## 26. Checklist Before Enabling Replica Reads in Production

1. **Classify requests:** which data tolerates staleness and which requires primary/freshness validation?
2. **Understand topology:** standalone, Sentinel, or Cluster; which primary and replicas own which slots?
3. **Ensure write routing:** all mutations go to the exact current primary.
4. **Explicit read preferences:** primary-only, replica-preferred, replica-only, or min-version.
5. **Never promise read-your-writes when reading arbitrary replicas** after a `SET`.
6. **Never promise strong consistency solely from `WAIT`/`WAITAOF`**.
7. **Verify `WAIT`:** same connection/primary as awaited writes; check ACK count.
8. **Conditional `WAITAOF`:** Redis >= 7.2, AOF enabled, verify both fsync counts.
9. **Evaluate min replicas:** understand `NOREPLICAS` and fail-closed policy when replication is unhealthy.
10. **Verify `replica-read-only`:** forbid arbitrary client writes to replicas.
11. **Verify `serve-stale-data`:** decide whether stale state may be served during link-down/full sync.
12. **Cluster-aware routing:** per-connection `READONLY`, `MOVED`/`ASK`, and slot/replica membership.
13. **Sentinel-aware discovery:** never hardcode primary addresses across failovers.
14. **Collect per-node metrics:** role, master link, offset, sync status, ACK lag, persistence.
15. **Never treat byte offsets as millisecond staleness**.
16. **Test failovers:** ACKed but unreplicated values can be lost.
17. **Versioning/idempotency:** write responses carry versions, readers prevent state regression; write retries are safe.
18. **Never use stale reads for financial/security decisions** when SLA forbids it.
19. **Fallback/reconciliation:** read primary or source of truth when replicas fail min-version.
20. **Latency/capacity planning:** distribute reads and monitor replica overload.
21. **Test full failure matrix:** disconnects, sync, full resync, replica lag, failover, WAN latency.
22. **Separate live vs. durable state:** replication does not replace backups/AOF/RDB.
23. **Monitor read quality:** stale detection rate, primary fallbacks, and version mismatches.
24. **Controlled policies only:** never tweak runtime settings in production to experiment.
25. **Do not claim uniform consistency across all GETs:** document freshness requirements in API contracts.

## 27. Official References

- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous replication, partial/full resynchronization, WAIT, and consistency limits.
- Redis — [READONLY](https://redis.io/docs/latest/commands/readonly/), [READWRITE](https://redis.io/docs/latest/commands/readwrite/): reading from replicas in Redis Cluster via per-connection state.
- Redis — [WAIT](https://redis.io/docs/latest/commands/wait/): waiting for replication offset ACKs, return values, and consistency limits.
- Redis — [WAITAOF](https://redis.io/docs/latest/commands/waitaof/): AOF fsync confirmation since Redis 7.2.
- Redis — [ROLE](https://redis.io/docs/latest/commands/role/), [INFO](https://redis.io/docs/latest/commands/info/): node roles and replication metrics.
- Redis — [REPLICAOF](https://redis.io/docs/latest/commands/replicaof/): configuring replication in authorized admin environments.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): READONLY, slot mapping, redirects, and failover.
- Redis — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): primary discovery and failover for appropriate topologies.
- Redis — [Common Redis errors: READONLY](https://redis.io/docs/latest/develop/reference/errors/common/readonly/): accidental replica write errors and fixes.
- Redis — [Lettuce read preference](https://redis.github.io/lettuce/ha-sharding/): read routing and replicas in the Java client.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF and data durability.

**Conclusion:** Reading from Redis replicas is a useful way to increase read throughput, yet **consistency is not free**. Asynchronous replication creates stale reads that can break read-your-writes and monotonic reads when clients switch replicas; failovers can lose old-primary writes already ACKed yet insufficiently persisted/replicated. `READONLY` enables replica reads in Cluster, while `WAIT` and `WAITAOF` wait for confirmations within specific bounds **without creating strong consistency**. A reliable Java system chooses read policies per data criticality, handles versioning and failovers, observes lag per node, and relies on an appropriately guaranteed source of truth for operations that cannot tolerate divergence.
