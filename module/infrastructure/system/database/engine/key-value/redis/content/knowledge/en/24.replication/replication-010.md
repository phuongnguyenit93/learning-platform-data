# Network Capacity, Client Output Buffers, and Large-Dataset Synchronization in Redis

Redis replication maintains one or more **replicas** receiving data from a **primary** to scale reads, improve availability, and support failover. Once a dataset grows to tens or hundreds of GiB, synchronization is no longer just setting `REPLICAOF` and waiting: **network bandwidth, incoming write rate, replication backlog, client output buffers, fork/COW, RDB loading, and host resource limits** jointly determine whether the system synchronizes reliably.

A slow replica forces the primary to queue pending data in memory. If it exceeds output buffer limits, Redis closes the replica connection; if the backlog cannot cover the missing span, the replica must restart **full synchronization** from scratch. On large datasets, a loop of **full sync → slowdown → disconnect → full sync** exhausts bandwidth, CPU, RAM, and disk, and can even degrade latency for Java client requests unrelated to replication.

This lesson belongs to the **Replication** chapter of the Redis module, linking to key/data design, TTL, RDB/AOF persistence, Redis Cluster/Sentinel, Java clients, and performance observability. The focus is on **sizing capacity, inspecting buffer limits, and designing safe runbooks**, rather than tweaking one config parameter blindly when replication fails.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **full resynchronization** from **partial resynchronization** via `PSYNC`.
2. Explain the roles of **replication ID, byte offset, and replication backlog**.
3. Roughly calculate **RDB transfer time** and **volume of new writes generated during full sync**.
4. Distinguish the **replication backlog** from **replica connection output buffers**.
5. Read **`client-output-buffer-limit replica`** configuration with hard and soft limits.
6. Analyze why a network-slow replica gets disconnected and loops into repeated full syncs.
7. Describe **disk-backed** and **diskless replication**, fork/COW costs, and RDB loading.
8. Read **`INFO replication`**, **`INFO stats`**, **`INFO memory`**, and **`CLIENT LIST TYPE REPLICA`**.
9. Identify network, disk, CPU, RAM, lag, and full/partial sync metrics.
10. Plan replication capacity across multiple replicas, multiple AZs, or Redis Cluster.
11. Recognize consistency limits, durability boundaries, and Java application impacts when reading replicas.
12. Build labs, capacity exercises, and runbooks when a large replica gets stuck in a resync loop.

## 2. Primary–Replica Model and Data Flow

~~~mermaid
flowchart LR
    A["Java writers"] --> P["Redis primary"]
    P -->|"Replication stream"| R1["Replica A"]
    P -->|"Replication stream"| R2["Replica B"]
    R1 --> RA["Java read traffic"]
    R2 --> RB["Java read traffic"]
~~~

In steady state, the primary processes client writes and emits a **replication stream** containing the operations needed for replicas to reproduce the dataset. Replicas periodically report received/processed progress via replication offsets. Redis replication is fundamentally **asynchronous**: the primary does not wait for replicas to persist every write before replying to clients.

### 2.1. Three Mechanisms to Distinguish

| Mechanism | When It Occurs | Primary Payload Transferred |
| --- | --- | --- |
| **Steady-state replication** | Replica connected and keeping up | Stream of new changes |
| **Partial resynchronization** | Replica reconnects; compatible history and backlog suffice | Missed segment of replication stream |
| **Full resynchronization** | New replica or partial sync impossible | Full RDB snapshot plus subsequent changes |

Full sync demands far more resources because it transfers the **entire dataset**, not just recent writes.

### 2.2. Replicas Are Not Synchronized Instantaneously

Replicas can **lag** behind the primary. An application sending `SET` to the primary and immediately calling `GET` on a replica can read stale data without read-your-writes routing or lag checks.

Replication also does not replace AOF/RDB backups; accidentally deleting data on the primary replicates to replicas.

## 3. PSYNC, Replication ID, and Offset

Redis uses **`PSYNC`** to negotiate partial resynchronization. Each replication history is identified by a **replication ID**; position in the stream is identified by a **byte offset**.

~~~text
Replication ID: history-AAA (illustrative)
Primary offset:  2,000,000,000 bytes
Replica offset:  1,985,000,000 bytes

Byte offset lag ~ 15,000,000 bytes
~~~

Offset is **bytes in the replication stream**, not key count, request count, or timestamps. A single `HSET` with a large payload advances the offset more than thousands of tiny `INCR`s.

### 3.1. Requesting Partial Sync

A reconnecting replica can request the missing segment using its known replication ID and offset.

~~~text
Replica                         Primary
   |------ PSYNC replid offset ---->|
   |<----- accept partial sync -----|
   |<----- missing stream segment --|
   |<----- new writes --------------|
~~~

If the primary still holds the matching history and needed stream segment, rebuilding a full dataset snapshot is avoided.

### 3.2. When Is Full Sync Required?

Common triggers:

- New replica lacking a valid offset.
- Replica disconnected too long; backlog overwrote needed replay bytes.
- Replication ID/history no longer compatible.
- Primary restarted/failed over without preserving partial-sync history.
- Topology or version state forbids continuing partial sync.

### 3.3. Secondary Replication ID During Failover

Redis maintains a secondary replication ID mechanism in failover scenarios to support continuing partial sync along old history within valid limits. Never assume every failover forces all replicas into full sync.

Still, **a compatible ID still requires the missing bytes in the backlog**. If overwritten from the buffer, full sync is still needed.

## 4. Replication Backlog: Byte Window for Reconnects

The replication backlog is a **size-bounded buffer** on the primary retaining a recent portion of the replication stream to serve partial resynchronization.

Visualizing:

~~~text
Primary replication stream:
[long overwritten] ... [backlog holds recent segment] -> latest offset
                         ^                     ^
                     first offset          current offset

Replica drops:
  If missed span still in backlog -> partial sync.
  If missed span overwritten      -> full sync.
~~~

Inspecting:

~~~bash
redis-cli INFO replication
redis-cli CONFIG GET repl-backlog-size
redis-cli CONFIG GET repl-backlog-ttl
~~~

Key fields include:

| Field | Meaning |
| --- | --- |
| **master_replid** | Current replication history ID |
| **master_repl_offset** | Primary's current offset |
| **repl_backlog_active** | Whether backlog is active |
| **repl_backlog_size** | Configured backlog capacity |
| **repl_backlog_first_byte_offset** | Earliest byte offset still stored |
| **repl_backlog_histlen** | History length currently retained in backlog |
| **repl-backlog-ttl** | Retention policy when no replicas remain connected per server semantics |

### 4.1. Backlog Size Does Not Scale with Dataset Size

A 100 GiB dataset does not require a 100 GiB backlog. The backlog covers **writes generated while a replica is disconnected**, not a copy of the entire dataset.

If the application writes rarely, a modest backlog covers a relatively long outage. If the write rate is very high, the exact same backlog covers only a very short window.

