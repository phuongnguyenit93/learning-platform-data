# Full Synchronization, Partial Resynchronization, and Replication Backlog in Redis

In a Redis system with a **primary** and one or more **replicas**, data is replicated to serve reads, increase availability, and support failover. But where does a newly joined replica get its initial data? When the network drops for 10 seconds, does the replica have to copy tens of GB of data all over again? And why does the same network glitch sometimes require only a few MB of synchronization, while other times it triggers a heavy `BGSAVE` and RDB transfer?

The answer lies in three mechanisms:

1. **Full synchronization (full resynchronization):** the primary creates an RDB-style data snapshot, transfers the entire snapshot to the replica, and then sends changes generated during the copy.
2. **Partial resynchronization:** the replica reconnects and receives only the missed portion of the **replication command stream**, when the primary still recognizes the data history and retains the needed stream segment.
3. **Replication backlog:** an in-memory circular buffer on the primary that stores the recent portion of the replication stream to enable partial resync instead of re-transferring the entire dataset.

Redis replicates **asynchronously** by default: the primary does not wait for all replicas to acknowledge every write before returning a result to the client. Therefore, replication analysis must separate **catch-up speed**, **applied data**, **recovery capability after disconnects**, and **durability after failover**.

This lesson belongs to the **Replication** chapter of the Redis module, connecting with String/Hash/Set/Sorted Set/Streams structures, TTL, RDB/AOF persistence, Redis Cluster, Sentinel, Java clients, and performance diagnostics. The focus is on accurately understanding **full sync, partial sync, and the replication backlog**, without treating replication as a strong-consistency mechanism or standalone backup.

> **Terminology:** Redis previously called the two roles *master/slave*; modern documentation typically uses **primary/replica**. Some commands, metric fields, and logs retain `master` or `slave` for compatibility, such as `master_repl_offset` and `slave_repl_offset`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the primary → replica flow under stable connections and during disconnects.
2. Explain the steps of **full synchronization**: handshake, `PSYNC`, `FULLRESYNC`, RDB snapshot, data transfer, snapshot loading, and catching up on incoming writes.
3. Explain **partial resynchronization** and the meaning of the `CONTINUE` response.
4. Understand **replication ID**, **replication offset**, and how the `(replid, offset)` pair identifies a data history branch.
5. Understand the **replication backlog** as a circular buffer measured in **bytes of the replication stream**, not a business event log or keyspace item count.
6. Identify conditions for successful partial sync, reasons that force full sync, and the meaning of the secondary replication ID during failover.
7. Estimate `repl-backlog-size` from data generation rate, expected outage duration, and safety margin.
8. Use `INFO replication`, `ROLE`, `CONFIG GET`, and logs to observe replica and backlog status.
9. Explain trade-offs of disk-based/diskless full sync, COW, RAM, network, replica buffers, and impact on p95/p99 latency.
10. Distinguish replication, `WAIT`, persistence, and failover; understand why replica ACKs do not create an absolute zero-data-loss guarantee.
11. Practice setting up one Redis primary and one replica using Docker, observing full sync, and testing connection recovery.
12. Design metrics, alerts, and operational procedures to reduce repeated full syncs.

## 2. What Does Replication Solve?

A simple topology:

```mermaid
flowchart TB
    App["Java application<br/>writes to primary"] --> P["Primary Redis<br/>accepts writes + generates replication stream"]
    P --> R1["Replica A<br/>receives and applies commands"]
    P --> R2["Replica B<br/>receives and applies commands"]
    R1 --> Read1["Read clients"]
    R2 --> Read2["Read clients"]
    P --> Backlog["Replication backlog<br/>circular buffer in RAM"]
```

Under normal conditions, the primary emits a **stream of commands/effects that modify the dataset** to replicas. These changes can come from:

- `SET`, `HSET`, `SADD`, `ZADD`, `XADD`, and other client write commands.
- Deletions or modifications caused by key expiration/eviction per Redis's replication mechanism.
- Changes that the primary must propagate to replicas to maintain the same data state.

Replicas receive and re-execute the stream in the exact order for that replication history. When network and load are stable, replica state typically **catches up** to the primary after a small delay, though you should not assume replicas always hold the latest data immediately after a client write.

### 2.1. Replication Differs from Backup and Cache

| Concept | Goal | Does Not Automatically Guarantee |
| --- | --- | --- |
| **Replication** | Copies Redis state to replicas for reads/HA | Zero data loss after every failover, multi-version history retention |
| **RDB snapshot** | Saves a point-in-time data snapshot | Durability of writes after the snapshot |
| **AOF** | Logs change stream per durability policy | Zero data loss if fsync configuration/disk failure is unsuitable |
| **Independent backup** | Retains recoverable copies per policy | Automatic high availability |
| **Application cache** | Reduces accesses to primary data source | Data always being the source of truth |

If a client runs an accidental `DEL` on the primary, that change is usually replicated to replicas as well. **A replica is not a backup preserving pre-deletion data.**

### 2.2. Redis Sentinel and Cluster Operate at a Different Layer

Redis Sentinel or Redis Cluster provides mechanisms to detect failures, elect a new primary, and reconfigure roles. **Full/partial sync** is the **underlying data synchronization** mechanism. Automatic role switchover does not mean all replicas received every replication byte before the old primary died.

## 3. Two Core Axes: Replication ID and Offset

Redis needs to know whether a replica shares the same "history branch" as the primary and how far it has read.

### 3.1. Replication ID: Identity of a Data History

Each primary has a **replication ID** (usually shown in the `master_replid` field), a string identifying a replication history. A replica synced with that primary shares that history.

If a new primary is promoted after a failover, it **changes its main replication ID** to denote a new history branch. This matters during network partitions: the old primary may continue accepting writes while the new primary also accepts writes. Two divergent histories must not be treated as identical data merely because their offsets happen to match.

### 3.2. Offset: Position in the Replication Stream

The primary increments its **replication offset** by the **number of bytes generated in the replication stream**, not by:

- Number of keys written.
- Number of `SET` or `INCR` commands.
- Size of the RDB file.
- A wall-clock timestamp.
- Number of business transactions.

For a given history, the pair:

```text
(replication_id, replication_offset)
```

identifies a position/state within the data history. Two instances with the same replication ID but different offsets may be at **two different points in time within the same history**.

Example:

```text
Primary: replid = ABC..., offset = 10 000 000
Replica: replid = ABC..., offset =  9 800 000

The replica may need the stream segment after offset 9 800 000
to catch up to primary — if primary still retains that portion.
```

A difference of ~200,000 is a gap in **replication stream bytes**, not necessarily 200,000 bytes of key memory or 200,000 data items lost.

### 3.3. Distinguishing Emitted, Received, and Applied

When reading metrics, do not conflate all offsets into a single concept:

- The primary-side offset reflects the stream position generated by the primary.
- The replica has an offset reflecting the progress of the stream it has processed/applied.
- Some versions expose read offset separately from processed offset.
- Replicas send progress ACKs to the primary asynchronously.

