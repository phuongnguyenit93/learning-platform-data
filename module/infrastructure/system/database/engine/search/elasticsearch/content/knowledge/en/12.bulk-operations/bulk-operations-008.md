# Slicing, Throttling, and Monitoring Asynchronous Tasks

**Chapter:** Bulk Operations  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Splitting large multi-document operations into parallel slices; rate-limiting via `requests_per_second`; launching reindex/update-by-query/delete-by-query asynchronously; and monitoring, adjusting rate, canceling, and reconciling tasks via the Tasks API. This material targets Elasticsearch search systems with heavy ingest, mappings/analyzers, Query DSL, and Java/Spring Data Elasticsearch integration.

## 1. The Problem: Running Large Tasks Without Overloading the Cluster

An e-commerce platform holds tens of millions of product documents. The engineering team needs to migrate data from `products-v1` to `products-v2` to update mappings, normalize analyzers, and add aggregation fields. A single reindex task can run for hours. If it runs too aggressively, it competes for CPU, I/O, heap, network, and shard resources with live user search traffic.

Another team needs to update status across millions of older documents matching a Query DSL predicate, or purge expired documents. Such jobs take substantial time and do not fit an HTTP request where the client holds a connection open until completion.

Elasticsearch provides three supporting mechanisms:

1. **Slicing:** partitions the work into independent subsets for parallel processing.
2. **Throttling:** caps processing rate per batch cadence to ease cluster pressure.
3. **Asynchronous task execution:** returns a task ID immediately so you can poll progress, adjust speed, or request cancellation through the Tasks API.

These three mechanisms solve distinct problems. Slicing adds parallelism; throttling controls speed; the Tasks API manages execution observability and lifecycle control. They do not turn a bulk operation into an atomic transaction, do not roll back automatically, and do not guarantee exactly-once execution.

### Learning Objectives

After this lesson, learners will be able to:

- Choose among `_reindex`, `_update_by_query`, and `_delete_by_query` based on the data goal.
- Explain automatic slicing versus explicit slice counts.
- Select initial batch size, slice count, and rate according to cluster load.
- Use `requests_per_second` for throttling and `_rethrottle` to adjust speed while a task is running.
- Launch work with `wait_for_completion=false`, persist the task ID, and monitor progress.
- Interpret task statistics, spotting conflicts, retries, failures, and completed work.
- Cancel tasks safely while understanding cancellation does not undo already-written batches.
- Build task monitoring and coordination in Java/Spring without treating the Tasks API as a durable queue.

## 2. Distinguishing the Three Bulk-Processing APIs

| API | Purpose | Reads from | Writes to | Use case |
|---|---|---|---|---|
| `POST /_reindex` | Copies documents to a destination index, optionally transforming via script | Specified index/alias/source | Destination index | Changing mappings/analyzers, migrating data, creating new index versions |
| `POST /{index}/_update_by_query` | Finds documents matching a query and updates each one | Specified index | Same index | Adding fields, updating statuses, selective data normalization |
| `POST /{index}/_delete_by_query` | Finds documents matching a query and deletes them | Specified index | Deletes documents from index | Purging expired data or removing subsets by condition |

All three APIs support slicing, throttling, and asynchronous execution. However, their operation semantics differ:

- Reindex **does not delete source data**; it writes copies to the destination index. If the destination already contains a document with the same `_id`, write policy may overwrite its contents.
- Update-by-query can hit version conflicts if documents change while the task is running.
- Delete-by-query can skip conflicted documents when `conflicts=proceed` is set; inspect stats and run reconciliation if business completeness requires it.

**None of these APIs provides a single transaction spanning every document across an index.** Earlier batches may already be committed before a later batch fails or the task is canceled.

## 3. Slicing: Splitting One Task into Multiple Parts

### 3.1. Concept

Normally, a by-query or reindex task reads documents batch by batch sequentially. With slicing, Elasticsearch divides the source document set into multiple independent subsets. Each slice processes one subset, allowing multiple parts to run in parallel.

~~~mermaid
flowchart TD
    A["Source document set"] --> B["Slicing"]
    B --> S0["Slice 0"]
    B --> S1["Slice 1"]
    B --> S2["Slice 2"]
    B --> S3["Slice 3"]
    S0 --> W["Worker / child task"]
    S1 --> W1["Worker / child task"]
    S2 --> W2["Worker / child task"]
    S3 --> W3["Worker / child task"]
    W --> T["Destination index / update / delete"]
    W1 --> T
    W2 --> T
    W3 --> T
~~~

Each slice handles a fraction of the document set. With parent/child task execution, the parent task coordinates the child slices and can aggregate progress. Every slice still consumes search and write resources on the cluster.

### 3.2. Choosing the Number of Slices

Options:

- `slices=auto`: Elasticsearch chooses the slice count based on source shards and task characteristics.
- `slices=N`: specifies an explicit slice count to control parallelism.

Examples:

~~~http
POST /_reindex?slices=auto
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Or:

~~~http
POST /_reindex?slices=4
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Update-by-query and Delete-by-query follow the same pattern:

~~~http
POST /products/_update_by_query?slices=auto
{
  "query": {
    "term": {
      "status": "legacy"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'",
    "lang": "painless"
  }
}
~~~

~~~http
POST /products/_delete_by_query?slices=4
{
  "query": {
    "range": {
      "expires_at": {
        "lt": "2025-01-01T00:00:00Z"
      }
    }
  }
}
~~~

Dates in the Delete-by-query example illustrate query syntax only; before running on real data, verify timezones, retention rules, and the exact documents targeted for deletion.

### 3.3. Does Slicing Scale Linearly?

No. Adding slices increases concurrency, not raw CPU, disk throughput, or cluster write capacity.

| Slice count | Possible impact | Risks |
|---|---|---|
| 1 | Single primary execution stream, low overhead | Does not exploit parallel cluster resources |
| Moderate | Can increase throughput when spare cluster capacity exists | Contention between search/write and merges |
| Too high | Many concurrent child tasks and requests | Increases contexts, heap, queues, network, rejections; can actually slow down |

Guidelines:

- Start with `slices=auto` or a small integer, measure, and adjust from observations.
- Source shard count, shard size, document distribution, and routing govern slicing effectiveness.
- Using more slices than source shards does not automatically speed things up; it can add overhead without providing more data to read efficiently in parallel.
- Slice count and worker count must not be tuned independently of cluster-wide concurrency limits.
- When the source is a multi-index alias or uses special routing, test behavior on staging; never extrapolate efficiency purely from total shard count.

### 3.4. Slicing Does Not Split a Single Document

Slices partition **a set of documents**, not a single large document into pieces for indexing. A document with a massive `_source` must still fit within memory limits and mappings for its operation.

If a few documents are unusually large, raising slice count will not fix the bottleneck. Analyze `_source` size, nested document count, ingest pipelines, and mappings.

## 4. Batch Size and Its Relationship to Slicing

Reindex and by-query tasks process data in batches. Batch size determines how many documents are fetched/processed per iteration. In the Reindex API, `source.size` sets this; by-query APIs expose corresponding batch-size parameters per API and version.

Example:

~~~http
POST /_reindex?slices=2
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Here each slice can process batches of the configured size; total documents in flight simultaneously can exceed one batch because multiple slices run concurrently.

### Small Batches vs. Large Batches

| Choice | Advantages | Disadvantages |
|---|---|---|
| Small batches | Lower per-batch memory, faster response to stop/throttle adjustments | More request/scroll round trips, higher overhead |
| Large batches | Fewer fetch round trips, potentially higher throughput | Higher memory, longer per-batch duration, slower reaction time; batch failures are costlier |

There is no universal optimal batch size. Measure against real document sizes, mappings, pipelines, slice counts, and cluster capacity.

### Combining Batch Size with Throttling

Throttling in by-query/reindex APIs normally paces work by sleeping between batches. Thus, batch size directly affects how long pauses must be to hit the target rate.

If batches are too large:

- One batch holds resources for a long time before the task can react to rate adjustments.
- A batch retry or failure carries higher cost.
- Instantaneous throughput fluctuates widely with document size and write latency.

If batches are too small:

- Request overhead climbs.
- Throttling produces many tiny waits.
- Throughput may lag even when the cluster has spare capacity.

Tune batch size and target rate together via controlled experiments.

## 5. Throttling with `requests_per_second`

### 5.1. Rate Limiting to Protect Live Workloads

Reindex, update-by-query, and delete-by-query support `requests_per_second` to pace execution.

- `requests_per_second=-1`: disables this throttling mechanism.
- Positive value: sets a target rate per API semantics.
- Actual throughput depends on batch size, document size, write latency, shard delays, and other factors.

Despite the parameter name `requests_per_second`, throttling in by-query/reindex tasks typically **sleeps between batches** calculated from batch size and target rate. Do not mistake it for a hard per-HTTP-request rate limiter or an exact guarantee of documents/second at every instant.

Example launching reindex with throttling:

~~~http
POST /_reindex?requests_per_second=200
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

With batch size 500 and target rate 200, batch execution and inter-batch sleep are paced according to the API's throttling rules. These numbers are illustrative only, not universal recommendations.

### 5.2. Throttling Does Not Replace Backpressure

Throttling slows down one specific task. It does not replace:

- Limiting how many bulk/reindex tasks run concurrently.
- Limiting application and indexing worker concurrency.
- Monitoring write thread pools, search thread pools, and rejected requests.
- Watching disk watermarks, heap, CPU, network, and merges.
- Enforcing retry budgets and backoff on failed requests.

Even a throttled task can overwhelm a cluster if it spawns many slices or processes huge documents. Conversely, a cluster with ample capacity may stall unnecessarily if the target rate is set too low.

### 5.3. Adjusting Speed While a Task Is Running: `_rethrottle`

You can change a running task's rate without restarting from scratch.

For Reindex:

~~~http
POST /_reindex/<task_id>/_rethrottle?requests_per_second=500
~~~

For Update-by-query:

~~~http
POST /_update_by_query/<task_id>/_rethrottle?requests_per_second=100
~~~

For Delete-by-query:

~~~http
POST /_delete_by_query/<task_id>/_rethrottle?requests_per_second=50
~~~

`<task_id>` is a placeholder to replace with the ID returned upon async launch. For sliced tasks, rethrottling the parent task adjusts child slices per the API's supported behavior.

**Speeding up and slowing down can take effect with different latency:**

- Raising the rate can apply quickly.
- Lowering the rate usually waits until the current in-progress batch finishes before applying the longer sleep, avoiding disruption to the active scroll cycle.

Therefore, after calling rethrottle, do not expect observed throughput to shift on the exact millisecond. Watch task status and live cluster metrics.

### 5.4. Choosing an Initial Rate

A safe approach:

1. Measure baseline search latency and indexing throughput with no background task running.
2. Run a test task with few slices and a conservative rate.
3. Step the rate up gradually while p95/p99 latency, CPU, heap, disk, and thread pools stay healthy.
4. Throttle down or pause if search latency or rejections exceed operational thresholds.
5. Record the rate, batch size, slice count, and cluster state so future runs are reproducible.

Never set `requests_per_second=-1` for massive tasks in production merely to finish quickly unless approved within a maintenance window or dedicated capacity budget.

## 6. Running Asynchronously with `wait_for_completion=false`

### 6.1. Why Shouldn't an HTTP Request Stay Open Too Long?

By default, by-query and reindex APIs wait for the entire operation to finish before responding. With large datasets, gateways or clients can time out long before the work completes.

Pass `wait_for_completion=false` so Elasticsearch returns a task ID immediately after launch:

~~~http
POST /_reindex?wait_for_completion=false&slices=auto&requests_per_second=200
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Illustrative response:

~~~json
{
  "task": "node-abc123:98765"
}
~~~

The task ID above is an example. The application must persist the exact returned string. Task IDs encode node and task identifiers; never synthesize IDs from index names.

### 6.2. Coordination Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Java Job Coordinator
    participant E as Elasticsearch
    participant DB as Job Metadata Store
    A->>E: POST _reindex?wait_for_completion=false
    E-->>A: task ID
    A->>DB: Save task ID + job ID + config
    loop Periodic polling
      A->>E: GET /_tasks/{task_id}
      E-->>A: running/status or completed response
      A->>DB: Update progress and state
    end
    A->>E: POST /_tasks/{task_id}/_cancel (if needed)
    E-->>A: Cancel request result
~~~

This shows an illustrative application coordinator architecture. The metadata store (database/job table) is managed by your application; the Tasks API does not replace a durable workflow engine.

### 6.3. A Task ID Is Not a Business Job ID

Do not use the task ID as the sole primary key for a migration run. One business job may launch multiple tasks (e.g., reindex, reconciliation, alias swap). Store:

- `job_id`: application-generated ID.
- `task_id`: Elasticsearch-returned ID.
- Operation type and approved source/destination indices or query.
- Start time, initiator, and slice/batch/throttle configuration.
- Latest observed state, progress, errors, and adjustments.
- Application version and relevant index templates/mappings.

The Tasks API manages Elasticsearch execution progress; do not treat it as a message queue, transaction coordinator, or business ledger.

## 7. Monitoring Tasks with the Tasks API

### 7.1. Fetching One Task's Status

~~~http
GET /_tasks/node-abc123:98765
~~~

While the task is running, the response may include:

- `completed: false`
- `task`: action, node, start time, running time, and related metadata.
- `status`: task-specific progress metrics if provided by the action.
- `description`: job description, such as source/destination indices or query.

Once complete, the API can return final execution details with `completed: true`. Exact response structure varies by action and Elasticsearch version.

### 7.2. Listing Running Tasks

~~~http
GET /_tasks?detailed=true&actions=*reindex
~~~

For by-query tasks:

~~~http
GET /_tasks?detailed=true&actions=*byquery
~~~

You can filter by node, parent task, or action per Tasks API capabilities. Pass `detailed=true` when task descriptions are needed for investigation; avoid polling aggressively on busy clusters with many tasks.

### 7.3. Tracking Parent and Child Tasks When Slicing

When a task uses slicing, Elasticsearch creates a parent task and corresponding child tasks. Query by parent task ID to inspect the children:

~~~http
GET /_tasks?parent_task_id=node-abc123:98765&detailed=true
~~~

The parent task summarizes overall work; child tasks pinpoint which slice is slow or failing. When investigating, check:

- How much work has each slice completed?
- Is one child task lagging behind?
- Has any slice failed or encountered conflicts?
- Has the parent task finished or is it waiting on children?

Do not estimate overall percentage purely by counting remaining child tasks. Slice count sets concurrency; document volume per slice can be uneven.

### 7.4. Progress Fields to Watch

Reindex and by-query task responses can report fields such as:

| Field | Meaning |
|---|---|
| `total` | Document count within task scope per API accounting |
| `created` | Documents created at destination during reindex |
| `updated` | Documents updated |
| `deleted` | Documents deleted in applicable tasks |
| `batches` | Number of batches processed |
| `version_conflicts` | Number of version conflicts recorded |
| `noops` | Documents skipped without changes by operation logic |
| `retries.bulk` | Retry count for bulk/write operations |
| `retries.search` | Retry count for search/scroll operations |
| `throttled_millis` | Cumulative throttling sleep time |
| `requests_per_second` | Currently configured target rate |
| `throttled_until_millis` | Throttling wait timestamp/duration metadata per response |
| `failures` | Failures recorded by the task |

Not every field appears for every API or task state. Inspect real responses and schema docs for your exact version; never assume `created`, `updated`, and `deleted` are always present simultaneously.

### 7.5. Progress Does Not Mean Destination Data Is Ready

A task reporting all documents processed does not mean the destination index is ready for cutover. Before switching aliases, verify:

- `failures`, conflicts, per-batch errors, and error-handling policies.
- Source vs. destination document counts under the same filter scope.
- Mappings, analyzers, settings, aliases, and shard health.
- Critical queries, relevance, aggregations, and access controls.
- Synchronization of new writes arriving while reindex was running.

`task completed` is only an execution-lifecycle signal, not release approval for a new index.

## 8. Canceling Tasks and What Cancellation Means

Cancellation request:

~~~http
POST /_tasks/node-abc123:98765/_cancel
~~~

This asks Elasticsearch to cancel the task according to the action's cancellation support. Cancellation is asynchronous; the response confirms the cancel request was delivered/recorded, not necessarily that every subtask halted instantaneously.

**Canceling a task does not roll back already-completed batches.** For example:

- Reindex: documents already written to the destination index remain there.
- Update-by-query: documents already updated retain their changes.
- Delete-by-query: deleted documents do not automatically reappear.

If a task fails or is canceled mid-run, decide:

1. Can we resume with a new task on the same destination index?
2. Can we delete a lab destination index and restart from scratch?
3. Do we need to wipe partially processed destination data and rebuild?
4. Do we need to reconcile source/destination and capture failed documents?

Never delete a live destination index already serving applications to "roll back" a task without assessing impact. For mapping-change reindexes, separate versioned indices plus aliases make rollback far easier to manage.

### Cancel vs. Timeout

| Event | What happened | Next action |
|---|---|---|
| Client timed out submitting task | Unknown whether response carrying task ID arrived | Check running tasks by action/description and job metadata before resubmitting |
| Client timed out while polling | Only one status-check call was lost | Poll the same task ID again |
| Cancel response lost | Unknown whether cancel was registered | Check if the task is still running; do not immediately launch a replacement task |
| Task completed with failures | Work ended partially or with errors | Classify failures, reconcile, and run targeted remediation |
| Task was canceled | Earlier batches may already be committed | Inspect destination data, resume, or clean up cleanly |

## 9. How Can Slicing, Throttling, and Tasks Work Together?

A single reindex call can combine all three:

~~~http
POST /_reindex?wait_for_completion=false&slices=auto&requests_per_second=300
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Meanings:

- `wait_for_completion=false`: returns a task ID for asynchronous tracking.
- `slices=auto`: partitions work into slices per Elasticsearch's rules.
- `requests_per_second=300`: sets the target throttle rate for the task.
- `source.size=500`: sets the read batch size.

Parameters interact with one another. Raising slice count increases concurrent batches/requests; keeping the same overall throttle can alter each slice's pacing compared to a single slice. Do not arbitrarily multiply target rates by slice count.

~~~mermaid
flowchart TD
    A["Launch large task"] --> B["Choose API and query"]
    B --> C["Choose batch size"]
    C --> D["Choose slices"]
    D --> E["Set requests_per_second"]
    E --> F["wait_for_completion=false"]
    F --> G["Save task ID"]
    G --> H["Poll Tasks API + cluster metrics"]
    H --> I{"Cluster load and progress healthy?"}
    I -- "Overloaded" --> J["Throttle down via _rethrottle"]
    J --> H
    I -- "Headroom available" --> K["Increase rate carefully"]
    K --> H
    I -- "Done" --> L["Reconcile results"]
    I -- "Must stop" --> M["Cancel and assess partial writes"]
~~~

## 10. Lab 1 — Async Reindex with Slicing and Throttling

**Environment:** Development/staging Elasticsearch with permissions to create indices and manage tasks. Use Kibana Dev Tools or a REST client. Indices `bulk-slice-source-lab` and `bulk-slice-dest-lab` are dedicated to this lab.

### Step 1 — Create Source and Destination

~~~http
PUT /bulk-slice-source-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "status": { "type": "keyword" }
    }
  }
}

