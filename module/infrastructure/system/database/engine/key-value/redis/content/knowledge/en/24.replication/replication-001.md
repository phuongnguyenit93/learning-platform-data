# Primary–Replica Model and REPLICAOF Configuration in Redis

## 1. Why Does Redis Need Replication?

A Java learning platform uses Redis to store lecture caches, access counters, profile Hashes, leaderboard Sorted Sets, or Streams. When running only **a single Redis server**, the entire application depends on the availability of that server: maintenance, server failures, and network outages can render Redis operations unavailable.

**Replication** allows a Redis **primary** to transfer data changes to one or more **replicas**. A replica stores a copy of the primary's data and can serve certain read workloads, aid service recovery, or become a candidate elected as primary when a failover occurs.

This lesson belongs to the **Replication** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, where learners explore Redis Strings, Hashes, Sets, Sorted Sets, Streams, TTL, persistence, key design, caching, Java clients, clustering, and performance diagnostics. The lesson focuses on the **primary–replica model and the `REPLICAOF` command**; Sentinel, Cluster, and persistence are introduced only as much as needed to understand operational boundaries.

### Application Scenario

```text
                Java application
                 /           \
    writes & fresh reads    lag-tolerant reads
               |                |
               v                v
          +-----------+     +-----------+
          |  Primary  |====>| Replica A |
          | :16379    |     | :16380    |
          +-----------+     +-----------+
                ||
                || change replication stream
                vv
          +-----------+
          | Replica B |
          | :16381    |
          +-----------+

====>, ||: primary -> replica sync stream
Not a synchronous transactional connection for every write.
```

When the service writes `SET course:42 ...` to the primary, Redis can return the result to the client before every replica has applied the change. A replica does not become a synchronously transactional database merely by being connected to a primary.

### Learning Objectives

After completing this lesson, you will be able to:

1. Explain the roles of primary and replica, unidirectional data flow, and asynchronous replication.
2. Use `REPLICAOF host port`, `REPLICAOF NO ONE`, and the `replicaof` configuration directive in the appropriate contexts.
3. Observe status via `INFO replication` and `ROLE`, without confusing a connected replica with a fully caught-up replica.
4. Describe full synchronization, partial resynchronization, replication ID, offset, and backlog.
5. Distinguish between replication, persistence, backup, failover, Redis Sentinel, and Redis Cluster.
6. Analyze read-after-write, replica lag, data loss during failover, and the limits of `WAIT`.
7. Build a safe lab, measure status, and prepare an incident troubleshooting checklist.
8. Design a Java client that routes writes to the primary and reads from replicas with freshness control and fallback.

## 2. Primary and Replica Are Two Roles, Not Symmetric Copies

In the standard model:

- **Primary** receives write commands that modify the dataset: `SET`, `HSET`, `SADD`, `ZADD`, `XADD`, `DEL`, `EXPIRE`…
- **Replica** connects to the upstream primary, synchronizes the initial dataset, and continues receiving changes.
- **The application** typically sends all write commands to the primary. Replicas are configured by default to reject write commands sent directly by clients.
- **Replicas can serve read commands** if policy allows and the application tolerates slightly stale data.

Redis previously called these roles *master/slave*; today **primary/replica** is preferred in explanations. Some RESP/INFO fields and Redis error messages still use `master`/`slave` for long-term protocol compatibility.

### 2.1. Unidirectional Replication Flow

```mermaid
flowchart LR
    AppW["Java writer"] -->|SET / HSET / XADD| P["Primary"]
    P -->|replication stream| R1["Replica 1"]
    P -->|replication stream| R2["Replica 2"]
    AppR["Stale-tolerant reader"] -->|GET| R1
    AppFresh["Freshness-requiring reader"] -->|GET| P
    R2 -.->|failover candidate| Promote["Elect new primary: requires coordination"]
```

Replicas do not automatically push arbitrary client write commands back to the primary. If you attempt to write directly to a default replica, Redis returns an error such as `READONLY You can't write against a read only replica`. Proper writes must go to the current primary.

### 2.2. One Primary Can Have Multiple Replicas

Example:

```text
         Primary
         /     \
    Replica A  Replica B
       |
    Replica C (replica of A, if chained)
```

Redis supports chained replica topologies (a replica following another replica) in certain setups. However, multiple tiers change the data path and latency; when learning, using **one primary and two direct replicas** is easiest to verify.

Each replica typically holds the **entire dataset** of its upstream and does not automatically split half the keys among replicas. Adding replicas to serve reads **is not the same as sharding**. To distribute portions of data across multiple primaries, you must use Redis Cluster or an application-level partitioning approach.

### 2.3. Replication Does Not Perform Failover Automatically

If the primary loses connectivity, a replica may still hold recent data, but simply running `REPLICAOF` **does not automatically provide**:

- accurate detection of a failed primary;
- voting to elect a new primary;
- updating client addresses;
- split-brain prevention;
- reconfiguring remaining replicas to follow the new primary.

Those needs are usually handled by **Redis Sentinel**, Redis Cluster, or a managed service's orchestration layer. Learn `REPLICAOF` first to understand the basic topology steps, but do not mistake a connected replica for a complete HA system.

## 3. Redis Replication Is Asynchronous by Default

Suppose Java sends:

```redis
SET lesson:42:status published
```

The sequence of events may be:

```text
t1  Java sends SET to primary
t2  Primary executes SET and creates OK reply
t3  Java receives OK
t4  Replica A receives/applies the write stream
t5  Replica B receives/applies the write stream
```

Actual timing between t2, t3, t4, and t5 depends on network scheduling and server load; do not assume timestamps are strictly ordered as in the illustration. The key point is that **OK from the primary does not by default wait for replicas A and B to acknowledge that they have applied the write**.

### 3.1. Replica Lag Leads to Stale Reads

```text
Primary: GET lesson:42:status => "published"
Replica: GET lesson:42:status => "draft" (not yet caught up)
```

This may be acceptable for a statistics page or cache, but it causes bugs if the application writes payment status and immediately reads a replica to decide whether to ship an order.

| Requirement | Can read from replica? | Condition |
|---|---|---|
| Infrequently changing lesson list page | Yes | Tolerates brief staleness |
| Near real-time analytics report | Yes | Displays update timestamp and lag |
| Re-reading value immediately after the same request writes it | Usually read primary | Requires read-your-writes |
| Verifying permissions/login session just revoked | Requires stricter consistency policy | Do not rely on a lagging replica |
| Writing quotas, inventory, or money | Write to primary / appropriate transactional source | Replication is not a distributed transaction |

### 3.2. What Does Replication Guarantee and What Does It Not?

| Property | Default Primary–Replica |
|---|---|
| Propagates primary changes to replicas | Yes |
| Replica loads full initial dataset | Yes, when full sync is needed |
| Continues syncing new changes | Yes |
| Every write must be ACKed by all replicas before primary returns OK | **No** |
| Replica reads always see the exact write just made | **No** |
| Automatically creates on-disk copies capable of recovering from all losses | **No** |
| Automatically votes for failover when primary fails | **No** |
| Automatically allows multiple writable instances | **No** |

Therefore, **replication is a mechanism for maintaining copies and increasing availability options**, not magic that turns every Redis command into a synchronous transaction across multiple machines.

## 4. REPLICAOF: Changing the Role and Upstream of a Redis Server

Commands:

```text
REPLICAOF host port
REPLICAOF NO ONE
```

When running `REPLICAOF 127.0.0.1 16379` **on the target Redis server**, that server is configured as a replica of the Redis primary at `127.0.0.1:16379`. The replication connection is established and Redis performs a sync if necessary.

**The command must be sent to the instance that will become the replica**, not to the primary supplying the data. This is a very common mix-up that can easily cause system disruption.

### 4.1. REPLICAOF Is Not Selective Key-Level Copying

```text
REPLICAOF 127.0.0.1 16379
```

does not mean "copy 10 keys from server A to B". It places the target server into a replication relationship with the upstream, synchronizing the **dataset of the instance/upstream** according to the replication mechanism. The target server's existing dataset may be **replaced** during a full sync.

Do not run `REPLICAOF` on a server that holds its own unbacked-up data just to "test connectivity": syncing can wipe the target dataset. Verify the data direction before executing the operation.

### 4.2. Configuring While the Server Is Running

In the lab:

```bash
# Primary on port 16379 and replica on 16380 are already running.
# Send the command to the replica on port 16380:
redis-cli -p 16380 REPLICAOF 127.0.0.1 16379
```

