# Asynchronous Replication and the Data-Loss Window in Redis

> **Chapter:** Replication  
> **Service:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Scope:** Asynchronous Redis primary–replica replication; write acknowledgement vs. data propagation timing; replication ID/offset/backlog/PSYNC; data loss during failover; `WAIT`, `WAITAOF`, `min-replicas-to-write`; stale replica reads; persistence, Redis Sentinel/Cluster, Java Jedis, monitoring, incident response, and safe hands-on practice.

Redis is widely used to serve caches, sessions, counters, queues, String/Hash/Set/Sorted Set/Streams data, and many specialized low-latency structures. When a Redis primary stops operating, systems usually expect a **replica** to take over so the service continues running. However, having replicas **does not mean** every `SET` that returned `OK` on the primary is guaranteed to survive a role switchover.

The root cause: Redis replication is **asynchronous** by default. The primary executes writes and can acknowledge the client immediately; replicas receive, apply, and acknowledge the replication stream **afterward**. The interval between those two points creates a **data-loss window**. If the primary dies before the promoted replica has received a recent write, failover can produce a new primary with a state **older** than what was reported as successful to the client.

```text
Time                      Primary P                    Replica R
---------                 ---------                    ---------
t0                        counter = 10                 counter = 10
t1  client sends INCR     counter = 11
t2  P returns "11"        write has been ACKed
t3                        replicating in transit       still counter = 10
t4  P fails               unavailable                  still counter = 10
t5  R is promoted         -                            becomes primary, counter = 10

Client previously received "11", yet after failover may see only "10".
```

This is **one possible failure interleaving**, not the outcome of every failover. This lesson focuses on explaining **when** the risk arises, **why** replication offset/lag alone cannot prove data is durable, and **risk-reduction measures** without making unfounded "zero data loss" promises.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain default asynchronous Redis primary–replica replication.
2. Distinguish **primary ACKed**, **replica received/applied**, and **fsynced to AOF**.
3. Describe the data-loss window during primary crashes, network partitions, or failovers.
4. Understand replication ID, offset, and replication backlog; distinguish `PSYNC` from full resynchronization.
5. Analyze why replicas can return stale values on reads and when reading from the primary is required.
6. Explain the data-safety limits of Redis Sentinel and Redis Cluster.
7. Use `INFO replication`/`ROLE` to monitor links, offsets, and replica status.
8. Use `WAIT` to wait for replica ACKs and understand why `WAIT` **does not create strong consistency**.
9. Use `WAITAOF` (Redis 7.2+) when AOF fsync confirmation is needed under proper configuration prerequisites.
10. Understand `min-replicas-to-write`/`min-replicas-max-lag` and `NOREPLICAS` errors.
11. Design persistence, idempotency, and an authoritative data source when writes must not be lost.
12. Integrate Java Jedis, manage shared connections for `SET` and `WAIT`, timeouts, and unknown outcomes.
13. Propose monitoring and runbooks for replication lag, full sync, or failover incidents.
14. Practice safely on a test primary/replica setup **without disrupting production**.

## 2. Primary–Replica Model and What Gets Replicated?

In basic Redis replication:

- **Primary (master)** accepts application write operations.
- **Replica (secondary/follower)** receives the stream of data changes from the primary to maintain a copy.
- A primary can have **multiple replicas**.
- Replicas can serve read queries if configuration and data-freshness requirements permit.
- Sentinel and Redis Cluster provide additional layers for failure detection and role switchover, but do not turn data into a quorum-committed synchronous log.

```mermaid
flowchart LR
    C[Java API Client] -->|SET, INCR, XADD| P[(Redis Primary)]
    P -->|Asynchronous replication stream| R1[(Replica 1)]
    P -->|Asynchronous replication stream| R2[(Replica 2)]
    R1 -.->|Read if stale OK| Q[Read-only service]
    R2 -.->|Eligible on failover| F[Failover controller]
    P -.->|Eligible on failover| F
```

What gets propagated is not just `SET`:
- Mutations across String/Hash/Set/Sorted Set/Streams and other data structures.
- Key deletions, TTL changes, expirations, and evictions are reflected per Redis's synchronization mechanism.
- Write effects of Lua scripts/Functions must also propagate according to the replication model.
- Replica state after full synchronization generally includes the entire Redis dataset at the sync checkpoint plus subsequent changes.

**Do not think of replication as a one-time copy.** Redis maintains a persistent connection and streams updates continuously while the link is healthy.

### 2.1. Replicas Are Not Independent Write Sources by Default

Redis replicas are usually configured with `replica-read-only yes`. If a client sends `SET` to a read-only replica, it receives an error like `READONLY You can't write against a read only replica`. Disabling read-only in some setups does not create **conflict-merging multi-primary replication**: local writes on a replica can disappear during resync.

For normal HA, applications must route writes to the **current primary** per topology/Sentinel/Cluster client discovery.

### 2.2. Replication Is Not Backup

If a client accidentally deletes a key on the primary, that change can replicate to all replicas. The entire cluster loses it together. Replicas improve availability and reduce write-loss risk in many failures, yet **do not** replace backup history, RDB/AOF, and point-in-time restore capability.

## 3. ACK Sequence: Why Does the Client Receive OK Before Replicas?

A typical asynchronous write:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: SET key value
    P->>P: Apply to RAM
    P-->>C: OK
    P-->>R: Change stream
    R->>R: Process update
    R-->>P: ACK replication offset
    Note over C,R: SET OK can arrive before replica ACK
```

Actual ordering can overlap due to network scheduling and the event loop, but **Redis does not make the primary wait for replica ACKs on every write by default**. Thus, `SET` returning `OK` proves the primary processed the command under normal operation; it **does not prove** a specific replica received it, another replica fsynced it, or an offsite backup contains the write.

### 3.1. Three Confirmation Layers to Separate

| Layer | What Has Happened? | Not Yet Proven |
| --- | --- | --- |
| `SET`/`INCR` returns success | Primary accepted and processed write | Any replica received it; write is durable on disk |
| Replica ACK replication offset | Replica confirmed processing up to a replication stream position | Replica fsynced AOF; failover will definitely elect this replica |
| AOF fsync confirmation | Relevant AOF file confirmed fsynced per `WAITAOF` criteria | Distributed transaction or zero-data-loss guarantee |
| Backup/restore test | Backed-up data image exists and restore verified | All writes after backup checkpoint are durable |

In system design, "written", "replicated", and "durably persisted" are not interchangeable terms.

### 3.2. A Copy That Received the Write Is Not Necessarily Promoted

If replicas R1 and R2 exist, write X reached R1 but not R2, and then R1 also fails or is not elected as primary, **failing over to R2 can still lose X**. This is one reason `WAIT` improves practical safety without turning Redis into a strong consensus-commit system.

## 4. Defining the Data-Loss Window

The data-loss window can be understood as **the set of changes acknowledged by the primary that are not yet guaranteed to exist on the node ultimately serving after a failure**.

```text
ACK on primary
     |
     |    <--- window where promoted replica may lack write --->
     |