If a replica trails the primary by 20,000 bytes, that is a signal to check lag, **not proof that 20,000 bytes of commands have not been durably written to disk**. Replication, ACKs, and persistence are three distinct layers.

## 4. Starting Synchronization: Handshake and the PSYNC Command

When a replica is configured to follow a primary, for example:

```text
replicaof redis-primary.example.internal 6379
```

or via an administrative command:

```bash
redis-cli -h replica-host REPLICAOF redis-primary.example.internal 6379
```

the replica opens a connection to the primary and performs a handshake. Depending on version and security, this includes connecting, authentication, pinging, exchanging info/capabilities, and requesting sync.

The central command is:

```text
PSYNC <replication-id> <offset>
```

- **First time with no prior history:** the replica can send the equivalent of `PSYNC ? -1`, requesting a full sync.
- **Previously synced and reconnecting:** the replica sends its known replication ID and corresponding offset to request the missing portion.
- **Primary decides:** if eligible for partial sync, replies `CONTINUE`; otherwise replies `FULLRESYNC` with the history ID/offset and transfers a snapshot.

```mermaid
flowchart TD
    Replica["Replica connects to primary"] --> Handshake["Handshake / AUTH / REPLCONF"]
    Handshake --> PSYNC["PSYNC replid offset"]
    PSYNC --> Match{"History ID valid<br/>and backlog has enough bytes?"}
    Match -->|"Yes"| CONT["CONTINUE<br/>stream missing portion"]
    Match -->|"No"| FULL["FULLRESYNC<br/>RDB snapshot + incoming writes"]
    CONT --> Online["Replica catches up<br/>continues receiving stream"]
    FULL --> Online
```

**Do not invoke `PSYNC` manually from a Java app to operate replicas.** This is an internal protocol command; applications configure replication via `replicaof`/`REPLICAOF` and let Redis manage handshakes, transfers, and resumption.

## 5. How Does Full Synchronization (FULLRESYNC) Happen?

Full synchronization occurs when a replica lacks suitable initial state or cannot continue from an old history.

### 5.1. Detailed Sequence

1. **Replica requests sync:** the primary accepts full sync and announces the reference replication ID/offset in `FULLRESYNC`.
2. **Primary creates snapshot:** via the active replication path, Redis produces an RDB representation of the dataset at a specific point in time, typically through a background child process.
3. **Primary continues processing writes:** client modifications arriving during snapshot creation/transfer are **buffered** so the replica does not miss them.
4. **Transfer snapshot data:** the replica receives the RDB from the primary, via temporary files or diskless streaming depending on configuration.
5. **Replica loads snapshot:** rebuilds the corresponding keyspace; during dataset loading, read availability and memory needs depend on version/mode.
6. **Apply buffered write commands:** the replica executes the stream generated after the snapshot point.
7. **Transition to normal streaming:** the replica receives new commands and periodically ACKs offsets.

```mermaid
sequenceDiagram
    participant R as Replica
    participant P as Primary
    participant W as Writer
    R->>P: PSYNC ? -1 (or insufficient history)
    P-->>R: FULLRESYNC replid offset
    Note over P: Create RDB snapshot
    W->>P: HSET / SET / XADD
    Note over P: Buffer changes while snapshot is created/transferred
    P-->>R: RDB snapshot
    Note over R: Load RDB into memory
    P-->>R: Buffered write commands
    R->>P: REPLCONF ACK offset
    P-->>R: Replication stream continues
```

**Common misconception:** the RDB snapshot is the **baseline data checkpoint**, not all data as of the moment the replica finishes loading. The replica still must apply changes written while the snapshot was created and transferred over the network.

### 5.2. FULLRESYNC Does Not Require Stopping All Writes on the Primary

Redis designs initial copying so the primary keeps serving requests. However, **being non-blocking at the protocol level does not mean zero performance impact**:

- Snapshotting typically requires `fork`ing a child process, which can introduce latency during child creation.
- Copy-on-write (COW) can increase RSS if data mutates heavily while the snapshot is active.
- The network must transfer a large dataset.
- Buffers holding incoming updates can grow.
- The replica must receive, store/load the snapshot, and process writes to catch up.

A large, write-heavy Redis primary forced to full-sync multiple replicas repeatedly can experience elevated p99 latency or substantial RAM/disk/network pressure.

### 5.3. Why Are Repeated Full Syncs a Sign to Investigate?

Suppose a dataset is 40 GB, yet a replica only missed 10 MB of commands during a brief network drop. If partial sync cannot be used, Redis may have to **re-create and re-transfer a snapshot of the entire dataset**, incurring huge cost relative to the actual missing delta.

If logs repeatedly show `FULLRESYNC` after reconnects, inspect the backlog, outage duration, write rate, replication ID changes, restarts/failovers, and timeout settings before blindly adding RAM.

## 6. How Does Partial Resynchronization (CONTINUE) Happen?

When a replica disconnects briefly and comes back, it still knows:

```text
previous replication ID
last processed offset
```

The primary compares histories and checks whether it still holds the needed bytes in the **replication backlog**.

If satisfied:

1. The primary accepts partial resync, responding `CONTINUE` per the protocol version.
2. The replica **does not have to reload a full RDB snapshot**.
3. The primary sends the missing replication stream bytes.
4. The replica processes the missing segment, catches up to the offset, and resumes real-time streaming.

```mermaid
sequenceDiagram
    participant P as Primary
    participant B as Replication Backlog
    participant R as Replica
    Note over P,R: Both synced up to offset 9000
    R-xP: Network disconnect
    Note over P: Continues receiving writes, offset increases to 9600
    P->>B: Retains bytes roughly from 9001 to 9600
    R->>P: PSYNC old-replid 9000
    P->>B: Check history + byte range
    B-->>P: Needed segment still available
    P-->>R: CONTINUE
    P-->>R: Missing byte stream
    R->>P: ACK new offset
```

**Advantage:** avoids the cost of generating a large RDB, transferring the entire dataset, reloading the keyspace, and COW pressure when only a small segment is missing.

### 6.1. Partial Sync Is Not "Sending Each Modified Key"

Redis does not diff the entire keyspace to find changed keys, nor does it send a "list of keys to patch" as a delta between two snapshots. It replays the **contiguous segment of the replication stream** that was missed.

Thus, the important concepts are:

- Replication byte stream.
- Replication ID and offset.
- Byte range still present in the backlog.

Not the number of keys modified during the outage.

### 6.2. Partial Sync Still Consumes Resources

If a replica lags behind and misses hundreds of MB of stream, the primary still has to send that data over the network and the replica has to process it. "Partial" only means **not transferring the full snapshot**, not instantaneous or zero CPU/RAM cost.

If the replica's processing rate stays below the primary's new write rate for an extended period, the replica may never catch up even if the initial reconnect succeeded with partial sync.

## 7. What Is the Replication Backlog?