### 4.2. Estimating the Reconnect Window

Given backlog size $B$ and replication stream generation rate $W$ (bytes/s):

\[
T_{\mathrm{coverage}}\approx \frac{B}{W}
\]

Suppose a **256 MiB** backlog and a stream growing at **12 MiB/s**:

\[
256/12\approx 21.3\ \text{seconds}
\]

A replica disconnected for **two minutes** cannot rely on a 21-second window for full replay while writes continue steadily.

**This is an estimation model**, not a guaranteed Redis TTL. Stream rates can burst, and the backlog is a circular buffer subject to history/ID constraints.

### 4.3. Size Backlog for Peak Rate, Not Just Average

If write rate averages 2 MiB/s yet peaks at 20 MiB/s during busy hours, a 256 MiB backlog covers over two minutes during quiet hours yet barely ~12.8 seconds at peak.

Use **peak or p95/p99 replication stream generation rates**, expected reconnect duration, and a safety margin.

## 5. Backlog vs. Replica Output Buffer

This is the most crucial memory distinction:

| Component | Purpose | When It Matters |
| --- | --- | --- |
| **Replication backlog** | Retains recent replication stream history for reconnect/partial sync | Temporary disconnections |
| **Replica client output buffer** | Buffers pending data primary hasn't sent yet to a live replica | Slow-reading replica, congested network |
| **Client input/query buffer** | Buffers incoming command bytes from clients | Huge requests / unprocessed commands |
| **AOF buffers** | Serves persistence writes | fsync/rewrite |
| **Full-sync RDB snapshot/buffers** | Transfers initial dataset | Full synchronization |

A huge backlog **does not stop** a slow connected replica from being disconnected by output buffer limits. Conversely, enlarging output buffers cannot restore history already overwritten in the backlog while a replica was disconnected.

### 5.1. Backlog Suffices Yet Replica Still Drops

~~~text
Primary generates replication stream: 30 MiB/s
Network/replica absorbs:              10 MiB/s
Theoretical queue growth:             20 MiB/s
~~~

As pending data builds continuously, output/network buffers fill up. The primary enforces buffer limits and closes the replica connection even while the backlog still holds history.

### 5.2. Redis 7+ Shares Some Buffer Memory

In Redis 7+, replication buffers can share memory with the replication backlog, so fields like **`mem_clients_slaves`** may appear low or 0 when replicas do not add separate allocations; **`mem_total_replication_buffers`** gives the broader picture.

**Never mechanically add `mem_clients_slaves` + `mem_replication_backlog` assuming it is always total overhead.** Interpret metrics according to your Redis version and memory-sharing behavior.

## 6. Output Buffer Limits for Replica Connections

Redis limits output buffers per client class to prevent a slow client from holding unbounded unsent data in RAM.

Inspect configuration in an authorized environment:

~~~bash
redis-cli CONFIG GET client-output-buffer-limit
redis-cli CLIENT LIST TYPE REPLICA
~~~

Illustrative config using `redis.conf` syntax:

~~~conf
client-output-buffer-limit replica 256mb 64mb 60
~~~

Meaning:

- **replica**: applies to replica connections (older configs/versions may use `slave`).
- **256mb**: **hard limit**; exceeding it triggers Redis to close the connection promptly.
- **64mb**: **soft limit**.
- **60**: seconds the buffer must stay **continuously** above the soft limit before Redis closes the connection.

While common in Redis documentation examples, **never assume** these exact numbers match every production deployment.

### 6.1. Hard vs. Soft Limits

| Limit | Enforcement | Operational Meaning |
| --- | --- | --- |
| **Hard** | Closed when threshold hit per server logic | Prevents one connection from consuming runaway RAM |
| **Soft** | Buffer stays above threshold continuously for duration | Absorbs short bursts while rejecting prolonged backlogs |

If the buffer briefly exceeds the soft limit and drops back below it, the soft timer resets per Redis mechanics.

### 6.2. Output Limits Do Not Replace Network Capacity

If the primary emits 30 MiB/s while a replica receives only 10 MiB/s long-term, raising the hard limit from 256 MiB to several GiB **only delays the failure**.

The real fix must address **write rate, bandwidth, replica CPU/I/O, congestion, and network topology**. Buffers absorb short bursts; they cannot replace an adequately provisioned link.

### 6.3. Never Tweak Limits Directly in Production to Experiment

Redis allows runtime adjustments to many settings, yet raising output buffers increases memory pressure and affects `maxmemory`/eviction.

Before modifying, calculate combined overhead across multiple lagging replicas, capacity headroom, OOM risk, and rollout/rollback steps.

## 7. CLIENT LIST: Reading Replica Buffers

~~~bash
redis-cli CLIENT LIST TYPE REPLICA
~~~

A result line may contain fields like:

~~~text
id=42 addr=10.0.0.12:43852 flags=S
obl=0 oll=10 omem=10485760
cmd=replconf ...
~~~

This is **illustrative data**, not a live capture. Key fields:

| Field | Meaning |
| --- | --- |
| **flags=S** | Connection identified by Redis as a replica |
| **addr** | Peer IP/port |
| **obl** | Fixed output buffer length |
| **oll** | Number of items in output list |
| **omem** | Memory used for output buffer per version model |
| **tot-mem** | Total reported client memory when supported |
| **age/idle** | Connection age and idle duration |
| **cmd** | Latest command or activity type |

Redis may add or rename fields across versions; monitoring parsers should match by field name and ignore unknown keys.

### 7.1. A Single Snapshot Does Not Show Growth Rate

Seeing `omem=20 MiB` requires sampling at **multiple timestamps** to know whether it is shrinking, growing, or oscillating. A brief burst may be harmless; sustained growth signals trouble.

### 7.2. Use CLIENT LIST to Correlate Specific Replicas

`INFO replication` on the primary reports connected replicas, offsets, and lag. `CLIENT LIST` adds visibility into output buffers. Match by address or connection ID where possible; never see total Redis memory rise and blindly blame one replica.

## 8. INFO replication: Observing Progress and Lag

~~~bash
redis-cli INFO replication
redis-cli ROLE
~~~

On the primary, visible fields may include:

~~~text
role:master
connected_slaves:2
master_replid:...
master_repl_offset:2000000000
repl_backlog_active:1
repl_backlog_size:268435456
repl_backlog_histlen:268435456
slave0:ip=10.0.0.12,port=6380,state=online,offset=1985000000,lag=1
slave1:ip=10.0.0.13,port=6381,state=online,offset=1999000000,lag=0
~~~

These lines are **simulated examples**, and `INFO` may retain `slave` in field/role names for backwards compatibility.

### 8.1. Byte Offset Gap

For `slave0`:

\[
\text{offset gap}=2{,}000{,}000{,}000-1{,}985{,}000{,}000
=15{,}000{,}000\ \text{bytes}
\]