PUT /bulk-slice-dest-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "status": { "type": "keyword" },
      "migration_tag": { "type": "keyword" }
    }
  }
}
~~~

The destination adds `migration_tag` to demonstrate script transformation in a later step. Two shards with zero replicas is strictly a lab setup, not a production template.

### Step 2 — Ingest Source Documents

~~~http
POST /bulk-slice-source-lab/_bulk
{"index":{"_id":"P-001"}}
{"product_id":"P-001","title":"Elasticsearch for Java","category":"books","price_cents":250000,"status":"active"}
{"index":{"_id":"P-002"}}
{"product_id":"P-002","title":"Spring Data Search","category":"books","price_cents":310000,"status":"active"}
{"index":{"_id":"P-003"}}
{"product_id":"P-003","title":"Laptop Developer","category":"hardware","price_cents":25000000,"status":"active"}
{"index":{"_id":"P-004"}}
{"product_id":"P-004","title":"Database Fundamentals","category":"books","price_cents":180000,"status":"archived"}
~~~

Check the Bulk response for `errors=false` or verify every item succeeded, then run:

~~~http
POST /bulk-slice-source-lab/_refresh
GET /bulk-slice-source-lab/_count
~~~

Expect four documents if all items succeeded.

### Step 3 — Launch Async Reindex

