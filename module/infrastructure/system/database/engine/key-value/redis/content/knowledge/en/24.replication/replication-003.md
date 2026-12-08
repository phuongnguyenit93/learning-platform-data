# Replication Offset, Replication Lag, and Status Inspection in Redis

An online learning platform may deploy Redis with a **primary** receiving write commands and one or more **replicas** to increase availability or offload read traffic. When Java updates view counts, study session state, or cache keys on the primary, that data is sent to replicas **asynchronously**. Therefore, for a period of time, the two nodes can hold different states.

How do you know how far a replica has received and applied? Does a replica reporting `master_link_status:up` guarantee it has caught up with the primary? Does `lag=0` on the primary mean no record is lagging? Why, when a replica disconnects and reconnects, does Redis sometimes transfer only the missing portion and other times synchronize the entire dataset? These questions directly relate to **replication ID, replication offset, acknowledgements, the replication backlog, and connection health**.

This lesson belongs to the **Replication** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. It focuses on understanding and measuring **replication offset**, distinguishing multiple meanings of "lag", using `INFO replication`, `ROLE`, and related metrics, diagnosing full/partial resynchronization, monitoring Redis Cluster/Sentinel, and designing Java read paths. The lab uses two Redis containers for hands-on practice without affecting production environments.

**Key message:** Redis replication is **asynchronous** by default. A command acknowledged by the primary does not mean replicas have received the command, replicas have durably persisted it, or a read from any replica will immediately observe that result.

## 1. Primary–Replica Model and Replication Stream

Redis uses a primary–replica mechanism: the primary processes write commands, generates a **replication stream**, and sends changes to replicas. Replicas read the stream and apply the corresponding commands to approach the primary's state.

```mermaid
flowchart LR
    A["Java producer"] -->|"SET / HSET / INCR"| P["Redis primary"]
    P -->|"Replication stream, offset increases"| R1["Replica A"]
    P -->|"Replication stream, offset increases"| R2["Replica B"]
    Q["Java reader"] -->|"GET"| R1
    R1 -.->|"ACK offset"| P
    R2 -.->|"ACK offset"| P
```

A successful write command on the primary typically follows this timeline:

```text
T1  Java sends SET course:42:status published to primary
T2  Primary executes SET, returns OK to Java
T3  Replication stream travels to replica
T4  Replica receives and applies change
T5  Replica sends offset acknowledgement (ACK) to primary
```

These milestones only illustrate logical relationships; network transmission, stream sending, internal processing, and ACKs can overlap. What must be remembered is that **there is no guarantee that T2 waits for T4/T5** under default asynchronous replication.

| Component | Role | Does Not Automatically Guarantee |
| --- | --- | --- |
| Primary | Receives and processes write commands | All replicas received it the instant `OK` is returned |
| Replica | Receives and applies replication stream | Always synchronized in real time |
| Replication offset | Tracks position in the stream | Number of commands, keys, or milliseconds of lag |
| ACK | Reports replica progress to primary | Data has been fsynced to disk |
| Replication backlog | Retains recent stream segment for replica catch-up | Always sufficient for every interruption |

**Replication is not backup.** When an operator accidentally deletes a key on the primary, the deletion can be replicated to replicas; returning to a previous state still requires backups or an appropriate historical recovery mechanism.

## 2. What Do Replication ID and Offset Actually Represent?

Redis associates a replication history with a **replication ID** (*replid*), while tracking **offset** as the position within the replication data stream. On the primary, the `master_repl_offset` field indicates the primary's stream position progress at the time statistics are read.

Common misconception: **offset is not the number of write operations**. Essentially, it is the **byte position in the replication stream**. A `SET` with a large value, a command modifying many elements, or several small sequential commands can increment the offset by different amounts.

```text
Replication history: replid = ABCD... (illustrative)

Stream:  [bytes 1..1000][bytes 1001..1300][bytes 1301..1600]
Primary offset: 1600
Replica A applied up to: 1600
Replica B applied up to: 1300

Replica B has an offset gap of roughly 300 bytes,
which does NOT mean lagging by exactly 300 commands or 300 milliseconds.
```

### Two Conditions for Comparing Offsets

1. **Same replication history**: you must check the replication ID and related milestones. After a failover or primary switch, identical offset numbers do not necessarily represent the same data history.
2. **Comparable sampling times**: if you read the primary at 12:00:01 and the replica at 12:00:03, the difference is not an atomic snapshot of the two nodes.

Redis may expose `master_replid`, `master_replid2`, and `second_repl_offset` to support replication history across role changes. **Do not look at a single offset number and conclude the new node has caught up** if the replication lineage has changed.

| Field / Concept | Practical Meaning |
| --- | --- |
| `master_replid` | ID of the current replication history |
| `master_replid2` | Previous history ID retained to support certain role-change cases |
| `second_repl_offset` | End boundary associated with the secondary history ID |
| `master_repl_offset` | Stream position of the primary at measurement time |
| Replica offset | Stream progress received/processed/ACKed by the replica depending on field |

**Do not** confuse `replid` with a hostname, IP address, or Redis Cluster node ID. The Replication ID has a specific meaning within the PSYNC protocol.

