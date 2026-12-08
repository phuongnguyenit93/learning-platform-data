# Hot Threads, Pending Tasks, and Running Tasks

When Elasticsearch responds slowly, CPU spikes, or administrative operations hang, three questions need to be answered: **where is the node spending its time, what is the cluster waiting on, and which tasks are still running**. Elasticsearch provides three API groups to observe these perspectives: Hot Threads to sample stack traces of busy threads, Pending Tasks to inspect the cluster state update queue, and the Tasks API to list currently executing operations.

These three data sources complement one another without replacing one another. Hot Threads shows what threads are doing at sampling time; Pending Tasks reflects cluster state changes waiting for the master to process; the Tasks API reports trackable operation-level tasks such as search, reindex, snapshot, or certain administrative operations. Combining them with thread pools, JVM, indexing/search stats, and logs enables evidence-based root cause isolation.

## 1. Distinguishing the Three Signal Types

| Tool | Question Answered | Scope | Examples of Detectable Issues |
|---|---|---|---|
| Hot Threads API | Which threads are busy and what do their stack traces show executing? | Threads on one or more nodes | CPU consumed by search, indexing, merge, scripts, or GC |
| Pending Tasks API | Which cluster state updates are waiting to be processed? | Cluster coordination queue, usually processed by the master | Mass index creation, mapping/settings updates, or node churn creating a backlog |
| Tasks API | Which operations are running, for how long, on which nodes, and can they be cancelled? | Currently executing tasks across nodes | Long reindex, heavy search/reporting, snapshot, or prolonged admin tasks |

A search request may appear in the Tasks API while running, while simultaneously consuming CPU on data nodes and producing stack traces in Hot Threads. Pending Tasks is a different kind of work: it focuses on queued cluster state updates, not a list of every running search or bulk request.

```mermaid
flowchart TD
    A[Symptom: high latency, high CPU, or slow admin operations] --> B[Hot Threads]
    A --> C[Pending Tasks]
    A --> D[Tasks API]
    B --> E[Busy threads / stack traces]
    C --> F[Cluster state update queue]
    D --> G[Running operations and task IDs]
    E --> H[Correlate with thread pools, JVM, disk, and workload]
    F --> H
    G --> H
    H --> I[Identify root cause and choose safe action]
```

## 2. Hot Threads API: Inspecting Resource-Consuming Threads

The Hot Threads API takes multiple stack trace samples over a short interval and displays the busiest threads. It is a rapid diagnostic tool when a node has high CPU, search latency spikes, or indexing/merging causes resource pressure.

Sample across the entire cluster:

```http
GET _nodes/hot_threads?threads=10&interval=500ms&snapshots=10&ignore_idle_threads=true&type=cpu
```

Common parameters:

| Parameter | Meaning | Usage Tip |
|---|---|---|
| `threads` | Number of hottest threads returned per node | Start with 5–10 threads |
| `interval` | Duration between stack trace samples | `500ms` or `1s` is usually enough for initial checks |
| `snapshots` | Number of stack trace samples | Increase when you need to see sustained activity across multiple samples |
| `ignore_idle_threads` | Skip idle threads | Set `true` to focus on active work |
| `type` | Type of threads to sample | `cpu`, `wait`, `block`, or `all` depending on scenario and version |

Once you identify a problematic node, sample only that node to reduce output volume:

```http
GET _nodes/es-data-03/hot_threads?threads=10&interval=1s&snapshots=5&type=cpu
```

You can change the sampling type to investigate other causes:

```http
# CPU-consuming threads
GET _nodes/es-data-03/hot_threads?type=cpu&threads=10&snapshots=5

# Waiting threads
GET _nodes/es-data-03/hot_threads?type=wait&threads=10&snapshots=5

# Blocked threads
GET _nodes/es-data-03/hot_threads?type=block&threads=10&snapshots=5
```

Type names and output details may vary by version. Consult the API reference for your running version if a parameter is unsupported.

### Reading Hot Threads Output

Output is usually grouped by node, then lists each thread, its CPU usage or active time, and sampled stack traces. When reading, focus on frames that appear repeatedly across multiple snapshots:

- **Search:** stacks containing Lucene query, collector, aggregation, or search execution classes may indicate CPU-heavy queries or aggregations.
- **Indexing:** stacks related to indexing, analysis, ingest, or write may reflect heavy write volume or CPU-intensive processors.
- **Merge:** threads named similarly to `Lucene Merge Thread` or merge stacks indicate segments are being merged.
- **Script:** repeated script execution stacks can point to expensive runtime scripts or query scripts.
- **GC/JVM:** stacks related to garbage collection or safepoints should be correlated with JVM stats and GC logs.
- **Transport/network:** threads waiting on or processing transport may suggest communication bottlenecks, though you should cross-check network and peer nodes before concluding.