The **replication backlog** is a **circular buffer** in RAM holding the most recent bytes of the replication stream produced by the primary.

```text
replication stream:  ... [old bytes][...][recent bytes][newest]
                              ^                 ^
                              |                 |
                  backlog_first_byte    master_repl_offset
```

As new data is continuously written, older bytes are **overwritten in the ring buffer** once space runs out. The backlog does not grow unboundedly across all Redis history.

### 7.1. Capacity and History Window

Suppose the backlog is around 4 MiB. If the primary continuously generates replication stream bytes, the buffer can only retain a **maximum recent window measured in bytes**, not a fixed number of minutes.

| Average Stream Rate | 4 MiB Backlog Holds Roughly | Implication |
| --- | --- | --- |
| 256 KiB/s | 16 seconds | A 10-second disconnect may still fit |
| 1 MiB/s | 4 seconds | A 10-second disconnect will usually exceed the window |
| 4 MiB/s | 1 second | Even a very short outage can overflow the backlog |

These numbers are only theoretical divisions **assuming a full backlog and constant rate**. In practice, bursts, metadata, an unfilled backlog, ID changes, or topology changes alter the outcome.

**Key takeaway:** do not size the backlog solely by desired seconds without measuring **peak-hour replication stream bytes/s**.

### 7.2. The Backlog Is Not the Same as a Replica's Output Buffer

Distinguish between:

- **Replication backlog:** byte window used for **partial resynchronization** after reconnect.
- **Per-replica replication output buffer / queue:** pending data the primary is waiting to send to a currently connected replica, with its own limits and slow-client disconnect policy.
- **RDB transfer and write buffer during full sync:** resources incurred while creating/transmitting a snapshot.
- **AOF:** persistence log; does not replace the backlog for serving `PSYNC`.
- **Redis Streams:** application data structure for storing events, not the internal replication stream.

Increasing `repl-backlog-size` can increase partial sync success, but **does not fix an overly slow replica**, weak network, or output buffer overflow.

### 7.3. The Backlog Is Not Infinite History Storage

Once old bytes are overwritten, the primary cannot use them to "replay from an arbitrary timestamp." Do not use the backlog as an audit log or business reprocessing source; it is an internal replication operational mechanism.

## 8. Conditions for Successful Partial Sync

For illustration, consider:

```text
Primary:
  replid = ABC...
  master_repl_offset = 10 000 000
  repl_backlog_first_byte_offset = 5 805 697
  repl_backlog_histlen = 4 194 304

Replica:
  replid = ABC...
  last processed offset = 5 900 000
```

The replica needs the stream **after offset 5,900,000**. If the primary still holds history from 5,805,697 to 10,000,000 and the ID matches, the missing portion is still in the backlog; partial sync can occur.

If the replica's offset were only 5,700,000, the needed portion has already been overwritten in the backlog, so **it cannot resume using only the available bytes**. Full sync becomes the recovery path.

### 8.1. Decision Table

| Scenario | Partial Sync? | Why |
| --- | --- | --- |
| Replica loses network for 2 seconds, stream still in backlog, same replid | **Possible** | Sufficient history remains |
| Replica offline too long, needed bytes overwritten in backlog | **No** | Segment needed for replay was lost |
| Replica has replid from an unrecognized history | **No** | Cannot prove same baseline state |
| Brand-new replica never synced before | **No** | Needs initial snapshot |
| Replica follows new primary after failover, old replid recognized via secondary ID | **Possible** | Depends on offset and backlog |
| Replica has same replid but offset lies outside backlog window | **No** | Matching ID alone is insufficient |
| Syncing while replica lags behind write generation rate | **Catch-up not guaranteed** | Must address load/network/replica capacity |
| Replica holds an arbitrary old snapshot | **Not by default** | Snapshot must carry matching history/offset metadata |

**Note:** in reality the decision process includes handshake details, `PSYNC` versions, backlog state, and offset boundaries. This table illustrates principles, not a byte-by-byte algorithm to implement yourself.

## 9. Secondary Replication ID and Continuity After Failover

Redis maintains a **primary replication ID** and can maintain a **secondary replication ID** along with an offset boundary to support partial sync after failover. This mechanism is typically referred to in the context of **PSYNC2**.

When a replica is promoted to primary:

1. It assumes the primary role and generates a **new primary replication ID**.
2. It saves the **old history's replication ID** as its secondary ID (`master_replid2`).
3. It records the offset boundary of the old history (`second_repl_offset`).
4. Other replicas reconnect and can use the old replid to request continuation, **if the offset is valid and the backlog still suffices**.
5. When conditions are not met, full sync is still required.

```text
Before failover:
  Primary A: replid = AAAAA, offset 5000
  Replica B: replid = AAAAA, offset 5000
  Replica C: replid = AAAAA, offset 4900

After B is promoted:
  New Primary B:
    main replid = BBBBB
    secondary replid = AAAAA
    secondary valid up to corresponding offset

C requests PSYNC using AAAAA, offset 4900
  -> can CONTINUE if secondary history and backlog satisfy.
```

### 9.1. Why Not Keep the Same Replication ID Forever?

If the old primary A still accepts writes during a network partition, it can create a new history diverging from B. If both A and B kept using the same primary ID with overlapping offsets for different data, the `(replid, offset)` pair would lose its ability to uniquely identify a history.

Changing the ID upon promotion prevents that ambiguity. The secondary ID preserves an opportunity for replicas following the old history to continue **within the still-compatible portion**, without guaranteeing partial sync on every failover.

### 9.2. PSYNC2 Does Not Make Replication Strongly Synchronous

The secondary ID mechanism saves full syncs in certain promotion scenarios. It does not guarantee that the new primary holds every write ACKed on the old primary, especially if the promoted replica was lagging.

Always separate:

- **Post-failover catch-up capability** via PSYNC/backlog.
- **Potential data loss** due to asynchronous replication.
- **Durability policies** (RDB/AOF) and replica selection during failover.

## 10. Estimating and Tuning repl-backlog-size

A practical starting rule of thumb:

\[
\text{target backlog}
\ \gtrsim\
\text{stream rate (bytes/sec)}
\times
\text{expected outage duration (sec)}
\times
\text{safety factor}
\]

Measured example:

- Peak-hour replication stream averages **2 MiB/s**.
- Want a replica to have a chance at partial sync after a **30-second** outage.
- Choose safety factor **2** to absorb bursts and estimation error.

\[
2\ \mathrm{MiB/s}\times30\ \mathrm{s}\times2
=120\ \mathrm{MiB}
\]

This is an **initial trial value**, not a universal configuration standard for all systems.

### 10.1. Determining the Stream Rate

Do not derive the rate by dividing database size by uptime. You can measure the **delta of `master_repl_offset` over time**:

```text
t0: master_repl_offset = 100 000 000
t1: master_repl_offset = 108 388 608
elapsed time between t0 and t1 = 4 seconds

approximate rate = (108 388 608 - 100 000 000) / 4
                 = 2 097 152 bytes/s
                 = 2 MiB/s
```

