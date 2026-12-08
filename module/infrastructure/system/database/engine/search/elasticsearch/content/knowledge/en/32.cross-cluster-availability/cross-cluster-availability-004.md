# Replication Lag, Region Failover, and Service Recovery Procedures

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for indexing, full-text search, and document analytics, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson belongs to the **Cross-Cluster Availability** chapter and focuses on measuring cross-cluster replication lag, failing applications over to a standby cluster during an outage, and returning the system to normal operation.

Cross-cluster replication (CCR) maintains a copy of an index on another cluster. When the primary cluster fails, the standby cluster can continue serving queries; after converting the follower into a regular index, applications can also write data there. However, CCR replicates asynchronously. Therefore, recovery design must clearly define acceptable data loss, allowable recovery time, how to prevent two clusters from writing simultaneously, and how to resynchronize after failover.

## 1. Leader and follower model

CCR operates at the index level while replicating shard by shard. An index on the source cluster is the **leader index**; the corresponding index on the target cluster is the **follower index**. Each follower shard reads operation history from its corresponding leader shard and writes those operations into its own shard.

~~~mermaid
flowchart LR
    subgraph A["Cluster A - Primary site"]
      APP["Application writing data"]
      L["Leader index<br/>orders"]
      APP --> L
    end
    subgraph B["Cluster B - Standby site"]
      F["Follower index<br/>orders-dr"]
      READ["Standby query application"]
      F --> READ
    end
    L -->|"CCR: read operation history"| F
~~~

In the unidirectional model:

- Applications write to the leader index.
- The follower index is read-only while following the leader; any direct write to the follower is rejected.
- Document create, update, and delete operations on the leader are replicated to the follower.
- Each follower shard follows its corresponding leader shard. Therefore, the follower's primary shard count must match the leader.
- The follower can serve search queries on a cluster closer to users or act as a standby copy.

When creating a follower, Elasticsearch performs remote recovery to build initial shard state from the leader. Once initialized, the follower continues pulling new operations. Initial remote recovery can transfer large volumes of data across the network; plan bandwidth and resources for the bootstrap phase.

### 1.1. CCR is asynchronous replication

The leader can acknowledge a write to the application before the follower receives that operation. The follower continuously reads new operations from the leader, writes them into a buffer, and sends bulk writes to the target shard. When the follower's write buffer hits its limit, the follower pauses reading until the buffer drains. This mechanism creates internal backpressure so the follower does not pull data faster than it can write.

This means the follower stays close to the leader, though not necessarily identical at every instant. If the leader experiences a write burst, the follower may fall behind temporarily and catch up once the write rate subsides.

## 2. Understanding replication lag

Replication lag is the gap between operation progress acknowledged on the leader and progress applied by the follower. Lag can be viewed in terms of missing operations or data time.

Two common concepts:

- **Operation lag:** number of sequence operations the follower has not yet applied compared to the corresponding checkpoint on the leader.
- **Time lag:** elapsed time from when data is written at the source until that data becomes readable on the follower.

Elasticsearch provides checkpoints and CCR task statistics to measure progress per shard. Converting operation lag into time lag requires additional information about ingest rates or business timestamps; you cannot treat the count of pending operations directly as seconds behind.

### 2.1. Global checkpoints and sequence numbers

Each shard tracks operation sequence numbers. The global checkpoint represents the progress safely acknowledged across shard copies. CCR stats expose key fields:

| Field | Meaning |
|---|---|
| `leader_global_checkpoint` | Global checkpoint on the leader known to the follower task |
| `follower_global_checkpoint` | Current global checkpoint on the follower |
| `leader_max_seq_no` | Highest sequence number on the leader known to the follower task |
| `follower_max_seq_no` | Highest current sequence number on the follower |
| `last_requested_seq_no` | Starting sequence number of the latest operation batch requested by the follower |
| `total_global_checkpoint_lag` | Total checkpoint gap aggregated at the follower index level |

