# Monitoring Quorum Status and Metadata Latency in KRaft

In Kafka using KRaft, cluster metadata is stored in a metadata log and replicated across controllers via the Raft protocol. The controller group forms a **controller quorum**; one controller serves as leader to coordinate metadata writes, while other voters replicate the log and participate in confirming committed records.

Monitoring KRaft requires answering three separate questions: does the quorum still have enough members to commit metadata, is the metadata log being replicated and committed in a timely manner, and are brokers receiving and applying metadata promptly? Client Metadata API request latency is yet another observation layer. Collapsing everything into a single "metadata latency" metric easily hides the true root cause.

## 1. How Does the KRaft Quorum Operate?

The controller quorum is the group of nodes configured as voters in Raft. The leader writes metadata changes to the metadata log, and voters replicate those records. A record is considered committed only once a majority of voters acknowledge it under Raft rules; the leader itself counts as one voter in that majority.

With `N` voters, the minimum votes needed for quorum is:

\[
\text{quorum} = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Voters | Minimum required | Voters that can be lost while retaining quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Hence, production clusters typically use three or five controller voters placed across appropriate machines and failure domains. Adding voters increases replication and management overhead; do not add controllers just to have extra copies without evaluating network latency, storage, and operational procedures.

Controllers may run in dedicated mode or combined broker/controller mode depending on cluster architecture. Regardless of deployment mode, quorum is calculated from **controller quorum voters**. Do not count regular brokers or observers toward majority votes. Some versions and configurations may also display observers; clearly distinguish observers from voters when evaluating fault tolerance.

When the leader appends metadata records, `HighWatermark` marks the committed boundary of the metadata log. Records beyond the high watermark may already be appended on some nodes but are not yet committed. When the quorum loses a reachable majority of voters, controllers cannot commit new metadata. Data plane operations using already-known metadata may continue for some time, but control plane operations such as creating topics, altering configs, or changing partitions can be disrupted.

## 2. State Layers to Observe

A monitoring setup should separate these layers to locate where slowdowns occur:

1. **Election status:** is there a valid leader, is the leader stable, and is the epoch incrementing repeatedly due to frequent elections?
2. **Voter health:** are enough voters active to form a majority, and is each follower continuing to fetch the metadata log?
3. **Replication and commit:** are follower log end offsets keeping up with the leader, does the high watermark advance on metadata writes, and is commit latency rising?
4. **Broker metadata application:** are brokers keeping up with committed metadata, and are there errors loading or applying metadata?
5. **Client serving path:** do Metadata API requests respond quickly, and are request queues or networks causing delays?

Conceptual diagram:

```mermaid
flowchart LR
    A[Controller leader] -->|Append metadata record| L[(Metadata log)]
    L -->|Raft replication| B[Controller voter 2]
    L -->|Raft replication| C[Controller voter 3]
    B --> D[Majority confirms]
    C --> D
    A --> D
    D --> E[High watermark advances]
    E --> F[Broker receives and applies metadata]
    F --> G[Metadata API serves client]
```

The diagram only illustrates key observation checkpoints. How metadata reaches brokers and how clients fetch metadata depend on Kafka version, node roles, and corresponding internal mechanisms.

## 3. Checking Quorum via Command-Line Tools

Kafka provides `kafka-metadata-quorum.sh` to inspect quorum status and metadata log replication progress. You can connect via an active broker:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1:9092 \
  --command-config admin.properties \
  describe --status
```

This command returns overall status. Common fields include:

| Field | Meaning |
|---|---|
| `ClusterId` | Kafka cluster identifier |
| `LeaderId` | Node ID of the current controller quorum leader |
| `LeaderEpoch` | Leader epoch, advancing across elections |
| `HighWatermark` | Committed metadata log offset |
| `MaxFollowerLag` | Maximum follower offset lag as reported by that version's tool |
| `MaxFollowerLagTimeMs` | Timing info related to follower lag; read alongside fetch/caught-up timestamps and version docs |
| `CurrentVoters` | List of nodes currently acting as voters |
| `CurrentObservers` | List of observers if used by the configuration/version |

To inspect per-replica details, run:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1:9092 \
  --command-config admin.properties \
  describe --replication
```

Output typically includes columns such as `NodeId`, `LogEndOffset`, `Lag`, `LastFetchTimestamp`, `LastCaughtUpTimestamp`, and `Status`. Column names or formatting can differ by Kafka release.

- `LogEndOffset` indicates the last log position on that replica.
- `Lag` shows the offset distance behind the leader as computed by the tool.
- `LastFetchTimestamp` indicates whether the follower is still communicating and fetching recently.
- `LastCaughtUpTimestamp` shows the last time the follower caught up with the leader as defined by the tool.
- `Status` identifies whether the node is leader or follower and related state.

If the environment requires authentication, pass the appropriate client config via `--command-config`. Bootstrap endpoints and direct controller connection flags can vary by Kafka version; check `kafka-metadata-quorum.sh --help` on the exact binary you run. Never base operational decisions solely on output formats from a different CLI version.

### Example Output Interpretation

Suppose a quorum has three voters with the leader at offset 18,420 and the two followers at 18,420 and 18,418 respectively. The first follower is caught up; the second follower is two offsets behind. If that follower continues fetching steadily and has a recent `LastCaughtUpTimestamp`, a tiny offset gap may simply be momentary replication lag. If lag grows continuously, fetch timestamps turn stale, or the node disconnects, investigate network, CPU, GC, and storage on that controller.

If two out of three voters become unreachable, the remaining leader lacks majority to commit new metadata. If `LeaderId` is invalid or changes repeatedly, inspect elections and inter-voter connectivity rather than focusing only on offset lag.

## 4. Key KRaft Metrics

Kafka exposes Raft metrics via JMX. Metrics typically appear under the object name:

```text
kafka.server:type=raft-metrics
```

Commonly useful metrics include:

| Metric | Interpretation |
|---|---|
| `current-state` | Current Raft role/state of the node, e.g., leader or follower |
| `current-leader` | Node ID of the leader recognized by this node |
| `current-epoch` | Current Raft epoch; increments on new epochs/elections |
| `high-watermark` | Committed metadata log progress |
| `log-end-offset` | End offset of the local metadata log |
| `log-start-offset` | Start offset still retained in the local log |
| `number-of-voters` | Number of voters perceived by this node |
| `number-of-observers` | Number of observers if any |
| `commit-latency-avg`, `commit-latency-max` | Time to commit metadata records across the quorum |
| `election-latency-avg`, `election-latency-max` | Time to complete leader election |
| `fetch-latency-avg`, `fetch-latency-max` | Latency of Raft fetch operations |
| `append-records-rate`, `fetch-records-rate` | Rate of appending and fetching records |
| `poll-idle-ratio-avg` | Fraction of time the poll thread is idle; interpret alongside load and other metrics |

Metric names displayed in JMX, Prometheus exporters, or observability platforms can be formatted differently (e.g., camel case in JMX attributes vs. normalized names in exporters). The exact list depends on Kafka version. Discover actual cluster metrics before building dashboards or alerts.

### Broker Metadata Application Metrics

A successful quorum commit does not guarantee every broker has applied the metadata immediately. Also monitor broker metadata metrics, typically exposed under:

```text
kafka.server:type=broker-metadata-metrics
```

Useful metrics include:

- `last-applied-record-offset` and `last-applied-record-timestamp`: offset and timestamp of the latest metadata record applied by the broker.
- `metadata-apply-latency-avg` and `metadata-apply-latency-max`: metadata application latency if provided by the version.
- `metadata-apply-error-count` and `metadata-load-error-count`: errors encountered when applying or loading metadata.

Compare each broker's applied offset with committed metadata progress, and watch error counts and timestamps. If a broker lags behind the quorum for an extended time, focus investigation on metadata propagation, broker load, and the apply path. Verify exact metric names on your deployed Kafka version.

### Metadata API Latency

Kafka clients can also experience delays when requesting metadata about topics, partitions, and leaders. This is request-serving latency, not Raft commit latency. Monitor `RequestMetrics` for the `Metadata` request, especially `TotalTimeMs` and queue/local/remote time breakdowns if exported.

If Raft commit latency and broker apply are normal yet Metadata API remains slow, inspect the broker handling requests, request queues, CPU, network, authentication, and load from other APIs. Conversely, fast Metadata API responses do not prove new metadata has been committed and applied uniformly across every node.

## 5. Distinguishing Metadata Latency Types

| Latency type | Start and end points | Key metrics/observations | Common issues |
|---|---|---|---|
| Raft commit latency | Leader appends metadata record until quorum commits it | `commit-latency-avg/max`, high watermark, replication status | Inter-controller network, slow follower, disk I/O, overloaded leader |
| Replication lag | Follower log compared to leader log | `Lag`, `LogEndOffset`, fetch/caught-up timestamps | Follower unable to fetch fast enough, network or stalled node |
| Broker metadata apply | Committed metadata until broker applies it | Applied offset/timestamp, apply latency, and error count | Overloaded broker, apply errors, GC, or metadata delivery path |
| Metadata API latency | Client sends Metadata request until broker responds | `RequestMetrics` for `Metadata` request, client latency | Request queue, network, broker load, or client retries |

Important notes when interpreting metrics:

- Offset lag is not time lag. Two offsets can represent very different amounts of work depending on record count and write rate.
- A stationary `HighWatermark` is not automatically an error. If no metadata changes occur, the log may have no new records to commit. Correlate with control plane activity and append rate.
- `LogEndOffset` greater than `HighWatermark` indicates uncommitted log entries; check whether voters are catching up.
- Low `commit-latency-avg` does not rule out a single lagging follower. Combine averages with max values, per-node lag, and timestamps.
- Broker apply latency can rise after the quorum has already committed. In that case, the bottleneck lies post-commit rather than in Raft itself.

## 6. Designing Dashboards and Alerts

Dashboards should have a row or panel per controller along with a quorum-wide overview. Useful chart groups include:

1. **Roles and elections:** current state, current leader, current epoch, and leader/epoch change counts over time.
2. **Quorum membership:** voter list, reachable voter count, voters needed for majority, and observers if any.
3. **Log progress:** high watermark, per-controller log end offset, and per-follower lag.
4. **Raft latency:** commit latency, fetch latency, election latency, and append/fetch rates.
5. **Broker application:** last applied record offset/timestamp, apply latency, and metadata load/apply errors.
6. **Metadata API:** request rate, total time, and queue/local/remote breakdown where available.
7. **Node resources:** CPU, heap, GC pauses, disk space, disk latency, network throughput, and packet loss.

Alerts should be tied to sustained conditions and service objectives:

| Alert | Suggested condition | Severity |
|---|---|---|
| No quorum | Reachable voters below `floor(N/2)+1` or no valid leader | Critical |
| Leader churn | Leader ID/epoch changing repeatedly within a short window | Critical or Warning depending on rate |
| Follower lagging | Lag or time since last caught-up exceeds threshold for multiple cycles | Warning; Critical if majority is threatened |
| High commit latency | p95/max or average exceeds SLO over a sustained period | Warning/Critical by impact |
| Metadata apply errors | Error count increasing or broker applied offset falling far behind high watermark | Warning/Critical by broker scope |
| Slow Metadata API | p95/p99 of Metadata requests exceeds target | Warning/Critical by client impact |

Do not copy fixed thresholds blindly from another cluster. Measure baselines under normal load, determine application tolerance, and set thresholds per SLO. For quorum alerts, count votes strictly from the active voter list; never infer quorum from running controller process counts or by adding observers.

## 7. Diagnostic Procedure When Quorum or Metadata Is Slow

### Step 1: Determine Scope of Impact

Check whether the issue affects only administrative/control plane actions, specific brokers, or clients accessing topics. Record start time, recent operations (topic creation, config updates, ACL changes, broker restarts), and related alerts. Separate client Metadata API errors from quorum commit failures.

### Step 2: Capture Status and Replication Snapshots

Run `describe --status` and `describe --replication` multiple times at short intervals. Record `LeaderId`, `LeaderEpoch`, `HighWatermark`, voter list, `LogEndOffset`, `Lag`, and fetch/caught-up timestamps. A single snapshot cannot show whether lag is growing, shrinking, or transiently fluctuating.

### Step 3: If There Is No Leader or Epoch Changes Repeatedly

- Verify which controller voters are running and whether reachable nodes form a majority.
- Check inter-controller connectivity: DNS, routing, firewalls, TLS/SASL, certificate expiration, and controller listeners.
- Inspect CPU saturation, JVM pauses/GC, disk latency, full disks, and I/O errors on controllers.
- Correlate election timestamps with restarts, network drops, or infrastructure changes.
- Verify quorum configuration/membership against static vs. dynamic mode and Kafka version.

If the quorum lacks majority, a single leader cannot commit metadata on its own. Restoring voter reachability is the priority. Never delete the metadata log or arbitrarily alter membership to force an election.

### Step 4: If a Follower Is Lagging

Compare the follower's `LogEndOffset`, `Lag`, `LastFetchTimestamp`, and `LastCaughtUpTimestamp` with the leader. If fetch timestamps are stale, inspect network, controller process, GC, and disk I/O on that node. If fetches are steady yet lag grows, inspect leader append rate and the follower's log read/write throughput. Confirm the quorum retains majority before performing any maintenance.

### Step 5: If Commit Latency Is High

Correlate `commit-latency-avg/max` with fetch latency, per-follower lag, and leader load. Check inter-voter network latency, storage flush/fsync times, CPU, GC, and volume of metadata changes. If one follower is slow but not needed for the current majority, commits can still succeed, though quorum redundancy is reduced.

### Step 6: If Brokers Apply Metadata Slowly

Compare brokers' applied offsets/timestamps with commit progress, and inspect `metadata-apply-error-count` and `metadata-load-error-count`. Check broker logs, CPU, GC, network, and metadata processing components. Determine whether slowdown affects a single broker or all brokers. A single slow broker can impact clients connected to it or operations depending on newly committed metadata.

### Step 7: If Metadata API Is Slow While Quorum Is Healthy

Inspect `Metadata` request metrics, queue time, local processing time, network, and the broker serving requests. Correlate with client-side latency and metadata refresh/retry counts. Do not modify the controller quorum simply to address a broker request queue or network bottleneck.

## 8. Scenario Interpretation Example

Suppose a cluster has three voters; the leader has `LogEndOffset=9200`, follower A is at 9200, and follower B is at 9160. The high watermark stands at 9198. Follower B has a `LastFetchTimestamp` from 30 seconds ago, while follower A is caught up.

The quorum can still commit because the leader and follower A form a two-out-of-three majority. However, follower B is noticeably behind; the cluster has only one redundant voter left before losing majority. Investigate node B and watch whether lag keeps climbing. Do not conclude that all metadata commits are failing just because one follower is slow.

If follower A also disconnects, the remaining leader holds only one vote and cannot commit new metadata. Once follower A recovers, it must catch up on the log and the quorum must restore majority before metadata changes can commit reliably again.

Meanwhile, if brokers report applied offsets well below the high watermark for a prolonged period, also inspect the metadata apply path. That indicates a post-commit delay, which can persist even after quorum replication returns to normal.

## 9. Safe Operational Practices

- Maintain an odd voter count suited to fault tolerance goals and place voters across independent failure domains.
- Provide controllers with stable CPU, RAM, networking, and storage; protect the metadata log as critical cluster state data.
- Monitor quorum and replication continuously—do not wait until topic creation or config changes fail before checking.
- During maintenance, operate on one controller at a time and confirm majority before and after each step.
- Modify membership strictly following procedures for your quorum mode and Kafka version. Static and dynamic quorums have different configuration/modification mechanisms.
- Never delete metadata log directories, edit offsets, or manually copy logs to resolve lag. Such actions can corrupt consensus state and prevent the cluster from starting.
- Capture snapshots of quorum status, replication, and metrics before and after infrastructure changes or upgrades.

## 10. Principles for Evaluating KRaft Health

A healthy quorum has a valid leader, an accurate voter list matching design, a reachable majority, no prolonged follower lag, and an advancing high watermark during metadata writes. Stable commit and election latencies are good signs, yet you must still verify brokers apply metadata and the Metadata API serves clients within target latency.

When diagnosing, always connect the checkpoints **append → replicate → commit → broker apply → client metadata response**. Viewing the pipeline end-to-end pinpoints whether latency arises in the Raft quorum, on brokers, or on the client path, enabling targeted remediation while preserving voter majority.