Measure across multiple intervals: average, p95, or high-burst windows—not just a quiet sample. Understand that offset reflects stream bytes; for varying workloads, byte volume can exceed the raw business payload due to framing and corresponding commands.

### 10.2. Configuring the Backlog

Can be configured in the primary's `redis.conf`:

```ini
repl-backlog-size 128mb
repl-backlog-ttl 3600
```

Or inspect current settings:

```bash
redis-cli CONFIG GET repl-backlog-size
redis-cli CONFIG GET repl-backlog-ttl
```

On a lab Redis with administrative privileges, some settings can be changed at runtime:

```bash
redis-cli CONFIG SET repl-backlog-size 134217728
redis-cli CONFIG GET repl-backlog-size
```

`134217728` bytes equals **128 MiB**. Whether runtime config persists across restarts depends on your configuration management mechanism; `CONFIG SET` does not automatically guarantee the config file or Kubernetes ConfigMap was updated. Update declarative configuration through your governance process instead of relying on a temporary change.

### 10.3. Role of repl-backlog-ttl

`repl-backlog-ttl` relates to how long Redis may retain the backlog after **no replicas remain connected**, depending on state and version. It is **not** the TTL of individual events or cache keys.

If the backlog is freed while no replicas are connected, a returning replica may need a full sync even if change volume was small. Conversely, increasing TTL keeps the backlog longer and can consume RAM while no replicas exist.

**Do not confuse:**

- `repl-backlog-size`: byte window capacity.
- `repl-backlog-ttl`: backlog retention time policy when no replicas are attached per Redis mechanics.
- `repl-timeout`: timeout for replication-related operations.
- `repl-ping-replica-period`: ping/heartbeat cadence maintaining the link.

### 10.4. A Larger Backlog Is Not Always Better

Increasing the backlog helps when repeated full syncs stem from **replicas being briefly absent and the missed stream just exceeding the window**. However, it cannot fix:

- Primary restarts resulting in incompatible replication history.
- Newly provisioned empty replicas.
- Huge keyspaces or slow networks making initial full sync expensive.
- Replicas frequently disconnecting due to CPU/RAM/disk exhaustion.
- Output buffer overflow on an online replica.
- Bugs in addressing, auth, TLS, or topology configuration.
- History changes after failover that cannot be resumed.

Measure root causes **before adding gigabytes of backlog** on memory-constrained nodes.

## 11. Observing with INFO replication and ROLE

### 11.1. On the Primary

```bash
redis-cli INFO replication
redis-cli ROLE
```

Examples of common fields:

```text
role:master
connected_slaves:1
master_replid:<primary-replication-id>
master_replid2:<secondary-replication-id>
master_repl_offset:10000000
second_repl_offset:-1
repl_backlog_active:1
repl_backlog_size:134217728
repl_backlog_first_byte_offset:...
repl_backlog_histlen:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
```

These lines are **illustrative samples**, not an actual server snapshot. Field names with `master`/`slave` still exist across many versions; do not treat sample numbers as real environment state.

| Field | Interpretation |
| --- | --- |
| `role` | Primary or replica role |
| `connected_slaves` | Number of connected replicas reported by primary |
| `master_replid` | Primary replication history ID |
| `master_replid2` | Secondary ID usable for a window post-failover |
| `master_repl_offset` | Primary-side replication stream offset |
| `second_repl_offset` | Offset boundary for secondary ID history |
| `repl_backlog_active` | Whether backlog is currently active |
| `repl_backlog_size` | Configured backlog capacity |
| `repl_backlog_first_byte_offset` | Offset of earliest byte still held in backlog |
| `repl_backlog_histlen` | Number of history bytes currently in backlog |
| `slaveN ... offset` | Progress of a replica as seen by primary |
| `slaveN ... lag` | ACK/heartbeat lag indicator as reported by Redis |

**Note:** `lag` on the replica line is an operational metric based on ACK/heartbeat timing per implementation; it does **not** by default equal the seconds of data staleness for a specific request.

### 11.2. On the Replica

```bash
redis-cli -h replica-host INFO replication
redis-cli -h replica-host ROLE
```

Common fields:

```text
role:slave
master_host:...
master_port:6379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:...
slave_repl_offset:...
slave_priority:100
slave_read_only:1
```

- `master_link_status:up` means the replica–primary link currently reports up, **not proof that all data is durably stored**.
- `master_sync_in_progress:1` indicates syncing; exact interpretation of progress fields varies by phase and version.
- `slave_repl_offset` indicates the progress processed by the replica per its own metric.
- High `master_last_io_seconds_ago` signals a need to check network/timeouts, not automatic proof of data loss.
- `ROLE` provides machine-readable output convenient for tools observing status/offsets.

### 11.3. Comparing Offsets Properly

A monitoring tool can compare primary offset and replica offset **when sharing the same replication ID/history**. However, offsets can change rapidly, and two `INFO` commands collected at different times may yield differences that do not represent an atomic snapshot.

Cross-check scrape timestamps, link status, pending full syncs, network bytes, and whether the application allows stale reads. Do not fire alerts on a few bytes of difference from a single point-in-time sample.

## 12. Docker Lab: Observing Initial FULLRESYNC

This lab uses two separate Redis containers, **without Sentinel/Cluster** and **without persistence**, solely to observe full/partial sync protocol behavior. Do not use important data.

### Step 1. Create Network and Two Redis Instances

Shell commands for the Docker CLI:

```bash
docker network create redis-repl-lab

docker run -d \
  --name redis-primary-lab \
  --network redis-repl-lab \
  -p 127.0.0.1:6379:6379 \
  redis:7.4 redis-server --save "" --appendonly no

docker run -d \
  --name redis-replica-lab \
  --network redis-repl-lab \
  -p 127.0.0.1:6380:6379 \
  redis:7.4 redis-server \
  --replicaof redis-primary-lab 6379 \
  --save "" --appendonly no
```

**Notes:**

- The `redis:7.4` image is a pinned choice for lab reproducibility, not a claim of "latest version." Production systems should select a supported and tested version.
- Host ports `6379`/`6380` must be free. On a machine running another Redis, change bindings to avoid conflicts.
- The lab uses an isolated Docker network with no auth/TLS; **never expose these containers to the public internet**.
- Instances lack persistence so **restarts can lose data**, serving to observe replication rather than simulate production durability.

### Step 2. Verify Role and Link

```bash
docker exec redis-primary-lab redis-cli INFO replication
docker exec redis-replica-lab redis-cli INFO replication
docker exec redis-primary-lab redis-cli ROLE
docker exec redis-replica-lab redis-cli ROLE
```

Expected once full sync completes:

- Primary has `role:master`, typically `connected_slaves:1`.
- Replica has `role:slave` and `master_link_status:up`.
- `master_sync_in_progress:0` on the replica.
- Offsets converge closely when no additional writes occur.

If the replica is still loading the RDB, repeat the check after a brief pause; do not read a single metric snapshot and declare replication broken.

