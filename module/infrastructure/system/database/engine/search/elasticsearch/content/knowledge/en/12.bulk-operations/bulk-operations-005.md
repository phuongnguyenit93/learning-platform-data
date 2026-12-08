# Update By Query and Delete By Query: Scope, Conflicts, and Cost

## 1. When You Need to Modify or Delete Many Documents at Once

An e-commerce platform stores millions of products in Elasticsearch. Following a policy change, operations needs to transition all expired products to the `archived` status. Another campaign requires deleting temporary records whose retention period has expired. Reading every ID first and calling the individual Update API or Delete API would generate excessive requests while forcing the application to manage pagination, retries, and rate limiting itself.

Elasticsearch provides two APIs that operate by **search criteria**:

- **Update By Query (`_update_by_query`):** finds documents matching a Query DSL query and updates each one using a Painless script.
- **Delete By Query (`_delete_by_query`):** finds documents matching a Query DSL query and deletes them.

These two APIs fit scenarios where the **target document set is defined by a query** rather than a known list of IDs. They process batches across multiple shards, but they do not create an atomic transaction across the dataset. When running against large indices, you must understand query scope, snapshots, version conflicts, cluster load, and long-running task management.

This lesson belongs to the **Bulk Operations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. It connects document operations with Query DSL, mappings, shard management, security, performance, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Choose among the Update API, Bulk API, Update By Query, and Delete By Query.
2. Define the exact set of documents to modify using Query DSL.
3. Understand the initial snapshot, internal versioning, and version conflict behavior.
4. Use `conflicts=proceed` accurately, distinguishing skipping conflicts from business-level reprocessing.
5. Run tasks synchronously or asynchronously, and monitor, cancel, or rethrottle tasks.
6. Control request rate, parallel `slices`, batch size, and cluster impact.
7. Protect tenants, avoid targeting the wrong index/alias, and integrate the APIs in Java/Spring.

## 2. Choosing the Right API for the Job

| API | Scope defined by | Purpose | When to use |
|---|---|---|---|
| Index API (`PUT /_doc/id`) | Single ID | Create or replace an entire document | You have a complete source and a known ID. |
| Update API (`_update/id`) | Single ID | Partial update or script | Modifying one specific document. |
| Bulk API (`_bulk`) | List of operations/IDs in NDJSON body | Batch multiple index/update/delete actions | The application already knows each document's ID. |
| Update By Query (`_update_by_query`) | Query DSL | Update every document matching a query | Modifying a dataset defined by search conditions. |
| Delete By Query (`_delete_by_query`) | Query DSL | Delete every document matching a query | Purging data by retention policy or business criteria. |
| Reindex API (`_reindex`) | Source query + destination index | Copy documents to another index | Changing mappings, analyzers, index versions, or placement. |

Examples:

- You have 500 IDs from a sync file and each document needs different values: use the **Bulk API**.
- You need to set `status=archived` on every document with `expires_at` before a cutoff: use **Update By Query**.
- You need to delete expired sessions: use **Delete By Query**.
- You need to change the `price` field type from `text` to `long` or change an analyzer: create a new index and **Reindex**, rather than using Update By Query alone.

Update By Query and Delete By Query coordinate searching, scrolling, and sending batched operations. They are not instantaneous SQL-style transactions across an entire index.

## 3. Execution Mechanics and Data Scope

### 3.1. General Flow

```text
Client sends _update_by_query or _delete_by_query
                    |
                    v
   Elasticsearch resolves target indices/shards
                    |
                    v
      Creates search snapshot at start time
                    |
                    v
      Scrolls documents matching Query DSL
                    |
                    v
      Splits results into operation batches
                    |
          +---------+---------+
          |                   |
          v                   v
  Scripted update       Delete document
          |                   |
          +---------+---------+
                    |
          Checks version conflicts
                    |
          Records per-batch outcomes
                    |
        Completes or aborts on error
                    |
        Returns response / task result
```

This is a logical model. Depending on the API, parameters, and version, Elasticsearch may split work across slices or nodes, but the core mechanism remains **searching the target set and executing operations per document**.