If the configuration is valid, Redis accepts the command (usually replying `OK`) and begins the connection/synchronization process. **An OK reply to REPLICAOF does not mean the dataset has finished syncing**. You must check `INFO replication` or `ROLE` and the link/sync status.

### 4.3. Persisting Configuration Across Restarts

In the replica server configuration:

```conf
port 16380
bind 127.0.0.1
protected-mode yes
replicaof 127.0.0.1 16379
replica-read-only yes
```

This is a **local lab** configuration example; when running across two real hosts, `127.0.0.1` on the replica refers to the replica host itself, so it must be replaced with the primary's reachable hostname/IP. Two separate Redis containers also cannot use localhost to point to each other; use the environment's service/network name.

`replicaof` in the config makes the server start with the specified upstream. Running the `REPLICAOF` command dynamically only changes runtime state; **it does not by default guarantee that the configuration file on disk has been modified**. When you want the setting to persist across restarts, update the deployment configuration or use controlled configuration rewriting if appropriate, and verify again after restart.

### 4.4. REPLICAOF NO ONE: Removing the Replica Relationship

```bash
redis-cli -p 16380 REPLICAOF NO ONE
```

This command turns the target server into an **independent primary** with whatever dataset it already had at the moment of disconnecting from the upstream. It **does not automatically pull any missing writes** and does not mean a safe switchover for the entire application.

Valid use cases:

- Reverting a server in a lab after testing.
- An orchestrator has decided to promote a replica after failover.
- A planned migration with a defined data source and client cutover.

**Split-brain warning:** if the old primary still accepts writes and the new replica also receives `REPLICAOF NO ONE` and accepts writes, the two sides can diverge. Redis does not automatically reconcile conflicting writes like a multi-primary database. When promoting in production, coordination is needed so clients only write to the valid primary.

### 4.5. Changing Upstream When a Server Is Already a Replica

If a Redis server on port 16380 is already a replica of A and receives:

```text
REPLICAOF 10.0.0.50 6379
```

it switches to the new upstream. Depending on the replication ID/offset and backlog, a full resync may be required, causing the dataset on the replica to be replaced. This is a **topology-changing operation**, not a routine read connection fix.

Do not perform it on a production server on the assumption that "changing the IP is all it takes" without checking data, replication health, the failover coordinator, persistence, and potential write loss.

## 5. Lab: Two Independent Redis Instances on Localhost

**Run only in a lab environment**, without touching ports, keys, or data files of a Redis server serving real applications. The ports below use `16379` and `16380` to avoid confusing them with the default port 6379; if another process already uses these ports, choose different lab ports.

### 5.1. Prerequisites

- Compatible `redis-server` and `redis-cli` installed on the machine.
- Separate ports and data directories/persistence (if configured) for the two lab instances.
- Local connections allowed.
- Do not put real passwords on the command line or in lessons.
- Do not use a Redis machine holding production data.

On Linux/macOS/WSL, prepare **two separate lab data directories** to avoid sharing snapshot or config files when the servers create temporary data:

```bash
mkdir -p /tmp/redis-lab-16379 /tmp/redis-lab-16380
```

These are example paths for a lab machine; on other operating systems, replace them with two separate writable directories you created. Do not point them to the data directory of a running production Redis.

### 5.2. Starting the Primary

In terminal A in an isolated learning environment:

```bash
redis-server --port 16379 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-lab-16379 --save "" --appendonly no
```

The `--save "" --appendonly no` options **are solely for creating a temporary lab without persistence**. Do not use them in production or for important data. Redis may still create temporary snapshots for full replication depending on the mechanism; this is not a backup.

### 5.3. Starting the Replica

In terminal B:

```bash
redis-server --port 16380 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-lab-16380 --save "" --appendonly no --replicaof 127.0.0.1 16379
```

These startup commands spawn two separate processes, each occupying its terminal; do not paste them one after another into the same busy terminal expecting the first Redis to background itself.

If you want to practice the **runtime REPLICAOF command** instead of the startup flag, start instance 16380 **without** `--replicaof`, and then in terminal C run:

```bash
redis-cli -p 16380 REPLICAOF 127.0.0.1 16379
```

Choose only **one** of the two methods to establish the relationship so learners can easily observe the result.

### 5.4. Checking Primary and Replica

In terminal C:

```bash
redis-cli -p 16379 PING
redis-cli -p 16380 PING
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

Expected:

- Both PINGs return `PONG` when the servers are reachable.
- Port 16379 is the primary; in `INFO replication`, the role field may be `role:master`.
- Port 16380 is the replica; the role field may be `role:slave` (legacy field name).
- The replica has `master_host:127.0.0.1`, `master_port:16379`, and eventually `master_link_status:up` after syncing.
- The primary reports `connected_slaves:1` (legacy name) once the link is active.

**PING can succeed even before synchronization is complete.** Do not conclude health from ping alone; inspect role/link/sync and test with data.

### 5.5. Writing on Primary, Reading on Replica

```bash
redis-cli -p 16379 SET lab:repl:course:42 published
redis-cli -p 16380 GET lab:repl:course:42
redis-cli -p 16379 HSET lab:repl:profile:42 name Mai level 3
redis-cli -p 16380 HGETALL lab:repl:profile:42
redis-cli -p 16379 EXPIRE lab:repl:course:42 120
redis-cli -p 16380 TTL lab:repl:course:42
```

Once the replica has caught up, GET returns `published`, the Hash contains the corresponding fields, and TTL is maintained according to the replication mechanism. Because replication is asynchronous, reading immediately after a write on another node may return stale or non-existent data; retry after verifying link/sync to understand the difference between misconfiguration and replication lag.

### 5.6. Attempting to Write to the Replica

```bash
redis-cli -p 16380 SET lab:repl:should-fail x
```

Expect Redis to reject it because replicas are read-only by default. If this command succeeds, check whether server 16380 is still a replica and check `replica-read-only`; you may be connected to the wrong server or the replica is configured to allow local writes.

### 5.7. Reverting the Lab

After testing, you can remove the replication relationship on server 16380:

```bash
redis-cli -p 16380 REPLICAOF NO ONE
redis-cli -p 16380 INFO replication
```

If instance 16380's startup command still includes `--replicaof` or its config file contains the `replicaof` directive, **a restart may turn it back into a replica**. During cleanup, stop the two lab processes in a controlled manner from the terminals where they were started; do not run `FLUSHALL` or `SHUTDOWN` on any Redis server unless you are certain it belongs to the lab.

## 6. Full Synchronization: How Does a Replica Get the Dataset Initially?

When a replica lacks state eligible for partial sync with the upstream, it must perform **full synchronization**. A generalized model:

```mermaid
sequenceDiagram
    participant R as Replica
    participant P as Primary
    R->>P: Connect + replication handshake / PSYNC
    P-->>R: Insufficient history -> full resync
    P->>P: Generate RDB snapshot for replication
    P-->>R: Transfer data snapshot
    Note over P,R: Primary keeps receiving writes; changes are buffered/streamed
    R->>R: Load snapshot into replica dataset
    P-->>R: Send changes generated during sync
    R->>R: Apply write stream to catch up
    Note over R: Replica transitions to online replication
```

In Redis's traditional mechanism, the snapshot is produced via RDB and may use either **disk-backed** or **diskless replication** depending on version and configuration; the primary does not always have to write a persistent RDB file to disk before sending.

### 6.1. Resources Consumed by Full Sync

| Resource | Potential Pressure |
|---|---|
| CPU | Snapshot/fork, serialization, RDB loading, backlog application |
| Memory | Copy-on-write during snapshot, replication buffers |
| Disk | Temporary snapshot, RDB loading, or active AOF/RDB depending on configuration |
| Network | Sending a potentially multi-GB dataset to the replica |
| Latency | CPU/memory/network pressure slowing down client requests |
| Replica unavailability time | Replica must download and catch up before being considered fully synchronized |

If the dataset is 20 GB and multiple replicas reconnect at once, full sync can consume substantial bandwidth and memory. Do not take having 20 GB of Redis dataset as proof that 20 GB of RAM is enough to absorb all fork, buffer, and client load overhead.

### 6.2. Full Sync Can Replace Existing Data on the Replica

A replica does not merge record-by-record with its old local dataset. When syncing with another primary, the replica's data is replaced with the appropriate upstream dataset. Therefore:

- Do not use a Redis instance holding independent data as a test replica.
- Before switching upstreams, verify which source is the source of truth.
- Do not run `REPLICAOF NO ONE` and arbitrarily reconnect to the old primary during a split-brain situation.
- Document backup/restore procedures and key count/version validation after resync.

## 7. Partial Resynchronization: PSYNC, Replication ID, and Offset

Performing a full sync of the entire dataset after a brief network interruption would be very expensive. Redis supports **partial resynchronization** when the primary still retains sufficient history of the changes the replica missed.

### 7.1. Replication ID and Replication Offset

Redis associates the replication stream with a **replication ID** and an **offset**:

- The Replication ID identifies a primary's data history within the replication mechanism.
- The Offset indicates the processed position in the replication data stream.
- A replica knows the history and offset it has received/processed and can request the missing portion.

Diagram:

```text
Primary stream:    [ ... A B C D E F G H I ... ]
                               ^
                         Replica has up to D