### Step 3. Write on Primary and Read on Replica

```bash
docker exec redis-primary-lab redis-cli SET demo:repl:profile:42 Linh
docker exec redis-primary-lab redis-cli HSET demo:repl:metrics requests 1
docker exec redis-primary-lab redis-cli XADD demo:repl:events '*' type created id 42

docker exec redis-replica-lab redis-cli GET demo:repl:profile:42
docker exec redis-replica-lab redis-cli HGET demo:repl:metrics requests
docker exec redis-replica-lab redis-cli XRANGE demo:repl:events - +
```

Once the replica has caught up, you will see the corresponding data. Because replication is asynchronous, **an immediate read** may miss a write just performed; compare link/offset status and retry rather than assuming data corruption.

### Step 4. Inspect Full Synchronization Logs

```bash
docker logs --tail 100 redis-primary-lab
docker logs --tail 100 redis-replica-lab
```

Look for messages indicating sync request, full resync, RDB transfer, and the replica coming online. **Exact log wording varies by version**, so do not hardcode grepping a single phrase as the sole success criterion.

## 13. Follow-Up Lab: Simulating Disconnect and Partial Resync

The goal is to observe that **reconnecting has a chance to CONTINUE** when the replica has not missed too many bytes.

### Step 1. Observe Backlog Before Disconnecting

```bash
docker exec redis-primary-lab redis-cli INFO replication
docker exec redis-primary-lab redis-cli CONFIG GET repl-backlog-size
```

Record:

```text
master_replid
master_repl_offset
repl_backlog_first_byte_offset
repl_backlog_histlen
slave_repl_offset
```

### Step 2. Disconnect Only the Replica's Network

```bash
docker network disconnect redis-repl-lab redis-replica-lab
```

Keep the disconnect brief in the lab. Run a few write commands on the primary:

```bash
docker exec redis-primary-lab redis-cli INCR demo:repl:counter
docker exec redis-primary-lab redis-cli INCR demo:repl:counter
docker exec redis-primary-lab redis-cli SET demo:repl:latest v2
```

While the replica is isolated from the network, it does not receive new commands. The primary continues advancing its offset; the backlog can retain the generated bytes.

### Step 3. Reconnect

```bash
docker network connect redis-repl-lab redis-replica-lab

docker exec redis-primary-lab redis-cli INFO replication
docker exec redis-replica-lab redis-cli INFO replication
docker exec redis-replica-lab redis-cli GET demo:repl:latest
docker logs --tail 100 redis-primary-lab
docker logs --tail 100 redis-replica-lab
```

Once Docker networking and DNS recover, the replica will attempt to reconnect. When history and backlog bytes are valid, logs may show **partial synchronization** or equivalent behavior. If Redis decides on a full sync, inspect offset/backlog/replid and logs before drawing conclusions.

**It cannot be guaranteed 100% in a brief lab that the exact `CONTINUE` line will appear**: timing, version, disconnect behavior, old connection state, and backlog policy all influence the outcome.

### Step 4. Optional: Observe Insufficient Backlog

To observe full sync caused by insufficient backlog, **in an isolated lab** you can:

1. Configure a small backlog on the primary.
2. Disconnect the replica long enough.
3. Write enough demo data that the byte stream exceeds backlog capacity.
4. Reconnect and inspect logs and `INFO replication`.

**Do not perform this in production or on important datasets.** Generating heavy write volume, shrinking the backlog, and forcing full syncs can cause RAM, CPU, disk, and network spikes. Do not run an infinite write loop just to demonstrate the issue.

### Step 5. Clean Up the Lab Environment

```bash
docker rm -f redis-replica-lab redis-primary-lab
docker network rm redis-repl-lab
```

Run only when these two containers/network truly belong to **your lab** and are not used by other services. Never run `FLUSHALL` on a real Redis instance.

## 14. Disk-Based vs. Diskless Full Synchronization

Redis supports variants for snapshot transfer during full sync.

### 14.1. Disk-Based

In the traditional path, the primary produces an RDB via background save and then uses the file to transfer the snapshot to the replica. Pros: can suit systems with fast disks and transfer management; cons: additional disk I/O and snapshot overhead.

### 14.2. Diskless Replication

With `repl-diskless-sync`, the child process can **stream the RDB directly over the network** to replicas, avoiding intermediate RDB file writes on the primary's disk for transfer.

Check:

```bash
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
redis-cli CONFIG GET repl-diskless-load
```

**Do not conflate these parameters:**

- `repl-diskless-sync`: how the primary creates/sends the snapshot to replicas.
- `repl-diskless-sync-delay`: wait window to allow batching multiple replicas needing full sync into one transfer, depending on implementation.
- `repl-diskless-load`: how the replica receives/loads the snapshot in supported versions, with availability/recovery trade-offs.

Diskless **does not skip snapshotting**; it changes how the snapshot is transmitted, not the semantics of full sync. Slow networks or slow replica processing can still cause heavy load.

### 14.3. Tuning Based on Real Bottlenecks

If primary disk is slow but network is fast, diskless can help. If the network is weak or too many replicas sync at once, enabling diskless alone will not solve the load. Benchmark and observe:

- Snapshot creation time and fork latency.
- COW memory and RSS growth under heavy writes.
- RDB transfer throughput.
- Replica dataset load time.
- Catch-up time to latest offset.
- Impact on normal requests and p99.

Do not change multiple replication parameters simultaneously and attribute all improvement or regression to a single setting.

## 15. Slow Replicas, Output Buffers, and Backlog: Three Distinct Problems

A system can suffer repeated full syncs even when the backlog looks large. Classify three states:

### 15.1. Replica Offline Then Reconnects

The main limit is the **missed stream span** relative to the backlog and replication ID. Increasing the backlog can help if this is the cause.

### 15.2. Replica Connected But Unable to Keep Up

The primary must maintain output buffers for a slow replica. If the replica reads too slowly, Redis can close the connection per client output buffer limits or timeouts. Afterward, the replica reconnects and may partial or full sync.

In this case, **merely increasing the backlog without addressing replica CPU, disk, or network may only delay the failure**.

### 15.3. Replica in Full Sync with Long Catch-Up Lag

While the snapshot is transferring/loading, the primary keeps accepting writes. The buffer of incoming changes can grow very large; after loading the RDB, the replica still needs time to apply those updates. If source write rate exceeds catch-up speed, reaching a stable online state can take a long time.

### 15.4. Quick Diagnostic Checklist