This is a difference in **byte offsets**, not directly equal to **seconds of lag**. Estimating time requires a realistic stream rate and understanding how far ACKs have arrived.

### 8.2. The Lag Field Is Not Just Byte Gap

On the `INFO` replica line, `lag` typically tracks seconds since the last ACK/interaction per Redis mechanics. Do not naively interpret **`lag=1`** as "the replica is behind by exactly one second of data under a consistency SLA."

Monitor offset gap, replica-side `master_last_io_seconds_ago`, throughput, link status, and application read staleness together.

### 8.3. Replica-Side Metrics

On the replica, you may see:

~~~text
role:slave
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_repl_offset:1985000000
~~~

During full sync, fields like `master_sync_total_bytes`, `master_sync_read_bytes`, `master_sync_left_bytes`, or `master_sync_perc` may appear. Some diskless transfer modes leave total bytes unknown beforehand, so never build progress bars relying on a single field.

## 9. Full Synchronization Step by Step

A newly joined replica or one ineligible for partial sync must receive the full dataset.

~~~mermaid
flowchart TD
    A["Replica connects / PSYNC"] --> B{"Partial eligible?"}
    B -->|Yes| C["Send missing stream segment"]
    B -->|No| D["Full sync"]
    D --> E["Primary generates RDB snapshot"]
    E --> F["Transfer RDB over network"]
    F --> G["Replica receives and loads RDB"]
    G --> H["Apply writes generated during sync"]
    H --> I["Steady-state replication"]
    C --> I
~~~

### 9.1. Snapshot Bytes Are Not the Whole Cost

Beyond RDB byte size, account for:

- Fork latency and copy-on-write on the primary.
- CPU to serialize/compress the snapshot.
- Disk I/O if using disk-backed sync.
- Network bytes sent to one or more replicas.
- Replica receiving, storing, and loading the RDB.
- New replication stream generated after the snapshot checkpoint.
- Memory holding pending deltas on primary and replica.
- Impact on p95/p99 latency of live Java requests reading/writing Redis.

### 9.2. Replica May Pause Serving Reads While Loading

Certain sync configurations allow replicas to keep serving stale data; however, **flushing the old dataset and loading a large snapshot** can still cause significant unavailability.

Never route read traffic to a replica before sync completes assuming it returns fresh data. Readiness/health checks must verify `master_link_status`, `master_sync_in_progress`, and lag.

### 9.3. Replication Is Not Backup

Snapshots sent to replicas serve synchronization; replicas continue applying mutations and deletions from the primary. Never use a replica as an immutable backup against users accidentally deleting keys. Critical data still needs RDB/AOF backups in separate failure domains and tested restores.

## 10. Network Bandwidth for a Single Full Sync

Effective network bandwidth is one of the tightest constraints during RDB transfers.

Suppose:

~~~text
Actual RDB to transfer:       40 GiB
Effective throughput:         80 MiB/s
Replicas full syncing:         1
~~~

Unit conversion:

\[
40\text{ GiB}=40\times1024=40960\text{ MiB}
\]

Time for snapshot transfer alone:

\[
T_{\mathrm{transfer}}\approx \frac{40960}{80}
=512\text{ seconds}\approx8\text{ minutes }32\text{ seconds}
\]

**512 seconds is not total synchronization time.** It excludes snapshot creation, diskless delay wait, network/TLS overhead, replica dataset loading, delta replay, scheduling, and failovers.

### 10.1. Do Not Use used_memory as Exact RDB Size

In Redis:

- In-memory datasets incur structural overhead (hash tables, allocator metadata, fragmentation).
- RDB uses its own encoding and compression.
- Structures like Hash, Set, Stream, and List compress differently.
- Incompressible payloads can yield larger RDBs than expected.
- TLS and transport compression (if any) also affect bytes on the wire.

Thus **40 GiB RDB** in the example represents a measured/assumed snapshot size, **not something inferred directly from 40 GiB `used_memory`**.

### 10.2. Minimum Network Capacity for RTO

To transfer a 40 GiB RDB in just 4 minutes:

\[
R_{\mathrm{required}}\approx\frac{40960}{240}
=170.7\text{ MiB/s}
\]

In bits:

\[
170.7\times8\approx1365.6\text{ Mbit/s}
\]

That is **effective payload throughput** required; NIC link speed must also leave headroom for protocol overhead, other replicas, new writes, Java traffic, and infrastructure noise.

A 1 Gbit/s NIC cannot achieve 1.37 Gbit/s of payload throughput under normal conditions. You must either relax the time target or upgrade network/topology.

### 10.3. A 10 Gbit/s NIC Does Not Guarantee 10 Gbit/s Full Sync

Throughput can be capped by:

- Cloud provider instance bandwidth quotas.
- Cross-AZ/cross-region links, routing/NAT.
- TCP congestion control and packet loss.
- Host/virtual NIC bandwidth limits.
- TLS encryption/decryption CPU.
- Disk read/write speed or RDB generation speed.
- Concurrent competing connections.
- Replica receive and snapshot-load speed.

Measure **actual network throughput** rather than reading nominal NIC specs.

## 11. Incoming Write Rate During RDB Transfer

The primary does not pause writes while a replica full syncs. Updates generated after the snapshot must be transferred for the replica to catch up.

Suppose:

~~~text
Full sync takes:         512 seconds
New replication stream:  12 MiB/s
~~~

New change volume generated during that span:

\[
D_{\mathrm{delta}}\approx512\times12=6144\text{ MiB}=6\text{ GiB}
\]

This is an **estimate of stream volume generated**, not necessarily held simultaneously in a single Redis output buffer depending on version. Still, it shows how massive the combined pressure of snapshot plus new updates can become.

### 11.1. What If Delta Cannot Drain Fast Enough After Snapshot?

The replica must catch up; if post-snapshot stream delivery rate fails to exceed new stream generation rate, pending backlog never shrinks.

Example:

~~~text
Primary produces writes:   12 MiB/s
Replica receives/applies:  10 MiB/s
Backlog growth:             2 MiB/s
~~~

No finite buffer can absorb a positive deficit indefinitely. Raising buffer limits without improving throughput merely postpones the disconnect.

### 11.2. Calculating Catch-Up Time

With 6 GiB of delta remaining, if post-snapshot the replica sustains 80 MiB/s effective stream rate while the primary keeps generating 12 MiB/s:

\[
T_{\mathrm{catchup}}\approx \frac{6144}{80-12}
\approx90.4\text{ seconds}
\]

Preconditions: **the link and replica genuinely process 80 MiB/s of stream**, both rates remain roughly steady, and no other resource caps intervene.

If $R_{\mathrm{replica}}\le W_{\mathrm{primary}}$, the denominator is non-positive; the replica can never catch up under this model.

### 11.3. Full Sync Workload Is Multi-Phased

Roughly:

\[
T_{\mathrm{full}}\approx
T_{\mathrm{prepare}}+
T_{\mathrm{RDBtransfer}}+
T_{\mathrm{load}}+
T_{\mathrm{catchup}}
\]

Phases can overlap depending on implementation; the formula aids capacity budgeting. Replica RDB load time alone can be large enough to invalidate estimates considering network alone.

## 12. Multiple Replicas Syncing: Total Bandwidth and Primary Load

A primary has 3 new replicas needing full sync simultaneously. Suppose each needs a 40 GiB RDB.

Never assume total network bytes equal just 40 GiB. Depending on config, disk-backed/diskless mode, and snapshot sharing, the primary may transmit **a corresponding data stream over each replica connection**.

### 12.1. Budgeting Three Replicas

If each replica receives roughly 40 GiB, theoretical total egress payload is near:

\[
D_{\mathrm{egress}}\approx 3\times40=120\text{ GiB}
\]

Actual bytes depend on compression/transport/topology, yet **never budget only a single RDB across the network**.

### 12.2. Shared Bandwidth

Suppose the primary has 240 MiB/s effective egress budget for full sync, split roughly evenly across three replicas:

~~~text
Total available:   240 MiB/s
Per replica:        80 MiB/s
RDB per replica:    40 GiB
Transfer time:     ~512 seconds (excluding other phases)
~~~

If Java APIs and other peers consume 80 MiB/s on the same link, replication budget drops and full sync duration rises sharply.

### 12.3. Simultaneous vs. Staggered

- Simultaneous can share some snapshot-creation work while spiking egress and primary load.
- Staggered lowers peak network saturation while lengthening total time until all replicas stabilize.
- Grouped replicas may benefit from diskless sync delay batching.
- Production must decide based on replica count, network zones, load tolerance, and SLOs.

**Never force dozens of replicas to full sync simultaneously during peak hours just for provisioning convenience.**

## 13. Disk-Backed vs. Diskless Replication

### 13.1. Disk-Backed Full Sync

In the standard mechanism, the primary creates an RDB snapshot on disk and serves it to replicas.

~~~text
Primary:
  fork child -> build RDB -> write disk
  keep accepting writes -> buffer delta for replay
  stream RDB over socket to replica

Replica:
  receive RDB -> load dataset -> apply new writes
~~~

Costs include snapshot CPU, fork/COW, disk writes/reads, network, and replica loading.

### 13.2. Diskless Replication

Redis supports **`repl-diskless-sync`** so the child process streams the RDB directly over sockets to replicas without writing an intermediate RDB file on primary disk for that transfer.

Inspect:

~~~bash
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
~~~

Lab Redis config example:

~~~conf
repl-diskless-sync yes
repl-diskless-sync-delay 5
~~~

**5 seconds is merely an example**: the delay lets multiple replicas connect before the child begins streaming; check exact settings and semantics for your version.

### 13.3. Diskless Does Not Eliminate Forking or RDB Loading

Diskless removes intermediate snapshot disk files on the **primary** for full replication, yet:

- Still may require fork/copy-on-write.
- Child still builds/serializes the snapshot.
- Still requires bandwidth to transfer the entire dataset.
- Replica still receives and loads the snapshot.
- Parent still processes new writes.
- Slow replica connections can still cause bottlenecks.

It does not shrink a 40 GiB RDB to a few MiB and does not replace the replication backlog.

### 13.4. repl-diskless-load on the Replica

Some versions provide **`repl-diskless-load`** with options governing how the replica loads snapshots from network vs. disk. This is a **different** setting from `repl-diskless-sync` on the primary.

Modify it only after understanding downtime during old-dataset flush and new-dataset load, memory headroom, and version documentation. Never assume enabling diskless on primary guarantees the replica avoids disk during receive/load.

## 14. Buffers and RAM Pressure During Full Sync

During full sync, memory pressure can originate from several sources at once:

- Live application dataset RAM.
- Copy-on-write during snapshot fork.
- Replication backlog and replication buffers.
- Pending streams for replicas not yet caught up.
- Output buffers when networking slows.
- Concurrent AOF rewrites or RDB persistence.
- Java client, pipelining, and Pub/Sub overhead.

Capacity framing:

\[
M_{\mathrm{peak}}\approx
M_{\mathrm{dataset}}+
M_{\mathrm{COW}}+
M_{\mathrm{replication}}+
M_{\mathrm{clients}}+
M_{\mathrm{other}}
\]

This is a capacity model—**do not double-count memory** where buffers share allocations in Redis 7+.

### 14.1. Memory Metrics to Inspect

~~~bash
redis-cli INFO memory
redis-cli MEMORY STATS
~~~

| Metric | Meaning |
| --- | --- |
| **used_memory** | Memory reported by Redis allocator |
| **used_memory_rss** | Process RSS |
| **mem_replication_backlog** | Memory used for backlog |
| **mem_total_replication_buffers** | Total replication buffers on supported versions |
| **mem_clients_slaves** | Replica client overhead; may appear low due to sharing |
| **mem_clients_normal** | Normal client overhead |
| **mem_not_counted_for_evict** | Certain temporary/replication/AOF buffers excluded from key eviction |
| **mem_aof_buffer** | AOF buffer memory when field is supported |

Metrics and accounting vary by version. Specifically, **never treat `mem_clients_slaves=0` as proof that replication uses zero RAM**.

### 14.2. maxmemory Is Not an Absolute RSS Ceiling

Certain replication/persistence buffers are excluded from key eviction accounting; RSS can exceed `maxmemory` due to allocator behavior, fragmentation, COW, and other buffers.

Container memory limits or physical RAM remain the hard ceiling. Setting Redis `maxmemory` near total host RAM risks an OOM during a single full sync.

### 14.3. Overly Large Output Buffers Delay Failures

Raising `client-output-buffer-limit` absorbs larger bursts yet retains more unsent bytes in RAM. With multiple slow replicas, memory holding pending buffers can grow huge.

Choose limits based on **peak network latency, replica count, write rate, and headroom**, rather than blindly keeping 256 MiB defaults or maxing them out.

## 15. Sizing Replication Backlog for Disconnect Durations

To survive a network outage of duration $T$ with a chance at partial sync:

\[
B_{\mathrm{target}}\gtrsim
W_{\mathrm{high}}\times T+
M_{\mathrm{safety}}
\]

Where:

- $W_{\mathrm{high}}$: reasonably high stream generation rate (MiB/s).
- $T$: maximum disconnect and reconnect window to cover.
- $M_{\mathrm{safety}}$: headroom for bursts, failover, and rediscovery delay.

### 15.1. Example: 120-Second Flapping Connection

Given:

~~~text
p95 write stream:            8 MiB/s
Target link outage window: 120 seconds
Safety margin:              25%
~~~

Preliminary size:

\[
B_{\mathrm{target}}\approx 8\times120\times1.25
=1200\text{ MiB}\approx1.17\text{ GiB}
\]

This is a **starting point for benchmarking**, not a Redis promise of partial sync after exactly 120 seconds.