Replica reconnects -> PSYNC replication-id offset(D)
Primary still has E..I in backlog -> sends only E..I
```

If the replication ID is incompatible or the missing data is no longer in the backlog, Redis may have to perform **full synchronization**.

### 7.2. What Is the Replication Backlog?

The backlog is a buffer on the primary holding a recent portion of the replication stream bytes to support partial resync. Relevant configuration options include:

```conf
repl-backlog-size 16mb
repl-backlog-ttl 3600
```

These are **illustrative** values, not universal optimal sizes:

- `repl-backlog-size`: size of the backlog holding recent changes.
- `repl-backlog-ttl`: how long the primary can retain the backlog after no replicas remain connected, depending on configuration/version behavior; setting 0 can prevent the backlog from being freed based on time.

The backlog is not a persistent event log for applications and does not replace Redis Streams. It serves the replication protocol.

### 7.3. Estimating the Partial Sync Window

If a workload generates an average of `W` bytes of replication stream per second and the effective backlog has `B` bytes, the approximate coverage duration is:

\[
T \approx \frac{B}{W}
\]

Example:

```text
Backlog B = 64 MiB = 67,108,864 bytes
Write stream W ≈ 4 MiB/s = 4,194,304 bytes/s
T ≈ 16 seconds
```

If a replica disconnects for 30 seconds while the primary writes steadily at 4 MiB/s, a 64 MiB backlog may **not be enough** for the missing portion ⇒ full sync. This is only an estimate: workload bursts, protocol framing, buffer structure, backlog lifecycle, and topology alter actual duration.

**Do not increase the backlog arbitrarily** to avoid full sync at all costs; the backlog consumes RAM on the primary. You must measure replication write rate, typical disconnect duration, and memory headroom.

### 7.4. Why Can the Replication ID Change?

A failover/promotion can create a new primary history with a new replication ID. Redis maintains mechanisms for recognizing valid histories to increase partial resync chances in some situations; do not assume an ID lasts forever.

If a replica connects to a primary that does not share a compatible history, Redis must resynchronize. During an incident, track **ID, offset, upstream, and failover events** together—do not merely compare raw offset numbers across two different primaries.

## 8. Replica States: Connecting, Syncing, or Disconnected

A replica can transition through the following states:

```mermaid
stateDiagram-v2
    [*] --> Standalone
    Standalone --> Connecting: REPLICAOF host port
    Connecting --> FullSync: PSYNC full resync
    Connecting --> PartialSync: Matching backlog available
    FullSync --> Online: Load snapshot + apply writes
    PartialSync --> Online: Apply delta
    Online --> Disconnected: Network/upstream fail
    Disconnected --> Connecting: Reconnect/retry
    Online --> Standalone: REPLICAOF NO ONE
```

During sync or while disconnected, a replica may still serve reads with stale data or reject certain commands depending on `replica-serve-stale-data`, its state, and the Redis version. Therefore, **a successful GET is not enough** to prove the replica has received the latest data.

### 8.1. Difference Between TCP Status and Data Freshness

| Observation | Can Be Inferred | Cannot Be Inferred |
|---|---|---|
| `PING` returns PONG | Redis process reachable | Replica has finished syncing |
| `master_link_status:up` | Link to upstream is up | Offsets are equal at all times |
| `master_sync_in_progress:0` | Not currently in full sync per INFO status | No remaining replica lag |
| Replica `GET` returns a value | Has a dataset available for reading | Value is as fresh as primary |
| Primary `connected_slaves:1` | One replica connected per INFO | Replica has durably stored all writes |
| `WAIT` returns a replica count | Number of replicas that ACKed within command scope | Does not guarantee zero data loss across all failovers |

You must combine multiple signals and check at the application layer with versions/timestamps according to consistency needs.

## 9. Practical Observation Using INFO replication and ROLE

The two most important commands for inspecting topology:

```bash
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

You do not need to read another Redis server's configuration file to know its **runtime** role: `INFO replication` and `ROLE` return live server information. However, they do not replace deployment configuration because a server's role could have been changed via dynamic commands.

### 9.1. INFO replication on the Primary

Sample **illustrative** output, not an executed lab result:

```text
# Replication
role:master
connected_slaves:1
slave0:ip=127.0.0.1,port=16380,state=online,offset=125000,lag=0
master_failover_state:no-failover
master_replid:34aa...example...
master_replid2:0000000000000000000000000000000000000000
master_repl_offset:125000
second_repl_offset:-1
repl_backlog_active:1
repl_backlog_size:16777216
repl_backlog_first_byte_offset:1
repl_backlog_histlen:125000
```

Legacy field names `connected_slaves` and `slave0` commonly still appear in Redis even though this lesson refers to the role as replica.

| Field | Meaning |
|---|---|
| `role:master` | Server is currently primary (legacy protocol name) |
| `connected_slaves` | Number of replicas currently connected to primary |
| `slave0:state=online` | Replica state as observed by primary |
| `slave0:offset=...` | Offset reported by replica to primary |
| `slave0:lag=...` | ACK/heartbeat delay as measured by Redis, in seconds |
| `master_replid` | Current replication history ID |
| `master_repl_offset` | Current offset of the replication stream |
| `repl_backlog_active/size/histlen` | Backlog status/capacity/history length |

Do not infer from `lag=0` that "the replica is accurate down to every command at the exact moment the metric was read." `lag` in INFO reflects ACK/connection cadence under sampling conditions; it **is not a linearizability bound** for every read.

### 9.2. INFO replication on the Replica

Illustrative output:

```text
# Replication
role:slave
master_host:127.0.0.1
master_port:16379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:125000
slave_repl_offset:125000
slave_priority:100
slave_read_only:1
connected_slaves:0
```

| Field | Meaning |
|---|---|
| `role:slave` | Replica, not primary |
| `master_host/port` | Upstream Redis being followed |
| `master_link_status` | Link to upstream up/down |
| `master_last_io_seconds_ago` | Time since the most recent I/O interaction |
| `master_sync_in_progress` | Whether initial snapshot sync is in progress |
| `slave_repl_offset` | Offset tracked by the replica |
| `slave_read_only` | Whether replica is configured to reject client writes |
| `slave_priority` | Failover candidate priority under the corresponding orchestrator |

Fields can vary across Redis versions and replication mechanisms; do not write Java code that parses `INFO` by fixed line position. Use key names and check for missing fields.

### 9.3. The ROLE Command

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

`ROLE` returns a RESP array. On a primary, the first element is `master`, followed by offset and replica information; on a replica, the first element is usually `slave`, followed by upstream host/port, connection status, and offset.

**When writing a Java client**, map the reply array types properly; if you only need to know what role a server has, `ROLE` is a concise interface. If you need to investigate disconnects/backlog, `INFO replication` provides more detailed fields.

### 9.4. Estimating Lag from Offsets

Within the same replication history (same compatible replication ID), the difference:

\[
\Delta_{\mathrm{bytes}}
=\max(0,\ \text{masterReplOffset}-\text{replicaReplOffset})
\]

can serve as a signal for roughly how many **bytes of the replication stream** the replica is missing. This is not the number of missing Redis keys or business events. If the primary changed history/ID across a failover, do not subtract offsets directly without context.

Example:

```text
Primary offset = 17,000,000
Replica offset = 16,500,000
Difference     = 500,000 replication bytes
```

Do not infer that exactly 500,000 bytes of **data values** or exactly 500,000 SET operations remain. The replication stream has protocol framing, command effects, and its own overhead. More importantly, an offset catching up at one point in time creates no guarantee that the replica will be caught up on every subsequent read.

## 10. Configuring and Securing the Replication Link

In real environments, primary and replicas typically run on multiple hosts across networks with firewalls, ACLs, TLS, and automation. Proper configuration is more than just entering the right IP.

### 10.1. Configuring replicaof by Hostname

```conf
replicaof redis-primary.internal 6379
replica-read-only yes
```

The hostname must be resolvable by the replica, the port must be reachable, the Redis primary must bind to the proper interface, and ACLs/protected-mode must permit the replication connection.