A single stack trace does not prove root cause. Hot Threads samples over a brief window; an operation may finish before sampling or appear only in some snapshots. Take multiple samples spaced apart and correlate with metric spike timestamps.

## 3. Pending Tasks API: Inspecting the Cluster State Queue

The Pending Tasks API shows cluster state update tasks waiting to be processed. These tasks are typically coordinated through the master—for example, creating or deleting indices, updating mappings/settings, changing allocation, or reacting to nodes joining/leaving the cluster.

Call the API:

```http
GET _cluster/pending_tasks
```

The response may contain fields such as:

| Field | Meaning |
|---|---|
| `insert_order` | Order in which the task entered the queue |
| `priority` | Task priority level |
| `source` | Description of the cluster state change source |
| `time_in_queue_millis` | Time the task has waited in the queue |
| `time_in_queue` | Human-readable wait duration, if returned by the version |

Truncated example response:

```json
{
  "tasks": [
    {
      "insert_order": 42,
      "priority": "NORMAL",
      "source": "put-mapping [orders]",
      "time_in_queue_millis": 12500
    },
    {
      "insert_order": 43,
      "priority": "HIGH",
      "source": "shard-started",
      "time_in_queue_millis": 3200
    }
  ]
}
```

This is illustrative data. Actual priority values and tasks depend on cluster activity.

### When Are Pending Tasks Concerning?

A few tasks waiting briefly can be normal, especially when a cluster starts up, is recovering, or undergoes index changes. Investigate when:

- The number of pending tasks grows continuously instead of draining once workload stabilizes.
- `time_in_queue_millis` increases persistently.
- High-priority tasks wait for a long time.
- Administrative operations such as index creation, mapping updates, or allocation changes become slow.
- The master node has high CPU/heap or cluster state publishing takes a long time.

Pending Tasks is not a general queue for all requests. Long-running search requests are observed via the Tasks API and the search thread pool, not `_cluster/pending_tasks`.

### Finding the Cause of a Backlog

Read `source` to understand what kind of change is waiting. If many tasks involve index creation or mapping updates, check whether automation is creating too many indices or template updates. If tasks involve shard started/failed or reroute events, check shard recovery, node churn, and allocation. If the backlog centers on the master, examine master Hot Threads, JVM, cluster state size, and master logs.

Avoid sending batches of additional cluster state changes while the queue is already backed up. Pause unnecessary automation, reduce concurrent changes, and let the master drain the backlog before proceeding.

## 4. Tasks API: Listing Running Operations

The Tasks API lets you inspect operations currently executing on nodes, including start time, running duration, action, description, and whether they are cancellable. It is the right tool when a reindex, search, snapshot, or administrative operation runs longer than expected.

List tasks cluster-wide:

```http
GET _tasks?detailed=true&group_by=nodes
```

List concisely with the CAT API:

```http
GET _cat/tasks?v&detailed=true
```

Tasks API responses are typically structured by node, with each task containing fields such as:

| Field | Meaning |
|---|---|
| `node` | Node executing the task |
| `id` | Node-local task ID |
| `action` | Operation type, e.g., search, reindex, or snapshot |
| `description` | Additional description of the task |
| `start_time_in_millis` | Timestamp when the task started |
| `running_time_in_nanos` | How long the task has been running |
| `cancellable` | Whether the task supports cancellation |
| `cancelled` | Recorded cancellation status |
| `parent_task_id` | Parent task if this is a child task |

A full task ID usually has the format `node_id:task_id`. Record this exact ID when inspecting details or requesting cancellation.

### Filtering Tasks by Action or Node

Avoid reading the full list if the cluster has many tasks. Filter by action pattern:

```http
# Reindex tasks
GET _tasks?detailed=true&actions=*reindex

# Search tasks
GET _tasks?detailed=true&actions=indices:data/read/search*

# Tasks on a specific node
GET _tasks?nodes=es-data-03&detailed=true
```

Actual action names may vary by operation type and version. If a filter returns nothing, inspect `action` in an unfiltered response and use an appropriate pattern. Short tasks may complete before the API call; the Tasks API is a point-in-time snapshot, not a complete history of all requests.

### Inspecting a Single Task

Once you have a task ID, query it directly:

```http
GET _tasks/node_id:12345
```