### 15.2. Checking RAM Feasibility

A 1.2 GiB backlog is a heavy allocation for a small Redis node. Configuring large backlogs across many primaries raises cluster-wide RAM usage per node.

Consider:

- Can reconnect duration shrink by fixing networking/DNS/topology?
- Can write rate/size or hot keys be reduced?
- Is full sync acceptable for rare long outages?
- Does the primary have enough memory headroom?
- Can replica drops be reduced via keepalives and socket/network tuning?

### 15.3. repl-backlog-ttl Differs from Byte Coverage

**`repl-backlog-ttl`** governs backlog retention when zero replicas remain attached per Redis semantics, not "the backlog retains exactly N seconds of data."

An active backlog can overwrite old bytes rapidly while the primary takes writes. Check **`repl_backlog_first_byte_offset`** and **`repl_backlog_histlen`** to see how much actual history remains.

## 16. Buffer Growth from Slow Replicas: A Queueing Problem

Suppose a primary generates stream at rate $W$ and a replica drains at rate $R$; approximate queue buildup is:

\[
Q(t)\approx\max(0,(W-R)t)
\]

If $W=24$ MiB/s and $R=8$ MiB/s:

~~~text
Pending growth: 16 MiB/s
After 5 sec:   ~80 MiB
After 10 sec: ~160 MiB
After 16 sec: ~256 MiB
~~~

**This example does not mean Redis closes the connection at exactly second 16**: data resides across shared buffers, kernel sockets, varying flush states, and exact soft/hard limit checks.

Yet the model shows **a link unable to keep up with generation rate will always saturate** over enough time.

### 16.1. Soft Limit Is Time-Bounded

With illustrative config:

~~~conf
client-output-buffer-limit replica 256mb 64mb 60
~~~

A buffer sitting at 70 MiB for a few seconds will not drop because the soft limit requires exceeding it **continuously for 60 seconds**. However, if it races past the 256 MiB hard limit, the connection can close well before 60 seconds expire.

### 16.2. Disconnects Can Trigger a Loop

~~~mermaid
flowchart TD
    A["Slow replica network"] --> B["Pending output grows"]
    B --> C["Exceeds output limit, disconnected"]
    C --> D{"Backlog and history still suffice?"}
    D -->|Yes| E["Partial sync"]
    D -->|No| F["Large RDB full sync"]
    E --> A
    F --> G["Network/CPU/disk load climbs further"]
    G --> A
~~~

This is a **self-reinforcing loop** unless you resolve the underlying network, replica I/O/CPU, or replica-count bottleneck.

## 17. Network Topology and Replication Cost

Replicas on the same host, same rack, same availability zone, or across regions exhibit vastly different RTT and bandwidth.

### 17.1. Cross-AZ and Cross-Region

Placing replicas across AZs improves AZ fault tolerance, yet can:

- Increase RTT.
- Lower effective throughput.
- Incur cross-AZ network egress costs.
- Suffer higher packet loss or longer interruptions.
- Send tens of GiB across inter-zone links during full sync.

Never deploy cross-region replicas solely for high availability without accounting for RTO and real network throughput.

### 17.2. TLS, Proxies, and Firewalls

Redis replication runs over network connections. TLS, sidecar proxies, firewalls/NAT, load balancers, or mismatched connection timeouts can throttle throughput or break long-lived links.

Keep paths stable, enforce proper auth/authorization, and never expose Redis replication ports publicly. Network optimizations must preserve security posture.

### 17.3. MTU, Packet Loss, and Bandwidth Caps

A link boasting high nominal speed on paper can still suffer from retransmissions, MTU mismatches, rate shaping, or small TCP receive windows. Measure directly between primary and replica hosts.

Never alter production `sysctl`/MTU/firewall settings solely because Redis `sync_full` increased; gather network metrics and follow verified change procedures.

## 18. Replica Loading RDB and Impact on Read Traffic

Even after RDB transfer finishes, the replica still must **load the dataset into RAM** and apply the incoming replication stream.

### 18.1. Replica-Side Resources

- Disk space if receiving RDB via disk.
- CPU to deserialize and initialize data structures.
- Peak RAM while swapping old dataset for the new one.
- File I/O and page faults.
- Network bytes for the post-snapshot stream.
- Duration before the replica can serve fresh data.

### 18.2. Readiness Before Routing GETs

A read replica still syncing should never be selected by Java services as ready.

Monitor:

~~~bash
redis-cli INFO replication
redis-cli INFO persistence
redis-cli ROLE
~~~

Verify:

- **`master_link_status=up`**.
- **`master_sync_in_progress=0`**.
- Replica offset gap/lag within application thresholds.
- Redis loading finished.
- Topology manager readiness and health checks.

`link=up` alone never guarantees fresh read-after-write.

### 18.3. RDB Loading Can Block

Loading a huge snapshot can pause request serving on the replica for a period depending on version/config. Routing heavy `GET` traffic to a loading replica spikes API latency and errors.

Separate readiness from liveness: a syncing replica is alive, yet not ready to serve read traffic.

## 19. Repeated Full Syncs and Root-Cause Diagnostics

Sync counts are observed via:

~~~bash
redis-cli INFO stats
redis-cli INFO replication
redis-cli CLIENT LIST TYPE REPLICA
~~~

Common fields:

| Metric | Interpretation |
| --- | --- |
| **sync_full** | Recorded full sync count |
| **sync_partial_ok** | Accepted partial resyncs |
| **sync_partial_err** | Rejected/failed partial resyncs |
| **connected_slaves** | Connected replicas per compatibility field |
| **master_repl_offset** | Current byte offset |
| **repl_backlog_histlen** | History retained in backlog |
| **master_link_status** | Replica link up/down |
| **master_sync_in_progress** | Replica currently full syncing |
| **omem/oll/obl** | Replica connection output buffer |

### 19.1. Possible Causes When sync_full Spikes

- Backlog too small for write rate and downtime.
- Primary restart/failover changed history, making offset incompatible.
- Replica output buffer repeatedly hits limits.
- Network packet loss or low bandwidth.
- Replica CPU or disk unable to receive/load fast enough.
- Replica restarting repeatedly / OOM.
- Orchestrator repeatedly churning primary/replica topology.

**Never increase `repl-backlog-size` and call it done.** That addresses only one cause of failed partial syncs.

### 19.2. Correlating Logs and Metrics

Assemble a timeline:

~~~text
T0: replica link down
T1: master output buffer climbs
T2: connection closed (buffer limit log)
T3: replica reconnects, PSYNC rejected
T4: sync_full increments, RDB creation starts
T5: replica loads slowly / disconnects again
~~~

When data shows this loop, fix **network throughput and replica ingestion speed** before enlarging RAM buffers just to wait longer.

## 20. Monitoring Replication Network Throughput

Do not look solely at total network traffic. Supported Redis versions separate **replication** traffic from general application traffic.