## 3. Offset Gap: How to Read It Correctly?

If primary and replica follow the same replication history and metrics are collected closely in time:

\[
\text{offset gap} \approx
\text{primary master\_repl\_offset}
- \text{replica applied/ACK offset}
\]

Simulated example:

| Node | Offset Value (illustrative) |
| --- | ---: |
| Primary | 5,200,000 |
| Replica A | 5,199,800 |
| Replica B | 5,080,000 |

Then the approximate differences are:

- Replica A: **200 bytes**.
- Replica B: **120,000 bytes**.

These two numbers only indicate **distance in the stream**, not that A is 200 ms behind or B is 120,000 ms behind. If stream throughput is 2 MiB/s, a 120 KiB gap can be made up very quickly; if the link is only a few KiB/s or the replica is CPU-bound, catch-up can take longer.

### Different Offset Types Are Not Always Synonymous

On replicas in some Redis versions, `INFO replication` may display:

- `slave_read_repl_offset`: progress **read** from the primary stream.
- `slave_repl_offset`: progress **processed/applied** as reported by the replica.
- `master_repl_offset`: some versions also emit this field on replicas, reflecting the offset from that node's perspective.

On the primary, `slave0:...offset=...` represents the **replica-ACKed** progress known to the primary. Read field names according to **role and version**, rather than treating every field containing "offset" as the exact same metric.

If a replica's offset appears ahead of the ACK offset displayed by the primary, it may simply mean the **ACK has not yet been sent/received/updated**. In a healthy cluster, small transient differences occur naturally.

## 4. What Is the lag Field on the Primary?

In the primary's `INFO replication`, the `slave0`/`slave1` fields usually look like:

```text
slave0:ip=172.20.0.3,port=6379,state=online,offset=5200000,lag=0
```

This is **illustrative output**; the IP and offset are not real data from a learner's environment.

**`lag` in the replica entry on the primary is typically the number of seconds since the most recent acknowledgement received by the primary from that replica.** It is **not** a conversion of replication offset gap into seconds of stale data.

| Metric | Unit | Interpretation |
| --- | --- | --- |
| `slave0 ... lag=2` | Seconds | Primary has not received a new ACK from replica for about 2 seconds |
| `master_repl_offset - slave0.offset` | Bytes in replication stream | Stream progress gap known to primary |
| `master_last_io_seconds_ago` on replica | Seconds | Time since last I/O with primary from replica's perspective |
| `GET` latency on replica | Milliseconds | Execution time of a read command, not directly data freshness |
| Age of a business event | Seconds/minutes | Requires data timestamp/version to verify |

Because replicas typically ACK periodically, `lag=1` does not automatically mean read data is exactly one second stale. Conversely, `lag=0` also **does not prove a write just committed on the primary is already present on the replica**. Combine **link status, ACK offset, offset gap, trend across multiple samples, and business data correctness**.

### A Common Misconception

> "Master reports `lag=0`, so the replica definitely has no delay and the app has read-after-write consistency."

This statement is false. `lag=0` only reflects a relatively recent ACK; between two ACKs, the primary can still generate new writes. Furthermore, if the app reads from a different replica, one replica's status does not speak for another.

## 5. INFO replication on the Primary

On the primary, the main commands are:

```redis
INFO replication
ROLE
```

An abbreviated example might look like:

```text
# Replication
role:master
connected_slaves:2
slave0:ip=172.20.0.3,port=6379,state=online,offset=5200000,lag=0
slave1:ip=172.20.0.4,port=6379,state=online,offset=5199800,lag=1
master_replid:0123456789abcdef...             (abbreviated)
master_replid2:0000000000000000000000000000000000000000
master_repl_offset:5200000
second_repl_offset:-1
repl_backlog_active:1
repl_backlog_size:1048576
repl_backlog_first_byte_offset:4151425
repl_backlog_histlen:1048576
```

Note that `...` strings and values in this output are **illustrative**; real Redis returns full IDs and fields may vary by version.

| Field | Monitoring Purpose |
| --- | --- |
| `role:master` | Node is acting as primary |
| `connected_slaves` | Number of connected replicas recorded by Redis |
| `slave0 ... state=online` | Corresponding replica is online according to primary |
| `slave0 ... offset` | Replica-ACKed position known to primary |
| `slave0 ... lag` | Seconds since most recent ACK |
| `master_repl_offset` | Current primary stream offset |
| `master_replid` | Current replication history ID |
| `repl_backlog_active` | Whether backlog buffer is active |
| `repl_backlog_size` | Configured size of backlog |
| `repl_backlog_first_byte_offset` | Earliest byte still retained in backlog |
| `repl_backlog_histlen` | Actual history bytes currently held |

The field names `slave0` and `connected_slaves` are **legacy names still present in output**, even though modern documentation prefers the term "replica." Do not interpret them as a different type of node.

### How Does ROLE Help?

`ROLE` returns the role and replication info in a structured format. On a primary, output typically includes role `master`, offset, and a list of replicas with their stream positions. It is useful for tools identifying roles, though `INFO replication` is usually clearer when investigating ACK lag, backlog, and sync status.

## 6. INFO replication on the Replica

On the replica:

```redis
INFO replication
ROLE
```

Abbreviated example:

```text
# Replication
role:slave
master_host:redis-primary
master_port:6379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_read_repl_offset:5200000
slave_repl_offset:5200000
slave_priority:100
slave_read_only:1
```

Across Redis versions, field names and ordering may differ. If a field is not returned, **do not fabricate a value of 0 to populate a metric**; check the version and corresponding documentation.

| Field | Key Meaning |
| --- | --- |
| `role:slave` | Node is a replica |
| `master_host` / `master_port` | Upstream that replica follows |
| `master_link_status:up` | Connection to upstream is active |
| `master_link_status:down` | Connection to upstream is broken/failing |
| `master_last_io_seconds_ago` | Time since most recent I/O with upstream |
| `master_sync_in_progress:1` | Replica is undergoing initial/full synchronization |
| `slave_read_repl_offset` | Stream offset read by replica, if present |
| `slave_repl_offset` | Stream offset processed by replica, if present |
| `slave_read_only:1` | Replica configured as read-only |

**`master_link_status:up` does not mean offset equals the primary.** It is only a link condition; there can still be backlog catch-up, slow processing, or pending ACKs.

### Replication Sync Is a Critical State

During a full synchronization, a replica may report `master_sync_in_progress:1` and specific progress fields such as bytes transferred. At this time, it may not yet serve data matching application requirements. Do not route critical read traffic to a replica solely because the Redis process responds to `PING`.

If the link is down, a replica may serve **stale data** depending on `replica-serve-stale-data`. Behavior when the link is down must be tested against your actual command types and Redis version.

## 7. PSYNC: Which Offset Does the Replica Ask to Resume From?

When a replica connects to the primary, Redis can sync in two ways:

1. **Partial resynchronization:** transfers only the missing portion of the stream, if the primary still holds the needed historical data and replication ID/offset qualify.
2. **Full resynchronization:** transfers the full baseline data state, usually via RDB, and then continues applying changes generated during sync.

The **PSYNC** protocol uses the replication ID and offset to determine whether the replica can continue from its prior position or must receive everything from scratch.

```mermaid
flowchart TD
    A["Replica reconnects"] --> B["Propose PSYNC: replid + offset"]
    B --> C{"History matches and backlog still has needed bytes?"}
    C -->|"Yes"| D["Partial resync: send missing stream segment"]
    C -->|"No"| E["Full resync: send snapshot + new stream"]
    D --> F["Replica applies, ACKs offset, goes online"]
    E --> F
```

### Why Is Full Resync More Expensive?

Full synchronization may require:

- Creating/transferring the dataset image and changes occurring during sync.
- High bandwidth, memory buffers, and substantial I/O.
- Time to load the dataset on the replica.
- Extra CPU and copy-on-write (COW) on the primary depending on implementation.

If a dataset is many GiB and the replica has a slow network link, full resync creates far greater load than transmitting a few kilobytes of missing stream. Hence, **offset and replication backlog are operational metrics**, not mere metadata.

## 8. Replication Backlog and Conditions for Partial Resync

The primary maintains a **replication backlog** as a circular buffer storing recent stream history so a disconnected replica can retrieve missed bytes.

```text
Replication backlog (illustrative)

|<---- bytes still retained in buffer ---->|
                                      primary offset
first byte -------------------------->|
         replica A needs from here ---|

If bytes replica needs are still present -> chance for partial resync.
If overwritten in buffer -> usually requires full resync.
```

Fields in `INFO replication`:

```redis
INFO replication
CONFIG GET repl-backlog-size
CONFIG GET repl-backlog-ttl
```

| Name | Interpretation |
| --- | --- |
| `repl_backlog_size` | Configured size of circular buffer (bytes) |
| `repl_backlog_first_byte_offset` | Offset of earliest byte still stored |
| `repl_backlog_histlen` | Actual number of stream bytes currently in backlog |
| `repl_backlog_active` | Whether backlog is currently active |
| `repl-backlog-ttl` | Duration Redis may keep backlog after no replicas remain connected, per mode and version |

When the backlog is active and populated, the currently retained byte range is approximately:

\[
[\text{first\_byte\_offset},
 \text{first\_byte\_offset} + \text{histlen} - 1]
\]

For partial resync, the replica needs the byte **immediately following** its previously synced offset, and that segment must remain within a compatible history. **Falling inside the backlog range is not the sole condition**: replication ID, version, failover state, and PSYNC rules must also align.

### The Backlog Is Not a Key-Data Cache

The backlog stores **stream bytes**, not "the 1,000 most recent keys." High write traffic can overwrite the circular buffer very quickly even if the number of distinct keys grows little. Nor is it an AOF/RDB or backup usable to restore an arbitrarily lost node.

## 9. Estimating Backlog Size from Traffic Rate and Outage Duration

A rough formula:

\[
\text{minimum backlog}
\approx
\text{replication stream generation rate}
\times \text{target outage tolerance duration}
\]

Suppose monitoring shows the primary generates an average of **2 MiB/second** of replication stream and you want a replica to have a chance to catch up after a **30-second** link interruption:

\[
2\ \text{MiB/s} \times 30\ \text{s} = 60\ \text{MiB}
\]