The checkpoint gap between leader and follower indicates how many operations the follower lags behind. Compare checkpoints for the same shard at the same observation time. Do not substitute `leader_max_seq_no` for `leader_global_checkpoint` in checkpoint comparisons.

Illustrative single-shard example:

~~~text
leader_global_checkpoint   = 120000
follower_global_checkpoint = 119700
checkpoint gap             = 300 operations
~~~

In this example, the follower lags behind by roughly 300 checkpoint-acknowledged operations. This number does not mean the follower is 300 seconds behind. If the system writes 30 operations/second, 300 operations correspond to roughly 10 seconds at that average rate; if write rates fluctuate, that conversion changes too.

### 2.2. Measuring lag per shard

Index-level lag can mask a single lagging shard. A follower has multiple shards; most shards may keep up while one shard hits network errors, write queuing, or hot data. Inspect per-shard metrics to pinpoint bottlenecks.

Additional useful fields:

- `operations_read`, `bytes_read`: operations and bytes read by the follower from the leader.
- `operations_written`, `bytes_written`: operations and bytes written by the follower.
- `failed_read_requests`, `failed_write_requests`: failed read/write request counts.
- `read_exceptions`: exceptions encountered while reading from the leader.
- `fatal_exception`: critical error preventing the following task from continuing automatically.
- `outstanding_read_requests`, `outstanding_write_requests`: pending request counts.
- `write_buffer_operation_count`, `write_buffer_size_in_bytes`: data queued in the write buffer.
- `time_since_last_read_millis`: time elapsed since the last read.

A low `time_since_last_read_millis` does not automatically prove the follower is keeping up. When no new data exists, the follower can still issue long-polling reads without receiving new operations. Combine checkpoint gap, leader write activity, read/write errors, and task status.

## 3. RPO, RTO, and recovery objectives

Before configuring CCR for disaster recovery, define two objectives:

- **RPO (Recovery Point Objective):** maximum amount of data acceptable to lose when switching to the standby cluster. RPO is typically expressed in time, such as tolerating at most 30 seconds of data loss.
- **RTO (Recovery Time Objective):** maximum time from service disruption until applications operate normally on the standby cluster.

For example, a system sets a 30-second RPO and a 10-minute RTO. This means the organization accepts recovering to a point within 30 seconds before the failure and expects service restoration within 10 minutes. These are operational targets verified through drills; CCR does not guarantee these numbers automatically.

### 3.1. Relating CCR lag to RPO

CCR is asynchronous replication. If the leader fails right after acknowledging a write batch, some operations may not have reached the follower yet. Therefore:

- When lag is near zero and the follower has applied up to the desired checkpoint, replication-induced data loss risk is lower.
- As lag grows, the window of data at risk during follower promotion also grows.
- If the primary cluster becomes completely unreachable, the last metrics recorded on dashboards prior to the outage may be the only basis for estimating the recovery point.
- If applications use Kafka, a message broker, a transactional outbox, or business logs, you can reconcile offsets/event IDs to identify and replay missing data after failover.

You cannot guarantee an RPO of zero using CCR alone. If zero loss of application-acknowledged writes is required, add durable source buffering or a synchronous protocol aligned with business requirements.

### 3.2. Relating failover to RTO

Recovery time typically comprises several parts:

\[
RTO = T_{\text{detect}} + T_{\text{decide}} + T_{\text{promote}} + T_{\text{route}} + T_{\text{validate}}
\]

Where:

- `T_detect`: time to detect the outage and confirm blast radius.
- `T_decide`: time to decide whether to fail over or wait for primary cluster recovery.
- `T_promote`: time to convert the follower into a writable index.
- `T_route`: time to switch endpoints, producers, and search traffic to the standby cluster.
- `T_validate`: time to verify applications, data, and business workflows.