~~~bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO replication
~~~

Common `INFO stats` fields in newer Redis:

| Field | Meaning |
| --- | --- |
| **total_net_repl_input_bytes** | Total inbound network bytes for replication |
| **total_net_repl_output_bytes** | Total outbound network bytes for replication |
| **instantaneous_input_repl_kbps** | Near-current inbound replication rate |
| **instantaneous_output_repl_kbps** | Near-current outbound replication rate |
| **total_net_input_bytes** | Total inbound traffic |
| **total_net_output_bytes** | Total outbound traffic |
| **instantaneous_input_kbps** | Overall inbound rate |
| **instantaneous_output_kbps** | Overall outbound rate |

Field availability varies by version and distribution; parse defensively.

### 20.1. Computing Throughput from Counter Deltas

Measured $\Delta t$ seconds apart:

\[
R_{\mathrm{repl}}=
\frac{\text{counter}_{t_2}-\text{counter}_{t_1}}{\Delta t}
\]

Example where replication output bytes grow by **1,258,291,200 bytes** in 60 seconds:

\[
R\approx\frac{1{,}258{,}291{,}200}{60\times1{,}048{,}576}
=20\text{ MiB/s}
\]

If a counter resets due to Redis restart/failover, never compute negative throughput from the difference; start a new measurement window and annotate the restart event.

### 20.2. Check Both Ends

A primary reporting 100 MiB/s egress does not mean the replica already **applied 100 MiB/s** and is ready for reads. It may be downloading a snapshot or throttled by CPU/disk load.

Combine:

- Primary replication network outbound.
- Replica replication network inbound.
- Replica load/CPU/disk metrics.
- Master/replica offsets.
- Pending output buffers and link status.

### 20.3. Linux/Cloud Network Metrics

To isolate network bottlenecks, also gather:

- NIC throughput and dropped packets.
- TCP retransmissions/RTT where available.
- Cloud provider network bandwidth quotas.
- Cross-AZ traffic and shared-link saturation.
- TLS/proxy CPU.
- Disk throughput during snapshot/load.

Redis `INFO` **does not replace** host/cloud network telemetry.

## 21. Redis Cluster and Sentinel with Large Datasets

Redis Sentinel and Redis Cluster serve different goals, yet both shape replica lifecycles.

### 21.1. Sentinel

Sentinel monitors standalone Redis primary/replicas and can coordinate failover. When a replica is promoted, remaining replicas reconnect to the new primary and negotiate `PSYNC`.

Never assume every failover forces full sync, since Redis supports partial resync via secondary replication history in eligible cases. Still inspect backlog, ID, offset, and network health.

### 21.2. Redis Cluster

In Redis Cluster:

~~~text
Shard A:
  primary A -> replica A1, replica A2

Shard B:
  primary B -> replica B1

Shard C:
  primary C -> replica C1
~~~

Each primary has its **own shard dataset, replication stream, offsets, backlog, and replica connections**.

Do not sum the entire Cluster's dataset assuming a single primary ships all of it to one replica. A full sync on shard A involves shard A's dataset, unless migration/resharding altered shard sizes.

### 21.3. Resharding and Replication

When slots move between shards, primary datasets shift and replication traffic on involved shards changes. Resharding while simultaneously adding replicas can spike network, CPU, and memory load.

Plan migrations in phases and monitor per-shard load rather than relying on cluster-wide averages.

### 21.4. Preserve Headroom When Scaling

Adding replicas scales reads while incurring a large **initial cost**. Adding ten replicas at once to a heavily loaded shard can exceed primary egress capacity.

Check full sync duration and peak traffic before sizing autoscaling replica pools.

## 22. Reading Replicas from Java Applications and Consistency

A Java application may read from primary or read replicas depending on client library and routing policy.

### 22.1. Replica Reads Can Be Stale

~~~text
T0: Java SET order:1001 paid on primary
T1: Primary returns OK
T2: Java GET order:1001 from lagging replica
T3: Replica returns old state
~~~

This is valid under asynchronous replication. Redis does not promise every replica holds the data the instant a primary ACKs a write.

Risk mitigations:

- **Read-after-write from primary** for flows needing fresh results.
- Choose replicas based on health and lag thresholds.
- Store versions in data and validate freshness.
- For critical data, use an authoritative database and matching consistency contracts.
- Never route critical requests to replicas undergoing full sync/loading.

### 22.2. WAIT Is Not an Absolutely Synchronous Transaction

Redis provides **`WAIT`** to wait for a number of replicas to acknowledge prior writes per connection semantics. This increases confidence replicas received data, yet **does not turn Redis into a consensus system** and does not guarantee durability across every failover.

When AOF confirmation is needed on supported versions, consider **`WAITAOF`**, though it still does not solve all exactly-once or cross-database transaction requirements.

### 22.3. Read Pools Must Not Check TCP Alive Only

A replica can accept sockets while:

- loading an RDB,
- primary link is down,
- offset lag is huge,
- CPU is saturated,
- or disk I/O is stalling it.

Health checks must verify **data-serving readiness** rather than `PING` → `PONG` alone.

## 23. Java/Lettuce: Reading and Interpreting INFO replication

Java 17+ example using Lettuce to read text info from local Redis:

~~~java
import java.util.HashMap;
import java.util.Map;

import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class ReplicationMonitor {

    private static Map<String, String> parseInfo(String raw) {
        Map<String, String> fields = new HashMap<>();

        for (String line : raw.split("\\R")) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }

            int index = line.indexOf(':');
            if (index <= 0) {
                continue;
            }

            fields.put(
                line.substring(0, index),
                line.substring(index + 1).trim()
            );
        }

        return fields;
    }

    private static long longOr(
            Map<String, String> info, String name, long fallback) {
        try {
            return Long.parseLong(info.get(name));
        } catch (NumberFormatException exception) {
            return fallback;
        }
    }

    public void sample() {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands = connection.sync();

            Map<String, String> replication =
                parseInfo(commands.info("replication"));
            Map<String, String> memory =
                parseInfo(commands.info("memory"));

            String role =
                replication.getOrDefault("role", "unknown");
            String link =
                replication.getOrDefault(
                    "master_link_status", "not-a-replica"
                );

            long offset = longOr(
                replication, "master_repl_offset", -1L
            );
            long backlog = longOr(
                replication, "repl_backlog_histlen", -1L
            );
            long buffers = longOr(
                memory, "mem_total_replication_buffers", -1L
            );

            System.out.printf(
                "role=%s link=%s offset=%d backlog=%d buffers=%d%n",
                role, link, offset, backlog, buffers
            );
        } finally {
            client.shutdown();
        }
    }
}
~~~

This code is for **local Redis and illustrative monitoring**, not a complete production client layer. Real apps need TLS, ACLs, connection timeouts, node/shard labels, and lifecycle management for `RedisClient`.

### 23.1. Do Not Ignore Missing Fields