If only a 16 MiB backlog is configured, history can be overwritten in about 8 seconds at that rate. Setting a 64 MiB backlog may be **barely enough on average** but lacks headroom for traffic spikes, data growth, or reconnect delays. A realistic design might choose a larger size after measuring bursts and available RAM.

| Scenario | Likelihood |
| --- | --- |
| 5-second link drop, low write stream | Backlog likely still holds enough for partial resync |
| 1-minute link drop, very high write stream | Backlog likely lost needed bytes |
| Replica disconnected too long and backlog deallocated | Full sync likely required |
| New primary after failover with different history | Must consider old/new replid and continuation eligibility |

Tuning in an authorized environment:

```redis
CONFIG GET repl-backlog-size
CONFIG SET repl-backlog-size 67108864
CONFIG GET repl-backlog-size
```

`67108864` bytes equals **64 MiB**. **Do not run `CONFIG SET` on production just for a lab exercise**: increasing the backlog consumes RAM, runtime changes may not survive restarts, and managed system configuration policies must be respected.

## 10. Replication Lag: Network, CPU, I/O, or Policy?

Replication lag has multiple causes that must be distinguished by symptoms:

| Symptom | Likely Area to Investigate | Verification Step |
| --- | --- | --- |
| `master_link_status:down` | Network, DNS, firewall, auth, upstream down | Redis logs, connectivity to upstream |
| Link up yet offset gap steadily grows | Replica unable to keep up with stream rate | CPU, network throughput, event loop, output buffer |
| `lag` on primary rising | ACKs arriving slowly or link issues | Compare ACKs and offsets across multiple timestamps |
| Replica `master_sync_in_progress:1` prolonged | Large/slow full sync, RDB or loading bottleneck | `INFO persistence`, disk/network/RAM |
| `sync_full` rising frequently | Repeated full resyncs | Backlog, reconnects, replication ID, logs |
| Replica frequently reconnects | Unstable link, timeouts, auth, resources | Logs on both nodes and `master_last_io_seconds_ago` |
| Replica reads return old values despite tiny gap | Request hit another replica or slow replica; read routing | Attach node ID, check key version on exact node |
| Sudden spike in write throughput | Backlog wraps quickly, replica easily falls behind | Measure bytes/s, disk/network, and backlog |

A replica may **receive the stream quickly yet apply it slowly** if processing is bottlenecked; therefore, if your Redis version exposes both read offset and applied offset, compare both metrics. A large gap between the two is a signal to investigate, rather than relying solely on `master_link_status`.

### Do Not Convert Every Measurement into "Lag Seconds"

A 10 MiB offset gap **cannot** be converted into 10 seconds without knowing both generation rate and catch-up rate. Dividing gap by bytes-per-second is only an **estimate assuming steady rates**; sudden workload bursts invalidate it.

## 11. INFO stats: Full Sync, Partial Sync, and Resync Failures

Useful statistical counters on Redis depending on version:

```redis
INFO stats
INFO replication
INFO persistence
```

Some fields in `INFO stats`:

| Field | Meaning |
| --- | --- |
| `sync_full` | Number of full synchronizations recorded |
| `sync_partial_ok` | Number of successful partial resyncs |
| `sync_partial_err` | Number of partial resyncs that could not be performed or failed |
| `total_net_input_bytes` / `total_net_output_bytes` | Total network traffic; **not** replication-only |

These counters should be viewed as **deltas over time**, not just absolute values since process startup. If `sync_full` rises repeatedly after every brief packet loss, inspect undersized backlogs, replica restarts, timeouts, or incompatible replication history.

### Interpretation Example

```text
10:00 sync_full = 1, sync_partial_ok = 2
10:15 sync_full = 1, sync_partial_ok = 5

Over 15 minutes there were 3 more partial resyncs;
no additional full resyncs. This alone does not prove
the system is completely healthy: why did the replica reconnect 3 times?
```

If metrics appear on both primary and replica, verify **which node records which counter** in your actual Redis version. During failover or restart, counters may reset; do not compute "negative rates" by subtracting across a node-change event.

## 12. WAIT: Waiting for Replica ACKs, Not Synchronous Commit

Redis provides the `WAIT` command so a client can ask to wait until a number of replicas acknowledge processing the replication stream up to the offset of **preceding write commands on the same connection**.

```redis
SET lab:repl:critical "v1"
WAIT 1 2000
```

When both commands are sent **over the same connection to the primary**, `WAIT 1 2000` asks for at least **1 replica**, waiting up to **2,000 ms**. The integer reply indicates the **actual number of replicas that met the condition**, e.g., `1`, or `0` if not enough responded before returning.

**Three limits to remember:**

1. `WAIT` does not guarantee replicas have **fsynced** data to disk.
2. `WAIT` does not turn Redis into a strong consensus system or distributed transaction; failover/data-loss scenarios still exist.
3. `WAIT` is **connection-bound**. Do not send `SET` over connection A and then call `WAIT` over connection B from a pool assuming it waits for that operation.

### WAITAOF and fsync Are a Different Tier

On Redis supporting `WAITAOF` (since Redis 7.2) with suitable persistence configuration, clients can wait for local/replica AOF fsync counts:

```redis
WAITAOF 1 0 2000
```

This is a syntax example: requesting **1 local**, **0 replicas**, timeout **2,000 ms**. Check the return values and server capabilities; the command does not replace backups or protect against all hardware failures.

**Do not run the `WAITAOF` example directly on a lab with `appendonly no`** expecting fsync guarantees: the replication lab below deliberately disables AOF to isolate replication from persistence.

## 13. min-replicas-to-write: Restricting Writes Based on Replica Availability

A primary can be configured to **reject certain write commands** when there are not enough replicas considered "up to date" within a threshold:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Idea behind the illustrative configuration: require at least one replica sending ACKs recently enough (e.g., within a 10-second threshold). When unmet, the primary can reject writes with an error such as `NOREPLICAS`.

| Option | Purpose | Does Not Guarantee |
| --- | --- | --- |
| `min-replicas-to-write` | Minimum replicas considered eligible to allow writes | Replicas have received the specific command being acknowledged |
| `min-replicas-max-lag` | ACK age threshold to deem a replica caught up | Replication offset gap is always 0 |

**This is a risk-reduction control**, not synchronous replication. A replica with a recent ACK has not necessarily received the Java write just acknowledged by the primary.

If configured too strictly, minor network glitches can stop the primary from accepting writes even while Redis is running. Deployment requires trading off **availability vs. data-loss risk**, reviewing business needs, configuration permissions, and operational plans.

## 14. Reading from Replicas: Stale Reads and Read-After-Write

Example of a Java API just updating status:

```text
Java -> primary: SET course:42:status completed
Primary -> Java: OK
Java -> replica: GET course:42:status
Replica -> Java: "in-progress" (stale)
```

This is expected possible behavior with asynchronous replication, **not necessarily a Redis bug**. If a screen requires **read-your-writes**, reading from an arbitrary replica may fail to satisfy it.

### Choosing Based on Business Requirements

| Requirement | Appropriate Design Direction |
| --- | --- |
| Analytics dashboard tolerating short drift | Can read replica and display freshness |
| Non-sensitive catalog lookup | Can read replica when link/offset gap is within threshold |
| Displaying status immediately after user writes | Read primary for a window, or use appropriate version/watermark |
| Deciding remaining seats before enrollment | Do not rely on stale replica; use primary/atomic operation |
| Authorization, token revocation, payment pricing | Be cautious; choose read path meeting consistency needs |
| Reports requiring consistent snapshot | Replication offsets do not create cross-node snapshots automatically |

**`WAIT 1` does not mean a subsequent `GET` on any arbitrary replica is guaranteed to see the preceding write.** With multiple replicas, `WAIT` may succeed because of replica A while Java reads from lagging replica B. Across failovers or routing changes, guarantees must be re-evaluated.

### Serving Stale Data Configuration

Replicas have options like `replica-read-only` and `replica-serve-stale-data`. They govern which commands can be served when the link to the primary is broken or syncing is incomplete.

```redis
CONFIG GET replica-read-only
CONFIG GET replica-serve-stale-data
```

Do not confuse `replica-read-only yes` with "guaranteeing fresh read data." It only restricts writes on the replica; it does not make the replication stream synchronous.

## 15. Redis Sentinel, Cluster, and Primary Changes

In Sentinel or Redis Cluster deployments, a failure can cause a replica to be elected as the new primary. Consequently:

- Role changes from replica to primary.
- Replication ID and offset history may advance to a new generation; Redis keeps secondary ID info in appropriate situations to support partial resync.
- Remaining replicas must follow the new primary.
- Java clients may switch endpoints after failover; metrics scraped from the old node are no longer current primary metrics.

**Do not compare offsets of the old primary and new primary as an unchanged yardstick** after a failover event without checking replid/lineage.

### Sentinel Does Not Automatically Eliminate Stale Data

Sentinel assists with monitoring, detection, and failover orchestration in applicable setups, yet Redis replication remains asynchronous. Writes acknowledged by the old primary that never reached the promoted replica are still at risk of loss on failover.

### Redis Cluster

Cluster has multiple primaries for different hash slots; each primary has **its own** replication stream and replica set. There is no single cluster-wide `master_repl_offset`. When monitoring, tag metrics by **cluster, shard, node, role, replication ID** and track each primary–replica pair.

When using a Java Cluster client, avoid pinning a stale replica address after topology changes. Clearly evaluate the client's primary/replica read preference and handle redirects/failovers.

## 16. Java: Measuring Status and Choosing Read Paths

With Jedis against a specific Redis endpoint, you can retrieve `INFO replication`:

```java
import redis.clients.jedis.Jedis;

public class ReplicationInfoDemo {
    public static void main(String[] args) {
        // Redis is configured with appropriate auth/TLS/port in real deployments.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String info = jedis.info("replication");
            System.out.println(info);
        }
    }
}
```

This snippet merely illustrates **reading raw INFO text from an endpoint** on localhost; it does not discover other primaries/replicas in a cluster from a single node call. For your specific Jedis version, verify dependencies, TLS/auth config, and connection/pool management.

### Do Not Parse Lag with Arbitrary Substring Searches