Automation can shorten detection and routing times, but promotion must still ensure the old cluster is fenced. A fast failover that leaves both clusters accepting writes creates diverged data that is hard to merge.

## 4. Monitoring CCR in operations

### 4.1. Viewing cluster-wide statistics

The following API returns cluster CCR statistics, including auto-follow and follower index status:

~~~http
GET /_ccr/stats
~~~

Example partial response:

~~~json
{
  "follow_stats": {
    "indices": [
      {
        "index": "orders-dr",
        "total_global_checkpoint_lag": 300,
        "shards": [
          {
            "remote_cluster": "primary",
            "leader_index": "orders",
            "follower_index": "orders-dr",
            "shard_id": 0,
            "leader_global_checkpoint": 120000,
            "follower_global_checkpoint": 119700,
            "operations_read": 50000,
            "operations_written": 49700,
            "failed_read_requests": 0,
            "failed_write_requests": 0,
            "read_exceptions": []
          }
        ]
      }
    ]
  }
}
~~~

The JSON figures above are illustrative examples, not measurements from a live cluster. Real responses may contain additional fields and more shards.

### 4.2. Viewing statistics for a single follower index

~~~http
GET /orders-dr/_ccr/stats
GET /orders-dr/_ccr/info
~~~

Stats show per-shard progress and replication errors. Info shows follower details and tracking configuration, such as the remote cluster and leader index.

### 4.3. Combining with broader monitoring

A CCR dashboard should include these metric groups:

| Group | Metrics | Questions to answer |
|---|---|---|
| Progress | Per-shard checkpoint gap | How many operations is the follower missing? |
| Lag | Operation lag and estimated time lag | Does it breach the RPO threshold? |
| Errors | Read exceptions, fatal exception, failed requests | Is the task running or paused? |
| Buffer | Write buffer size and operation count | Is the follower writing slower than it reads? |
| Leader | CPU, disk I/O, indexing rate, retention leases | Is the leader keeping enough history for the follower to catch up? |
| Network | Latency, throughput, packet loss, connection resets | Is the cross-cluster link stable? |
| Follower | CPU, disk, write queue, recovery | Does the target cluster have enough processing capacity? |
| Auto-follow | Successful/failed index creation counts and recent errors | Are new indices followed automatically? |

In Stack Monitoring, the CCR section displays follower indices, leader indices, read warnings, and sync lag by operations. Whether using dashboards or APIs, retain metric history to see how long lag grows and how quickly it drains once load drops.

### 4.4. Setting threshold alerts

Do not alert only after the follower has stopped completely. Configure multi-tier alerts:

- **Warning:** checkpoint gap grows continuously over multiple intervals or time lag exceeds warning thresholds.
- **Critical:** time lag exceeds RPO or operation lag exceeds thresholds converted from ingest rate; also monitor recurring read exceptions and rising failed write requests.
- **Incident:** a `fatal_exception` occurs, the follower transitions to paused, or it can no longer catch up before leader history is pruned.

Specific thresholds must reflect ingest rates, RPO, index sizes, and cluster capacity. For low-volume indices, even small operation lag can be notable; for high-ingest streams, look closely at elapsed time and lag-to-write-rate ratio.

## 5. Causes of follower lag

### 5.1. Cross-cluster networking

High network latency makes every read round trip from the leader take longer. Disconnects or firewall connection drops trigger read errors. CCR maintains long-running read requests to keep connections active, yet flaky networks can still force retries or pauses.

Check:

- RTT and packet loss between the two clusters.
- Actual bandwidth versus ingest rate.
- Firewalls, NAT, proxies, and load balancer timeouts.
- DNS and remote cluster connection health.
- Open connection counts and TLS/authentication errors.

### 5.2. Follower resource constraints

The follower receives operations but falls behind on writes when CPU, disk I/O, heap, or write queues saturate. Growing write buffers signal a need to inspect target cluster capacity.