| Observation | Hypothesis | Further Check |
| --- | --- | --- |
| Full sync after long outage | Backlog overwritten | Histlen, first offset, write rate, outage duration |
| Full sync right after promotion | Replication ID/history changed | replid2, secondary offset, topology |
| Replica disconnects multiple times per minute | Network/timeout/output buffer | Ping, RTT, output buffer, replica CPU |
| Large snapshot, primary RAM spikes | Fork/COW during full sync | Memory, persistence, RSS, write workload |
| Replica link up but stale data | Replica lag or wrong read routing | Read/apply offsets, read path, monitoring |
| Full sync on newly built replica | No compatible baseline state | Expected behavior |
| Large RAM backlog yet still full syncing | History ID mismatch or buffer lacks needed offset | replid, offset, and backlog state |
| Replica loads slowly | Replica disk/RAM/CPU, large dataset | RDB load logs, memory, I/O |
| Many replicas join simultaneously | Batch RDB transfers / network spike | Diskless delay, replica count, deployment schedule |

## 16. Asynchronous Replication, WAIT, and min-replicas-to-write

### 16.1. A Write That Succeeds on Primary Is Not Guaranteed on Replicas

The sequence can be:

```text
Client: SET order:1001 paid
Primary: returns OK to client
Network primary -> replica: not yet finished transmitting
Primary crashes
Failover selects replica lacking that change
```

Thus, applications cannot take a `SET` `OK` response on the primary as proof that every replica has applied it.

### 16.2. WAIT: Waiting for Replica Progress ACKs

Redis provides the command:

```text
WAIT <numreplicas> <timeout-milliseconds>
```

Practical example over the **same client connection**:

```redis
SET demo:repl:important value
WAIT 1 1000
```

`WAIT 1 1000` asks to wait up to ~1000 ms for at least one replica to acknowledge processing the replication stream up to the preceding writes on **the same client connection**. The returned value is the **number of replicas that ACKed under the command's conditions**, which may be less than 1 on timeout.

**Important:**

- `WAIT` **does not automatically roll back `SET`** if insufficient replicas ACK.
- A replica ACK does not mean data has been durably fsynced to disk.
- Failover can still lose ACKed writes in certain scenarios.
- `WAIT` does not turn Redis into a database with linearizable/quorum commits or distributed transactions.
- Do not send `SET` over connection A and `WAIT` over connection B expecting equivalent write-offset tracking.

### 16.3. min-replicas-to-write and min-replicas-max-lag

On the primary, you can inspect:

```bash
redis-cli CONFIG GET min-replicas-to-write
redis-cli CONFIG GET min-replicas-max-lag
```

This policy can require a minimum number of replicas with recent ACKs for the primary to **continue accepting writes**. Conceptual example:

```ini
min-replicas-to-write 1
min-replicas-max-lag 10
```

If there are not enough "sufficiently fresh" replicas under this mechanism, the primary can reject writes. However, it **does not wait for per-command ACKs** and does not guarantee zero data loss. It is a guardrail reducing risk when a primary becomes isolated.

**Trade-off:** raising this requirement can reduce write availability during replica/network incidents; choose based on RPO and business needs.

## 17. Reading from Replicas and Consistency

Replicas are useful for offloading read queries from the primary, but carry the risk of stale reads.

### 17.1. Read-After-Write

Example:

```text
T0: Java writes SET user:42:status active to primary -> OK
T1: Java reads GET user:42:status from replica
T2: Replica receives and applies the command
```

If `T1` arrives before `T2`, Java can read the old state.

Mitigations:

1. Route requests needing **read-your-writes** to the primary for a window or the entire related flow.
2. Use `WAIT` when appropriate to reduce the chance of stale reads on an ACKed replica, while knowing which replica is read and understanding there is no topology-wide strong guarantee.
3. Embed versions in data, compare versions, and fall back to the primary when a replica is not fresh enough.
4. Use replicas only for APIs that tolerate a few seconds of delay or temporary divergence.

### 17.2. Stale Data Cannot Be Fixed Simply by a Large Backlog

`repl-backlog-size` primarily helps **recover after interrupted connections**, not directly reduce steady-state replication lag on healthy links. If a replica consistently lags behind, inspect CPU/network/output buffers rather than merely enlarging the backlog.

### 17.3. Replicas Are Not Independent Write Sources

Redis replicas default to read-only under standard configuration. Do not turn a replica into a second primary for "faster writes" expecting Redis to merge two data branches: that is not how primary–replica replication works.

## 18. Java Lettuce: Reading INFO replication and Verifying Convergence