A common mistake when using Docker/Kubernetes:

```text
Replica container:
    replicaof 127.0.0.1 6379    # WRONG if primary runs in another container
```

Because `127.0.0.1` points to the **replica container**, not the primary container. Replace it with the appropriate DNS/service endpoint, along with a strategy for when the primary fails over or changes address.

### 10.2. AUTH and ACLs for Replication

When the upstream primary requires authentication, the replica needs credentials to log in before syncing. Redis provides options:

```conf
# Illustrating directive names. Do not put real secrets in documentation.
masteruser repl_user
masterauth <secret-from-secret-manager>
```

`masteruser` specifies the ACL username on the upstream, and `masterauth` is the password for authenticating the replication link. For older Redis versions/configurations using only the default user password, the mechanism may differ.

**Do not commit real secrets** to Git, logs, or CLI command examples. In production, secrets are provisioned via a Secret Manager/secure config management; control file permissions and rotate on schedule. The replication account should have the appropriate permissions per version documentation, avoiding unnecessary application admin privileges.

### 10.3. TLS and Networking

Redis can protect connections with TLS, and the **replication link must also be configured to use TLS** when network policy requires it (options such as `tls-replication` belong to TLS-enabled Redis configuration).

Checklist:

1. Replica resolves the primary hostname properly.
2. Firewall/security groups allow necessary connections; do not expose Redis to the public internet.
3. Appropriate TLS and certificates if connections cross trust boundaries.
4. Replication user/password are valid and have necessary permissions.
5. Client traffic and replication traffic are bounded appropriately for network capacity.
6. When the primary moves, routing/DNS/Sentinel/Cluster update consistently.

### 10.4. replica-announce-ip and replica-announce-port

When a replica runs behind NAT or a container network, the primary might see an IP/port that is not useful to clients or failover coordinators. Redis provides configuration options:

```conf
replica-announce-ip 10.0.1.20
replica-announce-port 6379
```

These values are **examples**. They supply the address the replica advertises in topology metadata. Do not enable them unconditionally without a NAT/container need and clear network routing. Announcing does not replace bind, TLS, or firewall configuration.

### 10.5. Risks of Making Replicas Writable

Redis has the configuration:

```conf
replica-read-only yes
```

This is the default option, protecting against clients accidentally writing to a replica. `replica-read-only no` can be set in specialized cases, but **should not be used** to build a multi-primary setup: local writes on a replica can be wiped/overwritten during replication sync or topology changes.

Normal applications must treat replicas as **read-only and potentially stale**. To write, route to the primary via the client/orchestrator.

## 11. Reading from Replicas: Scaling Reads While Understanding Consistency

A common use of replicas is distributing read traffic. Example:

```text
             Java API
              /    \
         writes     reads (stale OK)
           |          |
           v          v
         Primary   Replica pool
```

Distinctions to make:

- **Read load balancing**: client selects a healthy replica for `GET`/`ZRANGE`/`HGET`.
- **Read-your-writes**: immediately after `SET`, the same request must see the new value.
- **Monotonic reads**: subsequent requests must not see data older than a previously observed version.
- **Strong consistency**: every read reflects a single transactional order at the same point in time.

Asynchronous Redis replicas **do not automatically provide** these strong properties for replica reads. Applications must choose data paths based on requirements.

### 11.1. Read-Your-Writes

Example:

```text
POST /profile
   -> HSET profile:42 nickname "An"  (primary OK)
GET /profile
   -> HGET profile:42 nickname       (replica may still have "A")
```

Pragmatic solutions:

1. Within the request that just wrote, read back from the primary.
2. For clients/sessions needing monotonic reads, keep pinning reads to the primary for a window or maintain a version fence.
3. If choosing to read from replicas, check the record's version instead of trusting that delay is always small.
4. For data that does not need to be strictly fresh (blog lists, dashboard metrics), accept staleness and document the bounds.

Do not rely on a fixed `Thread.sleep(100)` in Java to "ensure the replica has caught up"; replication latency depends on load, network, and failovers.

### 11.2. Application-Layer Version Fence

Suppose a Hash contains:

```text
profile:42
  nickname  -> "An"
  version   -> 7
```

If a request committed version 7, but the replica returns version 6, the application can:

- fall back to reading the primary;
- retry the replica with a small budget;
- use the cached version 7 response retained within the request;
- or return a controlled error if a sufficiently fresh result cannot be provided.

**Condition:** the version must be updated **together with the data** under an atomic contract (multi-field `HSET` or script if needed), and there must be a valid source for comparison. A local system timestamp is not always a monotonically increasing version across nodes.

### 11.3. Stale Replicas When Link Is Down

Redis has the `replica-serve-stale-data` option. Normally a replica can continue serving reads from its existing dataset while disconnected from upstream. If set to `no`, Redis restricts many read commands while disconnected/syncing to reduce the risk of applications mistaking old data for fresh.

```conf
replica-serve-stale-data yes
```

**Keeping the default or changing to no depends on goals**: systems needing read availability may accept staleness; systems prioritizing not returning stale state may choose fail-closed. Setting `no` does not make a replica strongly consistent; it only affects serving behavior when the replica is out of sync or disconnected from upstream according to Redis's mechanism.

### 11.4. TTL and Expired Data on Replicas

The primary is usually responsible for deciding to delete keys whose TTL has expired and propagating the delete effects to replicas. Replicas track expiration metadata and have logic to **avoid returning expired keys** in many read scenarios, but this should not be treated as proof that all TTL-related state has primary-level consistency.

Server clocks, network delays, and replica state during failover affect expiration behavior. For session/permission expiry requiring exact accuracy, check time conditions at the auth layer or an appropriately guaranteed source rather than relying solely on read replicas.

## 12. WAIT: Requesting Replica ACKs Does Not Make Redis Fully Synchronous

Redis supports:

```text
WAIT numreplicas timeout
```

- `numreplicas`: desired number of replicas that have received prior writes from this client.
- `timeout`: maximum wait time in **milliseconds** in a normal command context.
- Return value: **actual number of replicas** that have ACKed up to the required offset when replying.

Example:

```bash
redis-cli -p 16379 SET lab:repl:wait:key value
redis-cli -p 16379 WAIT 1 1000
```

**Important warning:** `WAIT` tracks prior writes **on the same client connection**. Two independent `redis-cli` invocations as above use **two different TCP connections**, so this **is not a valid demo** of `WAIT` guaranteeing a client's preceding `SET`. To test properly, run both commands inside a single `redis-cli -p 16379` session or use a stateful Java connection:

```text
redis-cli -p 16379
127.0.0.1:16379> SET lab:repl:wait:key value
OK
127.0.0.1:16379> WAIT 1 1000
(integer) 1
```

A result of 1 is an example when a replica ACKs in time; in reality it could be 0 if replicas are offline or time out. You must **check the returned count** and not assume Redis throws an error if the desired number of replicas is not reached.

### 12.1. What Can WAIT Do?

It helps a client wait until **at least N replicas ACK** prior writes on the same connection (per Redis offset/contract). It can reduce the risk that a write ACKed on the primary has not reached any replica before the primary crashes.

### 12.2. What Can WAIT Not Do?

- Does not guarantee writes have been durably fsynced on all replicas.
- Does not elect a new primary or perform failover.
- Does not guarantee **zero write loss across every type of failover**.
- Does not create transactions between Redis and another database.
- Does not make reads from all replicas linearizable.
- Does not resolve retries when a client times out between `SET` and `WAIT`.

If a system requires higher safety with AOF, some Redis versions provide `WAITAOF` (Redis 7.2+), though version/persistence prerequisites and business requirements must be evaluated separately. Neither `WAIT` nor `WAITAOF` turns Redis into a full distributed transactional database.

### 12.3. Waiting on Replicas and Tail Latency

If every request waits for one or two ACKs, API p95/p99 can rise when replicas lag or the network slows down. Set timeouts appropriate to your budget, and decide:

```text
If WAIT returns fewer than requested:
  - Return error / unconfirmed?
  - Warn but accept that the write already ran?
  - Use a reconciliation workflow against a source of truth?
```

**Do not unconditionally retry non-idempotent writes** after `WAIT` returns 0: the write on the primary may have already succeeded, just without enough ACKs.

## 13. min-replicas-to-write: Restricting Writes When Replicas Are Unhealthy

The primary has related configuration settings:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