You may need to scale node capacity, disk throughput, or shard distribution. Do not simply increase CCR read concurrency when the follower cannot write the data it already receives.

### 5.3. Ingest spikes on the leader

When write rates jump sharply, the follower can accumulate lag. Compare ingest rates, `operations_read`, `operations_written`, and checkpoint gaps over time. If the new write rate exceeds the follower's sustainable throughput, lag will keep growing even without task errors.

### 5.4. Retention leases and soft deletes

CCR relies on the leader shard's operation history. Elasticsearch uses soft deletes and retention leases to retain operations unread by the follower. The `index.soft_deletes.retention_lease.period` setting defines how long a lease persists before expiring; the currently documented default is typically 12 hours, though you should verify your actual version and settings.

If a follower stays offline too long, the lease expires and needed history gets merged/pruned away on the leader, preventing the follower from resuming from its old position. When history is incomplete, recreate the follower so remote recovery copies current shard state from the leader. Never treat retention leases as backups or guarantees to retain every operation indefinitely.

### 5.5. Non-retryable errors

Some transient network errors are retried by CCR. Other errors pause the following task and require operator intervention before resuming. Inspect `fatal_exception`, `read_exceptions`, and logs rather than looking solely at index status.

## 6. Building a standby cluster

### 6.1. Preparation before creating followers

A DR design must verify:

1. Leader and follower clusters reside in independent failure domains.
2. Remote cluster connection and CCR privileges are configured.
3. Elasticsearch versions on both clusters are compatible under the applicable version matrix.
4. The follower cluster has sufficient disk, CPU, memory, and shard capacity.
5. Mappings, shard counts, and initial data are verified prior to production use.
6. Configurations outside CCR scope are deployed separately on the standby cluster.
7. Applications have a mechanism to switch read and write endpoints during emergencies.

In unidirectional CCR, the local cluster hosting the follower must run a version compatible with the remote cluster hosting the leader. Compatibility rules can change across major versions; verify the current compatibility matrix before upgrading or creating followers.

CCR availability also depends on deployment type and subscription. Elastic documentation currently notes that CCR is unavailable on Elasticsearch Serverless; confirm your deployment model before building runbooks around CCR.

### 6.2. Creating a follower index manually

Assume the standby cluster already has a remote cluster named `primary`, and the leader index is `orders`:

~~~http
PUT /orders-dr/_ccr/follow
{
  "remote_cluster": "primary",
  "leader_index": "orders"
}
~~~

After creation, inspect info and status:

~~~http
GET /orders-dr/_ccr/info
GET /orders-dr/_ccr/stats
GET /_cluster/health
~~~

The follower is not fully ready to serve until initial remote recovery finishes. Monitor recovery, shard status, and lag before treating the standby cluster as ready.

### 6.3. Automatically following new indices

For time-series indices that roll over periodically, an auto-follow pattern creates a new follower whenever an index on the remote cluster matches the pattern.

Example:

~~~http
PUT /_ccr/auto_follow/logs-pattern
{
  "remote_cluster": "primary",
  "leader_index_patterns": [
    "logs-app-*"
  ],
  "follow_index_pattern": "{{leader_index}}-dr"
}
~~~

Auto-follow patterns apply only to indices created after the pattern is configured; pre-existing indices are not automatically followed merely because their names match. Patterns only match open indices with started primary shards. Indices with read/write blocks or ineligible for CCR may not be auto-followed.

Check auto-follow status:

~~~http
GET /_ccr/auto_follow
GET /_ccr/stats
~~~

If an existing older index must be replicated, create the follower manually or run an appropriate backfill procedure.

## 7. Unidirectional failover procedure

Assume:

- Cluster A is the primary cluster holding leader index `orders`.
- Cluster B is the standby cluster holding follower index `orders-dr`.
- Applications currently read from and write to cluster A.

When A fails, B must be promoted to a writable cluster. In unidirectional CCR, there is no instant role-swap operation that turns a follower into a leader while still following. You must stop the following task, close the index, unfollow, and reopen the index.

