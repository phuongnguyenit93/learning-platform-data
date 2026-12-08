# Replication Lag, Prolonged Full Resyncs, and Insufficient Backlog

Typical Redis replication is asynchronous. The primary can continue accepting writes while a replica waits on the network, loads data, or applies prior changes. If the replication link is interrupted, the replica must resume from a valid position; when the necessary history is no longer available, the system must perform a full resynchronization.

Therefore, a slow replica, a slow full resync, and an insufficient backlog are related yet distinct issues. Enlarging the backlog keeps a longer resume window, yet does not make the network faster or make the replica apply commands faster. Raising timeouts also does not fix a replica that consistently processes slower than the primary produces changes.

This lesson uses Redis 7.2 as the baseline for field names and concepts. During diagnostics, record version, topology, node roles, persistence, buffer limits, and actual workload characteristics.

## 1. Distinguish the Three Phenomena

| Phenomenon | Meaning | Diagnostic question |
|---|---|---|
| Replication lag | Replica has not caught up with the primary's changes | Bottlenecked on network, command application, or ACK? |
| Prolonged full resync | Building, transferring, loading snapshot, and catching up takes too long | Which phase is slow? |
| Insufficient backlog | History needed for partial resync is no longer adequate or valid | Can offsets and replication ID still link up? |

A link being up does not prove the replica has caught up. A full resync also does not prove the backlog is always too small: mismatched replication IDs or unusable resume states can also trigger full resyncs.

Start with state and a timeline, rather than looking at a single lag figure.

## 2. The Replication Data Path

```text
Write or mutation commands on primary
    -> ordered replication stream
    -> buffers and network path to replica
    -> replica receives data
    -> replica applies changes
    -> progress ACK back to primary
```

Each segment can be the source of slowness. The replica may also serve reads, run persistence, or face its own CPU/memory limits.

Three progress points should be separated:

- How far the primary has generated the replication stream.
- How far the replica has received.
- How far the replica has applied and reported back per exposed fields.

An offset gap can include data in flight on the network, queued for processing, or unreflected by the latest ACK. Do not treat that entire gap as a data-staleness duration computable accurately by a naive division.

## 3. Collect Metrics from Both Primary and Replica

On both sides:

```redis
ROLE
INFO replication
INFO stats
INFO memory
INFO persistence
INFO clients
```

Fields commonly inspected:

| Group | Representative data |
|---|---|
| Role | Role, upstream, and count of connected replicas |
| Primary progress | `master_repl_offset`, replication ID |
| Replica progress | Received/applied offsets per version, current upstream |
| Link | `master_link_status`, time since last I/O or ACK |
| Synchronization | `master_sync_in_progress` and related phase info |
| Backlog | Active, size, first byte offset, and history length |
| Sync history | `sync_full`, `sync_partial_ok`, `sync_partial_err` |
| Resources | CPU, RSS, buffers, disk, persistence, and background jobs |

Counters in `INFO stats` are usually cumulative. Compute deltas within the incident window rather than seeing a large historical full-sync count from months ago and concluding a resync loop is happening now.

Record the exact primary/replica at observation time. After failover, an old endpoint may have swapped roles and the replication ID changed.

## 4. "A Few Seconds of Lag" Does Not Always Equal Data Staleness

On the primary, replica entries may include a `lag` field reflecting time since the last ACK. It is not a guaranteed end-to-end measurement for every key on the replica.

Similarly, a low `master_last_io_seconds_ago` indicates recent I/O or heartbeat, yet does not prove all queued changes have been applied.

Combine:

- Offset difference within the same replication stream.
- Whether the offset gap is widening or shrinking.
- Link state and sync phase.
- A controlled business marker or test marker with timestamp/sequence.
- Resources and read load on the replica.

If measuring data latency via a marker, establish when the primary received the marker, when the replica observed it, and clock skew. Within a single test coordinator, use a monotonic clock to measure wait duration instead of subtracting timestamps from unsynchronized machines.

Do not take a replica reading one marker to imply all changes after that marker are also present.

## 5. The Replication Backlog Is Byte-Based History