~~~http
POST /_reindex?wait_for_completion=false&slices=2&requests_per_second=2
{
  "source": {
    "index": "bulk-slice-source-lab",
    "size": 2
  },
  "dest": {
    "index": "bulk-slice-dest-lab"
  },
  "script": {
    "source": "ctx._source.migration_tag = 'v2'",
    "lang": "painless"
  }
}
~~~

Expected response shape:

~~~json
{
  "task": "<node_id>:<task_number>"
}
~~~

Record the **actual task ID**. Because the dataset is tiny, the task may finish before you poll it. To observe intermediate states, use a larger dataset on staging with a lower throttle rate while avoiding excessive cluster load.

### Step 4 — Poll Task Status

~~~http
GET /_tasks/<node_id>:<task_number>
~~~

Replace the placeholder with the real task ID. Poll at reasonable intervals; never send dozens of requests per second just to check one task.

To list running reindex tasks:

~~~http
GET /_tasks?detailed=true&actions=*reindex
~~~

To view child tasks by parent task ID:

~~~http
GET /_tasks?parent_task_id=<node_id>:<task_number>&detailed=true
~~~

Replace placeholders with actual IDs. Once a task finishes, active task listings may no longer show it; use the Get Task API with the saved ID to retrieve stored task results if supported/retained by your version.