### 7.1. Confirming the outage and fencing the old cluster

Before promoting:

1. Confirm cluster A is genuinely unable to continue serving or has been isolated per incident procedures.
2. Stop or block producers sending data to A.
3. If A remains reachable, apply write fencing so no new requests write to the old leader.
4. Remove old endpoints from load balancers, DNS/service discovery, or application routing layers.
5. Record the last observed checkpoint/lag and estimate potentially unreplicated data.

Fencing is crucial during network partitions. If part of an application can still reach A while another part switches to B, both sides can accept writes and create two divergent data histories. Never promote B solely because a health check from one machine failed to reach A.

### 7.2. Promoting the follower index

On cluster B, execute in order:

~~~http
POST /orders-dr/_ccr/pause_follow
POST /orders-dr/_close
POST /orders-dr/_ccr/unfollow
POST /orders-dr/_open
~~~

Meaning of each step:

1. `pause_follow` stops the follower from pulling new operations from the leader.
2. `_close` closes the follower index in preparation for conversion.
3. `_ccr/unfollow` removes CCR metadata and settings, converting the follower into a regular index.
4. `_open` opens the index to accept queries and writes.

The unfollow operation is irreversible for that index. Once converted into a regular index, that existing index cannot be reused to resume following the old leader. Verify the right index, final checkpoint, and data plan before running it.

### 7.3. Switching application traffic

Once the index is open:

- Switch read/search endpoints to cluster B.
- Switch producers, Logstash, Beats, Elastic Agent, or write applications to B.
- Update aliases or write indices if the workload uses aliases. A write-index alias on the follower is not maintained as an active write index during replication because followers reject writes.
- For data streams, use the corresponding data stream promotion procedure rather than assuming a regular index unfollow handles all data stream metadata.
- Verify permissions, templates, ingest pipelines, and application configurations on B.

Run a controlled write operation and a read query. Confirm the newly written document appears in the right index, ingest flows continue, and no write traffic reaches A.

~~~mermaid
flowchart TD
    A["Detect cluster A outage"] --> B["Confirm scope and RPO"]
    B --> C["Fence cluster A and stop producers"]
    C --> D["Pause follower on B"]
    D --> E["Close follower index"]
    E --> F["Unfollow index"]
    F --> G["Open index on B"]
    G --> H["Switch read/write traffic to B"]
    H --> I["Verify data and service"]
~~~

## 8. Failback procedure

Failback returns the system to the original site after cluster A recovers. While A was down, B became the active write destination. Therefore, B must remain the authoritative data source throughout the reverse-synchronization phase.

### 8.1. Recovering cluster A

When A comes back online:

1. Keep A isolated from receiving application writes.
2. Verify cluster B holds the latest data and applications are still writing to B.
3. Inspect old indices on A and back them up if needed for investigation or reconciliation.
4. Prepare a remote cluster connection from A to B.
5. Identify which index on B will act as leader during failback.

Do not allow A to accept writes automatically just because nodes started cleanly. Old data on A does not automatically include operations that occurred on B.

### 8.2. Creating a new follower on A

CCR does not support converting an existing regular index into a follower index. Therefore, the old index on A must be handled before creating a new follower. Only delete old data after verifying B holds the latest dataset and deciding how to archive the old copy.

For example, after configuring a remote cluster named `recovery` on A, create the follower:

~~~http
DELETE /orders

PUT /orders/_ccr/follow
{
  "remote_cluster": "recovery",
  "leader_index": "orders-dr"
}
~~~

The DELETE command here illustrates the prerequisite to recreate the follower index under the same name. This destroys old index data on A. In real operations, snapshot or rename/archive old data before deleting, and do so only after B is confirmed as the authoritative source.

Monitor remote recovery and checkpoint lag until A is sufficiently synced. If the follower cannot recover history due to expired retention leases or pruned soft-delete history, execute the procedure to recreate the follower from leader B.