Replica receives and ACKs up to relevant offset
     |
Data may be fsynced (if AOF/policy/WAITAOF)
```

**There is no constant "Redis can lose at most 1 second."** Window width depends on:
- Write load, network, and replica stream-application speed.
- Replication lag, backlog buffers, and disconnects.
- AOF/RDB configuration and fsync frequency on primary/replicas.
- Failure detection time and new primary election.
- Which replica survives and is elected during failover.
- Network partitions where the old primary may briefly continue accepting writes.
- Whether clients use `WAIT`, `WAITAOF`, and check their replies.

### 4.1. Do Not Convert Directly Using Offset Byte Differences

The difference between `master_repl_offset` and a replica's offset is a difference in **replication stream position**, not:
- Number of Redis commands lost.
- Number of business records lost.
- Milliseconds of data delay.
- Bytes of application data needing restoration.

One command with a large payload can advance the offset by many bytes; many small commands can do the same. Offset gap can be used as a **stream lag** indicator when both sides share the same history, but **never derive RPO seconds by dividing offset by an arbitrary constant**.

### 4.2. RPO Is a Target, Not an Implicit Promise of Replication

**Recovery Point Objective (RPO)** describes the maximum tolerable data loss upon recovery. Asynchronous Redis replication has no strict built-in upper bound across all failures. Strict RPO targets must be engineered and verified by combining persistence, HA, backups, and business recovery.

## 5. Three Typical Data-Loss Scenarios

### 5.1. Primary Crashes Before Replica Receives Write

```text
t0  Primary A: stock=5
t1  Client: DECRBY stock 1
t2  A: stock=4, returns "4"
t3  Replication stream has not yet reached B
t4  A shuts down abruptly
t5  B promoted, stock=5
```

This is a **lost acknowledged write**. A business outcome already reported to the client may disappear on the new primary.

### 5.2. Network Partition Where Old Primary Still Accepts Writes

```text
Network side X: client C1 ↔ old primary A
Network side Y: replica B + controller eligible to promote B

A is isolated yet may temporarily accept C1's writes.
B is promoted and forms a new write history.
When A returns, it must sync with the new primary's history;
writes existing only on branch A may be discarded.
```

This is a form of **split-brain/data divergence** during the incident window. Sentinel/Cluster have controls for availability and promotion, but asynchronous replication does not preserve writes isolated on an old primary.

### 5.3. Both Primary and Replica Fail Before Data Is Durably Saved

Even if a replica received the write in RAM, if both primary and replica lose power or suffer disk failure, data not yet fsynced to AOF or captured in snapshots/backups can be lost. Replication provides **copies across multiple nodes' RAM/disks**, not a durable commit guarantee by default.

### 5.4. Why Is the Second Scenario Often Worse Than Expected?

The application may observe:
- `SET` returns `OK`.
- Old primary still returns the new value on `GET`.
- Other clients switch to the new primary and read the old value.

After topology reconciliation, the old primary may be demoted to a replica and **forced to resync** from the elected primary. Never treat data on the old primary as the source of truth just because it contains newer writes not accepted by the HA system.

## 6. Replication ID and Offset: Redis Change History

Redis uses **replication ID** and **replication offset** to identify a position within a data history.

- **Replication ID (replid)**: string identifying a replication history.
- **Offset**: byte-incrementing position in the replication stream, reflecting the volume of changes produced/processed.
- The `(replid, offset)` pair lets a replica know where it stands relative to a primary in the **same history**.

Illustrative example:

```text
Primary A:
  replid = H1
  master_repl_offset = 12000

Replica B:
  replid = H1
  processed offset = 11800

=> B may be missing the tail of the stream up to offset 12000.
   Gap of 200 is stream bytes, not 200 business events.
```

### 6.1. When Failover Changes History

A promoted replica normally generates a new replication ID to distinguish the new write history from the old primary's history. Redis provides a **secondary replication ID** mechanism (such as `master_replid2`) to allow some replicas to reconnect via partial sync after failover.

Never take offsets from two nodes with **unrelated replids** and subtract them as if they belonged to a single shared write sequence.

### 6.2. ROLE vs. INFO replication

```redis
ROLE
INFO replication
```

`ROLE` returns role and offset/replica information in a convenient machine-readable structure. `INFO replication` provides text fields often useful for monitoring. In older Redis versions, field names may contain `slave` even though modern docs say *replica*; parsers must account for the actual protocol/version.

## 7. PSYNC and Replication Backlog: Catching Up After Disconnects

When a replica has a brief disconnect, it can request **partial resynchronization** instead of downloading the entire dataset. Redis uses `PSYNC` with the replication ID and offset the replica processed.

```mermaid
flowchart TD
    A[Replica reconnects] --> B[PSYNC with replid and offset]
    B --> C{Primary still has history and missing bytes in backlog?}
    C -->|Yes| D[Partial resync: send missing portion]
    C -->|No| E[Full resync: snapshot/dataset + subsequent stream]
    D --> F[Replica continues keeping up with primary]
    E --> F