Replace `node_id:12345` with the actual ID. Task details help identify the operation, executing node, running time, and status. For parent/child tasks, check `parent_task_id` to understand how one operation splits into sub-tasks across nodes.

## 5. Safely Cancelling a Running Task

Some tasks support cancellation, though not every task can be cancelled. Before sending a cancel request, verify `cancellable: true`, identify which workload owns the task, and evaluate the impact on the application.

Example cancel request:

```http
POST _tasks/node_id:12345/_cancel
```

The API returns information about the task requested for cancellation. Cancellation can happen asynchronously and the task will not necessarily stop immediately. Check the Tasks API again to confirm the task has ended or that the cancellation status has been recorded.

Important caveats:

- Cancelling a reindex may leave the destination index partially populated. Inspect and decide whether to keep, delete, or rerun per application procedures.
- Cancelling a search may cause client requests to fail; determine whether the request is a critical business query.
- Cancelling a snapshot or admin operation may leave cleanup state behind or require rechecking the repository/index.
- Tasks that do not support cancellation will not stop simply because a cancel request was sent.
- Never cancel a task solely because it has been running long; it may be a legitimate recovery, snapshot, or reindex.

Prioritize stopping the producer or automation generating additional load before cancelling an active operation. If a task has data impact, record the task ID, action, node, target, and rationale before acting.

## 6. Correlating with Thread Pools and Node Stats

Hot Threads, Pending Tasks, and the Tasks API show activity; thread pools and node stats provide resource context.

Inspect thread pools:

```http
GET _cat/thread_pool?v
```

Columns to monitor typically include `active`, `queue`, `rejected`, and `completed`. Sustained `queue` growth suggests the pool is receiving more work than it can process. Increasing `rejected` indicates requests are being refused due to pool or resource limits. Pool names and thread types may differ by version.

Inspect thread pools per node:

```http
GET _nodes/stats/thread_pool
```

Read JVM, process, filesystem, and indexing/search stats:

```http
GET _nodes/stats/jvm,process,fs,indices,thread_pool
```

Signals to cross-check:

| Signal | Possible Indication | Further Checks |
|---|---|---|
| High CPU, Hot Threads repeating search stacks | Heavy query or aggregation | Search latency, shard count, query profile, search pool |
| High CPU, merge stacks | Lucene merge consuming CPU | Merge stats, refresh interval, disk throughput, and segment count |
| Write queue/rejected rising | Ingest exceeds processing capacity | Bulk size/concurrency, indexing pressure, ingest pipelines, and storage |
| Search queue/rejected rising | Excessive search concurrency or slow queries | Coordinating/data node load, shard fan-out, aggregations, and timeouts |
| Pending tasks rising, high master CPU/heap | Cluster state update backlog | Master hot threads, cluster state publish, index churn, and allocation |
| JVM heap/GC rising with latency | Memory pressure or high allocation | Heap pressure, GC logs, fielddata, aggregations, and caches |
| High disk latency alongside merge/recovery | Storage bottleneck | IOPS, throughput, queue depth, watermarks, and node allocation |

Do not conclude root cause from a single metric. For instance, high CPU can stem from search, indexing, merging, or GC; rising queues can result from a request burst or one long-running task. Correlate metric timestamps with hot threads and task details.

## 7. Investigation Workflow When a Cluster Slows Down

When receiving a latency or high node CPU alert, follow a sequence that preserves the link between symptoms and observed evidence:

1. **Record timestamp and scope:** which node, which index, which request type, when it started; compare against deploys, rollovers, snapshots, or scheduled jobs.
2. **Check cluster health and nodes:** verify nodes are still in the cluster, whether shards are recovering/relocating, and whether the master is stable.
3. **Collect Hot Threads:** start with `type=cpu`, then use `wait` or `block` if you need to separate CPU-bound work from waiting threads.
4. **Check Pending Tasks:** determine whether cluster state updates are queuing and whether `time_in_queue_millis` is rising.
5. **Check the Tasks API:** locate long-running operations, their actions, nodes, durations, and cancellability.
6. **Correlate thread pools and node stats:** inspect queue/rejections, JVM, GC, CPU, filesystem, and indexing/search/merge metrics.
7. **Isolate recent changes:** check new queries, bulk concurrency, pipelines, mapping updates, index creation, shard movement, or snapshots.
8. **Make one controlled change:** reduce concurrency, stop non-essential jobs, optimize queries, or address allocation; re-measure after each change.
9. **Confirm recovery:** queues drain, pending tasks clear, tasks finish, latency returns within thresholds, and no data errors occur.