### 8.3. Switching traffic back to A

Once A catches up with B, plan the cutback:

1. Announce the maintenance window or cutover mode for applications.
2. Pause new ingest to B or hold producers in a durable queue.
3. Wait for the follower on A to reach the target checkpoint and confirm lag is within threshold.
4. Pause the follower on A, close the index, unfollow, and open the index so A becomes a regular index.
5. Verify aliases/write indices, data streams, templates, and permissions.
6. Switch read/write routing back to A.
7. Drain queued producer data and verify application operation.
8. To restore the original unidirectional DR setup, recreate the follower on B pointing to the new leader on A.

Never cut back based solely on cluster health status. Check checkpoints, ingest metrics, and several recent business records.

## 9. Maintaining the DR model after failback

After A becomes the new leader, B must be re-prepared as a follower if the target architecture is A → B. B's index was previously unfollowed and accepted writes during failover; it cannot return to follower status by calling resume.

Re-establishment steps:

1. Keep B from receiving application writes.
2. Archive or delete the old regular index on B after confirming A is the primary source.
3. Configure the remote cluster from B to A.
4. Create a new follower index on B pointing to the leader index on A.
5. Wait for remote recovery to complete and track checkpoint lag.
6. Re-verify auto-follow patterns, monitoring, permissions, and alerts.

If B holds data written only during failover that did not make it back to A, reconcile or replay that data before deleting B's index. Never discard data generated while the two sites swapped roles.

## 10. Bidirectional models and architectural choices

CCR can also be configured in a bidirectional model where each cluster holds both leader and follower indices. This can support certain index-only workloads or data streams specifically designed for automated region switching.

However, bidirectional CCR does not turn an index into a general-purpose multi-master database for arbitrary updates. Index naming, exclusion patterns, and replication directions must be designed to avoid replication loops. Elastic documentation notes that bidirectional setups work best for workloads where documents are indexed immutably; updates and deletes must follow model constraints and be executed on the respective leader.

| Model | Behavior | Suitable when |
|---|---|---|
| Unidirectional | A writes, B reads; failover requires promote and routing switch | Applications can execute controlled failover workflows |
| Unidirectional, multi-follower | One leader replicates to multiple read-only sites | Multiple DR copies or regional read locality needed |
| Chained replication | B pulls from A, then C pulls from B | Multi-region distribution needed and cumulative lag is evaluated |
| Bidirectional with disjoint patterns | Each cluster holds leader/follower for distinct datasets | Index-only workloads or data streams with strict loop-prevention rules |

For straightforward DR requirements, the unidirectional model is usually easier to reason about and control. Bidirectional models can reduce region-switch steps for certain workloads, but require dedicated design and drills.

## 11. Data not automatically replicated by CCR

CCR focuses on user-created indices. Many cluster-level configurations are not automatically replicated:

- System indices and security state such as users, roles, role mappings, and API keys.
- Index templates and component templates.
- ILM and SLM policies.
- Machine learning jobs.
- Cluster settings.
- Snapshot repository settings.
- Searchable snapshots as a full data copy.

These components must be managed via deployment configuration, automation, or separate snapshot/restore designs. Security configurations must be established independently on each cluster. If the standby cluster lacks users, roles, API keys, or access privileges, indices may be replicated yet applications still fail.

CCR replicates document deletions but does not propagate index deletions. Deleting a leader index does not automatically delete the corresponding follower index. Consequently, retention and lifecycle on the two clusters must be managed independently; never assume deleting an index at the primary site frees storage at the DR site.

Snapshots remain essential. CCR shortens the time to keep a copy on another cluster, whereas snapshots provide historical recovery points and protection against logic bugs or unintended deletions replicated over CCR. The two mechanisms complement each other.

## 12. Handling paused or lagging-out followers

### 12.1. Follower paused due to error