```

The **replication backlog** is a circular memory buffer holding recent replication stream data. It lets briefly disconnected replicas fetch missed bytes. If a replica stays disconnected too long and its old offset is overwritten from the backlog, Redis may have to perform full synchronization.

### 7.1. Backlog Configuration and Metrics

```redis
CONFIG GET repl-backlog-size
INFO replication
```

Common fields:

- `repl_backlog_active`
- `repl_backlog_size`
- `repl_backlog_first_byte_offset`
- `repl_backlog_histlen`

Backlog size should be evaluated against **data mutation throughput** and **expected disconnect duration**. Too small a backlog causes frequent full syncs; too large consumes extra RAM.

### 7.2. The Backlog Is Not a Durable Transaction Log

The backlog is used for replica synchronization, not as a long-term audit/backup store. It can be overwritten, lost on restart, or become irrelevant under a different history. Never design "recover lost orders" assuming the backlog forever retains every ACKed write.

### 7.3. Partial Sync Does Not Eliminate Failover Risk

If a replica completes partial sync **before** the primary fails, it may contain newer writes. But if the primary dies mid-process before the replica receives the tail, writes ACKed by the primary during that interval can still be lost when the replica is promoted.

## 8. Full Resynchronization and Resource Impact

When `PSYNC` cannot supply the missing segment, the replica needs **full resynchronization**. Traditional model:

1. Primary generates a dataset image via RDB/background save or the version/config's full sync mechanism.
2. Primary concurrently buffers new writes to send after the initial dataset.
3. Replica receives and loads the dataset.
4. Replica applies buffered changes, then continues normal streaming.

RDB transfer can be **disk-based** or **diskless replication** depending on config/version. Never assume every server always writes a physical RDB file to disk before transferring.

### 8.1. Full Sync Is Never Free

- Primary may fork, incurring copy-on-write overhead.
- Transferring large datasets consumes network throughput.
- Loading the dataset on the replica can spike RAM, CPU, and latency.
- Large replication buffers during high write rates can create memory pressure.
- If the link drops again, full sync can loop and worsen lag.

### 8.2. Querying a Replica During Sync

Read behavior during disconnection/sync depends on configuration such as `replica-serve-stale-data`. Some setups may continue returning stale data, while stricter configurations return errors for normal data commands. Never advertise a replica as an "always-fresh" read source merely because it reports a valid replica role.

## 9. Reading from Replicas: Staleness and Read-After-Write

A system using replicas to offload reads may encounter:

```text
Client C sends SET profile:42 "new" to primary.
Primary returns OK.
Client C reads GET profile:42 from replica.
Replica has not yet applied new stream and returns "old".
```

This is a **stale read** that can occur even when the primary is completely healthy. Therefore:

| Requirement | Generally Appropriate Routing |
| --- | --- |
| Config/catalog reads tolerating slight delay | Replica with freshness checks and fallback |
| Immediate re-read after write in same request | Read primary or appropriate causal/read-your-writes design |
| Checking just-paid status or newly updated permissions | Source with adequate consistency; do not casually read stale replicas |
| Aggregated dashboards/analytics | Replica if lag stays within product thresholds |
| Transactions needing strong read consistency | Database with matching consistency guarantees; not default async replicas |

### 9.1. Replica Serve Stale Data

Common configuration parameters:

```redis
CONFIG GET replica-serve-stale-data
CONFIG GET replica-read-only
```

- `replica-serve-stale-data yes`: replica **may** continue returning stale data when disconnected from the primary, depending on command/state.
- `replica-serve-stale-data no`: many data commands return `MASTERDOWN` when the replica lacks a healthy primary link.
- `replica-read-only yes`: prevents regular client writes directly to the replica.

These settings affect availability and freshness, yet **do not turn async replication into synchronous replication**.

### 9.2. Do Not Use Cache TTL to Mask Stale Data

A session just revoked on the primary may briefly remain valid on a replica. TTL does not ensure instant revocation propagation to replicas. For security-sensitive data, consider reading the source of truth/primary per policy rather than stale replicas.

## 10. Redis Sentinel and Redis Cluster Do Not Perform Data Quorum Commits

**Sentinel** monitors primary/replicas, detects failures, and coordinates promoting a replica when eligible. **Redis Cluster** adds hash-slot key partitioning and per-slot-primary failover.

They improve **availability**, yet **do not wait for a majority of replicas to confirm every write like a data consensus protocol** before the primary returns `OK`. Changes ACKed on an old primary may still be absent from the promoted replica.

### 10.1. Do Not Confuse "Sentinel Quorum" with "Write Quorum"

Sentinel quorum is used to **reach agreement on primary failure/control failover decisions**, not an ACK that a majority of replicas have persisted a business write to disk.

### 10.2. Criteria for Choosing Which Replica to Promote

Replica election typically weighs eligibility, link state, offset freshness, priority, and HA rules. This is **best effort**. Do not deduce "since `WAIT 1` ran, that exact replica is guaranteed to be promoted."

### 10.3. Cluster Can Have Network Partition Windows

An old primary isolated from most of the cluster may continue serving clients briefly before rejecting writes or being replaced. Writes during this window can be lost once topology converges. Cluster timeouts and policies narrow this window rather than eliminating every form of split-brain/lost write.

## 11. WAIT: Waiting for Replication ACKs from Replicas

Syntax:

```redis
WAIT numreplicas timeout
```

- `numreplicas`: minimum number of replicas to wait for acknowledgement.
- `timeout`: **milliseconds**; `0` means **wait indefinitely**.
- Return value: **actual number of replicas that acknowledged** prior writes within the **same connection** context.

Example on a Redis primary with at least one replica:

```redis
SET lab:repl:004:counter 1
WAIT 1 1000
```

If a replica ACKs up to the required offset within 1000 ms, `WAIT` can return `(integer) 1` or more. If insufficient before timeout, it can return `0`. Redis **does not automatically roll back** `SET` when `WAIT` expires.

### 11.1. WAIT Must Be on the Same Connection as the Write

Redis tracks the replication offset of prior writes **per client connection**.

**Correct:**

```text
Connection A:
    SET order:1 done
    WAIT 1 1000
```

**Wrong for protecting the preceding write:**

```text
Connection A:
    SET order:1 done

Connection B:
    WAIT 1 1000