Java 17 example illustrating **two separate connections**, one pointing to primary at host port 6379 and one pointing to replica at host port 6380 per the Docker lab in Section 12.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class ReplicationReadDemo {
    public static void main(String[] args) throws Exception {
        RedisClient primaryClient =
                RedisClient.create("redis://127.0.0.1:6379");
        RedisClient replicaClient =
                RedisClient.create("redis://127.0.0.1:6380");

        try (StatefulRedisConnection<String, String> primaryConnection =
                     primaryClient.connect();
             StatefulRedisConnection<String, String> replicaConnection =
                     replicaClient.connect()) {

            RedisCommands<String, String> primary =
                    primaryConnection.sync();
            RedisCommands<String, String> replica =
                    replicaConnection.sync();

            String key = "demo:repl:java:profile:42";
            String value = "v3";

            primary.set(key, value);
            System.out.println("Primary = " + primary.get(key));

            // Asynchronous replication: may need a moment to catch up.
            boolean caughtUp = false;
            for (int attempt = 0; attempt < 10; attempt++) {
                if (value.equals(replica.get(key))) {
                    caughtUp = true;
                    break;
                }
                Thread.sleep(100);
            }

            System.out.println("Replica caught up = " + caughtUp);
            System.out.println("Primary replication info:");
            System.out.println(primary.info("replication"));
            System.out.println("Replica replication info:");
            System.out.println(replica.info("replication"));

            if (!caughtUp) {
                System.out.println(
                        "Check link, offsets and server logs; " +
                        "do not assume the write was lost");
            }
        } finally {
            replicaClient.shutdown();
            primaryClient.shutdown();
        }
    }
}
```

**Takeaways:**

- A `SET OK` response on the primary does not guarantee an immediate `GET` from a replica returns the new value.
- A bounded polling loop serves only for **observing convergence in a lab**. It does not replace consistency design or circuit breakers in production APIs.
- `info("replication")` is used to inspect link/offset; production parsers should handle fields that may vary by Redis version.
- If the application must read data immediately after writing to make critical decisions, prefer the primary or an explicit versioning/read-routing protocol.

### 18.1. Java Cluster/Sentinel Requires Role-Aware Routing

In Redis Sentinel, a Java client can automatically discover the new primary if properly configured. In Redis Cluster, the client must identify the primaries/replicas of each shard. **Do not use a fixed endpoint assuming its role remains unchanged after failover**.

With read-from-replica, verify whether the driver retries/routes to another node on timeout; a read after failover can observe a different history if the application has not defined consistency requirements.

## 19. Backlog and Recovery Across Restarts

### 19.1. Primary Restarts Can Break Partial Sync Eligibility

If a primary restarts in a way that creates a new replication history or lacks the corresponding backlog, a reconnecting replica may be unable to prove its baseline dataset is still compatible and will have to full sync.

Do not assume that simply because a replica keeps its dataset on disk it can partial sync with any freshly restarted primary.

### 19.2. Replica Restarts and Replication Metadata

In certain Redis-supported shutdown/restart paths, replication metadata associated with RDB can help a replica resume from an earlier state. However, partial sync success after a restart depends on shutdown method, persistence format, replid/offset history, and remaining backlog on the primary.

**Do not assume:** a replica restored from any old AOF/RDB necessarily has enough metadata for `PSYNC CONTINUE`. When upgrading, test specifically with your active persistence mode and replica stop/start procedures.

### 19.3. Integration with Sentinel and Cluster

When Sentinel or Cluster promotes a replica and other replicas switch over, the secondary ID may permit partial sync. However:

- The promoted replica may not have received every write command from the old primary.
- After failover, the new primary creates a new primary replication history.
- Replicas lacking compatible history or missing backlog still need a full sync.
- The application may need to reconcile data against business sources after failover.

**Never treat "having 3 replicas" as a guarantee of RPO = 0.**

## 20. Common Errors and Anomalies

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| New replica starts and full syncs | No baseline state | Normal; monitor duration and resources |
| Every brief network blip causes full sync | Backlog too small or invalid history ID | Compare replid/offset, backlog first/histlen, stream rate |
| Full sync slow despite low CPU | Large dataset, slow disk or network transfer | Measure RDB transfer, evaluate diskless if appropriate |
| Primary RAM spikes during sync | Fork/COW, replication buffers, multiple replicas | Monitor RSS, memory, and write rate |
| Replica `master_link_status:down` | Network, DNS, ACL, TLS, timeout, primary unavailable | Check logs and connection configuration |
| Replica `master_sync_in_progress:1` prolonged | Snapshot transfer/loading incomplete | Measure RDB bytes, disk, CPU, and buffers |
| Replica link up but GET returns stale | Replication lag or wrong node routing | Compare offsets/versions and read routing |
| Primary offset rises rapidly during writes | Stream generates many bytes | Measure peak bytes/s, reconsider backlog |
| Backlog active but insufficient bytes | Long outage or write burst | Size up from metrics or reduce outages |
| Large RAM backlog yet still full syncing | Different replid / changed history / invalid offset | Check failover, primary restart, secondary ID |
| Replica disconnects due to slowness | Client output buffer/IO bottleneck | Reduce load, upgrade network, inspect buffer limits |
| `WAIT` times out or returns 0 | Not enough replicas ACKed in time | Check link/lag, do not blindly retry writes |
| Writes rejected when replicas lost | `min-replicas-to-write` or other safety policy | Check configuration and availability SLA |
| Write ACKed before failover goes missing | Asynchronous replication | RPO, WAIT/durability, source of truth and recovery |
| Replica returns WRONGTYPE/READONLY on app write | Replica is read-only or wrong endpoint used | Route writes back to primary |
| Full sync after replica restart | Insufficient metadata/offset for partial | Check shutdown/persistence and history |
| Logs full of repeated sync/disconnect | Unstable network/timeouts or overloaded replica | Classify by phase, measure latency/CPU/network |

## 21. Designing Operational Dashboards and Alerts

No single metric proves "replication is healthy." Monitor at least:

| Group | Suggested Metrics | Purpose |
| --- | --- | --- |
| Topology | Primary/replica role, connected replica count | Detect missing replicas |
| Health | `master_link_status`, last I/O, sync in progress | Detect disconnects |
| Progress | Primary offset, replica read/applied offset | Track catch-up ability |
| Backlog | Active/size/histlen/first offset | Predict partial sync window |
| Rate | Offset delta over time | Measure stream bytes/s and bursts |
| Recovery | Full sync/partial sync counts, catch-up duration | Evaluate efficiency and outages |
| Resources | RAM, RSS/COW, output buffers, CPU | Evaluate sync cost |
| Transport | Network throughput, RTT, socket errors | Diagnose slow replicas |
| Durability | AOF/RDB status, replica ACKs, failover events | Assess data-loss risk |
| User impact | Stale reads/version lag, request p95/p99 | Connect performance to business impact |

### 21.1. Cause-Based Alerting

There is no universal threshold valid for every Redis. Reference alert types to include:

- Replica down beyond acceptable threshold.
- Sustained byte/time lag while replica remains connected.
- Multiple full syncs within a short interval.
- Backlog window at peak stream rate smaller than target outage duration.
- Sharp rise in fork duration/COW/RSS during full sync.
- Replica output buffer growth and disconnects.
- RDB load/transfer exceeding operational limits.
- `WAIT` frequently returning fewer than requested.
- Failover occurring alongside missing data or read-after-write violations.

Set thresholds based on RPO/RTO, throughput, and real load. There is no universal "1-second lag is safe" rule for all systems.

### 21.2. Ordered Incident Response Procedure

1. Verify accurate topology: who is currently primary, which replicas follow whom.
2. Check links: `INFO replication` on **both primary and replicas**.
3. Determine whether the replica is streaming, partial syncing, or full syncing.
4. If full syncing, inspect logs to see if caused by insufficient backlog, replid change, restart, or other factors.
5. Measure offset rate and backlog window before changing size.
6. Check diskless/RDB, CPU, COW, RAM, and network.
7. Check persistence/replica lag before routing reads or failing over.
8. After tuning, monitor whether full sync count drops and p99 improves.

## 22. Case Study: Insufficient Backlog During a Network Outage

A Redis primary holds **20 GiB of data** with two replicas. At peak hours, the replication stream averages **4 MiB/s**. One replica loses connectivity for **90 seconds**, while the backlog is only **64 MiB**.

### 22.1. Estimating Missed Bytes

\[
4\ \mathrm{MiB/s}\times90\ \mathrm{s}=360\ \mathrm{MiB}
\]

The replica may have missed roughly 360 MiB of replication stream assuming steady load. With only a 64 MiB backlog and continuous streaming, the needed bytes were overwritten. Even under the same history ID, the primary **no longer holds enough data** for partial resync, making full sync the expected outcome.

### 22.2. Why Does the Incident Last Even Longer?

Full sync generates and transfers a snapshot of the 20 GiB dataset while the primary keeps accepting writes. The replica must load the snapshot and catch up. If full sync occurs right at peak traffic, CPU/RAM/network contention can make the replica catch up even more slowly.

### 22.3. Multi-Layered Improvements

- **Backlog:** use peak stream rate and target outage duration to test a larger size with burst headroom.
- **Network:** find the root cause of the 90-second outage; fix disconnects rather than only enlarging the backlog.
- **Replica capacity:** ensure enough RAM/disk/CPU to catch up and avoid repeated disconnects.
- **Diskless:** evaluate if disk-based RDB transfer is the main bottleneck.
- **Monitoring:** alert before the backlog window shrinks below real outage durations.
- **Durability/availability:** determine whether the app reads stale replicas and whether RPO is acceptable.

### 22.4. What If the Backlog Is Increased to 512 MiB?

At a steady 4 MiB/s stream, the theoretical window is roughly:

\[
512\ \mathrm{MiB}/(4\ \mathrm{MiB/s})=128\ \text{seconds}
\]

A 90-second outage **has a chance** of partial sync when the replid remains valid and the backlog retains sufficient stream. However, larger peak bursts or a failover changing history can still lead to full sync. Do not write an SLA stating "a 512 MiB backlog guarantees surviving every 90-second outage."

## 23. Practice Exercises with Answers

**Q1.** A primary has an 8 GiB dataset, and a replica loses network for 5 seconds. The replication backlog retains the missed stream and replids match. Is a full sync needed?

**Answer:** Usually **no**. The replica can partial sync via `PSYNC`/`CONTINUE` by fetching the missed stream segment instead of downloading an 8 GiB RDB.

**Q2.** `master_repl_offset` increases by 20,000 after 10 `SET` commands. Can we say Redis created 20,000 more keys?

**Answer:** No. Offset measures **replication stream bytes**, not key count, command count, or dataset memory size.

**Q3.** Why is sharing the same replid not enough for partial sync?

**Answer:** The replica's offset must also fall within the history the primary **still retains**. If the needed bytes were overwritten from the backlog, full sync is required.

**Q4.** `repl-backlog-size=4 MiB`, steady stream 1 MiB/s. Will a 12-second outage reliably partial sync?

**Answer:** No. The theoretical window is about 4 seconds when the backlog is full. A 12-second outage generates ~12 MiB of stream, exceeding retention; full sync will very likely be needed.

**Q5.** Does full sync freeze all client writes on the primary until the replica finishes loading?

**Answer:** No under normal design. The primary keeps processing writes and buffering updates; however, fork/COW/disk/network can increase latency and resource pressure.

**Q6.** Once Redis full sync finishes sending the RDB, is the replica guaranteed to be caught up?

**Answer:** Not necessarily. The replica still must apply writes generated during snapshot creation/transfer and continue streaming up to the near-current offset.

**Q7.** After failover, the new primary has a different replid. Must all replicas full sync?

**Answer:** No. Redis has the secondary ID/PSYNC2 mechanism to continue the old history within valid offset boundaries if the backlog still suffices.

**Q8.** Will increasing `repl-backlog-size` make an online but slow-processing replica run faster?

**Answer:** No. The backlog helps recover **after disconnects**. A chronically slow replica requires checking network, CPU, disk, output buffers, and source write rate.

**Q9.** `WAIT 1 1000` returns `1`. Can we conclude the write is durably persisted across all failovers?

**Answer:** No. The command only provides replication progress confirmation from the desired number of replicas, not fsync or strong quorum commit.

**Q10.** When reading from a replica right after writing to the primary, can the app see stale data?

**Answer:** Yes. Asynchronous replication creates a stale-read window. Use the primary for paths needing read-your-writes, or appropriate version/wait/read-routing mechanisms.

**Q11.** Does `repl-backlog-ttl` delete keys after that many seconds?

**Answer:** No. It relates to retaining the backlog when no replicas remain connected, not application data TTL.

**Q12.** A primary holds a 20 GiB dataset, stream 4 MiB/s; a replica is offline 90 s, backlog 64 MiB. How should this be handled?

**Answer:** Estimated missed data is ~360 MiB so the current backlog is insufficient; full sync is needed. Investigate the outage and evaluate increasing the backlog with headroom alongside network/RAM/disk capacity and full sync cost.

## 24. Production Deployment Checklist

Before operating Redis replication:

1. **Topology:** primary and replicas belong to the right instance/shard, with role/routing updated on failover.
2. **Handshake:** auth/ACL/TLS/DNS and `replicaof` configuration tested.
3. **Freshness:** application defines which APIs may read replicas and acceptable staleness levels.
4. **RPO/RTO:** clear targets for data loss and recovery time.
5. **Persistence:** RDB/AOF and backups evaluated separately; replicas are not treated as complete backups.
6. **Backlog:** peak `master_repl_offset` rate measured and size calculated from target outage window.
7. **Backlog TTL:** `repl-backlog-ttl` and its behavior when no replicas are connected understood.
8. **Full sync:** fork/COW/diskless/RDB transfer and RAM headroom measured?
9. **Buffers:** replica output buffers and slow-client status monitored?
10. **Partial sync:** brief reconnects tested and logs/INFO observed?
11. **Failover:** replid2/secondary offset and post-promotion sync path tested?
12. **Replication lag:** dashboard tracks link, progress, last I/O, and distinguishes byte lag/ACK/data staleness?
13. **Backpressure:** preventing simultaneous full syncs of many replicas from exhausting CPU/RAM/network?
14. **Writes:** if using `min-replicas-to-write`, write rejections accepted when replicas are lacking?
15. **WAIT:** same client connection, timeouts, and handling when ACK count is below target verified.
16. **Java:** driver detects new roles, retries reasonably, and never routes writes to replicas?
17. **Cluster/Sentinel:** routing, promotion, reconfiguration, and observability compatible with version.
18. **Security:** replication links not exposed publicly; credentials/TLS properly managed.
19. **Recovery:** able to restore from backups and validate keyspace/offsets post-incident.
20. **Acceptance:** performance measured both during normal operation **and during sync** under near-real workload.

## 25. Key Takeaways

- **Full sync:** primary creates/transfers an RDB snapshot, buffers incoming writes, and sends them so the replica catches up. This is an expensive recovery path when history cannot be continued.
- **Partial sync:** replica requests missed stream using `PSYNC replid offset`; primary can reply `CONTINUE` if history and backlog remain valid.
- **Replication backlog:** in-memory circular buffer measured in **replication stream bytes**, not an event log, TTL cache, or list of modified keys.
- **Same replid is not enough:** replica offset must still lie within the history retained by the primary. Needed data overwritten → full sync.
- **Secondary replication ID/PSYNC2** lets some replicas continue across failover; not every failover forces full sync, yet zero data loss is still not guaranteed.
- **Backlog sizing** uses peak-hour stream bytes/s × target outage × safety factor; enlarging size helps only when the backlog window was too short.
- **`INFO replication` and `ROLE`** help inspect role, link, ID, offset, and backlog; never use a single offset alone to conclude durability.
- **Diskless full sync** changes snapshot transport, without removing RDB cost or guaranteeing partial sync.
- **`WAIT` and `min-replicas-to-write`** can reduce risk but do not make Redis an absolutely strongly synchronous system.
- **Replicas can be stale**, even when the link is up; read routing and consistency requirements must be designed at the application level.

Understanding the relationship between **replication ID, offset, and backlog** lets you accurately answer "will this reconnect require copying the entire dataset again?". Good design requires both **maintaining an adequately sized partial resync window** and **reducing causes of replica disconnects**, ensuring sufficient resources for unavoidable full syncs, and maintaining separate durability and failover plans.

### Redis References

- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [PSYNC command](https://redis.io/docs/latest/commands/psync/)
- [WAIT command](https://redis.io/docs/latest/commands/wait/)
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