If a following task pauses due to a non-retryable error:

1. Inspect `GET /{index}/_ccr/stats` and `GET /{index}/_ccr/info`.
2. Read `fatal_exception`, `read_exceptions`, and follower logs.
3. Check remote cluster connectivity, CCR privileges, mappings/settings, networking, and resources.
4. Fix the root cause before resuming.
5. Call resume follower and monitor lag until stable.

~~~http
POST /orders-dr/_ccr/resume_follow
~~~

Resume merely restarts the following task. It does not repair data or resolve a lingering mapping/permission error.

### 12.2. Follower lost operation history

If the follower lags too long and the leader no longer retains sufficient soft-delete history, CCR cannot resume from the old sequence number. In this case, recreate the follower so remote recovery fetches current shard state from the leader.

General procedure:

1. Confirm the leader index remains complete and authoritative.
2. Evaluate whether the old follower must be retained for investigation or reconciliation.
3. Pause and unfollow the follower via API.
4. Close and delete the old follower once deletion is confirmed acceptable.
5. Create a new follower pointing to the current leader.
6. Monitor remote recovery and verify data after initialization.

Recreating a follower destroys existing index data on the follower cluster. Never run this procedure on the sole index still holding unreconciled documents.

## 13. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Checkpoint lag grows continuously | Ingest outpaces follower processing speed | Compare operations read/written, buffers, CPU, disk, and network; scale follower or throttle ingest |
| Follower misses new indices | Auto-follow pattern created after index or pattern mismatch | Check pattern and auto-follow status; manually follow existing indices |
| Recurring read exceptions | Remote cluster, network, permission, or TLS problem | Check remote connection, credentials, firewalls, and both clusters' logs |
| Fatal exception, follower paused | Non-retryable error | Read exception, fix root cause, then resume or recreate if history was lost |
| Follower rejects writes | Follower is still following leader | Write only after pause, close, unfollow, and open succeed |
| Unfollow API fails | Follower not paused or not closed | Verify pause → close → unfollow order |
| Failback cannot create follower | Old index on recovered cluster is still a regular index | Back up/reconcile old data, clean up old index, then create new follower |
| Follower lacks users/roles or templates | Cluster metadata is outside CCR scope | Deploy cluster config separately or restore from appropriate snapshots |
| Follower cannot catch up after long outage | Retention lease expired and operation history was pruned | Recreate follower from leader after confirming source data |
| Clusters have divergent data after failover | Both received writes or unreplicated operations exist | Fence old cluster, establish authoritative source, and reconcile from event logs |

## 14. Sample failover runbook

Runbooks should be stored alongside on-call procedures and tested regularly. The example below uses cluster A as primary and cluster B as DR.

### Before an incident

- [ ] Confirm CCR is running for all indices requiring recovery.
- [ ] Monitor checkpoint lag and set alerts aligned with RPO.
- [ ] Verify auto-follow patterns for new indices/data streams.
- [ ] Deploy templates, pipelines, ILM, users, roles, and API keys separately on B.
- [ ] Verify storage capacity and load handling capability on B.
- [ ] Prepare fencing mechanisms and application endpoint switching.
- [ ] Maintain snapshots and verify restore capability.
- [ ] Rehearse failover and failback on schedule.

### When an incident occurs

1. Record timestamp, scope, and status of both clusters.
2. Check whether cluster A still accepts writes over any network path.
3. Fence A and stop producers targeting A.
4. Record final lag, estimated RPO, and data requiring reconciliation.
5. Promote follower on B in order: pause, close, unfollow, open.
6. Switch search and ingest traffic to B.
7. Verify permissions, aliases/write indices, pipelines, templates, and data streams.
8. Run business verification checks, re-enable producers, and monitor errors.
9. Record actual recovery time to compare against RTO.

### Once service stabilizes