=> B does not automatically carry the offset of the write made by A.
```

This is a common trap with connection pools and load balancers. The client library must preserve the exact **physical connection to the exact primary** from the write through `WAIT`.

### 11.2. Check WAIT Success by Its Return Value

Wrong:

```text
SET key value -> OK
WAIT 1 1000 -> 0
return SUCCESS_WITH_REPLICA_ACK
```

`WAIT` returns the ACK count even on timeout; **compare `ackCount >= requestedCount`**. If insufficient, policy may:
- Return a status indicating replica protection target was not met (while noting the primary write **may have executed**).
- Wait further within a reasonable deadline if business rules allow.
- Record the outcome and perform reconciliation rather than blindly retrying writes.
- Switch to a more durable store when business logic cannot tolerate the risk.

### 11.3. WAIT Does Not Guarantee fsync

`WAIT` confirms replicas received/processed the replication stream up to the offset; it **does not mean** replicas fsynced the write to AOF. If primary and replicas suffer simultaneous power/disk failure, data can still be lost.

### 11.4. WAIT Does Not Make Redis Strongly Consistent

Even after `WAIT 1 1000` returns `1`:
- The ACKed replica might fail or not be promoted.
- Another older replica might be elected depending on failure/topology info.
- Persistence on nodes might be insufficient.
- Split-brain and network partitions still exist.
- Client timeout after write/WAIT can leave business outcome ambiguous.

`WAIT` **reduces the probability of data loss across many scenarios**; it does not provide a **zero-loss guarantee**.

## 12. WAIT in Transactions, Scripts, and Certain Contexts

Per current Redis documentation, if `WAIT` is called **inside MULTI/EXEC** or a **non-blocking context** like a Lua script, it does not block waiting for replicas the way it does when called standalone outside; it returns the currently known ACK count.

Therefore:

```redis
MULTI
SET lab:repl:004:counter 2
WAIT 1 1000
EXEC
```

**is not a valid pattern for waiting on replicas for the new write**. A clearer pattern is:

```redis
MULTI
SET lab:repl:004:counter 2
EXEC
WAIT 1 1000
```

Ensure **the same connection**, checking `EXEC` results first and `WAIT`'s ACK count afterward.

### 12.1. Does WAIT Break Transaction Atomicity?

No. Redis transactions still have atomic execution semantics in that no other command interleaves inside `EXEC`, while `WAIT` called **after** `EXEC` is a separate replication-confirmation step. There is no "roll back entire transaction if replicas haven't ACKed" provided by `WAIT`.

### 12.2. Timeout 0 Risks Hanging Requests

`WAIT 1 0` waits indefinitely until enough ACKs arrive; when replicas are down, it can hold HTTP threads/connections for a very long time. In applications, use positive timeouts, overall deadlines, and circuit breakers.

## 13. WAITAOF: Waiting for AOF fsync Confirmation (Redis 7.2+)

Since Redis Open Source **7.2**, `WAITAOF` checks whether prior writes have been **fsynced to AOF** on the local primary and/or the requested number of replicas.

Syntax:

```redis
WAITAOF numlocal numreplicas timeout
```

Where:

- `numlocal` = `0` or `1`: whether local Redis fsync is required.
- `numreplicas`: number of replicas required to confirm AOF fsync.
- `timeout`: milliseconds, `0` means unlimited.
- Response: **two-element integer array** `[localFsyncCount, replicaFsyncCount]`.

Example **only in environments with appropriate AOF enabled**:

```redis
SET lab:repl:004:durable "v1"
WAITAOF 1 1 1000
```

If it returns:

```text
1) (integer) 1
2) (integer) 1
```

then prior writes on that connection have been confirmed fsynced as requested on one local Redis and at least one replica. If it returns `[1, 0]`, then **local fsync succeeded, replica fsync did not**, and you must not report "two copies persisted."

### 13.1. Prerequisites for WAITAOF

- Redis supports `WAITAOF` (Redis 7.2+ or compatible product).
- If `numlocal=1`, **AOF must be enabled on local Redis**.
- Counted replicas must actually support AOF/fsync per the required mechanism.
- Call after writes **on the same connection to the right primary**.
- Compare both returned numbers against desired thresholds.
- Avoid `timeout=0` on request paths with deadlines.
- Do not place inside `MULTI`/Lua expecting it to block until fsync.

### 13.2. WAITAOF Is Still Not Strong Consensus

Even when fsync is confirmed across several nodes, failovers, topology changes, persistence issues, and independent failures still pose risks. Redis documentation emphasizes that `WAITAOF` improves data safety **without turning Redis into a strongly-consistent store**.

### 13.3. Comparing WAIT and WAITAOF

| Criterion | `WAIT` | `WAITAOF` |
| --- | --- | --- |
| Availability | Redis 3.0+ | Redis 7.2+ |
| What it waits for | Replica ACKs for sent writes | Local/replica AOF fsync |
| Syntax | `WAIT N timeout` | `WAITAOF local N timeout` |
| Return value | Number of ACKed replicas | Array `[local, replicas]` |
| Requires AOF | No | Yes on nodes to be counted for fsync |
| Why use it | Reduce risk of losing writes due to replica lag | Increase chance of retaining writes across crash/restart |
| Zero data loss guarantee? | **No** | **No** |
| When not to use | Hot retries / infinite timeouts, uncontrolled cross-shard | AOF disabled, older version, SLAs beyond capability |

## 14. min-replicas-to-write and min-replicas-max-lag

Redis Open Source has two parameters to require a primary to accept writes only when enough replicas are deemed **connected and sufficiently recent**:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Meaning: the primary accepts write commands only when at least **one eligible replica** has a most recent ACK within **no more than 10 seconds** per Redis's check.

**Do not interpret "10 seconds" as the maximum seconds of data that can be lost.** This is the ACK age/lag used to judge whether a replica counts as eligible; Redis **does not check individual ACKs for each new write before returning OK** solely because of this setting.

### 14.1. NOREPLICAS Error

If insufficient replicas satisfy the config, write commands can return:

```text
NOREPLICAS Not enough good replicas to write.
```

Read commands can still continue working. This is a choice to **trade availability to reduce the risk of writing on a primary with no healthy replicas**, not an absolute consistency guarantee.

### 14.2. Do Not Blindly Alter Production Config During Incidents

Read-only inspection commands (when authorized):

```redis
CONFIG GET min-replicas-to-write
CONFIG GET min-replicas-max-lag
INFO replication
```

When `NOREPLICAS` occurs, inspect network, lag, down replicas, CPU/disk pressure, full syncs, and HA policy. Lowering `min-replicas-to-write` to `0` can restore writes yet **increases data-loss risk**; that decision belongs to someone accountable for RPO/availability, not an automatic retry handler.

### 14.3. Comparison with WAIT

- `min-replicas-to-write`: checks **healthy-replica count condition** when the primary accepts writes.
- `WAIT`: after writes, client requests **confirmation that a number of replicas received the offset**.
- `WAITAOF`: adds **AOF fsync confirmation**.
- The three mechanisms complement one another in appropriate designs, yet do not provide **absolute 2PC/quorum commit**.

## 15. Redis Persistence and Replication: Two Independent Axes

Replicas can maintain their own RDB/AOF; the primary may also have AOF/RDB or not. These choices govern **durability across process/host failures**, independent of replication lag.

### 15.1. Replication Only, No Persistence

If both primary and replicas keep data solely in RAM, a simultaneous power outage can wipe all ACKed data. Placing multiple replicas on the same host or power domain also fails to protect against common-mode failure.

### 15.2. Periodic RDB Snapshots Only

If the primary crashes before the next snapshot, writes after the previous snapshot can be lost unless another copy or data source holds them. Even a replica holding new writes in RAM might not have snapshotted before it fails.

### 15.3. AOF appendfsync and Fsync Points

An AOF setup may use `appendfsync everysec`, `always`, or another policy. Each option trades throughput/latency against potential crash data loss. Never assume a write reaching replica RAM means replica AOF is durable, nor claim `everysec` guarantees at most one second of loss under **every** type of system failure.

### 15.4. No-Persistence Primary with Auto-Restart: A Particularly Dangerous Case

Redis documentation warns: if a primary configured **without persistence** auto-restarts very quickly, it can boot with an **empty dataset**, causing replicas to reconnect and sync that empty dataset—wiping data replicas previously held.

For systems requiring data safety, **never enable blind auto-restart on a no-persistence primary** without proper HA/failover and recovery orchestration.

## 16. Redis Cluster: Data-Loss Window per Shard

A Redis Cluster has multiple primaries; each primary owns a set of hash slots and can have its own replicas.

```text
Slot group A: Primary A1 -> Replica A2
Slot group B: Primary B1 -> Replica B2
Slot group C: Primary C1 -> Replica C2
```

If only A1 crashes and A2 is promoted, writes not yet reaching A2 can be lost **within slot group A**. B and C may be unaffected directly. However, a business workflow spanning multiple keys across shards can enter **cross-shard divergence** unless the app implements compensating workflows.

### 16.1. WAIT on Cluster Does Not Synchronize Across Shards

`WAIT` is tied to the replication stream/connection of a single specific primary. If a cluster-aware Java client sends three writes to three different primaries, calling `WAIT` once on any single connection **does not prove** all three primaries were ACKed by their replicas.

You need to:
- Know which key belongs to which primary.
- Execute writes and `WAIT`/`WAITAOF` on the right supported connection/node.
- Understand same-slot constraints for multi-key transactions/Lua.
- Handle partial failure if one shard meets ACKs while another does not.
- Never advertise a multi-shard business transaction as all-or-nothing without dedicated mechanisms.

### 16.2. Do Not Cram All Keys Under One Hash Tag to Dodge the Problem

Putting every key under `{global}` just to stay on one primary creates a **hot slot**, destroys load distribution, and still fails to guarantee zero loss across primary failover. Partition aggregates thoughtfully.

## 17. Same Connection: Java Jedis Example Waiting for One Replica

In Jedis, the API name for `WAIT` is `waitReplicas` (because `Object.wait()` already exists in Java). Modern Jedis defines a method like:

```java
long waitReplicas(int replicas, long timeout)
```

Example **for standalone/lab primary or a client connected to one exact primary only**:

```java
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class WriteWithReplicaAck {
    private final JedisPool pool;

    public WriteWithReplicaAck(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Result write(String businessId, String payload) {
        if (businessId == null || !businessId.matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid businessId");
        }
        Objects.requireNonNull(payload, "payload");

        String key = "lab:repl:004:business:" + businessId;
        try (Jedis jedis = pool.getResource()) {
            // Must be the SAME physical connection to primary.
            String reply = jedis.set(key, payload);
            if (!"OK".equals(reply)) {
                throw new IllegalStateException("Primary write not accepted");
            }

            long acknowledgments = jedis.waitReplicas(1, 1500);
            if (acknowledgments < 1) {
                // Redis primary may HAVE written; missing WAIT ACK does not roll back SET.
                return Result.PRIMARY_WRITTEN_REPLICA_ACK_NOT_CONFIRMED;
            }

            return Result.PRIMARY_WRITTEN_REPLICA_ACKED;
        }
    }

    public enum Result {
        PRIMARY_WRITTEN_REPLICA_ACKED,
        PRIMARY_WRITTEN_REPLICA_ACK_NOT_CONFIRMED
    }
}
```

**Important:** this illustrates the `WAIT` mechanism, not a complete production solution. A socket/timeout error between `SET` and `WAIT` leaves an **unknown outcome**. Handling it properly requires tracking business IDs, checking source state, and avoiding retrying writes with duplicate side effects.

### 17.1. Why Not Call pool.getResource() Twice?

Wrong:

```java
try (Jedis writer = pool.getResource()) {
    writer.set(key, value);
}
try (Jedis reader = pool.getResource()) {
    reader.waitReplicas(1, 1500); // Not tied to the prior writer's offset.
}
```

Two separate borrows do not guarantee the same connection; even if the pool happens to return the same socket sometimes, code cannot rely on coincidence.

### 17.2. WAIT Does Not Create Idempotency

In the example above, `jedis.set(key, payload)` might happen to look "last-value idempotent" for the same key and payload. Real operations like `DECRBY stock 1`, `INCR balance`, or `XADD` have distinct side effects when retried. `WAIT`/`WAITAOF` do not provide business deduplication.

### 17.3. Managed/Redis Cloud and Proxies

If connections traverse a proxy/router or use a Cluster-routing client, verify whether `WAIT` binds to the proper primary/shard context in that product. Do not assume a local single-node `JedisPool` pattern applies unchanged to Redis Cloud Active-Active or multi-primary Cluster.

## 18. Post-Write Errors, Timeouts, and Idempotency

An API processing "reserve inventory":

```text
1) DECRBY stock:sku17 1
2) WAIT 1 1000
3) Return confirmation to client
```

Scenarios:

| Scenario | Possible State | How Application Should Handle |
| --- | --- | --- |
| `DECRBY` returns definitive error | Write failed contract | Fix input/preconditions |
| Write returns OK and WAIT gets enough ACKs | Processed on primary + replica ACKed | Report matching protection level, never claim zero loss |
| Write returns OK yet WAIT falls short | Primary **may have written**, insufficient replica ACKs | Do not pretend rollback; record lower protection level |
| Timeout while sending write | Unknown whether primary executed | Query business ID; never retry unconditionally |
| Timeout during WAIT | Prior write may have run, ACK may arrive late | Reconcile state; do not blindly issue a new write |
| Failover between write and WAIT | Node/connection changed | Treat outcome as unknown; handle topology and idempotency |
| Old primary returns after promotion | May need resync and drop diverged history | Do not trust old primary alone as source of truth |

### 18.1. Idempotency Key at the Authoritative Source

A safer design when business integrity matters:

1. Receive a unique `operationId` from the request.
2. Transactional database with unique constraint/transaction records the operation and authoritative change.
3. Outbox event publishes cache/Redis updates and can retry idempotently.
4. Redis holds cache/materialized state; replicas aid HA and read scaling.
5. After failover, rebuild Redis from the source of truth if needed.

If Redis truly is the sole store, implement strict deduplication and persistence, maintain reconciliation capability, and accept that asynchronous Redis replication **does not provide cross-cluster ACID guarantees**.

### 18.2. Do Not Turn Insufficient ACKs into "Just Re-Send the Command"

For instance, `INCR` incremented a counter and then `WAIT` returned 0. If the client runs `INCR` again to "retry replication", the counter becomes +2. To wait longer, consider calling `WAIT` again on the exact same connection within deadline limits—never **re-execute business writes** without deduplication.

## 19. INFO replication: Tracking Links and Offsets

On a self-managed Redis node with proper permissions:

```redis
INFO replication
ROLE
```

Illustrative **sample values, not guaranteed output of every Redis**:

```text
# Replication
role:master
connected_slaves:1
slave0:ip=127.0.0.1,port=6380,state=online,offset=420500,lag=0
master_replid:example-replid-h1
master_repl_offset:420600
repl_backlog_active:1
repl_backlog_size:1048576
repl_backlog_histlen:780000
```

A replica may show:

```text
role:slave
master_host:127.0.0.1
master_port:6379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:420500
slave_repl_offset:420500
```

Field names and availability depend on version; do not hardcode all fields as mandatory on live servers.

### 19.1. Reading Lag Over Time

`lag=0` on `slave0` generally shows the replica responded with a recent ACK at second-level resolution. It is **not proof of zero lag for every write ACKed by the primary within this millisecond**.

`master_last_io_seconds_ago` indicates time since the last interactive I/O with the primary, not a strict upper bound on stale reads. Combine offsets, health, business freshness, and monitoring.

### 19.2. Inspect Both Primary and Replica Perspectives

- On primary: `connected_slaves`, each `slaveN` line (`state`, `offset`, `lag`), backlog, and master offset.
- On replica: `master_link_status`, `master_sync_in_progress`, offsets, `master_last_io_seconds_ago`, full sync load state.
- In Sentinel/Cluster: failover state, eligible replica counts, and topology/promotion events.

A primary showing `connected_slaves:1` does not prove the replica holds all the latest data.

## 20. Production Monitoring: Measuring the Risk Window Instead of Counting Nodes

A dashboard should include:

| Metric | Meaning | Assessment |
| --- | --- | --- |
| Primary/replica roles | Actual topology | Unexpected role changes require alerting |
| `master_link_status` | Replica ↔ primary link | Prolonged `down` increases lag risk |
| `connected_slaves` | Replicas visible to primary | Compare against HA policy |
| `slaveN.offset` vs. master offset | Stream byte lag | Subtract only within same history |
| `slaveN.lag` | Most recent ACK age in seconds | Do not treat as RPO |
| `master_sync_in_progress` | Full/partial sync active | Analyze load and read freshness |
| Backlog size/histlen | Eligibility for `PSYNC` of missed portion | Compare to write throughput/network drops |
| `WAIT` insufficient ACK rate | Writes missing expected protection level | Crucial application metric |
| `WAITAOF` fsync counts | Nodes confirmed fsynced | Separate local and replicas |
| `NOREPLICAS` rate | Primary rejecting writes by policy | Availability alert |
| AOF/RDB errors | Persistence failures independent of replication | Durability risk |
| Failover/promotion count | History changes and divergence risk | Incident analysis |
| Replica read staleness | Data age by business version | Requires instrumentation outside Redis |
| JVM request latency | p50/p95/p99 write + WAIT | Balance safety and latency |

### 20.1. Business-Version Metrics Are Stronger Evidence

If the application maintains an update sequence/version per aggregate, sampling a few IDs across primary and replica can expose **observable drift**. However, never extrapolate cluster-wide snapshot consistency from a few sample IDs; this is supplementary telemetry.

### 20.2. Do Not Alert Only When a Replica Is Completely Down

A replica that remains `up` yet suffers slow networking, busy CPU, choked disk/AOF fsync, or repeated full syncs can still create a large window of unprotected data. Alerts must cover offset lag, ACK age, full-sync duration, and persistence failures.

## 21. Runbook: Handling Replication Lag and Network Incidents

When detecting lag/`NOREPLICAS` or stale reads:

1. Identify the **exact environment/node/shard** and current topology; do not use old hostnames if failover just happened.
2. Read `INFO replication`/`ROLE` from primary and replicas when authorized.
3. Check `master_link_status`, offsets, `lag`, `master_sync_in_progress`, and backlog.
4. Inspect network connectivity, DNS/TLS/ACLs, CPU, disk, memory, full syncs, and Redis logs.
5. Assess RPO risk: is the primary still accepting writes? Is `min-replicas-to-write` active? Did the app use WAIT/WAITAOF?
6. If replicas serve reads, consider **temporarily routing reads to primary** per policy when replicas are too stale.
7. Do not manually promote/reconfigure replicas or disable min-replicas policies on production.
8. Once topology stabilizes, verify business invariants/idempotency and identify writes with unknown outcomes.
9. Monitor until replicas catch up and persistence/backups return to baseline.
10. Document the incident, timeline, potentially lost ACKed writes, root cause, and preventive actions.

### 21.1. Avoid Destructive Operations During Investigation

```redis
REPLICAOF NO ONE
REPLICAOF 127.0.0.1 6379
```

Both are **role/topology-changing commands**. On a replica, `REPLICAOF NO ONE` can promote it to primary; `REPLICAOF host port` can overwrite its current dataset with the target primary's snapshot/stream. **Never run them on production as routine diagnostic steps.** Only authorized HA controllers or operators execute them under a runbook.

### 21.2. When Seeing NOREPLICAS

Do not treat this as a client error to retry infinitely until Redis "gives in and accepts writes." It is an **intentional data-safety gate configured on the primary**. Investigate why replicas fail eligibility, evaluate availability vs. RPO, and change policy only after approval.

## 22. Design Scenario A: Sessions and Token Revocation

An auth system writes `session:42 revoked=true` to the primary while the session-validation service reads from a replica.

- Primary may immediately return `OK` for revocation.
- Replica has not yet received the write; `GET session:42` may still show the session active.
- A stale read creates a **security exposure** during the replication lag window.

Architectural solutions:
- Sensitive auth/revocation paths should not rely solely on async stale replica reads.
- Use the source-of-truth/primary or an auth store with matching consistency contracts.
- Apply short token TTLs/rotation, permission versioning, revocation lists, and fail-closed logic as required.
- Test network partitions and replica lag, not just a single local instance.

**`WAIT` alone does not solve this.** `WAIT` increases the odds a replica received a write, yet the next auth request might hit a **different replica** or occur during failover; you need read and routing policies.

## 23. Design Scenario B: Queues and Payments

A worker consumes a message from Redis Streams, marks `status=processed` in Redis, and triggers an external payment side effect.

If Redis loses the acknowledged status after failover, the message may be reprocessed. Without application idempotency, the payment executes twice.

Mitigations:
- Give every payment a **stable paymentId** with unique constraints/idempotency at the provider or database.
- Use outbox/transactions appropriately for authoritative business state.
- Redis Streams/replicas aid distribution and HA, yet do not guarantee exactly-once business effects.
- Monitor consumer acknowledgements, pending entries, and failover loss windows.
- Never infer from a successful `XACK` that contents have been fsynced on every replica.

## 24. Design Scenario C: Rebuildable Cache

A Redis cache stores 2 million product records sourced from a database. If a few seconds of cache writes are lost after failover:
- The cache may return stale values or misses.
- The application can reload from the database.
- Cache **RPO** can safely be looser than **database** RPO.

Even so, when reading stale data from replicas, avoid returning revoked values (prices/permissions) if business rules forbid it. Cache warmup/invalidation and the source of truth remain part of the design.

**Not every Redis workload needs `WAIT 2 1000` on every `SET cache`**. Latency and availability costs can outweigh benefits when data is rebuildable.

## 25. Safe Hands-On Lab: Observing Replication and WAIT

**Mandatory prerequisites:** use an isolated Redis Open Source **learning environment** with a test primary and test replica or admin-provisioned lab. Assume primary at `127.0.0.1:6379` and replica at `127.0.0.1:6380`. This **is not a production setup**. Never alter roles on Redis holding real data, and never kill a primary to "observe data loss."

### 25.1. Inspect Topology Without Modifying Data

On primary:

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 ROLE
```