### 3.2. The Query Defines Scope, Not the Script

In Update By Query, the `query` clause selects which documents to process. The script modifies the source of each selected document. If the query is too broad, even a well-written script can alter unintended data.

```http
POST /products/_update_by_query
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = 'archived'"
  }
}
```

This request selects only documents with `status=draft` in target `products` and sets their status to `archived`. A script is not a substitute for scope filtering.

### 3.3. The Target Can Be an Index, Alias, or Wildcard

```http
POST /products-v1/_update_by_query
POST /products-read/_delete_by_query
POST /logs-app-*/_delete_by_query
```

Depending on API and configuration, the target can resolve to one index, an alias, or multiple wildcard-matched indices. Be especially cautious with aliases pointing to multiple indices: a single request can affect **every index behind that alias**. Before running, inspect the actual alias and targets:

```http
GET /_alias/products-read

GET /_resolve/index/products-*
```

Never rely on an alias name like `products-read` to assume it points to only one index or contains only test data.

## 4. Preparing the REST Lab

The commands below are intended for Kibana Dev Tools or a REST client on a learning cluster. `products-bulk-query-lab` is a fresh index name to avoid touching existing data. Using one primary shard and zero replicas lets the lab run on a single-node cluster; production indices must choose shard and replica counts based on capacity and availability requirements.

### Step 1 — Create an Index with an Explicit Mapping

```http
PUT /products-bulk-query-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "expires_at": { "type": "date" },
      "archived_at": { "type": "date" },
      "updated_at": { "type": "date" }
    }
  }
}
```

`tenant_id`, `status`, and `category` use `keyword` for exact filtering. `expires_at` and `updated_at` use `date` for time-range conditions. `dynamic: strict` catches fields outside the schema; it does not enforce tenant authorization.

### Step 2 — Ingest Sample Data

```http
POST /products-bulk-query-lab/_bulk?refresh=wait_for
{"index":{"_id":"a-1001"}}
{"tenant_id":"tenant-a","product_id":"p-1001","status":"draft","title":"Bàn phím cơ","category":"keyboard","price_vnd":1290000,"expires_at":"2025-12-01T00:00:00Z"}
{"index":{"_id":"a-1002"}}
{"tenant_id":"tenant-a","product_id":"p-1002","status":"draft","title":"Chuột không dây","category":"mouse","price_vnd":490000,"expires_at":"2027-12-01T00:00:00Z"}
{"index":{"_id":"a-1003"}}
{"tenant_id":"tenant-a","product_id":"p-1003","status":"active","title":"Màn hình 27 inch","category":"monitor","price_vnd":3690000,"expires_at":"2027-12-01T00:00:00Z"}
{"index":{"_id":"b-2001"}}
{"tenant_id":"tenant-b","product_id":"p-2001","status":"draft","title":"Tai nghe Bluetooth","category":"headphone","price_vnd":1290000,"expires_at":"2025-10-01T00:00:00Z"}
{"index":{"_id":"b-2002"}}
{"tenant_id":"tenant-b","product_id":"p-2002","status":"deleted","title":"Loa mini","category":"speaker","price_vnd":250000,"expires_at":"2025-09-01T00:00:00Z"}
```

The Bulk API expects **NDJSON**: each action line and each document line is a standalone JSON object, not a JSON array. An actual HTTP body needs a trailing newline; check `errors` and individual `items`. `refresh=wait_for` here makes sample data immediately searchable after ingestion.

### Step 3 — Inspect Data and Verify Scope Before Modifying

Count matching documents for the planned query:

```http
GET /products-bulk-query-lab/_count
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

With the sample data, this query selects document `a-1001`. This is a **scope dry-run count**, not a replacement for inspecting sample hits:

```http
GET /products-bulk-query-lab/_search
{
  "size": 20,
  "_source": ["tenant_id", "product_id", "status", "expires_at"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Before large modifications, record the reviewed query, expected document count, target index/alias, and owner. **Count/search verifies scope**; it does not lock data between inspection and execution.

## 5. Update By Query: Updating by Criteria

### 5.1. Request Structure

```http
POST /<target>/_update_by_query
{
  "query": {
    "..."
  },
  "script": {
    "lang": "painless",
    "source": "..."
  }
}
```

`<target>` is a placeholder and must be replaced with a concrete index or alias. Query DSL selects documents; the Painless script modifies `ctx._source` of each processed document.

### 5.2. Example: Archiving Expired Products for One Tenant

```http
POST /products-bulk-query-lab/_update_by_query?refresh=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.new_status; ctx._source.archived_at = params.archived_at; ctx._source.updated_at = params.archived_at;",
    "params": {
      "new_status": "archived",
      "archived_at": "2026-11-29T00:00:00Z"
    }
  }
}
```

The request selects documents belonging to tenant A that are in `draft` status and expired before the cutoff. The script updates status and both timestamps. In production, the archive timestamp should be supplied by the service or normalized consistently; the example uses a fixed literal so lab outputs are reproducible.

### 5.3. Scripts Can Skip Documents Using `ctx.op = 'noop'`

A query can match broader documents than ultimately need modification. The script checks current state and skips documents that do not need updating:

```http
POST /products-bulk-query-lab/_update_by_query
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.status == 'draft') { ctx._source.status = 'review'; } else { ctx.op = 'noop'; }"
  }
}
```

`ctx.op = 'noop'` indicates the current document does not need to be re-indexed. This is useful when script conditions depend on per-document data. However, whenever a condition can be expressed in Query DSL, place it in `query` so Elasticsearch avoids reading and running scripts on unnecessary documents.

An Update By Query script can also trigger document deletion via `ctx.op = 'delete'` in supported contexts. For simple conditional deletions, `_delete_by_query` expresses intent more clearly.

### 5.4. What Update By Query Does Not Do

- Does not change a field mapping from `keyword` to `date` or `long`.
- Does not migrate data into a new index.
- Does not guarantee atomic updates across the entire document set.
- Does not automatically resolve business conflicts between events.
- Does not automatically inject tenant filters or authenticate callers.
- Does not turn scripts into a cross-system transaction between Elasticsearch and a source database.

If your goal is changing field types or analyzers, create a new index with the right mapping and reindex. Update By Query only updates documents under the current mapping.

## 6. Delete By Query: Deleting Documents by Criteria

### 6.1. Request Structure

```http
POST /<target>/_delete_by_query
{
  "query": {
    "..."
  }
}
```

`<target>` is a placeholder and must be replaced with a concrete index or alias. Delete By Query finds documents matching the query and sends batched deletes. Unlike Update By Query, it has no script section to update fields; its purpose is deleting every selected document.

### 6.2. Example: Deleting Products Marked `deleted` and Expired

Count first:

```http
GET /products-bulk-query-lab/_count
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-b" } },
        { "term": { "status": "deleted" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Once count and tenant are confirmed, execute:

```http
POST /products-bulk-query-lab/_delete_by_query?refresh=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-b" } },
        { "term": { "status": "deleted" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

With the lab dataset, document `b-2002` is selected. Deletion is destructive at the index level; there is no automatic rollback if the query was wrong or the request fails partway through.

### 6.3. Purging Data by Expiration

For logs, sessions, or events, the query can use a range:

```http
POST /sessions/_delete_by_query
{
  "query": {
    "range": {
      "expires_at": {
        "lt": "now"
      }
    }
  }
}
```

For time-series or log data, evaluate Data Stream Lifecycle or Index Lifecycle Management (ILM) and index/backing-index deletion before reaching for Delete By Query. When an entire index has expired, deleting the index or rotating via lifecycle is far more efficient than deleting individual documents.

## 7. Snapshots, Version Conflicts, and Non-Atomicity

### 7.1. A Snapshot Is Taken at Start Time

Update By Query and Delete By Query begin by resolving the document set against a **search snapshot**. While the task runs:

- Documents created after the snapshot timestamp generally fall outside the initial document set.
- Documents inside the snapshot modified by another writer before being processed can encounter a version conflict.
- Documents deleted before their turn arrives can also trigger conflicts or become unprocessable relative to the snapshot state.
- The task does not lock the entire index to block concurrent application writes.

Thus, the initial query is not a transactional snapshot that commits all documents together. It determines candidates; each subsequent operation still obeys version control.

### 7.2. Why Do Version Conflicts Occur?

```text
T0: Update By Query starts and reads snapshot:
    order-1001 status = draft, version = 7

T1: Business application updates:
    order-1001 status = paid, version = 8

T2: Update By Query attempts to update snapshot version 7

T3: Elasticsearch detects version changed
    -> version conflict
```

Update By Query and Delete By Query rely on internal versioning to detect documents modified since the snapshot. This prevents the task from silently overwriting newer versions.

### 7.3. Abort or Proceed by Default?

The `conflicts` parameter offers two choices:

| Value | Behavior |
|---|---|
| `abort` (default) | Stops the task on version conflict; response reports failure. |
| `proceed` | Records the conflict count and continues processing other documents. Conflicting documents are skipped in that run. |

Example:

```http
POST /products-bulk-query-lab/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

**`conflicts=proceed` does not re-read documents and re-run business logic against the new version.** It simply skips conflicts and continues through the rest of the work. Afterward, inspect `version_conflicts`, check un-updated documents, and decide whether to re-run a conditional query or handle them separately.

If a script has non-idempotent side effects—such as incrementing a counter or adding currency—re-running the whole query can apply the effect a second time to already-updated documents. Design scripts and query predicates so repeated execution is safe, or use event/version markers to distinguish processed data.

### 7.4. One Failed Batch Does Not Roll Back Earlier Batches

Update By Query and Delete By Query execute multiple batches. If the first and second batches succeed and the third hits a fatal error, the earlier changes remain in place. The response may include updated/deleted counts, version conflicts, failures, and timeout status.

Therefore:

- Do not treat these APIs as whole-set transactions.
- Record the request, target, timestamp, task ID, and response.
- Build continuation/reconciliation workflows using query predicates and versions.
- For critical deletions, verify backups/snapshots and retention policies beforehand.

## 8. Parameters Controlling Scope and Cost

Commonly used parameters for Update By Query and Delete By Query:

| Parameter | Purpose | Notes |
|---|---|---|
| `conflicts` | Handle version conflicts: `abort` or `proceed` | `proceed` skips conflicts; it does not resolve them. |
| `refresh` | Refresh affected shards after completion | `true` has overhead; does not mean every batch refreshes immediately. |
| `wait_for_completion` | Run synchronously or return a task ID for background execution | Async requires polling the task and handling results later. |
| `requests_per_second` | Throttle batch rate | `-1` means unthrottled; positive values cap throughput. |
| `scroll_size` | Number of documents read per batch | Larger batches boost throughput but increase pressure. |
| `scroll` | Duration to keep the scroll context alive between batches | Pick long enough for inter-batch gaps; avoid keeping contexts open unnecessarily. |
| `slices` | Split work into multiple parallel slices | Higher throughput can increase cluster load. |
| `max_docs` | Cap the number of documents processed | Does not replace writing an accurate query; conflicts can lower the actual count. |
| `routing` | Restrict target shards when data is indexed with matching routing | Not tenant authorization. |

Default values and limits can vary across versions. Check the API docs for your deployed server version before relying on a specific parameter behavior in production.

### 8.1. `requests_per_second`: Rate Limiting

Example throttling processing speed:

```http
POST /products-bulk-query-lab/_update_by_query?requests_per_second=100
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

Throttling introduces pauses between batches to ease cluster pressure. It does not guarantee user search latency will be unaffected; still monitor CPU, heap, I/O, indexing pressure, merges, and search latency.

### 8.2. `scroll_size`: Batch Size

```http
POST /products-bulk-query-lab/_delete_by_query?scroll_size=200&requests_per_second=50
{
  "query": {
    "term": {
      "status": "deleted"
    }
  }
}
```

Larger batches reduce round trips and can raise throughput, at the cost of heavier per-batch work. Smaller batches smooth load and reduce work per step, but add overhead. There is no universal optimal value; benchmark against actual data, shards, and nodes.

### 8.3. `slices`: Parallel Execution

```http
POST /products-bulk-query-lab/_update_by_query?slices=2&requests_per_second=100
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

`slices=2` splits the work into two slices that can execute in parallel. `slices=auto` lets Elasticsearch pick the slice count based on shard count where supported. The upside is greater parallelism, but:

- Creates additional search/bulk subtasks and consumes more resources.
- Aggregate completion across slices can finish at different times.
- Speedup is not guaranteed to scale linearly with slice count.
- Higher parallelism can create hot shards or impact online search workloads.

Start with few or zero slices, measure, and only then increase.

## 9. Running Asynchronously and Managing Long Tasks

For large document sets, synchronous requests can hit client timeouts or hold connections open too long. Set `wait_for_completion=false` so Elasticsearch creates a task and returns a task ID.

### 9.1. Starting in the Background

```http
POST /products-bulk-query-lab/_update_by_query?wait_for_completion=false&conflicts=proceed&requests_per_second=100&slices=2
{
  "query": {
    "term": {
      "status": "draft"
    }
  },
  "script": {
    "source": "ctx._source.status = 'review'"
  }
}
```

The response returns task info instead of waiting for full completion. Persist the `task` ID in your application's coordination store; do not leave it only in ephemeral logs.

### 9.2. Tracking Progress

```http
GET /_tasks/<task-id>
```

Task status reports whether the task is still running or completed, along with documents found/updated/deleted, version conflicts, errors, batches, retries, elapsed time, and throttling state. `<task-id>` is a placeholder and must be replaced with the ID returned at launch.

### 9.3. Canceling a Task

```http
POST /_tasks/<task-id>/_cancel
```

Cancellation asks the task to stop. It **does not roll back** batches that already succeeded. After canceling, still inspect the task result and reconcile data; if re-running, ensure the query and script are safe on already-modified documents.

### 9.4. Adjusting Speed of a Running Task

For an Update By Query task:

```http
POST /_update_by_query/<task-id>/_rethrottle?requests_per_second=25
```

For a Delete By Query task:

```http
POST /_delete_by_query/<task-id>/_rethrottle?requests_per_second=25
```

Verify exact syntax for your server version; rethrottling only adjusts execution rate—it does not modify the query or undo completed batches.

## 10. Tenants, Routing, and Safety in Bulk Operations

In multi-tenant systems sharing an index, a query missing `tenant_id` can update or delete documents across many customers. This has far more severe consequences than a regular read query.

### 10.1. Enforce Tenant Filtering in the Query

```json
{
  "bool": {
    "filter": [
      { "term": { "tenant_id": "tenant-a" } },
      { "term": { "status": "draft" } }
    ]
  }
}
```

Do not use `match` on keyword tenant IDs when exact matching is required. The tenant ID must come from an authenticated identity or server-side tenant context, **never directly from untrusted client input**.

### 10.2. Routing Restricts Shards, Not Permissions

If documents are indexed with `routing=tenant-a`, Update/Delete By Query can pass `routing=tenant-a` to target only the relevant shard. Still include the tenant filter in the query to isolate the right documents.

**Routing is not security**: multiple tenants can share the same shard, and anyone with index access can omit routing or specify another routing value unless roles prevent it. Never rely on routing as an authorization boundary.

### 10.3. Avoid Accidental `match_all` Delete By Query

```http
POST /products/_delete_by_query
{
  "query": {
    "match_all": {}
  }
}
```

This command deletes **every document within the target scope**. Before executing, check whether the target is an alias or wildcard covering multiple indices. For destructive operations, verify snapshots and run `_count`/`_search` with the exact same query first.

## 11. Cost and Cluster Impact

Update By Query and Delete By Query are not free just because the client sends a single HTTP request. Elasticsearch must search documents, maintain scroll contexts, process batches, and execute updates or deletes.

| Component | Potential cost |
|---|---|
| Query phase | CPU for filtering, evaluating, and scanning documents across shards. |
| Scroll context | Holds search contexts and associated resources open for the task duration. |
| Batch write/delete | CPU, indexing pressure, translog, replication, and I/O. |
| Update | Reads `_source`, executes Painless, re-indexes document versions; complex scripts raise CPU. |
| Delete | Marks documents as deleted; subsequent segment merges are needed to reclaim space. |
| Refresh | Updates searcher visibility; overly frequent refreshes add overhead. |
| Slices/parallelism | Increases concurrent subtasks and coordination load. |
| Conflicts/failures | Retries, reconciliation, and extra operational work. |

Deleting documents does not immediately shrink segment files on disk. Space is reclaimed gradually through segment merges and lifecycle management. If the goal is removing large volumes of time-based data, consider data streams/ILM or deleting whole indices/backing indices instead of Delete By Query per document.

### 11.1. Signs of Task Overload

- Search p95/p99 latency spikes while the task runs.
- CPU, heap, disk I/O, or indexing pressure rises sharply.
- Bulk thread-pool/write queues reject requests or nodes trip circuit breakers.
- Refresh/merge times climb.
- Task progress stalls, scroll contexts linger, and retries rise.
- Specific shards exhibit skewed load or become hot shards.

### 11.2. Safe Execution Workflow

1. Confirm target index/alias and tenant scope.
2. Run `_count` and `_search` with the exact query to inspect sample hits.
3. Verify snapshots/backups commensurate with data criticality.
4. Choose conservative `scroll_size`, `requests_per_second`, and `slices`.
5. Test on staging or a small dataset first.
6. For large tasks, run asynchronously and store the task ID.
7. Monitor the task alongside cluster metrics; throttle down or cancel if service health degrades.
8. Inspect the response, conflicts, failures, and remaining matching document count.
9. Run conditional reconciliation/catch-up if needed.

## 12. Reading Responses and Handling Results

Synchronous responses from Update By Query and Delete By Query typically include metrics such as:

| Field | Meaning |
|---|---|
| `took` | Time Elasticsearch spent processing the task. |
| `timed_out` | Whether a timeout occurred during processing. |
| `total` | Number of documents processed within the reported scope. |
| `updated` | Number of documents updated successfully. |
| `deleted` | Number of documents deleted successfully. |
| `noops` | Number of documents skipped via noop logic. |
| `version_conflicts` | Number of operations encountering version conflicts. |
| `batches` | Number of batches executed. |
| `retries` | Retry counts for bulk/search where applicable. |
| `throttled_millis` | Time spent throttled. |
| `failures` | Errors recorded during processing. |

Not every field will be non-zero in every response; exact fields vary by API and version. For async tasks, full results are normally read once the task completes.

Illustrative abbreviated JSON:

```json
{
  "took": 1200,
  "timed_out": false,
  "total": 1000,
  "updated": 995,
  "version_conflicts": 5,
  "batches": 1,
  "failures": []
}
```

The numbers above only illustrate how to read fields. Never assume `updated + version_conflicts` always equals `total`: noops, other errors, timeouts, and API reporting semantics can all affect totals.

After the task finishes, re-run the same query to see if any matching documents remain:

```http
GET /products-bulk-query-lab/_count
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "draft" } },
        {
          "range": {
            "expires_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

If documents remain, determine whether they resulted from conflicts, failures, newly arrived documents, or an incomplete query. Never blindly re-run a non-idempotent script just because the count is not zero.

## 13. Java API Client Integration

The Java API Client provides typed methods for both APIs. The examples below execute synchronously, handle conflicts, and refresh on completion. Verify exact class and builder names against the client version compatible with your server.

### 13.1. Update By Query

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Conflicts;
import co.elastic.clients.elasticsearch.core.UpdateByQueryResponse;
import java.io.IOException;

public class ProductMaintenance {
    private final ElasticsearchClient client;

    public ProductMaintenance(ElasticsearchClient client) {
        this.client = client;
    }

    public UpdateByQueryResponse archiveExpiredDrafts()
            throws IOException {
        return client.updateByQuery(r -> r
            .index("products-bulk-query-lab")
            .conflicts(Conflicts.Proceed)
            .refresh(true)
            .requestsPerSecond(100.0f)
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value("tenant-a")))
                .filter(f -> f.term(t -> t
                    .field("status")
                    .value("draft")))
                .filter(f -> f.range(v -> v
                    .date(d -> d
                        .field("expires_at")
                        .lt("2026-01-01T00:00:00Z"))))))
            .script(s -> s.inline(i -> i
                .lang("painless")
                .source("ctx._source.status = 'archived';")
            ))
        );
    }
}
```

This example focuses on illustrating the builder API. In production code, timestamps and tenant IDs must come from validated configuration or authenticated identity; never accept arbitrary raw scripts or index names from end-user HTTP requests.

### 13.2. Delete By Query

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Conflicts;
import co.elastic.clients.elasticsearch.core.DeleteByQueryResponse;
import java.io.IOException;

public class ProductCleanup {
    private final ElasticsearchClient client;

    public ProductCleanup(ElasticsearchClient client) {
        this.client = client;
    }

    public DeleteByQueryResponse deleteExpiredTenantBProducts()
            throws IOException {
        return client.deleteByQuery(r -> r
            .index("products-bulk-query-lab")
            .conflicts(Conflicts.Proceed)
            .refresh(true)
            .requestsPerSecond(50.0f)
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value("tenant-b")))
                .filter(f -> f.term(t -> t
                    .field("status")
                    .value("deleted")))
                .filter(f -> f.range(v -> v
                    .date(d -> d
                        .field("expires_at")
                        .lt("2026-01-01T00:00:00Z"))))))
        );
    }
}
```