### Step 5 — Reconcile the Destination Index

~~~http
GET /bulk-slice-source-lab/_count
GET /bulk-slice-dest-lab/_count

GET /bulk-slice-dest-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "_source": [
    "product_id",
    "title",
    "migration_tag"
  ]
}
~~~

If the task finished with no failures, expect the destination count to match the source count in this example, with every document carrying `migration_tag: "v2"`. In real migrations, count matching alone is insufficient; reconcile IDs, payloads, mappings, queries, and batch errors.

### Step 6 — Practice Rethrottling While Running

If the task is still running, substitute its real ID:

~~~http
POST /_reindex/<node_id>:<task_number>/_rethrottle?requests_per_second=10
~~~

Observe status after the change. If the task already finished, the rethrottle API will no longer find an active target; do not treat that as a data error.

### Step 7 — Test Cancellation on a Separate Lab Task

To observe cancellation, launch a sufficiently long-running lab task with more data and a low throttle rate, then send:

~~~http
POST /_tasks/<node_id>:<task_number>/_cancel
~~~

Inspect task status and the destination index. Some documents may already have been written before cancellation took effect; do not expect the destination to revert to empty.

### Step 8 — Clean Up Lab Indices

~~~http
DELETE /bulk-slice-source-lab
DELETE /bulk-slice-dest-lab
~~~

Delete only the two test indices created for this lab. Confirm index names and environment first; never run on business indices.

## 11. Lab 2 — Throttled Update-by-Query and Delete-by-Query

By-query tasks follow the same batch/slice/task management mindset while mutating source documents in place.

### Step 1 — Create State Data

~~~http
PUT /bulk-query-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "record_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "expires_at": { "type": "date" },
      "updated_by_job": { "type": "keyword" }
    }
  }
}

POST /bulk-query-lab/_bulk
{"index":{"_id":"R-001"}}
{"record_id":"R-001","status":"legacy","expires_at":"2026-01-01T00:00:00Z"}
{"index":{"_id":"R-002"}}
{"record_id":"R-002","status":"legacy","expires_at":"2027-01-01T00:00:00Z"}
{"index":{"_id":"R-003"}}
{"record_id":"R-003","status":"active","expires_at":"2027-06-01T00:00:00Z"}

POST /bulk-query-lab/_refresh
~~~

### Step 2 — Async Update-by-Query