On replica:

```bash
redis-cli -h 127.0.0.1 -p 6380 INFO replication
redis-cli -h 127.0.0.1 -p 6380 ROLE
```

Expected:
- Primary shows `role:master` and at least one online replica after sync.
- Replica shows `role:slave`, `master_link_status:up`, and `master_sync_in_progress:0` once sync completes.

If no replica exists in your lab yet, never run `REPLICAOF` on a shared instance. Start **two brand-new empty instances** with separate data directories, or ask an administrator to provision the test topology.

### 25.2. Write to Primary and Read from Replica

```bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:repl:004:demo v1
redis-cli -h 127.0.0.1 -p 6380 GET lab:repl:004:demo
```

When the link is healthy and replication has caught up, the replica returns `v1`. Reading immediately **may** miss it; seeing `v1` immediately in repeated demos does not prove replication is synchronous under all conditions.

### 25.3. Observing WAIT on a Single Connection

Open an interactive terminal to the **primary**:

```bash
redis-cli -h 127.0.0.1 -p 6379
```

Inside that same terminal:

```redis
SET lab:repl:004:demo v2
WAIT 1 1000
GET lab:repl:004:demo
```

Expected when the replica is online and ACKs in time:
- `SET` returns `OK`.
- `WAIT 1 1000` returns `>= 1`.
- `GET` on primary returns `v2`.