- [ ] Keep B as the authoritative data source.
- [ ] Keep A blocked from writes during recovery.
- [ ] Plan data synchronization from B back to A.
- [ ] Reconcile events/offsets if actual RPO exceeded 0.
- [ ] Create a new follower on A from B when ready.
- [ ] Switch traffic back only after the follower reaches target checkpoints.
- [ ] Re-establish the DR model and verify alerts.
- [ ] Write a post-incident review and update the runbook.

## 15. Lab exercise: simulating lag and failover

### Objective

Set up a leader index and follower index, observe checkpoint lag, simulate replication interruption, then promote the follower and verify writability.

### Prerequisites

- Two Elasticsearch clusters with a remote cluster connection.
- A leader index named `orders`.
- A follower index named `orders-dr`.
- An account with CCR and index management privileges.
- A test ingest source capable of replaying data.

### Steps

1. Create the leader index and write a set of test documents with deterministic IDs.
2. Create the follower index on cluster B using the CCR API.
3. Wait for remote recovery to complete and verify document counts and shard health.
4. Write additional documents to the leader and poll stats periodically.
5. Record `leader_global_checkpoint`, `follower_global_checkpoint`, operations read/written, and read exceptions.
6. Pause the follower using the pause-follow API in the lab.
7. Continue writing documents to the leader to build a checkpoint gap.
8. Resume the follower and observe lag shrinking as the follower catches up.
9. In a separate test run, pause, close, unfollow, and open the follower.
10. Attempt writing a document to the promoted index and verify success.
11. Redirect the test client to cluster B.
12. Measure step durations to estimate the runbook's RTO.

### Verification examples

~~~http
GET /orders-dr/_ccr/stats

POST /orders-dr/_ccr/pause_follow

GET /orders-dr/_ccr/stats

POST /orders-dr/_ccr/resume_follow

GET /orders-dr/_ccr/stats
~~~

Upon completing the lab, the follower must catch up to the leader before moving to promotion. After unfollowing and opening, the index must accept new writes. CCR cannot be resumed on an unfollowed index; to resync, a new follower index must be created pointing to the authoritative leader.

## 16. Readiness assessment checklist

- [ ] RPO and RTO are defined, assigned an owner, and rehearsed.
- [ ] CCR is active for all indices needing protection.
- [ ] Lag is monitored per shard with alerting.
- [ ] Retention leases and follower recreation requirements are clearly understood.
- [ ] Standby cluster has sufficient read and write capacity post-failover.
- [ ] Metadata outside CCR scope is deployed separately.
- [ ] Mechanisms exist to fence the old cluster.
- [ ] Follower promotion runbook has been tested.
- [ ] Applications can switch read and write endpoints.
- [ ] Aliases, data streams, and write indices are covered in the plan.
- [ ] Failback and data reconciliation procedures exist.
- [ ] Snapshots are maintained independently of CCR.

## 17. References

- [Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication) — CCR mechanisms, limitations, followers, and multi-cluster architecture.
- [Inspect replication statistics](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/inspect-replication-statistics) — monitoring checkpoints, operation lag, and replication errors.
- [Manage cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/manage-cross-cluster-replication) — pausing, resuming, recreating, and terminating followers.
- [Uni-directional disaster recovery](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/uni-directional-disaster-recovery) — unidirectional failover and failback workflows.
- [Failover when clusterA is down](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_failover_when_clustera_is_down) — follower promotion sequence and traffic switching.
- [Failback when clusterA comes back](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_failback_when_clustera_comes_back) — creating a new follower from the promoted leader.
- [Get follower stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ccr-follow-stats) — per-shard follower statistics.
- [Get CCR stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ccr-stats) — overall statistics and global checkpoint lag.
- [Cross-cluster replication settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cross-cluster-replication-settings) — bandwidth limits and remote recovery settings.

API names, privileges, and deployment availability can vary across Elasticsearch versions or deployment models. Always verify documentation for your exact version before executing production failovers.