~~~http
POST /bulk-query-lab/_update_by_query?wait_for_completion=false&slices=2&requests_per_second=2&conflicts=proceed
{
  "query": {
    "term": {
      "status": "legacy"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'; ctx._source.updated_by_job = params.job",
    "lang": "painless",
    "params": {
      "job": "archive-2026-01"
    }
  }
}
~~~

Save the task ID and track it via `GET /_tasks/{task_id}`. `conflicts=proceed` lets the task continue on version conflicts, but conflicted documents **are not automatically guaranteed to be updated**. Inspect `version_conflicts` and `failures`; if completeness is required, run a controlled reconciliation pass.

### Step 3 — Adjust Update-by-Query Rate

~~~http
POST /_update_by_query/<task_id>/_rethrottle?requests_per_second=5
~~~

Replace `<task_id>` with the real task ID. Observe status after changing; throttling down may take effect after the active batch completes.

### Step 4 — Bounded Delete-by-Query

Run only if the lab index contains expired documents matching the predicate:

~~~http
POST /bulk-query-lab/_delete_by_query?wait_for_completion=false&slices=2&requests_per_second=1&conflicts=proceed
{
  "query": {
    "range": {
      "expires_at": {
        "lt": "2026-06-01T00:00:00Z"
      }
    }
  }
}
~~~

Monitor the task and inspect `deleted`, `version_conflicts`, and `failures`. In the sample data, R-001 matches the expiration predicate while R-002/R-003 do not. Never run date-based deletions on real indices without verifying timezones and retention rules.

### Step 5 — Clean Up Lab

~~~http
DELETE /bulk-query-lab
~~~

Delete the lab index only after saving any observations needed for study.

## 12. Monitoring Cluster Health While Tasks Run

The Tasks API reports task progress; to determine whether the task is harming live workloads, monitor both the cluster and application metrics.

| Group | Metrics to watch | Warning signs |
|---|---|---|
| Search | p50/p95/p99 latency, timeouts, error rate | User searches slow down or errors rise |
| Indexing | Ingest throughput, bulk latency, write rejections | Workers slow down, 429s/rejections climb |
| CPU | Per-node CPU, load, task execution | Nodes stay saturated |
| Heap/GC | JVM heap, GC pauses, allocations | Long GC pauses, memory pressure |
| Disk/I/O | Disk usage, disk watermarks, IOPS/latency | Merges/reindex bottlenecked on I/O or disks nearing full |
| Thread pools | Search/write/bulk queues and rejections | Queues pile up, tasks rejected |
| Shards | Cluster health, allocation, recovery | Shards inactive, prolonged recovery |
| Segments/merges | Segment count, merge time, throttling | Merges competing with search/indexing |
| Tasks | Total tasks, child tasks, batches, failures, throttled time | Tasks stall, conflicts/failures climb |

Rising `throttled_millis` on a task does not automatically mean an error—it may simply show throttling working as designed. Conversely, `throttled_millis=0` does not prove the cluster is healthy; the task could be bottlenecked on search, writes, I/O, or rejections.

### 12.1. Controlled Polling

Do not poll the Tasks API every 100 ms in production. Pick a polling interval aligned with task duration, dashboard responsiveness, and request cost. You can apply polling backoff:

- Newly started task: poll after a few seconds.
- Long-running task: widen the polling interval once status stabilizes.
- Near completion or needing control: tighten within reasonable bounds.
- Once finished: stop polling and persist the final result.

If managing many jobs, the coordinator should batch or stagger polling schedules so monitoring does not generate bursts of concurrent status calls.

### 12.2. Distinguishing a Slow Task from a Hung Task

Unchanged `batches` over a short window does not automatically mean a task is hung. Possible reasons include:

- Waiting in a throttling sleep.
- Processing a large batch.
- Waiting on a slow shard or recovery.
- Retrying a search/scroll or bulk write.
- Waiting on child slices.

Check task status, `throttled_until_millis`, retries, node metrics, thread pools, and logs before intervening.

## 13. Designing a Coordinator in Java/Spring

Java applications should separate **task submission**, **monitoring**, **throttling/control**, and **validation** into clear responsibilities.

### 13.1. Job Data Model

A job table can store:

| Application field | Meaning |
|---|---|
| `job_id` | Stable business job ID |
| `task_id` | ID returned by Elasticsearch |
| `operation` | REINDEX / UPDATE_BY_QUERY / DELETE_BY_QUERY |
| `source`, `destination` | Source and destination index or alias |
| `slices`, `batch_size`, `requests_per_second` | Initial and latest adjusted settings |
| `state` | SUBMITTED / RUNNING / COMPLETED / FAILED / CANCEL_REQUESTED / CANCELLED / UNKNOWN |
| `submitted_at`, `last_polled_at`, `completed_at` | Timestamps |
| `progress_json` | Latest progress snapshot and errors |
| `owner`, `correlation_id` | Initiator and correlation trace ID |

These states are a **suggested application model**, not enums defined by Elasticsearch. `UNKNOWN` is particularly useful when a submission request loses its response before the application captures the task ID.

### 13.2. Suggested Lifecycle Flow

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTING
    SUBMITTING --> RUNNING: Receive task ID and persist
    SUBMITTING --> UNKNOWN: Response lost / unclear if task created
    UNKNOWN --> RUNNING: Reconciliation locates task
    UNKNOWN --> FAILED: Confirmed task never started
    RUNNING --> COMPLETED: Task finished with no unresolved failures
    RUNNING --> FAILED: Task hit errors requiring stop/remediation
    RUNNING --> CANCEL_REQUESTED: Operator requested cancel
    CANCEL_REQUESTED --> CANCELLED: Confirmed stopped
    CANCEL_REQUESTED --> COMPLETED: Task completed before cancel took effect
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

In the `UNKNOWN` state, never blindly start a fresh destructive task. Search running tasks by action, node, description, and job metadata; if still uncertain, reconcile index/data state before deciding.

### 13.3. Java Pseudocode

~~~java
// PSEUDOCODE: illustrates coordination logic, not a fixed Java Client API across all versions.
JobId startReindex(ReindexCommand command) {
    JobId jobId = jobStore.createSubmitting(command);
    try {
        TaskSubmission response = elasticsearch.submitReindex(
            command.source(),
            command.destination(),
            command.slices(),
            command.batchSize(),
            command.requestsPerSecond(),
            false // wait_for_completion
        );
        jobStore.markRunning(jobId, response.taskId());
    } catch (ResponseLostException ex) {
        jobStore.markUnknown(jobId, ex.getMessage());
        scheduleTaskReconciliation(jobId);
    } catch (Exception ex) {
        jobStore.markFailed(jobId, ex.getMessage());
    }
    return jobId;
}

void pollJob(JobId jobId) {
    Job job = jobStore.get(jobId);
    if (job.taskId() == null) {
        reconcileByActionAndDescription(job);
        return;
    }
    TaskSnapshot snapshot = elasticsearch.getTask(job.taskId());
    jobStore.saveProgress(jobId, snapshot);
    if (snapshot.isCompleted()) {
        scheduleResultValidation(jobId, snapshot);
    }
}
~~~

`ReindexCommand`, `TaskSubmission`, `TaskSnapshot`, `JobStore`, and the Elasticsearch helper methods above are **application abstractions**. Exact request builders and response fields depend on your Elasticsearch Java API Client and Spring Data Elasticsearch versions. Verify exact APIs before translating pseudocode into compilable code.

### 13.4. Does Spring Data Elasticsearch Manage Tasks Automatically?

Spring Data Elasticsearch provides abstractions for entities, repositories, and `ElasticsearchOperations`. For long-running operational tasks such as reindex, update-by-query, delete-by-query, slicing, and the Tasks API, you will often call the Elasticsearch Java API Client or REST API directly inside a dedicated adapter.

Never stuff the entire task lifecycle into a repository method executed during a regular web request. A separate coordinator ensures:

- End-user HTTP connections are not held open for minutes or hours.
- Task IDs and progress are persisted for dashboards and ops tracking.
- Concurrent job limits can be enforced.
- Separate authorization protects rethrottle and cancel actions.
- Destination data is validated prior to alias cutover.

## 14. Key Limitations and Risks to Know

### 14.1. Slicing Does Not Guarantee Even Load Balance

One slice may process far more documents than another due to data skew or routing. When one child task lags, the parent task may wait on it. Raising slice count will not fix skewed data distributions caused by a hot shard or oversized documents.

### 14.2. Throttling Is Not a Cluster-Wide Rate Limiter

`requests_per_second` paces one specific task. If multiple tasks run simultaneously, combined load can still overwhelm the cluster. Use a coordinator or operational policy to cap total concurrent jobs and total load.

### 14.3. Task Completion Does Not Mean Zero Errors

A task can finish while recording `failures`, `version_conflicts`, or skipped documents. Always inspect the task result before marking a business job successful.

### 14.4. Cancellation Does Not Roll Back

Canceling only stops remaining work according to task mechanics; previously written batches remain committed. For updates and deletes, maintain recovery plans or compensating jobs when needed.

### 14.5. The Tasks API Does Not Replace a Durable Workflow

Task IDs and states in Elasticsearch track cluster-side execution. If your application needs jobs to survive application restarts, persist job metadata externally. If the cluster restarts or a node drops out, verify task and data state; never assume tasks automatically resume.

### 14.6. Reindex Does Not Automatically Sync New Source Writes

If the source continues taking document updates during reindex, the task snapshot may omit changes arriving after start time. Use dual-write, CDC, outbox, or a catch-up sync pass before cutover. Switching an alias only changes routing; it does not resolve data lag.

## 15. Operational Runbook for an Index Migration

A practical workflow for search projects:

1. **Prepare destination index:** create mappings, analyzers, and settings via index templates or APIs; verify shards, replicas, and aliases.
2. **Simulate:** test queries and mappings on sample data; record expected document counts and evaluation query suites.
3. **Launch reindex:** pick sensible slicing, measured batch size, initial throttle, and `wait_for_completion=false`.
4. **Persist task ID:** store it in the job store alongside source/destination, config, and correlation ID.
5. **Monitor:** poll the Tasks API at sensible intervals; watch search latency, CPU, heap, disk, queues, shards, and merges.
6. **Tune:** rethrottle as load shifts; cancel only deliberately while understanding partial writes remain.
7. **Reconcile:** verify task results, failures, version conflicts, counts, sample IDs, field mappings, data, and access controls.
8. **Sync delta:** apply changes produced during reindex using an ordered source mechanism or reconciliation.
9. **Cut over:** switch read/write aliases in a single alias request after acceptance checks pass.
10. **Monitor and hold rollback:** retain the old index during a verification window; switch aliases back if issues appear and handle post-cutover writes safely.

Never delete the source index right after the task completes. Retain it per rollback/retention policies and verify backups/snapshots as required.

## 16. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Reindex slow despite many slices | Cluster bottlenecked on CPU/I/O, hot source shard, or destination write bottleneck | Inspect per-node/shard metrics; lower load or adjust slices/batch |
| Search p95 rises during migration | Background task competing for resources | Throttle down via `_rethrottle`, limit concurrency, or schedule off-peak |
| Task ID lost due to HTTP timeout | Request may have been submitted on the server | Search tasks by action/description and reconcile before resubmitting |
| Task missing from running task list | Task already completed, was canceled, or node/task changed | Query Get Task API with saved task ID; reconcile state |
| One child slice lags | Skewed data distribution or hot shard | Inspect child tasks and shard metrics; do not blindly increase slices |
| `version_conflicts` climbing | Documents modified concurrently during by-query task | Decide whether skipping is acceptable or run reconciliation/catch-up |
| Bulk/write rejections rising | Task rate or concurrency too high | Reduce `requests_per_second`, batch size, slices, or concurrent jobs |
| Disk approaching watermark | Destination index and merges/recovery consuming space | Pause or throttle task down; free capacity per runbook |
| Destination still has data after cancel | Earlier batches committed before cancel | Clean up lab index or reconcile and run compensating job |
| Alias switched, missing recent docs | Reindex missed updates after snapshot | Run delta/CDC sync before or after cutover per design |

## 17. Self-Check Questions

1. How does slicing differ from batch size?
2. When should you use `slices=auto`, and when should you specify an explicit slice count?
3. Why can setting slice count too high actually make a task slower?
4. How does `requests_per_second` pace a task? Why is it not a hard cluster-wide rate limit?
5. What situation does `_rethrottle` address, and why might slowing down not take effect mid-batch?
6. What does `wait_for_completion=false` return, and what must the application store?
7. How do you locate child tasks when a task uses slicing?
8. Which fields in task status indicate conflicts or throttling?
9. Why must a completed task still have its `failures` inspected and data reconciled?
10. Does canceling a task roll back already-processed documents?
11. When a task submission request times out before returning a task ID, why shouldn't you resubmit immediately?
12. If reindex runs while the source still receives writes, how do you avoid losing deltas before cutover?
13. Why does the Tasks API not replace an application's job store or message queue?
14. Which cluster metrics should you watch to decide whether to raise or lower throttling?

### Scenario Exercise

A system has 12 primary shards on its source index, heavy search traffic during business hours, and needs to reindex 80 million documents to a new mapping. Search p95 must stay within SLO; operations can allocate only a portion of cluster capacity to the migration. Meanwhile, documents continue receiving updates from PostgreSQL via CDC.

Write a plan covering:

- How to pick initial `slices`, batch size, and `requests_per_second`.
- How to execute asynchronously and persist task IDs/job metadata.
- Polling cadence, dashboards, metrics, and thresholds for rethrottle/cancel.
- How to detect slow child slices, version conflicts, and failures.
- How to capture CDC deltas and reconcile before cutover.
- Acceptance criteria for mappings, analyzers, document counts, query relevance, and aliases.
- A rollback plan if the task fails, disk nears capacity, or search p95 breaches SLO.

There is no single optimal slice/throttle tuple for every cluster. State your assumptions about CPU, heap, disk, document size, shards, and traffic, and propose a small-scale calibration test before running all 80 million documents.

## 18. References

- [Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex) — slicing, throttling, asynchronous execution, and rethrottle.
- [Update by query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query) — slicing, conflict handling, and task execution.
- [Delete by query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete-by-query) — deleting by query, conflicts, and throttling.
- [Tasks API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-list) — listing and monitoring tasks.
- [Get task API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-get) — retrieving task status/results by ID.
- [Cancel tasks API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-cancel) — requesting task cancellation.

**Completion criteria:** Learners can launch an asynchronous sliced and throttled reindex or by-query task; store and query its task ID; inspect progress, conflicts, retries, and failures; rethrottle or cancel the task safely; and verify data reconciliation prior to switching aliases. The lesson is technically complete when the learner can explain that slicing adds parallelism, throttling paces load, and cancellation does not roll back already-written batches.