A proper monitoring system should:

1. Safely split each `INFO replication` line into **key–value** pairs.
2. Read `role` before interpreting field names.
3. On a primary, parse each `slaveN` entry into `ip`/`port`/`state`/`offset`/`lag`.
4. On a replica, read `master_host`, `master_link_status`, `master_sync_in_progress`, and available offset fields.
5. Preserve node/role/replid labels and collection timestamp; **never merge offsets from different generations**.
6. Never assume every INFO field exists in every Redis version.
7. Build time-series metrics and alert across multiple samples rather than triggering on a brief small gap.

### Read-Path Selection Pseudocode

```java
// Design pseudocode, not verbatim compilable Java.
ReadTarget chooseReadTarget(Operation op, ReplicationHealth health) {
    if (op.requiresImmediateConsistency()) {
        return PRIMARY;
    }
    if (!health.linkUp()
        || health.fullSyncInProgress()
        || health.offsetGapBytes() > configuredMaxGapBytes()
        || health.ackAgeSeconds() > configuredMaxAckAge()) {
        return PRIMARY; // if primary is healthy and business logic permits fallback
    }
    return REPLICA;
}
```

Classes and methods in this pseudocode are **conceptual**. Do not use a static offset gap threshold for every workload; good thresholds consider stream rate and data staleness tolerance. **Fallback to primary** must also have capacity/timeouts, otherwise all read traffic can overwhelm the primary during replica issues.

## 17. Monitoring: Combining Multiple Signals Rather Than One Number

An operational replication dashboard should include:

| Metric | Source | What to Look For |
| --- | --- | --- |
| Current role | `INFO replication`/`ROLE` | Did primary/replica change unexpectedly? |
| Link status | Replica `master_link_status` | Link up/down over time |
| Replica ACK age | Primary `slaveN.lag` | Prolonged ACK delays |
| Primary stream offset | `master_repl_offset` | Stream generation rate |
| Replica progress | `slaveN.offset` / replica offset | Gap and catch-up trend |
| Replication ID | `master_replid` and lineage | Generation change after failover? |
| Backlog size/histlen | `INFO replication` | History sufficient for expected outages? |
| Full/partial resync | `INFO stats` | Do reconnects frequently become full syncs? |
| Sync in progress | Replica `master_sync_in_progress` | Unusually prolonged syncs |
| Network bytes/s | `INFO stats` + OS | Bandwidth and saturation |
| CPU, memory, I/O | `INFO` + OS | Can replica keep up with processing load? |
| Business freshness | Timestamp/version in app data | Are users seeing stale versions? |

### Example of a Conditional Alerting Policy

There is no single standard threshold for every Redis. A reference design:

- **Critical** if `master_link_status:down` persists across multiple polling cycles or replica cannot sync.
- **Warning** if offset gap grows continuously across multiple samples **and** shows no sign of catching up.
- **Warning** if ACK age exceeds operational thresholds, not just a brief single spike.
- **Warning** if `sync_full` increases repeatedly, especially with large datasets.
- **Critical** if a read filter permits stale replicas when business logic requires strict consistency.

Distinguish between monitoring **failing to collect metrics** and an offset actually being 0. If a node cannot be scraped, represent the value as **unknown/missing**, never fill in 0.

### Sampling Tip

Suppose you read:

```text
t0: primary offset 1,000,000; replica ACK offset 999,900
t1: primary offset 1,500,000; replica ACK offset 1,450,000
t2: primary offset 2,000,000; replica ACK offset 1,999,900
```

The gaps are **100**, **50,000**, and **100 bytes**. A large sample at `t1` alone is insufficient to conclude the replica is stuck long-term; by `t2` it caught up. Alerts should rely on trends and duration, not a single instantaneous measurement.

## 18. Docker Lab: Primary, Replica, and Offsets

Practice on **two separate Redis containers**, without using production Redis. The commands below are **instructions**, not outputs executed when authoring the lesson. An isolated Docker network lets containers resolve each other by name. Examples use Redis 7.4; pin image digests when exact reproducibility is required.

### Step A — Create Two Redis Nodes with Replication

On a host terminal with Docker:

```bash
docker pull redis:7.4
docker network create redis-repl-net-lab
docker run --name redis-repl-primary-lab --rm --network redis-repl-net-lab -d redis:7.4 redis-server --save "" --appendonly no
docker run --name redis-repl-replica-lab --rm --network redis-repl-net-lab -d redis:7.4 redis-server --replicaof redis-repl-primary-lab 6379 --replica-read-only yes --save "" --appendonly no
docker exec redis-repl-primary-lab redis-cli PING
docker exec redis-repl-replica-lab redis-cli PING
```

Neither container publishes Redis ports to the host. `--appendonly no --save ""` intentionally **disables persistence in this lab** to focus on replication; never copy this configuration into environments holding critical data. If networks/containers with the same names already exist, verify ownership before acting.

### Step B — Verify Role and Link

```bash
docker exec redis-repl-primary-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli INFO replication
docker exec redis-repl-primary-lab redis-cli ROLE
docker exec redis-repl-replica-lab redis-cli ROLE
```

Expected output after sync stabilizes:

- Primary has `role:master`, `connected_slaves` at least 1.
- Replica has `role:slave`, `master_host:redis-repl-primary-lab`, `master_link_status:up`, and `master_sync_in_progress:0`.
- Offsets have **no fixed value**: heartbeats, handshakes, and the replication stream can advance them.

Right after startup, the replica may still be syncing. Re-read `INFO replication` after state changes; do not assert "offset must equal 0/100" because values depend on timing.

### Step C — Write to Primary and Read on Replica

```bash
docker exec redis-repl-primary-lab redis-cli SET lab:repl:course:42 "Redis"
docker exec redis-repl-primary-lab redis-cli INCR lab:repl:views
docker exec redis-repl-primary-lab redis-cli HSET lab:repl:course:42:stats enrolled 7 completed 3
docker exec redis-repl-replica-lab redis-cli GET lab:repl:course:42
docker exec redis-repl-replica-lab redis-cli GET lab:repl:views
docker exec redis-repl-primary-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli INFO replication
```

Final expected outcome once the replica catches up: `GET ...course:42` returns `"Redis"`; `GET ...views` returns `"1"` and the Hash contains two fields. **An immediate GET may see old/nil values** if the stream has not arrived yet; if so, check link, offsets, and retry in a bounded manner.

### Step D — Measure Offset Gap and ACK Age

Read from primary:

```bash
docker exec redis-repl-primary-lab redis-cli INFO replication
```

Locate these fields:

```text
master_repl_offset:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
repl_backlog_size:...
repl_backlog_histlen:...
```

Calculate the approximate gap as `master_repl_offset - offset` from the `slave0` line. Only compare when sharing the same replication ID/role and online status. If `lag=0`, explain that it represents the age of the most recent ACK, **not 0 ms of data staleness**.

### Step E — Try WAIT on the Exact Same Connection

Open **a single interactive CLI session to the primary**—do not run individual commands via separate `docker exec ... redis-cli` processes because `WAIT` tracks prior writes on the same connection:

```bash
docker exec -it redis-repl-primary-lab redis-cli
```

Inside the open session:

```redis
SET lab:repl:wait-check "v1"
WAIT 1 2000
GET lab:repl:wait-check
```

When the replica is online and caught up, `WAIT` normally returns **1**; if the timeout expires before a replica meets the condition, it may return **0**. This command **does not** confirm AOF fsync (the lab has AOF disabled). Exit the CLI with `exit`.

### Step F — Observe Disconnect and Reconnect (Optional, LAB ONLY)

**Perform only on this lab's two containers and Docker network.** To observe catch-up mechanics, temporarily detach the replica from the lab network:

```bash
docker network disconnect redis-repl-net-lab redis-repl-replica-lab
docker exec redis-repl-primary-lab redis-cli SET lab:repl:course:42 "Redis updated while disconnected"
docker exec redis-repl-replica-lab redis-cli INFO replication
docker network connect redis-repl-net-lab redis-repl-replica-lab
```

While disconnected, the replica may report `master_link_status:down` (it may take until timeout to reflect fully). Writes to the primary can still succeed because the lab by default **does not configure** `min-replicas-to-write`. After reconnecting, the replica attempts to resync via PSYNC.

Verify:

```bash
docker exec redis-repl-primary-lab redis-cli INFO stats
docker exec redis-repl-primary-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli INFO replication
docker exec redis-repl-replica-lab redis-cli GET lab:repl:course:42
```

Desired final result once the replica catches up is `"Redis updated while disconnected"`. **Neither partial nor full sync is guaranteed unconditionally**: the outcome depends on link-down duration, backlog size, write traffic, and replication ID. To observe, inspect `sync_partial_ok`/`sync_full` and logs if needed in the lab environment.

### Step G — Clean Up Within Lab Scope

```bash
docker exec redis-repl-primary-lab redis-cli UNLINK lab:repl:course:42 lab:repl:views lab:repl:course:42:stats lab:repl:wait-check
docker stop redis-repl-replica-lab
docker stop redis-repl-primary-lab
docker network rm redis-repl-net-lab
```

`UNLINK` removes only the specified keys. Because both Redis containers run with `--rm` and no mounted volumes, lab data also disappears upon stopping. **Never use `FLUSHDB`/`FLUSHALL`**, and never remove networks/containers unless certain you created them.

## 19. Common Errors and Troubleshooting