The backlog holds a sliding window of the replication stream so replicas can request resumption after disconnects. It is not a snapshot of all keys and is not measured by key count or command count.

Important fields on the primary include:

```text
repl_backlog_active
repl_backlog_size
repl_backlog_first_byte_offset
repl_backlog_histlen
```

Inspect related configuration with appropriate permissions:

```redis
CONFIG GET repl-backlog-size
CONFIG GET repl-backlog-ttl
```

The backlog follows a lifecycle governed by configuration and replica presence. If no replicas remain for a long enough period, history may be freed per policy. Do not check only configured size while ignoring whether the backlog is active and actually holds history.

Storage structures and replication buffers may share resources depending on implementation. When budgeting memory, understand your version's metrics rather than summing all counters as completely independent regions.

## 6. Conditions for Partial Resync to Succeed

The replica must supply a continuable replication stream position and identity. The primary must still hold the needed history and accept that replication ID/offset.

A simple example:

```text
Primary retains byte history from 750001 to 1000000
Replica has applied up to 800000
Replica needs to continue from after 800000
```

The missing range still falls inside the window, so partial resync can succeed if stream identity conditions also match.

If the replica only reached 700000, the needed segment starts before retained history. Raising the backlog after that segment was overwritten cannot recreate lost history; the current reconnect may still require a full resync.

Redis maintains current and historical replication IDs to support certain primary transitions. Do not assume every failover forces a full resync, nor assume close offsets alone suffice regardless of replication ID.

When `sync_partial_err` rises, inspect logs and ID/offset values to distinguish missing history from stream-lineage incompatibility.

## 7. Estimate Backlog from Actual Write Rate

A starting formula:

```text
required backlog
    ≈ replication stream generation rate during peak load window
       × outage duration to cover
       × safety factor for variance
```

Illustrative example:

```text
Observed replication rate: 4 MiB/second
Disconnect window to cover: 90 seconds
Illustrative safety margin: 1.5
Estimate: 4 × 90 × 1.5 = 540 MiB
```

This is not yet a final config decision. Verify physical memory, peak rates, detection/reconnect duration, and the replica's catch-up capacity.

Estimate rate from `master_repl_offset` deltas over time while observing the same replication stream. Do not compute across a restart or ID change without handling that boundary.

QPS alone is insufficient to size the backlog: one large-payload SET can generate more bytes than many small updates. The replication stream also carries protocol overhead and auxiliary changes; application payload size does not always equal exact replication byte count.

Daily averages can hide a heavy write burst lasting a few minutes. Size for the load window the system genuinely must withstand.

## 8. A Larger Backlog Does Not Fix a Continuously Slow Replica

Let:

```text
G = rate at which primary generates new changes
C = effective capacity at which replica receives and applies them
```

If `C < G` over an extended period, the gap widens. A larger backlog only delays when history overflows or another resource hits its limit.

If after an outage the replica can sustain `C > G`, catch-up time can be estimated as:

```text
catch-up time ≈ remaining deficit / (C - G)
```

Quantities must share units and be measured during appropriate phases. Command application also depends on data complexity, so identical byte counts can carry different CPU costs.

For example, deleting a massive structure generates few bytes on the wire yet demands substantial CPU work on the replica. Byte-based backlog sizing does not replace analyzing command application time.

## 9. Full Resync Consists of Multiple Phases

A conceptual model:

```mermaid
flowchart LR
    H[Handshake and sync decision] --> S[Prepare snapshot]
    S --> T[Transfer snapshot]
    T --> L[Replica loads data]
    L --> C[Apply buffered changes and catch up]
    C --> O[Replication operating steadily]
```

Depending on disk-backed vs. diskless sync and load settings, some activities may overlap or execute differently. Do not mechanically add durations without reading logs of the active path.

Prolonged full resyncs can stem from:

- Slow waiting or snapshot creation.
- Low snapshot transfer bandwidth.
- Slow disk writes/reads/loading on the replica.
- CPU/memory load prolonging the load phase.
- High volume of new changes generated during sync.
- Repeated interruptions restarting the process.

Diskless sync can reduce some disk dependencies on the sender per config, yet does not eliminate all storage or loading costs on the replica. Nor does it create extra network bandwidth.