Do not call delete-by-query directly from a controller without authorization, scope review, and result tracking. Large deletions usually require a dedicated job/service, normalized request logging, and risk-appropriate approval controls.

### 13.3. With Spring Data Elasticsearch

Spring Data Elasticsearch offers repository and operations abstractions for many document operations, though parameter support for Update By Query and Delete By Query varies across versions and APIs. When full control over options such as `conflicts`, `slices`, `requests_per_second`, async tasks, or rethrottling is needed, you can use the **Elasticsearch Java API Client** configured in the same application.

An operationally clean design:

- Business service checks authorization and resolves tenant and target.
- Job builder constructs the query from validated criteria.
- Worker invokes the API, stores the task ID, and polls progress.
- Task outcome is audited along with updated/deleted/conflicts/failures counts.
- After completion, the service runs reconciliation and publishes job status to operators.

Do not confuse Spring's `@Transactional` with a distributed transaction spanning Elasticsearch and a relational database. When Elasticsearch holds a projection from a source database, use an outbox/event log and sync pipeline to handle changes occurring while Update By Query or Delete By Query runs.

## 14. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `version_conflict_engine_exception` | Document modified after snapshot | Use `conflicts=proceed` if skipping conflicts is acceptable, then reconcile; or redesign the write flow. |
| Task stopped with many documents remaining | Default `abort` on conflict or fatal error | Inspect `failures` and `version_conflicts`; do not rely on HTTP status alone. |
| Updated wrong tenant | Query omitted tenant filter or trusted client input | Build query server-side from authenticated identity and test cross-tenant isolation. |
| Deleted too many documents | Overly broad query, wide alias, or wildcard target | Run count/search with the exact query and verify aliases/indices before deleting. |
| Task causes search latency spike | Large batches, high rate, too many slices, or hot shard | Lower `requests_per_second`, `scroll_size`, and `slices`; run off-peak. |
| Hard to locate async task | Task ID not persisted or task already finished | Save the task ID immediately upon submission and fetch the task result. |
| Canceled task left data changed | Cancel does not roll back completed batches | Reconcile state, restore from backup, or run a controlled compensating job. |
| Re-run incremented counter multiple times | Non-idempotent script | Use event IDs/versions, query guards, and deduplication logic. |
| Update did not modify expected fields | Wrong script field/mapping or query missed documents | Run count/search, inspect `_source`, test the script on a small subset. |
| Delete By Query slower than expected | Scans many shards/documents, tombstones, and merges | Narrow target/routing; consider ILM or whole-index deletion if appropriate. |
| HTTP request timed out while task continues | Client timeout during sync call or async task | Prefer async tasks for long jobs; do not resend blindly. |