When a field is absent in your running Redis version, the code uses **-1** for unknown state. Never interpret -1 as "0 bytes of lag" or "zero replication buffers."

### 23.2. Monitor Multiple Nodes

In Redis Cluster, each primary/replica has its own metrics. A monitor polling a single node **does not prove the whole Cluster is healthy**.

Maintain a node inventory, topology-aware polling, and metric labels such as:

~~~text
cluster_id
shard_id
node_id
role
availability_zone
redis_version
~~~

Never expose internal addresses or credentials in public logs.

### 23.3. Block Admin Commands from Regular APIs

Never let public Java REST endpoints invoke `REPLICAOF`, `CLIENT KILL`, `CONFIG SET`, or `DEBUG` just to inspect lag. Those operations can trigger full syncs or drop traffic; restrict them to properly authorized operator runbooks.

## 24. Configuration in Test Environments and Permissions

A test Redis can configure replication via config file:

~~~conf
replicaof 127.0.0.1 6379
replica-read-only yes
~~~

Or run `REPLICAOF` via CLI on the **test replica** pointing to the test primary:

~~~bash
redis-cli -p 6380 REPLICAOF 127.0.0.1 6379
~~~

**Never run this command arbitrarily on a production node.** `REPLICAOF` alters role and can overwrite the node's dataset during sync; unbacked-up data may be unrecoverable.

### 24.1. Buffer Settings Require Governance

Example parameters to **read** before changing anything:

~~~bash
redis-cli CONFIG GET repl-backlog-size
redis-cli CONFIG GET repl-backlog-ttl
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
redis-cli CONFIG GET client-output-buffer-limit
redis-cli CONFIG GET repl-timeout
~~~

Depending on version, flags exist for TCP keepalive, diskless load, or compression. Never copy configs verbatim from old blog posts onto newer Redis without checking documentation and live values.

### 24.2. Securing Replication

Replication connections must be protected via:

- Network segmentation/firewalls.
- Appropriate authentication/ACLs.
- TLS where policy requires.
- Coordinated secret rotation to avoid dropping all replicas at once.
- Never exposing Redis listeners to the internet.
- Scheduling risky changes inside maintenance windows when full resync is possible.

On managed Redis, replica and buffer settings may be controlled via provider APIs.

## 25. Runbook: Large Replica Stuck in Repeated Full Resyncs

A runbook should gather evidence **before editing configurations**.

### Step 1 — Confirm Topology

~~~bash
redis-cli INFO replication
redis-cli ROLE
~~~

Record primary/replicas, node IDs, internal IPs, slots/shards, and failover/restart history. Never infer topology solely from stale Java connections.

### Step 2 — Classify Full vs. Partial Sync

~~~bash
redis-cli INFO stats
redis-cli INFO replication
~~~

Measure deltas of **`sync_full`**, **`sync_partial_ok`**, and **`sync_partial_err`** over time. If `sync_partial_err` and `sync_full` climb together, inspect backlog and history/ID mismatches.

### Step 3 — Inspect Output Buffers and Memory

~~~bash
redis-cli CLIENT LIST TYPE REPLICA
redis-cli INFO memory
redis-cli MEMORY STATS
~~~

Check output buffers `omem`/`oll`/`obl`, total replication buffers, RSS, and headroom. Treat **`mem_clients_slaves=0`** as one metric only, not proof of zero pending data.

### Step 4 — Measure Network and Replica Load

- Primary egress, replica ingress.
- Packet loss, TCP retransmissions, RTT, bandwidth quotas.
- CPU/TLS saturation.
- Disk I/O during snapshots.
- Replica RDB load time.
- Replica process OOMs/restarts.

### Step 5 — Check Backlog

~~~bash
redis-cli CONFIG GET repl-backlog-size
redis-cli INFO replication
~~~

Compare offset gaps with retained history size. Estimate the $B/W$ window at peak hours; inspect logs for `PSYNC` rejections or full syncs.

### Step 6 — Choose the Minimal Intervention

- If **backlog is too short** for common outages: enlarge carefully after capacity review.
- If **replica receives data too slowly**: fix network/CPU/disk instead of only enlarging buffers.
- If **disk-backed full sync is too slow**: evaluate diskless sync per version, RPO, and I/O.
- If **many replicas full sync together**: stage provisioning where possible.
- If **failovers loop**: fix topology/restart/health checks first.

### Step 7 — Verify

A change counts as an improvement only when:

- Replica sustains **`master_link_status=up`**.
- `sync_full` stops climbing unexpectedly.
- `sync_partial_ok` handles controlled brief reconnects.
- Offset gap and network backlogs stay bounded.
- Buffers do not grow unboundedly.
- Redis CPU/RSS/disk and API p99 remain within SLO.

## 26. Case Study: Large Dataset Over a Weak Link

A primary has:

~~~text
RAM dataset:                 70 GiB
RDB size:                    42 GiB
Stream generation rate:      18 MiB/s (peak)
Primary->replica bandwidth:  60 MiB/s effective
Current backlog:            512 MiB
Output buffer hard limit:   256 MiB (assumed)
Replica placement:          cross-AZ
~~~

### 26.1. Snapshot Transfer Time Alone

\[
42\times1024/60\approx716.8\text{ seconds}
\]

About **11 minutes 57 seconds**, excluding fork, waits, loading, and catch-up.

### 26.2. New Writes Generated Over 12 Minutes

At 18 MiB/s peak:

\[
18\times720=12960\text{ MiB}\approx12.66\text{ GiB}
\]

This is stream volume generated under the model, not bytes guaranteed to reside simultaneously in one Redis buffer.

### 26.3. Backlog Coverage

\[
512/18\approx28.4\text{ seconds}
\]

A 2-minute link glitch during peak hours will almost certainly lose the segment needed for partial sync.

### 26.4. Would Raising the Output Limit Suffice?

No. If the replica receives up to 60 MiB/s normally—theoretically above the 18 MiB/s write stream—it **can catch up** post-full-sync unless bottlenecked by CPU/disk/buffering.

Yet if a fault degrades the link to 5 MiB/s:

~~~text
New stream:         18 MiB/s
Received:            5 MiB/s
Backlog growth:     13 MiB/s
~~~

A 256 MiB buffer fills rapidly in this simple model. Enlarging the buffer buys only extra seconds; fixing the network bottleneck is required so sustained receive rate exceeds write rate.

### 26.5. Improvement Plan

1. Measure peak stream rates and output queues on live Redis.
2. Inspect AZ links, bandwidth quotas, and packet loss.
3. Size backlog to downtime SLO and memory headroom.
4. Stagger concurrent replica syncs.
5. Evaluate diskless replication if disk-backed I/O is the bottleneck.
6. Verify replica RDB loading and CPU.
7. Ensure persistence backups are never replaced by "having replicas is enough."
8. Test network faults in staging and measure full/partial resync counts on recovery.

## 27. Practice Exercises