## 10. Pinpoint the Slow Phase

### Snapshot on Primary

Check persistence state, background process logs, disk latency, fork duration, and copy-on-write. High write rates during snapshotting can raise memory consumption and resource contention.

A configured delay to batch replicas into one diskless sync wave can be intentional behavior. Distinguish that from a hung or stalled server.

### Snapshot Transfer

Compare bytes sent/received over time against NIC throughput and competing workloads. Multiple replicas running full sync concurrently can contend on the same source link.

### Data Loading on Replica

Inspect CPU, disk, memory, loading logs, and replica-reading applications. Finishing snapshot receipt does not mean the replica has finished applying all newly arrived changes.

### Post-Snapshot Catch-Up

Track whether the offset gap shrinks or grows. If it keeps growing after loading finishes, fix application capacity or mutation rate rather than waiting indefinitely.

A flat sync percentage must be interpreted by phase and genuinely supported metric fields; do not assume every pause means a network error.

## 11. Full Resync Loops and Exceeded Buffers

A loop can look like:

```text
replica disconnects
    -> partial resync rejected
    -> full resync
    -> new load/buffers grow during transfer or loading
    -> connection dropped or replica fails again
    -> next full resync
```

Causes can include output buffer limits, network drops, timeouts, OOM kills, wrong credentials/TLS on a new path, or insufficient resources during loading.

Inspect logs on both sides. If the primary proactively drops the connection because the replica's output buffer exceeded limits, enlarging the backlog misses the target.

Raising buffer limits is also not an unconditional fix: it retains more memory and can convert controlled disconnects into RAM pressure. Investigate why data is not draining from the buffer alongside total memory budgets.

Related settings like `client-output-buffer-limit`, `repl-timeout`, and replication parameters must be evaluated together per version. A longer timeout only helps when the system can still make progress within an acceptable budget.

## 12. Distinguish Slow Network from Slow Application

| Sign | Investigation direction |
|---|---|
| Few bytes received, congested NIC or WAN | Bandwidth, packet loss, proxies, and routes |
| Replica receives data yet application lags | CPU, command cost, memory, and I/O on replica |
| Delayed ACKs despite progress | Return path, ACK scheduling, and processing stalls |
| Lag rises as replica read traffic rises | Resource contention between serving reads and applying replication |
| Periodic disconnects | Infrastructure timeouts, buffer limits, or resource issues |
| Errors only after failover | Endpoints, replication ID, credentials/TLS, and topology |

Read traffic also consumes CPU, network, and buffers on the replica. Adding heavy queries to a replica to "offload the primary" can prevent the replica from keeping up.

A huge GET does not directly generate replication stream bytes, yet can contend for network and resources with replication. Look at total workload, not solely write rate.

## 13. Permissions, TLS, and Endpoints Can Also Break Resync

Replicas use appropriate identities and credentials to connect upstream. They do not default to matching Java application accounts.

Check:

- Correct upstream address reachable from the replica.
- Valid replication credentials with needed permissions.
- Proper replication TLS, CA, certificates, and hostnames per model.
- Compatible configuration on the new primary after failover.
- Proxies or firewalls not dropping connections on unexpected idle limits.

Do not grant full admin permissions just to bypass unclassified replication errors. Nor disable TLS verification to force handshakes through without identifying the trust root cause.

Authentication or handshake warnings in logs must be resolved before treating every reconnect as insufficient backlog.

## 14. Example Analysis of Insufficient Backlog

Suppose you observe:

```text
Backlog: 128 MiB
Replication rate during peak load window: 8 MiB/second
Replica disconnected for roughly 45 seconds
sync_partial_err and sync_full increment after reconnect
```

Simple estimated history window:

```text
128 / 8 = 16 seconds
```

A 45-second outage can generate around 360 MiB of changes, far exceeding retained history. If logs and replication ID/offset confirm missing history, this is solid evidence for partial resync failure.

One improvement is sizing the backlog for the window to cover with safety margin within RAM budgets. Still check further:

- Are there write spikes higher than 8 MiB/second?
- Why did the 45-second disconnect happen, and can that outage be shortened?
- After reconnecting, does the replica have enough capacity to catch up?
- Is the current full sync getting aborted by buffers or OOM?