## 15. Pre-Production Checklist

**Scope and permissions**

- Target is a specific index/alias with verified actual resolution.
- Query has been reviewed and tested with `_count`/`_search`.
- Tenant filter and routing (if used) are injected from authenticated identity.
- Least-privilege write/delete roles; callers cannot supply arbitrary targets or Painless scripts.

**Correctness**

- Script guards against nulls, wrong types, and noop cases.
- Is re-running safe? If not, are event IDs/versions enforcing deduplication?
- Team understands snapshots do not lock writes and version conflicts can occur.
- Partial success is handled with a clear reconciliation/catch-up plan.

**Operations**

- Appropriate backup/snapshot exists before critical deletions.
- Throttle, scroll size, and slices are planned against cluster capacity.
- Long-running tasks execute asynchronously with persisted task IDs.
- Progress, conflicts, failures, search latency, CPU/heap/I/O are actively monitored.
- Operators know how to cancel/rethrottle and understand cancellation does not roll back.
- Post-completion verification checks remaining documents matching the query.

## 16. Practice Exercises and Self-Check Questions

### Exercise 1 — Update by Tenant and Expiration Date

In `products-bulk-query-lab`:

1. Count tenant A documents with `status=draft` and `expires_at` before a chosen date.
2. Run Update By Query setting `status=archived` and `archived_at`.
3. Read back the selected documents and verify tenant B remained untouched.
4. Re-run `_count` with the initial query to verify remaining documents.