If `WAIT` returns `0` due to timeout, **do not** conclude `SET` rolled back automatically. Check replica and metrics before declaring failure.

### 25.4. Checking Replica Lag and Offsets

```redis
INFO replication
```

Record:
- `master_replid`.
- `master_repl_offset`.
- `connected_slaves`, `slaveN.offset`, and `slaveN.lag`.
- `repl_backlog_size` and `repl_backlog_histlen`.

On the replica, record `master_link_status`, `master_last_io_seconds_ago`, and available offsets. Calculate offset gap **only within the same replication history**; do not use it to claim exactly N commands were lost.

### 25.5. Testing Insufficient Replicas Without Breaking Networking

If your lab lacks a replica and you cannot add one, you can run `WAIT 1 300` after `SET` on standalone Redis **to observe** it returning the actual replica count (usually 0) without shutting anything down. Do not alter networking or force failovers.

```redis
SET lab:repl:004:single v1
WAIT 1 300
```

This may return `0` after the timeout if no replica ACKs. Still recognize that the write `single=v1` was processed by the primary.

### 25.6. Optional WAITAOF Exercise (Capability-Dependent)

Run only if your test Redis supports **Redis 7.2+**, AOF is enabled, and policy allows:

```redis
SET lab:repl:004:aof-check v1
WAITAOF 1 1 1000
```