This example requires at least one replica considered healthy within the lag threshold before the primary **allows writes** (under Redis's applicable rules). If not enough replicas meet the condition, the primary can reject writes with an error like `NOREPLICAS`.

### 13.1. Effects and Limitations

| Condition | Effect |
|---|---|
| Enough healthy replicas | Primary continues accepting writes |
| Not enough healthy replicas | Primary may block writes to limit risk |
| Replica ACKs and then failover occurs | Does not by default guarantee absolute durability |
| Network partition between primary and replicas | May prioritize safety over write availability |

This is a **guard based on replication health**, not a two-phase commit. It does not require every write to be synchronously confirmed by every replica before returning OK.

### 13.2. Choosing Availability vs. Reducing Data-Loss Risk

Example cache service:

- If replicas are temporarily down for 5 minutes, still allowing primary writes may be acceptable because the cache can be rebuilt.

Example quotas/reward points:

- If write loss after failover causes significant errors, you may want to restrict writes when no healthy replica exists, or more importantly, use a primary transactional source of truth.

**Do not enable this limit without anticipating write-error impact** during replica maintenance or network outages. Configuration must match SLO/RPO/RTO and be tested in a non-production environment.

## 14. Replica Read-Only vs. Redis Cluster READONLY Command

Two easily confused terms:

1. `replica-read-only yes`: **configuration of a Redis replica** preventing clients from writing directly to the replica in replication.
2. `READONLY`: **Redis Cluster command** allowing a connection to serve read commands on a replica node under Cluster slot/routing rules.

Sending `READONLY` on standalone Redis does not change `replica-read-only`. Conversely, configuring a replica to allow local writes does not change Cluster slot routing.

### 14.1. Why Should You Not Disable replica-read-only?

Suppose a replica holds a cached snapshot replicated from the primary. If a Java client uses the wrong address and writes locally to the replica:

```text
Primary value: "A"
Replica local write: "B"
Re-sync from primary -> value may revert to "A"
```

The two systems will hold hard-to-explain states until sync occurs. Instead of allowing local writes, fix client routing and readiness/error reporting.

### 14.2. Replicas Are Not Places to Process Side Effects

Not only `SET`: "read" commands that actually have side effects, write scripts, or Redis Functions that write should also not be sent to read-only replicas. Redis provides read-only script/function mechanisms in appropriate versions, yet applications must still account for stale data.

## 15. When the Primary Fails: What REPLICAOF Does and Does Not Do

Suppose the primary on 16379 dies:

```text
Primary :16379  X unavailable
Replica :16380  -> upstream link down
```

The replica can:

- record `master_link_status:down`;
- attempt to reconnect to the upstream;
- continue serving reads per the stale-data configuration;
- retain the latest copy of data it received.

A replica **does not automatically decide** to become primary just because a Java client timed out. If an operator runs:

```bash
redis-cli -p 16380 REPLICAOF NO ONE
```

that is a **manual promotion**. You must verify:

1. Is the old primary truly no longer accepting writes, or merely partitioned?
2. Does the chosen replica have the freshest data in the group?
3. How will other replicas follow the new primary?
4. How will clients discover/switch to the new write endpoint?
5. If the old primary returns, how will you prevent it from continuing to accept writes?

**Never perform per-request automatic promotion** on connection errors: that is a very easy way to cause split-brain.

### 15.1. What Do Sentinel and Cluster Add?

| Environment | Coordination Role |
|---|---|
| Primary + replica with plain REPLICAOF | Replication; no automatic failover |
| Redis Sentinel | Monitors primary, quorum/failover decisions, and reconfigures replicas |
| Redis Cluster | Distributes hash slots across multiple primaries, with replicas and Cluster failover |
| Managed Redis service | HA/failover per provider contract and features |

Sentinel/Cluster do not completely eliminate replication lag or write loss in every network partition. You still need client topology discovery, retries, idempotency, and realistic RPO design.

### 15.2. Failover Does Not Reconcile Two Divergent Write Branches

After a failover:

```text
Old primary wrote value X but no replica received it
New replica promoted with value Y
```

When the old primary is brought back into the cluster as a replica of the new primary, data that existed only on the old primary may be replaced by the new data source. There is no automatic merge for arbitrary divergent writes. For critical events, rely on transactions/outbox/event logs and reconciliation from an authoritative source.

## 16. Replication vs. Persistence vs. Backup

Three concepts:

- **Replication**: maintains a live copy of the dataset on another Redis server.
- **Persistence**: saves Redis data to disk using RDB/AOF per configuration.
- **Backup**: stores copies with retention and recovery capability for operational errors/data loss.

| Scenario | Does Replication Protect Completely? |
|---|---|
| Primary host dies, replica received all writes | Helps provide a copy for failover |
| Client accidentally deletes a key on primary | **No**: `DEL` is also replicated |
| Application writes corrupt data | **No**: corrupt data is replicated |
| Both primary and replica suffer ransomware/misconfiguration | **No** |
| Replica lags, primary dies before replica receives writes | **No** |
| Need point-in-time recovery | **No** with live replication alone |

**Replication is not backup.** `DEL`, `FLUSHDB`, or logical data corruption can replicate to all replicas very quickly. For recoverability, you need backup/AOF/RDB policies and restore testing.

### 16.1. RDB/AOF and Simultaneous Data Loss Risk

If a primary has no persistence and loses its entire dataset after a restart, and then replicas reconnect and sync an **empty dataset** from the primary, the copies on the replicas can be wiped to match the upstream. This is a dangerous scenario when a primary auto-restarts empty and rejoins the topology.

Do not use "having replicas" as an excuse to disable all persistence on both primary and replicas in systems holding important data. Design restart/failover coordination, persistence, and backups to prevent empty datasets from propagating.

### 16.2. Replication and TTL

TTL metadata is replicated via Redis's mechanism, and the primary normally emits delete effects when keys expire so replicas stay in sync. When a replica is promoted, the new primary assumes responsibility for expiring/deleting keys as a primary.

This preserves TTL semantics but **does not turn expiry events into a durable event log**. Applications needing an exact history of expired keys require another event source; keyspace notifications/PubSub also do not guarantee delivery while offline.

## 17. Java/Lettuce: Clearly Separating Primary Write and Replica Read Ports

In Java applications, avoid a very real bug: using a single list of Redis endpoints and **randomly load-balancing all commands**, causing `SET` or writing Redis Functions to be mistakenly sent to a read-only replica.

Design clear API boundaries:

```text
WritePort  --> active primary endpoint
ReadPort   --> primary or read-replica pool per consistency policy
Monitor    --> ROLE / INFO / health / topology discovery
```

With a fixed two-instance standalone lab, this can be demonstrated with Lettuce:

### 17.1. Java Code on Two Separate Connections

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class ReplicationReadDemo {
    public static void main(String[] args) {
        RedisClient primaryClient =
                RedisClient.create("redis://127.0.0.1:16379");
        RedisClient replicaClient =
                RedisClient.create("redis://127.0.0.1:16380");

        try (StatefulRedisConnection<String, String> primary =
                     primaryClient.connect();
             StatefulRedisConnection<String, String> replica =
                     replicaClient.connect()) {

            // Write to primary; do not send SET/HSET to replica.
            String reply = primary.sync().set("lab:repl:java:course", "v2");
            System.out.println("primary SET => " + reply);

            // Read-your-writes: read primary immediately after writing.
            String fresh = primary.sync().get("lab:repl:java:course");
            System.out.println("primary GET => " + fresh);

            // Replica read for stale-tolerant reporting/cache.
            String possiblyStale =
                    replica.sync().get("lab:repl:java:course");
            System.out.println("replica GET => " + possiblyStale);
        } finally {
            replicaClient.shutdown();
            primaryClient.shutdown();
        }
    }
}
```

**Prerequisites:** Lab Redis instances on 16379 and 16380 are configured as in Section 5; the project has a compatible Lettuce dependency. The replica GET result may be `null` or `v2` depending on whether it has received the write at read time. Do not write tests asserting "replica must see v2 immediately after SET".

**Important note:** two hardcoded endpoints are only suitable for a lab. In production with Sentinel/Cluster/managed failover, clients must track the **changing topology** and separate reads/writes by current role. If the primary moves to another host, the old connection may become a replica; Java needs rediscovery/reconnect.

### 17.2. Separating Contracts at the Application Layer

```java
public interface RedisCourseStore {
    // Writes to primary; upon completion must produce an incrementing version.
    long publishVersion(String courseId, String content);

    // Always reads from primary or a source guaranteeing read-your-writes.
    String getFresh(String courseId);

    // May use a replica and return stale data within policy limits.
    String getEventuallyConsistent(String courseId);
}
```

This is an **application-defined** interface, not a built-in Lettuce method. Its goal is to make clear to reviewers which APIs may read from replicas. Some libraries support read preferences like `ReadFrom.REPLICA_PREFERRED`; understand that it can fall back and does not provide strong consistency.

### 17.3. Permission Anti-Pattern Example

**Avoid:**

```text
revocation API:
   DELETE token:123 on primary
   GET token:123 on replica
   if still present -> treat delete as failed and re-grant permission
```

The replica may not yet have applied `DEL`. For authentication, token revocation, and access control, use a read/write path with sufficient consistency per security policy; Redis replication is not an absolutely consistent authorization mechanism.

### 17.4. WAIT on the Same Connection in Java

Contract for a Redis client adapter:

```java
public interface ConfirmedPrimaryWritePort {
    record WriteAckResult(boolean primaryWriteSucceeded,
                          long acknowledgedReplicas) {}

    // SET and WAIT execute sequentially on the SAME primary connection.
    WriteAckResult writeThenWait(
            String key,
            String value,
            int requiredReplicas,
            long timeoutMillis);
}
```

In the implementation:

1. Borrow a primary connection (do not switch between sockets).
2. Send `SET` and check the reply.
3. On **that exact connection**, call `WAIT requiredReplicas timeoutMillis`.
4. Check the actual returned replica count.
5. Release the connection back to the pool/client upon completion.

This is an **illustrative port**, not a claim that a specific `wait...` method name exists in every Lettuce version. When using Redis Cluster, verify how the client pins connections and routes `WAIT` by shard; do not send `WAIT` to a different node and expect guarantees on the original write.

### 17.5. Retries and Unknown State

Suppose Java calls `HINCRBY quiz:42:attempts 1` on the primary. Redis increments it, but the response is lost due to a timeout. If Java automatically retries, the counter can increment **twice**.

Do not solve this by "reading a replica to see if the value incremented": the replica may be stale. If a request must execute exactly once, design a request ID/idempotency at the transactional source or atomic primary logic, combined with reconciliation on failover.

Redis replication replicates **state changes**, not automatic deduplication of HTTP requests or Java retries.

## 18. Runbook: Diagnosing a Disconnected Replica

When a replica stops following the primary, do not immediately promote it or blindly increase timeouts. A diagnostic sequence can be:

### Step 1 — Confirm You Are Looking at the Right Instances

```bash
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16380 PING
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

If Redis runs across multiple hosts, substitute the hosts per deployment. **Do not** send role-changing commands before confirming topology and source of truth.

### Step 2 — Inspect INFO replication on Both Sides

```bash
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
```

Check:

- Does the primary truly have `role:master`?
- Does the replica have the right `master_host/master_port`?
- Is `master_link_status` `up` or `down`?
- Is `master_sync_in_progress` equal to 1?
- Does the primary see the replica in `connected_slaves`?
- How are offset/backlog and `master_last_io_seconds_ago` changing?

### Step 3 — Check Network and Authentication

If the link is down:

- Is the primary's DNS/hostname/port reachable from the **replica host**?
- Have firewalls, network policies, NAT, or container service discovery changed?
- Are `masteruser/masterauth` passwords/ACLs expired or incorrect?
- Are TLS certificates / replication TLS configured properly?
- Is the primary restarting or failing over?

Do not use `PING` from a **personal developer workstation** as a substitute for testing connectivity from the replica host itself.

### Step 4 — Distinguish Full Sync vs. Partial Sync

If logs and INFO show repeated full resyncs:

- Is the backlog too small for the write rate and outage duration?
- Did the primary restart or change replication history?
- Is the replica repeatedly disconnected due to network/CPU/output buffer limits?
- Is RDB transfer/loading failing due to insufficient disk/memory?
- Does the deployment have too many replicas requesting sync simultaneously?

If partial resync succeeds after a brief disconnect, just monitor catch-up and read lag.

### Step 5 — Read Logs and Metrics in a Controlled Manner

Do not read production Redis logs without authorization. In real operations, administrators can inspect container/systemd/managed console event logs to look for:

```text
Connecting to MASTER ...
MASTER <-> REPLICA sync started
Partial resynchronization accepted
Full resync from master
MASTER <-> REPLICA sync finished with success
Connection with master lost
```

These lines are **common log interpretations**, not verbatim guarantees across all Redis versions. Combine with alerts on replica link down, offset lag, and full resync frequency.

### Step 6 — Confirm the Application Has Returned to Normal

Once the upstream is healthy:

1. Replica reports `master_link_status:up`.
2. No full sync is still in progress.
3. Offset/lag converges back to normal for the workload.
4. Test a new lab key written to primary and seen on replica within budget.
5. Java client read/write routing is correct; alerts return to normal.
6. No old Redis instance is still accepting writes outside the current primary.

**Restoring the link is only a technical condition.** If a failover occurred with write loss or split-brain, business data reconciliation against an authoritative source is required.

## 19. Performance Tuning and Replication Sizing

Replication incurs CPU, memory, network, and persistence I/O costs. A topology with many replicas does not give the primary "free" extra capacity.

### 19.1. Write Amplification Over the Network

Suppose the primary emits an average of `W=10 MiB/s` of replication stream with 3 direct replicas. Outbound payload bandwidth on the primary may be approximately:

\[
\text{outboundRate}\approx W\times3=30\ \text{MiB/s}
\]

This is a rough calculation **excluding protocol framing, ACKs, full sync snapshots, and TLS overhead**. If all three replicas require a full sync of a 50 GiB dataset, traffic can spike dramatically. Tiered/chained replica topologies can be used when clearly designed and benchmarked, but they add complexity and cumulative lag risk.

### 19.2. Backlog and Reconnect Time

If application writes increase from 1 MiB/s to 8 MiB/s while keeping a 16 MiB backlog:

```text
Before: 16 MiB / 1 MiB/s ≈ 16 seconds
After:  16 MiB / 8 MiB/s ≈ 2 seconds
```

Just a few seconds of network interruption can cause partial resync to fail and force a full sync. Monitor:

- write rate / replication stream rate;
- backlog histlen and size;
- full syncs per hour;
- replication lag and disconnect duration;
- RDB transfer/load time;
- RSS memory, CPU, network throughput, disk I/O.

Do not increase `repl-backlog-size` indefinitely: primary memory is bounded and must leave headroom for clients, copy-on-write, and buffers.

### 19.3. Heavy Replica Reads Slow Down Synchronization

A replica must simultaneously:

- apply the replication stream;
- serve `GET`/`HGET`/`ZRANGE` to many clients;
- manage memory/network;
- sometimes perform persistence/snapshots.

If CPU/network saturates, the replica can fall behind applying data, increasing lag. When scaling reads, measure **replication catch-up capacity under real read load**. A replica dedicated to heavy analytics queries may need separate configuration/resources rather than piling all reads onto one replica.

### 19.4. Avoiding Full Syncs During Peak Hours

When preparing to add a replica:

1. Estimate dataset size and transfer time.
2. Check memory/disk headroom on primary and replica.
3. Reduce the risk of multiple replicas syncing from scratch simultaneously.
4. Consider diskless replication suited to the version/infrastructure.
5. Monitor time until the replica transitions to `online` and p99 latency impact.
6. Only admit the replica into the read pool after it is sufficiently synced and healthy.

Do not use `PING PONG` as health readiness for a newly joined replica; it may still be loading a snapshot or lagging behind.

## 20. Choosing Replication, Sentinel, and Cluster for Three Scenarios

### 20.1. Small Cache Service with Rebuildable Data

```text
Redis primary + 1 replica
Source of truth: database
```

Priorities:

- Replica for reporting / stale-OK reads.
- Backups/configuration if fast recovery is desired.
- If primary dies, cache can be rebuilt or managed failover used.
- Does not require strong consistency on every cache `GET`.

For very small workloads, a managed Redis with built-in HA often has lower operational cost than building your own failover setup.

### 20.2. Learning Application Requiring Increased Availability

```text
        Java services
           |
         Sentinel/HA discovery
           |
    +---------------+
    | Active primary| -> Replica 1
    +---------------+ -> Replica 2
```

Key points:

- Replicas sync via `REPLICAOF` (directly or configured by the orchestrator).
- Sentinel/managed HA monitors and elects a new primary.
- Java client automatically discovers the current primary and handles reconnects.
- Write/read SLOs and write-loss risks still require verification.

### 20.3. Dataset and QPS Exceeding a Single Primary

If a single server lacks sufficient RAM/CPU and the keyspace is very large:

```text
Redis Cluster
  Slot group A: Primary A + Replica A1
  Slot group B: Primary B + Replica B1
  Slot group C: Primary C + Replica C1
```

Here:

- **Sharding** partitions the keyspace/slots across multiple primaries.
- **Replication** copies each primary's data to the replicas belonging to that shard.
- **Failover** is coordinated by the Cluster algorithm.

Adding 10 replicas to a single primary **does not partition the dataset** and does not increase write throughput for a single hot key. If a single key is hot, redesign the key/data model; replication can only help offload read traffic within limits.

### 20.4. Difference from Redis Streams

Streams hold **event history** per key and support consumer groups; replication copies Stream keys from primary to replica. When a primary loses writes not yet received by a replica, even Stream entries are at risk unless protected according to durability requirements.

Redis Streams solve **in-dataset job delivery/replay**, while replication solves **server-to-server dataset copies**. The two features complement rather than replace each other.

## 21. Scenario-Based Practice Exercises

All examples below are **simulations or commands for a two-port lab Redis on 16379/16380** and must not be applied directly to machines holding real data. Do not create extra files within the scope of this lesson; learners may run them in their own isolated environment as instructed.

### Exercise 1 — Distinguishing Primary and Replica Using ROLE

When both servers are running:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

**Task:** explain the first element of each reply and why `master`/`slave` appear in the protocol even though the curriculum uses primary/replica.

**Guided Answer:** the primary returns role `master` and the replica returns `slave` in the traditional protocol. These are Redis API compatibility names, not a misconfiguration or evidence of a different topology.

### Exercise 2 — Setting Up a Replica with REPLICAOF

Suppose both lab servers were started independently with no replication relationship yet:

```bash
redis-cli -p 16380 REPLICAOF 127.0.0.1 16379
redis-cli -p 16380 INFO replication
```

**Task:** determine which machine must receive the command, why an OK reply does not prove full sync has completed, and what can happen to server 16380's existing dataset.

**Answer:** send it to the server intended to become the replica (16380). Redis must connect and sync; during full sync the replica's dataset can be replaced by the copy from the primary. Never test on a server holding standalone data.

### Exercise 3 — Verifying Primary Write / Replica Read

```bash
redis-cli -p 16379 SET lab:repl:ex3 hello
redis-cli -p 16380 GET lab:repl:ex3
redis-cli -p 16380 SET lab:repl:ex3 local-write
```

**Task:** explain why the replica GET may transiently miss `hello`, and what result the SET sent to the replica usually receives.

**Answer:** data is replicated asynchronously, so GET may be stale. Replicas are read-only by default and reject SET; Java should route writes to the primary.

### Exercise 4 — Tracking Hashes and TTL

```bash
redis-cli -p 16379 HSET lab:repl:ex4 name Redis level 1
redis-cli -p 16379 EXPIRE lab:repl:ex4 60
redis-cli -p 16380 HGETALL lab:repl:ex4
redis-cli -p 16380 TTL lab:repl:ex4
```

**Task:** describe why TTL on the replica decreases over time and why a single TTL/GET on the replica cannot prove the replica is completely synchronized.

**Answer:** TTL is key metadata synchronized by replication, but read results may be stale during replica lag, full sync, or network outages. Check link and offset as well.

### Exercise 5 — How Much Backlog Does Partial Resync Need?

A primary generates a 4 MiB/s replication stream with a 64 MiB backlog. A replica loses network for 10 seconds and then reconnects.

\[
T\approx64/4=16\ \text{seconds}
\]

**Task:** is partial sync likely to succeed? What if the disconnect lasts 30 seconds?

**Answer:** at a steady write rate, 10 seconds falls within the theoretical 16-second window and **may** partial resync if the replication ID/history is valid and the backlog has not been lost. 30 seconds may overflow the backlog and force a full sync. Do not treat T as a guarantee because write bursts/offsets/lifecycle can vary.

### Exercise 6 — Reading INFO replication

Given the illustrative data:

```text
Primary:
  connected_slaves:1
  master_repl_offset:900000
  slave0:state=online,offset=850000,lag=1

Replica:
  master_link_status:up
  master_sync_in_progress:0
  slave_repl_offset:850000
```

**Task:** does an online replica mean it is fully caught up? What is the offset difference? Can you convert that difference directly into "number of missing writes"?

**Answer:** a 50,000-byte gap in the replication stream (for offsets in the same history); online/link up does not guarantee zero lag. Do not infer the number of missing write commands/events.

### Exercise 7 — Read-Your-Writes

A Java request:

```text
HSET profile:42 nickname "Mai" on primary
HGET profile:42 nickname from replica immediately
```

**Task:** if the app must reliably return the new nickname to the user who just updated it, which read path should you choose? What if you need to scale reads for a rarely changing public list page?

**Answer:** read from primary or use a version fence to satisfy read-your-writes; the public page can read from replicas if staleness is acceptable.

### Exercise 8 — WAIT Must Use the Same Connection

In the **same** `redis-cli -p 16379` session:

```text
SET lab:repl:ex8 new
WAIT 1 1000
```

**Task:** explain the meaning of WAIT returning 1 vs. 0, and why calling SET and WAIT in two separate `redis-cli` invocations does not share the same contract.

**Answer:** WAIT waits for ACKs of prior writes on the same connection. Returning 1 means at least one replica reported processing up to the required offset; 0 means insufficient ACKs under current conditions; neither proves fsync. Two CLI processes use two different connections.

### Exercise 9 — min-replicas-to-write and Availability

A primary is configured with:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

**Task:** when all replicas disconnect, does the primary continue accepting SETs? Why does this option not turn replication into synchronous commit?

**Answer:** the primary may reject writes due to a lack of replicas meeting the lag condition. This is a general condition on replica availability, not forcing replicas to ACK every write before the primary returns OK.

### Exercise 10 — REPLICAOF NO ONE and Split-Brain

Suppose A is still receiving writes and B is a replica. An operator suspects A is dead and runs on B:

```text
REPLICAOF NO ONE
```

Meanwhile, an older service continues writing to A.

**Task:** describe the consequences and the plan required for safe promotion.

**Answer:** two independent primaries can diverge. You must verify the old leader can no longer accept writes, choose a replica, switch endpoints, reconfigure remaining replicas, and reconcile; use Sentinel/Cluster/managed HA instead of ad-hoc promotion.

### Exercise 11 — Calculating Replication Bandwidth

A primary emits an average of 8 MiB/s of replication stream and has 4 direct replicas.

**Task:** calculate the approximate outbound payload and explain what overhead costs are omitted.

**Answer:** roughly 32 MiB/s = 33,554,432 bytes/s (excluding TCP/RESP framing, TLS, full sync snapshots, ACKs, and client traffic). Measure real network traffic for capacity planning.

### Exercise 12 — Difference Between Replica and Backup

A developer mistakenly runs:

```redis
DEL lesson:42
```

on the primary. One second later, all replicas no longer have `lesson:42`.

**Task:** why is this correct replication behavior yet useless for recovering accidentally deleted data?

**Answer:** deleting a key is a valid change from the primary and is therefore replicated. Recovery requires backup/restore, event logs, audit trails, or a reconstructible data source; live replicas do not retain version history.

### Exercise 13 — Docker/Kubernetes and Hostnames

A replica runs in container R and the primary runs in container P. The replica's config has:

```conf
replicaof 127.0.0.1 6379
```

**Task:** identify the bug, propose using service P's DNS hostname, and list two additional connectivity prerequisites.

**Answer:** localhost points to container R; use a reachable address for P, and check firewall/network policies, TLS, and credentials. During failover, the endpoint must also update via the coordinator.

### Exercise 14 — Java Clients and Non-Idempotent Retries

Java calls `INCR score:alice`; the server executes it, but the reply is lost; Java automatically retries INCR.

**Task:** after two INCRs, does replication automatically deduplicate the request? Does reading a replica immediately after timeout prove the first command never ran?

**Answer:** no. Replication propagates changes executed on the primary and does not process request IDs. Replicas may be stale. To ensure exactly once per business event, use an idempotency key/appropriate transaction.

### Exercise 15 — Choosing Technology for a Learning System

A system has 1 Redis primary serving cache at 50k reads/s, 2k writes/s, and a 15 GiB dataset; requirements:

- Cache can be lost and rebuilt from DB.
- List pages tolerate short staleness.
- Reward points/inventory must have an accurate transactional source.
- Needs automatic primary switchover when one machine dies.

**Guided Answer:** consider primary + replicas to scale reads, Sentinel/managed HA for failover, primary reads for sensitive update sessions, and DB transactions for reward points/inventory. Benchmark RAM/CPU/network/lag; do not use replicas as the sole backup.

## 22. Quick Troubleshooting Table for Replication Issues

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| `REPLICAOF` returns OK but GET sees no data | Sync in progress or replica lag | `INFO replication`, `ROLE`, wait for link online |
| Replica stuck in `master_link_status:down` | Wrong host/port, network, ACL/TLS | Host DNS, firewall, auth, logs |
| `master_host=127.0.0.1` inside container | Localhost pointing to wrong container | Change to primary's service DNS |
| Client SET on replica returns READONLY | Write sent to replica by mistake | Reroute to primary |
| Primary reports `connected_slaves:0` | No replica connected to it | Check role/upstream from both sides |
| Repeated full syncs | Small backlog, network flaps, primary restart | Measure write rate, backlog, RDB logs |
| Replica PING OK but values are stale | Link down or replica lag | Check offset, master link |
| Divergent data after promotion | Old primary still receiving writes, split-brain | Fencing/HA coordinator, reconciliation |
| WAIT returns 0 | Insufficient replica ACKs within timeout | Same connection? replicas online? network? |
| Java retry doubles counter | Timeout after write, no idempotency | Request IDs, ledger, retry policy |
| Primary rejects writes with NOREPLICAS | `min-replicas-to-write` guard | Check replica status/lag |
| Replica fails to load RDB | Insufficient disk/RAM, network drop, misconfig | Resources, logs, RDB transfer |
| Read traffic increases replica lag | Replica CPU/network overloaded | Read QPS/CPU/lag, add appropriate replicas |
| Accidentally deleted key missing on replicas too | `DEL` legitimately replicated | Backup/restore, do not expect replica preservation |
| Server becomes replica again after restart | Config still contains `replicaof` directive | Check startup/deployment configuration |
| INFO shows `role:slave` despite curriculum saying replica | Legacy field name | Correct role, not an error |

When troubleshooting, prioritize **reading state first** before altering topology. Changing primary/replica roles and restoring from backups are operations that can overwrite data and require a runbook and administrative authorization.

## 23. Self-Check Questions

1. What problems does Redis replication solve when running a single primary?
2. Which types of commands do primary and replica normally receive?
3. Does a replica store only half of the keyspace?
4. Does adding replicas automatically increase write throughput for a single hot key?
5. Why are one primary and one replica **not enough** to claim automatic HA?
6. Which server must receive the `REPLICAOF host port` command?
7. Why is `REPLICAOF` not a selective key-copying operation?
8. Can local data on a replica be lost during a full sync?
9. What does `REPLICAOF NO ONE` do to role and dataset?
10. Why can manual replica promotion cause split-brain?
11. How does the `replicaof` directive in a config file differ from the runtime command?
12. Why is `127.0.0.1` error-prone when Redis runs in Docker?
13. Why should `replica-read-only yes` be kept as the default?
14. Is Redis Cluster's `READONLY` command the same as `replica-read-only`?
15. Is Redis replication synchronous or asynchronous by default?
16. Does `SET` returning OK on the primary force replicas to have received the update?
17. When can a replica return stale reads?
18. How do you achieve read-your-writes after a profile update?
19. What problem does a version fence solve?
20. What data components must full synchronization send?
21. How does partial resynchronization rely on replication ID, offset, and backlog?
22. If the backlog is insufficient, what must Redis usually do?
23. Does `repl-backlog-size` affect RAM and network?
24. Why is `repl-backlog-ttl` not the retention duration of business events?
25. Does `master_link_status:up` prove the replica has caught up with all writes?
26. How do `ROLE` and `INFO replication` differ in level of detail?
27. Can two offsets from different replication IDs be subtracted directly to infer lag?
28. Why must `WAIT` follow writes on the same connection?
29. Does `WAIT` returning 1 guarantee durable fsync on 1 replica?
30. Does configuring `min-replicas-to-write` make Redis a synchronous database?
31. When is `replica-serve-stale-data no` useful, and what is the trade-off?
32. Why does a successful `GET` on a replica not prove data freshness?
33. Can Redis replication replace backups?
34. Why is an accidental `DEL` on the primary replicated to replicas?
35. What happens if a primary restarts empty and replicas sync from it?
36. What capabilities does Sentinel add over plain `REPLICAOF`?
37. How does Redis Cluster use replication and sharding simultaneously?
38. Why can retrying `INCR` after a timeout increment twice?
39. What components must be measured when adding three replicas to a large dataset?
40. When a system requires monetary transactions without write loss, what additional components are required?

## 24. Pre-Production Configuration Checklist

| Area | Verification Needed |
|---|---|
| **Roles** | Primary/replica accurate per `ROLE`, upstream host/port correct |
| **Data direction** | No accidental use of a server with an independent dataset as a replica |
| **Commands** | `REPLICAOF host port` or `replicaof` directive intentional |
| **Topology changes** | `REPLICAOF NO ONE` only under a promotion procedure |
| **Network addressing** | DNS/container service, firewall, bind, protected mode |
| **Authentication** | `masteruser/masterauth`, ACLs, secret rotation, TLS replication |
| **Availability** | Sentinel/Cluster/managed coordinator and client auto-discovery |
| **Status** | `master_link_status`, `master_sync_in_progress`, offset, lag |
| **Full sync** | RDB transfer, diskless options, RAM/disk/network headroom |
| **Partial sync** | Backlog size/ttl sufficient for write rate and disconnect window |
| **Replica reads** | Which endpoints allow staleness; read-your-writes |
| **Write safety** | No direct writes to replicas; `min-replicas...` guard if appropriate |
| **ACKs** | If using `WAIT`, check return count and same connection |
| **Durability** | AOF/RDB, backups, and tested restore procedures |
| **Incidents** | Split-brain fencing, failover, old primary rejoin, recovery |
| **Java** | Role-aware read/write connections, retry and idempotency policies |
| **Observability** | CPU, disk, network, backlog histlen, full sync events, p95/p99 |
| **Data safety** | Distinguish rebuildable cache from critical financial/inventory data |

## 25. Summary: Making the Right Design Decisions

| Need | Redis Mechanism to Consider | What Must Not Be Confused |
|---|---|---|
| Maintain a dataset copy | Primary–replica with `REPLICAOF` | Not a snapshot backup |
| Scale read throughput | Read from healthy replicas | Replicas can be stale |
| Initial synchronization | Full sync via RDB snapshot | Can replace the replica's dataset |
| Catch up after short outage | PSYNC partial + backlog | Requires same history and sufficient backlog |
| Inspect runtime topology | `ROLE` and `INFO replication` | PING is not enough |
| Prevent accidental client writes | `replica-read-only yes` | Does not create multi-primary |
| Wait for some replica ACKs | `WAIT` | Does not guarantee fsync or zero data loss |
| Restrict writes when few replicas are healthy | `min-replicas-to-write` | Can trade off write availability |
| Manually promote server | `REPLICAOF NO ONE` | Risk of split-brain if old primary still writes |
| Automatic failover | Sentinel/Cluster/managed HA | Replication alone does not fail over automatically |
| Partition data across multiple primaries | Redis Cluster sharding | Replicas do not automatically split the keyspace |
| Protect against accidental deletion/logic bugs | Backups, source logs, restore | Replication also copies `DEL` |
| Transactional money/inventory data | Appropriate database/ledger transactions | Do not rely solely on async replication |

**Conclusion:** Redis primary–replica provides an **asynchronous** data replication path that helps build read topologies and failover candidates. `REPLICAOF` determines which server follows which upstream; `REPLICAOF NO ONE` detaches a replica into an independent primary. Safe deployment requires understanding **full vs. partial sync**, inspecting `INFO replication`/`ROLE`, managing stale reads, backlog, TLS/ACL, topology discovery, persistence, and backups. Never conclude from an online replica that every write has been delivered, durably stored, or will automatically be elected primary during a failure.

### Official Redis Documentation

- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — async replication mechanism, PSYNC, full/partial sync, and configuration.
- [REPLICAOF](https://redis.io/docs/latest/commands/replicaof/) — changing upstream and `REPLICAOF NO ONE`.
- [INFO](https://redis.io/docs/latest/commands/info/) — replication status fields on primary and replica.
- [ROLE](https://redis.io/docs/latest/commands/role/) — server roles and offsets.
- [WAIT](https://redis.io/docs/latest/commands/wait/) — waiting for replica ACKs of previous writes.
- [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — AOF waiting mechanism by Redis version.
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF, and durability options.
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — failure detection and failover.
- [Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — sharding, replication, and topology changes.
- [Lettuce Redis client](https://redis.io/docs/latest/develop/clients/lettuce/) — Java connections and client management.