| Symptom | Possible Cause | Inspection / Fix |
| --- | --- | --- |
| Replica has `role:slave` but no data | Full sync in progress, link down, or stream not yet applied | `master_sync_in_progress`, `master_link_status`, offset |
| Primary `connected_slaves:0` | No replica connected, wrong upstream/auth/network | `INFO replication` on both sides, Redis logs |
| `lag=0` yet GET returns stale value | Recent ACK but new stream not yet arrived, reading another replica, or stale client cache | Check offsets, target node, and business data |
| Offset gap continuously increases | Replica slow on CPU/network or write rate too high | Measure CPU, I/O, network, offsets across samples |
| `lag` rises, link down | Replica unable to ACK | Check link, timeouts, DNS/firewall, upstream |
| Repeated full syncs | Backlog too small, long link drops, replid history changed | `sync_full`, `sync_partial_err`, backlog |
| Partial resync fails | Needed bytes overwritten or incompatible replid | Offset, replid, `repl_backlog_first_byte_offset` |
| Negative offset difference in scripts | Non-simultaneous sampling or wrong lineage/field | Record timestamp/role/replid; never treat negative gap as success |
| Dashboard shows huge gap after failover | Comparing offsets across different histories | Reset metrics / compare under new replid |
| `WAIT 1` returns 0 | Replica didn't ACK in time / not online | Check connection and replica state |
| `WAIT 1` returns 1 yet failover still loses writes | WAIT does not guarantee fsync or consensus | Persistence, failover, and idempotency |
| Primary rejects writes with `NOREPLICAS` | `min-replicas` policy unmet | Check ACK age, link, availability requirements |
| Java client occasionally reads stale data | Load balancing to lagging replica | Enforce read routing and freshness bounds |
| Replica disconnected yet still serves data | `serve-stale-data` configuration permits it | Check `replica-serve-stale-data`, API contract |
| Offsets match yet data mismatches expectation | Wrong key, TTL, routing, app cache, or skewed read time | Check specific key, business timestamp/version |

### Pre-Production Checklist

1. Define **acceptable staleness levels** for each key type and API.
2. Observe **both primary and replica**, tagged with role, node, replid, and timestamp.
3. Distinguish **ACK age** (seconds) from **offset gap** (bytes).
4. Monitor link status, full syncs, partial syncs, reconnects, and backlog.
5. Size `repl-backlog-size` using write stream bytes/s, expected disconnect duration, and burst margin.
6. Never compare offsets across two primary generations without verifying replication ID.
7. When using `WAIT`, call it after writes **on the same connection** and check the actual replica count returned.
8. Do not mistake `WAIT` for `WAITAOF`, backup, or multi-node transactions.
9. Evaluate `min-replicas-to-write` against both RPO and availability needs.
10. Never use stale replicas to make inventory, payment, or authorization decisions.
11. Test Java clients across failover, Sentinel/Cluster redirects, and read-path changes.
12. Maintain backups/persistence/idempotency and a post-loss reconciliation runbook.

## 20. Self-Check Questions

1. Is Redis replication synchronous or asynchronous by default? What does `SET` returning `OK` say about replicas?
2. Does replication offset measure command count, key count, milliseconds, or byte position in the stream?
3. Why can comparing two equal offsets from two different replication IDs be meaningless?
4. In the primary's `INFO replication`, how does `slave0:...offset=...` differ from `master_repl_offset`?
5. Does `slave0:...lag=0` guarantee Java reads the latest write on the replica? Why or why not?
6. Is `master_last_io_seconds_ago` on a replica the same as offset gap?
7. When a replica reconnects, what conditions allow `PSYNC` to perform partial resync instead of full sync?
8. Does `repl_backlog_size` store a key/value snapshot or recent replication stream bytes?
9. With a 2 MiB/s replication stream and a 30-second interruption, does a 16 MiB backlog appear sufficient? Why is burst headroom needed?
10. What operational issues do `sync_full` and `sync_partial_ok` help detect?
11. Does `WAIT 1 2000` returning 1 guarantee the replica has fsynced or that the primary cannot lose data on failover?
12. Why does `WAIT` on connection B not automatically wait for a write just sent on connection A?
13. Does `min-replicas-to-write` make the primary completely synchronous with replicas? What is the availability risk?
14. When a replica reports `master_link_status:down`, can it still serve `GET`? On what setting does that depend?
15. Does Redis Cluster have a single cluster-wide replication offset? How should metrics be tagged per shard?
16. After failover, what must be checked before continuing to compare offsets?
17. If a course-registration API must decrement seat count accurately, should it rely on seat counts read from a replica?
18. In the lab, why must `SET` and `WAIT` be called inside **the same CLI session**?

**Key takeaway:** Redis replicas track progress via **replication ID and byte offset**. `master_repl_offset` is the primary stream position; replica/ACK offsets indicate replica-side progress. **Offset gap** is distance in bytes, whereas the **`lag`** field in the primary's replica list primarily reflects **ACK age in seconds** — not guaranteed data staleness time. `INFO replication` and `ROLE` reveal role, link, progress, and backlog; `INFO stats` tracks full/partial syncs. `PSYNC` can resume from the backlog if history and needed bytes still align; otherwise, full resync may be required. `WAIT` improves ACK observability without guaranteeing fsync or strong consistency. When designing Java systems, explicitly define **acceptable staleness**, read routing, and failover/backup/reconciliation plans.

### Official References

- [Redis replication — replica mechanics, PSYNC, and replication IDs](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [INFO — replication, stats, and persistence](https://redis.io/docs/latest/commands/info/).
- [ROLE — replication role and status](https://redis.io/docs/latest/commands/role/).
- [WAIT — waiting for replica acknowledgements](https://redis.io/docs/latest/commands/wait/).
- [WAITAOF — waiting for AOF sync when supported](https://redis.io/docs/latest/commands/waitaof/).
- [Redis Sentinel — failover orchestration](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis Cluster specification — shards, replicas, failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