Overview APIs you can run during a single investigation:

```http
GET _cluster/health?pretty
GET _cat/nodes?v&h=name,ip,node.role,cpu,heap.percent,ram.percent
GET _nodes/hot_threads?threads=10&interval=1s&snapshots=5&type=cpu
GET _cluster/pending_tasks
GET _tasks?detailed=true&group_by=nodes
GET _cat/thread_pool?v
```

If the cluster has many nodes, restrict Hot Threads to the affected node to reduce output and focus analysis. Save the timestamp of each call to compare against monitoring dashboards and logs.

## 8. Real-World Scenarios

### Scenario A: Rising Search Latency and High Data Node CPU

Hot Threads shows many stacks related to Lucene search or aggregation on the same data node. The Tasks API may reveal several long-running search tasks. Check the search thread pool, number of shards queried per request, aggregation cardinality, and newly deployed queries.

Actions may include throttling concurrency, optimizing filters/queries, reducing shard fan-out, using appropriate pagination, or isolating heavy search workloads. Do not bulk-cancel tasks without knowing which requests can safely be dropped.

### Scenario B: Slow Cluster State Updates

Pending Tasks shows many `put-mapping`, `create-index`, `shard-started`, or allocation updates with rising queue wait times. Master Hot Threads shows cluster coordination or metadata processing activity. Check whether automation is creating indices too frequently, repeating mapping updates, causing node churn, or triggering abnormal shard recovery.

Temporarily throttle unnecessary metadata changes, pause mass index creation jobs, and allow the master to drain the queue. Do not restart the master simply because pending tasks are high; restarting can disrupt coordination and prolong processing.

### Scenario C: Long-Running Reindex Impacting Ingest

The Tasks API shows a reindex task running across multiple nodes. Write/search thread pools and Hot Threads indicate CPU or disk contention. Check reindex speed, batch/slices, throttling, and indexing pressure.

If needed, adjust `requests_per_second` via the Reindex task rethrottle API when supported, reduce concurrency, or pause the job on schedule. If you decide to cancel, inspect the partially populated destination index and handle it cleanly before rerunning.

### Scenario D: Low CPU Yet Operations Remain Slow

Hot Threads with `type=wait` or `block` may show waiting threads. Cross-check disk latency, network, thread pool queues, shard recovery, and logs. Low CPU does not mean a node is healthy; the node may be I/O-bound or waiting on external resources.

## 9. Common Interpretation Mistakes

| Misconception | Reality |
|---|---|
| Hot Threads pinpoints the exact load-causing request | The API samples thread stacks; correlate with tasks, logs, and metrics to find the request |
| Pending Tasks lists all running requests | It is the cluster state update queue, not a search/index request queue |
| Any long-running task is stuck | Large snapshots, recoveries, or reindexes legitimately run for a long time |
| Sending cancel stops a task immediately | Cancellation can be asynchronous and applies only to cancellable tasks |
| No tasks in the Tasks API means no load | Short tasks can complete before the query; thread pools and metrics must still be checked |
| Rising queue/rejected always means too few nodes | It can result from bursts, slow queries, bulk concurrency, pool limits, or storage bottlenecks |
| Restarting a node fixes pending tasks | Restarting can cause more node churn, shard recovery, and cluster state updates |

## 10. Operational Checklist

- [ ] Record timestamp, node, symptoms, and affected workload type.
- [ ] Check cluster health, node roles, and shard recovery.
- [ ] Capture Hot Threads on suspect nodes with multiple snapshots and appropriate types.
- [ ] Check Pending Tasks and wait times for each cluster state update.
- [ ] List Tasks API entries, filter by action/node, and record key task IDs.
- [ ] Only send cancel when `cancellable: true` and impact has been evaluated.
- [ ] Correlate thread pool queues/rejections with JVM, CPU, filesystem, and indexing/search stats.
- [ ] Review deployments, automation, mapping/index churn, bulk jobs, reindex, and snapshots near the incident time.
- [ ] Change one factor at a time, re-measure, and verify queue/latency recovery.
- [ ] Document root cause, task IDs, actions taken, and outcomes in the incident/runbook.

Hot Threads, Pending Tasks, and the Tasks API provide three essential perspectives when investigating Elasticsearch: thread activity, the cluster state queue, and running operations. Combining them with thread pools, JVM, disk, search/indexing stats, and logs enables operators to distinguish CPU-bound work, I/O-bound work, cluster coordination backlogs, and legitimate long-running workloads—allowing safe remediation instead of reactive restarts or blind task cancellations.