Perform on local/staging Redis with synthetic data; **never intentionally break production links** or alter primary/replica roles on customer-facing nodes.

### Exercise 1 — Read Replication Status

~~~bash
redis-cli INFO replication
redis-cli INFO stats
redis-cli INFO memory
~~~

Record role, offsets, backlog, and `sync_full`/`sync_partial_ok`/`sync_partial_err`.

### Exercise 2 — Observe Replica Output Buffers

On a test primary with connected replicas:

~~~bash
redis-cli CLIENT LIST TYPE REPLICA
redis-cli CONFIG GET client-output-buffer-limit
~~~

Identify `flags=S`, `omem`, `obl`, and `oll`. If `omem` is 0, explain why `mem_total_replication_buffers` still matters in Redis 7+.

### Exercise 3 — Estimate Backlog Coverage

Given backlog = 256 MiB and stream rate = 12 MiB/s, calculate coverage (~**21.3 seconds**). If you need to survive a 2-minute link outage at peak, estimate needed backlog in MiB with a 25% margin.

### Exercise 4 — Calculate Full Sync Time

With a 40 GiB RDB and 80 MiB/s throughput, calculate transfer time (~**512 seconds**). If target transfer RTO is just 4 minutes, calculate minimum payload throughput (~**171 MiB/s**).

### Exercise 5 — Distinguish Steady, Partial, and Full

Sketch `PSYNC` outcomes after a replica drops for 5 seconds, 30 seconds, and 5 minutes. With a fixed backlog, explain when partial sync applies and why history ID matters.

### Exercise 6 — Hard and Soft Output Buffers

Given:

~~~conf
client-output-buffer-limit replica 256mb 64mb 60
~~~

A replica hits 70 MiB output buffer for 5 seconds, then drops to 20 MiB. Contrast this with staying at 70 MiB continuously for 70 seconds, and with hitting 260 MiB.

### Exercise 7 — Queue Growth Model

Given stream rate 24 MiB/s and receive rate 8 MiB/s, compute buildup after 5, 10, and 16 seconds; explain why real Redis behavior differs from the idealized formula.

### Exercise 8 — Diskless Sync

Query config on test Redis:

~~~bash
redis-cli CONFIG GET repl-diskless-sync
redis-cli CONFIG GET repl-diskless-sync-delay
redis-cli CONFIG GET repl-diskless-load
~~~

Diagram disk-backed vs. diskless. Identify which parts still require forking, networking, and loading.

### Exercise 9 — Track Sync Metrics

Collect `INFO stats`/`replication` across multiple timestamps and compute deltas of `sync_full` and `sync_partial_ok`. If output buffers and `sync_full` climb together, form a hypothesis and list extra metrics needed.

### Exercise 10 — Replica Read Correctness

In staging, write a Java flow running `SET` on primary and `GET` on replica. Verify stale-read potential and propose primary-read routing for read-your-writes.

### Exercise 11 — Redis Cluster Capacity

A Cluster has 4 primaries, 2 replicas per shard, each shard holding a 25 GiB RDB. Calculate total theoretical egress payload if every replica full syncs once. Explain why this cannot directly predict exact concurrent throughput.

### Exercise 12 — Incident Runbook

A replica reconnects repeatedly; backlog = 128 MiB, peak stream 20 MiB/s, network interrupted for 30 seconds. Analyze why partial sync fails easily and how to isolate whether network, output buffers, or backlog is the bottleneck before changing configs.

## 28. Self-Assessment Questions

1. Is Redis replication synchronous or asynchronous by default?
2. How does full sync differ from partial sync in data transferred?
3. What do replication ID and offset do in `PSYNC`?
4. Is offset a count of commands, keys, or bytes?
5. Must a replica always full sync after every failover?
6. Does the replication backlog store the entire dataset or a recent stream segment?
7. How do you estimate backlog coverage from $B$ and $W$?
8. Why should backlog sizing consider peak write rates?
9. Is `repl-backlog-ttl` an exact retention duration for stream bytes?
10. How does the replication backlog differ from replica output buffers?
11. Why do output buffers grow when a replica ingests slowly?
12. How do hard limits and soft limits differ?
13. What does `replica 256mb 64mb 60` mean?
14. Why does raising output limits fail to cure a chronically slow link?
15. Which fields does `CLIENT LIST TYPE REPLICA` report?
16. Why does `mem_clients_slaves=0` not prove zero replication overhead?
17. What does `mem_total_replication_buffers` help observe?
18. What are the main phases of a full sync?
19. Why does total full-sync time not equal RDB bytes / bandwidth?
20. Which step does diskless sync eliminate, and which does it keep?
21. How does `repl-diskless-sync` differ from `repl-diskless-load`?
22. Why might a replica fail to serve reads while loading an RDB?
23. When can Java read-after-write on a replica return stale data?
24. Do `WAIT` and `WAITAOF` give Redis strong consistency?
25. If a primary has 3 replicas, how do you roughly calculate full-sync egress?
26. Does Redis Cluster have one shared replication backlog across the whole cluster?
27. Why measure both primary network egress and replica network ingress?
28. What possible causes does rising `sync_partial_err` indicate?
29. Why are independent backups still required despite having multiple replicas?
30. What must be diagnosed in a repeated full-sync/disconnect loop?
31. When should you enlarge the backlog vs. fix network/replica disk?
32. If output buffers grow steadily, is Java batch writing the only possible cause?
33. How does adding multiple replicas simultaneously affect snapshots, bandwidth, and COW?
34. Should you run `CLIENT KILL` or `REPLICAOF` directly in production to test faults?
35. Which metrics prove replication has stabilized after a configuration change?

## 29. Summary and Operational Principles

A Redis replication setup with large datasets must answer five questions:

1. **Can missing segments resume?** Track `PSYNC`, replication ID/offset, and backlog coverage.
2. **Does the network have enough capacity?** Measure effective bandwidth, RDB transfer times, and stream volume generated during sync.
3. **Can replicas ingest faster than the primary generates writes?** Watch output buffers, CPU, I/O, and catch-up capacity.
4. **Are resources safe for full sync?** Budget fork/COW, RAM, disk, stream buffers, and concurrent replica count.
5. **Is the application reading valid data?** Control read-replica readiness, lag, stale reads, failovers, and backups.

**Key takeaway:** **The replication backlog bridges missed stream segments after disconnects, while replica output buffers absorb rate mismatches between primary emission and replica ingestion.** Both buffers serve distinct stages and never substitute for network capacity. On large datasets, budget for **RDB transfer, intervening writes, replica loading, and catch-up**, measure `INFO replication`/`stats`/`memory` alongside `CLIENT LIST`, and fix underlying bottlenecks before merely raising buffer limits.

Official references: [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [Redis client output buffer limits](https://redis.io/docs/latest/develop/reference/clients/), [INFO](https://redis.io/docs/latest/commands/info/), and [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/).