Check both returned integers:
- Local `>=1` means local fsync succeeded.
- Replica `>=1` means at least one replica fsync succeeded.
- If either is below target, treat as **insufficient confirmation** rather than retrying the write.

Never run `CONFIG SET appendonly yes` on a shared Redis instance for an exercise because enabling AOF has persistence and operational impacts.

### 25.7. Timeline Discussion on Failover Without Breaking Primary

Given:

```text
A ACKs write X at offset 1000.
R1 ACKed offset 1000.
R2 only ACKed offset 980.
A crashes, R1 is also unreachable, R2 is promoted.
```

Answer:
1. Is X guaranteed to exist on new primary R2?
2. Would a successful `WAIT 1` prior to the crash guarantee it?
3. If X is a critical payment, what additional components are needed?

Expected: (1) not guaranteed, (2) no, (3) an authoritative transactional source, idempotency, persistence, and a recovery policy.

Do not kill processes or run `REPLICAOF NO ONE` on production to demonstrate write loss.

### 25.8. Clean Up Within the Namespace

```redis
UNLINK lab:repl:004:demo
UNLINK lab:repl:004:single
UNLINK lab:repl:004:aof-check
UNLINK lab:repl:004:counter
UNLINK lab:repl:004:durable
```

Execute on the lab **primary**. Let replicas receive the deletions via replication; never write/delete directly on a read-only replica. If verifying, `GET` from the replica after it catches up. Never use `FLUSHALL`/`FLUSHDB`, change roles, or delete volumes.

## 26. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `SET` OK yet replica returns stale value | Async replication not arrived yet or wrong read node | `INFO replication`, read routing and freshness |
| `WAIT 1 1000` returns 0 | Insufficient replica ACKs within timeout | Check link/lag; do not blindly retry writes |
| `WAIT` called on a different pooled connection from write | Offset does not belong to that connection | Pin same Jedis connection and right primary |
| `WAIT` inside MULTI does not wait as expected | Context forbids blocking | Call after EXEC on same connection |
| `WAITAOF` errors with numlocal=1 | Local AOF disabled or version/ACL unsupported | Verify `INFO persistence`/version |
| `WAITAOF` returns [1,0] | Local fsync achieved, replica fsync not achieved | Compare thresholds, apply policy |
| `NOREPLICAS` | Primary sees too few healthy replicas per config | Network, replica lag, and HA policy |
| `READONLY` on write | Write sent to replica or primary changed role | Refresh topology/primary routing |
| `MASTERDOWN` on replica read | Link down, stale-data mode disallows reads | Health/fallback per consistency rules |
| `master_link_status:down` | Network, auth, TLS, primary unavailable | Check logs/config; do not promote arbitrarily |
| Repeated full syncs | Insufficient backlog, flapping link, replica restarts | Measure write rate and backlog/I/O |
| Incomparable offsets | Different replication history/replid | Check replid/epoch post-failover |
| ACKed yet data lost after failover | Write never reached elected replica or not durable | RPO, WAIT/WAITAOF + backup/idempotency |
| No-persistence primary restarts empty | RAM-only data lost, replica syncs empty dataset | Design persistence/auto-restart/HA |
| Cluster shard stale while other shards healthy | Each primary has its own replication stream | Inspect exact shard/slot |
| HTTP timeout after write | Outcome may already be applied | Reconcile using business operationId |
| `lag=0` yet reads still return stale | `lag` is ACK age, not a per-write barrier | Use proper read/write routing or WAIT |

## 27. Self-Check Questions

**Q1.** Why can a `SET` command that already returned `OK` still vanish after a Redis failover?

**Q2.** How do "ACK on primary", "replica offset ACK", and "AOF fsync" differ?

**Q3.** Is the data-loss window always exactly one second? Name at least four factors that change it.

**Q4.** If primary offset is 12000 and replica offset is 11800 under the same replid, can we conclude the replica is missing 200 commands?

**Q5.** What does the replication backlog help with? Is it a long-term backup?

**Q6.** When does Redis use partial `PSYNC` and when is a full sync needed?

**Q7.** An app changes a password/scope on the primary and immediately reads stale data from a replica. Is this a Redis bug? What should the design do?

**Q8.** Is Sentinel quorum equivalent to a write ACK quorum for each business write?

**Q9.** Does `WAIT 1 1000` returning 0 mean the preceding `SET` never executed?

**Q10.** Why must `WAIT` be called on the same connection that performed the write? How do connection pools affect this?

**Q11.** `WAIT` returned 1, yet the promoted replica is not the one that ACKed. Is the write guaranteed to survive?

**Q12.** `WAITAOF 1 1 1000` returns `[1,0]`. What has been confirmed and what has not?