### Exercise 2 — Deleting Expired Data

Create a query selecting `status=deleted` documents, confirm count with `_count` and sample hits with `_search`, then run Delete By Query. Inspect `deleted` in the response and re-verify the query. Describe how to recover if the initial query accidentally targeted the wrong tenant.

### Exercise 3 — Conflicts Under Concurrent Writers

While Update By Query is running, modify a document in the same scope using the Update API. Compare:

- Default `conflicts=abort`.
- `conflicts=proceed`.
- Re-running the query after reconciliation.

Explain why `proceed` does not automatically re-apply the script to the newer version.

### Exercise 4 — Throttling a Task

Run a task on a sufficiently large dataset with a low `requests_per_second` and `slices=1`. Observe completion time, then increase slices/throttle in a controlled manner and compare CPU, search latency, and progress. Never run heavy benchmarks on a production cluster.

### Questions

1. How does Update By Query differ from Bulk Update in how target documents are identified?
2. Does the initial snapshot prevent other writers from modifying documents?
3. Why can a task update part of the dataset and then return an error?
4. What does `conflicts=proceed` skip, and what does it fail to resolve?
5. When should `wait_for_completion=false` be used?
6. In what ways do `requests_per_second`, `scroll_size`, and `slices` affect cluster load?
7. Why must tenant filters be constructed from authenticated identity?
8. Does canceling a task restore already-deleted batches?
9. When is deleting an entire index/backing index more efficient than Delete By Query?
10. Why is a counter-increment script unsafe when a client retries the same event?

## 17. Official References

- [Update By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query): queries, scripts, conflicts, throttling, slices, and tasks.
- [Delete By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete-by-query): deleting documents by query and execution parameters.
- [Task management API](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-tasks): monitoring, canceling, and managing asynchronous tasks.
- [Painless update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): operating on `ctx._source` and `ctx.op`.
- [Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): updating multiple documents by ID using NDJSON.
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): versions and conflicts under concurrent updates.

**Key takeaway:** Update By Query and Delete By Query are valuable when the target set is defined by Query DSL, but they **are not atomic transactions across an entire index**. Queries govern scope, snapshots and internal versioning detect concurrent modifications, and `conflicts=proceed` merely tells the task to skip conflicts and keep going. Before running, verify target and tenant, dry-run with count/search, throttle appropriately, monitor tasks, inspect full results, and prepare reconciliation. For critical deletions, ensure proper backups exist because cancellation does not undo completed batches.