Once history is lost, raising settings does not recreate old bytes. Complete a valid baseline before judging the benefit during the next outage.

## 15. Pick Mitigations by Evidence-Backed Cause

| Evidence-backed cause | Remediation direction |
|---|---|
| Backlog fails to cover outage window | Recalculate byte retention within RAM budget, shorten disconnects |
| Network lacks capacity | Improve links or reduce mutation bytes via data model |
| Replica lacks CPU/disk/memory | Add capacity or shed competing read load appropriately |
| Commands too expensive to apply | Bound payloads, big keys, and operation shapes |
| Too many simultaneous full syncs | Stagger sync waves and protect source resources |
| Replica buffer hits limit | Fix drain rate, evaluate limit within RAM budget |
| Timeout mismatches valid progress window | Tune with evidence while preserving failure detection |
| Wrong credentials/TLS/endpoint | Fix config and verify actual network paths |

Reducing write bytes might mean not resending an entire large JSON blob when one small field changes, if data models and consistency permit. However, such changes must preserve reader/writer contracts and avoid splitting business operations improperly.

Adding replicas increases copies and read/failover options, yet also adds replication load on the source. It does not fix a primary lacking bandwidth to feed existing replicas.

## 16. Consistency Impact on Java Applications

If the application reads from replicas, lag can cause:

- Failing to see data just written on the primary.
- Reading stale state and making wrong decisions.
- Populating caches with stale data.
- Reconciling falsely that an operation does not exist yet.

Identify which paths tolerate stale reads and which require stronger consistency mechanisms. Moving every GET to replicas just to reduce load can violate read-after-write invariants in certain workflows.

`WAIT` can wait for replication acknowledgments for prior writes on the same connection per command contract. It does not create durable transactions/strong consistency or guarantee every replica chosen on subsequent reads holds the expected data.

Settings requiring eligible replicas before accepting writes reduce certain risks at the cost of availability. Test write-rejection handling, retries, and application deadlines rather than enabling settings and assuming data cannot be lost.

When failover strikes during lag, recent writes may be absent on the new primary. Durable sources of truth, operation IDs, and idempotency on business side effects remain essential.

## 17. Runbook from Detection to Verification

1. Identify the replica, primary, and window of lag/resync.
2. Collect `INFO replication/stats` and logs from both sides.
3. Distinguish link down, active full sync, and link up yet falling behind.
4. Cross-check replication ID, offset, and backlog window when partial sync fails.
5. Pinpoint whether snapshot, transfer, loading, or catch-up is slow.
6. Inspect CPU, network, disk, memory, buffers, and competing read load.
7. Choose one change tied to evidence-backed causes.
8. Evaluate memory budgets and failure-detection delay before raising limits/timeouts.
9. Wait for a steady baseline, then verify across an appropriate load and reconnect window.

Do not reparent or promote a replica by guesswork just to escape a sync state. Topology mutations can break lineage needed for recovery and must follow an explicit procedure.

After intervention, confirm the offset gap stays controlled, unexpected full syncs stop repeating, server load remains within budget, and the application meets data-freshness requirements.

## 18. Verify with Bounded Scenarios

In an isolated test environment, you can construct:

- Brief disconnects inside the backlog window to verify partial resync.
- Outages exceeding the window or invalid IDs to verify expected full resync.
- Bounded write-rate bursts to measure replication bytes and catch-up duration.
- Competing replica read loads to observe impact on apply progress.
- Snapshot/load phases with data sizes near production requirements.
- Failover followed by the old node rejoining in its new role.

Every test needs a deadline, load cap, and cleanup. Use observable conditions instead of fixed sleeps to conclude a replica caught up.

When comparing datasets, pause a test workload at a clean boundary or use markers/sequences for checkpoints. Comparing two continuously mutating datasets without a boundary does not yield a consistent reconciliation.

Steady replication requires enough history to resume, enough resources to transfer and apply, and application policies aligned with its asynchronous nature. Separating those three turns backlog and timeouts into purposeful parameters instead of two knobs cranked up whenever a replica lags.