**Q13.** When local AOF is disabled, can `WAITAOF` with `numlocal=1` be used?

**Q14.** Do `min-replicas-to-write 1` and `min-replicas-max-lag 10` guarantee every write reached a replica when primary returns OK?

**Q15.** What is the `NOREPLICAS` error? What is the impact of turning off the min-replicas policy?

**Q16.** In a three-primary Redis Cluster, does calling `WAIT` on one primary protect writes on the other two primaries?

**Q17.** Why should you never enable blind auto-restart on a no-persistence primary when replicas hold important data?

**Q18.** Does enabling replica read-only mean a replica cannot return stale data?

**Q19.** Why does Redis replication not replace historical RDB/AOF backups?

**Q20.** After a Java timeout, can you unconditionally retry `DECRBY stock 1`?

**Q21.** To monitor data-loss risk, which metrics should be collected beyond replica count?

**Q22.** After a failover, why check `replid` before comparing offsets between two nodes?

**Q23.** Does a Redis cache rebuildable from PostgreSQL need the same guarantees as a payment ledger?

**Q24.** With `WAIT 1 0`, what is the risk to HTTP threads when replicas are down?

### Suggested Answers

1. Primary ACKs before replicas necessarily receive the write; failover can elect a lagging replica.
2. Primary processes RAM, replica ACKs stream, AOF confirms disk fsync.
3. No; network, replica lag, write rate, failover, persistence, topology.
4. No; 200 **bytes of replication stream**, not commands.
5. Helps reconnects use partial sync, not a durable audit log.
6. Compatible replid/history and missing portion in backlog → partial; otherwise full.
7. Async replication allows staleness; use appropriate consistency/routing.
8. No; Sentinel quorum governs failover, not multi-replica write commit.
9. No; write may have succeeded on primary while WAIT lacked ACKs.
10. Write offset is tracked per connection; two different connections lack that basis.
11. Not guaranteed; WAIT reduces risk, not strong consistency.
12. Local fsynced; insufficient replica fsyncs.
13. No if requiring local AOF fsync.
14. No; it checks recent replica ACK count over time, not waiting on every write.
15. Insufficient healthy replicas, primary rejects writes; disabling policy reduces safety.
16. No; each shard/primary has its own stream.
17. Empty restart can cause replicas to resync to an empty dataset.
18. No; read-only restricts writes, not freshness.
19. Replication copies accidental deletions too; backups retain independent recovery points.
20. No; it may have decremented once already; requires operationId/idempotency.
21. Same-history offset gap, lag/last ACK, sync status, WAIT failures, AOF/RDB status, failover events.
22. Offsets are only meaningful to compare within the same replication history.
23. No; design RPO around acceptable data loss.
24. `timeout 0` waits indefinitely, potentially tying up resources for a long time.

## 28. Operations and Data-Safety Design Checklist

| Area | Verification Question | Evidence |
| --- | --- | --- |
| Topology | Where are actual primary and replicas? | `ROLE`, `INFO replication` |
| Network | Replica links up, lag stable? | `master_link_status`, ACK age |
| Replication stream | Same history replid/offset and sufficient backlog? | `INFO replication`, PSYNC/full-sync logs |
| Read routing | Which read paths tolerate staleness? | API contract and read-after-write tests |
| ACK policy | How many replicas for `WAIT`, what timeout? | Integration tests on same connection |
| Durability | Need `WAITAOF`/AOF fsync or just ACK? | Persistence config, crash/restart tests |
| Availability | Could `min-replicas-to-write` reject writes? | RPO/availability policy |
| HA control | How do Sentinel/Cluster pick replicas? | Failover drills and topology logs |
| Cluster | Across how many shards do business writes span? | Key slot map, sharded tests |
| RPO | Is losing acknowledged writes acceptable? | SLA, failure analysis |
| Backup | Are RDB/AOF/offsite backups and restore drills in place? | Backup metadata and restore reports |
| Idempotency | Can timeouts/failovers duplicate side effects? | Operation IDs and dedup tests |
| Security | Do auth/revocation use stale replicas? | Authorization consistency tests |
| Observability | Alerts for lag, ACK failures, failovers? | Dashboards and paging policies |
| Incidents | On NOREPLICAS/READONLY/MASTERDOWN, who decides? | Runbooks/SRE ownership |
| Capacity | Impact of full sync/COW/network buffers on load? | Load tests, memory/network metrics |
| Client | Does Jedis cluster/HA routing & pooling preserve connection? | Dependency/API tests |
| Production gates | Protection verified under real fault tests? | Controlled staging chaos drills |

**You can only claim "sufficiently replicated" with evidence for the specific write and mechanism**; a replica reporting `online` or `lag=0` cannot substitute for a `WAIT` barrier, and a `WAIT` barrier still cannot promise absolute durability.

## References

- [Redis replication — async replication, ID/offset, PSYNC, backlog, min replicas, and data-loss risks](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT — ACKs, same connection, timeouts, and consistency limits](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF — local/replica AOF fsync (Redis 7.2+)](https://redis.io/docs/latest/commands/waitaof/)
- [Redis INFO — replication fields and offset/backlog metrics](https://redis.io/docs/latest/commands/info/)
- [Redis ROLE — role and replication offset information](https://redis.io/docs/latest/commands/role/)
- [Redis REPLICAOF — topology changes and dataset replacement warnings](https://redis.io/docs/latest/commands/replicaof/)
- [Redis PSYNC — partial/full replication synchronization](https://redis.io/docs/latest/commands/psync/)
- [Redis NOREPLICAS — insufficient eligible replicas](https://redis.io/docs/latest/develop/reference/errors/common/noreplicas/)
- [Redis MASTERDOWN — replica link down, stale-data policy](https://redis.io/docs/latest/develop/reference/errors/common/masterdown/)
- [Redis persistence — RDB/AOF and durability impact](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Sentinel — primary monitoring and failover](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis Cluster specification — failover, hash slots, and data safety](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Jedis ServerCommands — waitReplicas / waitAOF API](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/commands/ServerCommands.html)
- [Redis Jedis — Java client, connection/pooling management](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Software — WAIT/WAITAOF and consistency in HA](https://redis.io/docs/latest/operate/rs/databases/durability-ha/consistency/)

**Key takeaway:** Redis replication is **asynchronous** by default: the primary can ACK a write before replicas receive it, and a failover can switch to a history **missing writes already acknowledged to the client**. Replication ID/offset and the backlog help track, resync, and monitor the change stream, yet do not guarantee zero loss. `WAIT` waits for replica ACKs on the **same connection**; `WAITAOF` adds protection via **AOF fsync** confirmation; `min-replicas-to-write` only gates write acceptance on having healthy replicas. All are **risk-reduction measures**, not substitutes for a complete design incorporating **source of truth, idempotency, persistence, backups, failover runbooks, RPO testing, and appropriate read routing**.
